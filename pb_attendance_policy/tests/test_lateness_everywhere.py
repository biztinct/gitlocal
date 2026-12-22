"""ATTREVIEW V4-A part 2 — lateness after approved time off is one figure.

Shift 08:00-17:00, morning off, the afternoon starts at 13:00, clock-in 13:20:
20 minutes late in the saved result, on HR's exception list, in the "late this
week" figure and in the weekly Close. All of them read the saved result.
"""
from datetime import timedelta
from unittest.mock import patch

from odoo.tests.common import tagged

from .test_part_day_leave import PartDayLeaveCase


@tagged('post_install', '-at_install', 'attreview_v4a')
class TestLatenessEverywhere(PartDayLeaveCase):

    def setUp(self):
        super().setUp()
        Rule = self.env['pb.attendance.rule'].sudo()
        Rule.search([]).write({'active': False})
        Rule.create({'name': 'DEMO grace', 'company_id': self.company.id, 'grace_in_minutes': 15,
                     'grace_out_minutes': 15, 'open_checkout_hours': 16})
        self.department = self.env['hr.department'].create({'name': 'DEMO floor', 'company_id': self.company.id})
        (self.employee | self.other).department_id = self.department

    def _saved(self, row):
        return row.pb_attendance_id._pb_policy_values()['late_minutes']

    # ------------------------------------------------------ exception list
    def _list(self, employee=None):
        rows = self.env['pb.attendance.exception.engine']._get_exceptions(
            employee or self.employee, self.day - timedelta(days=1), self.day + timedelta(days=1))
        return [(r['kind'], r['minutes'], r['detail']) for r in rows]

    def _week_figure(self):
        return self.env['pb.attendance.flow']._late_pct_week(
            self.employee, self.day, self.day + timedelta(days=6))

    AFTER = 'Checked in 20 min after the approved time off ended.'

    def test_list_shows_twenty_minutes(self):
        self._leave('am')
        row = self._clocked('13:20', '17:00')
        self.assertEqual((self._saved(row), row.pb_deduction_hours), (20, 1))
        self.assertEqual(self._list(), [('late', 20, self.AFTER)])
        self.assertEqual(self._week_figure(), 100)

    def test_list_is_empty_when_on_time(self):
        self._leave('am')
        self._clocked('13:00', '17:00')
        self.assertEqual(self._list(), [])
        self.assertEqual(self._week_figure(), 0)
        # 10 minutes: inside the 15 minutes the company allows on this list
        self._leave('am', employee=self.other)
        row = self._clocked('13:10', '17:00', self.other)
        self.assertEqual(self._saved(row), 10)
        self.assertEqual(self._list(self.other), [])

    def test_list_reads_the_saved_result_not_the_shift_start(self):
        # Some shifts also carry their own clock times. Leave in hours from
        # 08:00 to 10:00, in at 10:20: 20 minutes, not 140.
        self._leave((8., 10.))
        row = self._clocked('10:20', '17:00')
        row.write({'actual_check_in': self._at(self.day, '10:20'), 'actual_check_out': self._at(self.day, '17:00')})
        self.assertEqual(row.compliance_status, 'late')
        self.assertEqual(self._list(), [('late', 20, self.AFTER)])
        self._leave((8., 10.), employee=self.other)
        other = self._clocked('10:05', '17:00', self.other)
        other.write({'actual_check_in': self._at(self.day, '10:05'), 'actual_check_out': self._at(self.day, '17:00')})
        self.assertEqual(other.compliance_status, 'late')
        self.assertEqual(self._list(self.other), [])

    def test_list_without_leave_is_as_before(self):
        row = self._clocked('08:20', '17:00')
        self.assertEqual(self._saved(row), 20)
        self.assertEqual(self._list(), [])
        self.assertEqual(self._week_figure(), 0)
        row.actual_check_in = self._at(self.day, '08:20')
        self.assertEqual(self._list(), [('late', 20, 'Checked in 20 min after the shift start.')])
        self.assertEqual(self._week_figure(), 100)

    def test_list_keeps_a_closed_day(self):
        # Closed before the leave was approved: 320 minutes stay in the saved
        # result, and nothing new shows.
        leave = self._leave('am', approve=False)
        row = self._clocked('13:20', '17:00')
        self._close_week()
        self._decide(leave)
        self.assertEqual(self._saved(row), 320)
        self.assertEqual(self._list(), [])

    def test_night_shift_after_leave_is_not_a_missing_punch(self):
        # 22:00-06:00 with leave until midnight: the clock-in is on the next day.
        night = self._evening(True, 22., 6., (4., 1.), 8., 'night')
        self._leave((22., 24.))
        row = self._on(night, '22:00', '+06:00')
        self._tap('00:20', day=self.day + timedelta(days=1))
        self._tap('06:00', day=self.day + timedelta(days=1))
        row.action_recalculate()
        self.assertEqual(self._saved(row), 20)
        self.assertEqual(self._list(), [('late', 20, self.AFTER)])

    # --------------------------------------------------------------- Close
    def _close(self, employee=None):
        """The late and early rows of the weekly Close."""
        if 'pb.time.pay' not in self.env:
            self.skipTest('The weekly Close needs pb_time_pay.')
        monday = self.day - timedelta(days=self.day.weekday())
        self.ctx = (self.department.id, monday.isoformat(), '')
        self.payload = self.env['pb.time.pay']._close_payload(*self.ctx)
        return [(r['kind'], r['minutes'], r['expected'], r['actual'], r['state'])
                for r in self.payload['late'] if r['employee_id'] == (employee or self.employee).id]

    def test_close_shows_twenty_minutes_and_records_them(self):
        self._leave('am')
        row = self._clocked('13:20', '17:00')
        self.assertEqual(self._saved(row), 20)
        self.assertEqual(self._close(), [('late', 20, '13:00', '13:20', 'open')])
        self.assertEqual(self.payload['late_stats']['open'], 1)
        key = self.payload['late'][0]['key']
        result = self.env['pb.time.pay'].decide_late([key], 'confirmed', False, *self.ctx)
        self.assertEqual((result['decided'], result['skipped']), (1, []))
        decided = self.env['pb.time.late'].sudo().search([('employee_id', '=', self.employee.id)])
        # what pay takes, and what the person sees on their own page
        self.assertEqual((decided.minutes, decided.state, decided.expected_at, decided.actual_at),
                         (20, 'confirmed', self._at(self.day, '13:00'), self._at(self.day, '13:20')))
        self.assertEqual(self._close(), [('late', 20, '13:00', '13:20', 'confirmed')])
        self.assertEqual(self.payload['late_stats']['open'], 0)

    def test_close_is_empty_when_on_time(self):
        self._leave('am')
        self._clocked('13:00', '17:00')
        self.assertEqual(self._close(), [])

    def test_close_shows_a_late_morning_before_an_afternoon_off(self):
        self._leave('pm')
        row = self._clocked('08:20', '12:00')
        self.assertEqual(self._saved(row), 20)
        self.assertEqual(self._close(), [('late', 20, '08:00', '08:20', 'open')])

    def test_close_without_leave_is_as_before(self):
        self._clocked('08:20', '16:40')
        self.assertEqual(self._close(), [('early', 20, '17:00', '16:40', 'open'),
                                         ('late', 20, '08:00', '08:20', 'open')])

    def test_close_waits_for_a_result_that_knows_the_leave(self):
        leave = self._leave('am', approve=False)
        row = self._clocked('13:20', '17:00')
        self.assertEqual(self._close(), [('late', 320, '08:00', '13:20', 'open')])
        self._decide(leave)
        self.assertEqual(self._saved(row), 320)
        self.assertEqual(self._close(), [], 'never 320 with approved leave')
        self._cron()
        self.assertEqual(self._close(), [('late', 20, '13:00', '13:20', 'open')])

    def test_close_without_attendance_rules_is_as_before(self):
        self._leave('am')
        self._clocked('13:20', '17:00')
        with patch.object(type(self.env['pb.attendance.exception.engine']), '_saved_lateness',
                          lambda *a, **k: {}):
            self.assertEqual(self._close(), [])

    def test_close_gains_no_row_on_a_locked_day(self):
        self._leave('pm')
        self._clocked('08:20', '12:00')
        lock = self.env['pb.wf.lock'].sudo().create({'company_id': self.company.id, 'date': self.day})
        self.assertEqual(self._close(), [])
        self.assertEqual(self.payload['late_stats']['open'], 0)
        lock.state = 'open'
        self.assertEqual(self._close(), [('late', 20, '08:00', '08:20', 'open')])

    def test_close_keeps_a_day_locked_before_the_leave(self):
        leave = self._leave('am', approve=False)
        row = self._clocked('13:20', '17:00')
        self.env['pb.wf.lock'].sudo().create({'company_id': self.company.id, 'date': self.day})
        self._decide(leave)
        self._cron()
        self.assertEqual(self._saved(row), 320)
        self.assertEqual(self._close(), [])

    def test_close_keeps_a_decision_after_the_lock(self):
        self._leave('pm')
        self._clocked('08:20', '12:00')
        self._close()
        self.env['pb.time.pay'].decide_late([self.payload['late'][0]['key']], 'confirmed', False, *self.ctx)
        self.env['pb.wf.lock'].sudo().create({'company_id': self.company.id, 'date': self.day})
        self.assertEqual(self._close(), [('late', 20, '08:00', '08:20', 'confirmed')])
        self.assertEqual((self.payload['late'][0]['changed'], self.payload['late_stats']['open']), (False, 0))
