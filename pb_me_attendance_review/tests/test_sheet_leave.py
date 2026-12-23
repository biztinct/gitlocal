"""ATTREVIEW V4-B: the answer names the days approved leave cleared, so the
calendar can say "On leave" instead of "No shift"."""
from odoo import Command
from odoo.tests.common import tagged

from . import test_leave_part_day


class LeaveDayWorld(test_leave_part_day.PartDayWorld):
    """The same fixture, without running anyone else's tests."""
    world = test_leave_part_day.TestLeavePartDay.world
    ask = test_leave_part_day.TestLeavePartDay.ask


@tagged('post_install', '-at_install')
class TestSheetLeave(LeaveDayWorld):

    def month(self, service=None):
        service = self.review if service is None else service
        return service._handle({'op': 'timesheets', 'from': str(self.day), 'to': str(self.day)})

    def test_approved_whole_day_leave_is_listed(self):
        self.world()
        self.ask('leave', self.whole)
        waiting = self.month()
        self.assertEqual(waiting['leave'], [], 'waiting leave does not clear the day')
        self.assertIn(self.roster.id, [r['id'] for r in waiting['rows']])
        self.the_leave().sudo().write({'state': 'validate'})
        cleared = self.month()
        self.assertEqual(cleared['leave'], [[self.employee.id, str(self.day)]])
        self.assertNotIn(self.roster.id, [r['id'] for r in cleared['rows']])
        # Only the new key is new: rows and rules are what the sheet itself says.
        rows = self.env['hr.shift.planning'].sudo().search(
            self.review._domain(self.review._scope()[1]) + [('date', '=', self.day)], order='employee_id,date,id')
        self.assertEqual(cleared['rows'], self.review._team_sheet(self.review._scope()[1], rows))
        self.assertEqual(set(cleared), {'rows', 'rules', 'leave', 'people'})
        self.assertIn(self.employee.id, [p['person'] for p in cleared['people']])

    def test_manager_sees_only_their_team(self):
        self.world()
        boss = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Leave days manager', login='leave-days-manager', company_id=self.env.company.id,
            company_ids=[Command.set([self.env.company.id])],
            group_ids=[Command.set([self.env.ref('base.group_user').id])]))
        me = self.env['hr.employee'].create(dict(name='Leave days manager', user_id=boss.id,
                                                  company_id=self.env.company.id))
        self.employee.parent_id = me
        stranger = self.env['hr.employee'].create(dict(name='Other team', company_id=self.env.company.id))
        other = self.roster.copy(dict(employee_id=stranger.id, date=self.day))
        other.action_publish()
        self.ask('leave', self.whole)
        leave = self.the_leave().sudo()
        leave.write({'state': 'validate'})
        self.env['hr.leave'].sudo().with_context(leave_skip_state_check=True).create(dict(
            name='Other', employee_id=stranger.id, holiday_status_id=self.whole.id,
            request_date_from=self.day, request_date_to=self.day)).write({'state': 'validate'})
        everyone = self.month()['leave']
        self.assertIn([stranger.id, str(self.day)], everyone)
        scoped = self.month(self.review.with_user(boss))
        self.assertEqual([p['person'] for p in scoped['people']], [self.employee.id])
        self.assertEqual(scoped['leave'], [[self.employee.id, str(self.day)]])
