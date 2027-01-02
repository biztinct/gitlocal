"""ATTREVIEW V5-B — approved leave is never late time, wherever it sits.

Owner's rule: late minutes are the time from the start of the shift to the
first clock-in, less the approved leave in between. Before this, only leave
over the start of the shift was taken out.

Shift 08:00-17:00, unpaid break 12:00-13:00, 8 normal hours; the lateness
bands are the ones of `test_part_day_leave`.
"""
import json
from datetime import datetime, time, timedelta

from odoo.tests.common import tagged

from ..models.policy import _CALC_TOKEN
from .test_part_day_leave import PartDayLeaveCase, PartDayPayCase


class AfterStartCase(PartDayLeaveCase):

    def _proof(self, row):
        return row.pb_attendance_id._pb_policy_values()

    def _iso(self, clock, days=0):
        return self.zone.localize(datetime.combine(
            self.day + timedelta(days=days), time(*map(int, clock.split(':'))))).isoformat()

    def _expect(self, row, late, *times, start=None):
        """The saved minutes, the leave saved with them, and a result that
        still fits what a calculation gives now."""
        proof = self._proof(row)
        self.assertAlmostEqual(proof['late_minutes'], late, msg=row.pb_calculation_status)
        self.assertEqual(proof.get('leave_times'), [[self._iso(a), self._iso(b)] for a, b in times] or None)
        self.assertEqual(proof.get('leave_start'), start and self._iso(start))
        self.assertTrue(row.pb_attendance_id._pb_policy_valid(row.date))
        return proof

    def _as_before(self, row, late):
        """The result this day had before this release: no `leave_times`."""
        proof = self._proof(row)
        proof.pop('leave_times')
        proof['late_minutes'] = late
        raw = json.dumps(proof, sort_keys=True, ensure_ascii=False)
        row.with_context(_attendance_calc=_CALC_TOKEN).write({'pb_calculation_json': raw})
        row.pb_attendance_id.with_context(_attendance_calc=_CALC_TOKEN).write({'pb_policy_proof': raw})
        return raw

    def _afternoon(self):
        self.env['pb.work.arrangement'].create({
            'employee_id': self.employee.id, 'company_id': self.company.id, 'kind': 'afternoon',
            'date_from': self.day, 'date_to': self.day, 'reason': 'DEMO afternoon'})

    def _night(self, *taps):
        """22:00-06:00; '+01:10' is a tap on the next date."""
        night = self.policy.shift_ids.template_id.filtered(lambda t: t.is_overnight) \
            or self._evening(True, 22., 6., (4., 1.), 8., 'night')
        row = self._on(night, '22:00', '+06:00')
        for tap in taps:
            self._tap(tap.lstrip('+'), day=self.day + timedelta(days=tap[0] == '+'))
        row.action_recalculate()
        return row


