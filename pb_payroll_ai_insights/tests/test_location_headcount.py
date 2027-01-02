from odoo.tests import TransactionCase, tagged

from unittest.mock import patch

from ..headcount import headcount_grouping, is_headcount_question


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
        self.assertEqual(headcount_grouping(self.prompt), 'location')
        for prompt in [self.prompt + ' last year', self.prompt + ' for Sales',
                       'create employees by work location', 'employees by department last year',
                       'pie chart of employees by department', 'salary by work location']:
            self.assertFalse(headcount_grouping(prompt))

    def test_department_count_needs_no_ai_and_no_pay(self):
        """The owner's own words, which took two minutes: they fell through to
        the department summary, which reads every salary first."""
        for prompt in ('create a chart of count of employees by department',
                       'Show me a bar chart of the number of employees by department.',
                       'headcount per department'):
            self.assertEqual(headcount_grouping(prompt), 'department', prompt)
        for prompt in ('pie chart of count of employees by department', 'pie chart of staff count by department',
                       'how many people are in each department'):
            self.assertTrue(is_headcount_question(prompt), prompt)
        # A condition makes it another question: today's whole workforce is no answer to it.
        for prompt in ('count of employees who did not get overtime last month',
                       'count of employees by department last year', "number of staff that haven't been paid",
                       'how many staff worked extra hours?', 'count of employees with insurance',
                       'count of people by department for Sales'):
            self.assertFalse(is_headcount_question(prompt), prompt)
        company = self.env.company
        parts = self.env['hr.department'].create([
            {'name': 'Count test A', 'company_id': company.id}, {'name': 'Count test B', 'company_id': company.id}])
        self.env['hr.employee'].create([
            {'name': 'Count %s' % n, 'company_id': company.id, 'department_id': parts[n == 0].id} for n in range(3)])
        Engine, Query = self.registry['payroll.ai.engine'], self.registry['payroll.data.query']
        with patch.object(Engine, '_get_provider', side_effect=AssertionError('AI asked')), \
                patch.object(Query, '_query_salary_data', side_effect=AssertionError('pay read')):
            reply = self.env['payroll.ai.engine'].process_message(
                'create a chart of count of employees by department')
            with self.assertRaises(AssertionError):      # the guard itself works
                self.env['payroll.data.query']._query_salary_data('', {})
            counted = self.env['payroll.data.query'].query_for_message(
                'pie chart of count of employees by department', {})
        data = reply['chart']['data']
        shown = dict(zip(data['labels'], data['datasets'][0]['data']))
        self.assertEqual((shown['Count test A'], shown['Count test B']), (2, 1))
        self.assertEqual(reply['drilldown_kind'], 'department')
        self.assertEqual(reply['drilldown_keys']['Count test A'], parts[0].id)
        self.assertEqual(counted['query_type'], 'headcount_by_department')

    def test_pay_schemes_for_many_match_one_by_one(self):
        Config = self.env.get('hr.formula.config')
        if Config is None:
            self.skipTest('no formula engine here')
        people = self.env['hr.employee'].search([], limit=300)
        many = Config.schemes_for_employees(people)
        for person in people:
            self.assertEqual(many.get(person.id, Config.browse()).ids,
                             Config.schemes_for_employee(person).ids)

    def test_a_person_without_payai_is_not_sent_to_the_count(self):
        """The direct count is PayAI's: without its role the router says so.

        Every internal user may hold the role (the group is implied on some
        sites), so the test takes the answer of `has_group` away instead.
        """
        text = 'show me headcount by department'
        Users = type(self.env.user)
        real = Users.has_group

        def route(allowed):
            def has_group(user, group):
                if group == 'pb_payroll_ai_insights.group_payai_user':
                    return allowed
                return real(user, group)
            with patch.object(Users, 'has_group', has_group):
                return self.env['learn.helper'].route(text, 'payruns', 'en', None)

        self.assertNotEqual(route(False)['route'], 'payai')
        got = route(True)
        self.assertEqual((got['route'], got['why'], got.get('ask_only')), ('payai', 'data', True))

    def test_one_bad_scheme_lookup_costs_one_person(self):
        Config = self.env.get('hr.formula.config')
        if Config is None:
            self.skipTest('no pay schemes here')
        people = self.env['hr.employee'].create([{'name': 'Lookup %s' % n} for n in range(3)])
        scheme = Config.search([], limit=1)

        def one(_model, employee, *args, **kw):
            if employee == people[1]:
                raise ValueError('bad record')
            return scheme
        with patch.object(type(Config), 'schemes_for_employees', side_effect=ValueError('bad record')), \
                patch.object(type(Config), 'schemes_for_employee', one):
            found = self.env['payroll.data.query']._sc_schemes_for(people)
        self.assertEqual(set(found), {people[0].id, people[2].id} if scheme else set())
