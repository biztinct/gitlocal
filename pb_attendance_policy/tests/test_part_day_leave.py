"""ATTREVIEW V3-D — approved leave for PART of a day with clock records.

Owner decisions of 22 Dec 2026:
D1. the day pays the worked part plus the leave part, never more than one day,
    and leave never gives back a late deduction or late time;
D2. with approved leave over the start of the shift, lateness counts from the
    end of the leave.

One shift: 08:00-17:00, unpaid break 12:00-13:00, 8 normal hours. Lateness
bands (worker): under 10 minutes nothing, 10 to 30 minutes 1 hour, from 30
minutes 4 hours.
"""
from datetime import datetime, time, timedelta
from unittest.mock import patch

import pytz

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase, tagged
from odoo.tools import mute_logger

from odoo.addons.pb_attendance_flow.models.hr_attendance import PB_ATT_CORRECTION_CTX, _CORR_TOKEN

TZ = 'Asia/Ho_Chi_Minh'


class PartDayLeaveCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env['res.company'].create({'name': 'DEMO part day company'})
        cls.env = cls.env['res.company'].with_company(company).env
        env = cls.env
        cls.company = env.company
        cls.zone = pytz.timezone(TZ)
        cls.calendar = cls.company.resource_calendar_id
        cls.calendar.tz = TZ
        cls.template = cls._template('DEMO part day', 'DEMO-PART', 8., 17.)
        bands = []
        for low, high, hours in ((0, 10, 0), (10, 30, 1), (30, None, 4)):
            for category in ('worker', 'manager'):
                bands.append(Command.create({'category': category, 'minimum': low, 'maximum': high or 0,
                                             'open_ended': not high, 'hours': hours, 'confirmed': True}))
        cls.policy = env['pb.attendance.policy'].create({
            'name': 'DEMO part day rules', 'company_id': cls.company.id, 'tz': TZ,
            'capture_before': 2., 'capture_after': 2., 'band_ids': bands,
            'shift_ids': [Command.create({'template_id': cls.template.id, 'normal_end_offset': 9.,
                                          'break_start_offset': 4., 'break_hours': 1.})]})
        today = fields.Date.today()
        cls.day = today - timedelta(days=today.weekday() + 14)
        cls.connector = env['pb.clock.connector'].create({
            'name': 'DEMO part day PC', 'company_id': cls.company.id, 'source_group': 'part-day-test',
            'tz': TZ, 'history_from': cls.day - timedelta(days=120)})
        cls.taps = 0
        cls.employee = cls._person('DEMO Part day one', '0880101')
        cls.other = cls._person('DEMO Part day two', '0880102')

    def setUp(self):
        super().setUp()
        self.kinds = {}

    # ------------------------------------------------------------ fixtures
    def _evening(self, overnight=False, start=14., end=22., breaks=(4., .5), offset=8., name='evening'):
        """Another shift under the same rules; the policy is still a draft."""
        template = self._template('DEMO part ' + name, 'DEMO-' + name.upper()[:8], start, end, overnight)
        self.policy.write({'shift_ids': [Command.create({
            'template_id': template.id, 'normal_end_offset': offset,
            'break_start_offset': breaks[0], 'break_hours': breaks[1]})]})
        return template

    def _on(self, template, clock_in, clock_out, employee=None, **vals):
        """A published shift on that template (`clock_out` '+06:00' = next day)."""
        end = self._at(self.day + timedelta(days=1), clock_out[1:]) if clock_out[0] == '+' else self._at(self.day, clock_out)
        return self._shift(employee, shift_template_id=template.id, start_datetime=self._at(self.day, clock_in),
                           end_datetime=end, **vals)

    def _close_week(self, employee=None, day=None):
        """The week as signed off, without walking its approval route."""
        day = day or self.day
        packet = self.env['pb.timesheet.packet'].sudo().create({
            'employee_id': (employee or self.employee).id, 'company_id': self.company.id,
            'week_start': day - timedelta(days=day.weekday())})
        packet.flush_recordset()
        self.env.cr.execute("UPDATE pb_timesheet_packet SET state='approved' WHERE id=%s", (packet.id,))
        packet.invalidate_recordset()
        return packet

    @classmethod
    def _template(cls, name, code, start, end, overnight=False):
        return cls.env['hr.shift.template'].create({
            'name': name, 'code': code, 'company_id': cls.company.id, 'start_hour': start,
            'end_hour': end, 'break_duration': 1., 'shift_type': 'morning', 'is_overnight': overnight})

    @classmethod
    def _person(cls, name, code):
        return cls.env['hr.employee'].create({
            'name': name, 'barcode': code, 'company_id': cls.company.id, 'tz': TZ,
            'pb_attendance_category': 'worker', 'resource_calendar_id': cls.calendar.id})

    @classmethod
    def _at(cls, day, clock):
        """'13:20' on that day in the site's zone, as the database keeps it."""
        local = cls.zone.localize(datetime.combine(day, time(*map(int, clock.split(':')))))
        return local.astimezone(pytz.utc).replace(tzinfo=None)

    def _shift(self, employee=None, day=None, publish=True, **vals):
        employee, day = employee or self.employee, day or self.day
        if self.policy.state == 'draft':
            self.policy.action_activate()
        start = self._at(day, '08:00')
        row = self.env['hr.shift.planning'].create(dict({
            'employee_id': employee.id, 'company_id': self.company.id, 'date': day,
            'shift_template_id': self.template.id, 'start_datetime': start,
            'end_datetime': start + timedelta(hours=9), 'pb_policy_id': self.policy.id}, **vals))
        if publish:
            row.action_publish()
        return row

    def _tap(self, clock, employee=None, day=None):
        type(self).taps += 1
        return self.env['pb.clock.connector.event'].sudo().create({
            'connector_id': self.connector.id, 'row_hash': 'part-day-%s' % self.taps, 'state': 'ready',
            'user_code': (employee or self.employee).barcode,
            'punch_local': datetime.combine(day or self.day, time(*map(int, clock.split(':')))), 'raw_json': '{}'})

    def _clocked(self, first, last, employee=None, day=None, **vals):
        """A published shift with two clock times, calculated."""
        row = self._shift(employee, day, **vals)
        self._tap(first, employee, day)
        self._tap(last, employee, day)
        row.action_recalculate()
        return row

    def _kind(self, unit, paid=True):
        if (unit, paid) not in self.kinds:
            vals = {'name': 'DEMO %s %s' % (unit, 'paid' if paid else 'unpaid'), 'requires_allocation': False,
                    'request_unit': unit, 'leave_validation_type': 'hr'}
            if 'pb_pay_treatment' in self.env['hr.leave.type']._fields:
                vals.update(pb_pay_treatment='paid' if paid else 'unpaid',
                            pb_pay_funding='employer' if paid else 'none')
            self.kinds[unit, paid] = self.env['hr.leave.type'].create(vals)
        return self.kinds[unit, paid]

    def _leave(self, part, employee=None, day=None, paid=True, approve=True, last=None):
        """part: 'am' | 'pm' | 'day' | (from hour, to hour)."""
        day = day or self.day
        vals = {'employee_id': (employee or self.employee).id, 'request_date_from': day, 'request_date_to': last or day}
        if isinstance(part, tuple):
            unit = 'hour'
            vals.update(request_hour_from=part[0], request_hour_to=part[1])
        elif part == 'day':
            unit = 'day'
        else:
            unit = 'half_day'
            low, high = part.split('-') if '-' in part else (part, part)
            vals.update(request_date_from_period=low, request_date_to_period=high)
        leave = self.env['hr.leave'].with_context(leave_skip_state_check=True).create(
            dict(vals, holiday_status_id=self._kind(unit, paid).id))
        self.assertEqual(leave.state, 'confirm')
        if approve:
            self._decide(leave)
        return leave

    def _decide(self, leave, state='validate'):
        leave.with_context(leave_skip_state_check=True).sudo().write({'state': state})
        self.assertEqual(leave.state, state)

    def _change(self, leave, **vals):
        # The leave module checks the state when the new duration is stored.
        leave = leave.with_context(leave_skip_state_check=True).sudo()
        leave.write(vals)
        leave.flush_recordset()

    def _rules(self, **values):
        Rules = self.env['pb.work.rules']
        from ..models.work_rules import defaults
        rule = Rules.create({'name': 'DEMO part day work rules', 'company_id': self.company.id,
                             'date_from': self.day - timedelta(days=200), 'values': dict(defaults(), **values)})
        rule.action_activate()
        return rule

    def _matched(self, row, *taps):
        for tap in taps:
            self._tap(tap, row.employee_id)
        row.action_recalculate()
        return row

    def _cron(self):
        with patch.object(type(self.env['ir.cron']), '_commit_progress', return_value=60):
            self.env['hr.shift.planning']._cron_policy_calculate()


