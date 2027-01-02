# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 4 — the Hours grid: clock times and status per cell, the
person's own choices, hours "your way", and "Download Excel" that follows the
screen.
"""
import base64
import io
import zipfile
from datetime import date, datetime
from xml.etree import ElementTree as ET

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged

from ..models.time_format import hours_excel_format, hours_text

START, END = '2026-11-02', '2026-11-08'
DAY = '2026-11-03'
NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


def _book(export):
    """{sheet name: {cell ref: (value, style index)}} and the style formats."""
    z = zipfile.ZipFile(io.BytesIO(base64.b64decode(export['content'])))
    strings = [''.join(n.itertext()) for n in ET.fromstring(z.read('xl/sharedStrings.xml'))] \
        if 'xl/sharedStrings.xml' in z.namelist() else []
    names = [n.get('name') for n in ET.fromstring(z.read('xl/workbook.xml')).findall('.//m:sheet', NS)]
    styles = ET.fromstring(z.read('xl/styles.xml'))
    numfmts = {n.get('numFmtId'): n.get('formatCode') for n in styles.findall('.//m:numFmts/m:numFmt', NS)}
    xfs = [x.get('numFmtId') for x in styles.findall('.//m:cellXfs/m:xf', NS)]
    out = {}
    for i, name in enumerate(names, 1):
        cells = {}
        for c in ET.fromstring(z.read('xl/worksheets/sheet%d.xml' % i)).findall('.//m:c', NS):
            v = c.find('m:v', NS)
            value = None if v is None else (strings[int(v.text)] if c.get('t') == 's' else float(v.text))
            fmt = numfmts.get(xfs[int(c.get('s', 0))], xfs[int(c.get('s', 0))])
            cells[c.get('r')] = (value, fmt)
        out[name] = cells
    return names, out


@tagged('post_install', '-at_install')
class TestHoursGrid(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.tz = 'Europe/London'
        cls.env.user.lang = 'en_US'
        cls.review = cls.env['pb.time.review']
        cls.company = cls.env.company
        cls.dept = cls.env['hr.department'].create({'name': 'DEMO S4 Grid', 'company_id': cls.company.id})
        cls.filters = {'department': [cls.dept.id]}

        def emp(name):
            return cls.env['hr.employee'].create({
                'name': name, 'company_id': cls.company.id, 'tz': 'Asia/Ho_Chi_Minh',
                'department_id': cls.dept.id})

        cls.day_p = emp('DEMO S4 Day')
        cls.night_p = emp('DEMO S4 Night')
        cls.open_p = emp('DEMO S4 Open')
        cls.leave_p = emp('DEMO S4 Leave')
        cls.off_p = emp('DEMO S4 Off')
        Att = cls.env['hr.attendance']
        # 07:30 AM – 04:30 PM Ho Chi Minh City, typed in by hand (a fix)
        Att.create({'employee_id': cls.day_p.id, 'pb_entry_source': 'correction',
                    'check_in': datetime(2026, 11, 3, 0, 30), 'check_out': datetime(2026, 11, 3, 9, 30)})
        # 10:00 PM – 06:00 AM next morning, from the clock
        Att.create({'employee_id': cls.night_p.id, 'pb_entry_source': 'device',
                    'check_in': datetime(2026, 11, 3, 15, 0), 'check_out': datetime(2026, 11, 3, 23, 0)})
        # clocked in, never out
        Att.create({'employee_id': cls.open_p.id, 'pb_entry_source': 'device', 'check_in': datetime(2026, 11, 3, 1, 0)})
        lt = cls.env['hr.leave.type'].create({
            'name': 'DEMO S4 Annual', 'requires_allocation': False,
            'leave_validation_type': 'no_validation'})
        leave = cls.env['hr.leave'].create({
            'name': 'DEMO S4', 'employee_id': cls.leave_p.id, 'holiday_status_id': lt.id,
            'request_date_from': date(2026, 11, 3), 'request_date_to': date(2026, 11, 3)})
        if leave.state != 'validate':
            leave.sudo().action_approve()
        cls.env['pb.attendance.day.mark']._sealed().create({
            'company_id': cls.company.id, 'employee_id': cls.off_p.id, 'date': date(2026, 11, 3),
            'kind': 'day_off', 'marked_by_id': cls.env.uid, 'marked_at': fields.Datetime.now()})

    def cell(self, data, person, day=DAY):
        row = next(r for r in data['rows'] if r['id'] == person.id)
        return row['days'].get(day)

    # ------------------------------------------------------------ hours
    def test_hours_text_both_styles(self):
        env = self.env
        self.assertEqual(hours_text(env, 8.5), '8.5')
        self.assertEqual(hours_text(env, 8), '8')
        self.assertEqual(hours_text(env, 1234.25), '1,234.25')
        self.assertEqual(hours_text(env, 8.5, 'hm'), '8 h 30 min')
        self.assertEqual(hours_text(env, 8, 'hm'), '8 h')
        self.assertEqual(hours_text(env, 0.25, 'hm'), '15 min')
        self.assertEqual(hours_text(env, 8.333, 'hm'), '8 h 20 min')
        self.assertEqual(hours_text(env, 0, 'hm'), '0')
        self.assertEqual(hours_text(env, 7.999, 'hm'), '8 h')
        self.assertEqual(hours_text(env, 8.5, 'nonsense'), '8.5')
        self.assertEqual(hours_excel_format(env, 'decimal'), (1, 'General'))
        # fix round 1 (C8): the format follows the amount, as the screen does
        self.assertEqual(hours_excel_format(env, 'hm'), (24, '[h] "h" m "min"'))
        self.assertEqual(hours_excel_format(env, 'hm', 540), (24, '[h] "h"'))

    # ------------------------------------------------------------ cells
    def test_cells_carry_clock_times_edited_and_status(self):
        data = self.review.get_period(START, END, self.filters)
        c = self.cell(data, self.day_p)
        self.assertEqual((c['clock_in'], c['clock_out'], c['out_next_day']), ('07:30 AM', '04:30 PM', False))
        self.assertTrue(c['edited'])
        self.assertEqual(c['status'], 'ok')
        n = self.cell(data, self.night_p)
        self.assertEqual((n['clock_in'], n['clock_out'], n['out_next_day']), ('10:00 PM', '06:00 AM', True))
        self.assertFalse(n['edited'])
        o = self.cell(data, self.open_p)
        self.assertEqual((o['clock_in'], o['clock_out'], o['open']), ('08:00 AM', '', True))
        # fix round 1 (A1): the day sheet's rule — Exceptions lists it, so it is to fix
        self.assertEqual((o['status'], o['label']), ('fix', 'No clock-out'))
        lv = self.cell(data, self.leave_p)
        self.assertEqual((lv['status'], lv['tag']), ('leave', 'DEMO S4 Annual'))
        off = self.cell(data, self.off_p)
        self.assertEqual((off['status'], off['tag']), ('day_off', 'Day off'))
        # a day with nothing at all stays empty (the grid shows "—")
        self.assertIsNone(self.cell(data, self.day_p, '2026-11-05'))
        # the totals are the same numbers as before the cells were dressed
        self.assertEqual(data['totals'], self.review._data(START, END, self.filters)['totals'])

    def test_absent_wins(self):
        data = self.review._data(START, END, self.filters)
        row = next(r for r in data['rows'] if r['id'] == self.day_p.id)
        row['days'][DAY]['absent'] = True
        self.review._grid_cells({'rows': [row], 'calendar': []}, date(2026, 11, 2), date(2026, 11, 8))
        self.assertEqual(row['days'][DAY]['status'], 'absent')

    def test_query_count_does_not_grow_with_people(self):
        def run(n):
            dept = self.env['hr.department'].create({'name': 'DEMO S4 batch %s' % n,
                                                     'company_id': self.company.id})
            people = self.env['hr.employee'].create([{
                'name': 'DEMO S4 Batch %s-%02d' % (n, i), 'company_id': self.company.id,
                'tz': 'Asia/Ho_Chi_Minh', 'department_id': dept.id} for i in range(n)])
            self.env['hr.attendance'].create([{
                'employee_id': p.id, 'pb_entry_source': 'grid',
                'check_in': datetime(2026, 11, d, 1, 0), 'check_out': datetime(2026, 11, d, 10, 0)}
                for p in people for d in (3, 4, 5)])
            self.env.flush_all()
            self.env.invalidate_all()
            before = self.env.cr.sql_log_count
            data = self.review.get_period(START, END, {'department': [dept.id]})
            self.assertEqual(len(data['rows']), n)
            self.assertTrue(all(c.get('clock_in') for r in data['rows'] for c in r['days'].values()))
            return self.env.cr.sql_log_count - before

        small, big = run(4), run(24)
        self.assertLessEqual(big - small, 6, (small, big))

    # ------------------------------------------------------------ prefs
    def test_prefs_default_save_clean_and_per_person(self):
        self.assertEqual(self.review._prefs(), {'show': ['overall'], 'clock': True, 'style': 'decimal'})
        saved = self.review.save_prefs({'show': ['night', 'normal', 'bogus'], 'clock': False, 'style': 'hm'})
        self.assertEqual(saved, {'show': ['night', 'normal'], 'clock': False, 'style': 'hm'})
        self.assertEqual(self.review.get_period(START, END, self.filters)['prefs'], saved)
        # Overall with anything else is just Overall; an empty choice is Overall
        self.assertEqual(self.review.save_prefs({'show': ['overall', 'night']})['show'], ['overall'])
        self.assertEqual(self.review.save_prefs({'show': []})['show'], ['overall'])
        self.assertEqual(self.review.save_prefs({'style': 'weird'})['style'], 'decimal')
        # someone else starts from the defaults
        other = self.env['res.users'].create({
            'name': 'DEMO S4 Officer', 'login': 'demo-s4-officer',
            'company_id': self.company.id, 'company_ids': [(6, 0, [self.company.id])],
            'group_ids': [(6, 0, [self.env.ref('hr_attendance.group_hr_attendance_officer').id])]})
        self.assertEqual(self.review.with_user(other)._prefs()['style'], 'decimal')

    def test_rights_unchanged(self):
        user = self.env['res.users'].create({
            'name': 'DEMO S4 No access', 'login': 'demo-s4-no-access',
            'company_id': self.company.id, 'company_ids': [(6, 0, [self.company.id])],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        for call in (lambda r: r.get_period(START, END, self.filters),
                     lambda r: r.export_view(START, END, self.filters),
                     lambda r: r.save_prefs({'style': 'hm'})):
            with self.assertRaises(AccessError):
                call(self.review.with_user(user))
        other = self.env['res.company'].create({'name': 'DEMO S4 Other company'})
        stranger = self.env['hr.employee'].create({'name': 'DEMO S4 Stranger', 'company_id': other.id})
        mine = self.review.with_context(allowed_company_ids=[self.company.id])
        export = mine.export_view(START, END, {'company': [other.id]})
        names, book = _book(export)
        self.assertNotIn('DEMO S4 Stranger', [v for v, _f in book[names[0]].values()])
        self.assertTrue(stranger)

    # ------------------------------------------------------------ Excel
    def test_excel_follows_the_screen(self):
        export = self.review.export_view(START, END, self.filters, view={
            'show': ['normal', 'night'], 'clock': True, 'style': 'decimal'})
        self.assertTrue(export['filename'].endswith('.xlsx'))
        names, book = _book(export)
        self.assertEqual(names, ['Hours by day', 'Period totals'])
        day = book['Hours by day']
        heads = [day['%s5' % col][0] for col in 'ABCDEFGHI' if '%s5' % col in day]
        self.assertEqual(heads, ['Person', 'Employee code', 'Department', 'Date', 'Clock in', 'Clock out',
                                 'Normal hours', 'Night hours', 'Status'])
        rows = {day['A%d' % r][0]: r for r in range(6, 30) if 'A%d' % r in day}
        r = rows['DEMO S4 Night']
        self.assertEqual(day['D%d' % r], (float((date(2026, 11, 3) - date(1899, 12, 30)).days), 'ddd d mmm yyyy'))
        self.assertAlmostEqual(day['E%d' % r][0], 22 / 24)
        self.assertEqual(day['E%d' % r][1], 'hh:mm AM/PM')
        self.assertAlmostEqual(day['F%d' % r][0], 6 / 24)
        self.assertEqual(day['F%d' % r][1], 'hh:mm AM/PM "+1"')
        r = rows['DEMO S4 Day']
        self.assertIn('By hand', day['I%d' % r][0])
        self.assertIn('DEMO S4 Annual', [day['I%d' % rows['DEMO S4 Leave']][0]])
        self.assertIsNone(day['G%d' % rows['DEMO S4 Leave']][0])
        totals = book['Period totals']
        self.assertEqual([totals['%s5' % c][0] for c in 'ABCDEF'],
                         ['Person', 'Employee code', 'Department', 'Normal hours', 'Night hours', 'To fix'])
        last = max(int(k[1:]) for k in totals if k.startswith('A') and k[1:].isdigit())
        self.assertEqual(totals['A%d' % last][0], 'Everyone')
        data = self.review.get_period(START, END, self.filters)
        self.assertAlmostEqual(totals['D%d' % last][0], data['totals']['normal'])

    def test_excel_overall_and_hm_style(self):
        export = self.review.export_view(START, END, self.filters, view={
            'show': ['overall'], 'clock': False, 'style': 'hm'})
        names, book = _book(export)
        day = book['Hours by day']
        heads = [day['%s5' % c][0] for c in 'ABCDEFGHIJKLM' if '%s5' % c in day]
        # Overall: all six kinds of hours; clock times only when switched on
        self.assertEqual(heads[4:], ['Normal hours', 'Overtime worked',
                                     'Overtime approved', 'Over the limit (estimate)',
                                     'Bonus hours approved', 'Night hours', 'Status'])
        rows = {day['A%d' % r][0]: r for r in range(6, 30) if 'A%d' % r in day}
        value, fmt = day['E%d' % rows['DEMO S4 Day']]
        # 9 h exactly reads "9 h", as on the screen (fix round 1, C8)
        self.assertEqual(fmt, '[h] "h"')
        # 9 h exactly, as a fraction of a day, in whole minutes
        self.assertAlmostEqual(value * 24 * 60, 540, places=6)
        self.assertIn('Hours as 8 h 30 min', day['A3'][0])
        # a period total like 27.51 h is 27 h 31 min on screen: Excel must not
        # show a minute less (whole minutes, rounded like the screen)
        totals = book['Period totals']
        for ref, (v, f) in totals.items():
            if f and f.startswith('[') and isinstance(v, float):
                self.assertAlmostEqual(v * 24 * 60, round(v * 24 * 60), places=6, msg=ref)

    def test_excel_empty_period(self):
        export = self.review.export_view('2028-02-01', '2028-02-29', self.filters)
        names, book = _book(export)
        self.assertEqual(book['Hours by day']['A6'][0], 'Nothing to show for this period.')

    def test_full_report_unchanged(self):
        export = self.review.export_period(START, END, self.filters)
        names, _book_ = _book(export)
        self.assertEqual(names, ['Overview', 'Exceptions', 'Daily detail', 'Employee summary',
                                 'Departments', 'Daily Regular', 'Daily Overtime', 'Holiday detail',
                                 'Definitions'])
