"""ATTREVIEW V4-A part 2 — late minutes of the weekly Close follow the
day's saved result when approved time off covers the start of the shift.

Shift 08:00-17:00, break 12:00-13:00. The company allows 15 minutes on the
Close. The tests live here because the Close (`pb_time_pay`) does not need the
attendance rules to be installed.
"""
import logging
from datetime import timedelta
from unittest.mock import patch

from odoo.tests.common import tagged

from .test_part_day_leave import PartDayLeaveCase

_logger = logging.getLogger(__name__)


@tagged('post_install', '-at_install', 'attreview_v4a')
class TestCloseAfterLeave(PartDayLeaveCase):

    def setUp(self):
        super().setUp()
        if 'pb.time.pay' not in self.env:
            self.skipTest('The weekly Close needs pb_time_pay.')
        Rule = self.env['pb.attendance.rule'].sudo()
        Rule.search([]).write({'active': False})
        Rule.create({'name': 'DEMO grace', 'company_id': self.company.id, 'grace_in_minutes': 15,
                     'grace_out_minutes': 15, 'open_checkout_hours': 16})
        self.department = self.env['hr.department'].create({'name': 'DEMO floor', 'company_id': self.company.id})
        (self.employee | self.other).department_id = self.department
        monday = self.day - timedelta(days=self.day.weekday())
        self.ctx = (self.department.id, monday.isoformat(), '')

    def _saved(self, row):
        return row.pb_attendance_id._pb_policy_values()['late_minutes']

    def _close(self, employee=None):
        self.payload = self.env['pb.time.pay']._close_payload(*self.ctx)
        return [(r['kind'], r['minutes'], r['expected'], r['actual'], r['state'])
                for r in self.payload['late'] if r['employee_id'] == (employee or self.employee).id]

    def _open(self):
        return self.payload['late_stats']['open']

    def _confirm(self, key=None):
        key = key or '%s:%s:late' % (self.employee.id, self.day.isoformat())
        return self.env['pb.time.pay'].decide_late([key], 'confirmed', False, *self.ctx)['decided']

    def _confirmed_minutes(self):
        """What the late-minutes pay item can take."""
        return sum(self.env['pb.time.late'].sudo().search([
            ('employee_id', '=', self.employee.id), ('state', '=', 'confirmed')]).mapped('minutes'))

    def _reopen(self, packet):
        self.env.cr.execute("UPDATE pb_timesheet_packet SET state='draft' WHERE id=%s", (packet.id,))
        packet.invalidate_recordset()

    MORNING = [('late', 20, '13:00', '13:20', 'open')]

    # ------------------------------------------------------------ open week
    def test_morning_off_then_twenty_minutes_late(self):
        self._leave('am')
        row = self._clocked('13:20', '17:00')
        self.assertEqual((self._saved(row), row.pb_deduction_hours), (20, 1))
        self.assertEqual((self._close(), self._open()), (self.MORNING, 1))
        self.assertEqual(self._confirm(), 1)
        self.assertEqual(self._confirmed_minutes(), 20)
        self.assertEqual((self._close(), self._open()), ([('late', 20, '13:00', '13:20', 'confirmed')], 0))
        late = self.env['pb.time.late'].sudo().search([('employee_id', '=', self.employee.id)])
        self.assertEqual((late.expected_at, late.actual_at, late.from_day_result),
                         (self._at(self.day, '13:00'), self._at(self.day, '13:20'), True))

    def test_on_time_or_within_the_minutes_allowed(self):
        self._leave('am')
        self._clocked('13:00', '17:00')
        self._leave('am', employee=self.other)
        row = self._clocked('13:10', '17:00', self.other)
        self.assertEqual(self._saved(row), 10)
        self.assertEqual((self._close(), self._close(self.other), self._open()), ([], [], 0))

    def test_time_off_that_does_not_move_the_start_shows_nothing(self):
        # Approved time off must never be counted as lateness; an afternoon off
        # shows nothing either, as before.
        cases = [((9., 12.), '13:00', 300), ((8 + 5 / 60, 12.), '13:00', 300), ((10., 12.), '13:20', 320),
                 ('pm', '08:20', 20), ((15., 17.), '08:20', 20)]
        for n, (part, arrived, saved) in enumerate(cases):
            day = self.day + timedelta(days=n)
            self._leave(part, day=day)
            row = self._clocked(arrived, '12:00' if part == 'pm' else '15:00' if saved == 20 else '17:00', day=day)
            self.assertEqual((self._saved(row), row.pb_attendance_id._pb_policy_values().get('leave_start')),
                             (saved, None), part)
        self.assertEqual((self._close(), self._open()), ([], 0))

    def test_second_time_off_before_the_clock_in_is_not_lateness(self):
        self._leave((8., 9.))
        self._leave((10., 12.))
        row = self._clocked('13:00', '17:00')
        self.assertEqual(self._saved(row), 240)
        self.assertEqual((self._close(), self._open()), ([], 0))

    def test_second_time_off_after_the_clock_in_changes_nothing(self):
        self._leave((8., 9.))
        self._leave((15., 17.))
        self.assertEqual(self._saved(self._clocked('09:20', '15:00')), 20)
        self.assertEqual(self._close(), [('late', 20, '09:00', '09:20', 'open')])

    def test_minutes_confirmed_before_the_leave_was_approved(self):
        # As before this change: an afternoon off approved later leaves the
        # decision "changed"; the open week behaves the same as the approved one.
        self._clocked('08:20', '12:00')
        self._confirm()
        self._leave('pm')
        self._cron()
        for close in (lambda: None, self._close_week):
            close()
            self.assertEqual([r for r in self._close() if r[0] == 'late'], [('late', 0, '', '', 'confirmed')])
            self.assertTrue([r for r in self.payload['late'] if r['kind'] == 'late'][0]['changed'])

    def test_day_without_leave_stays_as_it_was(self):
        self._clocked('08:20', '16:40')
        self.assertEqual(self._close(), [('early', 20, '17:00', '16:40', 'open'),
                                         ('late', 20, '08:00', '08:20', 'open')])
        self.assertFalse([r for r in self.payload['late'] if 'from_day_result' in r])
        self._confirm()
        self.assertFalse(self.env['pb.time.late'].sudo().search([
            ('employee_id', '=', self.employee.id)]).from_day_result)

    def test_night_shift_with_leave_until_midnight(self):
        night = self._evening(True, 22., 6., (4., 1.), 8., 'night')
        self._leave((22., 24.))
        row = self._on(night, '22:00', '+06:00')
        self._tap('00:20', day=self.day + timedelta(days=1))
        self._tap('06:00', day=self.day + timedelta(days=1))
        row.action_recalculate()
        self.assertEqual(self._saved(row), 20)
        # the clock-out in the morning belongs to the next day, as before
        self.assertEqual(self._close(), [('late', 20, '00:00', '00:20', 'open'),
                                         ('early', 660, '17:00', '06:00', 'open')])
        self.assertEqual([r['date'] for r in self.payload['late']],
                         [str(self.day), str(self.day + timedelta(days=1))])

    # ------------------------------------------- days that are not lateness
    def test_whole_day_off_in_hours_is_a_clash_not_lateness(self):
        self._leave((8., 17.))
        row = self._clocked('13:20', '17:00')
        self.assertEqual(self._saved(row), 320)
        self.assertEqual(self._close(), [])

    def test_public_holiday_shows_nothing(self):
        self.env['resource.calendar.leaves'].create({
            'name': 'DEMO holiday', 'company_id': self.company.id, 'calendar_id': False, 'time_type': 'leave',
            'date_from': self._at(self.day, '00:00'), 'date_to': self._at(self.day, '23:59')})
        self._leave('am')
        row = self._clocked('13:20', '17:00')
        self.assertEqual(self._saved(row), 320)
        self.assertEqual(self._close(), [])

    # -------------------------------------------- 1. signed-off or locked
    def _closed_day_gains_nothing(self, close, reopen):
        self._leave('am')
        self.assertEqual(self._saved(self._clocked('13:20', '17:00')), 20)
        state = close()
        self.assertEqual((self._close(), self._open()), ([], 0))
        self.assertEqual((self._confirm(), self._confirmed_minutes()), (0, 0))
        reopen(state)
        self.assertEqual((self._close(), self._open()), (self.MORNING, 1))

    def _lock(self):
        return self.env['pb.wf.lock'].sudo().create({'company_id': self.company.id, 'date': self.day})

    def test_approved_week_gains_no_row(self):
        self._closed_day_gains_nothing(self._close_week, self._reopen)

    def test_locked_day_gains_no_row(self):
        self._closed_day_gains_nothing(self._lock, lambda lock: lock.write({'state': 'open'}))

    def test_week_waiting_for_approval_gains_no_row(self):
        def close():
            packet = self._close_week()
            self.env.cr.execute("UPDATE pb_timesheet_packet SET state='pending' WHERE id=%s", (packet.id,))
            packet.invalidate_recordset()
            return packet
        self._closed_day_gains_nothing(close, self._reopen)

    def test_minutes_confirmed_while_open_stay_confirmed(self):
        self._leave('am')
        self._clocked('13:20', '17:00')
        self._confirm()
        for close in (self._close_week, self._lock):
            close()
            self.assertEqual((self._close(), self._open()), ([('late', 20, '13:00', '13:20', 'confirmed')], 0))
            self.assertFalse(self.payload['late'][0]['changed'])
            self.assertEqual(self._confirmed_minutes(), 20)

    # ------------------------------------- 2. a result that no longer fits
    FROM_START = [('late', 320, '08:00', '13:20', 'open')]

    def test_leave_approved_after_the_calculation(self):
        leave = self._leave('am', approve=False)
        row = self._clocked('13:20', '17:00')
        self.assertEqual(self._close(), self.FROM_START)
        self._decide(leave)
        self.assertEqual((self._saved(row), self._close()), (320, []))
        self._cron()
        self.assertEqual((self._saved(row), self._close()), (20, self.MORNING))

    def test_leave_refused_or_cancelled_after_the_calculation(self):
        for state in ('refuse', 'cancel'):
            leave = self._leave('am')
            row = self._clocked('13:20', '17:00') if state == 'refuse' else row
            self._cron()
            self.assertEqual((self._saved(row), self._close()), (20, self.MORNING))
            self._decide(leave, state)
            self.assertEqual((self._saved(row), self._close()), (20, self.FROM_START), state)
            self._cron()
            self.assertEqual((self._saved(row), self._close()), (320, self.FROM_START), state)

    def test_leave_refused_after_the_week_was_approved(self):
        leave = self._leave('am')
        row = self._clocked('13:20', '17:00')
        self._close_week()
        self._decide(leave, 'refuse')
        self.assertEqual((self._saved(row), self._close()), (20, self.FROM_START))

    def test_leave_made_shorter_after_the_calculation(self):
        leave = self._leave((8., 12.))
        row = self._clocked('13:20', '17:00')
        self.assertEqual((self._saved(row), self._close()), (20, self.MORNING))
        self._change(leave, request_hour_to=10.)
        self.assertEqual((self._saved(row), self._close()), (20, []))
        self._cron()
        self.assertEqual((self._saved(row), self._close()), (200, [('late', 200, '10:00', '13:20', 'open')]))

    # ---------------------------------------------------------- 4. queries
    def _queries(self):
        self.env.flush_all()
        self.env.invalidate_all()
        before = self.env.cr.sql_log_count
        _rows, late = self.env['pb.time.pay']._week(self.employee | self.other, self.day, self.day + timedelta(days=6))
        return self.env.cr.sql_log_count - before, sum(1 for r in late if r.get('from_day_result'))

    def test_queries_do_not_grow_with_the_days(self):
        days = [(person, self.day + timedelta(days=n)) for n in range(5) for person in (self.employee, self.other)]
        rows = {}
        for person, day in days:
            rows[person, day] = self._clocked('13:20', '17:00', person, day)
        self._queries()         # fills what is read once per server
        counts = {}
        for number, (person, day) in enumerate(days, 1):
            self._leave('am' if number % 4 else (8., 12.), employee=person, day=day)
            rows[person, day].action_recalculate()
            counts[number], found = self._queries()
            self.assertEqual(found, number)
        self.assertEqual(len({counts[n] for n in range(2, 11)}), 1, counts)
        self.assertLessEqual(counts[10] - counts[1], 1, counts)
        _logger.info('Close queries by days with part-day leave: %s', counts)

    def test_same_answer_as_the_attendance_rules(self):
        """The batched check gives what `_pb_leave_start_now` gives per day,
        and only a start moved by the leave counts."""
        # a second break 13:00-13:30 from the work rules moves the due time
        self._rules(capture_after_hours=2, overtime_breaks=[{'start': '13:00', 'minutes': 30}])
        TP, seen = type(self.env['pb.time.pay']), []
        fits = TP._leave_fits

        def spy(model, shift, leaves, saved, rules):
            answer = fits(model, shift, leaves, saved, rules)
            self.assertEqual(len(rules), 1)
            now = shift._pb_leave_start_now()
            self.assertEqual(answer[0], bool(now) and now == saved.get('leave_start'))
            seen.append(answer[0])
            return answer
        parts = ('am', 'pm', (8., 10.), (10., 12.), (8., 12.))
        rows = []
        for n, part in enumerate(parts):
            day = self.day + timedelta(days=n)
            for person in (self.employee, self.other):
                # one leave approved before the calculation, one after
                leave = self._leave(part, person, day, approve=person == self.employee)
                rows.append(self._clocked('13:20', '17:00', person, day))
                if person == self.other:
                    self._decide(leave)
        with patch.object(TP, '_leave_fits', spy):
            self._close()
        # fits: am, 8-10 and 8-12, approved before the calculation
        self.assertEqual((len(seen), seen.count(True), seen.count(False)), (10, 3, 7))
