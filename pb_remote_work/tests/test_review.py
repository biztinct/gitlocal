# -*- coding: utf-8 -*-
"""PORTAL3 P4 — the second independent check:

1. Nobody writes a request directly: no access line gives write, create or
   unlink on a request or its equipment, and the model refuses it anyway
   (also under sudo, also with a wider access line added) unless the
   feature's own code is running. Through the ORM and real RPC calls, as an
   HR officer, an HR manager and a system administrator.
2. Why, phone and address only for the person, HR and whoever is seated on
   the request (a cover too): a senior manager reading it through "My team"
   sees the rest without them.
3. A send still clashing on the server's LAST retry gets the form back with
   "Please try again"; earlier clashes are left to the retries.
4. The rules screen's "someone else changed this" check: an edit number
   that goes up on every save (the arrangements list alone too), refused
   within the same second, and safe for two saves at the same instant.
5. Arrangement rows only on rules of a company the user works in.
6. After "Stop using these rules" or a move to another country, a person
   with requests still sees them and withdraws a waiting one; new requests
   are closed.
7. The screens' data: friendly zone name, plain words for malformed input,
   and the office-day holiday warning."""

import re
import threading
import uuid
from datetime import timedelta
from unittest.mock import patch

from odoo import SUPERUSER_ID, api, fields, http
from odoo.exceptions import AccessError, UserError
from odoo.modules.registry import Registry
from odoo.orm import environments
from odoo.orm.environments import Transaction
from odoo.service.model import retrying
from odoo.sql_db import db_connect
from odoo.addons.biz_approval_workflow.models.guard import engine_writes
from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tests.common import BaseCase, JsonRpcException

from odoo.addons.pb_remote_work.models.me_remote import PbMeRemote
from odoo.addons.pb_remote_work.models.remote_work import feature_writes

from .common import TODAY, pin_dbfilter
from .test_hr import HrFixtures


class ReviewFixtures(HrFixtures):

    @classmethod
    def _review_setup(cls, tag):
        cls._hr_setup(tag)
        env = cls.env
        cls.admin_user = env['res.users'].with_context(no_reset_password=True).create({
            'name': 'DEMO %s admin' % tag, 'login': 'p3hr_%s_admin' % tag,
            'email': 'p3hr_%s_admin@example.invalid' % tag, 'password': 'p3hr_%s_admin' % tag,
            'company_id': cls.company.id, 'company_ids': [(6, 0, [cls.company.id])],
            'group_ids': [(6, 0, [env.ref('base.group_user').id, env.ref('base.group_system').id,
                                  env.ref('hr.group_hr_manager').id])]})

    def abroad_request(self):
        """A request abroad with one piece of equipment, waiting on the manager."""
        rec = self.send(self.abroad(self.env.ref('base.th'), other_item='DEMO projector'))
        self.assertEqual(rec.state, 'submitted')
        self.assertEqual(len(rec.item_ids), 1)
        return rec


