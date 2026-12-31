# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""Approval Matrix P6 — Q05: time off on the engine.

The promise being tested is that the DEFAULT route says exactly what the leave
type already said. A type approved by the manager goes to the manager; one
approved by an officer goes to the HR lead; one approved by both goes to both,
in that order; and one approved by nobody never reaches a route at all,
because the time-off module approves it the moment it is created.
"""

from datetime import date, timedelta

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.pb_timeoff.models.hr_leave_approval import LEAVE_PROCESS_KEY


@tagged('post_install', '-at_install')
class TestLeaveApproval(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        internal = cls.env.ref('base.group_user')
        officer = cls.env.ref('hr_holidays.group_hr_holidays_user')

        cls.boss_user = Users.create({
            'name': 'Leave Boss', 'login': 'p6_leave_boss',
            'group_ids': [(6, 0, [internal.id])]})
        cls.hr_user = Users.create({
            'name': 'Leave Officer', 'login': 'p6_leave_officer',
            'group_ids': [(6, 0, [internal.id, officer.id])]})
        cls.staff_user = Users.create({
            'name': 'Leave Asker', 'login': 'p6_leave_staff',
            'group_ids': [(6, 0, [internal.id])]})
        # somebody a route can name who is not allowed to record time off at
        # all: not an officer, and nobody's leave manager
        cls.plain_user = Users.create({
            'name': 'Leave Bystander', 'login': 'p6_leave_plain',
            'group_ids': [(6, 0, [internal.id])]})

        Emp = cls.env['hr.employee']
        cls.boss = Emp.create({'name': 'Leave Boss',
                               'user_id': cls.boss_user.id,
                               'company_id': cls.company.id})
        cls.staff = Emp.create({
            'name': 'Leave Asker', 'user_id': cls.staff_user.id,
            'parent_id': cls.boss.id, 'leave_manager_id': cls.boss_user.id,
            'company_id': cls.company.id})

        cls.env['hr.leave']._approval_seed_default(cls.company)
        role = cls.env['biz.approval.role'].search(
            [('key', '=', 'hr_lead')], limit=1)
        cls.env['biz.approval.responsibility'].search([
            ('company_id', '=', cls.company.id),
            ('role_id', '=', role.id)]).write({'active': False})
        cls.env['biz.approval.responsibility'].create({
            'company_id': cls.company.id, 'role_id': role.id,
            'scope_key': '', 'scope_label': cls.company.name,
            'user_id': cls.hr_user.id})

    def _type(self, validation):
        return self.env['hr.leave.type'].create({
            'name': 'P6 %s' % validation,
            'requires_allocation': False,
            'leave_validation_type': validation,
            'company_id': self.company.id,
        })

    def _leave(self, leave_type, days=1):
        # a MONDAY next week: a leave has to fall on days the calendar says
        # are worked, or the time-off module refuses it before any route sees
        # it — and a fixed date in a test is a date that stops being the
        # future
        anchor = date.today() + timedelta(days=7)
        start = anchor - timedelta(days=anchor.weekday())
        return self.env['hr.leave'].with_user(self.staff_user).create({
            'holiday_status_id': leave_type.id,
            'employee_id': self.staff.id,
            'request_date_from': start,
            'request_date_to': start + timedelta(days=days - 1),
            'name': 'P6 time off',
        })

    # ==================================================================
    def test_q05a_a_manager_type_goes_to_the_manager_and_nobody_else(self):
        leave = self._leave(self._type('manager'))
        request = leave.approval_request_id
        self.assertTrue(request, 'confirming must send it in')
        included = request.step_ids.filtered('included')
        self.assertEqual(len(included), 1)
        self.assertEqual(included.seat_ids.acting_user_id, self.boss_user)

        leave.with_user(self.boss_user).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')
        self.assertEqual(request.state, 'applied')

    def test_approver_sees_the_translated_leave_kind(self):
        if not self.env['res.lang']._lang_get('vi_VN'):
            self.env['res.lang']._activate_lang('vi_VN')
        kind = self._type('manager')
        leave = self._leave(kind)
        kind.update_field_translations('name', {'vi_VN': 'Nghỉ ốm'})
        title = leave.sudo().with_context(lang='vi_VN')._approval_title(leave.approval_request_id)
        self.assertIn('Nghỉ ốm', title)
        self.assertIn(self.staff.name, title)

    def test_q05b_an_officer_type_goes_to_the_hr_lead(self):
        leave = self._leave(self._type('hr'))
        request = leave.approval_request_id
        included = request.step_ids.filtered('included')
        self.assertEqual(len(included), 1)
        self.assertEqual(included.seat_ids.acting_user_id, self.hr_user)

    def test_q05c_both_means_both_in_order(self):
        leave = self._leave(self._type('both'))
        request = leave.approval_request_id
        included = request.step_ids.filtered('included').sorted('sequence')
        self.assertEqual(len(included), 2)
        self.assertEqual(included[0].seat_ids.acting_user_id, self.boss_user)
        self.assertEqual(included[1].seat_ids.acting_user_id, self.hr_user)

        leave.with_user(self.boss_user).action_approve()
        leave.invalidate_recordset()
        self.assertNotEqual(leave.state, 'validate',
                            'one yes of two is not an approval')
        leave.with_user(self.hr_user).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')

    def test_q05d_a_refusal_refuses_the_leave(self):
        leave = self._leave(self._type('manager'))
        request = leave.approval_request_id
        leave.with_user(self.boss_user).action_refuse()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'refuse')
        self.assertEqual(request.state, 'rejected')

    def test_q05e_a_type_nobody_approves_never_reaches_a_route(self):
        leave = self._leave(self._type('no_validation'))
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate',
                         'the time-off module approves these itself')
        self.assertFalse(leave.approval_request_id,
                         'and nothing is asked of anybody')

    def test_q05f_the_routes_last_approver_records_the_leave(self):
        """LEAVESETUP P1 (ruling LS1): recording is not approving.

        Before, the person this route names — neither an officer nor anybody's
        leave manager — was refused by the time-off module itself, and the
        request sat at "approved but could not be carried out" naming them.
        Now the route is the authority: once the engine has completed the
        request and this person holds the approved seat on its last step, the
        leave is recorded for them (`_pb_records_completed_route`), still in
        their name. Deliberately rewritten from the old assertion.
        """
        role = self.env['biz.approval.role'].search(
            [('key', '=', 'hr_lead')], limit=1)
        self.env['biz.approval.responsibility'].search([
            ('company_id', '=', self.company.id),
            ('role_id', '=', role.id)]).write({'user_id': self.plain_user.id})

        leave = self._leave(self._type('hr'))
        request = leave.approval_request_id
        step = request.step_ids.filtered(lambda s: s.status == 'active')
        self.assertEqual(step.seat_ids.acting_user_id, self.plain_user)

        self.env['biz.approval.engine'].with_user(self.plain_user).decide(
            request.id, step.key, 'approve')
        request.invalidate_recordset()
        self.assertEqual(request.state, 'applied', request.block_reason)
        self.assertFalse(request.block_reason)
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')
        self.assertFalse(self.plain_user.has_group(
            'hr_holidays.group_hr_holidays_user'),
            'still nobody\'s officer: the route recorded it for them')

    def test_q05g_the_catalogue_row_and_the_facts(self):
        process = self.env['biz.approval.process']._by_key(LEAVE_PROCESS_KEY)
        self.assertEqual(process.model_name, 'hr.leave')
        caps = self.env['hr.leave']._approval_capabilities()
        for key in ('days', 'leave_type', 'is_unpaid',
                    'overlaps_payroll_cutoff', 'validation_type'):
            self.assertIn(key, caps['facts'])

    def test_q05h_a_leave_cannot_be_sent_in_twice(self):
        leave = self._leave(self._type('manager'))
        with self.assertRaises(UserError):
            self.env['biz.approval.engine'].submit(leave)

    def test_officer_shortening_then_cancellation_keeps_the_original_decisions(self):
        leave = self._leave(self._type('manager'), days=3)
        leave.with_user(self.boss_user).action_approve()
        leave = leave.sudo()
        route = leave.approval_request_id
        self.assertEqual(route.state, 'applied')
        decisions = route.decision_ids.ids
        office = self.env['pb.timeoff'].with_user(self.hr_user)
        monday = str(leave.request_date_from)
        for change in (dict(action='shorten', date_from=monday, date_to=monday), dict(action='cancel')):
            original = office._approved_facts(leave)
            preview = office.preview_approved_change(original, change)
            office.save_approved_change(original, change, 'Plans changed', preview)
            self.assertEqual(leave.approval_request_id, route)
            self.assertEqual(route.state, 'applied')
            self.assertEqual(route.decision_ids.ids, decisions)
        self.assertEqual(leave.state, 'cancel')
