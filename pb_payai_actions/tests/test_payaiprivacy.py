# -*- coding: utf-8 -*-
"""PAYAIPRIVACY — PayAI's request log.

The table holds, for every request, the card the person was shown and the
details PayAI understood. A payroll manager used to read all of it for their
companies straight from the table; they now read their own rows there, and
other people's only as the Audit console shows them (what was asked, the
request, how it ended) — for the companies ticked in the top bar.
"""
from odoo.exceptions import AccessError
from odoo.service.model import get_public_method
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.pb_payroll_ai_insights.tests.common import payai_group_ids


@tagged('post_install', '-at_install', 'payaiprivacy')
class TestPayaiPrivacyRequests(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.co_a = env['res.company'].create({'name': 'Privacy Alpha'})
        cls.co_b = env['res.company'].create({'name': 'Privacy Beta'})
        env.user.write({'company_ids': [(4, cls.co_a.id), (4, cls.co_b.id)]})
        staff = [env.ref('base.group_user').id] + payai_group_ids(env)
        payroll = [env.ref('om_hr_payroll.group_hr_payroll_manager').id]
        Users = env['res.users'].with_context(no_reset_password=True)

        def user(login, groups, companies):
            return Users.create({
                'name': 'Privacy %s' % login, 'login': 'privacy.%s@test.invalid' % login,
                'company_id': companies[0].id, 'company_ids': [(6, 0, companies.ids)],
                'group_ids': [(6, 0, groups)]})

        cls.ann = user('req.ann', staff, cls.co_a)
        cls.manager_a = user('req.manager', staff + payroll, cls.co_a)
        cls.manager_ab = user('req.manager.ab', staff + payroll, cls.co_a | cls.co_b)
        Task = env['payai.task']
        common = {'action_key': 'update_pay_data', 'tier': 'prepare', 'state': 'planned',
                  'params_json': '{"vals": {"nonce": "one-time-secret"}}',
                  'plan_json': '{"kind": "plan", "rows": [{"old": "1,000", "new": "9,999"}]}'}
        cls.task_a = Task.create(dict(common, user_id=cls.ann.id, company_id=cls.co_a.id,
                                      action_title='Change a pay value (Alpha)'))
        cls.task_b = Task.create(dict(common, user_id=cls.ann.id, company_id=cls.co_b.id,
                                      action_title='Change a pay value (Beta)'))
        cls.own = Task.create(dict(common, user_id=cls.manager_a.id, company_id=cls.co_a.id,
                                   action_title='My own request'))

    def _as(self, model, user, companies=None):
        return self.env[model].with_user(user).with_context(
            allowed_company_ids=(companies or user.company_ids).ids)

    def test_01_the_table_shows_a_manager_their_own_requests_only(self):
        Task = self._as('payai.task', self.manager_a)
        self.assertEqual(Task.search([('id', 'in', (self.task_a | self.task_b | self.own).ids)]),
                         self.own)
        for task in (self.task_a, self.task_b):
            with self.assertRaises(AccessError):
                Task.browse(task.id).read(['params_json', 'plan_json', 'utterance'])
        # the person who asked still reads their own
        mine = self._as('payai.task', self.ann).browse(self.task_a.id)
        self.assertEqual(mine.action_title, 'Change a pay value (Alpha)')
        # and nobody writes a row from a browser
        with self.assertRaises(AccessError):
            mine.write({'state': 'done'})

    def test_02_the_audit_console_lists_the_readers_companies_only(self):
        if 'pb.audit.console' not in self.env:
            self.skipTest('the Audit console is not installed on this database')
        keys = lambda rows: {r['key'] for r in rows}            # noqa: E731
        a, b = 'payai-%s' % self.task_a.id, 'payai-%s' % self.task_b.id
        alpha = self._as('pb.audit.console', self.manager_a)._fetch_payai({}, 200)
        self.assertIn(a, keys(alpha))
        self.assertNotIn(b, keys(alpha))
        # no figure, no card and no secret in what the console shows
        row = next(r for r in alpha if r['key'] == a)
        self.assertNotIn('9,999', '%s' % row)
        self.assertNotIn('one-time-secret', '%s' % row)
        both = self._as('pb.audit.console', self.manager_ab)._fetch_payai({}, 200)
        self.assertLessEqual({a, b}, keys(both))
        only_b = self._as('pb.audit.console', self.manager_ab, self.co_b)._fetch_payai({}, 200)
        self.assertIn(b, keys(only_b))
        self.assertNotIn(a, keys(only_b))

    def test_03_pay_scheme_look_ups_are_server_only(self):
        if 'hr.formula.config' not in self.env:
            self.skipTest('the formula module is not installed on this database')
        Config = self.env['hr.formula.config']
        for name in ('schemes_for_employee', 'schemes_for_employees', 'component_scope_for_employee',
                     'component_rule_codes'):
            if not hasattr(Config, name):
                continue
            with self.assertRaises(AccessError, msg=name):
                get_public_method(Config, name)

    # -------------------------------------------- 4. the command path's role
    def test_04_no_payai_role_no_commands(self):
        """The command path answers BEFORE the question path, so it asks for
        the PayAI role itself — as do go-ahead, progress, undo and cancel."""
        from odoo.addons.pb_payroll_ai_insights.tests.common import drop_staff_payai
        drop_staff_payai(self.env)
        plain = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Privacy req plain', 'login': 'privacy.req.plain@test.invalid',
            'company_id': self.co_a.id, 'company_ids': [(6, 0, self.co_a.ids)],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        self.assertFalse(plain.has_group('pb_payroll_ai_insights.group_payai_user'))
        self.co_a.payai_tier_look = True
        before = self.env['payai.task'].search_count([('user_id', '=', plain.id)])
        Engine = self._as('payroll.ai.engine', plain)
        for words in ('What can you do?', 'status of the June pay run'):
            with self.assertRaises(AccessError, msg=words):
                Engine.process_message(words)
        Conv = self._as('payroll.ai.conversation', plain)
        own = self.env['payai.task'].create({
            'user_id': plain.id, 'company_id': self.co_a.id, 'action_key': 'run_status',
            'tier': 'look', 'state': 'planned', 'action_title': 'Theirs'})
        for call in (lambda: Conv.rpc_confirm_task(own.id),
                     lambda: Conv.rpc_cancel_task(own.id),
                     lambda: Conv.rpc_task_undo(own.id),
                     lambda: Conv.rpc_task_progress(own.id, 1, 2)):
            with self.assertRaises(AccessError):
                call()
        self.assertEqual(self.env['payai.task'].search_count(
            [('user_id', '=', plain.id)]), before + 1)
        self.assertEqual(own.state, 'planned')

    # ------------------------------------------------- 5. pay runs by company
    def _run(self, company, name):
        emp = self.env['hr.employee'].create(
            {'name': 'Privacy runner %s' % name, 'company_id': company.id})
        run = self.env['hr.payslip.run'].create({
            'name': name, 'date_start': '2026-06-01', 'date_end': '2026-06-30'})
        self.env['hr.payslip'].create({
            'employee_id': emp.id, 'name': 'Slip %s' % name, 'company_id': company.id,
            'payslip_run_id': run.id, 'date_from': '2026-06-01', 'date_to': '2026-06-30'})
        return run

    def test_05_a_pay_run_of_another_company_is_never_offered(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from odoo.addons.pb_payai_actions.payai import resolve
        if 'pb.payruns' not in self.env:
            self.skipTest('the Runs board is not installed on this database')
        run_a, run_b = self._run(self.co_a, 'Privacy June A'), self._run(self.co_b, 'Privacy June B')
        both = run_a | run_b

        def seen(user, companies=None):
            env = self._as('hr.payslip.run', user, companies).env
            ctx = SimpleNamespace(env=env)
            return resolve._visible_runs(ctx, env['hr.payslip.run'].browse(both.ids))

        self.assertEqual(seen(self.manager_a), run_a)
        self.assertEqual(seen(self.manager_ab), both)
        self.assertEqual(seen(self.manager_ab, self.co_b), run_b)
        # a run of Alpha whose pay scheme belongs to Beta: the scheme is not
        # readable by Alpha's manager, and the run is still theirs — reading
        # it used to raise, and the raise used to show every run
        Run = self.env['hr.payslip.run']
        if 'pb_formula_config_id' in Run._fields:
            scheme = self.env['hr.formula.config'].search(
                [('company_id', '=', self.co_b.id)], limit=1)
            if not scheme:
                scheme = self.env['hr.formula.config'].create({
                    'name': 'Privacy Beta scheme', 'code': 'PRIVACYBETA',
                    'country_code': 'VN', 'company_id': self.co_b.id})
            run_a.pb_formula_config_id = scheme.id
            self.env.flush_all()
            self.env.invalidate_all()
            self.assertEqual(seen(self.manager_a), run_a)
            run_a.pb_formula_config_id = False
        # the run's own screen stays closed to a person of another company
        self.env.flush_all()
        self.env.invalidate_all()
        with self.assertRaises(AccessError):
            self._as('pb.payruns', self.manager_a).get_run_screen(run_b.id)
        # a role with hardly any payslip rights still sees the right runs,
        # and never a run that reaches into a company outside their list
        analytics = self.env.ref('pb_hr_payroll_base.group_payroll_analytics_user',
                                 raise_if_not_found=False)
        if analytics:
            reader = self.env['res.users'].with_context(no_reset_password=True).create({
                'name': 'Privacy analytics', 'login': 'privacy.req.analytics@test.invalid',
                'company_id': self.co_a.id, 'company_ids': [(6, 0, self.co_a.ids)],
                'group_ids': [(6, 0, [self.env.ref('base.group_user').id, analytics.id])]})
            if self.env['hr.payslip.run'].with_user(reader).has_access('read'):
                self.assertEqual(seen(reader), run_a)
        # a run whose payslips reach into a company the person has not ticked
        emp = self.env['hr.employee'].create(
            {'name': 'Privacy runner mixed', 'company_id': self.co_b.id})
        self.env['hr.payslip'].create({
            'employee_id': emp.id, 'name': 'Slip mixed', 'company_id': self.co_b.id,
            'payslip_run_id': run_a.id, 'date_from': '2026-06-01', 'date_to': '2026-06-30'})
        self.assertFalse(seen(self.manager_a))
        self.assertEqual(seen(self.manager_ab), both)
        if analytics and self.env['hr.payslip.run'].with_user(reader).has_access('read'):
            self.assertFalse(seen(reader))
        # when the company of a run cannot be worked out, no run is shown
        board = type(self.env['pb.payruns'])

        def boom(self, runs):
            raise AccessError('no')

        with patch.object(board, '_run_companies', boom):
            self.assertFalse(seen(self.manager_ab))
        # "Who sees what": held to Alpha with both companies ticked
        if 'pb.group.visibility' in self.env:
            self.env['pb.group.visibility'].set_for(self.manager_ab.id, 'company', self.co_a.id)
            self.env.invalidate_all()
            self.assertFalse(seen(self.manager_ab) & run_b)
            person = resolve.resolve_person(
                SimpleNamespace(env=self._as('hr.employee', self.manager_ab).env),
                'Privacy runner mixed')
            self.assertNotEqual(person.get('status'), 'resolved')

    # ---------------------------------- 6. a request is filed under its person
    def test_06_a_request_about_a_person_is_filed_under_their_company(self):
        from types import SimpleNamespace
        from odoo.addons.pb_payai_actions.payai import runner
        emp = self.env['hr.employee'].create(
            {'name': 'Privacy filed', 'company_id': self.co_b.id})
        task = self.env['payai.task'].create({
            'user_id': self.manager_ab.id, 'company_id': self.co_a.id,
            'action_key': 'update_pay_data', 'tier': 'prepare', 'state': 'planned',
            'action_title': 'Filed'})
        action = SimpleNamespace(slots=[SimpleNamespace(key='who', kind='person')])
        ctx = SimpleNamespace(env=self._as('hr.employee', self.manager_ab).env)
        runner._file_by_person(ctx, action, task, {'who': {'value': emp.id}})
        self.assertEqual(task.company_id, self.co_b)