@tagged('post_install', '-at_install', 'attreview_v5b')
class TestLeaveAfterStart(AfterStartCase):

    # ------------------------------------------------------- the rule itself
    def test_leave_between_the_start_and_the_clock_in(self):
        self._leave((9., 11.))
        row = self._clocked('11:10', '17:00')
        self._expect(row, 70, ('09:00', '11:00'))
        self.assertIn('Approved time off, not counted as late</th><td>09:00–11:00', str(row.pb_calculation_summary))
        self.assertAlmostEqual(row.pb_normal_hours, 5 - 10 / 60 - 4, msg='4 hours are taken off from 30 minutes on')

    def test_clock_in_before_the_leave(self):
        self._leave((9., 11.))
        self._expect(self._clocked('08:50', '17:00'), 50)

    def test_clock_in_during_the_leave(self):
        self._leave((9., 11.))
        row = self._clocked('10:00', '17:00')
        self._expect(row, 60, ('09:00', '10:00'))
        self.assertEqual(row.pb_worked_hours, 6, 'the time worked from 10:00 counts')

    def test_out_for_the_leave_and_back_stays_as_it_was(self):
        # Only the first and the last clock time count on a day, so time away
        # in the middle of the day is neither late nor taken out of the hours.
        for person, taps in ((self.employee, ('08:00', '17:00')), (self.other, ('08:00', '09:00', '11:10', '17:00'))):
            row = self._shift(person)
            for tap in taps:
                self._tap(tap, person)
            row.action_recalculate()
            before = row.pb_attendance_id.pb_policy_proof
            self._leave((9., 11.), employee=person)
            row.action_recalculate()
            self.assertEqual(row.pb_attendance_id.pb_policy_proof, before)
            self.assertEqual((self._expect(row, 0)['normal_hours'], row.pb_deduction_hours), (8, 0))

    def test_a_break_after_the_leave_goes_with_it(self):
        self._leave((10., 12.))
        self._expect(self._clocked('13:20', '17:00'), 140, ('10:00', '13:00'))

    def test_a_break_before_the_leave_counts_as_before(self):
        self._leave((13., 15.))
        self._expect(self._clocked('15:10', '17:00'), 310, ('13:00', '15:00'))

    def test_two_leaves_in_one_day(self):
        self._leave((9., 10.))
        self._leave((13., 14.))
        self._expect(self._clocked('14:10', '17:00'), 250, ('09:00', '10:00'), ('13:00', '14:00'))
        self._leave((9., 10.), employee=self.other)
        self._leave((10., 11.), employee=self.other)
        self._expect(self._clocked('11:10', '17:00', self.other), 70, ('09:00', '11:00'))

    def test_leave_over_the_start_and_again_later(self):
        self._leave((8., 9.))
        self._leave((10., 12.))
        self._expect(self._clocked('13:00', '17:00'), 60, ('10:00', '13:00'), start='09:00')

    def test_leave_over_the_start_only_saves_nothing_new(self):
        self._leave((8., 10.))
        self._expect(self._clocked('10:20', '17:00'), 20, start='10:00')

    def test_afternoon_off_and_a_first_clock_in_after_the_break(self):
        self._leave('pm')
        self._expect(self._clocked('13:20', '17:00'), 300, ('13:00', '13:20'))

    def test_leave_and_an_approved_afternoon(self):
        self._rules()
        self._afternoon()
        self._leave((14., 15.))
        proof = self._expect(self._clocked('15:10', '17:00'), 70, ('14:00', '15:00'))
        self.assertIn('T13:00', proof['afternoon_start'])

    def test_leave_hours_are_read_in_the_rules_zone(self):
        self.employee.tz = 'Australia/Sydney'
        self._leave((9., 11.))
        self._expect(self._clocked('11:10', '17:00'), 70, ('09:00', '11:00'))

    def test_waiting_leave_changes_nothing(self):
        self._leave((9., 11.), approve=False)
        self._expect(self._clocked('11:10', '17:00'), 190)

    def test_worked_public_holiday_stays_as_it_is(self):
        self.env['resource.calendar.leaves'].create({
            'name': 'DEMO holiday', 'company_id': self.company.id, 'calendar_id': False, 'time_type': 'leave',
            'date_from': self._at(self.day, '00:00'), 'date_to': self._at(self.day, '23:59')})
        self._leave((9., 11.))
        self._expect(self._clocked('11:10', '17:00'), 190)

    def test_a_band_that_pays_the_missed_minutes_does_not_pay_the_leave(self):
        self.policy.band_ids.filtered(lambda b: b.minimum == 30).write({'pay_late_minutes': True, 'hours': 0})
        self._leave((9., 11.))
        proof = self._expect(self._clocked('11:10', '17:00'), 70, ('09:00', '11:00'))
        self.assertAlmostEqual(proof['grace_hours'], 70 / 60)
        self.assertAlmostEqual(proof['normal_hours'], 6)

    def test_work_rules_read_the_same_minutes(self):
        self._rules()
        self._leave((9., 11.))
        proof = self._expect(self._clocked('11:10', '17:00'), 70, ('09:00', '11:00'))
        self.assertAlmostEqual(proof['actual_normal_hours'], 5 - 10 / 60)
        self.assertEqual(proof['early_worked_hours'], 0)

    # ---------------------------------------------------------------- nights
    def test_night_shift_leave_before_midnight(self):
        self._evening(True, 22., 6., (4., 1.), 8., 'night')
        self._leave((23., 24.))
        proof = self._proof(self._night('+00:10', '+06:00'))
        self.assertAlmostEqual(proof['late_minutes'], 70)
        self.assertEqual(proof['leave_times'], [[self._iso('23:00'), self._iso('00:00', 1)]])

    def test_night_shift_leave_after_midnight(self):
        # asked for on the next date, taken from the shift that started before
        self._evening(True, 22., 6., (4., 1.), 8., 'night')
        leave = self._leave((.01, 1.), day=self.day + timedelta(days=1), approve=False)
        row = self._night('+01:10', '+06:00')
        self.assertAlmostEqual(self._proof(row)['late_minutes'], 190)
        self._cron()
        self.assertTrue(row.pb_calculation_checked_at)
        self._decide(leave)
        self.assertFalse(row.pb_calculation_checked_at, 'the night shift before is asked for again')
        self._cron()
        proof = self._proof(row)
        self.assertAlmostEqual(proof['late_minutes'], 130)
        self.assertEqual(proof['leave_times'], [[self._iso('00:00', 1), self._iso('01:00', 1)]])
        self.assertTrue(row.pb_attendance_id._pb_policy_valid(self.day))

    def test_night_shift_leave_on_both_sides_of_midnight(self):
        self._evening(True, 22., 6., (4., 1.), 8., 'night')
        self._leave((22., 24.))
        self._leave((.01, 1.), day=self.day + timedelta(days=1))
        proof = self._proof(self._night('+01:10', '+06:00'))
        self.assertAlmostEqual(proof['late_minutes'], 10)
        self.assertEqual((proof['leave_start'], proof.get('leave_times')), (self._iso('01:00', 1), None))

    def test_leave_on_the_next_date_never_touches_a_day_shift(self):
        self._leave((.01, 12.), day=self.day + timedelta(days=1))
        self._expect(self._clocked('08:20', '17:00'), 20)

    # --------------------------------------------------- decided afterwards
    def test_decision_after_the_calculation_updates_the_day(self):
        leave = self._leave((9., 11.), approve=False)
        row = self._clocked('11:10', '17:00')
        self._cron()
        for state, late in (('validate', 70), ('refuse', 190)):
            self._decide(leave, state)
            self.assertFalse(row.pb_attendance_id._pb_policy_valid(self.day))
            self._cron()
            self.assertAlmostEqual(self._proof(row)['late_minutes'], late)
            self.assertTrue(row.pb_attendance_id._pb_policy_valid(self.day))

    def test_approved_week_keeps_its_result_and_stamp(self):
        leave = self._leave((9., 11.), approve=False)
        row = self._clocked('11:10', '17:00')
        raw, packet = row.pb_attendance_id.pb_policy_proof, self._close_week()
        stamp = packet._live_stamp()
        self._decide(leave)
        self._cron()
        self.assertEqual((row.pb_attendance_id.pb_policy_proof, packet._live_stamp()), (raw, stamp))
        self.assertTrue(row.pb_attendance_id._pb_policy_valid(self.day))

    def test_approved_week_with_the_new_minutes_keeps_them(self):
        leave = self._leave((9., 11.))
        row = self._clocked('11:10', '17:00')
        raw, packet = row.pb_attendance_id.pb_policy_proof, self._close_week()
        stamp = packet._live_stamp()
        self._decide(leave, 'refuse')
        self._cron()
        self.assertEqual((row.pb_attendance_id.pb_policy_proof, packet._live_stamp()), (raw, stamp))

    def test_saved_times_cannot_be_chosen_by_a_caller(self):
        self._leave((9., 11.))
        row = self._clocked('11:10', '17:00')
        forged = row.with_context(_pb_saved_leave_start=('x', False, [[self._iso('08:00'), self._iso('11:10')]]))
        self.assertAlmostEqual(forged._policy_calculate()['late_minutes'], 70)

    # ----------------------------------------------------------- shift match
    def test_match_keeps_the_planned_shift(self):
        # 11:10 is 190 minutes after 08:00 and fits no shift by itself.
        self._rules(shift_choice='auto', match_templates=[self.template.id])
        row = self._matched(self._shift(self.other), '11:10', '17:00')
        self.assertFalse(row.pb_attendance_id)
        self._leave((9., 11.))
        row = self._matched(self._shift(), '11:10', '17:00')
        self.assertEqual(row.shift_template_id, self.template, row.pb_calculation_status)
        self._expect(row, 70, ('09:00', '11:00'))


