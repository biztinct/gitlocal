# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""Shared fixtures: a company of its own (so no holiday of the database leaks
into a count), a Monday-to-Friday calendar, and a small chain of DEMO people:

    CEO ── country head ── manager ── employee
              (HR is told; a stand-in may approve for the CEO)

"Today" is pinned to Monday 4 January 2027 in the person's zone."""

import re
from datetime import date, datetime, timedelta
from unittest.mock import patch

from odoo.tools import config

from odoo.addons.pb_remote_work.models import me_remote
from odoo.addons.pb_remote_work.models.remote_rules import PbRemoteRules

TODAY = date(2027, 1, 4)        # a Monday


def pin_dbfilter(cls):
    previous = config['dbfilter']
    config['dbfilter'] = '^%s$' % re.escape(cls.env.cr.dbname)
    cls.addClassCleanup(config.__setitem__, 'dbfilter', previous)


class RemoteFixtures:

    @classmethod
    def _rw_setup(cls, tag='rw'):
        env = cls.env
        cls.vn = env.ref('base.vn')
        cls.company = env['res.company'].create({
            'name': 'DEMO Remote %s Co' % tag, 'country_id': cls.vn.id,
            'currency_id': env.ref('base.VND').id})
        cls.calendar = env['resource.calendar'].create({
            'name': 'DEMO Remote %s week' % tag, 'tz': 'Asia/Ho_Chi_Minh',
            'company_id': cls.company.id})
        Users = env['res.users'].with_context(no_reset_password=True)
        internal = env.ref('base.group_user')
        portal = env.ref('base.group_portal')

        def user(key, share=False, groups=()):
            group_ids = [portal.id] if share else [internal.id] + [env.ref(g).id for g in groups]
            return Users.create({
                'name': 'DEMO %s %s' % (tag, key), 'login': 'p3rem_%s_%s' % (tag, key),
                'email': 'p3rem_%s_%s@example.invalid' % (tag, key),
                'password': 'p3rem_%s_%s' % (tag, key),   # stock pattern: password = login
                'company_id': cls.company.id, 'company_ids': [(6, 0, [cls.company.id])],
                'group_ids': [(6, 0, group_ids)]})

        def emp(key, login=None, parent=None, country='VN'):
            vals = {'name': 'DEMO %s %s' % (tag, key), 'company_id': cls.company.id,
                    'resource_calendar_id': cls.calendar.id,
                    'user_id': login.id if login else False,
                    'parent_id': parent.id if parent else False}
            if 'payroll_country' in env['hr.employee']._fields:
                vals['payroll_country'] = country
            return env['hr.employee'].create(vals)

        cls.ceo_user = user('ceo')
        cls.head_user = user('head')
        cls.mgr_user = user('mgr')
        cls.emp_user = user('emp', share=True)
        cls.hr_user = user('hr', groups=('hr.group_hr_user',))
        cls.standin_user = user('standin')
        cls.other_user = user('other', share=True)
        cls.ceo = emp('CEO', cls.ceo_user)
        cls.head = emp('Head', cls.head_user, cls.ceo)
        cls.mgr = emp('Manager', cls.mgr_user, cls.head)
        cls.emp = emp('Employee', cls.emp_user, cls.mgr)
        cls.other = emp('Other', cls.other_user, cls.mgr)
        cls.policy = env['pb.remote.policy'].create({
            'name': 'DEMO remote rules', 'company_id': cls.company.id,
            'country_id': cls.vn.id, 'home_city': 'DEMO City',
            'home_tz': 'Asia/Ho_Chi_Minh',
            'country_head_id': cls.head.id, 'ceo_id': cls.ceo.id,
            'ceo_standin_user_id': cls.standin_user.id,
            'hr_user_ids': [(6, 0, [cls.hr_user.id])],
            # P4: new rules start "not in use"; these tests need them in use
            'in_use': True,
        })

    def _rw_today(self):
        self.startPatcher(patch.object(PbRemoteRules, 'person_today',
                                       lambda self_, emp, pol: TODAY))
        self.startPatcher(patch.object(me_remote, 'LOCK_WAIT_MS', 300))

    # ------------------------------------------------------------ helpers
    def vals(self, d1='2027-03-01', d2='2027-03-05', **kw):
        out = {'place_kind': 'country', 'country_id': '', 'city': 'DEMO Town',
               'tz': '', 'date_from': d1, 'date_to': d2, 'purpose': 'DEMO project work',
               'contact_phone': '', 'contact_address': '', 'asset_ids': [],
               'other_item': '', 'cost_ack': True}
        out.update(kw)
        return out

    def abroad(self, country, d1='2027-03-01', d2='2027-03-05', **kw):
        base = {'place_kind': 'abroad', 'country_id': str(country.id), 'city': 'DEMO Place',
                'contact_phone': '+00 000', 'contact_address': 'DEMO address'}
        base.update(kw)
        return self.vals(d1, d2, **base)

    def evaluate(self, vals, emp=None):
        emp = emp or self.emp
        return self.env['pb.remote.rules'].evaluate(emp, self.policy, vals)

    def send(self, vals, emp=None):
        emp = emp or self.emp
        return self.env['pb.me.remote'].with_user(emp.user_id).send(emp, vals)

    def request_of(self, rec):
        rec.invalidate_recordset()
        return rec.approval_request_id

    def active_step(self, rec):
        return self.request_of(rec).step_ids.filtered(lambda s: s.status == 'active')[:1]

    def decide(self, rec, user, action='approve', **inputs):
        step = self.active_step(rec)
        engine = self.env['biz.approval.engine'].with_user(user)
        if inputs:
            engine = engine.with_context(approval_inputs=inputs)
        return engine.decide(self.request_of(rec).id, step.key, action,
                             'DEMO note' if action != 'approve' else None)

    def holiday(self, day, name='DEMO holiday'):
        """A public holiday on ``day``: local midnight to midnight in
        Asia/Ho_Chi_Minh (UTC+7), stored in UTC."""
        start = datetime(day.year, day.month, day.day) - timedelta(hours=7)
        times = {'date_from': start, 'date_to': start + timedelta(hours=23, minutes=59, seconds=59)}
        row = self.env['resource.calendar.leaves'].create(dict(
            times, name=name, company_id=self.company.id, calendar_id=self.calendar.id))
        # the leave app re-times a new holiday from the creating user's zone
        # to the calendar's; write the exact UTC times back
        row.write(times)
        return row
