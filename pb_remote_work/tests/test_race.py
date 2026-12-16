# -*- coding: utf-8 -*-
"""PORTAL3 P4 — sends at the same moment, over separate real connections.

Each send runs in its own thread, on its own database connection, inside
Odoo's own request loop (`odoo.service.model.retrying`) exactly as a web
request does: a serialization failure is rolled back and the whole send is
replayed. Every thread takes its snapshot first and then waits at a barrier,
so all of them start sending together with an old snapshot: the case the
old `SELECT ... FOR UPDATE` lock let through.

The fixture must be committed for the other connections to see it, so it is
built on a connection of its own and cleaned up at the end (deleted where the
approval audit allows it, otherwise switched off and archived)."""

import threading
import uuid
from unittest.mock import patch

from odoo import SUPERUSER_ID, api
from odoo.exceptions import UserError
from odoo.modules.registry import Registry
from odoo.orm import environments
from odoo.orm.environments import Transaction
from odoo.service.model import retrying
from odoo.sql_db import db_connect
from odoo.tests import tagged
from odoo.tests.common import BaseCase

from odoo.addons.pb_remote_work.models.remote_rules import PbRemoteRules
from odoo.addons.pb_remote_work.models.remote_work import feature_writes

from .common import TODAY


@tagged('post_install', '-at_install')
class TestRemoteSendRace(BaseCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from odoo.tests.common import get_db_name
        cls.dbname = get_db_name()
        # taken here, on the runner's thread: a worker thread asking for the
        # registry by name would wait on the lock the test runner holds
        cls.reg = Registry(cls.dbname)

    def setUp(self):
        super().setUp()
        self.startPatcher(patch.object(PbRemoteRules, 'person_today', lambda self_, emp, pol: TODAY))
        # Odoo's retry resets the transaction by looking the registry up by
        # name, under the lock the TEST RUNNER holds while it runs tests (a
        # live server does not hold it): hand back the loaded one instead.
        reg = self.reg
        self.startPatcher(patch.object(environments, 'Registry',
                                       lambda name: reg if name == reg.db_name else Registry(name)))
        self.tag = 'race%s' % uuid.uuid4().hex[:6]
        cr = db_connect(self.dbname).cursor()
        try:
            env = self._env(cr)
            self.ids = self._fixture(env)
            cr.commit()
        finally:
            cr.close()
        self.addCleanup(self._cleanup)

    def _env(self, cr, context=None):
        cr.transaction = Transaction(self.reg)
        return api.Environment(cr, SUPERUSER_ID, context or {})

    # ------------------------------------------------------------ fixture
    def _fixture(self, env):
        tag = self.tag
        vn = env.ref('base.vn')
        company = env['res.company'].create({'name': 'DEMO %s Co' % tag, 'country_id': vn.id,
                                             'currency_id': env.ref('base.VND').id})
        calendar = env['resource.calendar'].create({'name': 'DEMO %s week' % tag, 'tz': 'Asia/Ho_Chi_Minh',
                                                    'company_id': company.id})
        Users = env['res.users'].with_context(no_reset_password=True)

        def user(key, portal=False):
            group = env.ref('base.group_portal' if portal else 'base.group_user')
            return Users.create({'name': 'DEMO %s %s' % (tag, key), 'login': 'p3rem_%s_%s' % (tag, key),
                                 'company_id': company.id, 'company_ids': [(6, 0, [company.id])],
                                 'group_ids': [(6, 0, [group.id])]})

        def emp(key, login, parent=None):
            vals = {'name': 'DEMO %s %s' % (tag, key), 'company_id': company.id,
                    'resource_calendar_id': calendar.id, 'user_id': login.id,
                    'parent_id': parent.id if parent else False}
            if 'payroll_country' in env['hr.employee']._fields:
                vals['payroll_country'] = 'VN'
            return env['hr.employee'].create(vals)

        ceo = emp('CEO', user('ceo'))
        head = emp('Head', user('head'), ceo)
        mgr = emp('Manager', user('mgr'), head)
        person_user = user('emp', portal=True)
        person = emp('Employee', person_user, mgr)
        policy = env['pb.remote.policy'].create({
            'name': 'DEMO %s rules' % tag, 'company_id': company.id, 'country_id': vn.id,
            'home_city': 'DEMO City', 'home_tz': 'Asia/Ho_Chi_Minh',
            'country_head_id': head.id, 'ceo_id': ceo.id,
            'days_per_year': 30, 'requests_per_year': 1, 'days_per_request': 10, 'in_use': True})
        return {'company': company.id, 'calendar': calendar.id, 'policy': policy.id,
                'person': person.id, 'person_user': person_user.id,
                'employees': (ceo | head | mgr | person).ids,
                'users': (ceo | head | mgr | person).user_id.ids}

    def _cleanup(self):
        cr = db_connect(self.dbname).cursor()
        try:
            env = self._env(cr, {'active_test': False})
            works = env['pb.remote.work'].search([('employee_id', '=', self.ids['person'])])
            requests = works.approval_request_id
            for step in (lambda: works.unlink(), lambda: requests.unlink()):
                try:
                    with cr.savepoint(), feature_writes():
                        step()
                except Exception:   # noqa: BLE001 — the audit may keep the request
                    pass
            env['pb.remote.policy'].browse(self.ids['policy']).write({'in_use': False, 'active': False})
            env['hr.employee'].browse(self.ids['employees']).write({'active': False})
            env['res.users'].browse(self.ids['users']).write({'active': False})
            cr.commit()
        finally:
            cr.close()

    # ------------------------------------------------------------ the race
    def _race(self, all_vals):
        """Send every vals at the same moment, one thread and one connection
        each. Returns (accepted, refused, refusal texts)."""
        barrier = threading.Barrier(len(all_vals))
        out, lock = [], threading.Lock()

        def run(vals):
            cr = db_connect(self.dbname).cursor()
            try:
                env = self._env(cr)
                uid = self.ids['person_user']
                # the snapshot is taken here, before anybody has sent
                env['hr.employee'].browse(self.ids['person']).name
                barrier.wait(timeout=60)

                def send():
                    Me = env['pb.me.remote'].with_user(uid)
                    Me.send(Me.env['hr.employee'].browse(self.ids['person']), dict(vals))
                try:
                    retrying(send, env)
                    cr.commit()
                    result = ('ok', '')
                except UserError as exc:
                    cr.rollback()
                    result = ('refused', str(exc.args[0]))
            except Exception as exc:   # noqa: BLE001 — reported, then failed below
                result = ('error', repr(exc))
            finally:
                cr.close()
            with lock:
                out.append(result)

        threads = [threading.Thread(target=run, args=(v,)) for v in all_vals]
        for t in threads:
            t.start()
        for t in threads:
            t.join(180)
        self.assertFalse([r for r in out if r[0] == 'error'], out)
        self.assertEqual(len(out), len(all_vals), out)
        return (sum(1 for r in out if r[0] == 'ok'), sum(1 for r in out if r[0] == 'refused'),
                [r[1] for r in out if r[0] == 'refused'])

    def _vals(self, d1, d2):
        return {'place_kind': 'country', 'country_id': '', 'city': 'DEMO Town', 'tz': '',
                'date_from': d1, 'date_to': d2, 'purpose': 'DEMO project work',
                'contact_phone': '', 'contact_address': '', 'asset_ids': [],
                'other_item': '', 'cost_ack': True}

    def _count(self):
        cr = db_connect(self.dbname).cursor()
        try:
            env = self._env(cr)
            return env['pb.remote.work'].search_count([('employee_id', '=', self.ids['person']),
                                                      ('state', 'in', ('submitted', 'approved'))])
        finally:
            cr.close()

    def test_s01_one_request_a_year_four_sends_at_once(self):
        # the person's first send ever (no lock row yet): the inserts must clash too
        ok, refused, why = self._race([self._vals('2027-03-0%s' % d, '2027-03-0%s' % d) for d in (1, 2, 3, 4)])
        self.assertEqual((ok, refused), (1, 3), why)
        self.assertEqual(self._count(), 1)
        self.assertTrue(all('request' in w for w in why), why)

    def test_s02_the_same_day_three_times_at_once(self):
        cr = db_connect(self.dbname).cursor()
        try:
            env = self._env(cr)
            env['pb.remote.policy'].browse(self.ids['policy']).requests_per_year = 10
            cr.commit()
        finally:
            cr.close()
        ok, refused, why = self._race([self._vals('2027-03-10', '2027-03-10')] * 3)
        self.assertEqual((ok, refused), (1, 2), why)
        self.assertEqual(self._count(), 1)
