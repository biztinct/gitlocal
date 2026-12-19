import base64
import io
import zipfile
from unittest.mock import patch
from xml.etree import ElementTree as ET
from datetime import date, datetime

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged

from ..models.attendance_export import clock_columns


@tagged('post_install', '-at_install')
class TestTimeReview(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.review = cls.env['pb.time.review']
        cls.dept = cls.env['hr.department'].create({'name': 'Period review test', 'company_id': cls.env.company.id})
        cls.emp = cls.env['hr.employee'].create({'name': 'Review person', 'barcode': 'REVIEW001',
            'company_id': cls.env.company.id, 'department_id': cls.dept.id})
        cls.filters = {'department': [cls.dept.id]}
        cls.ceil = cls.env['pb.ot.ceiling'].create({'company_id': cls.env.company.id,
            'daily_cap': 4, 'monthly_cap': 6, 'annual_cap': 200})

    def ot(self, day, hours, kind='weekday'):
        return self.env['hr.overtime.request'].create({'employee_id': self.emp.id,
            'company_id': self.env.company.id, 'date': day, 'planned_hours': hours,
            'actual_hours': hours, 'reason': 'Period test', 'overtime_type': kind})

    def test_cumulative_preview_is_read_only(self):
        a = self.ot('2026-11-02', 5)
        b = self.ot('2026-11-03', 5)
        self.ot('2026-11-03', 3, 'night')
        before = (a.state, a.approved_hours, a.bonus_hours, b.write_date)
        data = self.review.get_period('2026-11-03', '2026-11-03', self.filters)
        self.assertEqual(data['totals']['excess'], 3)
        self.assertEqual(data['totals']['overtime'], 5)
        self.assertEqual(data['totals']['night'], 3)
        self.assertEqual(data['totals']['bonus'], 0)
        self.assertEqual(before, (a.state, a.approved_hours, a.bonus_hours, b.write_date))

    def test_export_all_pages_and_formula_safety(self):
        self.emp.name = '=SUM(1,2)'
        self.env['hr.employee'].create([{'name': 'Page %03d' % i,
            'company_id': self.env.company.id, 'department_id': self.dept.id} for i in range(101)])
        data = self.review.get_period('2026-11-01', '2026-11-30', self.filters)
        self.assertEqual(data['count'], 102)
        self.assertEqual(len(data['rows']), 100)
        export = self.review.export_period('2026-11-01', '2026-11-30', self.filters)
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(export['content']))) as z:
            names = [n.get('name') for n in ET.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet')]
            self.assertEqual(names, ['Overview', 'Exceptions', 'Daily detail', 'Employee summary',
                                     'Departments', 'Daily Regular', 'Daily Overtime', 'Holiday detail', 'Definitions'])
            summary = z.read('xl/worksheets/sheet4.xml').decode()
            self.assertEqual(summary.count('<row '), 106)
            self.assertNotIn('<f>', summary)
            self.assertIn('Definitions', z.read('xl/workbook.xml').decode())

    def test_bounds_and_company_security(self):
        with self.assertRaises(ValidationError):
            self.review.get_period('2026-01-01', '2026-03-01')
        other = self.env['res.company'].create({'name': 'Other review company'})
        person = self.env['hr.employee'].create({'name': 'Hidden person', 'company_id': other.id})
        result = self.review.with_context(allowed_company_ids=[self.env.company.id]).get_period(
            '2026-11-01', '2026-11-30', {'company': [other.id]})
        self.assertEqual(result['count'], 0)
        user = self.env['res.users'].create({'name': 'No attendance access', 'login': 'no-review-test',
            'company_id': self.env.company.id, 'company_ids': [(6, 0, [self.env.company.id])],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        with self.assertRaises(AccessError):
            self.review.with_user(user).get_period('2026-11-01', '2026-11-30')
        with self.assertRaises(AccessError):
            self.review.with_user(user).pbf_layout()

    def test_february_and_empty_period(self):
        result = self.review.get_period('2028-02-01', '2028-02-29', self.filters)
        self.assertEqual(len(result['calendar']), 29)
        self.assertEqual(result['totals']['normal'], 0)
        self.assertFalse(result['rows'][0]['days'])

    def test_daily_export_split_period_and_holiday_shading(self):
        self.ot('2026-11-02', 5)
        data = self.review._data('2026-11-01', '2026-11-03', self.filters)
        cell = data['rows'][0]['days']['2026-11-02']
        cell['requests'].append({'type': 'weekday', 'state': 'approved',
            'approved': 2, 'bonus': 1, 'hours': 3, 'excess': 0})
        cell['requests'].append({'type': 'night', 'state': 'draft',
            'approved': 0, 'bonus': 0, 'hours': 4, 'excess': 0})
        with patch.object(type(self.review), '_data', return_value=data), patch.object(
                type(self.review), '_export_holidays', return_value={self.emp.id: {date(2026, 11, 2): 'Test holiday'}}):
            export = self.review.export_period('2026-11-01', '2026-11-03', self.filters)
        ns = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(export['content']))) as z:
            strings = [''.join(n.itertext()) for n in ET.fromstring(z.read('xl/sharedStrings.xml'))]
            def cells(n):
                return {c.attrib['r']: c for c in ET.fromstring(z.read('xl/worksheets/sheet%d.xml' % n)).findall('.//m:c', ns)}
            def value(c):
                v = c.find('m:v', ns)
                if v is None: return None
                return strings[int(v.text)] if c.attrib.get('t') == 's' else float(v.text)
            for n in range(1, 10):
                self.assertEqual(value(cells(n)['A2']), 'Period: Sun 1 Nov 2026 to Tue 3 Nov 2026')
            regular, ot = cells(6), cells(7)
            self.assertEqual(value(ot['F5']), '02 Nov')
            self.assertEqual(value(ot['F6']), 'Mon')
            self.assertEqual(value(ot['F7']), 'Regular')
            self.assertEqual(value(ot['G7']), 'Bonus')
            self.assertAlmostEqual(value(ot['F8']) * 24, 6)  # pending within cap 4 + approved 2
            self.assertAlmostEqual(value(ot['G8']) * 24, 2)  # pending excess 1 + approved bonus 1
            self.assertAlmostEqual(value(ot['J8']) * 24, 6)
            self.assertAlmostEqual(value(ot['K8']) * 24, 2)
            self.assertIsNone(value(ot['D8']))  # Sunday has no record
            self.assertNotEqual(regular['D8'].attrib['s'], regular['E8'].attrib['s'])
            self.assertNotEqual(regular['E8'].attrib['s'], regular['F8'].attrib['s'])
            self.assertIn('Daily Regular', z.read('xl/workbook.xml').decode())
            self.assertIn('Daily Overtime', z.read('xl/workbook.xml').decode())

    def test_paid_holiday_estimate_and_incomplete_day(self):
        row = dict(code='A', name='Employee', department='', days={
            '2026-11-01': dict(holiday='Example', requests=[], holiday_off=True),
            '2026-11-02': dict(holiday='Example', requests=[])})
        result = self.review._holiday_detail([row])
        self.assertEqual(result[0][9], 1)
        self.assertIsNone(result[1][9])

    def test_probation_report_separates_dates_once(self):
        if 'pb.work.arrangement' not in self.env:
            self.skipTest('No work arrangements')
        self.env['pb.work.arrangement'].create({'employee_id': self.emp.id,
            'company_id': self.env.company.id, 'kind': 'probation', 'date_from': '2026-11-01',
            'date_to': '2026-11-02', 'reason': 'Test period'})
        self.ot('2026-11-02', 2)
        self.ot('2026-11-03', 3)
        rows = self.review._data('2026-11-01', '2026-11-03', self.filters)['rows']
        result = self.review._employment_rows(rows, date(2026, 11, 1), date(2026, 11, 3))
        self.assertEqual([(r['period'], r['totals']['overtime']) for r in result],
                         [('Probation', 2), ('Outside probation', 3)])

    def test_local_time_evidence(self):
        day = date(2026, 11, 1)
        cell = {'punches': [{'in': '2026-11-01 12:32:59+00:00', 'out': '2026-11-01 21:30:33+00:00'}],
                'issues': ['Check time'], 'prior_attendance': True}
        values = clock_columns(day, cell, [(19.5, 4.5, True, 'published')], 'Asia/Ho_Chi_Minh',
                               [datetime(2026, 11, 1, 19, 32)], [datetime(2026, 11, 2, 4, 30)])
        self.assertEqual([t.strftime('%I:%M %p') for t in (values[0], values[1], values[3], values[4])],
                         ['07:32 PM', '04:30 AM', '07:30 PM', '04:30 AM'])
        self.assertEqual(values[2], date(2026, 11, 2))
        self.assertEqual(values[5], values[2])
        self.assertEqual(values[7], 'Prior record')
        self.assertIn('04:30 AM (+1)', values[9])

    def test_unpaired_and_split_shifts(self):
        day = date(2026, 11, 1)
        blank = {'punches': [], 'issues': ['Check this day']}
        tap = datetime(2026, 11, 1, 7, 32)
        col = clock_columns(day, blank, [], 'UTC', [tap], [])
        self.assertEqual(col[:6], [None] * 6)
        self.assertEqual(col[9], '07:32 AM')
        shift = (7.5, 16.5, False, 'published')
        col = clock_columns(day, blank, [shift], 'UTC', [tap], [])
        self.assertEqual(col[0], tap.time())
        self.assertIsNone(col[1])
        self.assertEqual(col[7], 'For review')
        col = clock_columns(day, blank, [shift, (18, 22, False, 'published')], 'UTC', [tap], [])
        self.assertEqual(col[:6], [None] * 6)
        self.assertIn('06:00 PM', col[-1])

    def test_morning_evidence_is_not_a_previous_day_clock_in(self):
        day = date(2026, 11, 1)
        cell = {'punches': [], 'issues': ['Check time']}
        col = clock_columns(day, cell, [(7.5, 16.5, False, 'published')], 'UTC',
                            [], [datetime(2026, 11, 2, 7, 20), datetime(2026, 11, 2, 15, 55)])
        self.assertEqual(col[9], '07:20 AM (+1)')
        self.assertEqual(col[:3], [None, None, None])

    def test_empty_export_and_time_formats(self):
        export = self.review.export_period('2026-11-01', '2026-11-30', self.filters, search='DEMO-no-such-person')
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(export['content']))) as z:
            strings = z.read('xl/sharedStrings.xml').decode()
            self.assertIn('No entries', strings)
            for heading in ['Punch-in', 'Punch-out', 'Roster start', 'Roster end', 'Time zone']:
                self.assertIn(heading, strings)
            self.assertNotIn('Before', strings)
            self.assertNotIn('After', strings)
            self.assertNotIn('Review days', z.read('xl/workbook.xml').decode())
