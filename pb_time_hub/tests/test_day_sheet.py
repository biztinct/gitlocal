# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 3 — the day view, the one time format and the one zone rule.

* ``get_day(..., sheet=True)``: its shape, one batched read whatever the head
  count, a night shift, a person in another zone, the raw clock records with
  their source in words, and the access rails. The old list shape stays.
* ``clock_label`` / ``day_label`` / ``punch_labels``: '07:30 AM', 'Mon 14 Dec'.
* The zone rule: every ``_emp_tz`` is ``hr.attendance._pb_local_tz`` and never
  the viewer's own zone.
"""
from datetime import date, datetime, time

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged

from ..models.time_format import clock_label, day_label, punch_labels

DAY = date(2026, 11, 3)          # a Tuesday, safely in the past
START, END = '2026-11-02', '2026-11-08'


@tagged('post_install', '-at_install')
class TestDaySheet(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.tz = 'Europe/London'        # the viewer's zone must never matter
        cls.env.user.lang = 'en_US'
        cls.review = cls.env['pb.time.review']
        cls.company = cls.env.company
        cls.dept = cls.env['hr.department'].create({
            'name': 'S3 Day sheet', 'company_id': cls.company.id})
        cls.filters = {'department': [cls.dept.id]}

        def emp(name, tz):
            return cls.env['hr.employee'].create({
                'name': name, 'company_id': cls.company.id, 'tz': tz,
                'department_id': cls.dept.id})

        cls.day_p = emp('S3 Day Person', 'Asia/Ho_Chi_Minh')
        cls.night_p = emp('S3 Night Person', 'Asia/Ho_Chi_Minh')
        cls.far_p = emp('S3 Sydney Person', 'Australia/Sydney')
        # A configured company may assign its only attendance policy to
        # every new hire. This fixture exercises the personal-zone fallback.
        if 'pb_attendance_policy_id' in cls.far_p._fields:
            cls.far_p.pb_attendance_policy_id = False
        cls.none_p = emp('S3 No Clock Person', 'Asia/Ho_Chi_Minh')
        Att = cls.env['hr.attendance']
        # 07:30 AM – 04:30 PM in Ho Chi Minh City (UTC+7)
        Att.create({'employee_id': cls.day_p.id, 'pb_entry_source': 'grid',
                    'check_in': datetime(2026, 11, 3, 0, 30),
                    'check_out': datetime(2026, 11, 3, 9, 30)})
        # 10:00 PM – 06:00 AM the next morning, Ho Chi Minh City
        Att.create({'employee_id': cls.night_p.id, 'pb_entry_source': 'device',
                    'check_in': datetime(2026, 11, 3, 15, 0),
                    'check_out': datetime(2026, 11, 3, 23, 0)})
        # 09:00 AM – 05:00 PM in Sydney (UTC+11 in November): starts the
        # day before in UTC, and still counts and shows on Tue 3 Nov
        Att.create({'employee_id': cls.far_p.id, 'pb_entry_source': 'grid',
                    'check_in': datetime(2026, 11, 2, 22, 0),
                    'check_out': datetime(2026, 11, 3, 6, 0)})
        tmpl = cls.env['hr.shift.template'].create({
            'name': 'S3 Day', 'code': 'S3D', 'start_hour': 8.0, 'end_hour': 17.0,
            'is_overnight': False, 'shift_type': 'morning', 'company_id': cls.company.id})
        # the person with no clock times still has a published shift
        cls.env['hr.shift.planning'].create({
            'employee_id': cls.none_p.id, 'shift_template_id': tmpl.id, 'date': DAY,
            'start_datetime': datetime(2026, 11, 3, 1, 0),
            'end_datetime': datetime(2026, 11, 3, 10, 0), 'state': 'published'})

    def sheet(self, **kw):
        return self.review.get_day(START, END, DAY.isoformat(), self.filters, sheet=True, **kw)

    def row(self, data, person):
        return next(r for r in data['rows'] if r['id'] == person.id)

    # ------------------------------------------------------------ shape
    def test_sheet_shape_and_old_shape(self):
        data = self.sheet()
        self.assertEqual(data['mode'], 'day')
        self.assertEqual(data['title'], 'Tue 3 Nov')
        self.assertEqual((data['prev'], data['next']), ('2026-11-02', '2026-11-04'))
        for key in ('summary', 'totals', 'rows', 'zone_line', 'period_label'):
            self.assertIn(key, data)
        names = [r['name'] for r in data['rows']]
        self.assertEqual(names, sorted(names, key=str.lower))       # one department: by name
        self.assertIn(self.day_p.id, [r['id'] for r in data['rows']])
        row = self.row(data, self.day_p)
        self.assertEqual((row['clock_in'], row['clock_out']), ('07:30 AM', '04:30 PM'))
        self.assertEqual(row['department'], 'S3 Day sheet')
        for key in ('hours', 'status', 'events', 'flags', 'zone_label', 'kind'):
            self.assertIn(key, row)
        # the old caller still gets its list
        old = self.review.get_day(START, END, DAY.isoformat(), self.filters)
        self.assertIsInstance(old, list)
        self.assertTrue(all('cell' in r for r in old))
        with self.assertRaises(ValidationError):
            self.review.get_day(START, END, '2026-11-20', self.filters, sheet=True)

    def test_totals_match_the_period(self):
        """The day view adds up to the same hours as the Timeline tile."""
        data = self.sheet()
        period = self.review.get_period(START, END, self.filters)
        day = next(c for c in period['calendar'] if c['date'] == DAY.isoformat())
        for key in ('normal', 'overtime', 'excess', 'bonus', 'approved', 'night'):
            self.assertAlmostEqual(data['totals'][key], day['totals'][key], places=2, msg=key)
        self.assertEqual(data['summary']['clocked'], day['people'])

    # ------------------------------------------------------------ zones
    def test_night_shift_and_other_zone(self):
        data = self.sheet()
        night = self.row(data, self.night_p)
        self.assertEqual((night['clock_in'], night['clock_out']), ('10:00 PM', '06:00 AM'))
        self.assertTrue(night['out_next_day'])
        far = self.row(data, self.far_p)
        self.assertEqual((far['clock_in'], far['clock_out']), ('09:00 AM', '05:00 PM'))
        self.assertEqual(far['date'], DAY.isoformat())
        # two zones on the list: said once, and shown on each row
        self.assertEqual(data['zone_count'], 2)
        self.assertTrue(all(r['show_zone'] for r in data['rows']))
        self.assertIn('Sydney', far['zone_label'])
        self.assertIn('Ho Chi Minh', night['zone_label'])
        self.assertNotIn('London', data['zone_line'])

    def test_one_zone_is_said_once(self):
        data = self.review.get_day(START, END, DAY.isoformat(), self.filters, search='S3 Day Person',
                                   sheet=True)
        self.assertEqual(data['zone_count'], 1)
        self.assertIn('Ho Chi Minh City', data['zone_line'])
        self.assertFalse(data['rows'][0]['show_zone'])

    # ------------------------------------------------------------ clock records
    def test_raw_clock_records_and_sources(self):
        data = self.sheet()
        events = self.row(data, self.day_p)['events']
        self.assertEqual([e['time'] for e in events], ['07:30 AM', '04:30 PM'])
        self.assertEqual({e['source'] for e in events}, {'By hand'})
        night = self.row(data, self.night_p)['events']
        self.assertEqual({e['source'] for e in night}, {'Time clock'})
        self.assertTrue(night[-1]['next_day'])
        missing = self.row(data, self.none_p)
        self.assertEqual(missing['events'], [])
        self.assertTrue(missing['flags']['missing'])
        self.assertEqual(missing['status']['label'], 'No clock-in or clock-out')
        self.assertEqual(data['summary']['missing'], 1)
        text = repr(data)
        for bad in ('ATC/', 'Odoo', ':00:00'):
            self.assertNotIn(bad, text)

    # ------------------------------------------------------------ batching
    def test_query_count_does_not_grow_with_people(self):
        def run(n):
            dept = self.env['hr.department'].create({'name': 'S3 batch %s' % n,
                                                     'company_id': self.company.id})
            people = self.env['hr.employee'].create([{
                'name': 'S3 Batch %s-%02d' % (n, i), 'company_id': self.company.id,
                'tz': 'Asia/Ho_Chi_Minh', 'department_id': dept.id} for i in range(n)])
            self.env['hr.attendance'].create([{
                'employee_id': p.id, 'pb_entry_source': 'grid',
                'check_in': datetime(2026, 11, 3, 1, 0),
                'check_out': datetime(2026, 11, 3, 10, 0)} for p in people])
            self.env.flush_all()
            self.env.invalidate_all()
            before = self.env.cr.sql_log_count
            data = self.review.get_day(START, END, DAY.isoformat(), {'department': [dept.id]},
                                       sheet=True)
            self.assertEqual(len(data['rows']), n)
            return self.env.cr.sql_log_count - before

        small, big = run(4), run(16)
        # a fixed number of reads: twelve more people may cost a prefetch
        # chunk or two, never one read per person
        self.assertLessEqual(big - small, 4, (small, big))

    # ------------------------------------------------------------ person mode
    def test_person_mode(self):
        data = self.review.get_day(START, END, DAY.isoformat(), None, sheet=True,
                                   employee_id=self.day_p.id)
        self.assertEqual(data['mode'], 'person')
        self.assertEqual(len(data['rows']), 7)
        self.assertEqual(data['person']['name'], 'S3 Day Person')
        self.assertEqual(data['rows'][0]['day_label'], 'Mon 2 Nov')

    # ------------------------------------------------------------ rights
    def test_rights_unchanged(self):
        user = self.env['res.users'].create({
            'name': 'S3 No access', 'login': 's3-no-access',
            'company_id': self.company.id, 'company_ids': [(6, 0, [self.company.id])],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        with self.assertRaises(AccessError):
            self.review.with_user(user).get_day(START, END, DAY.isoformat(), self.filters,
                                                sheet=True)
        other = self.env['res.company'].create({'name': 'S3 Other company'})
        stranger = self.env['hr.employee'].create({'name': 'S3 Stranger', 'company_id': other.id,
                                                   'tz': 'UTC'})
        self.env['hr.attendance'].create({'employee_id': stranger.id,
                                          'check_in': datetime(2026, 11, 3, 1, 0),
                                          'check_out': datetime(2026, 11, 3, 9, 0)})
        mine = self.review.with_context(allowed_company_ids=[self.company.id])
        data = mine.get_day(START, END, DAY.isoformat(), None, sheet=True)
        self.assertNotIn(stranger.id, [r['id'] for r in data['rows']])
        person = mine.get_day(START, END, DAY.isoformat(), None, sheet=True,
                              employee_id=stranger.id)
        self.assertEqual(person['rows'], [])

    # ------------------------------------------------------------ the one format
    def test_formatter(self):
        self.assertEqual(clock_label(450), '07:30 AM')
        self.assertEqual(clock_label(0), '12:00 AM')
        self.assertEqual(clock_label(12 * 60), '12:00 PM')
        self.assertEqual(clock_label(13 * 60 + 5), '01:05 PM')
        self.assertEqual(day_label(self.env, date(2026, 12, 14)), 'Mon 14 Dec')
        self.assertEqual(day_label(self.env, date(2026, 12, 14), True), 'Mon 14 Dec 2026')
        att = self.env['hr.attendance'].search([('employee_id', '=', self.night_p.id)])
        self.assertEqual(punch_labels(att, 'Asia/Ho_Chi_Minh'),
                         {'in_label': '10:00 PM', 'out_label': '06:00 AM', 'out_next_day': True})

    def test_time_hub_banner_uses_chip_names(self):
        from ..models.time_hub import _kind_words
        words = _kind_words()
        self.assertEqual(words['missing_punch'], 'No clock-in or clock-out')
        self.assertEqual(words['missing_checkout'], 'No clock-out')

    # ------------------------------------------------------------ the one zone rule
    def test_zone_rule_everywhere(self):
        """Without a policy, the person's zone comes first; the work schedule's zone and the viewer's zone
        (London here) never win over it."""
        self.company.resource_calendar_id.tz = 'Asia/Jakarta'
        Att = self.env['hr.attendance']
        self.assertEqual(Att._pb_local_tz(self.far_p).zone, 'Australia/Sydney')
        self.assertEqual(Att._pb_local_tz(self.env['hr.employee']).zone, 'UTC')
        week = self.env['hr.attendance.weekentry']
        wizard = self.env['pb.attendance.import.wizard']
        for person in (self.far_p, self.day_p):
            zone = Att._pb_local_tz(person).zone
            self.assertEqual(week._emp_tz(person), zone)
            self.assertEqual(wizard._emp_tz(person), zone)
            if 'pb.ess.workforce' in self.env:
                self.assertEqual(self.env['pb.ess.workforce']._tzinfo(person).zone, zone)
            self.assertNotEqual(zone, 'Europe/London')


    # ------------------------------------------------------------ fix round 1
    def test_focus_matches_the_timeline_tile(self):
        """N6: with "With entries" chosen, the day lists the same people as
        the tile; the person with only a shift (no clock times) is not there."""
        period = self.review.get_period(START, END, self.filters, focus='entries')
        tile = next(c for c in period['calendar'] if c['date'] == DAY.isoformat())
        data = self.sheet(focus='entries')
        ids = {r['id'] for r in data['rows']}
        self.assertNotIn(self.none_p.id, ids)
        self.assertEqual(ids, {self.day_p.id, self.night_p.id, self.far_p.id})
        self.assertEqual(data['summary']['clocked'], tile['people'])
        # "All employees" still lists the rostered person
        self.assertIn(self.none_p.id, {r['id'] for r in self.sheet()['rows']})
        # a focus nobody matches gives an empty day, not everyone
        self.assertEqual(self.sheet(focus='excess')['rows'], [])

    def test_night_shift_end_is_marked_next_day(self):
        """N9: the row's shift text marks a next-day end."""
        tmpl = self.env['hr.shift.template'].create({
            'name': 'S3 Night', 'code': 'S3N', 'start_hour': 22.0, 'end_hour': 6.0,
            'is_overnight': True, 'shift_type': 'night', 'company_id': self.company.id})
        self.env['hr.shift.planning'].create({
            'employee_id': self.night_p.id, 'shift_template_id': tmpl.id, 'date': DAY,
            'start_datetime': datetime(2026, 11, 3, 15, 0),
            'end_datetime': datetime(2026, 11, 3, 23, 0), 'state': 'published'})
        row = self.row(self.sheet(), self.night_p)
        self.assertEqual((row['shift']['start'], row['shift']['end']), ('10:00 PM', '06:00 AM'))
        self.assertTrue(row['shift']['next_day'])


