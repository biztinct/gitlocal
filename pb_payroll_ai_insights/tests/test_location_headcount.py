from odoo.tests import TransactionCase, tagged

from ..headcount import is_location_headcount_request


@tagged('post_install', '-at_install')
class TestLocationHeadcount(TransactionCase):
    prompt = 'create a bar chart for me of number of employees by Work location'

    def test_location_counts_and_empty_selection(self):
        company = self.env.company
        department = self.env['hr.department'].create({'name': 'Chart test department'})
        location = self.env['hr.work.location'].create({
            'name': 'Chart test office', 'address_id': company.partner_id.id,
            'company_id': company.id,
        })
        context = {'department_id': department.id}
        engine = self.env['payroll.ai.engine']
        self.assertIsNone(engine.process_message(self.prompt, context=context)['chart'])
        for name, assigned, active in [('One', True, True), ('Two', True, True),
                                       ('Three', False, True), ('Archived', True, False)]:
            self.env['hr.employee'].create({
                'name': name, 'company_id': company.id, 'department_id': department.id,
                'address_id': company.partner_id.id, 'active': active,
                'work_location_id': location.id if assigned else False,
            })
        reply = engine.process_message(self.prompt, context=context)
        self.assertEqual(reply['intent'], 'payroll_data')
        self.assertEqual(reply['chart']['type'], 'bar')
        data = reply['chart']['data']
        self.assertEqual(data['labels'], [location.name, 'No work location assigned'])
        self.assertEqual(data['datasets'][0]['data'], [2, 1])

    def test_local_chart_preserves_qualifiers_for_the_normal_question_path(self):
        self.assertTrue(is_location_headcount_request(self.prompt))
        for prompt in [self.prompt + ' last year', self.prompt + ' for Sales',
                       'create employees by work location', 'salary by work location']:
            self.assertFalse(is_location_headcount_request(prompt))
