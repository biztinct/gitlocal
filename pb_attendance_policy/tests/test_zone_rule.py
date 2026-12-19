# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 3 fix round 1 — the screen shows what pay uses.

The ONE zone of a person's clock times (`hr.attendance._pb_local_tz`) is:
the person's attendance rules' zone → their own zone → their work schedule
zone → the company work schedule zone → UTC. A junk name is UTC. Never the
viewer's zone. Pay (`pb.clock.payroll._tz`) reads the same zone.

* the rules' zone wins over a drifted person zone (sign-in / login linking
  can set the person's zone to wherever a browser was);
* no rules → person → schedule → UTC; a junk name → UTC;
* the week entry form, the CLOSE lock, the day view words and the Exceptions
  fix all follow it; the fix stores the right UTC moment;
* the Excel "Clock records" column keeps every raw tap when the person's own
  zone differs from the rules' zone — a night shift and the Sydney
  daylight-saving night included;
* one zone lookup per batch of people, never one per person-day.
"""
from datetime import date, datetime, time, timedelta

import pytz

from odoo.tests import TransactionCase, tagged

HCM = 'Asia/Ho_Chi_Minh'
SYD = 'Australia/Sydney'


@tagged('post_install', '-at_install')
class TestZoneRule(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.tz = 'Europe/London'          # the viewer's zone must never matter
        cls.env.user.lang = 'en_US'
        cls.company = cls.env.company
        cls.Att = cls.env['hr.attendance']
        cls.Emp = cls.env['hr.employee']
        cls.cal_hcm = cls.env['resource.calendar'].create({
            'name': 'DEMO Zone HCM week', 'tz': HCM, 'company_id': cls.company.id})
        cls.policy = cls.env['pb.attendance.policy'].create({
            'name': 'DEMO Zone rules HCM', 'company_id': cls.company.id, 'tz': HCM})
        cls.policy_syd = cls.env['pb.attendance.policy'].create({
            'name': 'DEMO Zone rules Sydney', 'company_id': cls.company.id, 'tz': SYD})
        cls.dept = cls.env['hr.department'].create({
            'name': 'DEMO Zone team', 'company_id': cls.company.id})
        # her own zone drifted to Sydney (a login made from a Sydney browser);
        # her schedule and her attendance rules are Ho Chi Minh City
        cls.drift = cls._emp('DEMO Zone Drifted', SYD, policy=cls.policy)

    @classmethod
    def _emp(cls, name, tz, policy=None, cal=None, code=None):
        return cls.Emp.create({
            'name': name, 'tz': tz, 'company_id': cls.company.id,
            'department_id': cls.dept.id,
            'resource_calendar_id': (cal or cls.cal_hcm).id,
            'pb_attendance_policy_id': policy.id if policy else False,
            'barcode': code or False})

    def _sql_tz(self, emp, value):
        """Set a person's zone past the ORM (the field is required, and a
        junk name cannot be typed). The column is NOT NULL, so "no zone" is
        an empty name."""
        self.env.flush_all()
        self.env.cr.execute('UPDATE resource_resource SET tz = %s WHERE id = %s',
                            (value, emp.resource_id.id))
        self.env.invalidate_all()

    # ------------------------------------------------------------ the order
    def test_01_rules_zone_wins_over_a_drifted_person_zone(self):
        tz = self.Att._pb_local_tz(self.drift)
        self.assertEqual(tz.zone, HCM)
        self.assertEqual(self.env['hr.attendance.weekentry']._emp_tz(self.drift), HCM)
        # pay reads the very same zone
        self.assertEqual(self.env['pb.clock.payroll']._tz(self.drift).zone, HCM)
        # 06:30 AM in Ho Chi Minh City is 11:30 PM UTC the evening before (and
        # 10:30 AM in Sydney): the punch counts on the Ho Chi Minh City day
        punch = datetime(2026, 11, 2, 23, 30)
        self.assertEqual(self.Att._pb_local_day_of(self.drift, punch), date(2026, 11, 3))
        # the CLOSE lock guards the same day
        self.assertEqual(self.env['pb.wf.lock']._local_day(self.drift, punch), date(2026, 11, 3))
        # the words name the zone really used
        words = self.env['pb.attendance.flow']._zone_label(tz, date(2026, 11, 3))
        self.assertIn('Ho Chi Minh', words)
        self.assertNotIn('Sydney', words)

    def test_02_no_rules_person_then_schedule_then_utc(self):
        cal_syd = self.env['resource.calendar'].create({
            'name': 'DEMO Zone Sydney week', 'tz': SYD, 'company_id': self.company.id})
        emp = self._emp('DEMO Zone No Rules', 'Asia/Jakarta', cal=cal_syd)
        self.assertEqual(self.Att._pb_local_tz(emp).zone, 'Asia/Jakarta')
        self.assertEqual(self.env['pb.clock.payroll']._tz(emp).zone, 'Asia/Jakarta')
        # no person zone → the person's work schedule zone (what pay reads too)
        self._sql_tz(emp, '')
        self.assertEqual(self.Att._pb_local_tz(emp).zone, SYD)
        self.assertEqual(self.env['pb.clock.payroll']._tz(emp).zone, SYD)
        # no schedule of their own → the company work schedule zone
        company_tz = self.company.resource_calendar_id.tz
        emp.resource_calendar_id = False
        self._sql_tz(emp, '')
        self.assertEqual(self.Att._pb_local_tz(emp).zone, company_tz or 'UTC')
        # nothing anywhere → UTC, never the viewer's London
        self.env.flush_all()
        self.env.cr.execute("UPDATE resource_calendar SET tz = '' WHERE id = %s",
                            (self.company.resource_calendar_id.id,))
        self.env.invalidate_all()
        self.assertEqual(self.Att._pb_local_tz(emp).zone, 'UTC')
        self.assertEqual(self.Att._pb_local_tz(self.Emp).zone, 'UTC')

    def test_03_junk_zone_name_is_utc(self):
        emp = self._emp('DEMO Zone Junk', HCM)
        self._sql_tz(emp, 'Mars/Olympus_Mons')
        self.assertEqual(self.Att._pb_local_tz(emp).zone, 'UTC')
        self.assertEqual(self.env['hr.attendance.weekentry']._emp_tz(emp), 'UTC')
        self.assertEqual(self.env['pb.clock.payroll']._tz(emp).zone, 'UTC')
        # a junk rules zone is UTC too (as pay reads it), not the person's zone
        pol = self.env['pb.attendance.policy'].create({
            'name': 'DEMO Zone junk rules', 'company_id': self.company.id, 'tz': HCM})
        emp2 = self._emp('DEMO Zone Junk Rules', HCM, policy=pol)
        self.env.flush_all()
        self.env.cr.execute("UPDATE pb_attendance_policy SET tz = 'Nowhere/Land' WHERE id = %s", (pol.id,))
        self.env.invalidate_all()
        self.assertEqual(self.Att._pb_local_tz(emp2).zone, 'UTC')
        self.assertEqual(self.env['pb.clock.payroll']._tz(emp2).zone, 'UTC')

    def test_04_one_lookup_per_batch(self):
        people = self.Emp.create([{
            'name': 'DEMO Zone Batch %02d' % i, 'tz': SYD, 'company_id': self.company.id,
            'pb_attendance_policy_id': (self.policy if i % 2 else self.policy_syd).id}
            for i in range(30)])
        self.env.flush_all()
        self.env.invalidate_all()
        people = self.Emp.browse(people.ids)
        cache = {}
        before = self.env.cr.sql_log_count
        zones = [self.Att._pb_local_tz(e, cache).zone for e in people]
        first = self.env.cr.sql_log_count - before
        # every person-day after the first lookup is free
        before = self.env.cr.sql_log_count
        for _day in range(7):
            for e in people:
                self.Att._pb_local_tz(e, cache)
        self.assertEqual(self.env.cr.sql_log_count - before, 0)
        self.assertLessEqual(first, 4, 'one read for the people, one for the rules')
        self.assertEqual(zones.count(HCM), 15)
        self.assertEqual(zones.count(SYD), 15)

    # ------------------------------------------------------------ stage 1 fix
    def test_05_exceptions_fix_stores_the_rules_zone_moment(self):
        self.env['pb.attendance.rule'].sudo().search([]).write({'active': False})
        self.env['pb.attendance.rule'].sudo().create({
            'name': 'DEMO Zone rule', 'company_id': False,
            'grace_in_minutes': 15, 'grace_out_minutes': 15, 'open_checkout_hours': 16})
        tmpl = self.env['hr.shift.template'].create({
            'name': 'DEMO Zone day', 'code': 'DEMOZD', 'start_hour': 8.0, 'end_hour': 16.0,
            'is_overnight': False, 'shift_type': 'morning', 'company_id': self.company.id})
        day = date.today() - timedelta(days=3)
        hcm = pytz.timezone(HCM)

        def utc(h, m=0):
            return hcm.localize(datetime.combine(day, time(h, m))).astimezone(pytz.utc).replace(tzinfo=None)

        self.env['hr.shift.planning'].create({
            'employee_id': self.drift.id, 'shift_template_id': tmpl.id, 'date': day,
            'start_datetime': utc(8), 'end_datetime': utc(16), 'state': 'published',
            'company_id': self.company.id})
        officer = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'DEMO ZONE HR', 'login': 'demo_zone_hr', 'tz': 'Europe/London',
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id,
                                  self.env.ref('hr.group_hr_user').id,
                                  self.env.ref('hr_attendance.group_hr_attendance_officer').id])]})
        Flow = self.env['pb.attendance.flow'].with_user(officer)
        rows = [r for r in Flow.get_control_data(day.isoformat(), day.isoformat())['exceptions']
                if r['employee_id'] == self.drift.id]
        self.assertTrue(rows, 'a rostered day with no clock times is an exception')
        res = Flow.fix_times([{
            'employee_id': self.drift.id, 'date': day.isoformat(), 'kind': rows[0]['kind'],
            'check_in': '07:30', 'check_out': '16:30', 'reason_code': 'forgot',
            'row_key': 'zone'}])[0]
        self.assertTrue(res['ok'], res)
        punch = self.env['hr.attendance.correction'].browse(res['correction_id']).fix_attendance_id
        # 07:30 AM / 04:30 PM in Ho Chi Minh City — not in Sydney, not in London
        self.assertEqual(punch.check_in, utc(7, 30))
        self.assertEqual(punch.check_out, utc(16, 30))
        self.assertEqual(punch._pb_local_day(), day)

    # ------------------------------------------------------------ day view
    def test_06_day_view_shows_the_rules_zone(self):
        hcm_day = date(2026, 11, 3)
        # 07:30 AM – 04:30 PM Ho Chi Minh City (00:30 – 09:30 UTC)
        self.Att.create({'employee_id': self.drift.id, 'pb_entry_source': 'grid',
                         'check_in': datetime(2026, 11, 3, 0, 30),
                         'check_out': datetime(2026, 11, 3, 9, 30)})
        data = self.env['pb.time.review'].get_day(
            '2026-11-02', '2026-11-08', hcm_day.isoformat(), {'department': [self.dept.id]}, sheet=True)
        row = next(r for r in data['rows'] if r['id'] == self.drift.id)
        self.assertEqual((row['clock_in'], row['clock_out']), ('07:30 AM', '04:30 PM'))
        self.assertEqual(row['zone'], HCM)
        self.assertIn('Ho Chi Minh', data['zone_line'])
        self.assertNotIn('Sydney', data['zone_line'])

    # ------------------------------------------------------------ Excel taps (N2)
    def _device(self, tz):
        return self.env['pb.clock.device'].sudo().create({
            'name': 'DEMO Zone clock %s' % tz, 'serial': 'DEMOZONE-%s' % tz.replace('/', '-'),
            'company_id': self.company.id, 'tz': tz})

    def _tap(self, device, emp, local_naive, tz):
        utc = pytz.timezone(tz).localize(local_naive).astimezone(pytz.utc).replace(tzinfo=None)
        return self.env['pb.clock.punch'].sudo().create({
            'device_id': device.id, 'user_code': emp.barcode, 'punch_local': local_naive,
            'punch_utc': utc, 'employee_id': emp.id, 'state': 'held'})

    def _export_cells(self, emp, first, last):
        review = self.env['pb.time.review']
        data = review._data(first.isoformat(), last.isoformat(), {'department': [self.dept.id]},
                            emp.name, None, 'all')
        employees = self.Emp.browse([r['id'] for r in data['rows']])
        review._export_evidence(data, employees, first, last)
        row = next(r for r in data['rows'] if r['id'] == emp.id)
        return row['days']

    def _night(self, emp, day, policy, tz):
        tmpl = self.env['hr.shift.template'].create({
            'name': 'DEMO Zone night %s' % emp.id, 'code': 'DEMOZN%s' % emp.id,
            'start_hour': 22.0, 'end_hour': 6.0, 'is_overnight': True, 'shift_type': 'night',
            'company_id': self.company.id})
        zone = pytz.timezone(tz)
        start = zone.localize(datetime.combine(day, time(22))).astimezone(pytz.utc).replace(tzinfo=None)
        end = zone.localize(datetime.combine(day + timedelta(days=1), time(6))).astimezone(pytz.utc).replace(tzinfo=None)
        return self.env['hr.shift.planning'].create({
            'employee_id': emp.id, 'shift_template_id': tmpl.id, 'date': day,
            'start_datetime': start, 'end_datetime': end, 'state': 'published',
            'company_id': self.company.id, 'pb_policy_id': policy.id if policy else False})

    def test_07_excel_keeps_raw_taps_night_shift(self):
        """A night shift in Ho Chi Minh City for a person whose own zone is
        Sydney: both taps are in the file, in Ho Chi Minh City time."""
        emp = self._emp('DEMO Zone Night Drift', SYD, policy=self.policy, code='7701')
        day = date(2026, 11, 3)
        self._night(emp, day, self.policy, HCM)
        dev = self._device(HCM)
        self._tap(dev, emp, datetime(2026, 11, 3, 21, 58), HCM)
        self._tap(dev, emp, datetime(2026, 11, 4, 6, 4), HCM)
        cells = self._export_cells(emp, date(2026, 11, 2), date(2026, 11, 8))
        clock = cells[day.isoformat()]['clock']
        self.assertIn('09:58 PM', clock[9])
        self.assertIn('06:04 AM (+1)', clock[9])
        self.assertIn('Ho Chi Minh', clock[6])
        # the same shift with no rules on it (zone = the person's): the taps
        # are still there, still in the rules' zone
        emp2 = self._emp('DEMO Zone Night Plain', SYD, policy=self.policy, code='7702')
        self._night(emp2, day, None, HCM)
        self._tap(dev, emp2, datetime(2026, 11, 3, 21, 55), HCM)
        self._tap(dev, emp2, datetime(2026, 11, 4, 6, 1), HCM)
        clock2 = self._export_cells(emp2, date(2026, 11, 2), date(2026, 11, 8))[day.isoformat()]['clock']
        self.assertIn('09:55 PM', clock2[9])
        self.assertIn('06:01 AM (+1)', clock2[9])

    def test_08_excel_keeps_raw_taps_sydney_daylight_saving_night(self):
        """Sydney rules, person's own zone Ho Chi Minh City, night shift over
        the night the clocks go forward (Sun 4 Oct 2026, 2:00 → 3:00 AM)."""
        emp = self._emp('DEMO Zone DST', HCM, policy=self.policy_syd, code='7703')
        day = date(2026, 10, 3)
        self._night(emp, day, self.policy_syd, SYD)
        dev = self._device(SYD)
        self._tap(dev, emp, datetime(2026, 10, 3, 21, 58), SYD)    # AEST, UTC+10
        self._tap(dev, emp, datetime(2026, 10, 4, 6, 4), SYD)      # AEDT, UTC+11
        self.assertEqual(self.Att._pb_local_tz(emp).zone, SYD)
        clock = self._export_cells(emp, date(2026, 9, 28), date(2026, 10, 4))[day.isoformat()]['clock']
        self.assertIn('09:58 PM', clock[9])
        self.assertIn('06:04 AM (+1)', clock[9])
        self.assertIn('Sydney', clock[6])
