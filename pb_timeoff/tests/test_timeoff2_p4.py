# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P4 — holidays by Country of Work (handover §8: T2–T7, T10).

T1 (the upgrade is silent) and T8 (pay / attendance readers untouched) are
measured on database copies before and after the upgrade and reported in
TIMEOFF2_P4_REPORT.md; here T1's structural half is pinned (the backfill and
a calendar-country correction write no holiday row and touch no leave) and
T8's (a country correction changes nothing a pay reader reads). T9 (foreign
suites) and T11 (browser) are in the report.

Every fixture holiday is created BEFORE any leave of its company exists, or
on purpose to watch stock's re-count (ledger G3).
"""
import re
from datetime import date, datetime, time, timedelta
from pathlib import Path
from unittest.mock import patch

import polib
import pytz

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.pb_timeoff.models.hr_leave_approval import ENGINE_APPLY

ROOT = Path(__file__).resolve().parents[1]
BANNED = re.compile(r'(?i)odoo')
#: customer names never appear in a screen string (ledger R2); spelled in
#: pieces so this file does not trip its own check
TENANTS = re.compile(r'(?i)\b(%s|%s)\b' % ('ri' + 'ze', 'sud' + 'ima'))
VN_TZ, ID_TZ = 'Asia/Ho_Chi_Minh', 'Asia/Jakarta'


def _attendance(days):
    out = []
    for d in days:
        out.append((0, 0, {'name': 'AM %s' % d, 'dayofweek': str(d), 'hour_from': 8, 'hour_to': 12,
                           'day_period': 'morning'}))
        out.append((0, 0, {'name': 'PM %s' % d, 'dayofweek': str(d), 'hour_from': 13, 'hour_to': 17,
                           'day_period': 'afternoon'}))
    return out


def _weekday_after(start, weekday, weeks=0):
    d = start + timedelta(days=(weekday - start.weekday()) % 7 + 7 * weeks)
    return d


@tagged('post_install', '-at_install', 'timeoff2')
class TestTimeoff2P4(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ref = cls.env.ref
        cls.vn, cls.id_, cls.sg = ref('base.vn'), ref('base.id'), ref('base.sg')
        Company = cls.env['res.company']
        cls.company = Company.create({'name': 'TF2P4 Co', 'country_id': cls.vn.id})
        cls.solo = Company.create({'name': 'TF2P4 Solo Co', 'country_id': cls.sg.id})
        Cal = cls.env['resource.calendar'].sudo()
        # the company calendar (VN), a second VN calendar and an ID calendar
        cls.cal_vn = Cal.create({'name': 'TF2P4 VN main', 'company_id': cls.company.id, 'tz': VN_TZ,
                                 'attendance_ids': _attendance(range(5))})
        cls.cal_vn2 = Cal.create({'name': 'TF2P4 VN second', 'company_id': cls.company.id, 'tz': VN_TZ,
                                  'attendance_ids': _attendance(range(5)), 'pb_country_id': cls.vn.id})
        cls.cal_id = Cal.create({'name': 'TF2P4 ID', 'company_id': cls.company.id, 'tz': ID_TZ,
                                 'attendance_ids': _attendance(range(5)), 'pb_country_id': cls.id_.id})
        cls.company.resource_calendar_id = cls.cal_vn
        cls.cal_solo = Cal.create({'name': 'TF2P4 Solo', 'company_id': cls.solo.id, 'tz': 'Asia/Singapore',
                                   'attendance_ids': _attendance(range(5))})
        cls.solo.resource_calendar_id = cls.cal_solo
        # a new company comes with its own standard calendar: out of the way
        Cal.search([('company_id', 'in', (cls.company | cls.solo).ids),
                    ('id', 'not in', (cls.cal_vn | cls.cal_vn2 | cls.cal_id | cls.cal_solo).ids)]).write(
            {'active': False})

        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def user(login, groups, companies):
            return Users.create({
                'name': login.split('@')[0].replace('.', ' ').title(), 'login': login,
                'email': login, 'company_id': companies[0].id, 'tz': VN_TZ,
                'company_ids': [(6, 0, [c.id for c in companies])],
                'group_ids': [(6, 0, [ref(g).id for g in groups])]})

        cls.officer = user('tf2p4.officer@example.invalid',
                           ['base.group_user', 'hr_holidays.group_hr_holidays_user'], [cls.company, cls.solo])
        cls.admin = user('tf2p4.admin@example.invalid',
                         ['base.group_user', 'hr_holidays.group_hr_holidays_manager'], [cls.company, cls.solo])
        cls.plain = user('tf2p4.plain@example.invalid', ['base.group_user'], [cls.company])
        cls.plain_id = user('tf2p4.plainid@example.invalid', ['base.group_user'], [cls.company])

        Kind = cls.env['hr.leave.type'].sudo()
        cls.free = Kind.create({'name': 'TF2P4 Free', 'company_id': cls.company.id,
                                'requires_allocation': False, 'leave_validation_type': 'hr'})
        Emp = cls.env['hr.employee'].sudo()
        cls.has_payroll = 'payroll_country' in Emp._fields

        def emp(name, cal, country, user_id=False, company=None):
            company = company or cls.company
            vals = {'name': name, 'company_id': company.id, 'tz': cal.tz,
                    'resource_calendar_id': cal.id}
            if user_id:
                vals['user_id'] = user_id
            if cls.has_payroll and country:
                vals['payroll_country'] = country
            return Emp.create(vals)

        cls.vina = emp('TF2P4 Vina', cls.cal_vn2, 'VN', user_id=cls.plain.id)
        cls.vinh = emp('TF2P4 Vinh', cls.cal_vn, 'VN')
        cls.indra = emp('TF2P4 Indra', cls.cal_id, 'ID', user_id=cls.plain_id.id)
        cls.sol = emp('TF2P4 Sol', cls.cal_solo, 'SG', company=cls.solo)
        cls.env['hr.employee'].flush_model()

        # a working Wednesday well ahead (nothing of this company exists then)
        ahead = (date.today().replace(day=1) + timedelta(days=70)).replace(day=1)
        cls.wed = _weekday_after(ahead, 2, weeks=1)
        cls.mon = cls.wed - timedelta(days=2)
        cls.fri = cls.wed + timedelta(days=2)

    # ------------------------------------------------------------ helpers
    def _H(self, user=None, companies=None):
        user = user or self.officer
        cos = companies or (self.company | self.solo)
        return self.env['pb.holidays'].with_user(user).with_context(
            allowed_company_ids=cos.ids).with_company(self.company)

    def _TO(self, user=None, companies=None):
        user = user or self.officer
        cos = companies or (self.company | self.solo)
        return self.env['pb.timeoff'].with_user(user).with_context(
            allowed_company_ids=cos.ids).with_company(self.company)

    def _rows(self, name, company=None):
        return self.env['resource.calendar.leaves'].sudo().search([
            ('resource_id', '=', False), ('name', '=', name),
            ('company_id', '=', (company or self.company).id)], order='id')

    def _leave(self, emp, kind, start, end, state='validate'):
        lv = self.env['hr.leave'].sudo().with_company(emp.company_id).with_context(
            leave_skip_state_check=True, mail_create_nolog=True).create({
                'employee_id': emp.id, 'holiday_status_id': kind.id,
                'request_date_from': start, 'request_date_to': end, 'name': 'TF2P4'})
        if state != lv.state:
            lv.with_context(**{ENGINE_APPLY: True}).write({'state': state})
        return lv

    def _snapshot(self):
        self.env.flush_all()
        cr = self.env.cr
        cr.execute("SELECT id, calendar_id, date_from, date_to, write_date, name FROM resource_calendar_leaves "
                   "WHERE company_id IN %s ORDER BY id", [tuple((self.company | self.solo).ids)])
        rows = cr.fetchall()
        cr.execute("SELECT id, state, number_of_days, write_date FROM hr_leave WHERE employee_company_id IN %s "
                   "ORDER BY id", [tuple((self.company | self.solo).ids)])
        leaves = cr.fetchall()
        cr.execute("SELECT count(*) FROM mail_message")
        return rows, leaves, cr.fetchone()[0]

    # ============================================================== T2 backfill
    def test_t2_backfill_rules_and_idempotent(self):
        """majority of people wins; an empty copy takes its time zone's
        country; an empty calendar its company's; a second run changes
        nothing; no holiday row is written through the ORM."""
        Cal = self.env['resource.calendar'].sudo()
        mixed = Cal.create({'name': 'TF2P4 Mixed', 'company_id': self.company.id, 'tz': VN_TZ,
                            'attendance_ids': _attendance(range(5))})
        Emp = self.env['hr.employee'].sudo()
        if not self.has_payroll:
            self.skipTest('needs the payroll Country of Work')
        for i, code in enumerate(['ID', 'ID', 'ID', 'VN', 'VN']):
            Emp.create({'name': 'TF2P4 Mix %s' % i, 'company_id': self.company.id, 'tz': VN_TZ,
                        'resource_calendar_id': mixed.id, 'payroll_country': code})
        empty_default = Cal.create({'name': 'TF2P4 Empty', 'company_id': self.solo.id, 'tz': 'UTC',
                                    'attendance_ids': _attendance(range(5))})
        empty_copy = None
        if 'pb_timezone_origin_id' in Cal._fields:
            empty_copy = Cal.create({'name': 'TF2P4 Empty copy', 'company_id': self.company.id,
                                     'tz': ID_TZ, 'pb_timezone_origin_id': self.cal_vn.id,
                                     'attendance_ids': _attendance(range(5))})
        # a holiday on the mixed calendar, its write_date kept
        self._H()._create_row(self.company, mixed, 'TF2P4 Backfill day', self.wed, self.wed,
                              calendars=mixed)
        self.env.flush_all()
        ids = [mixed.id, empty_default.id, self.cal_vn.id] + ([empty_copy.id] if empty_copy else [])
        self.env.cr.execute("UPDATE resource_calendar SET pb_country_id = NULL WHERE id = ANY(%s)", [ids])
        self.env.cr.execute("UPDATE resource_calendar_leaves SET pb_country_id = NULL WHERE calendar_id = %s",
                            [mixed.id])
        self.env.invalidate_all()
        before = self._snapshot()
        res = self.env['pb.holidays']._pb_backfill_countries()
        self.assertGreaterEqual(res['calendars'], len(ids))
        self.env.invalidate_all()
        self.assertEqual(mixed.pb_country_id, self.id_, 'the majority (3 of 5) wins')
        self.assertEqual(self.cal_vn.pb_country_id, self.vn, 'people on it')
        self.assertEqual(empty_default.pb_country_id, self.sg, 'nobody on it: the company country')
        if empty_copy:
            self.assertEqual(empty_copy.pb_country_id, self.id_, 'an empty copy: its time zone')
        row = self._rows('TF2P4 Backfill day')
        self.assertEqual(row.pb_country_id, self.id_, 'the row follows its calendar')
        after = self._snapshot()
        self.assertEqual(before, after, 'no holiday row, no leave, no message changed')
        again = self.env['pb.holidays']._pb_backfill_countries()
        self.assertEqual(again['calendars'], 0)
        self.assertEqual(again['rows'], 0)
        self.assertEqual(self._snapshot(), after)

    def test_t2_new_copy_gets_its_country(self):
        Cal = self.env['resource.calendar'].sudo()
        self.assertEqual(self.cal_vn.pb_country_id, self.vn, 'a new calendar: the company country')
        if 'pb_timezone_origin_id' not in Cal._fields:
            self.skipTest('no payroll time-zone copies here')
        copy = self.cal_vn._pb_in_work_timezone(ID_TZ, self.company)
        self.assertEqual(copy.pb_country_id, self.id_, 'a time-zone copy: its zone')
        copy2 = self.cal_vn._pb_in_work_timezone('Asia/Singapore', self.company, 'SG')
        self.assertEqual(copy2.pb_country_id, self.sg, 'a copy made for a Country of Work: that country')

    def test_t1_country_correction_writes_no_holiday_row(self):
        """T1's structural half / T8: correcting a calendar's country moves no
        holiday row, touches no leave and sends nothing — pay and attendance
        readers read rows and calendars only."""
        self._H()._create_row(self.company, self.cal_vn2, 'TF2P4 Fixed day', self.wed, self.wed,
                              calendars=self.cal_vn2)
        lv = self._leave(self.vina, self.free, self.mon, self.fri)
        self.env.flush_all()
        before = self._snapshot()
        self._TO(self.admin).set_calendar_country(self.cal_vn2.id, self.sg.id)
        self.env.flush_all()
        rows, leaves, msgs = self._snapshot()
        self.assertEqual([r[:4] + r[5:] for r in rows], [r[:4] + r[5:] for r in before[0]],
                         'dates, calendars and names of every row unchanged')
        self.assertEqual(leaves, before[1], 'no leave re-counted')
        self.assertEqual(msgs, before[2], 'nobody told anything')
        self.assertEqual(self._rows('TF2P4 Fixed day').pb_country_id, self.sg, 'the row follows')
        self.assertEqual(lv.number_of_days, 4)

    # ============================================================== T3 writers
    def test_t3_a_vn_holiday_lands_on_both_vn_calendars_only(self):
        H = self._H()
        res = H.add(self.company.id, 'TF2P4 Founders', self.wed.isoformat(), country='VN')
        rows = self._rows('TF2P4 Founders')
        self.assertEqual(set(rows.calendar_id.ids), {self.cal_vn.id, self.cal_vn2.id})
        self.assertEqual(set(res['ids']), set(rows.ids))
        self.assertTrue(all(r.pb_country_id == self.vn for r in rows))
        # each copy in its own time zone: the same local day
        for r in rows:
            self.assertEqual(H._row_days(r), (self.wed, self.wed))
        # a duplicate is refused (it is on every target already)
        with self.assertRaises(UserError):
            H.add(self.company.id, 'TF2P4 Founders', self.wed.isoformat(), country='VN')
        # removing it clears both calendars
        H.remove(rows[0].id)
        self.assertFalse(self._rows('TF2P4 Founders'))

    def test_t3_default_country_and_id_holiday(self):
        H = self._H()
        H.add(self.company.id, 'TF2P4 Company country', self.wed.isoformat())
        self.assertEqual(set(self._rows('TF2P4 Company country').calendar_id.ids),
                         {self.cal_vn.id, self.cal_vn2.id}, 'default = the company country')
        H.add(self.company.id, 'TF2P4 Pancasila', self.wed.isoformat(), country='ID')
        self.assertEqual(self._rows('TF2P4 Pancasila').calendar_id, self.cal_id)
        with self.assertRaises(UserError):
            H.add(self.company.id, 'TF2P4 Nowhere', self.wed.isoformat(), country='SG')
        # a duplicate on ONE calendar only is skipped there and added elsewhere
        H._create_row(self.company, self.cal_vn, 'TF2P4 Half there', self.mon, self.mon, calendars=self.cal_vn)
        H.add(self.company.id, 'TF2P4 Half there', self.mon.isoformat(), country='VN')
        self.assertEqual(sorted(self._rows('TF2P4 Half there').calendar_id.ids),
                         sorted([self.cal_vn.id, self.cal_vn2.id]))

    def test_t3_import_batch_with_a_country(self):
        H = self._H()
        year = self.wed.year
        batch = H.prepare_import(self.company.id, year, 'TF2P4 source',
                                 'TF2P4 Nyepi | %s | | collective' % self.wed.isoformat(), country='ID')
        rec = self.env['pb.holiday.batch'].browse(batch['id'])
        self.assertEqual(rec.country_id, self.id_)
        H.resolve_import(batch['id'], {'0': 'include'})
        H.publish_import(batch['id'])
        rows = self._rows('TF2P4 Nyepi')
        self.assertEqual(rows.calendar_id, self.cal_id, 'published to the ID calendar only')
        self.assertEqual(rows.pb_holiday_kind, 'collective')
        self.assertEqual(rows.pb_holiday_batch_id, rec)

    def test_t3_one_country_company_rows_identical_to_the_old_writer(self):
        H = self._H(companies=self.solo | self.company)
        H.add(self.solo.id, 'TF2P4 Solo day', self.wed.isoformat())
        rows = self._rows('TF2P4 Solo day', self.solo)
        self.assertEqual(len(rows), 1)
        # the old writer: one row on the company calendar, the day's bounds in
        # its time zone, time_type leave, the default kind
        tz = pytz.timezone(self.cal_solo.tz)
        lo = tz.localize(datetime.combine(self.wed, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
        hi = tz.localize(datetime.combine(self.wed, time.max)).astimezone(pytz.utc).replace(tzinfo=None)
        self.assertEqual((rows.calendar_id, rows.date_from, rows.date_to.replace(microsecond=0),
                          rows.time_type, rows.pb_holiday_kind),
                         (self.cal_solo, lo, hi.replace(microsecond=0), 'leave', 'public'))

    # ============================================================== T4 counting
    def test_t4_counting_follows_the_country(self):
        H = self._H()
        H.add(self.company.id, 'TF2P4 VN only', self.wed.isoformat(), country='VN')
        lv_vn = self._leave(self.vina, self.free, self.mon, self.fri)
        lv_id = self._leave(self.indra, self.free, self.mon, self.fri)
        self.assertEqual(lv_vn.number_of_days, 4, 'the VN person skips the VN holiday')
        self.assertEqual(lv_id.number_of_days, 5, 'the ID person does not')
        TO = self._TO()
        for emp, named in ((self.vina, True), (self.indra, False)):
            vals = TO._pb_request_vals(emp, self.free, self.mon, self.fri)
            res = TO._pb_count_days(emp, self.free, vals)
            names = [s.get('name') for s in res['skipped'] if s.get('reason') == 'holiday']
            self.assertEqual('TF2P4 VN only' in names, named, emp.name)

    # ============================================================== T5 readers
    def test_t5_readers_go_by_the_persons_calendar(self):
        H = self._H()
        H.add(self.company.id, 'TF2P4 Hung Kings', self.wed.isoformat(), country='VN')
        H.add(self.company.id, 'TF2P4 Waisak', self.fri.isoformat(), country='ID')
        mine_vn = self.env['pb.holidays'].with_user(self.plain).with_company(self.company)
        mine_id = self.env['pb.holidays'].with_user(self.plain_id).with_company(self.company)
        self.assertEqual(mine_vn.next_one()['name'], 'TF2P4 Hung Kings')
        self.assertEqual(mine_id.next_one()['name'], 'TF2P4 Waisak')
        year = mine_vn.my_year(self.wed.year)
        first = year['companies'][0]
        self.assertTrue(first.get('mine'))
        self.assertEqual([r['name'] for r in first['rows'] if r['name'].startswith('TF2P4')],
                         ['TF2P4 Hung Kings'])
        self.assertEqual(year['next']['name'], 'TF2P4 Hung Kings', 'the headline is their own')
        self.assertEqual(mine_id.my_year(self.wed.year)['next']['name'], 'TF2P4 Waisak')
        first_id = mine_id.my_year(self.wed.year)['companies'][0]
        self.assertEqual([r['name'] for r in first_id['rows'] if r['name'].startswith('TF2P4')],
                         ['TF2P4 Waisak'])
        # the Holidays screen: one column per company and country of work
        cols = [c for c in H.year(self.wed.year)['companies'] if c['company_id'] == self.company.id]
        self.assertEqual({c['country_code'] for c in cols}, {'VN', 'ID'})
        vn_col = next(c for c in cols if c['country_code'] == 'VN')
        self.assertEqual([r['name'] for r in vn_col['rows'] if r['name'].startswith('TF2P4')],
                         ['TF2P4 Hung Kings'], 'the VN holiday shown once although on two calendars')
        # the team banner reads the manager's own calendar
        if 'pb.me.team' in self.env:
            Team = self.env['pb.me.team'].sudo()
            self.assertEqual(Team._public_holiday(self.vina, self.wed), 'TF2P4 Hung Kings')
            self.assertIsNone(Team._public_holiday(self.indra, self.wed))
        # the new-hire welcome reads the new person's country
        if 'pb.new.hire.studio' in self.env and hasattr(self.env['pb.new.hire.studio'], '_holidays'):
            Studio = self.env['pb.new.hire.studio'].with_company(self.company)
            start = self.mon - timedelta(days=7)
            vn = Studio._holidays(start, 'VN')
            idn = Studio._holidays(start, 'ID')
            self.assertEqual((vn['next'] or {}).get('name'), 'TF2P4 Hung Kings')
            self.assertEqual((idn['next'] or {}).get('name'), 'TF2P4 Waisak')

    def test_employee_holidays_only_show_their_work_calendar(self):
        board = self._H()
        day = self.wed.isoformat()
        board.add(self.company.id, 'Local day', day, country='VN')
        board.add(self.company.id, 'Other location', day, country='ID')
        board.add(self.solo.id, 'Other company', day)
        # Even another calendar of the same country must not leak in.
        board._create_one_row(self.company, self.cal_vn, 'Main calendar only',
                              self.mon, self.mon)
        for user, country, expected in (
                (self.plain, 'VN', 'Local day'),
                (self.plain_id, 'ID', 'Other location')):
            reader = self._H(user, self.company)
            data = reader.my_year(self.wed.year)
            self.assertEqual([(c['company_id'], c['country_code']) for c in data['companies']],
                             [(self.company.id, country)])
            column = data['companies'][0]
            self.assertEqual([r['name'] for r in column['rows']], [expected])
            self.assertEqual(column['count'], 1)
            self.assertEqual(data['next']['name'], expected)
            self.assertEqual(reader.next_one()['name'], expected)
            self.assertNotIn('Other company', str(data))
            self.assertNotIn(self.solo.name, str(data))
            self.assertNotIn('Main calendar only', str(data))
            self.assertFalse({'choices', 'allowed', 'admin'} & data.keys())
            self.assertFalse(data['can_edit'])

    def _holiday_portal(self):
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'TF2P4 Portal', 'login': 'tf2p4.portal@example.invalid',
            'company_id': self.company.id, 'company_ids': [(6, 0, [self.company.id])],
            'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])]})
        return self._H(user, self.company)

    def test_upcoming_without_employee_and_portal_with_own_calendar(self):
        if 'pb.dashboard' not in self.env:
            self.skipTest('Install the dashboard for the Home check')
        board = self._H()
        board._create_one_row(self.company, self.cal_vn2, 'Office day', self.mon, self.mon)
        board._create_one_row(self.company, self.cal_vn, 'My day', self.wed, self.wed)
        board.add(self.solo.id, 'Outside', self.mon.isoformat())
        self.assertFalse(board.next_one())
        home = board.env['pb.dashboard'].get_home_data()
        self.assertEqual([i['extra']['name'] for i in home['upcoming']
                          if i['kind'] == 'holiday'], ['Office day'])
        reader = self._holiday_portal()
        self.vinh.user_id = reader.env.user
        self.assertEqual(reader.next_one()['name'], 'My day')

    def test_holiday_portal_only_employee_in_another_company(self):
        reader = self._holiday_portal()
        reader.env.user.sudo().write({'company_ids': [(4, self.solo.id)]})
        self.sol.user_id = reader.env.user
        board = self._H()
        board.add(self.company.id, 'Site day', self.mon.isoformat(), country='VN')
        board.add(self.solo.id, 'Work day', self.wed.isoformat())
        data = reader.my_year(self.wed.year)
        self.assertEqual([c['company_id'] for c in data['companies']], [self.solo.id])
        self.assertNotIn('Site day', str(data))
        self.assertEqual(reader.next_one()['name'], 'Work day')
        self.vinh.user_id = reader.env.user
        self.assertEqual(reader.next_one()['name'], 'Site day')

    def test_holiday_portal_uses_current_calendar_and_company_wide_days(self):
        reader = self._holiday_portal()
        self.vinh.user_id = reader.env.user
        board = self._H()
        board._create_one_row(self.company, self.cal_vn2, 'Different shift', self.mon, self.mon)
        board._create_one_row(self.company, self.cal_vn, 'My shift', self.wed, self.wed)
        board.add(self.solo.id, 'Outside', self.mon.isoformat())
        self.env['resource.calendar.leaves'].sudo().with_company(self.company).create({
            'name': 'Company day', 'calendar_id': False, 'time_type': 'leave',
            'date_from': datetime.combine(self.fri, time(1)),
            'date_to': datetime.combine(self.fri, time(10))})
        # Selecting an older assignment in a request must not change the result.
        old = self.vinh.create_version({'date_version': date.today() - timedelta(days=7),
                                        'resource_calendar_id': self.cal_vn2.id})
        self.assertNotEqual(old, self.vinh.current_version_id)
        scoped = reader.with_context(version_id=old.id, active_test=False)
        data = scoped.my_year(self.wed.year)
        self.assertEqual(len(data['companies']), 1)
        self.assertEqual([r['name'] for r in data['companies'][0]['rows']], ['My shift', 'Company day'])
        self.assertEqual(data['companies'][0]['count'], 2)
        self.assertEqual(scoped.next_one()['name'], 'My shift')
        self.assertNotIn('Outside', str(data))
        with self.assertRaises(AccessError):
            reader.year(self.wed.year)
        with self.assertRaises(AccessError):
            reader.import_workspace(self.wed.year)
        portal = self._TO(reader.env.user, self.company)
        with self.assertRaises(AccessError):
            portal.public_holiday_year(year=self.wed.year)
        for read in (portal.get_next_holidays, portal.get_holiday_calendar,
                     portal.get_work_calendars, portal.get_calendar_month_public):
            with self.assertRaises(AccessError):
                read()

    def test_holiday_portal_no_match_no_calendar_or_failed_lookup(self):
        self._H().add(self.company.id, 'Never a fallback', self.wed.isoformat(), country='VN')
        reader = self._holiday_portal()

        def empty():
            result = reader.my_year(self.wed.year)
            self.assertEqual(result['companies'], [])
            self.assertFalse(result['next'])
            self.assertFalse(result['next_ahead'])
            self.assertFalse(reader.next_one())

        empty()
        self.vinh.user_id = reader.env.user
        with patch.object(type(reader), '_own_calendar', side_effect=AccessError('no access')):
            empty()
        with patch.object(type(reader), '_own_calendar', return_value=(self.company, False)):
            empty()
        self.vinh.current_version_id.resource_calendar_id = False
        empty()

    def test_employee_next_year_never_falls_back_to_other_calendars(self):
        reader = self._H(self.plain, self.company)
        board = self._H()
        today = date.today()
        next_year = today.year + 1
        board.add(self.solo.id, 'Other company', today.isoformat())
        board.add(self.company.id, 'Other location', today.isoformat(), country='ID')
        result = reader.my_year()
        self.assertFalse(result['next'] or result['next_ahead'] or reader.next_one())
        self.assertEqual(result['companies'][0]['count'], 0)
        board.add(self.company.id, 'Next local day', date(next_year, 1, 12).isoformat(),
                  date(next_year, 1, 13).isoformat(), country='VN')
        result = reader.my_year()
        self.assertFalse(result['next'])
        self.assertEqual(result['next_ahead']['name'], 'Next local day')
        self.assertEqual(reader.next_one()['name'], 'Next local day')
        following = reader.with_context(lang='en_US').my_year(next_year)
        self.assertEqual(following['next']['name'], 'Next local day')
        self.assertEqual(following['companies'][0]['rows'][0]['duration_label'], '2 days')
        self.assertEqual(result['companies'][0]['count'], 0)

    def test_t5_one_country_company_column_unchanged(self):
        """The old reader, verbatim in spirit: every row of the company, in the
        company calendar's time zone. A one-calendar company reads the same."""
        H = self._H(companies=self.solo | self.company)
        H.add(self.solo.id, 'TF2P4 Solo A', self.mon.isoformat(), self.wed.isoformat())
        H.add(self.solo.id, 'TF2P4 Solo B', self.fri.isoformat())
        first, last = date(self.wed.year, 1, 1), date(self.wed.year, 12, 31)
        today = H._today()
        new = H._column(self.solo, first, last, today)
        tz = pytz.timezone(self.cal_solo.tz)
        lo, hi = H._bounds(first, last, tz)
        old_rows = self.env['resource.calendar.leaves'].sudo().search([
            ('resource_id', '=', False), ('company_id', '=', self.solo.id), ('time_type', '=', 'leave'),
            ('date_from', '<=', hi), ('date_to', '>=', lo)], order='date_from')
        old = [(r.name, H._local_date(r.date_from, tz).isoformat(),
                (H._local_date(r.date_to, tz)).isoformat()) for r in old_rows]
        self.assertEqual([(r['name'], r['date'], r['date_to']) for r in new['rows']], old)
        self.assertEqual((new['name'], new['country'], new['has_calendar']),
                         (self.solo.name, self.sg.name, True))
        cols = [c for c in H.year(self.wed.year)['companies'] if c['company_id'] == self.solo.id]
        self.assertEqual(len(cols), 1, 'one country, one column, named as before')
        self.assertEqual(cols[0]['name'], self.solo.name)

    # ============================================================== T6 optional
    def test_t6_optional_holidays_not_shipped(self):
        """Part D is NOT shipped: no storage on a holiday row is safe for every
        reader (report). The kind list is unchanged."""
        kinds = dict(self.env['resource.calendar.leaves']._fields['pb_holiday_kind'].selection)
        self.assertNotIn('optional', kinds)

    # ============================================================== T7 catch-up
    def _seed_missing(self):
        H = self._H()
        H._create_row(self.company, self.cal_vn, 'TF2P4 Missing A', self.wed, self.wed, calendars=self.cal_vn)
        nxt = self.wed + timedelta(days=7)
        H._create_row(self.company, self.cal_vn, 'TF2P4 Missing B', nxt, nxt, calendars=self.cal_vn)
        return nxt

    def test_t7_preview_finds_the_missing_set_and_counts(self):
        nxt = self._seed_missing()
        lv = self._leave(self.vina, self.free, self.mon, self.fri)
        res = self._H().catchup_preview('VN')
        cal = next(c for c in res['calendars'] if c['id'] == self.cal_vn2.id)
        names = [m['name'] for m in cal['missing'] if m['name'].startswith('TF2P4')]
        self.assertEqual(names, ['TF2P4 Missing A', 'TF2P4 Missing B'])
        a = next(m for m in cal['missing'] if m['name'] == 'TF2P4 Missing A')
        b = next(m for m in cal['missing'] if m['name'] == 'TF2P4 Missing B')
        self.assertEqual((a['leaves'], b['leaves']), (1, 0))
        self.assertFalse(a['needs_second'])
        self.assertNotIn(self.cal_vn.id, [c['id'] for c in res['calendars']], 'the main one misses none')
        self.assertIn('missing', res['sentence'])
        self.assertEqual(lv.number_of_days, 5, 'a preview changes nothing')
        self.assertFalse(self._rows('TF2P4 Missing A').filtered(lambda r: r.calendar_id == self.cal_vn2))
        self.assertTrue(nxt)

    def test_t7_apply_adds_only_the_ticked_and_reports_before_after(self):
        self._seed_missing()
        lv = self._leave(self.vina, self.free, self.mon, self.fri)
        res = self._H().catchup_preview('VN')
        cal = next(c for c in res['calendars'] if c['id'] == self.cal_vn2.id)
        key_a = next(m['key'] for m in cal['missing'] if m['name'] == 'TF2P4 Missing A')
        with self.assertRaises(AccessError):
            self._H(self.officer).catchup_apply('VN', self.cal_vn2.id, [key_a])
        out = self._H(self.admin).catchup_apply('VN', self.cal_vn2.id, [key_a])
        self.assertEqual([a['name'] for a in out['added']], ['TF2P4 Missing A'])
        self.assertTrue(self._rows('TF2P4 Missing A').filtered(lambda r: r.calendar_id == self.cal_vn2))
        self.assertFalse(self._rows('TF2P4 Missing B').filtered(lambda r: r.calendar_id == self.cal_vn2),
                         'only the ticked one')
        change = next(c for c in out['changes'] if c['id'] == lv.id)
        self.assertEqual((change['before'], change['after']), (5, 4))
        self.assertFalse(change['refused'])

    def test_t7_closed_pay_needs_the_second_confirmation(self):
        self._seed_missing()
        lv = self._leave(self.vina, self.free, self.mon, self.fri)
        Slip = self.env['hr.payslip'].sudo()
        try:
            slip = Slip.create({'name': 'TF2P4 slip', 'employee_id': self.vina.id,
                                'date_from': self.mon - timedelta(days=self.mon.day - 1),
                                'date_to': self.fri + timedelta(days=10)})
            self.env.cr.execute("UPDATE hr_payslip SET state = 'done' WHERE id = %s", [slip.id])
            self.env.invalidate_all()
        except Exception as exc:                            # noqa: BLE001
            self.skipTest('a payslip cannot be made here: %s' % exc)
        res = self._H().catchup_preview('VN')
        cal = next(c for c in res['calendars'] if c['id'] == self.cal_vn2.id)
        a = next(m for m in cal['missing'] if m['name'] == 'TF2P4 Missing A')
        self.assertEqual(a['closed_pay'], 1)
        self.assertTrue(a['needs_second'])
        out = self._H(self.admin).catchup_apply('VN', self.cal_vn2.id, [a['key']])
        self.assertFalse(out['added'], 'not without the second confirmation')
        self.assertEqual(lv.number_of_days, 5)
        out = self._H(self.admin).catchup_apply('VN', self.cal_vn2.id, [a['key']], confirmed=[a['key']])
        self.assertEqual([x['name'] for x in out['added']], ['TF2P4 Missing A'])

    def test_t7_a_request_over_its_balance_blocks_the_holiday_and_is_said_first(self):
        """What stock does (F25, found here — ledger G28): the re-count first
        puts every request over those dates back to waiting, and that write
        runs the balance check OUTSIDE stock's own try. One request already
        over its balance makes stock refuse the whole holiday write with its
        own sentence; nothing changes and nobody is told. The preview says so
        BEFORE, the catch-up does not try it, and a forced write is refused."""
        self._seed_missing()
        Kind = self.env['hr.leave.type'].sudo()
        counted = Kind.create({'name': 'TF2P4 Counted', 'company_id': self.company.id,
                               'requires_allocation': True, 'leave_validation_type': 'hr',
                               'allocation_validation_type': 'hr'})
        alloc = self.env['hr.leave.allocation'].sudo().create({
            'name': 'TF2P4 grant', 'employee_id': self.vina.id, 'holiday_status_id': counted.id,
            'number_of_days': 5, 'allocation_type': 'regular',
            'date_from': self.mon - timedelta(days=60)})
        if alloc.state != 'validate':
            alloc.action_approve()
        lv = self._leave(self.vina, counted, self.mon, self.fri)
        self.assertEqual(lv.state, 'validate')
        # the grant is lowered afterwards (the request is now over its balance)
        self.env.cr.execute("UPDATE hr_leave_allocation SET number_of_days = 2 WHERE id = %s", [alloc.id])
        self.env.invalidate_all()
        res = self._H().catchup_preview('VN')
        cal = next(c for c in res['calendars'] if c['id'] == self.cal_vn2.id)
        a = next(m for m in cal['missing'] if m['name'] == 'TF2P4 Missing A')
        self.assertEqual(a['refuse'], 1)
        self.assertTrue(a['blocked'])
        self.assertTrue(any('will not accept' in line for line in a['lines']), a['lines'])
        msgs = len(lv.message_ids)
        out = self._H(self.admin).catchup_apply('VN', self.cal_vn2.id, [a['key']], confirmed=[a['key']])
        self.assertFalse(out['added'])
        self.assertIn('TF2P4 Vina', out['skipped'][0]['why'])
        # forcing it: stock refuses the holiday itself, with its own sentence
        with self.assertRaises(UserError) as caught:
            with self.env.cr.savepoint():
                self._H()._create_row(self.company, self.cal_vn2, 'TF2P4 Missing A', self.wed, self.wed,
                                      calendars=self.cal_vn2)
        self.assertIn('TF2P4 Vina', str(caught.exception))
        self.assertEqual((lv.state, lv.number_of_days), ('validate', 5), 'nothing changed')
        self.assertEqual(len(lv.message_ids), msgs, 'nobody told')
        self.assertFalse(self._rows('TF2P4 Missing A').filtered(lambda r: r.calendar_id == self.cal_vn2))

    # ============================================================== the tab
    def test_tab_year_compare_and_next(self):
        H = self._H()
        H.add(self.company.id, 'TF2P4 Tab VN', self.wed.isoformat(), country='VN')
        H.add(self.company.id, 'TF2P4 Tab ID', self.fri.isoformat(), country='ID')
        TO = self._TO()
        year = TO.get_holiday_calendar({'country': 'VN'}, self.wed.year)
        self.assertEqual(year['mode'], 'year')
        names = [h['name'] for h in year['view']['holidays']]
        self.assertIn('TF2P4 Tab VN', names)
        self.assertNotIn('TF2P4 Tab ID', names)
        self.assertEqual(year['view']['days'][self.wed.isoformat()]['name'], 'TF2P4 Tab VN')
        self.assertTrue(year['targets'])
        cmp_ = TO.get_holiday_calendar({'country': ''}, self.wed.year)
        self.assertEqual(cmp_['mode'], 'compare')
        row = next(r for r in cmp_['compare']['rows'] if r['date'] == self.wed.isoformat())
        self.assertEqual(row['cells']['VN']['name'], 'TF2P4 Tab VN')
        self.assertNotIn('ID', row['cells'])
        nxt = TO.get_next_holidays({'country': 'ID'})
        self.assertFalse(nxt['all'])
        self.assertTrue(all(i['code'] == 'ID' for i in nxt['items']))
        self.assertLessEqual(len(TO.get_next_holidays(None)['items']), 5)

    def test_tab_access(self):
        with self.assertRaises(AccessError):
            self._TO(self.plain, self.company).get_holiday_calendar(None)
        with self.assertRaises(AccessError):
            self._TO(self.officer).set_calendar_country(self.cal_id.id, self.sg.id)
        cals = self._TO(self.admin).get_work_calendars()
        self.assertTrue(cals['can_edit'])
        row = next(r for r in cals['rows'] if r['id'] == self.cal_id.id)
        self.assertEqual(row['code'], 'ID')
        with self.assertRaises(UserError):
            self._TO(self.admin).set_calendar_country(self.cal_id.id, self.env.ref('base.fr').id)

    def test_recount_preview_counts_before_writing(self):
        lv = self._leave(self.vina, self.free, self.mon, self.fri)
        self._leave(self.indra, self.free, self.mon, self.fri)
        info = self._H().recount_preview(self.company.id, country='VN', date_from=self.wed.isoformat())
        self.assertEqual(info['leaves'], 1, 'only the VN person\'s days change')
        self.assertEqual(info['calendars'], 2)
        self.assertTrue(info['lines'])
        self.assertEqual(lv.number_of_days, 5)

    # ============================================================== T10 words
    def test_employee_holiday_language_references(self):
        # A translated term in another view or in the staff client alone
        # does not translate the employee page.
        view = 'model_terms:ir.ui.view,arch_db:pb_timeoff.'
        sources = {
            view + 'portal_breadcrumbs_holidays': ('Public holidays',),
            view + 'portal_my_home_holidays': ('Public holidays',),
            view + 'portal_my_holidays': (
                'My public holidays', 'Public holidays', 'Today', 'No country set',
                'We could not find your work calendar. Please contact HR.',
                'No upcoming public holidays on this calendar.'),
            'code:addons/pb_timeoff/controllers/portal.py': (
                'Time off', 'today', 'tomorrow', 'in %s days', 'Next: %(what)s, %(when)s',
                'See the public holidays on your work calendar.',
                'Next holiday: %(name)s on %(date)s', 'No holidays on this calendar for %s yet.'),
            'code:addons/pb_timeoff/models/pb_holidays.py': (
                'Public holiday', '%s days', 'Open Public holidays in My Payobook to see your calendar.'),
        }
        for locale in ('vi_VN', 'id_ID'):
            catalog = polib.pofile(str(ROOT / 'i18n' / (locale + '.po')))
            for source, messages in sources.items():
                for message in messages:
                    with self.subTest(locale=locale, message=message, source=source):
                        entry = catalog.find(message)
                        self.assertTrue(entry and entry.msgstr.strip())
                        self.assertIn(source, [ref for ref, _line in entry.occurrences])
                        if source.startswith('code:'):
                            self.assertIn('odoo-python', entry.comment)
                        self.assertCountEqual(re.findall(r'%(?:\(\w+\))?s', message),
                                              re.findall(r'%(?:\(\w+\))?s', entry.msgstr))

    def test_t10_new_words_in_both_languages(self):
        catalogs = {n: polib.pofile(str(ROOT / 'i18n' / n)) for n in ('vi_VN.po', 'id_ID.po')}
        words = [
            'Holiday calendar', 'Holiday calendar %s', 'Year view', 'Compare countries', 'Add a day',
            'Import calendar', 'Paste a list', 'still to come', 'long weekend', 'Next holidays',
            'Open the holiday calendar', 'Working-hours calendars', 'Review',
            "H = holiday in that person's country",
            'Holidays are skipped when leave days are counted, and show as H on the Leave calendar.',
            'No leave request falls on these dates, so no leave changes.',
            '%s leave requests over these dates will be re-counted; each gets a note saying what changed.',
            '%(n)s people working in %(country)s are missing %(what)s.',
            'Only Time Off administrators can change a calendar\'s country.',
            'Saved. No holiday was moved.', 'Edit calendars',
            'To change a published holiday, close this window, open Edit calendars and choose Edit beside the holiday.',
        ]
        for word in words:
            for name, cat in catalogs.items():
                entry = cat.find(word)
                self.assertTrue(entry and entry.msgstr.strip(), '%s: %s' % (name, word))
                self.assertNotRegex(entry.msgstr, BANNED)

    def test_t10_no_tenant_name_and_no_odoo_in_new_files(self):
        for rel in ('models/holiday_country.py', 'models/holiday_catchup.py', 'models/timeoff_holidays.py',
                    'static/src/js/timeoff_holidays.js', 'static/src/xml/timeoff_holidays.xml',
                    'static/src/scss/timeoff_holidays.scss', 'tests/test_timeoff2_p4.py'):
            text = (ROOT / rel).read_text()
            self.assertNotRegex(text, TENANTS, rel)
            if rel.endswith('.xml'):
                self.assertNotRegex(text, BANNED, rel)
        journey = (ROOT / 'models' / 'holiday_journey.py').read_text()
        self.assertNotRegex(journey.split("_('The supplied reference workbook")[1].split(')')[0], TENANTS)
