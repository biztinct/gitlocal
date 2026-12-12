# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P5 — a balance correction made by HR lowers the employee's own
numbers exactly as it lowers the HR board: My Leave's tile, the kind card and
the live panel of the request form (stock's own reader), and the request the
form sends is refused when it needs the days that were taken away.
"""
from datetime import date, timedelta

from odoo.exceptions import ValidationError
from odoo.tests.common import tagged

from .common import EssWorkforceCase


@tagged('post_install', '-at_install', 'timeoff2')
class TestTimeoff2P5Ess(EssWorkforceCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.kind = cls.env['hr.leave.type'].sudo().create({
            'name': 'TF5E Annual', 'requires_allocation': True, 'leave_validation_type': 'hr',
            'request_unit': 'day', 'allocation_validation_type': 'hr', 'company_id': cls.company.id})
        cls.kind.write({'country_id': False, 'pb_policy_country_id': False})
        alloc = cls.env['hr.leave.allocation'].sudo().create({
            'name': 'TF5E grant', 'employee_id': cls.emp_a.id, 'holiday_status_id': cls.kind.id,
            'number_of_days': 6, 'allocation_type': 'regular',
            'date_from': date.today() - timedelta(days=60)})
        if alloc.state != 'validate':
            alloc.action_approve()
        cls.officer = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'TF5E Officer', 'login': 'tf5e.officer@example.invalid',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id,
                                  cls.env.ref('hr_holidays.group_hr_holidays_user').id])]})
        anchor = date.today() + timedelta(days=28)
        cls.mon = anchor - timedelta(days=anchor.weekday())

    def _correct(self, days):
        return self.env['pb.timeoff'].with_user(self.officer).with_context(
            allowed_company_ids=self.company.ids).change_balance(
                self.emp_a.id, self.kind.id, 'remove', days, 'TF5E correction')

    def test_my_leave_and_the_form_follow_a_correction(self):
        ess = self._as(self.user_a)
        before = next(b for b in ess.get_my_leave()['balances'] if b['id'] == self.kind.id)
        self.assertEqual(before['balance'], 6)
        self._correct(4)
        data = ess.get_my_leave()
        tile = next(b for b in data['balances'] if b['id'] == self.kind.id)
        self.assertEqual(tile['balance'], 2, 'the tile follows the correction')
        card = next(t for t in data['types'] if t['id'] == self.kind.id)
        self.assertEqual(card['left'], 2, 'the kind card follows it too')
        pv = ess.preview_leave(self.kind.id, self.mon.isoformat(), (self.mon + timedelta(days=1)).isoformat())
        self.assertEqual(pv['left_before'], 2, "stock's own reader on the form")
        self.assertEqual(pv['ledger']['left'], 2)
        self.assertEqual(pv['left_after'], 0)
        over = ess.preview_leave(self.kind.id, self.mon.isoformat(), (self.mon + timedelta(days=2)).isoformat())
        self.assertTrue(over['over'] or over['blocked'], over)
        with self.assertRaises(ValidationError):
            with self.env.cr.savepoint():
                self.env['hr.leave'].with_user(self.user_a).create({
                    'employee_id': self.emp_a.id, 'holiday_status_id': self.kind.id,
                    'request_date_from': self.mon, 'request_date_to': self.mon + timedelta(days=2)})
