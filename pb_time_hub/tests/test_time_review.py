import base64
import io
import zipfile
from datetime import date, datetime

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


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
            summary = z.read('xl/worksheets/sheet1.xml').decode()
            self.assertEqual(summary.count('<row '), 103)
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