# ===================================================================== ORM
@tagged('post_install', '-at_install')
class TestRemoteReview(ReviewFixtures, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._review_setup('rv')

    def setUp(self):
        super().setUp()
        self._rw_today()

    def _attacks(self, rec, item):
        """Every way of changing a request and its equipment without the
        feature: ``[(label, callable(env))]``."""
        th = self.env.ref('base.th')
        return [
            ('write state', lambda e: e['pb.remote.work'].browse(rec.id).write({'state': 'approved'})),
            ('write date_to', lambda e: e['pb.remote.work'].browse(rec.id).write({'date_to': '2027-03-31'})),
            ('write days', lambda e: e['pb.remote.work'].browse(rec.id).write({'working_days': 1})),
            ('write abroad stamp', lambda e: e['pb.remote.work'].browse(rec.id).write(
                {'abroad_approved_by': e.uid})),
            ('write policy', lambda e: e['pb.remote.work'].browse(rec.id).write({'policy_id': self.policy.id})),
            ('write employee', lambda e: e['pb.remote.work'].browse(rec.id).write({'employee_id': self.other.id})),
            ('write HR cancel', lambda e: e['pb.remote.work'].browse(rec.id).write(
                {'hr_note': 'x', 'cut_short': True})),
            ('add item', lambda e: e['pb.remote.work'].browse(rec.id).write(
                {'item_ids': [(0, 0, {'name': 'DEMO laptop'})]})),
            ('change item', lambda e: e['pb.remote.work'].browse(rec.id).write(
                {'item_ids': [(1, item.id, {'name': 'DEMO other'})]})),
            ('drop item', lambda e: e['pb.remote.work'].browse(rec.id).write({'item_ids': [(2, item.id)]})),
            ('clear items', lambda e: e['pb.remote.work'].browse(rec.id).write({'item_ids': [(5, 0, 0)]})),
            ('create request', lambda e: e['pb.remote.work'].create({
                'employee_id': self.emp.id, 'company_id': self.company.id, 'policy_id': self.policy.id,
                'state': 'approved', 'date_from': '2027-05-03', 'date_to': '2027-05-04',
                'place_kind': 'abroad', 'country_id': th.id, 'city': 'DEMO'})),
            ('create item', lambda e: e['pb.remote.work.item'].create(
                {'request_id': rec.id, 'name': 'DEMO laptop'})),
            ('write item', lambda e: e['pb.remote.work.item'].browse(item.id).write({'name': 'DEMO x'})),
            ('unlink item', lambda e: e['pb.remote.work.item'].browse(item.id).unlink()),
            ('unlink request', lambda e: e['pb.remote.work'].browse(rec.id).unlink()),
        ]

    def _assert_untouched(self, rec, item, before):
        rec.invalidate_recordset()
        item.invalidate_recordset()
        self.assertTrue(rec.exists() and item.exists())
        self.assertEqual((rec.state, str(rec.date_to), rec.working_days, rec.abroad_approved_by.id,
                          rec.employee_id.id, rec.hr_note, item.name, len(rec.item_ids)), before)

    def test_v01_nobody_writes_a_request_directly(self):
        rec = self.abroad_request()
        item = rec.item_ids
        before = (rec.state, str(rec.date_to), rec.working_days, rec.abroad_approved_by.id,
                  rec.employee_id.id, rec.hr_note, item.name, 1)
        attacks = self._attacks(rec, item)
        for user in (self.hr_user, self.hr_mgr_user, self.admin_user):
            env = self.env(user=user)
            for label, attack in attacks:
                with self.assertRaises(AccessError, msg='%s: %s' % (user.login, label)):
                    with self.env.cr.savepoint():
                        attack(env)
        # the model's own guard: under sudo, and with any context key
        for env in (self.env(su=True), self.env(su=True, context={'pb_remote_feature': True,
                                                                     'install_mode': True})):
            for label, attack in attacks:
                with self.assertRaises(AccessError, msg='sudo: %s' % label):
                    with self.env.cr.savepoint():
                        attack(env)
        self._assert_untouched(rec, item, before)

    def test_v02_a_wider_access_line_does_not_reopen_it(self):
        rec = self.abroad_request()
        item = rec.item_ids
        before = (rec.state, str(rec.date_to), rec.working_days, rec.abroad_approved_by.id,
                  rec.employee_id.id, rec.hr_note, item.name, 1)
        for model in ('pb.remote.work', 'pb.remote.work.item'):
            self.env['ir.model.access'].create({
                'name': 'DEMO too wide %s' % model, 'model_id': self.env['ir.model']._get_id(model),
                'group_id': self.env.ref('hr.group_hr_user').id,
                'perm_read': True, 'perm_write': True, 'perm_create': True, 'perm_unlink': True})
        env = self.env(user=self.hr_user)
        for label, attack in self._attacks(rec, item):
            with self.assertRaises(AccessError, msg=label):
                with self.env.cr.savepoint():
                    attack(env)
        self._assert_untouched(rec, item, before)
        # followers stay open to whoever the access lines allow (not a field of the request)
        env['pb.remote.work'].browse(rec.id).message_subscribe(partner_ids=self.hr_user.partner_id.ids)

    def test_v03_the_feature_itself_still_works(self):
        """Approval with the abroad ticks, send back and send again, HR's
        cancel (and its message), withdraw: all through the feature."""
        rec = self.abroad_request()
        self.decide(rec, self.mgr_user, 'return')
        rec.invalidate_recordset()
        self.assertEqual(rec.state, 'draft')
        again = self.env['pb.me.remote'].with_user(self.emp_user).send(
            self.emp, self.abroad(self.env.ref('base.th'), other_item='DEMO screen'), draft=rec)
        self.assertEqual((again, again.state, again.item_ids.name), (rec, 'submitted', 'DEMO screen'))
        self.decide(rec, self.mgr_user)
        self.decide(rec, self.head_user, abroad_ok=True, equipment_ok=True)
        rec.invalidate_recordset()
        self.assertEqual(rec.state, 'approved')
        self.assertEqual(rec.abroad_approved_by, self.head_user)
        hr = self.env['pb.remote.hr'].with_user(self.hr_user)
        hr.request_cancel(rec.id, 'DEMO plans changed')
        rec.invalidate_recordset()
        self.assertEqual((rec.state, rec.cancel_kind), ('cancelled', 'hr'))
        self.assertTrue(any('DEMO plans changed' in (m.body or '') for m in rec.message_ids))
        other = self.send(self.vals('2027-04-05', '2027-04-06'))
        self.env['pb.me.remote'].with_user(self.emp_user).withdraw(self.emp, other)
        self.assertEqual(other.state, 'cancelled')
        # the guard opens only inside the block
        with feature_writes():
            other.sudo().write({'return_note': 'DEMO'})
        with self.assertRaises(AccessError):
            other.sudo().write({'return_note': 'DEMO again'})

    # ------------------------------------------------------- 2. private words
    def _detail(self, user, rec, scope):
        Inbox = self.env['pb.approval.inbox'].with_user(user)
        data = Inbox.get_request(self.request_of(rec).id, scope=scope)
        detail = data.get('detail') or {}
        heads = [r['head'] for r in detail.get('rows') or []]
        chips = [c['label'] for c in detail.get('chips') or []]
        return heads, chips

    def test_v04_why_phone_and_address_only_for_the_people_who_decide(self):
        rec = self.abroad_request()
        private = {'Why', 'Address while away'}
        # the manager is seated: everything
        heads, chips = self._detail(self.mgr_user, rec, 'me')
        self.assertTrue(private <= set(heads), heads)
        self.assertIn('Phone', chips)
        # the CEO is not on this route (the country head decides): through
        # "My team" the request, its place, dates and equipment, never the
        # three private answers
        heads, chips = self._detail(self.ceo_user, rec, 'team')
        self.assertFalse(private & set(heads), heads)
        self.assertNotIn('Phone', chips)
        self.assertIn('DEMO projector', heads)
        self.assertIn('Where', chips)
        # HR of the company reads them all
        hr_detail = rec.with_user(self.hr_mgr_user)._approval_detail(self.request_of(rec))
        self.assertTrue(private <= {r['head'] for r in hr_detail['rows']}, hr_detail)
        # a cover seated in the manager's place, while their hand-over runs,
        # reads them too (the engine seats a cover when the step opens)
        self.env['biz.approval.delegation'].sudo().create({
            'company_id': self.company.id, 'principal_user_id': self.mgr_user.id,
            'delegate_user_id': self.standin_user.id, 'reason': 'DEMO away',
            'date_to': fields.Date.context_today(self.env['res.users']) + timedelta(days=3)})
        seat = self.active_step(rec).seat_ids[:1]
        with engine_writes():
            seat.write({'acting_user_id': self.standin_user.id})
        rec.invalidate_recordset()
        self.assertTrue(rec._rw_private_ok(self.request_of(rec)) is True)
        self.assertTrue(rec.with_user(self.standin_user)._rw_private_ok(self.request_of(rec)))
        self.assertFalse(rec.with_user(self.ceo_user)._rw_private_ok(self.request_of(rec)))
        self.assertTrue(rec.with_user(self.emp_user)._rw_private_ok(self.request_of(rec)))

    # --------------------------------------------------- 4. the edit number
    def test_v05_the_edit_number_catches_a_stale_save_in_the_same_second(self):
        hr = self.env['pb.remote.hr'].with_user(self.hr_mgr_user)
        first = hr.rules_load(self.policy.id)['values']['revision']
        # the arrangements list alone moves the number on
        saved = hr.rules_save(self.policy.id, {'arrangements': [
            {'employee_id': self.other.id, 'note': 'DEMO', 'date_to': ''}]}, first)
        second = saved['values']['revision']
        self.assertEqual(int(second), int(first) + 1)
        # a screen still holding the first number is refused, even at once
        with self.assertRaisesRegex(UserError, 'Someone else changed these rules'):
            hr.rules_save(self.policy.id, {'days_per_year': 30}, first)
        self.assertNotEqual(self.policy.days_per_year, 30)
        third = hr.rules_save(self.policy.id, {'days_per_year': 30}, second)['values']['revision']
        self.assertEqual(self.policy.days_per_year, 30)
        # stop and start move it on too
        stopped = hr.rules_stop(self.policy.id, third)['values']['revision']
        self.assertEqual(int(stopped), int(second) + 2)

    # ------------------------------------------------------- 5. other company
    def test_v06_arrangement_rows_stay_in_the_users_companies(self):
        Row = self.env['pb.remote.policy.exception']
        theirs = self.env['pb.remote.policy'].create({
            'name': 'DEMO other rules', 'company_id': self.company2.id, 'country_id': self.vn.id,
            'home_city': 'DEMO Elsewhere', 'home_tz': 'Asia/Ho_Chi_Minh'})
        mine = Row.create({'policy_id': self.policy.id, 'employee_id': self.other.id})
        own = Row.create({'policy_id': theirs.id, 'employee_id': self.stranger.id})
        other_hr = self.env(user=self.other_hr_user)['pb.remote.policy.exception']
        with self.assertRaises(AccessError):
            other_hr.create({'policy_id': self.policy.id, 'employee_id': self.emp.id})
        with self.assertRaises(AccessError):
            other_hr.browse(mine.id).write({'note': 'DEMO'})
        with self.assertRaises(AccessError):
            other_hr.browse(own.id).write({'policy_id': self.policy.id})
        with self.assertRaises(AccessError):
            other_hr.browse(mine.id).unlink()
        with self.assertRaises(AccessError):
            # their own rules, someone of the other company
            other_hr.create({'policy_id': theirs.id, 'employee_id': self.emp.id})
        # their own rows still work
        other_hr.browse(own.id).write({'note': 'DEMO fine'})
        self.assertEqual(own.note, 'DEMO fine')
        # the rules themselves cannot be moved into another company either
        # (no rules change company at all since the third check)
        with self.assertRaises(UserError):     # AccessError is a UserError too
            self.env(user=self.other_hr_user)['pb.remote.policy'].browse(theirs.id).write(
                {'company_id': self.company.id})

    # -------------------------------------------------------- 6. closed page
    def test_v07_closed_page_keeps_the_list(self):
        rec = self.send(self.vals())
        self.policy.in_use = False
        Me = self.env['pb.me.remote'].with_user(self.emp_user)
        page = Me.page(self.emp, Me.form_values({}))
        self.assertTrue(page['closed'])
        row = page['rows'][0]
        self.assertTrue(row['can_withdraw'])
        self.assertFalse(row['can_again'] or row['can_change'])
        self.assertTrue(Me.with_user(self.emp_user).visible_for_user())
        Me.withdraw(self.emp, rec)
        self.assertEqual(rec.state, 'cancelled')
        # nobody without rules and without requests
        self.assertFalse(self.env['pb.me.remote'].with_user(self.other_user).visible_for_user())

    # ---------------------------------------------------------- 7. the screens
    def test_v08_screen_data(self):
        rec = self.abroad_request()
        hr = self.env['pb.remote.hr'].with_user(self.hr_mgr_user)
        detail = hr.request_detail(rec.id)
        self.assertNotIn('/', detail['tz'])
        self.assertIn('Bangkok (UTC+07:00)', detail['tz'])
        self.assertTrue(next(s for s in detail['steps'] if s['notify'])['names'])
        bad = 'The screen sent something this cannot read'
        for call in (lambda: hr.requests_page('nonsense'), lambda: hr.requests_page({}, 'x'),
                     lambda: hr.requests_export(['x']),
                     lambda: hr.rules_preview(self.policy.id, 'x', {}),
                     lambda: hr.rules_preview(self.policy.id, {}, ['x']),
                     lambda: hr.rules_preview(self.policy.id, {}, {'employee_id': 'x'}),
                     lambda: hr.rules_save(self.policy.id, 'x'),
                     lambda: hr.rules_save(self.policy.id, {'arrangements': 'x'}),
                     lambda: hr.rules_save(self.policy.id, {'arrangements': [7]}),
                     lambda: hr.rules_save(self.policy.id, {'arrangements': [{'employee_id': 'x'}]}),
                     lambda: hr.rules_save(self.policy.id, {'leadership': 5})):
            with self.assertRaisesRegex(UserError, bad):
                call()

    def test_v09_office_day_warning_for_other_working_hours(self):
        if 'payroll_country' not in self.env['hr.employee']._fields:
            self.skipTest('no country of work on this database')
        day = TODAY.replace(day=8)          # Friday 8 January 2027
        self.policy.write({'office_days_on': True, 'office_first_date': day, 'office_every_weeks': 1})
        self.company.resource_calendar_id = self.calendar
        self.holiday(day)
        # two covered people follow other hours without that holiday
        other_week = self.env['resource.calendar'].create({
            'name': 'DEMO rv other week', 'tz': 'Asia/Ho_Chi_Minh', 'company_id': self.company.id})
        (self.other | self.mgr).resource_calendar_id = other_week
        hr = self.env['pb.remote.hr'].with_user(self.hr_mgr_user)
        preview = hr.rules_preview(self.policy.id, {}, {})
        self.assertTrue(preview['office'][0]['skipped'])
        self.assertEqual(len(preview['office_warnings']), 1, preview['office_warnings'])
        self.assertIn('2 people', preview['office_warnings'][0])
        self.assertIn('8 Jan 2027', preview['office_warnings'][0])
        # with a sample person the list is theirs: no warning
        sample = hr.rules_preview(self.policy.id, {}, {'employee_id': self.emp.id})
        self.assertEqual(sample['office_warnings'], [])
        # everybody on the company's hours: no warning
        (self.other | self.mgr).resource_calendar_id = self.calendar
        self.assertEqual(hr.rules_preview(self.policy.id, {}, {})['office_warnings'], [])


# ===================================================================== RPC
@tagged('post_install', '-at_install')
class TestRemoteReviewRpc(ReviewFixtures, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        pin_dbfilter(cls)
        cls._review_setup('rvh')

    def setUp(self):
        super().setUp()
        self._rw_today()

    def rpc(self, model, method, args, kwargs=None):
        return self.make_jsonrpc_request('/web/dataset/call_kw/%s/%s' % (model, method), {
            'model': model, 'method': method, 'args': args, 'kwargs': kwargs or {}})

    def test_r01_rpc_cannot_change_a_request(self):
        rec = self.abroad_request()
        item = rec.item_ids
        th = self.env.ref('base.th')
        calls = [
            ('pb.remote.work', 'write', [[rec.id], {'state': 'approved'}]),
            ('pb.remote.work', 'write', [[rec.id], {'date_to': '2027-03-31'}]),
            ('pb.remote.work', 'write', [[rec.id], {'abroad_approved_by': 2}]),
            ('pb.remote.work', 'write', [[rec.id], {'item_ids': [[0, 0, {'name': 'DEMO laptop'}]]}]),
            ('pb.remote.work', 'write', [[rec.id], {'item_ids': [[1, item.id, {'name': 'DEMO x'}]]}]),
            ('pb.remote.work', 'write', [[rec.id], {'item_ids': [[2, item.id, 0]]}]),
            ('pb.remote.work', 'create', [{'employee_id': self.emp.id, 'company_id': self.company.id,
                                           'policy_id': self.policy.id, 'state': 'approved',
                                           'date_from': '2027-05-03', 'date_to': '2027-05-04',
                                           'place_kind': 'abroad', 'country_id': th.id, 'city': 'DEMO'}]),
            ('pb.remote.work.item', 'create', [{'request_id': rec.id, 'name': 'DEMO laptop'}]),
            ('pb.remote.work.item', 'write', [[item.id], {'name': 'DEMO x'}]),
            ('pb.remote.work.item', 'unlink', [[item.id]]),
            ('pb.remote.work', 'unlink', [[rec.id]]),
        ]
        for user in (self.hr_user, self.hr_mgr_user, self.admin_user):
            self.authenticate(user.login, user.login)
            for model, method, args in calls:
                ctx = {'pb_remote_feature': True}       # a context key opens nothing
                with self.assertRaises(JsonRpcException, msg='%s %s.%s' % (user.login, model, method)) as caught:
                    self.rpc(model, method, args, {'context': ctx})
                self.assertIn('AccessError', str(caught.exception))
        rec.invalidate_recordset()
        item.invalidate_recordset()
        self.assertEqual((rec.state, rec.date_to.isoformat(), rec.abroad_approved_by.id, item.name,
                          len(rec.item_ids)), ('submitted', '2027-03-05', False, 'DEMO projector', 1))
        # HR still reads it, and HR's own screen still works over RPC
        self.authenticate(self.hr_user.login, self.hr_user.login)
        self.assertEqual(self.rpc('pb.remote.work', 'read', [[rec.id], ['state']])[0]['state'], 'submitted')
        self.assertEqual(self.rpc('pb.remote.hr', 'request_detail', [rec.id])['id'], rec.id)

    def test_r02_rpc_arrangement_rows_of_another_company(self):
        theirs = self.env['pb.remote.policy'].create({
            'name': 'DEMO other rules', 'company_id': self.company2.id, 'country_id': self.vn.id,
            'home_city': 'DEMO Elsewhere', 'home_tz': 'Asia/Ho_Chi_Minh'})
        mine = self.env['pb.remote.policy.exception'].create(
            {'policy_id': self.policy.id, 'employee_id': self.other.id})
        own = self.env['pb.remote.policy.exception'].create(
            {'policy_id': theirs.id, 'employee_id': self.stranger.id})
        self.authenticate(self.other_hr_user.login, self.other_hr_user.login)
        M = 'pb.remote.policy.exception'
        for args, method in (([{'policy_id': self.policy.id, 'employee_id': self.emp.id}], 'create'),
                             ([[mine.id], {'note': 'DEMO'}], 'write'),
                             ([[own.id], {'policy_id': self.policy.id}], 'write'),
                             ([[mine.id]], 'unlink')):
            for ctx in ({}, {'allowed_company_ids': [self.company.id]}):
                with self.assertRaises(JsonRpcException, msg='%s %s' % (method, ctx)):
                    self.rpc(M, method, args, {'context': ctx})
        self.assertTrue(mine.exists())
        self.assertEqual((own.policy_id, mine.note), (theirs, False))
        # their own rules: fine
        self.rpc(M, 'write', [[own.id], {'note': 'DEMO fine'}])
        own.invalidate_recordset()
        self.assertEqual(own.note, 'DEMO fine')


# ===================================================================== pages
@tagged('post_install', '-at_install')
class TestRemoteReviewPages(ReviewFixtures, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        pin_dbfilter(cls)
        cls._review_setup('rvp')

    def setUp(self):
        super().setUp()
        self._rw_today()
        # the server's retries wait 0 seconds in these tests
        self.startPatcher(patch('odoo.service.model.random.uniform', return_value=0.0))

    def _post(self, url, data):
        data = dict(data, csrf_token=http.Request.csrf_token(self))
        return self.url_open(url, data=data, timeout=120)

    def _form(self, **kw):
        data = {k: v for k, v in self.vals(**kw).items() if k != 'asset_ids'}
        data['cost_ack'] = '1' if data.pop('cost_ack') else ''
        data['action'] = 'send'
        return data

    def _text(self, response):
        return (response.text or '').replace('&#39;', "'").replace('&amp;', '&')

    def _busy_send(self, fail_times):
        """Make `send` clash ``fail_times`` times (a real serialization
        failure from the database), then really send."""
        calls = []
        original = PbMeRemote.send

        def send(self_, emp, vals, draft=None):
            calls.append(1)
            if len(calls) <= fail_times:
                self_.env.cr.execute("DO $$ BEGIN RAISE EXCEPTION 'DEMO busy' "
                                     "USING ERRCODE = 'serialization_failure'; END $$")
            return original(self_, emp, vals, draft=draft)
        self.startPatcher(patch.object(PbMeRemote, 'send', send))
        return calls

    def test_p01_busy_after_the_last_try_gives_the_form_back(self):
        calls = self._busy_send(99)
        self.authenticate(self.emp_user.login, self.emp_user.login)
        response = self._post('/my/work/remote', self._form(purpose='DEMO typed words'))
        self.assertEqual(response.status_code, 200)
        text = self._text(response)
        self.assertIn('Please try again', text)
        self.assertIn('DEMO typed words', text, 'what they typed is still there')
        self.assertEqual(len(calls), 5, 'every one of the server\'s tries ran')
        self.assertFalse(self.env['pb.remote.work'].sudo().search([('employee_id', '=', self.emp.id)]))

    def test_p02_a_clash_the_retries_solve_is_never_shown(self):
        calls = self._busy_send(2)
        self.authenticate(self.emp_user.login, self.emp_user.login)
        response = self._post('/my/work/remote', self._form())
        self.assertIn('done=sent', response.url)
        self.assertNotIn('Please try again', self._text(response))
        self.assertEqual(len(calls), 3)
        self.assertEqual(len(self.env['pb.remote.work'].sudo().search([('employee_id', '=', self.emp.id)])), 1)

    def test_p03_rules_stopped_the_list_stays_and_withdraw_works(self):
        rec = self.send(self.vals())
        self.policy.in_use = False
        self.authenticate(self.emp_user.login, self.emp_user.login)
        page = self.url_open('/my/work/remote', timeout=60)
        self.assertEqual(page.status_code, 200)
        text = self._text(page)
        self.assertIn('New requests are closed', text)
        self.assertNotIn('value="send"', text)
        self.assertIn('/my/work/remote/%s/withdraw' % rec.id, text)
        self.assertIn('href="/my/work/remote"', self._text(self.url_open('/my/home', timeout=60)),
                      'the tile and pill stay for someone with requests')
        before = self.env['pb.remote.work'].sudo().search_count([])
        sent = self._post('/my/work/remote', self._form(d1='2027-04-05', d2='2027-04-06'))
        self.assertIn('New remote work requests are closed for you', self._text(sent))
        self.assertEqual(self.env['pb.remote.work'].sudo().search_count([]), before)
        done = self._post('/my/work/remote/%s/withdraw' % rec.id, {})
        self.assertIn('done=withdrawn', done.url)
        rec.invalidate_recordset()
        self.assertEqual(rec.state, 'cancelled')

    def test_p04_moved_to_another_country(self):
        if 'payroll_country' not in self.env['hr.employee']._fields:
            self.skipTest('no country of work on this database')
        rec = self.send(self.vals())
        self.emp.payroll_country = 'ID'
        self.authenticate(self.emp_user.login, self.emp_user.login)
        text = self._text(self.url_open('/my/work/remote', timeout=60))
        self.assertIn('New requests are closed', text)
        self.assertIn('/my/work/remote/%s/withdraw' % rec.id, text)

    def test_p05_no_ess_in_the_tab_title(self):
        self.authenticate(self.emp_user.login, self.emp_user.login)
        for url in ('/my/work/remote', '/my/work/remote?change=999999'):
            text = self._text(self.url_open(url, timeout=60))
            title = re.search(r'<title>(.*?)</title>', text, re.S)
            self.assertTrue(title)
            self.assertNotIn('ESS', title.group(1))


# ============================================================ same instant
@tagged('post_install', '-at_install')
class TestRemoteRulesSaveRace(BaseCase):
    """Two saves of the rules screen at the same instant, from the same
    loaded screen, on two real connections: one saves, one is told someone
    else changed the rules."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from odoo.tests.common import get_db_name
        cls.dbname = get_db_name()
        cls.reg = Registry(cls.dbname)

    def setUp(self):
        super().setUp()
        reg = self.reg
        self.startPatcher(patch.object(environments, 'Registry',
                                       lambda name: reg if name == reg.db_name else Registry(name)))
        self.startPatcher(patch('odoo.service.model.random.uniform', return_value=0.0))
        tag = 'save%s' % uuid.uuid4().hex[:6]
        cr = db_connect(self.dbname).cursor()
        try:
            env = self._env(cr)
            company = env['res.company'].create({'name': 'DEMO %s Co' % tag})
            people = env['hr.employee'].create([{'name': 'DEMO %s %s' % (tag, n), 'company_id': company.id}
                                                for n in (1, 2)])
            pol = env['pb.remote.policy'].create({
                'name': 'DEMO %s rules' % tag, 'company_id': company.id, 'country_id': env.ref('base.vn').id,
                'home_city': 'DEMO City', 'home_tz': 'Asia/Ho_Chi_Minh'})
            self.ids = {'policy': pol.id, 'people': people.ids, 'company': company.id}
            cr.commit()
        finally:
            cr.close()
        self.addCleanup(self._cleanup)

    def _env(self, cr):
        cr.transaction = Transaction(self.reg)
        ctx = {'allowed_company_ids': [self.ids['company']]} if getattr(self, 'ids', None) else {}
        return api.Environment(cr, SUPERUSER_ID, ctx)

    def _cleanup(self):
        cr = db_connect(self.dbname).cursor()
        try:
            env = self._env(cr)
            env['pb.remote.policy'].browse(self.ids['policy']).unlink()
            env['hr.employee'].browse(self.ids['people']).write({'active': False})
            cr.commit()
        finally:
            cr.close()

    def test_t01_two_saves_at_the_same_instant(self):
        barrier = threading.Barrier(2)
        out, lock = [], threading.Lock()

        def run(person_id):
            cr = db_connect(self.dbname).cursor()
            try:
                env = self._env(cr)
                hr = env['pb.remote.hr']
                revision = hr.rules_load(self.ids['policy'])['values']['revision']   # snapshot
                barrier.wait(timeout=60)
                try:
                    retrying(lambda: hr.rules_save(self.ids['policy'], {'arrangements': [
                        {'employee_id': person_id, 'note': 'DEMO', 'date_to': ''}]}, revision), env)
                    result = ('ok', '')
                except UserError as exc:
                    cr.rollback()
                    result = ('refused', str(exc.args[0]))
            except Exception as exc:   # noqa: BLE001
                result = ('error', repr(exc))
            finally:
                cr.close()
            with lock:
                out.append(result)

        threads = [threading.Thread(target=run, args=(pid,)) for pid in self.ids['people']]
        for t in threads:
            t.start()
        for t in threads:
            t.join(120)
        self.assertFalse([r for r in out if r[0] == 'error'], out)
        self.assertEqual(sorted(r[0] for r in out), ['ok', 'refused'], out)
        self.assertIn('Someone else changed these rules', [r[1] for r in out if r[0] == 'refused'][0])
        cr = db_connect(self.dbname).cursor()
        try:
            pol = self._env(cr)['pb.remote.policy'].browse(self.ids['policy'])
            self.assertEqual(len(pol.office_exception_ids), 1)
            self.assertEqual(pol.edit_version, 1)
        finally:
            cr.close()