@tagged('post_install', '-at_install', 'attreview_v3d')
class TestPartDayLateness(PartDayLeaveCase):

    # ---------------------------------------------------------------- 2.g
    def test_morning_leave_on_time_after_the_break(self):
        self._leave('am')
        row = self._clocked('13:00', '17:00')
        proof = row.pb_attendance_id._pb_policy_values()
        self.assertEqual(proof['late_minutes'], 0)
        self.assertEqual(proof['leave_start'], self.zone.localize(datetime.combine(self.day, time(13))).isoformat())
        self.assertEqual((row.pb_normal_hours, row.pb_deduction_hours, row.pb_worked_hours), (4, 0, 4))
        self.assertTrue(row.pb_attendance_id._pb_policy_valid(self.day))
        self.assertIn('Approved time off until</th><td>13:00', str(row.pb_calculation_summary))

    def test_morning_leave_then_twenty_minutes_late(self):
        self._leave('am')
        row = self._clocked('13:20', '17:00')
        proof = row.pb_attendance_id._pb_policy_values()
        self.assertEqual(proof['late_minutes'], 20)
        self.assertEqual(row.pb_deduction_hours, 1)
        self.assertAlmostEqual(row.pb_normal_hours, 4 - 20 / 60 - 1)

    def test_morning_leave_and_early_clock_in_loses_no_hours(self):
        # In at 10:30 while the leave runs until 13:00: not late, 1.5 h before
        # the break count.
        self._leave('am')
        row = self._clocked('10:30', '17:00')
        self.assertEqual(row.pb_attendance_id._pb_policy_values()['late_minutes'], 0)
        self.assertEqual((row.pb_normal_hours, row.pb_deduction_hours), (5.5, 0))

    def test_morning_leave_never_counts_time_before_the_shift(self):
        self._leave('am')
        row = self._clocked('07:00', '17:00')
        self.assertEqual((row.pb_normal_hours, row.pb_deduction_hours, row.pb_overtime_hours), (8, 0, 0))

    def test_afternoon_leave_changes_nothing_in_the_calculation(self):
        row = self._clocked('08:20', '12:00')
        before = row.pb_attendance_id.pb_policy_proof
        self._leave('pm')
        row.action_recalculate()
        self.assertEqual(row.pb_attendance_id.pb_policy_proof, before)
        proof = row.pb_attendance_id._pb_policy_values()
        self.assertNotIn('leave_start', proof)
        # leaving at 12:00 costs only the hours not worked
        self.assertEqual((proof['late_minutes'], row.pb_deduction_hours), (20, 1))
        self.assertAlmostEqual(row.pb_normal_hours, 4 - 20 / 60 - 1)

    def test_whole_day_leave_does_not_move_the_start(self):
        row = self._clocked('13:00', '17:00')
        self._leave('day')
        self._leave('am-pm', employee=self.other)
        self.assertEqual(row._policy_calculate()['late_minutes'], 300)
        other = self._clocked('13:00', '17:00', self.other)
        self.assertEqual(other.pb_attendance_id._pb_policy_values()['late_minutes'], 300)

    # ---------------------------------------------------------------- 2.h
    def test_hours_leave_at_the_start(self):
        self._leave((8., 10.))
        row = self._clocked('10:05', '17:00')
        proof = row.pb_attendance_id._pb_policy_values()
        self.assertAlmostEqual(proof['late_minutes'], 5)
        self.assertEqual(row.pb_deduction_hours, 0)
        self.assertAlmostEqual(row.pb_normal_hours, 6 - 5 / 60)
        self.assertEqual(proof['leave_start'], self.zone.localize(datetime.combine(self.day, time(10))).isoformat())

    def test_hours_leave_and_clock_in_before_it_ends(self):
        self._leave((8., 10.))
        row = self._clocked('09:30', '17:00')
        self.assertEqual(row.pb_attendance_id._pb_policy_values()['late_minutes'], 0)
        self.assertEqual((row.pb_normal_hours, row.pb_worked_hours), (6.5, 6.5), '09:30-10:00 is counted')

    def test_hours_leave_until_the_break_ends_with_the_break(self):
        self._leave((8., 12.))
        row = self._clocked('13:00', '17:00')
        self.assertEqual(row.pb_attendance_id._pb_policy_values()['late_minutes'], 0)
        self.assertEqual((row.pb_normal_hours, row.pb_deduction_hours), (4, 0))

    def test_hours_leave_in_the_middle_does_not_excuse_the_start(self):
        self._leave((10., 12.))
        row = self._clocked('08:20', '17:00')
        proof = row.pb_attendance_id._pb_policy_values()
        self.assertEqual((proof['late_minutes'], row.pb_deduction_hours), (20, 1))
        self.assertNotIn('leave_start', proof)

    def test_two_requests_one_after_the_other(self):
        self._leave((8., 9.))
        self._leave((9., 10.))
        row = self._clocked('10:20', '17:00')
        self.assertEqual(row.pb_attendance_id._pb_policy_values()['late_minutes'], 20)

    def test_leave_hours_are_read_in_the_rules_zone(self):
        # A browser sign-in may have left another zone on the person: 08:00 to
        # 10:00 still means the site's clock (see test_zone_rule).
        self.employee.tz = 'Australia/Sydney'
        self._leave((8., 10.))
        row = self._clocked('10:20', '17:00')
        self.assertEqual(row.pb_attendance_id._pb_policy_values()['late_minutes'], 20)

    def test_leave_over_all_normal_hours_asks_for_a_check(self):
        # A 13-hour shift: 9 hours normal window, then planned overtime.
        self._leave((8., 17.))
        row = self._shift(end_datetime=self._at(self.day, '21:00'))
        self._tap('17:30')
        self._tap('21:00')
        self.assertFalse(row._process_calculation())
        self.assertIn('all the normal hours', row.pb_calculation_status)
        self.assertNotIn('doo', row.pb_calculation_status)

    # --------------------------------------------- review items 4, 5 and 6
    def test_leave_until_midnight_ends_at_midnight(self):
        night = self._evening(True, 22., 6., (4., 1.), 8., 'night')
        for number, until in enumerate((24., 23 + 59 / 60, 23.99)):
            person = self._person('DEMO Night %s' % number, '08802%02d' % number)
            self._leave((22., until), employee=person)
            row = self._on(night, '22:00', '+06:00', employee=person)
            self._tap('00:00', person, self.day + timedelta(days=1))
            self._tap('06:00', person, self.day + timedelta(days=1))
            row.action_recalculate()
            proof = row.pb_attendance_id._pb_policy_values()
            self.assertEqual((proof['late_minutes'], row.pb_normal_hours), (0, 5), until)

    def test_half_day_is_read_on_the_shifts_clock(self):
        # Two breaks, so the half day comes from the work calendar: 08:00-12:00
        # at the site, whatever zone a browser left on the person.
        self.policy.shift_ids.write({'break_start_offset': 2., 'break_hours': .25,
                                     'second_break_start_offset': 4., 'second_break_hours': 1.})
        self.employee.tz = 'Australia/Sydney'
        self._leave('am')
        row = self._clocked('13:00', '17:00')
        proof = row.pb_attendance_id._pb_policy_values()
        self.assertEqual((proof['late_minutes'], row.pb_normal_hours), (0, 4))
        self.assertIn('T13:00', proof['leave_start'])

    def test_morning_leave_does_not_touch_an_evening_or_night_shift(self):
        evening = self._evening()
        early = self._evening(False, 0., 8., (4., 1.), 8., 'early')
        self._leave('am')
        self._leave('am', employee=self.other)
        row = self._on(evening, '14:00', '22:00')
        self._tap('14:20')
        self._tap('22:00')
        row.action_recalculate()
        proof = row.pb_attendance_id._pb_policy_values()
        self.assertEqual((proof['late_minutes'], 'leave_start' in proof), (20, False))
        # 00:00-08:00 has a break in the morning too; the leave is 08:00-12:00
        row = self._on(early, '00:00', '08:00', employee=self.other)
        self._tap('00:20', self.other)
        self._tap('08:00', self.other)
        row.action_recalculate()
        proof = row.pb_attendance_id._pb_policy_values()
        self.assertEqual((proof['late_minutes'], 'leave_start' in proof), (20, False))

    def test_afternoon_leave_over_the_start_of_an_evening_shift(self):
        # The work calendar's afternoon is 13:00-17:00, the shift starts at 14:00.
        evening = self._evening()
        self._leave('pm')
        row = self._on(evening, '14:00', '22:00')
        self._tap('17:20')
        self._tap('22:00')
        row.action_recalculate()
        proof = row.pb_attendance_id._pb_policy_values()
        self.assertEqual((proof['late_minutes'], row.pb_deduction_hours), (20, 1))
        self.assertIn('T17:00', proof['leave_start'])

    # ---------------------------------------------------------------- 2.i
    def test_waiting_and_refused_leave_change_nothing(self):
        leave = self._leave('am', approve=False)
        row = self._clocked('13:20', '17:00')
        proof = row.pb_attendance_id._pb_policy_values()
        self.assertEqual((proof['late_minutes'], proof['requested_penalty_hours']), (320, 4))
        self.assertNotIn('leave_start', proof)
        self._decide(leave, 'refuse')
        self.assertEqual(row._policy_calculate()['late_minutes'], 320)

    # ------------------------------------------------------- work rules path
    def test_work_rules_use_the_same_start(self):
        self._rules()
        self._leave('am')
        self._leave((8., 10.), employee=self.other)
        row = self._clocked('10:30', '17:00')
        proof = row.pb_attendance_id._pb_policy_values()
        self.assertEqual((proof['late_minutes'], proof['normal_hours'], proof['actual_normal_hours'],
                          proof['early_worked_hours'], proof['overtime_hours']), (0, 5.5, 5.5, 0, 0))
        other = self._clocked('10:20', '17:00', self.other)
        proof = other.pb_attendance_id._pb_policy_values()
        self.assertEqual((proof['late_minutes'], proof['penalty_hours']), (20, 1))
        self.assertAlmostEqual(proof['actual_normal_hours'], 6 - 20 / 60)
        self.assertAlmostEqual(proof['normal_hours'], 5 - 20 / 60)

    def test_the_later_of_leave_and_approved_afternoon_wins(self):
        self._rules()
        self.env['pb.work.arrangement'].create({
            'employee_id': self.employee.id, 'company_id': self.company.id, 'kind': 'afternoon',
            'date_from': self.day, 'date_to': self.day, 'reason': 'DEMO afternoon'})
        leave = self._leave((8., 14.))
        row = self._clocked('14:20', '17:00')
        proof = row.pb_attendance_id._pb_policy_values()
        self.assertEqual(proof['late_minutes'], 20)
        self.assertIn('T13:00', proof['afternoon_start'])
        self._decide(leave, 'refuse')
        self._leave((8., 10.))
        self.assertEqual(row._policy_calculate()['late_minutes'], 80, 'afternoon start 13:00 is the later one')

    # ------------------------------------------- review item 2: shift match
    def test_match_keeps_the_planned_day_shift_after_morning_leave(self):
        evening = self._evening()
        self._rules(shift_choice='auto', match_templates=[self.template.id, evening.id])
        # without approved leave the only near start is 14:00, as before
        self._leave('am', approve=False)
        row = self._matched(self._shift(), '13:20', '17:00')
        self.assertEqual(row.shift_template_id, evening)
        self._leave('am', employee=self.other)
        row = self._matched(self._shift(self.other), '13:20', '17:00')
        self.assertEqual(row.shift_template_id, self.template, row.pb_calculation_status)
        self.assertEqual(row.pb_attendance_id._pb_policy_values()['late_minutes'], 20)

    def test_match_never_takes_a_planned_evening_shift_away(self):
        evening = self._evening()
        self._rules(shift_choice='auto', match_templates=[self.template.id, evening.id])
        for person, part in ((self.employee, 'am'), (self.other, (8., 10.))):
            self._leave(part, employee=person)
            row = self._matched(self._on(evening, '14:00', '22:00', employee=person),
                                '14:00', '18:00', '18:30', '22:00')
            self.assertEqual(row.shift_template_id, evening, row.pb_calculation_status)
            self.assertEqual((row.pb_normal_hours, row.pb_deduction_hours), (7.5, 0))
            self.assertNotIn('leave_start', row.pb_attendance_id._pb_policy_values())

    def test_match_follows_the_punches_when_another_shift_was_worked(self):
        # Planned 08:00 with morning leave, but worked 14:00-22:00.
        evening = self._evening()
        self._rules(shift_choice='auto', match_templates=[self.template.id, evening.id])
        self._leave('am')
        row = self._matched(self._shift(), '14:00', '22:00')
        self.assertEqual((row.shift_template_id, row.pb_normal_hours), (evening, 7.5))

    def test_match_accepts_an_arrival_no_shift_start_is_near(self):
        self._rules(shift_choice='auto', match_templates=[self.template.id])
        self._leave('am')
        row = self._matched(self._shift(), '10:30', '17:00')
        self.assertEqual((row.shift_template_id, row.pb_normal_hours), (self.template, 5.5))