@tagged('post_install', '-at_install', 'attreview_v5b')
class TestLeaveAfterStartPay(AfterStartCase, PartDayPayCase):

    def test_worked_part_and_leave_part(self):
        # 11:10-17:00 = 4 h 50 min worked, less 4 h taken off for 70 minutes
        # late. The leave pays its own 2 h; the 70 minutes stay lost.
        self._leave((9., 11.))
        self._clocked('11:10', '17:00')
        self._check(.104167, .25, .354167, late_minutes=70, late_days=1, deduction_hours=4)

    def test_away_in_the_middle_of_the_day_is_one_day(self):
        self._clocked('08:00', '17:00')
        self._leave((9., 11.))
        self._check(1, 0, 1.0, late_minutes=0)

    def test_open_result_from_before_this_release(self):
        self._leave((9., 11.))
        row = self._clocked('11:10', '17:00')
        self._as_before(row, 190)
        self.assertEqual(self._facts()[self.employee.id][0], ['stale'], 'still open: calculated again soon')
        self._cron()
        self._expect(row, 70, ('09:00', '11:00'))
        self.assertEqual(self._facts()[self.employee.id][0], [])

    def test_closed_result_from_before_this_release(self):
        self._leave((9., 11.))
        row = self._clocked('11:10', '17:00')
        raw = self._as_before(row, 190)
        self._close_week()
        self.assertEqual(self._facts()[self.employee.id][0], ['leave_closed'])
        self._cron()
        self.assertEqual(row.pb_attendance_id.pb_policy_proof, raw)
        self.assertTrue(row.pb_attendance_id._pb_policy_valid(self.day), 'old results stay readable')

    def test_leave_approved_or_refused_after_the_week_was_closed(self):
        leave = self._leave((9., 11.), approve=False)
        self._clocked('11:10', '17:00')
        self._close_week()
        self._decide(leave)
        self.assertEqual(self._facts()[self.employee.id][0], ['leave_closed'])
        self._decide(leave, 'refuse')
        self.assertEqual(self._facts()[self.employee.id][0], [])

    def test_leave_refused_after_the_week_was_closed(self):
        leave = self._leave((9., 11.))
        self._clocked('11:10', '17:00')
        self._close_week()
        self.assertEqual(self._facts()[self.employee.id][0], [])
        self._decide(leave, 'refuse')
        self.assertEqual(self._facts()[self.employee.id][0], ['leave_closed'])

    def test_leave_after_midnight_approved_after_the_week_was_closed(self):
        # The leave is on the date after the period read.
        self._evening(True, 22., 6., (4., 1.), 8., 'night')
        leave = self._leave((.01, 1.), day=self.day + timedelta(days=1), approve=False)
        self._night('+01:10', '+06:00')
        self._close_week()
        self._decide(leave)
        self.assertEqual(self._facts()[self.employee.id][0], ['leave_closed'])

    def _stamp(self, days=0, employee=None):
        return self.env['pb.clock.payroll'].signature(
            employee or self.employee, self.day, self.day + timedelta(days=days))

    def test_stamp_follows_leave_after_midnight_of_the_last_night(self):
        self._evening(True, 22., 6., (4., 1.), 8., 'night')
        leave = self._leave((.01, 1.), day=self.day + timedelta(days=1), approve=False)
        self._night('+01:10', '+06:00')
        self._close_week()
        before, other = self._stamp(), self._stamp(employee=self.other)
        self._decide(leave)
        self.assertEqual(self._facts()[self.employee.id][0], ['leave_closed'])
        self.assertNotEqual(self._stamp(), before)
        self._decide(leave, 'refuse')
        self.assertEqual(self._facts()[self.employee.id][0], [])
        self.assertEqual(self._stamp(), before)
        self.assertEqual(self._stamp(employee=self.other), other)

    def test_stamp_stays_for_leave_that_changes_no_result(self):
        # After the clock-in, on the date after the period: no stop, no change.
        self._evening(True, 22., 6., (4., 1.), 8., 'night')
        leave = self._leave((.01, 1.), day=self.day + timedelta(days=1), approve=False)
        self._night('22:00', '+06:00')
        self._close_week()
        before = self._stamp()
        self._decide(leave)
        self.assertEqual(self._facts()[self.employee.id][0], [])
        self.assertEqual(self._stamp(), before)

    def test_stamp_follows_new_hours_of_the_same_length(self):
        # The next date is inside the period but holds no clock hours.
        leave = self._leave((.01, 1.01), day=self.day + timedelta(days=1))
        self._night('+01:10', '+06:00')
        self._close_week()
        before = self._stamp(days=1)
        self.assertNotIn('leave_closed', self._facts(last=self.day + timedelta(days=1))[self.employee.id][0])
        self._change(leave, request_hour_from=4.01, request_hour_to=5.01)
        self.assertIn('leave_closed', self._facts(last=self.day + timedelta(days=1))[self.employee.id][0])
        self.assertNotEqual(self._stamp(days=1), before)
