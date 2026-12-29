# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 4 fix round 1 (D) — the portal's "Request a fix".

* A night shift (10:00 PM in, 06:00 AM out) is a clock-out on the NEXT day:
  the request goes through and the week shows it with "+1".
* A refused request saves nothing — not one broken draft per try.
* A day that is not a date gets one plain sentence.
"""
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests.common import tagged

from .common import EssWorkforceCase


@tagged('post_install', '-at_install')
class TestS4Fix1Portal(EssWorkforceCase):

    def _day(self, back=2):
        return fields.Date.context_today(self.env['hr.employee']) - timedelta(days=back)

    def _count(self):
        return self.env['hr.attendance.correction'].sudo().search_count(
            [('employee_id', '=', self.emp_a.id)])

    def test_night_shift_fix_goes_through_with_the_out_on_the_next_day(self):
        day = self._day()
        res = self._as(self.user_a).request_fix(
            day.isoformat(), 'Night shift, the clock missed me', '22:00', '06:00')
        corr = self.env['hr.attendance.correction'].sudo().browse(res['id'])
        self.assertEqual(corr.state, 'submitted')
        self.assertEqual(corr.new_check_out - corr.new_check_in, timedelta(hours=8))
        ess = self.env['pb.ess.workforce']
        self.assertEqual(ess._fix_times(corr, ess._tzinfo(self.emp_a)), '10:00 PM – 06:00 AM +1')
        for lang, status, times in [('vi_VN', 'Đang chờ duyệt', '22:00 – 06:00 +1'),
                                    ('id_ID', 'Menunggu persetujuan', '22.00 – 06.00 +1')]:
            if not self.env['res.lang']._lang_get(lang):
                self.env['res.lang']._activate_lang(lang)
            monday = day - timedelta(days=day.weekday())
            week = self._as(self.user_a).with_context(lang=lang).get_my_week(monday.isoformat())
            self.assertTrue(week['clock_24'])
            row, = [d for d in week['days'] if d['date'] == day.isoformat()]
            self.assertEqual(row['fix']['times'], times)
            self.assertEqual(row['fix']['state_label'], status)
        # a day shift has no "+1"
        day2 = self._day(3)
        res2 = self._as(self.user_a).request_fix(day2.isoformat(), 'Day shift', '08:00', '17:00')
        corr2 = self.env['hr.attendance.correction'].sudo().browse(res2['id'])
        self.assertEqual(ess._fix_times(corr2, ess._tzinfo(self.emp_a)), '08:00 AM – 05:00 PM')

    def test_a_refused_request_saves_nothing(self):
        before = self._count()
        Corr = type(self.env['hr.attendance.correction'])

        def refuse(self_):
            raise UserError('refused for the test')

        with patch.object(Corr, 'action_submit', refuse):
            for _try in range(3):
                with self.assertRaises(UserError):
                    self._as(self.user_a).request_fix(
                        self._day().isoformat(), 'Try again', '22:00', '06:00')
        self.assertEqual(self._count(), before, 'a refused request left a draft behind')

    def test_a_day_that_is_not_a_date_reads_as_one_plain_sentence(self):
        before = self._count()
        for bad in ('not-a-day', '2026-13-45', "1' OR '1'='1"):
            with self.assertRaises(UserError) as caught:
                self._as(self.user_a).request_fix(bad, 'Changed form', '08:00', '17:00')
            self.assertEqual(str(caught.exception.args[0]), 'Pick the day you want corrected.')
        self.assertEqual(self._count(), before)

    def test_equal_times_are_refused_and_nothing_is_saved(self):
        before = self._count()
        with self.assertRaises(UserError) as caught:
            self._as(self.user_a).request_fix(
                self._day().isoformat(), 'Same time', '09:00', '09:00')
        self.assertEqual(str(caught.exception.args[0]), 'Clock-out must be after clock-in.')
        self.assertEqual(self._count(), before)

    def test_a_clock_out_over_16_hours_later_is_refused_and_nothing_is_saved(self):
        before = self._count()
        with self.assertRaises(UserError) as caught:
            self._as(self.user_a).request_fix(
                self._day().isoformat(), 'AM and PM mixed up', '09:00', '05:00')
        self.assertEqual(str(caught.exception.args[0]),
                         'That is more than 16 hours. Check AM and PM.')
        self.assertEqual(self._count(), before)

    def test_a_15_hour_night_shift_is_accepted(self):
        res = self._as(self.user_a).request_fix(
            self._day().isoformat(), 'Long night', '20:00', '11:00')
        corr = self.env['hr.attendance.correction'].sudo().browse(res['id'])
        self.assertEqual(corr.new_check_out - corr.new_check_in, timedelta(hours=15))