@tagged('post_install', '-at_install', 'attreview_v3d')
class TestPartDayRecalculation(PartDayLeaveCase):

    def _late(self, row):
        return row.pb_attendance_id._pb_policy_values()['late_minutes']

    # ---------------------------------------------------------------- 2.j
    def test_decision_after_the_calculation_updates_the_day(self):
        leave = self._leave('am', approve=False)
        row = self._clocked('13:20', '17:00')
        self._cron()
        self.assertTrue(row.pb_calculation_checked_at)
        self.assertEqual((self._late(row), row.pb_normal_hours), (320, 0))
        # the day was just checked: only the leave decision brings it back
        self._decide(leave)
        self.assertFalse(row.pb_calculation_checked_at)
        self.assertFalse(row.pb_attendance_id._pb_policy_valid(self.day))
        self._cron()
        self.assertEqual((self._late(row), row.pb_deduction_hours), (20, 1))
        self.assertAlmostEqual(row.pb_normal_hours, 4 - 20 / 60 - 1)
        self.assertTrue(row.pb_attendance_id._pb_policy_valid(self.day))
        # refused afterwards: back to the shift start
        self._decide(leave, 'refuse')
        self._cron()
        self.assertEqual((self._late(row), row.pb_normal_hours), (320, 0))
        # and a cancelled one the same
        again = self._leave('am')
        self._cron()
        self.assertEqual(self._late(row), 20)
        self._decide(again, 'cancel')
        self._cron()
        self.assertEqual(self._late(row), 320)

    def test_changed_hours_update_the_day(self):
        leave = self._leave((8., 10.))
        row = self._clocked('10:20', '17:00')
        self._cron()
        self.assertEqual(self._late(row), 20)
        self._change(leave, request_hour_to=9.5)
        self.assertEqual(leave.request_hour_to, 9.5)
        self.assertFalse(row.pb_calculation_checked_at)
        self._cron()
        self.assertEqual(self._late(row), 50, row.pb_calculation_status)

    def test_whole_day_leave_asks_for_nothing(self):
        row = self._clocked('08:00', '17:00')
        self._cron()
        checked = row.pb_calculation_checked_at
        self._leave('day')
        self.assertEqual(row.pb_calculation_checked_at, checked)

    def test_closed_day_stays_as_it_was(self):
        leave = self._leave('am', approve=False)
        row = self._clocked('13:20', '17:00')
        proof = row.pb_attendance_id.pb_policy_proof
        reason = {self.day: 'Closed'}
        with patch.object(type(row), '_assert_unfrozen', side_effect=UserError('Closed day')), \
             patch.object(type(self.env['pb.clock.pairing']), '_guards', return_value=reason):
            self._decide(leave)
            self._cron()
            self.assertEqual(row.pb_attendance_id.pb_policy_proof, proof)
            self.assertEqual((self._late(row), row.pb_normal_hours), (320, 0))
            self.assertTrue(row.pb_attendance_id._pb_policy_valid(self.day), 'a closed day is not reported as changed')
        # reopened: the leave counts
        self.assertFalse(row.pb_attendance_id._pb_policy_valid(self.day))
        row.action_recalculate()
        self.assertEqual(self._late(row), 20)

    def test_really_locked_day_is_not_touched(self):
        leave = self._leave('am', approve=False)
        row = self._clocked('13:20', '17:00')
        proof = row.pb_attendance_id.pb_policy_proof
        self.env['pb.wf.lock'].sudo().create({'company_id': self.company.id, 'date': self.day})
        self.assertTrue(row._pb_day_closed())
        self._decide(leave)
        self._cron()
        self.assertEqual(row.pb_attendance_id.pb_policy_proof, proof)
        self.assertTrue(row.pb_attendance_id._pb_policy_valid(self.day))

    def test_approved_week_keeps_its_stamp(self):
        # Pay refuses a signed-off week whose stamp moved: leave approved
        # afterwards must not move it.
        leave = self._leave('am', approve=False)
        row = self._clocked('13:20', '17:00')
        packet = self._close_week()
        stamp = packet._live_stamp()
        self.assertTrue(row._pb_day_closed())
        self._decide(leave)
        self._cron()
        self.assertEqual(self._late(row), 320)
        self.assertEqual(packet._live_stamp(), stamp)

    # ------------------------------------------------- review items 3 and 8
    def test_a_failure_here_never_blocks_a_leave_decision(self):
        row = self._clocked('13:20', '17:00')
        Leave = type(self.env['hr.leave'])

        def broken(_self, _keys):
            self.env.cr.execute('SELECT no_such_column FROM hr_leave')
        logger = 'odoo.addons.pb_attendance_policy.models.leave_recalculation'
        with patch.object(Leave, '_pb_recalculate_days', broken), mute_logger('odoo.sql_db'):
            with self.assertLogs(logger, 'ERROR') as logs:
                leave = self._leave('am')
                self._decide(leave, 'refuse')
                again = self._leave('am')
                again.with_context(leave_skip_state_check=True).sudo().unlink()
            self.assertEqual(len(logs.output), 4)
        self.assertFalse(again.exists())
        self.assertEqual(self.env['hr.leave'].search([('employee_id', '=', self.employee.id)]).state, 'refuse')
        self.assertEqual(self._late(row), 320)

    def test_an_approver_without_attendance_rights_can_approve(self):
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'DEMO Leave approver', 'login': 'demo_part_day_approver',
            'company_id': self.company.id, 'company_ids': [(6, 0, [self.company.id])],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id,
                                  self.env.ref('hr_holidays.group_hr_holidays_manager').id])]})
        self.assertFalse(user.has_group('hr_attendance.group_hr_attendance_officer'))
        leave = self._leave('am', approve=False)
        row = self._clocked('13:20', '17:00')
        self._cron()
        self.assertTrue(row.pb_calculation_checked_at)
        logger = 'odoo.addons.pb_attendance_policy.models.leave_recalculation'
        with self.assertNoLogs(logger, 'ERROR'):
            leave.with_user(user).with_context(leave_skip_state_check=True).write({'state': 'validate'})
            self.env.flush_all()
        self.assertEqual(leave.state, 'validate')
        self.assertFalse(row.pb_calculation_checked_at)
        self._cron()
        self.assertEqual(self._late(row), 20)

    def test_old_closed_day_gains_no_review_row(self):
        from ..models.work_rules import defaults
        old = self.day - timedelta(days=70)
        self.env['pb.work.rules'].create({'name': 'DEMO old rules', 'company_id': self.company.id,
                                          'date_from': old, 'values': defaults()}).action_activate()
        leave = self._leave('am', day=old, approve=False)
        row = self._clocked('13:20', '17:00', day=old)
        before = (row.pb_calculation_status, row.pb_calculation_json, row.pb_calculation_checked_at)
        self._close_week(day=old)
        self._decide(leave)
        self.assertFalse(self.env['pb.work.recalculation'].sudo().search([('roster_id', '=', row.id)]))
        self.assertEqual((row.pb_calculation_status, row.pb_calculation_json, row.pb_calculation_checked_at), before)

    def test_saved_start_cannot_be_chosen_by_a_caller(self):
        self._leave('am')
        row = self._clocked('13:20', '17:00')
        forged = row.with_context(_pb_saved_leave_start=('x', False))
        self.assertEqual(forged._policy_calculate()['late_minutes'], 20)

    def test_corrected_day_follows_the_leave_and_keeps_its_times(self):
        leave = self._leave('am', approve=False)
        row = self._clocked('13:20', '17:00')
        att = row.pb_attendance_id
        att.with_context(**{PB_ATT_CORRECTION_CTX: _CORR_TOKEN}).write({'check_in': self._at(self.day, '13:05')})
        self.assertEqual(self._late(row), 305)
        self.env['hr.attendance.correction'].sudo().create({
            'employee_id': self.employee.id, 'date': self.day, 'correction_type': 'adjust',
            'attendance_id': att.id, 'new_check_in': self._at(self.day, '13:05'),
            'new_check_out': self._at(self.day, '17:00'), 'reason': 'DEMO wrong tap'}).write({'state': 'approved'})
        self.assertTrue(self.env['pb.clock.pairing']._guards(self.employee, {self.day}))
        self._decide(leave)
        self._cron()
        self.assertEqual(self._late(row), 5)
        self.assertEqual((att.check_in, att.pb_entry_source), (self._at(self.day, '13:05'), 'correction'))

    def test_old_day_joins_the_durable_queue(self):
        from ..models.work_rules import defaults
        old = self.day - timedelta(days=70)
        rule = self.env['pb.work.rules'].create({'name': 'DEMO old rules', 'company_id': self.company.id,
                                                 'date_from': old, 'values': defaults()})
        rule.action_activate()
        leave = self._leave('am', day=old, approve=False)
        row = self._clocked('13:20', '17:00', day=old)
        self.assertEqual(self._late(row), 320)
        self._decide(leave)
        item = self.env['pb.work.recalculation'].sudo().search([('roster_id', '=', row.id)])
        self.assertEqual((item.state, item.rule_id), ('queued', rule))
        item._run_one()
        self.assertEqual((item.state, self._late(row)), ('done', 20))


