from odoo.tests import tagged

from .common import MatrixCase
from ..models.setup_rails import definition_user_ids


@tagged('post_install', '-at_install')
class TestCountryApprover(MatrixCase):
    def test_employee_countries_and_otherwise(self):
        employees = self.env['hr.employee'].sudo().with_company(self.company)
        if 'payroll_country' not in employees._fields:
            self.skipTest('Employee country of work is unavailable')
        manager = employees.create({'name': 'Manager', 'user_id': self.hr.id,
                                    'company_id': self.company.id, 'payroll_country': 'IN'})
        employee = employees.create({'name': 'Applicant', 'user_id': self.asker.id,
                                     'parent_id': manager.id, 'company_id': self.company.id,
                                     'payroll_country': 'VN'})
        employees.create({'name': 'Former employee', 'active': False,
                          'company_id': self.company.id, 'payroll_country': 'SG'})
        countries = self.Matrix._work_countries(self.company)
        self.assertEqual({r['code'] for r in countries}, {'IN', 'VN'})
        step = {'who': {'mode': 'country', 'countries': {'VN': self.fin.id, 'IN': self.boss.id}}}
        self.assertEqual(definition_user_ids({'steps': [step]}), {self.fin.id, self.boss.id})
        for code, expected in [('VN', self.fin), ('IN', self.boss), ('SG', self.hr), ('', self.hr)]:
            facts = {'approval_work_country': {'value': code}, 'approval_country_employee': {'value': employee.id}}
            people, issue = self.engine._resolve_step_people(step, {'facts': facts}, self.company, None)
            self.assertFalse(issue)
            self.assertEqual([p['user_id'] for p in people], [expected.id])
        employee.parent_id = False
        self.assertTrue(self.engine._resolve_step_people(step, {'facts': facts}, self.company, None)[1])
