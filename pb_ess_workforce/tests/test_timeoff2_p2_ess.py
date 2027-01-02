# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P2 — the employee's own request form (handover §8 T1, T5).

T1: the request values the employee form builds are identical before and
after the shared builder moved into pb_timeoff (``_old_vals`` below is the
pre-P2 code, verbatim, minus its guards). T5: the panel's additions, and owner
ruling O7 — teammates by NAME and DATES only, approved leave only, same
department only.
"""

import json
from datetime import date, timedelta

from odoo import _
from odoo.exceptions import UserError
from odoo.tests.common import tagged

from odoo.addons.pb_timeoff.models.hr_leave_approval import ENGINE_APPLY

from .common import EssWorkforceCase


def _old_vals(env, emp, leave_type, df, dt, period_from=None, period_to=None,
              hour_from=None, hour_to=None):
    """``pb.ess.workforce._leave_vals`` before TIMEOFF2 P2 — the unit part,
    unchanged (the type / date guards in front of it are unchanged code)."""
    ess = env['pb.ess.workforce']
    unit = leave_type.request_unit or 'day'
    pf = (period_from or '').strip().lower()
    pt = (period_to or '').strip().lower()
    hf, ht = (hour_from or '').strip(), (hour_to or '').strip()
    vals = {'employee_id': emp.id, 'holiday_status_id': leave_type.id,
            'request_date_from': df, 'request_date_to': dt}
    if unit == 'half_day':
        if df == dt:
            part = pf if pf in ('am', 'pm') else 'full'
            vals['request_date_from_period'] = 'pm' if part == 'pm' else 'am'
            vals['request_date_to_period'] = 'am' if part == 'am' else 'pm'
        else:
            if pf == 'am':
                raise UserError('first')
            if pt == 'pm':
                raise UserError('last')
            vals['request_date_from_period'] = 'pm' if pf == 'pm' else 'am'
            vals['request_date_to_period'] = 'am' if pt == 'am' else 'pm'
    elif unit == 'hour':
        if df != dt:
            raise UserError('one day')
        start, end = ess._parse_hour(hf), ess._parse_hour(ht)
        if start is None or end is None:
            raise UserError('times')
        if start >= end:
            raise UserError('order')
        vals['request_hour_from'] = start
        vals['request_hour_to'] = end
    else:
        if pf in ('am', 'pm') or pt in ('am', 'pm') or hf or ht:
            raise UserError('whole')
    return vals


@tagged('post_install', '-at_install', 'timeoff2')
class TestTimeoff2P2Ess(EssWorkforceCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Type = cls.env['hr.leave.type'].sudo()
        cls.t_day = Type.create({'name': 'TF2P2E Days', 'requires_allocation': True,
                                 'leave_validation_type': 'hr', 'request_unit': 'day',
                                 'allocation_validation_type': 'hr', 'company_id': cls.company.id})
        cls.t_half = Type.create({'name': 'TF2P2E Halves', 'requires_allocation': False,
                                  'leave_validation_type': 'hr', 'request_unit': 'half_day',
                                  'company_id': cls.company.id})
        cls.t_hour = Type.create({'name': 'TF2P2E Hours', 'requires_allocation': False,
                                  'leave_validation_type': 'hr', 'request_unit': 'hour',
                                  'company_id': cls.company.id})
        cls.t_secret = Type.create({'name': 'TF2P2E Private matter', 'requires_allocation': False,
                                    'leave_validation_type': 'hr', 'request_unit': 'day',
                                    'company_id': cls.company.id})
        for t in (cls.t_day, cls.t_half, cls.t_hour, cls.t_secret):
            t.write({'country_id': False, 'pb_policy_country_id': False})
        Dept = cls.env['hr.department'].sudo()
        cls.dept = Dept.create({'name': 'TF2P2E Team', 'company_id': cls.company.id})
        cls.dept2 = Dept.create({'name': 'TF2P2E Other', 'company_id': cls.company.id})
        cls.emp_a.sudo().write({'department_id': cls.dept.id})
        Emp = cls.env['hr.employee'].sudo()
        cls.mate = Emp.create({'name': 'TF2P2E Mate', 'company_id': cls.company.id,
                               'department_id': cls.dept.id, 'tz': cls.tz})
        cls.waiter = Emp.create({'name': 'TF2P2E Waiter', 'company_id': cls.company.id,
                                 'department_id': cls.dept.id, 'tz': cls.tz})
        cls.far = Emp.create({'name': 'TF2P2E Far', 'company_id': cls.company.id,
                              'department_id': cls.dept2.id, 'tz': cls.tz})
        alloc = cls.env['hr.leave.allocation'].sudo().create({
            'name': 'TF2P2E grant', 'employee_id': cls.emp_a.id,
            'holiday_status_id': cls.t_day.id, 'number_of_days': 6,
            'allocation_type': 'regular', 'date_from': date.today() - timedelta(days=60)})
        if alloc.state != 'validate':
            alloc.action_approve()
        anchor = date.today() + timedelta(days=21)
        cls.mon = anchor - timedelta(days=anchor.weekday())

    def _leave(self, emp, kind, start, end, state, note='TF2P2E secret reason'):
        lv = self.env['hr.leave'].sudo().with_context(
            leave_skip_state_check=True, mail_create_nolog=True).create({
                'employee_id': emp.id, 'holiday_status_id': kind.id,
                'request_date_from': start, 'request_date_to': end, 'name': note})
        if state != lv.state:
            lv.with_context(**{ENGINE_APPLY: True}).write({'state': state})
        return lv

    # ================================================================== T1
    def test_t1_builder_parity_on_every_employee_form_case(self):
        ess = self._as(self.user_a)
        d, d2 = self.mon, self.mon + timedelta(days=2)
        cases = [
            (self.t_day, d, d, {}),
            (self.t_day, d, d2, {}),
            (self.t_day, d, d, {'period_from': 'full', 'period_to': 'full', 'hour_from': '', 'hour_to': ''}),
            (self.t_day, d, d, {'period_from': 'am'}),
            (self.t_day, d, d, {'hour_from': '09:00', 'hour_to': '11:00'}),
            (self.t_half, d, d, {}),
            (self.t_half, d, d, {'period_from': 'am'}),
            (self.t_half, d, d, {'period_from': 'pm'}),
            (self.t_half, d, d, {'period_from': 'full'}),
            (self.t_half, d, d2, {}),
            (self.t_half, d, d2, {'period_from': 'pm', 'period_to': 'am'}),
            (self.t_half, d, d2, {'period_from': 'full', 'period_to': 'am'}),
            (self.t_half, d, d2, {'period_from': 'am'}),
            (self.t_half, d, d2, {'period_to': 'pm'}),
            (self.t_hour, d, d, {'hour_from': '09:00', 'hour_to': '11:30'}),
            (self.t_hour, d, d, {'hour_from': '13:00', 'hour_to': '16:00'}),
            (self.t_hour, d, d, {}),
            (self.t_hour, d, d, {'hour_from': '11:00', 'hour_to': '09:00'}),
            (self.t_hour, d, d, {'hour_from': '10:00', 'hour_to': '10:00'}),
            (self.t_hour, d, d2, {'hour_from': '09:00', 'hour_to': '11:00'}),
            (self.t_hour, d, d, {'hour_from': '25:00', 'hour_to': '26:00'}),
        ]
        for lt, a, b, kw in cases:
            try:
                old = _old_vals(self.env, self.emp_a, lt, a, b, **kw)
            except UserError:
                old = None
            try:
                new, _type = ess._leave_vals(self.emp_a.sudo(), lt.id, a.isoformat(), b.isoformat(),
                                             note='x', **kw)
                new = {k: v for k, v in new.items() if k != 'name'}
            except UserError:
                new = None
            self.assertEqual(new, old, (lt.name, a, b, kw))

    # ================================================================== T5
    def test_t5_old_keys_unchanged_and_the_additions(self):
        ess = self._as(self.user_a)
        start, end = self.mon, self.mon + timedelta(days=1)
        pv = ess.preview_leave(self.t_day.id, start.isoformat(), end.isoformat())
        for key in ('ok', 'error', 'amount', 'unit', 'amount_label', 'counted', 'left_before',
                    'after', 'after_label', 'over', 'blocked', 'warning', 'needs_document'):
            self.assertIn(key, pv)
        self.assertNotIn('_vals', pv)
        self.assertNotIn('_type', pv)
        self.assertEqual((pv['amount'], pv['after'], pv['after_label']),
                         (2, 4, 'After this request: 4 days left'))
        self.assertEqual(pv['ledger']['left'], 6)
        self.assertEqual(pv['left_after'], 4)
        self.assertEqual(pv['left_if_waiting_after'], 4)
        self.assertFalse(pv['clash'])
        self.assertTrue(pv['team']['has_department'])
        self.assertIsInstance(pv['skipped'], list)
        json.dumps(pv)

    def test_t5_team_is_names_and_dates_only(self):
        day = self.mon
        self._leave(self.mate, self.t_secret, day, day, 'validate')
        self._leave(self.waiter, self.t_secret, day, day, 'confirm')
        self._leave(self.far, self.t_secret, day, day, 'validate')
        pv = self._as(self.user_a).preview_leave(self.t_day.id, day.isoformat(), day.isoformat())
        team = pv['team']
        self.assertEqual([p['name'] for p in team['people']], ['TF2P2E Mate'],
                         'approved leave of the same department only')
        for person in team['people']:
            self.assertEqual(set(person), {'name', 'dates'})
        blob = json.dumps(team)
        for leak in ('TF2P2E Private matter', 'TF2P2E secret reason', 'validate', 'approved',
                     'avatar', '"id"', 'TF2P2E Waiter', 'TF2P2E Far'):
            self.assertNotIn(leak, blob)

    def test_t5_clash_on_my_own_form(self):
        day = self.mon + timedelta(days=1)
        self._leave(self.emp_a, self.t_secret, day, day, 'confirm', note='mine')
        pv = self._as(self.user_a).preview_leave(self.t_day.id, self.mon.isoformat(),
                                                 (self.mon + timedelta(days=2)).isoformat())
        self.assertTrue(pv['clash'])
        self.assertTrue(pv['clash']['label'].startswith('You already have leave on'))

    def test_t5_kind_cards_on_the_page_data(self):
        data = self._as(self.user_a).get_my_leave()
        by = {t['name']: t for t in data['types']}
        self.assertEqual(by['TF2P2E Days']['left'], 6)
        self.assertEqual(by['TF2P2E Days']['sub'], _('days left'))
        self.assertIsNone(by['TF2P2E Halves']['left'])
        self.assertEqual(by['TF2P2E Halves']['left_label'], '–')