@tagged('post_install', '-at_install')
class TestStageThreeWords(TransactionCase):
    """The leftovers stage 3 fixed outside the day view."""

    def test_at_most_three_names(self):
        Corr = self.env['hr.attendance.correction']
        self.assertEqual(Corr._short_names(['Ann', 'Bao']), 'Ann, Bao')
        self.assertEqual(Corr._short_names(['Ann', 'Bao', 'Chi', 'Dung', 'Em']),
                         'Ann, Bao, Chi +2 more')

    def test_inbox_says_who_raised_a_fix(self):
        Corr = self.env['hr.attendance.correction']
        specs = Corr._chain_fact_specs()
        self.assertTrue(specs['from_exception'].get('internal'))
        self.assertNotIn('system itself', specs['from_exception']['label'])
        self.assertEqual(specs['raised_by']['type'], 'char')
        officer = self.env['res.users'].create({'name': 'S3 Officer Olga', 'login': 's3-olga'})
        emp = self.env['hr.employee'].create({'name': 'S3 Fix person',
                                              'company_id': self.env.company.id})
        fix = Corr.with_user(officer).sudo().create({
            'employee_id': emp.id, 'date': '2026-11-03', 'correction_type': 'create',
            'reason': 'S3', 'new_check_in': datetime(2026, 11, 3, 1, 0)})
        self.assertEqual(fix._fix_raised_by(), 'S3 Officer Olga')
        self.assertEqual(fix._chain_facts()['raised_by']['value'], 'S3 Officer Olga')

    def test_composer_reads_local_minutes(self):
        cockpit = self.env['pb.attendance.flow']
        emp = self.env['hr.employee'].create({'name': 'S3 Composer', 'tz': 'Asia/Ho_Chi_Minh',
                                              'company_id': self.env.company.id})
        # midnight is a real time, not "empty"
        self.assertEqual(cockpit._composer_utc(emp, '2026-11-03', 0), datetime(2026, 11, 2, 17, 0))
        self.assertEqual(cockpit._composer_utc(emp, '2026-11-03', 450), datetime(2026, 11, 3, 0, 30))
        # a clock-out after midnight is the next day (+1440)
        self.assertEqual(cockpit._composer_utc(emp, '2026-11-03', 1440 + 360),
                         datetime(2026, 11, 3, 23, 0))
        self.assertEqual(cockpit._source_words()['portal'], 'Phone')
