# -*- coding: utf-8 -*-
"""APPROVALS P8 T7 — a leave request stuck on a manager with a portal login
moves on by itself once that manager can hold a seat.

What happened on the live databases: a manager whose only login is the
employee home could not hold a seat before they counted as a supervisor, so a
leave sent to them stopped at "No manager is recorded…". Here the manager is
the person's leave approver but has nobody reporting to them yet (so cannot
hold a seat); the leave is filed and sticks; the manager then gains a direct
report; the hourly job runs. The manager's seat is open, the leave's own
"asked to decide" list (pb_timeoff's mirror) names them, and they approve it
through the same method the employee-home approvals page calls.

Runs only where time off is on the engine (pb_timeoff) and a portal manager
without a seat is left out of a manager step (pb_updates) — both installed on
every Payobook database; skipped elsewhere, never failed.
"""

from datetime import date, timedelta

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestP8StuckLeave(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ready = ('seat_user_ids' in cls.env['hr.leave']._fields
                     and bool(cls.env['ir.module.module'].sudo().search_count(
                         [('name', '=', 'pb_updates'),
                          ('state', '=', 'installed')])))
        if not cls.ready:
            return
        cls.company = cls.env.company
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        cls.portal_boss = Users.create({
            'name': 'DEMO P8 Portal Boss', 'login': 'p8_portal_boss',
            'email': 'p8.portal.boss@example.com',
            'company_id': cls.company.id,
            'company_ids': [(6, 0, cls.company.ids)],
            'group_ids': [(6, 0, [cls.env.ref('base.group_portal').id])]})
        cls.staff_user = Users.create({
            'name': 'DEMO P8 Asker', 'login': 'p8_leave_asker',
            'company_id': cls.company.id,
            'company_ids': [(6, 0, cls.company.ids)],
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])]})
        Emp = cls.env['hr.employee']
        cls.boss_emp = Emp.create({'name': 'DEMO P8 Portal Boss',
                                   'user_id': cls.portal_boss.id,
                                   'company_id': cls.company.id})
        # their leave approver, but nobody reports to them yet
        cls.staff = Emp.create({'name': 'DEMO P8 Asker',
                                'user_id': cls.staff_user.id,
                                'leave_manager_id': cls.portal_boss.id,
                                'company_id': cls.company.id})
        cls.env['hr.leave']._approval_seed_default(cls.company)
        # LEAVESETUP P2: a company on its approval paths sends a request
        # whose manager cannot hold a seat to the HR team instead of
        # stopping (DESIGN §3), so this story is told on the company's own
        # leave route, as it was written
        if 'pb_lp_adopted' in cls.company._fields \
                and cls.company.pb_lp_adopted:
            cls.company._lp_unadopt()
        cls.kind = cls.env['hr.leave.type'].create({
            'name': 'DEMO P8 manager leave', 'requires_allocation': False,
            'leave_validation_type': 'manager',
            'company_id': cls.company.id})

    def setUp(self):
        super().setUp()
        if not self.ready:
            self.skipTest('time off is not on the approval engine here')
        # only this test's stuck requests (rolled back with the test)
        self.env.cr.execute("UPDATE biz_approval_request SET state = "
                            "'cancelled' WHERE state = 'blocked'")
        self.env.invalidate_all()

    def test_t7_a_stuck_leave_moves_on_and_the_manager_approves_it(self):
        anchor = date.today() + timedelta(days=7)
        start = anchor - timedelta(days=anchor.weekday())
        leave = self.env['hr.leave'].with_user(self.staff_user).create({
            'holiday_status_id': self.kind.id, 'employee_id': self.staff.id,
            'request_date_from': start, 'request_date_to': start,
            'name': 'DEMO P8 day off'})
        request = leave.sudo().approval_request_id
        self.assertTrue(request)
        self.assertEqual(request.state, 'blocked', request.block_reason)
        self.assertIn('No manager is recorded', request.block_reason)
        self.assertFalse(leave.sudo().seat_user_ids)

        # nothing can move yet: the job leaves it exactly as it was
        Engine = self.env['biz.approval.engine']
        self.assertEqual(Engine._cron_retry_stuck(), 0)
        request.invalidate_recordset()
        self.assertEqual(request.state, 'blocked')

        # the manager gains a direct report, and the job runs
        self.staff.write({'parent_id': self.boss_emp.id})
        self.assertTrue(self.portal_boss._can_hold_approval_seat(self.company))
        self.assertEqual(Engine._cron_retry_stuck(), 1)
        request.invalidate_recordset()
        leave.invalidate_recordset()
        self.assertEqual(request.state, 'pending')
        seat = request.seat_ids.filtered(lambda s: s.status == 'open')
        self.assertEqual(seat.acting_user_id, self.portal_boss)
        self.assertEqual(seat.step_id.status, 'active')
        self.assertIn(self.portal_boss, leave.sudo().seat_user_ids,
                      'the leave\'s own "asked to decide" list names them')
        turns = self.env['biz.approval.outbox'].sudo().search([
            ('request_id', '=', request.id), ('kind', '=', 'your_turn')])
        self.assertEqual(turns.user_id, self.portal_boss)
        self.staff.name = 'Demo <Staff> & Co'
        body = str(turns._body())
        self.assertIn('Hello DEMO P8 Portal Boss', body)
        self.assertIn('Demo &lt;Staff&gt; &amp; Co', body)
        self.assertIn('DEMO P8 manager leave', body)
        self.assertIn('/my/team/approvals/%d' % request.id, body)
        self.assertNotIn('<br/>', body)
        self.assertNotIn('<Staff>', body)
        # a second run sends nothing more
        self.assertEqual(Engine._cron_retry_stuck(), 0)
        self.assertEqual(self.env['biz.approval.outbox'].sudo().search_count([
            ('request_id', '=', request.id)]), len(turns))

        # the manager approves it from the employee home
        team = self.env['pb.me.team'].with_user(self.portal_boss).with_company(
            self.company)
        detail = team.approval(self.boss_emp, request.id)
        self.assertTrue(detail and detail['can_decide'], detail)
        team.decide(request.id, detail['my_step_key'], 'approve', '',
                    detail['lock_revision'], 'p8-t7')
        request.invalidate_recordset()
        leave.invalidate_recordset()
        self.assertIn(request.state, ('approved', 'applied'))
        self.assertEqual(leave.sudo().state, 'validate')