class PartDayPayCase(PartDayLeaveCase):

    def setUp(self):
        super().setUp()
        if 'pb_pay_treatment' not in self.env['hr.leave.type']._fields:
            self.skipTest('Paid and unpaid leave kinds need pb_timeoff.')

    def _facts(self, employees=None, last=None):
        """Read both ways: the run's list (stored) and the payslip (live)."""
        employees = employees or self.employee
        Pay = self.env['pb.clock.payroll']
        stored = Pay.facts_many(employees, self.day, last or self.day)
        live = Pay.facts_many(employees, self.day, last or self.day, live=True)
        self.assertEqual(stored, live)
        return {emp.id: ([b['code'] for b in live[emp.id]['blockers']],
                         {k[6:]: f['value'] for k, f in live[emp.id]['facts'].items()}) for emp in employees}

    def _check(self, worked, leave, paid, **more):
        codes, facts = self._facts()[self.employee.id]
        self.assertEqual(codes, [])
        self.assertEqual((facts['worked_days'], facts['paid_leave_days'], facts['paid_days']), (worked, leave, paid))
        for key, value in more.items():
            self.assertAlmostEqual(facts[key], value, msg=key)
        return facts


@tagged('post_install', '-at_install', 'attreview_v3d')
class TestPartDayPay(PartDayPayCase):

    def test_a_morning_worked_and_paid_afternoon_leave(self):
        self._clocked('08:00', '12:00')
        self._leave('pm')
        self._check(.5, .5, 1.0, paid_normal_hours=4, late_minutes=0, deduction_hours=0)

    def test_b_unpaid_afternoon_leave(self):
        self._clocked('08:00', '12:00')
        self._leave('pm', paid=False)
        self._check(.5, 0, .5)

    def test_c_full_shift_and_half_day_is_one_day(self):
        self._clocked('08:00', '17:00')
        self._leave('pm')
        self._check(1, 0, 1.0)

    def test_d_two_hours_leave_and_six_worked(self):
        self._leave((8., 10.))
        self._clocked('10:00', '17:00')
        self._check(.75, .25, 1.0, late_minutes=0, late_days=0, deduction_hours=0)

    def test_d2_hours_leave_and_early_return_is_capped(self):
        self._leave((8., 10.))
        self._clocked('09:30', '17:00')
        self._check(.8125, .1875, 1.0)

    def test_e_whole_day_leave_and_clock_records_still_clash(self):
        self._clocked('08:00', '12:00')
        self._leave('day')
        codes, facts = self._facts()[self.employee.id]
        self.assertEqual(codes, ['leave_worked'])
        self.assertIsNone(facts['paid_days'])

    def test_e2_whole_day_on_a_half_day_kind_still_clashes(self):
        self._clocked('08:00', '12:00')
        self._leave('am-pm')
        self.assertEqual(self._facts()[self.employee.id][0], ['leave_worked'])

    def test_e3_only_the_whole_days_of_a_long_request_clash(self):
        # Monday afternoon to Tuesday evening: Monday morning was worked.
        tuesday = self.day + timedelta(days=1)
        self._clocked('08:00', '12:00')
        self._leave('pm-pm', last=tuesday)
        self._check(.5, .5, 1.0)
        self._clocked('08:00', '12:00', day=tuesday)
        result = self.env['pb.clock.payroll'].facts_many(self.employee, self.day, tuesday)[self.employee.id]
        self.assertEqual([(b['code'], b['dates']) for b in result['blockers']], [('leave_worked', [str(tuesday)])])

    def test_f_waiting_part_day_leave_still_blocks(self):
        self._clocked('08:00', '12:00')
        self._leave('pm', approve=False)
        codes, facts = self._facts()[self.employee.id]
        self.assertEqual(codes, ['leave_pending'])
        self.assertIsNone(facts['paid_days'])

    def test_g_morning_leave_pays_without_lateness(self):
        self._leave('am')
        self._clocked('13:00', '17:00')
        self._check(.5, .5, 1.0, late_minutes=0, late_days=0, deduction_hours=0, attendance_allowance_factor=1)

    def test_g2_twenty_minutes_after_the_leave(self):
        # 4 h - 20 min - 1 h deduction = 2.666667 h of 8 h
        self._leave('am')
        self._clocked('13:20', '17:00')
        self._check(.333333, .5, .833333, late_minutes=20, late_days=1, deduction_hours=1)

    def test_k_one_persons_leave_does_not_change_the_other(self):
        self._clocked('08:00', '12:00')
        self._clocked('08:20', '17:00', self.other)
        both = self.employee | self.other
        before = self._facts(both)
        self._leave('pm')
        after = self._facts(both)
        self.assertEqual(after[self.other.id], before[self.other.id])
        self.assertEqual(before[self.employee.id][1]['paid_days'], .5)
        self.assertEqual(after[self.employee.id][1]['paid_days'], 1.0)

    def test_l_day_not_worked_is_unchanged(self):
        self._shift()
        self._leave('pm')
        self._check(0, .5, .5)
        self._shift(self.other)
        self._leave((8., 10.), employee=self.other)
        self.assertEqual(self._facts(self.other)[self.other.id][1]['paid_days'], .25)

    def test_m_two_part_requests_on_one_worked_day(self):
        # 10:00-15:00 worked = 4 h; 2 h leave each side = one day
        self._leave((8., 10.))
        self._leave((15., 17.))
        self._clocked('10:00', '15:00')
        self._check(.5, .5, 1.0)

    def test_m2_two_requests_share_one_cap(self):
        # 10:00-17:00 worked = 6 h, so only 2 of the 4 leave hours have room
        self._leave((8., 10.))
        self._leave((15., 17.), paid=False)
        self._clocked('10:00', '17:00')
        self._check(.75, .25, 1.0)

    def test_n_rest_day_worked_as_overtime_leaves_no_room(self):
        self.env['hr.overtime.config'].create({'name': 'DEMO part day rest', 'company_id': self.company.id,
                                               'overtime_type': 'weekend', 'rate_multiplier': 2.0})
        self._leave('pm')
        row = self._clocked('08:00', '17:00', pb_day_kind='weekend')
        self.assertEqual(row.pb_overtime_hours, 8)
        self.env['hr.overtime.request'].search([('employee_id', '=', self.employee.id)]).sudo().write(
            {'state': 'approved', 'approved_hours': 8})
        self._check(0, 0, 0, ot_hours=8)

    def test_o_signature_follows_the_part_of_the_day(self):
        Pay = self.env['pb.clock.payroll']
        self._clocked('08:00', '17:00')
        mark = Pay.signature(self.employee, self.day, self.day)
        leave = self._leave('pm')
        afternoon = Pay.signature(self.employee, self.day, self.day)
        self.assertNotEqual(mark, afternoon)
        self._change(leave, request_date_from_period='am', request_date_to_period='am')
        self.assertNotEqual(Pay.signature(self.employee, self.day, self.day), afternoon)
        self._decide(leave, 'refuse')
        hours = self._leave((8., 10.))
        early = Pay.signature(self.employee, self.day, self.day)
        self._change(hours, request_hour_from=15., request_hour_to=17.)
        self.assertNotEqual(Pay.signature(self.employee, self.day, self.day), early)

    # -------------------------------------------------------- review item 1
    def test_p_leave_after_the_week_was_closed_stops_the_figures(self):
        leave = self._leave('am', approve=False)
        row = self._clocked('13:00', '17:00')
        packet = self._close_week()
        proof, stamp = row.pb_attendance_id.pb_policy_proof, packet._live_stamp()
        self._decide(leave)
        self._cron()
        codes, facts = self._facts()[self.employee.id]
        self.assertEqual(codes, ['leave_closed'])
        self.assertIsNone(facts['paid_days'])
        self.assertEqual((row.pb_attendance_id.pb_policy_proof, packet._live_stamp()), (proof, stamp))
        # reopened and calculated again: one full day
        self.env.cr.execute("UPDATE pb_timesheet_packet SET state='draft' WHERE id=%s", (packet.id,))
        packet.invalidate_recordset()
        row.action_recalculate()
        self._check(.5, .5, 1.0, late_minutes=0, deduction_hours=0)

    def test_p2_week_closed_before_this_release(self):
        # Leave approved before the calculation, but the saved result does not
        # know it: exactly what every earlier closed week looks like.
        self._leave('am')
        with patch.object(type(self.env['hr.shift.planning']), '_pb_part_day_leaves',
                          lambda row: row.env['hr.leave']):
            row = self._clocked('13:00', '17:00')
        self.assertEqual(row.pb_attendance_id._pb_policy_values()['late_minutes'], 300)
        self.assertEqual(self._facts()[self.employee.id][0], ['stale'], 'still open: calculated again soon')
        self._close_week()
        self.assertEqual(self._facts()[self.employee.id][0], ['leave_closed'])

    def test_p3_leave_refused_after_the_week_was_closed(self):
        leave = self._leave('am')
        self._clocked('13:00', '17:00')
        self._close_week()
        self._check(.5, .5, 1.0)
        self._decide(leave, 'refuse')
        self.assertEqual(self._facts()[self.employee.id][0], ['leave_closed'])

    def test_p4_leave_that_moves_nothing_does_not_stop_a_closed_week(self):
        self._clocked('08:00', '12:00')
        self._close_week()
        self._leave('pm')
        self._check(.5, .5, 1.0)

    # --------------------------------------------- review items 5, 6 and 7
    def test_q_person_whose_browser_is_in_another_zone(self):
        self.policy.shift_ids.write({'break_start_offset': 2., 'break_hours': .25,
                                     'second_break_start_offset': 4., 'second_break_hours': 1.})
        self.employee.tz = 'Australia/Sydney'
        self._leave('am')
        self._clocked('13:00', '17:00')
        # 4 h of 7.75 h worked; the leave fills the rest of the day
        self._check(.516129, .483871, 1.0, late_minutes=0)

    def test_q2_whole_day_in_hours_clashes_in_another_zone(self):
        self.employee.tz = 'Australia/Sydney'
        self._leave((8., 17.))
        self._clocked('08:00', '12:00')
        self.assertEqual(self._facts()[self.employee.id][0], ['leave_worked'])

    def _evening_calendar(self, *people):
        """A work calendar that fits the 14:00-22:00 shift."""
        calendar = self.env['resource.calendar'].create({
            'name': 'DEMO evening calendar', 'company_id': self.company.id, 'tz': TZ,
            'attendance_ids': [Command.clear()] + [Command.create({
                'name': 'DEMO evening', 'dayofweek': str(day), 'hour_from': low, 'hour_to': high,
                'day_period': 'afternoon'}) for day in range(5) for low, high in ((14., 18.), (18.5, 22.))]})
        for person in people:
            person.resource_calendar_id = calendar

    def _worked_on(self, template, planned, *taps, employee=None):
        row = self._on(template, *planned, employee=employee)
        for tap in taps:
            self._tap(tap.lstrip('+'), employee, self.day + timedelta(days=tap[0] == '+'))
        row.action_recalculate()
        self.assertTrue(row.pb_attendance_id, row.pb_calculation_status)
        return row

    def _stopped(self, code, employee=None):
        employee = employee or self.employee
        codes, facts = self._facts(employee)[employee.id]
        self.assertEqual((codes, facts['paid_days'], facts['paid_leave_days']), ([code], None, None))

    def test_r_morning_leave_and_an_evening_shift_need_a_person(self):
        # The leave is 08:00-12:00, the shift 14:00-22:00: HR decides.
        evening = self._evening()
        self._leave('am')
        self._worked_on(evening, ('14:00', '22:00'), '14:00', '22:00')
        self._stopped('leave_outside')
        self._leave('am', employee=self.other)
        row = self._worked_on(evening, ('14:00', '22:00'), '18:30', '22:00', employee=self.other)
        self.assertEqual((row.pb_attendance_id._pb_policy_values()['late_minutes'], row.pb_deduction_hours), (270, 3.5))
        self._stopped('leave_outside', self.other)

    # ----------------------------------------------- second review, item 1
    def test_u_evening_leave_outside_the_work_calendar(self):
        evening = self._evening()
        leave = self._leave((20., 22.))
        self.assertEqual(leave.number_of_hours, 0)
        self._worked_on(evening, ('14:00', '22:00'), '14:00', '20:00')
        self._stopped('leave_hours')

    def test_u2_night_leave_outside_the_work_calendar(self):
        night = self._evening(True, 22., 6., (4., 1.), 8., 'night')
        leave = self._leave((22., 23 + 59 / 60))
        self.assertEqual(leave.number_of_hours, 0)
        self._worked_on(night, ('22:00', '+06:00'), '+00:00', '+06:00')
        self._stopped('leave_hours')

    def test_u3_evening_leave_inside_the_work_calendar(self):
        # 5.5 h of 7.5 h worked and 2 h leave
        evening = self._evening()
        self._evening_calendar(self.employee)
        leave = self._leave((20., 22.))
        self.assertEqual(leave.number_of_hours, 2)
        self._worked_on(evening, ('14:00', '22:00'), '14:00', '20:00')
        self._check(.733333, .266667, 1.0, late_minutes=0)

    def test_u4_leave_partly_outside_the_work_calendar(self):
        # 16:00-18:00 is 2 h on the clock and 1 h in the calendar
        leave = self._leave((16., 18.))
        self.assertEqual(leave.number_of_hours, 1)
        self._clocked('08:00', '16:00')
        self._stopped('leave_hours')

    def test_u5_break_and_two_minutes_are_no_difference(self):
        # 12:00-15:00 holds the 1 h break: 2 h leave, 4 h worked
        leave = self._leave((12., 15.))
        self.assertEqual(leave.number_of_hours, 2)
        self._clocked('08:00', '12:00')
        self._check(.5, .25, .75)
        for person, until, codes in ((self.other, 17 + 2 / 60, []), (self._person('DEMO Part day three', '0880103'), 17 + 3 / 60, ['leave_hours'])):
            leave = self._leave((15., until), employee=person)
            self.assertAlmostEqual(leave.number_of_hours, 2, 2)
            self._clocked('08:00', '15:00', person)
            result, facts = self._facts(person)[person.id]
            self.assertEqual((result, facts['paid_days']), (codes, None if codes else 1.0))

    # ----------------------------------------------- second review, item 2
    def test_v_leave_approved_after_the_day_went_to_another_shift(self):
        evening = self._evening()
        self._rules(shift_choice='auto', match_templates=[self.template.id, evening.id])
        leave = self._leave('am', approve=False)
        row = self._matched(self._shift(), '13:00', '17:00')
        self.assertEqual(row.shift_template_id, evening, row.pb_calculation_status)
        self._decide(leave)
        self._cron()
        self.assertEqual((row.shift_template_id, row.pb_normal_hours), (evening, 3))
        self._stopped('leave_outside')
        # approved first: the planned shift and one full day
        self._leave('am', employee=self.other)
        row = self._matched(self._shift(self.other), '13:00', '17:00')
        self.assertEqual(row.shift_template_id, self.template)
        codes, facts = self._facts(self.other)[self.other.id]
        self.assertEqual((codes, facts['worked_days'], facts['paid_leave_days'], facts['paid_days']), ([], .5, .5, 1.0))

    def test_v2_hours_leave_outside_the_shift_worked(self):
        # In the work calendar (08:00-10:00), but the shift was 14:00-22:00.
        evening = self._evening()
        self.assertEqual(self._leave((8., 10.)).number_of_hours, 2)
        self._worked_on(evening, ('14:00', '22:00'), '14:00', '22:00')
        self._stopped('leave_outside')

    # ----------------------------------------------- second review, item 3
    def test_w_worked_holiday_keeps_its_figures(self):
        """Leave is not counted on a public holiday, so morning leave leaves a
        worked one exactly as it was: its overtime is decided, and a day with
        decided overtime cannot be calculated again."""
        self.env['hr.overtime.config'].create({'name': 'DEMO part day holiday', 'company_id': self.company.id,
                                               'overtime_type': 'holiday', 'rate_multiplier': 3.0})
        self.env['resource.calendar.leaves'].create({
            'name': 'DEMO holiday', 'company_id': self.company.id, 'calendar_id': False, 'time_type': 'leave',
            'date_from': self._at(self.day, '00:00'), 'date_to': self._at(self.day, '23:59')})
        Pay = self.env['pb.clock.payroll']
        self.assertIn(self.day, Pay._holidays(self.employee, self.day, self.day)[self.employee.id])
        leave = self._leave('am', approve=False)
        # 08:20-17:00: 8 h - 20 min - 1 h deduction, all of it overtime
        row = self._clocked('08:20', '17:00', pb_day_kind='holiday')
        self.assertAlmostEqual(row.pb_overtime_hours, 8 - 20 / 60 - 1)
        request = self.env['hr.overtime.request'].search([('employee_id', '=', self.employee.id)])
        request.sudo().write({'state': 'approved', 'approved_hours': row.pb_overtime_hours})
        self._cron()
        proof = row.pb_attendance_id.pb_policy_proof
        self._decide(leave)
        self.assertFalse(row.pb_calculation_checked_at, 'the leave decision asks for a new check')
        for checked in (False, True):
            if checked:
                self._cron()
                self.assertTrue(row.pb_calculation_checked_at)
            self.assertEqual(row.pb_attendance_id.pb_policy_proof, proof)
            self._check(0, 0, 0, ot_hours=6.666667, late_minutes=20, deduction_hours=1)

    def test_w2_worked_holiday_with_open_overtime_is_calculated_again(self):
        # Only the punches changed: the usual check still reaches the day.
        self.env['hr.overtime.config'].create({'name': 'DEMO part day holiday', 'company_id': self.company.id,
                                               'overtime_type': 'holiday', 'rate_multiplier': 3.0})
        self._leave('am')
        with patch.object(type(self.env['pb.clock.payroll']), '_holidays',
                          lambda *a: {self.employee.id: {self.day: 'DEMO holiday'}}):
            row = self._clocked('08:20', '16:00', pb_day_kind='holiday')
            self.assertAlmostEqual(row.pb_overtime_hours, 7 - 20 / 60 - 1)
            self._tap('17:00')
            self._cron()
            self.assertAlmostEqual(row.pb_overtime_hours, 8 - 20 / 60 - 1)
            self.env['hr.overtime.request'].search([('employee_id', '=', self.employee.id)]).sudo().write(
                {'state': 'approved', 'approved_hours': row.pb_overtime_hours})
            self._check(0, 0, 0, ot_hours=6.666667, late_minutes=20, deduction_hours=1)

    def test_s_worked_holiday_keeps_its_fingerprint(self):
        self._leave('pm')
        self._clocked('08:00', '17:00')
        from ..models import clock_payroll
        Pay, seen, dumps = self.env['pb.clock.payroll'], [], clock_payroll.json.dumps

        def spy(data, *args, **kwargs):
            seen.append(data)
            return dumps(data, *args, **kwargs)
        with patch.object(clock_payroll.json, 'dumps', spy):
            Pay.signature(self.employee, self.day, self.day)
            with patch.object(type(Pay), '_holidays', lambda *a: {self.employee.id: {self.day: 'DEMO holiday'}}):
                Pay.signature(self.employee, self.day, self.day)
        self.assertEqual(['leave_parts' in data for data in seen], [True, False])

    # ---------------------------------------------------------- decision B
    def test_t_leave_never_gives_back_a_late_deduction(self):
        self._clocked('08:20', '17:00')
        before = self._facts()[self.employee.id][1]
        self._leave('pm')
        self.assertEqual(before['paid_days'], .833333)
        self._check(.833333, 0, .833333, late_minutes=20, deduction_hours=1)

    def test_t2_late_morning_and_afternoon_leave(self):
        self._clocked('08:20', '12:00')
        self._leave('pm')
        self._check(.333333, .5, .833333)

    def test_t3_break_is_not_late_time(self):
        # In at 12:30: 4 working hours late, not 4.5. Two hours worked, taken
        # by the deduction; 2 of the 8 hours are left for the leave.
        self._leave((15., 17.))
        self._clocked('12:30', '15:00')
        self._check(0, .25, .25, deduction_hours=2)

    def test_t4_paid_grace_is_not_late_time(self):
        self.policy.band_ids.filtered(lambda b: not b.minimum).write({'pay_late_minutes': True})
        self._clocked('08:05', '12:00')
        self._leave('pm')
        self._check(.5, .5, 1.0, late_minutes=5)
