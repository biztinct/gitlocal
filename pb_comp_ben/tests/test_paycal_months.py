"""The payroll calendar facade, using the pay team's real permissions."""
from datetime import date, datetime
from unittest.mock import patch

from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.addons.pb_hr_payroll_formula.pay_calendar import PayCalendar, company_calendar
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged, new_test_user

from ..models.payroll_calendar import _build_month_dates


@tagged('post_install', '-at_install')
class TestPaycalMonths(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company, cls.other = cls.env['res.company'].create([dict(name='East office'), dict(name='West office')])
        # The main company's week may include Saturday or alternate weeks.
        for company in (cls.company, cls.other):
            company.resource_calendar_id.write(dict(
                tz='UTC', two_weeks_calendar=False, schedule_type='fully_fixed', duration_based=False,
                attendance_ids=[Command.clear()] + [
                    Command.create(dict(name='Weekday', dayofweek=str(day), day_period='full_day',
                                        hour_from=8, hour_to=17))
                    for day in range(5)
                ]))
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

    def test_settings_administrator_can_save_but_cannot_build(self):
        user = new_test_user(self.env, login='calendar-settings', groups='base.group_system',
                             company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        admin = self.service.with_user(user).with_context(allowed_company_ids=self.company.ids, lang='en_US')
        board = admin.get_board(2027)
        self.assertTrue(board['can_write'])
        self.assertFalse(board['can_build'])
        self.assertTrue(self.service.get_board(2027)['can_build'])
        admin.save_payday_setting('keep', self.company.id)
        with self.assertRaisesRegex(AccessError, 'head of the pay team'):
            admin.build_year(20, 21, '2027-02-01', months=1, payday_conflict='same_day', company_id=self.company.id)
        self.assertEqual(self.company.pb_payday_conflict, 'keep')
        self.assertFalse(self.calendar.search_count([('company_id', '=', self.company.id)]))

    def test_conflict_default_scope_and_rights(self):
        self.assertEqual(self.company.pb_payday_conflict, 'close_before')
        self.assertEqual(self.reader.get_board(2027)['payday_setting']['value'], 'close_before')
        with self.assertRaises(AccessError):
            self.reader.save_payday_setting('keep', self.company.id)
        with self.assertRaises(AccessError):
            self.reader.build_year(20, 21, '2027-02-01', months=1,
                                   payday_conflict='keep', company_id=self.company.id)
        with self.assertRaises(AccessError):
            self.reader.env.company.write({'pb_payday_conflict': 'keep'})
        with self.assertRaises(UserError):
            self.service.save_payday_setting('invalid', self.company.id)
        with self.assertRaises(UserError):
            self.service.save_payday_setting('keep', self.other.id)
        self.assertEqual(self.service.save_payday_setting('pay_after', self.company.id)['value'], 'pay_after')
        self.company.invalidate_recordset(['pb_payday_conflict'])
        self.assertEqual(self.service.get_board(2027)['payday_setting']['value'], 'pay_after')
        self.assertEqual(self.service.with_company(self.other).get_board(2027)['payday_setting']['value'],
                         'close_before')
        self.assertFalse(self.calendar.search_count([('company_id', '=', self.company.id)]))

    def test_february_choices_and_existing_month(self):
        expected = {'close_before': (18, 19), 'same_day': (19, 19), 'pay_after': (20, 22), 'keep': (20, 21)}
        for policy, (closing, payday) in expected.items():
            with self.subTest(policy=policy), self.env.cr.savepoint() as attempt:
                result = self.service.build_year(20, 21, '2027-02-01', months=1,
                                                 payday_conflict=policy, company_id=self.company.id)
                row = self.calendar.browse(result['ids'])
                self.assertEqual((row.cutoff_date, row.pay_date),
                                 (date(2027, 2, closing), date(2027, 2, payday)))
                self.assertEqual(self.company.pb_payday_conflict, policy)
                attempt.rollback()
        self.service.save_payday_setting('same_day', self.company.id)
        saved = self._build_month('2027-02-01', 21, close=20)
        self.service.save_payday_setting('keep', self.company.id)
        self.assertEqual(self.service.build_year(20, 21, '2027-02-01', months=1)['skipped'], 1)
        self.assertEqual((saved.cutoff_date, saved.pay_date), (date(2027, 2, 19), date(2027, 2, 19)))

    def test_board_prefills_only_an_identifiable_valid_pattern(self):
        with patch.object(type(self.service), '_example_days', return_value=(20, 21)) as pattern:
            self.assertEqual(self.service.get_board(2027)['build_days'], dict(cutoff=20, pay=21))
            self.assertIsNone(self.reader.get_board(2027)['build_days'])
            pattern.assert_called_once()
            for days in (None, (20, 31)):
                pattern.return_value = days
                self.assertEqual(self.service.get_board(2027)['build_days'], dict(cutoff=25, pay=1))
            pattern.side_effect = AccessError('Calendar unavailable')
            self.assertEqual(self.service.get_board(2027)['build_days'], dict(cutoff=25, pay=1))

    def test_examples_follow_the_entered_days_without_writing(self):
        with patch.object(fields.Date, 'context_today', return_value=date(2027, 2, 1)):
            service = self.service.with_context(lang='en_US')
            example = service.payday_examples(20, 21)
            self.assertEqual(example['results'], service.payday_examples()['results'])
            self.assertEqual(len(set(example['results'].values())), 4)
            self.assertIn('18 Feb 2027', example['results']['close_before'])
            self.assertIn('22 Feb 2027', example['results']['pay_after'])
            self.assertEqual(len(set(service.payday_examples(10, 25)['results'].values())), 1)
        self.assertFalse(self.calendar.search_count([('company_id', '=', self.company.id)]))

    def test_holiday_crossing_month_and_ten_day_fallback(self):
        self.company.resource_calendar_id.tz = 'UTC'
        self._holiday('2027-04-29 00:00:00', '2027-04-29 23:59:59')
        # The 2nd is Sunday. Payday moves to Friday, and Thursday is closed.
        row = self._build_month('2027-05-01', 2, close=1)
        self.assertEqual((row.cutoff_date, row.pay_date), (date(2027, 4, 28), date(2027, 4, 30)))
        self._holiday('2027-02-09 00:00:00', '2027-02-18 23:59:59')
        fallback = self._build_month('2027-02-01', 21, close=20)
        self.assertEqual((fallback.cutoff_date, fallback.pay_date), (date(2027, 2, 20), date(2027, 2, 21)))
        self.service.save_payday_setting('pay_after', self.company.id)
        self._holiday('2027-06-21 00:00:00', '2027-06-22 23:59:59')
        later = self._build_month('2027-06-01', 21, close=20)
        self.assertEqual((later.cutoff_date, later.pay_date), (date(2027, 6, 20), date(2027, 6, 23)))

        self._holiday('2027-08-23 00:00:00', '2027-09-01 23:59:59')
        fallback = self._build_month('2027-08-01', 22, close=21)
        self.assertEqual((fallback.cutoff_date, fallback.pay_date), (date(2027, 8, 21), date(2027, 8, 22)))

    def test_all_fixed_day_pairs_never_pay_before_closing(self):
        schedule = PayCalendar(lambda y, m: (set(range(5)), set(), '', False))
        for year in range(2027, 2031):
            for number in range(1, 13):
                month = date(year, number, 1)
                for close in range(1, 29):
                    for pay in range(1, 29):
                        for policy in ('close_before', 'same_day', 'pay_after'):
                            dates = _build_month_dates(month, close, pay, schedule, self.company.id, policy)
                            self.assertGreaterEqual(dates[1], dates[0], (month, close, pay, policy))
        for policy in ('close_before', 'same_day', 'pay_after', 'keep'):
            equal = _build_month_dates(date(2027, 2, 1), 19, 21, schedule, self.company.id, policy)
            self.assertEqual(equal, (date(2027, 2, 19), date(2027, 2, 19)))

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

    def test_countdown_includes_next_year_without_changing_the_list(self):
        service = self.service.with_context(allowed_company_ids=self.company.ids)
        december = service.build_year(10, 20, '2040-12-01', months=1)['ids'][0]
        january, february, _march = service.build_year(10, 20, '2041-01-01', months=3)['ids']
        service.set_state(february, 'closed')
        self.service.with_company(self.other).build_year(5, 10, '2041-01-01', months=1)
        today = date(2040, 12, 28)
        with patch.object(fields.Date, 'context_today', return_value=today):
            board = service.get_board(2040)
        self.assertEqual([m['id'] for m in board['months']], [december])
        self.assertEqual(board['kpis']['planned'], 1)
        self.assertEqual(board['kpis']['ahead'], 2)
        self.assertEqual(board['next']['id'], january)
        self.assertEqual(board['next']['days_left'], (self.calendar.browse(january).cutoff_date - today).days)

    def test_calendar_lock_contention_has_a_plain_message(self):
        ident = self.service.build_year(10, 20, '2044-01-01', months=1)['ids'][0]
        month = self.calendar.browse(ident)
        # The registry discovers and caches deletion hooks by attribute.
        # A generic mock would fabricate an _ondelete attribute and persist.
        with patch.object(type(month), 'try_lock_for_update', new=lambda months: months.browse()):
            for remove in (month.unlink, lambda: self.service.remove_month(ident)):
                with self.assertRaisesRegex(UserError, 'Someone else is changing this month'):
                    remove()
        self.assertTrue(month.exists())
        # A normal deletion must still work once contention ends.
        self.assertTrue(self.service.remove_month(ident))
        self.assertFalse(month.exists())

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
        with self.assertRaisesRegex(UserError, 'February 2040 is closed'):
            self.calendar.browse(second).with_context(_force_unlink=True, _pb_demo_month=True).unlink()
        with self.assertRaisesRegex(UserError, 'February 2040 is closed') as refusal:
            self.service.remove_month(second)
        with self.assertRaises(UserError) as bulk:
            self.calendar.browse([first, second]).unlink()
        self.assertEqual(str(bulk.exception), str(refusal.exception))
        self.assertTrue(self.calendar.browse(first).exists())
        self.assertTrue(self.service.remove_month(first))
        self.assertFalse(self.calendar.browse(first).exists())
        self.assertTrue(self.calendar.browse(second).exists())
        self.assertTrue(self.service.remove_month(first))
        self.assertEqual(self.calendar.browse([first, second])._lock_months().ids, [second])
        self.assertFalse(self.calendar.browse(first)._lock_months())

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
                with self.assertRaisesRegex(UserError, 'payslip' if index == 2 else 'pay run'):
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
        for ident, month in [(ids[0], 'January'), (ids[1], 'February'), (ids[3], 'April')]:
            with self.assertRaisesRegex(UserError, month + ' 2048 already has a payslip') as refusal:
                self.service.remove_month(ident)
            with self.assertRaises(UserError) as direct:
                self.calendar.browse(ident).unlink()
            self.assertEqual(str(direct.exception), str(refusal.exception))
            self.assertTrue(self.calendar.browse(ident).exists())
        self.assertTrue(self.service.remove_month(ids[2]))
        self.assertTrue(self.calendar.browse(ids[4]).unlink())
