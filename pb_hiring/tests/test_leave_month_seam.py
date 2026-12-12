# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P3 — Calendar › Leave calendar shows Time Off's Month view through
a registry category, with no dependency either way (ruling A9).

Static checks: the category literal here is the one Time Off registers, the
lens falls back to the old leave-only calendar when Time Off is absent, and
the lens keeps its label.
"""
import re
from pathlib import Path

from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged

ROOT = Path(__file__).resolve().parents[1]


@tagged('post_install', '-at_install')
class TestLeaveMonthSeam(TransactionCase):

    def _js(self):
        return (ROOT / 'static' / 'src' / 'js' / 'shared_calendar.js').read_text()

    def test_the_category_literal_matches_time_off(self):
        mine = self._js()
        m = re.search(r'const LEAVE_MONTH_VIEW = "([^"]+)"', mine)
        self.assertTrue(m, 'the Calendar names the category by its literal')
        timeoff = get_module_path('pb_timeoff')
        if not timeoff:
            self.skipTest('Time Off is not in this addons path')
        theirs = Path(timeoff, 'static', 'src', 'js', 'leave_month.js').read_text()
        self.assertIn('export const LEAVE_MONTH_VIEW = "%s"' % m.group(1), theirs)

    def test_without_time_off_the_lens_is_as_before(self):
        mine = self._js()
        self.assertIn('views.contains("default") ? views.get("default") : null', mine)
        self.assertIn('Component: SharedCalendar, props: { leaveOnly: true } }', mine)
        self.assertIn('label: _t("Leave calendar")', mine)
        self.assertIn('leaveLens(),', mine)
        manifest = (ROOT / '__manifest__.py').read_text()
        self.assertNotIn("'pb_timeoff'", manifest, 'no dependency on Time Off (ruling A9)')

    def test_a_leave_opens_read_only_when_time_off_is_there(self):
        """TIMEOFF2 P5 (ruling A21): Calendar › Leave calendar opens a request
        to read it — no Save / Discard (a form the web client opens
        read-only: edit="0")."""
        view = self.env.ref('pb_timeoff.hr_leave_view_form_read_only', raise_if_not_found=False)
        if not view or 'hr.leave' not in self.env:
            self.skipTest('Time Off is not installed here')
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'TF5 Calendar reader', 'login': 'tf5.calreader@example.invalid',
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        emp = self.env['hr.employee'].create({'name': 'TF5 Calendar reader', 'user_id': user.id})
        kind = self.env['hr.leave.type'].create({'name': 'TF5 Free day', 'requires_allocation': False,
                                                 'leave_validation_type': 'no_validation'})
        leave = self.env['hr.leave'].with_context(mail_create_nolog=True).create({
            'employee_id': emp.id, 'holiday_status_id': kind.id,
            'request_date_from': '2030-01-07', 'request_date_to': '2030-01-07'})
        act = self.env['pb.shared.calendar'].with_user(user).open_record('leave:%s' % leave.id)
        self.assertEqual(act['views'][0][0], view.id)
        arch = self.env['hr.leave'].with_user(user).get_view(view.id, 'form')['arch']
        self.assertRegex(arch, r'<form[^>]* edit="0"')
