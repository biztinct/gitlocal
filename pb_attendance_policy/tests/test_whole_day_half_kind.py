"""ATTREVIEW V4-A part 1 — whole days off on a leave kind that allows half days.

Such a request was paid as half a day for every day in it. Now a day is half
only when the request starts in the afternoon or ends in the morning on it.
Fixtures and shift: see `test_part_day_leave`.
"""
from datetime import timedelta
from unittest.mock import patch

from odoo.tests.common import tagged

from .test_part_day_leave import PartDayPayCase


@tagged('post_install', '-at_install', 'attreview_v4a')
class TestWholeDayOnHalfDayKind(PartDayPayCase):

    def _signature(self, last=None, old=False):
        """The fingerprint now, or (`old`) as it was when every day of such a
        request was half a day."""
        Pay = self.env['pb.clock.payroll']
        if not old:
            return Pay.signature(self.employee, self.day, last or self.day)
        with patch.object(type(Pay), '_half_day_share', lambda *a: 0.5):
            return Pay.signature(self.employee, self.day, last or self.day)

    def _paid(self, first, last=None):
        result = self.env['pb.clock.payroll'].facts_many(self.employee, first, last or first)[self.employee.id]
        self.assertEqual(result['blockers'], [])
        return result['facts']['clock.paid_leave_days']['value'], result['facts']['clock.paid_days']['value']

    def _three_shifts(self):
        days = [self.day + timedelta(days=n) for n in range(3)]
        for day in days:
            self._shift(day=day)
        return days

    # ------------------------------------------------------------- one day
    def test_whole_day_not_worked_is_one_day(self):
        self._shift()
        self.assertTrue(self._leave('am-pm').request_unit_half, 'fixture: the mark that was read as half a day')
        self._check(0, 1.0, 1.0)

    def test_whole_day_on_an_unpaid_kind_pays_nothing(self):
        self._shift()
        self._leave('am-pm', paid=False)
        self._check(0, 0, 0)

    def test_real_half_days_stay_half(self):
        self._shift()
        self._leave('am')
        self._check(0, .5, .5)
        self._shift(self.other)
        self._leave('pm', employee=self.other)
        self.assertEqual(self._facts(self.other)[self.other.id][1]['paid_days'], .5)

    def test_morning_and_afternoon_as_two_requests(self):
        self._shift()
        self._leave('am')
        self._leave('pm')
        self._check(0, 1.0, 1.0)

    def test_whole_day_with_clock_records_still_stops(self):
        self._clocked('08:00', '12:00')
        self._leave('am-pm')
        self._stopped_by_clash()

    def _stopped_by_clash(self):
        codes, facts = self._facts()[self.employee.id]
        self.assertEqual((codes, facts['paid_days']), (['leave_worked'], None))

    def test_afternoon_to_morning_of_one_day_is_read_as_half(self):
        # The leave form cannot save this; old or imported rows may hold it.
        self._shift()
        leave = self._leave('am')
        leave.flush_recordset()
        self.env.cr.execute("UPDATE hr_leave SET request_date_from_period='pm', request_date_to_period='am' "
                            "WHERE id=%s", (leave.id,))
        leave.invalidate_recordset()
        self.assertEqual((leave.request_date_from_period, leave.request_date_to_period), ('pm', 'am'))
        self._check(0, .5, .5)
        self.assertEqual(self._signature(), self._signature(old=True))

    # -------------------------------------------------------- several days
    def test_three_days_from_afternoon_to_morning(self):
        days = self._three_shifts()
        self._leave('pm-am', last=days[2])
        self.assertEqual([self._paid(day) for day in days], [(.5, .5), (1.0, 1.0), (.5, .5)])
        self.assertEqual(self._paid(days[0], days[2]), (2.0, 2.0))

    def test_three_whole_days(self):
        days = self._three_shifts()
        self._leave('am-pm', last=days[2])
        self.assertEqual(self._paid(days[0], days[2]), (3.0, 3.0))

    def test_work_before_a_long_request(self):
        # Monday morning worked, then away until Wednesday midday.
        self._clocked('08:00', '12:00')
        days = [self.day + timedelta(days=n) for n in range(3)]
        for day in days[1:]:
            self._shift(day=day)
        self._leave('pm-am', last=days[2])
        self.assertEqual(self._paid(days[0], days[2]), (2.0, 2.5))

    def test_whole_day_kind_is_unchanged(self):
        days = self._three_shifts()
        self._leave('day', last=days[2])
        self.assertEqual(self._paid(days[0], days[2]), (3.0, 3.0))
        self.assertEqual(self._signature(days[2]), self._signature(days[2], old=True))

    # --------------------------------------------------------- fingerprint
    def test_signature_moves_for_a_whole_day(self):
        self._shift()
        self._leave('am-pm')
        self.assertNotEqual(self._signature(), self._signature(old=True))

    def test_signature_stays_for_everything_else(self):
        days = self._three_shifts()
        self.assertEqual(self._signature(days[2]), self._signature(days[2], old=True), 'no leave')
        leave = self._leave('pm-am', last=days[1])
        # Monday afternoon and Tuesday morning: two real half days
        self.assertEqual(self._signature(days[2]), self._signature(days[2], old=True))
        self._decide(leave, 'refuse')
        self._leave('am-pm', approve=False)
        self.assertEqual(self._signature(days[2]), self._signature(days[2], old=True), 'waiting')

    def test_signature_reads_only_days_that_count(self):
        # Friday afternoon to Monday morning: the weekend in between is not
        # due, so nothing was underpaid. With a Saturday shift it was.
        friday, saturday = self.day + timedelta(days=4), self.day + timedelta(days=5)
        monday = self.day + timedelta(days=7)
        self._shift(day=friday)
        self._shift(day=monday)
        self._leave('pm-am', day=friday, last=monday)
        self.assertEqual(self._paid(self.day, monday), (1.0, 1.0))
        self.assertEqual(self._signature(monday), self._signature(monday, old=True))
        self._shift(day=saturday)
        self.assertEqual(self._paid(self.day, monday), (2.0, 2.0))
        self.assertNotEqual(self._signature(monday), self._signature(monday, old=True))
