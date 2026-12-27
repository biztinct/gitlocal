"""The payroll calendar facade, using the pay team's real permissions."""
from datetime import date, datetime

from dateutil.relativedelta import relativedelta

from odoo import Command
from odoo.addons.pb_hr_payroll_formula.pay_calendar import company_calendar
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged, new_test_user


@tagged('post_install', '-at_install')
class TestPaycalMonths(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company, cls.other = cls.env['res.company'].create([dict(name='East office'), dict(name='West office')])
        head = new_test_user(cls.env, login='calendar-head', groups='pb_comp_ben.group_comp_head',
                             company_id=cls.company.id, company_ids=[Command.set((cls.company | cls.other).ids)])
        member = new_test_user(cls.env, login='calendar-member', groups='pb_comp_ben.group_comp_user',
                               company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.service = cls.env['pb.paycal'].with_user(head).with_context(allowed_company_ids=[cls.company.id, cls.other.id])
        cls.reader = cls.env['pb.paycal'].with_user(member).with_context(allowed_company_ids=cls.company.ids)
        cls.calendar = cls.service.env['pb.payroll.calendar']

    def test_build_skip_clamp_and_save_exact_dates(self):
        result = self.service.build_year('31', '1', '2040-12-15', months='2', offsets='3,0')
        first, second = self.calendar.browse(result['ids'])
        self.assertEqual((result['created'], result['skipped']), (2, 0))
        self.assertEqual(first.company_id, self.company)
        self.assertEqual((first.month, first.cutoff_date, first.pay_date),
                         (date(2040, 12, 1), date(2040, 12, 28), date(2041, 1, 1)))
        self.assertEqual(second._offsets(), [3, 0])
        self.assertTrue(self.service.save_month(second.id, dict(
            cutoff_date='2041-01-29', pay_date='2041-01-31', reminder_offset_days='2,0',
            notes='Month end', state='closed', company_id=self.other.id)))
        self.assertEqual(self.service.build_year(10, 15, '2040-12-01', months=2),
                         dict(created=0, skipped=2, ids=[]))
        self.assertEqual((second.cutoff_date, second.pay_date, second._offsets(), second.state, second.notes),
                         (date(2041, 1, 29), date(2041, 1, 31), [2, 0], 'upcoming', 'Month end'))
        self.assertEqual(second.company_id, self.company)
        with self.assertRaises(UserError):
            self.service.build_year('bad', 20)
        self.assertFalse(self.service.save_month(0, {}))

    def _build_month(self, start, pay, close=10):
        result = self.service.build_year(close, pay, start, months=1)
        self.assertEqual(result['created'], 1)
        return self.calendar.browse(result['ids'])

    def _holiday(self, start, end):
        # Creation converts from the acting user's zone. Write the exact UTC
        # interval afterwards, as the public holiday editor does.
        start, end = datetime.fromisoformat(start), datetime.fromisoformat(end)
        far = relativedelta(years=100)
        leave = self.env['resource.calendar.leaves'].with_company(self.company).create(dict(
            name='Public holiday', calendar_id=self.company.resource_calendar_id.id,
            resource_id=False, date_from=start + far, date_to=end + far))
        leave.write(dict(date_from=start, date_to=end))
        leave.invalidate_recordset(['date_from', 'date_to'])
        self.assertEqual((leave.date_from, leave.date_to), (start, end))

    def test_weekend_payday_and_fixed_closing_day(self):
        row = self._build_month('2027-02-01', 27, close=20)
        self.assertEqual((row.cutoff_date, row.pay_date), (date(2027, 2, 20), date(2027, 2, 26)))
        # Equal numbers roll before checking the working calendar.
        same = self._build_month('2027-03-01', 20, close=20)
        self.assertEqual((same.cutoff_date, same.pay_date), (date(2027, 3, 20), date(2027, 4, 20)))

    def test_saturday_stays_when_the_company_works_that_day(self):
        self.company.resource_calendar_id.write({'attendance_ids': [Command.create(dict(
            name='Saturday shift', dayofweek='5', hour_from=8, hour_to=12))]})
        self.assertEqual(self._build_month('2027-05-01', 15).pay_date, date(2027, 5, 15))

    def test_rolled_payday_crosses_month_and_local_holiday(self):
        self.company.resource_calendar_id.tz = 'Asia/Ho_Chi_Minh'
        self._holiday('2027-04-29 17:00:00', '2027-04-30 16:59:59')
        row = self._build_month('2027-04-01', 1, close=25)
        self.assertEqual((row.cutoff_date, row.pay_date), (date(2027, 4, 25), date(2027, 4, 29)))

    def test_midnight_end_does_not_close_the_next_local_day(self):
        self.company.resource_calendar_id.tz = 'Asia/Ho_Chi_Minh'
        self._holiday('2027-04-28 17:00:00', '2027-04-29 17:00:00')
        self.assertEqual(company_calendar(self.company, 2027, 4)[1], {date(2027, 4, 29)})
        self.assertEqual(self._build_month('2027-04-01', 1, close=25).pay_date, date(2027, 4, 30))

    def test_half_day_stays_but_a_full_working_day_moves(self):
        self.company.resource_calendar_id.tz = 'UTC'
        self._holiday('2027-06-15 08:00:00', '2027-06-15 12:00:00')
        self.assertEqual(self._build_month('2027-06-01', 15).pay_date, date(2027, 6, 15))
        self._holiday('2027-07-15 08:00:00', '2027-07-15 17:00:00')
        self.assertEqual(self._build_month('2027-07-01', 15).pay_date, date(2027, 7, 14))

    def test_company_day_off_applies_across_calendars(self):
        self.company.resource_calendar_id.tz = 'UTC'
        self.env['resource.calendar.leaves'].with_company(self.company).create(dict(
            name='Company day off', calendar_id=False, resource_id=False, time_type='leave',
            date_from='2027-08-25 00:00:00', date_to='2027-08-26 00:00:00'))
        self.assertEqual(self._build_month('2027-08-01', 25).pay_date, date(2027, 8, 24))

    def test_two_week_calendar_uses_both_weeks_without_headings_or_breaks(self):
        calendar = self.company.resource_calendar_id
        calendar.write(dict(two_weeks_calendar=True, attendance_ids=[
            Command.clear(),
            Command.create(dict(name='First week', week_type='0', sequence=0, display_type='line_section')),
            Command.create(dict(name='Break', week_type='0', sequence=1, dayofweek='1',
                                day_period='lunch', hour_from=12, hour_to=13)),
            Command.create(dict(name='Wednesday', week_type='0', sequence=2, dayofweek='2',
                                hour_from=8, hour_to=12)),
            Command.create(dict(name='Second week', week_type='1', sequence=25, display_type='line_section')),
            Command.create(dict(name='Friday', week_type='1', sequence=26, dayofweek='4',
                                hour_from=8, hour_to=12)),
        ]))
        self.assertEqual(company_calendar(self.company, 2027, 6)[0], {2, 4})
        self.assertEqual(self._build_month('2027-06-01', 15).pay_date, date(2027, 6, 11))

    def test_existing_month_keeps_its_date_when_holidays_change(self):
        self.company.resource_calendar_id.tz = 'UTC'
        existing = self._build_month('2027-06-01', 15)
        self.assertEqual(existing.pay_date, date(2027, 6, 15))
        self._holiday('2027-06-15 00:00:00', '2027-06-15 23:59:59')
        self._holiday('2027-07-15 00:00:00', '2027-07-15 23:59:59')
        result = self.service.build_year(10, 15, '2027-06-01', months=2)
        self.assertEqual((result['created'], result['skipped']), (1, 1))
        existing.invalidate_recordset(['pay_date'])
        self.assertEqual(existing.pay_date, date(2027, 6, 15))
        self.assertEqual(self.calendar.browse(result['ids']).pay_date, date(2027, 7, 14))

    def test_no_calendar_uses_weekdays_without_holidays(self):
        self.company.resource_calendar_id.tz = 'UTC'
        self._holiday('2027-05-14 00:00:00', '2027-05-14 23:59:59')
        self.company.resource_calendar_id = False
        self.assertEqual(self._build_month('2027-05-01', 15).pay_date, date(2027, 5, 14))
        self.assertEqual(self._build_month('2027-06-01', 15).pay_date, date(2027, 6, 15))

    def test_ten_day_limit_and_plain_date_fallback(self):
        self.company.resource_calendar_id.tz = 'UTC'
        self._holiday('2027-06-16 00:00:00', '2027-06-25 23:59:59')
        self._holiday('2027-07-15 00:00:00', '2027-07-25 23:59:59')
        self.assertEqual(self._build_month('2027-06-01', 25).pay_date, date(2027, 6, 15))
        self.assertEqual(self._build_month('2027-07-01', 25).pay_date, date(2027, 7, 25))

    def test_remove_scope_rights_and_closed(self):
        first, second = self.service.build_year(10, 22, '2040-01-01', months=2)['ids']
        with self.assertRaises(AccessError):
            self.reader.build_year(10, 22)
        with self.assertRaises(AccessError):
            self.reader.save_month(first, dict(notes='Change'))
        with self.assertRaises(AccessError):
            self.reader.remove_month(first)
        with self.assertRaises(UserError):
            self.service.with_company(self.other).remove_month(first)
        self.service.set_state(second, 'closed')
        with self.assertRaisesRegex(UserError, 'open'):
            self.service.remove_month(second)
        self.assertTrue(self.service.remove_month(first))
        self.assertFalse(self.calendar.browse(first).exists())
        self.assertTrue(self.calendar.browse(second).exists())
        with self.assertRaises(UserError):
            self.service.remove_month(first)

    def test_overlapping_run_protects_both_months(self):
        ids = self.service.build_year(10, 22, '2041-01-01', months=3)['ids']
        self.env['hr.payslip.run'].with_company(self.company).create(dict(name='Month end', date_start='2041-01-30', date_end='2041-02-02'))
        for ident in ids[:2]:
            with self.assertRaisesRegex(UserError, 'pay run'):
                self.service.remove_month(ident)
        self.assertTrue(self.service.remove_month(ids[-1]))

    def test_remove_month_distinguishes_foreign_and_unassigned_runs(self):
        ids = self.service.build_year(15, 25, '2046-01-01', months=4)['ids']
        for index, ident in enumerate(ids, start=1):
            cal = self.calendar.browse(ident)
            company = self.other if index == 1 else self.company
            run = self.env['hr.payslip.run'].with_company(company).create(dict(
                name='Monthly run', date_start=cal.month, date_end=cal.pay_date))
            if index in (1, 2):
                employee = self.env['hr.employee'].with_company(company).create(dict(name='Pay test', company_id=company.id))
                slip = self.env['hr.payslip'].with_company(company).create(dict(
                    name='Monthly pay', payslip_run_id=run.id, employee_id=employee.id, company_id=company.id,
                    date_from=cal.month, date_to=cal.pay_date))
                if index == 2:
                    slip.company_id = False
                    self.assertFalse(slip.company_id)
            elif index == 3:
                run.with_context(pb_reject_note='Duplicate run').action_payslip_run_cancel()
                self.assertEqual(run.state, 'cancel')
            else:
                run.active = False
            if index == 1:
                self.assertTrue(self.service.remove_month(ident))
            else:
                with self.assertRaisesRegex(UserError, 'pay run'):
                    self.service.remove_month(ident)
                self.assertTrue(cal.exists())

    def test_remove_month_checks_standalone_payslips_across_month_boundaries(self):
        ids = self.service.build_year(15, 25, '2048-01-01', months=5)['ids']
        for company, start, end, assigned in [
                (self.company, '2048-01-31', '2048-02-02', True),
                (self.other, '2048-03-01', '2048-03-31', True),
                (self.company, '2048-04-01', '2048-04-30', False),
                (self.company, '2048-05-01', '2048-05-31', True)]:
            employee = self.env['hr.employee'].with_company(company).create(dict(
                name='Calendar test', company_id=company.id))
            slip = self.env['hr.payslip'].with_company(company).create(dict(
                employee_id=employee.id, name='Individual pay', date_from=start, date_to=end,
                company_id=company.id, payslip_run_id=False))
            if not assigned:
                slip.company_id = False
            self.assertFalse(slip.payslip_run_id)
            if start == '2048-05-01':
                slip.action_payslip_cancel()
                self.assertEqual(slip.state, 'cancel')
        for ident in (ids[0], ids[1], ids[3]):
            with self.assertRaisesRegex(UserError, 'payslip'):
                self.service.remove_month(ident)
            self.assertTrue(self.calendar.browse(ident).exists())
        for ident in (ids[2], ids[4]):
            self.assertTrue(self.service.remove_month(ident))
