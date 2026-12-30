import json

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged

EMPTY = {'count': 0, 'action': False}


@tagged('post_install', '-at_install', 'chatlook')
class TestChartBar(TransactionCase):
    """CHATLOOK — the "See the N people" link under a clicked bar."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = company = cls.env.company
        cls.Department = Department = cls.env['hr.department']
        cls.Employee = cls.env['hr.employee']
        cls.parent = Department.create({'name': 'Chatlook Works', 'company_id': company.id})
        cls.line = Department.create({'name': 'Chatlook Line B', 'parent_id': cls.parent.id,
                                      'company_id': company.id})
        for name, dept, active in [('A', cls.line, True), ('B', cls.line, True),
                                   ('Gone', cls.line, False), ('Head', cls.parent, True),
                                   ('Loose', Department, True)]:
            cls.Employee.create({'name': 'Chatlook ' + name, 'company_id': company.id,
                                 'department_id': dept.id, 'active': active})
        cls.other = cls.env['res.company'].create({'name': 'Chatlook Other Co'})
        cls.far = Department.create({'name': 'Chatlook Far', 'company_id': cls.other.id})
        cls.Employee.create({'name': 'Chatlook Far one', 'company_id': cls.other.id,
                             'department_id': cls.far.id})
        cls.hr = new_test_user(
            cls.env, 'chatlook_hr',
            groups='hr.group_hr_user,pb_payroll_ai_insights.group_payai_user')

    def bar(self, user, kind, key):
        return self.env['payroll.ai.conversation'].with_user(user).rpc_chart_bar(kind, key)

    def people(self, user, got):
        return sorted(self.Employee.with_user(user).search(got['action']['domain']).mapped('name'))

    def test_counts_only_that_department(self):
        got = self.bar(self.hr, 'department', self.line.id)
        self.assertEqual(got['count'], 2)       # not the archived one, not the parent's
        self.assertEqual(got['action']['res_model'], 'hr.employee')
        self.assertEqual(self.people(self.hr, got), ['Chatlook A', 'Chatlook B'])

    def test_every_bar_of_the_answer_opens_its_own_count(self):
        """The link agrees with the chart it sits under, bar by bar."""
        data = self.env['payroll.data.query'].with_user(self.hr)._query_headcount_data('', {})
        self.assertEqual(data['drilldown_kind'], 'department')
        keys = data['drilldown_keys']
        self.assertEqual(keys[self.line.display_name], self.line.id)
        self.assertEqual(keys['Unassigned'], 0)
        for row in data['data']:
            if row['department'] in keys:
                got = self.bar(self.hr, 'department', keys[row['department']])
                self.assertEqual(got['count'], row['headcount'], row['department'])

    def test_no_department_bar(self):
        got = self.bar(self.hr, 'department', 0)
        self.assertIn('Chatlook Loose', self.people(self.hr, got))
        self.assertNotIn('Chatlook A', self.people(self.hr, got))

    def test_a_department_really_called_unassigned_is_not_the_empty_bar(self):
        real = self.Department.create({'name': 'Unassigned', 'company_id': self.company.id})
        self.Employee.create({'name': 'Chatlook Named', 'company_id': self.company.id,
                              'department_id': real.id})
        data = self.env['payroll.data.query'].with_user(self.hr)._query_headcount_data('', {})
        self.assertNotIn('Unassigned', data['drilldown_keys'])     # two bars, one name: no link
        self.assertEqual(self.people(self.hr, self.bar(self.hr, 'department', real.id)),
                         ['Chatlook Named'])

    def test_two_departments_with_one_name_stay_apart(self):
        twin = self.Department.create({'name': 'Chatlook Line B', 'parent_id': self.parent.id,
                                       'company_id': self.company.id})
        self.Employee.create({'name': 'Chatlook Twin', 'company_id': self.company.id,
                              'department_id': twin.id})
        data = self.env['payroll.data.query'].with_user(self.hr)._query_headcount_data('', {})
        self.assertNotIn(self.line.display_name, data['drilldown_keys'])
        self.assertEqual(self.bar(self.hr, 'department', self.line.id)['count'], 2)
        self.assertEqual(self.people(self.hr, self.bar(self.hr, 'department', twin.id)),
                         ['Chatlook Twin'])

    def test_archived_department_with_active_people(self):
        self.line.active = False
        self.assertEqual(self.bar(self.hr, 'department', self.line.id)['count'], 2)

    def test_other_company_answers_like_nothing_there(self):
        self.assertEqual(self.bar(self.hr, 'department', self.far.id), EMPTY)
        self.assertEqual(self.bar(self.hr, 'department', 2 ** 31 - 1), EMPTY)

    def test_division_limit_holds(self):
        if 'pb.group.visibility' not in self.env:
            self.skipTest('Who sees what is not installed.')
        # A division covers the departments linked to it and those under them,
        # so the limit is put on the lower one and the upper one is outside.
        division = self.env['pb.division'].create({'name': 'Chatlook division'})
        self.env['pb.division.link'].create({
            'division_id': division.id, 'department_id': self.line.id,
            'date_from': '2020-01-01'})
        self.env['pb.group.visibility'].set_for(self.hr.id, 'division', division.id)
        self.env.invalidate_all()
        self.assertEqual(self.bar(self.hr, 'department', self.parent.id), EMPTY)  # outside the limit
        self.assertEqual(self.bar(self.hr, 'department', 0), EMPTY)               # nobody can place them
        got = self.bar(self.hr, 'department', self.line.id)
        self.assertEqual(self.people(self.hr, got), ['Chatlook A', 'Chatlook B'])
        # the browser is handed the one department, not the limit's whole list
        about = [t for t in got['action']['domain']
                 if isinstance(t, (list, tuple)) and t[0] == 'department_id']
        self.assertEqual(about, [('department_id', '=', self.line.id)])

    def test_odd_input_gives_nothing(self):
        for kind, key in [('hr.employee', self.line.id), ('', self.line.id),
                          ('department', -1), ('department', None), ('department', True),
                          ('department', str(self.line.id)), ('department', [self.line.id]),
                          ('department', 1.0), ('department', 'x\x00'),
                          ('department', "1) or (1=1"), ('department', {'id': 1})]:
            self.assertEqual(self.bar(self.hr, kind, key), EMPTY, (kind, key))

    def test_no_payai_role_is_refused_outright(self):
        for login, groups in [('chatlook_portal', 'base.group_portal'),
                              ('chatlook_public', 'base.group_public')]:
            user = new_test_user(self.env, login, groups=groups)
            for key in (self.line.id, 0):
                with self.assertRaises(AccessError, msg=login):
                    self.bar(user, 'department', key)

    def test_someone_who_cannot_open_employee_records_gets_no_link(self):
        user = new_test_user(self.env, 'chatlook_plain', groups='base.group_user,pb_payroll_ai_insights.group_payai_user')
        if self.Employee.with_user(user).has_access('read'):
            self.skipTest('Ordinary users may read employee records here.')
        self.assertEqual(self.bar(user, 'department', self.line.id), EMPTY)
        self.assertEqual(self.bar(user, 'department', 0), EMPTY)

    def test_link_does_not_carry_the_whole_limit(self):
        got = self.bar(self.hr, 'department', self.line.id)
        fields_used = [t[0] for t in got['action']['domain'] if isinstance(t, (list, tuple))]
        self.assertEqual(fields_used.count('department_id'), 1)
        self.assertIn(('department_id', '=', self.line.id), got['action']['domain'])

    def test_too_large_a_number_gives_nothing(self):
        for key in (2 ** 31, 2 ** 63, 10 ** 30):
            self.assertEqual(self.bar(self.hr, 'department', key), EMPTY)

    def test_keys_never_reach_the_ai(self):
        """What is sent on carries the figures, never which record a bar is."""
        sent = []

        class Provider:
            def generate_chat(self, messages, **kw):
                sent.extend(messages)
                return json.dumps({'response': 'ok', 'chart': None})

            def _parse_json_response(self, raw):
                return json.loads(raw)

        engine = self.env['payroll.ai.engine'].with_user(self.hr)
        answer = engine._process_data_query(
            Provider(), 'headcount by department', [], {'user_id': self.hr.id})
        self.assertEqual(answer['drilldown_kind'], 'department')
        self.assertEqual(answer['drilldown_keys'][self.line.display_name], self.line.id)
        wire = json.dumps(sent)
        self.assertIn(self.line.display_name, wire)       # the figures did go
        self.assertNotIn('drilldown_keys', wire)
