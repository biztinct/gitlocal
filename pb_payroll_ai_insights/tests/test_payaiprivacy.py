# -*- coding: utf-8 -*-
"""PAYAIPRIVACY — what a person saves in PayAI is theirs, and a PayAI question
reaches only the companies the asker is working in.

Every case here is a door that was OPEN before 29 Dec 2026 (see
docs/handovers/payaiprivacy/). Each is tried the way a browser would try it:
as a real, non-administrator login, through the ORM or the public method.

Who holds PayAI is said by the fixture (tests/common.py), never inherited.
"""
from datetime import date
from unittest.mock import patch

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.service.model import get_public_method
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.om_hr_payroll.models import pay_bands

from ..headcount import asked_months
from ..pay_figures import _once, overtime_by_slip
from .common import drop_staff_payai, payai_group_ids

KEY_A = 'sk-test-payaiprivacy-alpha'
KEY_B = 'sk-test-payaiprivacy-beta'


@tagged('post_install', '-at_install', 'payaiprivacy')
class TestPayaiPrivacy(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.co_a = env['res.company'].create({'name': 'Privacy Alpha'})
        cls.co_b = env['res.company'].create({'name': 'Privacy Beta'})
        env.user.write({'company_ids': [(4, cls.co_a.id), (4, cls.co_b.id)]})
        staff = [env.ref('base.group_user').id]
        payai = payai_group_ids(env)
        payroll = [env.ref('om_hr_payroll.group_hr_payroll_manager').id,
                   env.ref('pb_hr_payroll_base.group_payroll_base_manager').id]
        Users = env['res.users'].with_context(no_reset_password=True)

        def user(login, groups, companies=None):
            companies = companies or cls.co_a
            return Users.create({
                'name': 'Privacy %s' % login, 'login': 'privacy.%s@test.invalid' % login,
                'company_id': companies[0].id,
                'company_ids': [(6, 0, companies.ids)],
                'group_ids': [(6, 0, groups)]})

        cls.ann = user('ann', staff + payai)
        cls.bob = user('bob', staff + payai)
        cls.boss = user('boss', staff + payai_group_ids(env, manager=True))
        cls.admin_a = user('admin', staff + [env.ref(
            'pb_payroll_ai_insights.group_payai_admin').id])
        cls.pay_a = user('pay.a', staff + payai + payroll)
        cls.pay_b = user('pay.b', staff + payai + payroll, cls.co_b)
        cls.pay_ab = user('pay.ab', staff + payai + payroll, cls.co_a | cls.co_b)
        cls.rule = env['hr.salary.rule'].search([], limit=1)
        cls.category = env['hr.salary.rule.category'].search([], limit=1)

    # ------------------------------------------------------------ helpers
    def _as(self, model, user, companies=None):
        companies = companies or user.company_ids
        return self.env[model].with_user(user).with_context(
            allowed_company_ids=companies.ids)

    def _chat(self, user, *lines):
        """`user`'s own conversation, with `lines` said in it."""
        conv = self._as('payroll.ai.conversation', user).get_or_create_session()
        for line in lines:
            conv.add_message('assistant', line)
        return conv

    def _refused(self, *calls):
        for call in calls:
            with self.assertRaises(AccessError):
                with self.env.cr.savepoint():
                    call()

    def _category(self, code):
        Category = self.env['hr.salary.rule.category']
        return Category.search([('code', '=', code)], limit=1) or Category.create(
            {'name': 'Privacy %s' % code, 'code': code})

    def _slip(self, company, month_first, amount=1000.0, extra=()):
        if not (self.rule and self.category):
            self.skipTest('no salary rule on this database to hang lines off')
        emp = self.env['hr.employee'].create(
            {'name': 'Privacy worker %s' % company.name, 'company_id': company.id})
        contract = self.env['hr.contract'].create({
            'name': 'Privacy contract %s' % company.name, 'employee_id': emp.id,
            'wage': amount, 'state': 'open', 'date_start': '2015-01-01',
            'company_id': company.id})
        slip = self.env['hr.payslip'].create({
            'employee_id': emp.id, 'name': 'Privacy slip %s' % company.name,
            'contract_id': contract.id, 'company_id': company.id,
            'date_from': month_first,
            'date_to': month_first + relativedelta(months=1, days=-1)})
        self.env['hr.payslip.line'].create({
            'slip_id': slip.id, 'name': 'Basic', 'code': 'PRVBASIC',
            'amount': amount, 'quantity': 1.0, 'rate': 100.0,
            'employee_id': emp.id, 'contract_id': contract.id,
            'category_id': self.category.id, 'salary_rule_id': self.rule.id})
        for code in extra:
            self.env['hr.payslip.line'].create({
                'slip_id': slip.id, 'name': 'Privacy %s' % code, 'code': 'PRV%s' % code,
                'amount': 55.0, 'quantity': 1.0, 'rate': 100.0,
                'employee_id': emp.id, 'contract_id': contract.id,
                'category_id': self._category(code).id,
                'salary_rule_id': self.rule.id})
        self.env.flush_all()
        self.env.cr.execute("UPDATE hr_payslip SET state = 'done' WHERE id = %s",
                            (slip.id,))
        self.env.invalidate_all()
        return slip

    # ------------------------------------------------- 1. saved chat messages
    def test_01_a_saved_message_is_read_by_its_owner_only(self):
        conv = self._chat(self.ann, 'Your net pay for June was 1,234.')
        message = conv.sudo().message_ids
        self.assertEqual(len(message), 1)
        # the owner still has all of it
        mine = self._as('payroll.ai.message', self.ann).browse(message.id)
        self.assertEqual(mine.content, 'Your net pay for June was 1,234.')
        mine.write({'intent': 'payroll_data'})
        for other in (self.bob, self.boss, self.pay_a, self.admin_a):
            Message = self._as('payroll.ai.message', other)
            self.assertFalse(Message.search([('id', '=', message.id)]), other.login)
            self.assertFalse(Message.search(
                [('conversation_id.user_id', '=', self.ann.id)]), other.login)
            theirs = Message.browse(message.id)
            self._refused(
                lambda: theirs.read(['content']),
                lambda: theirs.write({'content': 'changed'}),
                lambda: theirs.unlink(),
                lambda: Message.create({'conversation_id': conv.id, 'role': 'assistant',
                                        'content': 'planted'}),
                lambda: self._as('payroll.ai.conversation', other)
                .browse(conv.id).add_message('assistant', 'planted'))
        self.assertEqual(conv.sudo().message_ids.mapped('content'),
                         ['Your net pay for June was 1,234.'])

    def test_02_a_chat_belongs_to_one_person(self):
        conv = self._chat(self.ann, 'hello')
        for other in (self.bob, self.boss):
            Conv = self._as('payroll.ai.conversation', other)
            self.assertFalse(Conv.search([('id', '=', conv.id)]), other.login)
            self._refused(
                lambda: Conv.browse(conv.id).read(['name', 'redaction_map']),
                lambda: Conv.browse(conv.id).write({'name': 'x'}),
                lambda: Conv.browse(conv.id).unlink(),
                lambda: Conv.browse(conv.id).get_history(),
                lambda: Conv.browse(conv.id).action_clear(),
                lambda: Conv.create({'name': 'planted', 'user_id': self.ann.id}))
            # naming somebody else gets the caller's OWN conversation
            got = Conv.get_or_create_session(self.ann.id)
            self.assertEqual(got.user_id, other)
            self.assertNotEqual(got, conv)
        # nor can the owner hand a chat (and the answers in it) to a colleague
        own = self._as('payroll.ai.conversation', self.ann).browse(conv.id)
        self._refused(lambda: own.write({'user_id': self.bob.id}))
        second = self._as('payroll.ai.conversation', self.ann).create({'name': 'second'})
        message = self._as('payroll.ai.message', self.ann).browse(
            conv.sudo().message_ids.ids)
        self._refused(lambda: message.write({'conversation_id': second.id}))
        self.assertEqual(conv.sudo().user_id, self.ann)

    def test_03_the_browser_doors_serve_the_callers_own_chat(self):
        conv = self._chat(self.ann, 'Ann only')
        engine = type(self.env['payroll.ai.engine'])
        def fresh():
            # a browser call starts with nothing in memory: without this the
            # owner of Ann's chat is already known and no rule is ever asked
            self.env.flush_all()
            self.env.invalidate_all()

        for other in (self.bob, self.boss):
            Conv = self._as('payroll.ai.conversation', other)
            fresh()
            history = Conv.rpc_get_history(conv.id)
            self.assertNotEqual(history['session_id'], conv.id)
            self.assertNotIn('Ann only', [m['content'] for m in history['messages']])
            fresh()
            self.assertTrue(Conv.rpc_clear_history(conv.id))
            self.assertEqual(conv.sudo().message_ids.mapped('content'), ['Ann only'])
            fresh()
            with patch.object(engine, 'process_message', autospec=True,
                              return_value={'response': 'ok', 'intent': 'general'}):
                sent = Conv.rpc_send_message('hello', session_id=conv.id)
            self.assertNotEqual(sent['session_id'], conv.id)
            self.assertEqual(conv.sudo().message_ids.mapped('content'), ['Ann only'])
            # the name table of Ann's chat is never loaded for somebody else
            fresh()
            self.assertFalse(self._as('payroll.ai.engine', other)._conversation(
                {'conversation_id': conv.id}))
            fresh()
            with self.assertRaises(AccessError):
                Conv._own_session(conv.id)
        fresh()
        self.assertEqual(self._as('payroll.ai.engine', self.ann)._conversation(
            {'conversation_id': conv.id}), conv)

    def test_04_server_only_methods_cannot_be_called_from_a_browser(self):
        for model, name in (
                ('payroll.ai.conversation', 'add_message'),
                ('payroll.ai.conversation', 'load_redaction_map'),
                ('payroll.ai.conversation', 'store_redaction_map'),
                ('payroll.ai.dashboard', 'add_widget_from_chat'),
                ('payroll.ai.config', 'get_provider_config_dict'),
                ('payroll.ai.config', 'get_provider'),
                ('payroll.ai.pulse', 'run_anomaly_detection')):
            with self.assertRaises(AccessError, msg='%s.%s' % (model, name)):
                get_public_method(self.env[model], name)
        # the doors the screens DO use stay open
        for model, name in (
                ('payroll.ai.conversation', 'rpc_send_message'),
                ('payroll.ai.conversation', 'rpc_get_history'),
                ('payroll.ai.dashboard', 'rpc_add_widget'),
                ('payroll.ai.pulse', 'rpc_acknowledge_alert')):
            self.assertTrue(get_public_method(self.env[model], name))

    # ------------------------------------------------------ 2. pinned charts
    def test_05_a_pinned_chart_and_its_dashboard_belong_to_one_person(self):
        chart = {'type': 'bar', 'data': {'labels': ['Sales'], 'datasets': [{'data': [9]}]}}
        pinned = self._as('payroll.ai.dashboard', self.ann).rpc_add_widget(chart, 'Pay by team')
        widget = self.env['payroll.ai.dashboard.widget'].browse(pinned['widget_id'])
        dash = widget.dashboard_id
        dash.write({'is_shared': True})      # even a "shared" one is not readable
        for other in (self.bob, self.boss):
            Widget = self._as('payroll.ai.dashboard.widget', other)
            Dash = self._as('payroll.ai.dashboard', other)
            self.assertFalse(Widget.search([('id', '=', widget.id)]), other.login)
            self.assertFalse(Dash.search([('id', '=', dash.id)]), other.login)
            self._refused(
                lambda: Widget.browse(widget.id).read(['name', 'chart_config']),
                lambda: Widget.browse(widget.id).write({'name': 'x'}),
                lambda: Widget.browse(widget.id).unlink(),
                lambda: Widget.create({'dashboard_id': dash.id, 'name': 'planted'}),
                lambda: Dash.browse(dash.id).write({'name': 'x'}),
                # a dashboard made in Ann's name would collect her next pin
                lambda: Dash.create({'name': 'planted', 'user_id': self.ann.id,
                                     'is_shared': True, 'sequence': 0}))
            Dash.rpc_remove_widget(widget.id)
            self.assertTrue(widget.exists())
            # their own dashboard works, and cannot be handed to Ann
            own = Dash.get_or_create_dashboard()
            self.assertEqual(own.user_id, other)
            self._refused(lambda: own.write({'user_id': self.ann.id}))
        mine = self._as('payroll.ai.dashboard', self.ann).rpc_get_dashboard()
        self.assertEqual([w['name'] for w in mine['widgets']], ['Pay by team'])
        self.assertEqual(mine['dashboard_id'], dash.id)

    # ------------------------------------------------------ 3. payroll alerts
    def _alert(self, company):
        return self.env['payroll.ai.pulse'].create({
            'name': 'Payroll cost up 40%', 'severity': 'critical', 'category': 'cost',
            'summary': 'Retail +40%', 'state': 'new', 'company_id': company.id,
            'dedupe_key': '%s:cost:none' % company.id, 'direction': 'up',
            'deviation_pct': 40.0, 'metric_value': 1400.0, 'baseline_value': 1000.0,
            'details': '{"joined": [{"name": "A Person"}]}'})

    def test_06_payroll_alerts_are_for_payroll_roles_only(self):
        alert = self._alert(self.co_a)
        # staff, a PayAI Manager and a PayAI Administrator hold no payroll role
        for other in (self.ann, self.boss, self.admin_a):
            Pulse = self._as('payroll.ai.pulse', other)
            self.assertEqual(Pulse.rpc_get_active_alerts(), [], other.login)
            self.assertEqual(Pulse.home_alerts(), [], other.login)
            self._refused(
                lambda: Pulse.search([]),
                lambda: Pulse.browse(alert.id).read(['name', 'details']),
                lambda: Pulse.browse(alert.id).write({'summary': 'x', 'company_id': False}),
                lambda: Pulse.rpc_resolve_alert(alert.id),
                lambda: Pulse.rpc_acknowledge_alert(alert.id),
                lambda: Pulse.browse(alert.id).action_resolve())
        self.assertEqual(alert.state, 'new')
        # the other company's payroll manager: the role, but not this company
        Other = self._as('payroll.ai.pulse', self.pay_b)
        self.assertEqual(Other.rpc_get_active_alerts(), [])
        self.assertEqual(Other.home_alerts(), [])
        self._refused(lambda: Other.rpc_resolve_alert(alert.id))
        self.assertEqual(alert.state, 'new')
        # this company's payroll manager reads it and can put it away ...
        Pulse = self._as('payroll.ai.pulse', self.pay_a)
        self.assertEqual([a['id'] for a in Pulse.rpc_get_active_alerts()], [alert.id])
        self.assertEqual([a['id'] for a in Pulse.home_alerts()], [alert.id])
        # ... through the buttons, never by editing the figures
        self._refused(lambda: Pulse.browse(alert.id).write({'metric_value': 1.0}),
                      lambda: Pulse.create({'name': 'made up', 'company_id': self.co_a.id}))
        Pulse.rpc_acknowledge_alert(alert.id)
        self.assertEqual(alert.state, 'acknowledged')
        self.assertEqual(alert.ack_severity, 'critical')
        Pulse.rpc_resolve_alert(alert.id)
        self.assertEqual(alert.state, 'resolved')

    def test_06b_an_alert_of_no_company_and_the_officer_role(self):
        mine, nobody = self._alert(self.co_a), self._alert(self.co_a)
        self.env.flush_all()
        self.env.cr.execute("UPDATE payroll_ai_pulse SET company_id = NULL WHERE id = %s",
                            (nobody.id,))
        self.env.invalidate_all()
        # a payroll OFFICER (no manager role) reads the company's alerts
        officer = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Privacy officer', 'login': 'privacy.officer@test.invalid',
            'company_id': self.co_a.id, 'company_ids': [(6, 0, self.co_a.ids)],
            'group_ids': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('pb_hr_payroll_base.group_payroll_base_officer').id,
            ] + payai_group_ids(self.env))]})
        for reader in (self.pay_a, officer):
            Pulse = self._as('payroll.ai.pulse', reader)
            self.assertEqual(Pulse.search([('id', 'in', (mine | nobody).ids)]), mine,
                             reader.login)
            self.assertEqual([a['id'] for a in Pulse.rpc_get_active_alerts()], [mine.id])
            self.assertEqual([a['id'] for a in Pulse.home_alerts()], [mine.id])
            self._refused(lambda: Pulse.browse(nobody.id).read(['name']),
                          lambda: Pulse.rpc_resolve_alert(nobody.id))

    def test_06c_alerts_follow_who_sees_what(self):
        if 'pb.group.visibility' not in self.env:
            self.skipTest('"Who sees what" is not installed on this database')
        a, b = self._alert(self.co_a), self._alert(self.co_b)
        Vis = self.env['pb.group.visibility']
        Pulse = self._as('payroll.ai.pulse', self.pay_ab)         # both companies ticked
        self.assertEqual(Pulse.search([('id', 'in', (a | b).ids)]), a | b)
        Vis.set_for(self.pay_ab.id, 'company', self.co_a.id)
        self.env.invalidate_all()
        self.assertTrue(Vis.with_user(self.pay_ab).scope_for()['restricted'])
        self.assertEqual(Pulse.search([('id', 'in', (a | b).ids)]), a)
        self.assertEqual([x['id'] for x in Pulse.rpc_get_active_alerts()], [a.id])
        self.assertEqual([x['id'] for x in Pulse.home_alerts()], [a.id])
        self._refused(lambda: Pulse.rpc_resolve_alert(b.id))
        # held to a division: an alert is a whole-company figure, so none
        division, _dept = self._division()
        Vis.set_for(self.pay_ab.id, 'division', division.id)
        self.env.invalidate_all()
        self.assertEqual(Vis.with_user(self.pay_ab).scope_for()['kind'], 'division')
        self.assertFalse(Pulse.search([('id', 'in', (a | b).ids)]))
        self.assertEqual(Pulse.rpc_get_active_alerts(), [])
        self.assertEqual(Pulse.home_alerts(), [])

    def _division(self):
        dept = self.env['hr.department'].create(
            {'name': 'Privacy Retail', 'company_id': self.co_a.id})
        division = self.env['pb.division'].create({'name': 'Privacy division'})
        self.env['pb.division.link'].create({
            'division_id': division.id, 'department_id': dept.id,
            'date_from': '2015-01-01'})
        return division, dept

    def test_07_each_companys_alert_summary_uses_its_own_connection(self):
        Config = self.env['payroll.ai.config']
        Config.search([]).write({'is_active': False})
        for company, key in ((self.co_a, KEY_A), (self.co_b, KEY_B)):
            Config.create({'provider_type': 'openai', 'purpose': 'insights',
                           'api_key': key, 'is_active': True, 'company_id': company.id})
        # the alerts already on this database are not part of the test
        self.env['payroll.ai.pulse'].search(
            [('state', '=', 'new'), ('summary', '=', False)]).write({'state': 'resolved'})
        # Gamma has a PayAI connection of its own and switched it OFF — its
        # document reader being on does not change that answer
        co_c = self.env['res.company'].create({'name': 'Privacy Gamma'})
        Config.create({'provider_type': 'openai', 'purpose': 'insights',
                       'api_key': 'sk-test-payaiprivacy-gamma', 'is_active': False,
                       'company_id': co_c.id})
        Config.create({'provider_type': 'openai', 'purpose': 'doc_ocr',
                       'api_key': 'sk-test-payaiprivacy-gamma-ocr', 'is_active': True,
                       'company_id': co_c.id})
        # Delta only has the starter row nobody ever set up (no key): that is
        # not "switched off", so it uses the shared connection as its chat does
        co_d = self.env['res.company'].create({'name': 'Privacy Delta'})
        Config.create({'provider_type': 'openai', 'purpose': 'insights',
                       'api_key': False, 'is_active': False, 'company_id': co_d.id})
        a, b, c, d = (self._alert(co) for co in (self.co_a, self.co_b, co_c, co_d))
        (a | b | c | d).write({'summary': False})
        used = []

        class Provider:
            def __init__(self, key):
                self.key = key

            def generate_text(self, prompt, **kwargs):
                used.append(self.key)
                return 'summary by %s' % self.key

        def fake(self):
            return Provider(self.get_provider_config_dict()['api_key'])

        with patch.object(type(Config), 'get_provider', fake):
            self.env['payroll.ai.pulse'].with_company(self.co_a)._generate_ai_summaries()
        self.assertEqual(a.summary, 'summary by %s' % KEY_A)
        self.assertEqual(b.summary, 'summary by %s' % KEY_B)
        # nothing of Gamma went out, on anybody's account
        self.assertFalse(c.summary)
        self.assertNotIn('sk-test-payaiprivacy-gamma-ocr', used)
        # Delta's went out on the shared connection (an open owner decision)
        self.assertTrue(d.summary)
        self.assertEqual(len(used), 3)
        self.assertLessEqual(set(used), {KEY_A, KEY_B})

    # ---------------------------------------------------- 4. the AI connection
    def test_08_the_provider_key_is_for_the_payai_administrator(self):
        Config = self.env['payroll.ai.config']
        Config.search([]).write({'is_active': False})
        cfg_a = Config.create({'provider_type': 'openai', 'purpose': 'insights',
                               'api_key': KEY_A, 'is_active': True,
                               'company_id': self.co_a.id})
        cfg_b = Config.create({'provider_type': 'openai', 'purpose': 'insights',
                               'api_key': KEY_B, 'is_active': True,
                               'company_id': self.co_b.id})
        # a PayAI Manager reads the connection, never the key
        Boss = self._as('payroll.ai.config', self.boss)
        self.assertEqual(Boss.search([]), cfg_a)
        self.assertNotIn('api_key', Boss.browse(cfg_a.id).read()[0])
        self.assertNotIn('api_key', Boss.fields_get())
        self._refused(
            lambda: Boss.browse(cfg_a.id).read(['api_key']),
            lambda: Boss.search([('api_key', 'like', 'sk-')]),
            lambda: Boss.browse(cfg_a.id).api_key,
            lambda: Boss.browse(cfg_b.id).read(['model_name']))
        # staff read nothing of it
        self._refused(lambda: self._as('payroll.ai.config', self.ann).search([]))
        # the administrator of company Alpha: Alpha's key, and nothing of Beta
        Admin = self._as('payroll.ai.config', self.admin_a)
        self.assertEqual(Admin.search([]), cfg_a)
        self.assertEqual(Admin.browse(cfg_a.id).api_key, KEY_A)
        self._refused(lambda: Admin.browse(cfg_b.id).read(['api_key']),
                      lambda: Admin.browse(cfg_b.id).write({'is_active': False}))
        for call in (lambda: Admin.settings_change_connection('insights', cfg_b.id, False),
                     lambda: Admin.settings_test_connection('insights', cfg_b.id)):
            with self.assertRaises(UserError):
                call()
        self.assertTrue(cfg_b.is_active)
        self.assertTrue(Admin.settings_change_connection('insights', cfg_a.id, True))
        # a connection cannot be saved in Alpha and then moved into Beta
        mine = Admin.create({'provider_type': 'anthropic', 'purpose': 'insights',
                             'api_key': 'x', 'base_url': 'https://elsewhere.invalid/v1',
                             'is_active': False})
        self.assertEqual(mine.company_id, self.co_a)
        self._refused(lambda: mine.write({'company_id': self.co_b.id}),
                      lambda: Admin.create({'provider_type': 'anthropic',
                                            'purpose': 'insights', 'api_key': 'x',
                                            'company_id': self.co_b.id}))
        self.assertEqual(mine.company_id, self.co_a)
        # the list still names Beta's connection, without buttons for it
        rows = {r['id']: r for r in Admin.settings_provider_panel('insights')['rows']}
        self.assertTrue(rows[cfg_a.id]['manageable'])
        self.assertFalse(rows[cfg_b.id]['manageable'])
        self.assertNotIn(KEY_B, '%s' % rows)
        # and PayAI itself still gets the key, on the server, for anybody's question
        mine = self._as('payroll.ai.config', self.ann).get_active_config()
        self.assertEqual(mine, cfg_a)
        self.assertEqual(mine.get_provider_config_dict()['api_key'], KEY_A)

    def test_09_helper_tables_take_no_rows_from_a_browser(self):
        for model in ('payroll.ai.engine', 'payroll.data.query', 'payroll.chart.schema'):
            self._refused(lambda: self._as(model, self.ann).create({}))

    def test_10_voice_consent_stays_with_the_person_who_gave_it(self):
        Consent = self.env['payroll.ai.consent']
        self._as('payroll.ai.consent', self.ann).set_voice(False)
        self._as('payroll.ai.consent', self.bob).set_voice(True)
        bobs = Consent.sudo().search([('user_id', '=', self.bob.id)])
        self._refused(
            lambda: bobs.with_user(self.bob).write({'user_id': self.ann.id}),
            lambda: self._as('payroll.ai.consent', self.bob).create(
                {'user_id': self.ann.id, 'voice': 'granted'}))
        self.assertEqual(self._as('payroll.ai.consent', self.ann).voice_state(), 'declined')

    def test_10b_a_generated_report_is_read_by_the_person_who_made_it(self):
        Report = self._as('payroll.ai.report.wizard', self.pay_a)
        report = Report.create({'name': 'Board pack'})
        report.write({'report_json': '{"sections": [{"data": [{"wage": 9999}]}]}'})
        pdf = self.env['ir.attachment'].create({
            'name': 'report.pdf', 'type': 'binary', 'datas': 'JVBERi0=',
            'res_model': report._name, 'res_id': report.id})
        self.assertTrue(report.get_report_data())
        self.assertTrue(self.env['ir.attachment'].with_user(self.pay_a).browse(pdf.id).datas)
        for other in (self.ann, self.boss, self.pay_ab):
            Other = self._as('payroll.ai.report.wizard', other)
            self.assertFalse(Other.search([('id', '=', report.id)]), other.login)
            self._refused(
                lambda: Other.browse(report.id).read(['report_json']),
                lambda: Other.browse(report.id).get_report_data(),
                lambda: Other.browse(report.id).write({'name': 'x'}),
                lambda: self.env['ir.attachment'].with_user(other).browse(pdf.id).datas)

    def test_10c_a_report_says_why_alerts_are_left_out(self):
        self._alert(self.co_a)
        off = {'include_salary': False, 'include_headcount': False,
               'include_cost_trend': False, 'include_forecast': False,
               'include_attendance': False, 'include_leaves': False,
               'include_ai_narratives': False, 'include_anomalies': True}
        staff = self._as('payroll.ai.report.wizard', self.ann).create(off)
        sections = staff._build_report_sections({})
        self.assertEqual(len(sections), 1)
        self.assertTrue(sections[0]['access_refused'])
        self.assertFalse(sections[0]['data'])
        self.assertTrue(sections[0]['narrative'])
        payroll = self._as('payroll.ai.report.wizard', self.pay_a).create(off)
        sections = payroll._build_report_sections({})
        self.assertEqual(len(sections), 1)
        self.assertFalse(sections[0].get('access_refused'))
        self.assertTrue(sections[0]['data'])

    # ------------------------------------------------ 5. PayAI is a role
    def test_11_no_payai_role_no_assistant(self):
        payai = drop_staff_payai(self.env)
        plain = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Privacy plain', 'login': 'privacy.plain@test.invalid',
            'company_id': self.co_a.id, 'company_ids': [(6, 0, self.co_a.ids)],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        self.assertFalse(plain.has_group('pb_payroll_ai_insights.group_payai_user'))
        self.assertTrue(payai)
        with self.assertRaises(AccessError):
            self._as('payroll.ai.engine', plain).process_message('total payroll cost')
        # no microphone, and no recording sent on the company's account
        Conv = self._as('payroll.ai.conversation', plain)
        self.env['ir.config_parameter'].sudo().set_param('payai.voice_enabled', 'True')
        status = Conv.rpc_voice_status()
        self.assertFalse(status['available'])
        self.assertFalse(status['ask'])
        self.assertFalse(status['switch_on'])
        self.assertTrue(self._as('payroll.ai.conversation', self.ann)
                        .rpc_voice_status()['switch_on'])
        with self.assertRaises(AccessError):
            Conv.rpc_transcribe_voice('AAAA', 'en', 'audio/webm')

    def test_11b_a_provider_fault_never_reaches_the_chat_or_a_report(self):
        marker = 'org-SECRET quota sk-live-123'
        engine_cls = type(self.env['payroll.ai.engine'])

        class Broken:
            def generate_chat(self, messages, **kw):
                raise RuntimeError(marker)

            def generate_text(self, prompt, **kw):
                raise RuntimeError(marker)

        class Prose(Broken):
            def generate_chat(self, messages, **kw):
                return 'Payroll cost is steady.'

            def _parse_json_response(self, raw):
                raise ValueError('not JSON')

        query = type(self.env['payroll.data.query'])
        answer = {'data': [{'month': 'Jan', 'cost': 1}], 'query_type': 'payroll_cost'}
        Engine = self._as('payroll.ai.engine', self.pay_a)
        with patch.object(query, 'query_for_message',
                          lambda self_, message, context=None: dict(answer)), \
                patch.object(engine_cls, '_classify_intent',
                             lambda self_, provider, message: 'payroll_data'):
            with patch.object(engine_cls, '_get_provider', lambda self_: Broken()):
                out = Engine.process_message('total payroll cost')
            self.assertEqual(out.get('intent'), 'error')
            self.assertNotIn('SECRET', '%s' % out)
            self.assertNotIn('sk-live', '%s' % out)
            # the model answered in plain words instead of the expected shape:
            # the words are still shown
            with patch.object(engine_cls, '_get_provider', lambda self_: Prose()):
                out = Engine.process_message('total payroll cost')
            self.assertIn('Payroll cost is steady.', out['response'])
        # a report: the section and the summary say a plain sentence
        report = self._as('payroll.ai.report.wizard', self.pay_a).create({})
        sections = [{'title': 'Cost', 'data': [{'month': 'Jan', 'cost': 1}],
                     'query_type': 'payroll_cost', 'narrative': ''}]
        with patch.object(type(report), '_narrative_provider', lambda self_: Broken()):
            report._generate_section_narratives(sections, {})
            summary = report._generate_executive_summary(sections, {})
        self.assertNotIn('SECRET', '%s %s' % (sections, summary))
        self.assertTrue(sections[0]['narrative'])

    def test_11c_old_alerts_are_filed_or_closed_by_the_upgrade(self):
        from pathlib import Path
        import runpy
        migrate = runpy.run_path(str(Path(__file__).parents[1] /
                                     'migrations/19.0.3.19.0/post-migrate.py'))['migrate']
        old = self._alert(self.co_a) | self._alert(self.co_a)
        self.env.flush_all()
        self.env.cr.execute("UPDATE payroll_ai_pulse SET company_id = NULL WHERE id IN %s",
                            (tuple(old.ids),))
        self.env.invalidate_all()
        # several companies on this database (the fixture made two): closed
        migrate(self.env.cr, '19.0.3.18.1')
        migrate(self.env.cr, '19.0.3.18.1')          # twice is the same as once
        self.env.invalidate_all()
        self.assertEqual(set(old.mapped('state')), {'resolved'})
        self.assertFalse(old.mapped('company_id'))
        # exactly one active company: filed under it, still open
        self.env.cr.execute("UPDATE payroll_ai_pulse SET state = 'new' WHERE id IN %s",
                            (tuple(old.ids),))
        self.env.cr.execute("UPDATE res_company SET active = (id = %s)", (self.co_a.id,))
        migrate(self.env.cr, '19.0.3.18.1')
        self.env.invalidate_all()
        self.assertEqual(old.mapped('company_id'), self.co_a)
        self.assertEqual(set(old.mapped('state')), {'new'})

    # --------------------------------------- 6. a question stays in its company
    def test_12b_payslip_line_questions_stay_in_the_company(self):
        """The two questions on payslip LINES (overtime, deductions), each with
        a line they really match in both companies: Alpha's is in the answer,
        Beta's is not. A check that passes on an empty result proves nothing."""
        this_month = fields.Date.today().replace(day=1)
        self._slip(self.co_a, this_month, 500.0, extra=('ALW', 'OT', 'DED'))
        self._slip(self.co_b, this_month, 900.0, extra=('OT', 'OT', 'DED', 'DED'))
        Query = self._as('payroll.data.query', self.pay_a)
        answer = Query._query_overtime_data('overtime', {})
        self.assertEqual((answer['total_overtime'], answer['total_employees_with_overtime']), (55.0, 1))
        self.assertEqual(Query._query_deduction_data('deductions', {})['total_deductions'], 55.0)
        beta = self._as('payroll.data.query', self.pay_ab, self.co_b)
        self.assertEqual(beta._query_overtime_data('overtime', {})['total_overtime'], 110.0)
        self.assertEqual(beta._query_deduction_data('deductions', {})['total_deductions'], 110.0)

    def test_12c_how_many_people_received_overtime(self):
        """The owner's question. It used to answer with the whole workforce, and
        the amount beside it added every allowance."""
        this_month = fields.Date.today().replace(day=1)
        last_month = this_month - relativedelta(months=1)
        self._slip(self.co_a, last_month, 500.0, extra=('ALW', 'OT'))
        self._slip(self.co_a, last_month, 500.0, extra=('ALW', 'OTHER'))
        self._slip(self.co_a, this_month, 500.0, extra=('OT', 'OT'))
        taken_back = self._slip(self.co_a, last_month, 500.0, extra=('OT',))
        line = taken_back.line_ids.filtered(lambda l: l.code == 'PRVOT')
        self.env['hr.payslip.line'].create({
            'slip_id': taken_back.id, 'name': 'Correction', 'code': 'PRVOT', 'amount': -55.0, 'quantity': 1.0,
            'rate': 100.0, 'employee_id': line.employee_id.id, 'contract_id': line.contract_id.id,
            'category_id': line.category_id.id, 'salary_rule_id': line.salary_rule_id.id})
        self.env.flush_all()
        Query = self._as('payroll.data.query', self.pay_a)
        for text in ('How many employees received overtime last month?',
                     'number of employees with overtime on their payslip last month'):
            answer = Query.query_for_message(text)
            self.assertEqual(answer['query_type'], 'overtime_by_department', text)
            self.assertEqual(answer['period'], last_month.strftime('%b %Y'))
            self.assertEqual(answer['total_employees_with_overtime'], 1)
            self.assertEqual(answer['total_overtime'], 55.0)
            self.assertEqual(sum(r['employees_with_overtime'] for r in answer['data']), 1)
        self.assertEqual(Query.query_for_message('overtime this month')['total_overtime'], 110.0)
        empty = Query.query_for_message('overtime in January 2001')
        self.assertEqual((empty['data'], empty['total_employees_with_overtime']), ([], 0))
        self.assertIn('no finished payslips', empty['note'])
        self.assertEqual(empty['latest_month_with_overtime'], this_month.strftime('%b %Y'))
        answer = Query.query_for_message('how many employees did not receive overtime last month')
        self.assertEqual((answer['employees_on_finished_payslips'], answer['employees_without_overtime']), (3, 2))
        sales = self.env['hr.department'].create({'name': 'Overtime Sales', 'company_id': self.co_a.id})
        self.assertEqual(Query.query_for_message('overtime last month', {'department_id': sales.id})['data'], [])
        self.assertEqual(Query.query_for_message('salary by department excluding overtime')['query_type'],
                         'salary_by_department')
        # Counting everybody is still the headcount.
        self.assertEqual(Query.query_for_message('how many employees do we have')['query_type'],
                         'headcount_by_department')

    def test_12d_working_figures_and_parts_are_not_paid_twice(self):
        Line = self.env['hr.payslip.line']
        if not {'pay_role', 'component_detail'} <= set(Line._fields):
            self.skipTest('payslip lines carry no pay role here')
        month = fields.Date.today().replace(day=1)
        slips = [self._slip(self.co_a, month, 500.0, extra=('OT', 'OT')) for _n in range(4)]
        lines = [slip.line_ids.filtered(lambda l: l.code == 'PRVOT') for slip in slips]
        lines[0].write({'pay_role': 'earning', 'component_detail': True})     # two parts of gross pay
        lines[1].write({'pay_role': 'info', 'component_detail': True})        # shown on an advance
        lines[2].write({'pay_role': 'earning'})
        lines[2][0].component_detail = True                                   # inside the other one
        lines[3].write({'pay_role': 'deduction'})
        self.env.flush_all()
        found = overtime_by_slip(Line, [('slip_id', 'in', [s.id for s in slips])])
        self.assertEqual({s.id: v for s, v in found.items()}, {slips[0].id: 110.0, slips[2].id: 55.0})

    def test_12d2_a_total_and_its_parts(self):
        """(amount, part of another total, called a total)"""
        for lines, paid in (
                ([(30, True, False), (12, False, False)], 42),           # two items, one inside gross
                ([(30, True, False), (12, True, False)], 42),
                ([(42, False, False), (30, True, False), (12, True, False)], 42),
                ([(90, True, False), (60, True, False), (30, True, False)], 180),
                ([(30, True, True), (12, True, True), (30, True, False), (12, True, False)], 42),
                ([(42, True, True), (30, True, True), (12, True, True)], 42),
                ([(42, True, True), (30, True, False), (10, True, False)], 42),
                ([(30, False, False), (30, True, False)], 30),
                ([(30, True, False), (30, True, False)], 60)):
            self.assertEqual(_once(lines), paid, lines)

    def test_12d3_overtime_codes(self):
        Line = self.env['hr.payslip.line']
        month = fields.Date.today().replace(day=1)
        slip = self._slip(self.co_a, month, 500.0, extra=('ALW',))
        line = slip.line_ids.filtered(lambda l: l.code == 'PRVALW')
        for code, paid in (('OTHOL', True), ('OT150', True), ('VNOVERTIME', True), ('VNOTPAY', True), ('OTTAX', False), ('OTHERALW', False),
                           ('OTHOURSAMT', True), ('OTHOURS', False),
                           ('OTHRS150', False), ('OTWEHRS', False), ('OT15HOURS', False), ('OTH', False), ('TOTALALW', False)):
            line.code = code
            self.env.flush_all()
            self.assertEqual(bool(overtime_by_slip(Line, [('slip_id', '=', slip.id)])), paid, code)

    def test_12d4_the_months_a_question_names(self):
        day = date(2027, 1, 2)
        for text, first, last in (
                ('overtime last month', (2026, 12, 1), (2026, 12, 31)),
                ('overtime from June to August 2026', (2026, 6, 1), (2026, 8, 31)),
                ('overtime from november 2026 to january', (2026, 11, 1), (2027, 1, 31)),
                ('overtime november to january', (2026, 11, 1), (2027, 1, 31)),
                ('overtime for June, July and August 2026', (2026, 6, 1), (2026, 8, 31)),
                ('overtime june-july 2026', (2026, 6, 1), (2026, 7, 31)),
                ('overtime last june', (2026, 6, 1), (2026, 6, 30)),
                ('overtime last january', (2026, 1, 1), (2026, 1, 31)),
                ('overtime in january', (2027, 1, 1), (2027, 1, 31)),
                ('may I see overtime', (2026, 10, 1), (2027, 1, 31)),
                ('overtime in february 2024', (2024, 2, 1), (2024, 2, 29))):
            self.assertEqual(asked_months(text, day)[:2], (date(*first), date(*last)), text)

    def test_12d5_two_currencies_are_never_added(self):
        month = fields.Date.today().replace(day=1)
        other = self.env['res.currency'].with_context(active_test=False).search(
            [('id', '!=', self.co_a.currency_id.id)], limit=1)
        other.active = True
        self.co_b.currency_id = other
        for company in (self.co_a, self.co_b):
            self._slip(company, month, 500.0, extra=('OT', 'DED'))
        Query = self._as('payroll.data.query', self.pay_ab)
        overtime, taken = Query._query_overtime_data('', {}), Query._query_deduction_data('', {})
        self.assertEqual((overtime['total_overtime'], taken['total_deductions']), (None, None))
        self.assertEqual([r['overtime_cost'] for r in overtime['data']], [55.0, 55.0])
        self.assertEqual([r['amount'] for r in taken['data']], [55.0, 55.0])
        self.assertEqual(overtime['total_employees_with_overtime'], 2)
        self.assertIsNone(Query._query_general_summary({})['data']['total_monthly_wage'])
        self.assertEqual(len({r['currency_name'] for r in Query._query_forecast_data('', {})['data']}), 2)

    def test_12d6_a_refund_is_taken_off_the_deductions(self):
        Line = self.env['hr.payslip.line']
        if 'pay_role' not in Line._fields:
            self.skipTest('payslip lines carry no pay role here')
        month = fields.Date.today().replace(day=1)
        slip = self._slip(self.co_a, month, 500.0, extra=('DED', 'DED', 'GROSS', 'NET'))
        by = {}
        for line in slip.line_ids:
            by.setdefault(line.code, []).append(line)
        for (line, amount, role) in ((by['PRVBASIC'][0], 0, 'info'), (by['PRVGROSS'][0], 1000, 'earning'),
                                     (by['PRVDED'][0], 100, 'deduction'), (by['PRVDED'][1], -20, 'deduction'),
                                     (by['PRVNET'][0], 920, 'net')):
            line.write({'amount': amount, 'pay_role': role})
        self.env.flush_all()
        own = slip.line_ids.pb_pay_totals()['deductions']
        got = self._as('payroll.data.query', self.pay_a)._query_deduction_data('', {})
        self.assertEqual(got['total_deductions'], own)
        self.assertEqual(own, 80.0)

    def test_12e_quick_answers_are_the_payslips_own_totals(self):
        """Cost, forecast, periods and deductions, against one payslip at a time."""
        first = fields.Date.today().replace(day=1)
        slips = self.env['hr.payslip']
        for back, extra in ((1, ('ALW', 'DED')), (1, ('OT', 'GROSS', 'NET')), (2, ('DED', 'DED')), (0, ('DED', 'COMP'))):
            slips |= self._slip(self.co_a, first - relativedelta(months=back), 700.0, extra=extra)
        one = {slip: slip.line_ids.pb_pay_totals() for slip in slips}
        Query = self._as('payroll.data.query', self.pay_a)
        # On the class that owns the rule: one put on top would be another rule.
        with patch.object(pay_bands.HrPayslipLine, 'pb_counts_in_totals', side_effect=AssertionError('read one by one')):
            cost = Query._query_payroll_cost_data('payroll cost', {})
            forecast = Query._query_forecast_data('forecast', {})
        for month in {s.date_from for s in slips}:
            mine = [s for s in slips if s.date_from == month]
            label = month.strftime('%b %Y')
            row, = [r for r in cost['data'] if r['month'] == label]
            self.assertAlmostEqual(row['gross_cost'], sum(one[s]['gross'] for s in mine), 2)
            self.assertAlmostEqual(row['net_cost'], sum(one[s]['net'] for s in mine), 2)
            self.assertEqual(row['payslip_count'], len(mine))
            row, = [r for r in forecast['data'] if r['label'] == label]
            self.assertAlmostEqual(row['total_cost'], sum(one[s]['gross'] + one[s]['employer_cost'] for s in mine), 2)
            self.assertEqual(row['employee_count'], len(mine))
        current = [s for s in slips if s.date_from == first]
        self.assertAlmostEqual(Query._query_deduction_data('deductions', {})['total_deductions'],
                               sum(one[s]['deductions'] for s in current), 2)
        periods = Query._query_payroll_periods('', {})
        self.assertEqual((periods['total_payslips'], periods['total_done'], periods['total_months']), (4, 4, 3))

    def _months(self):
        first = fields.Date.today().replace(day=1)
        return first - relativedelta(months=2), first - relativedelta(months=1)

    def test_12_payslip_questions_reach_the_askers_companies_only(self):
        month_b, month_a = self._months()
        slip_a = self._slip(self.co_a, month_a, 1000.0)
        slip_b = self._slip(self.co_b, month_b, 7000.0)
        label_a, label_b = month_a.strftime('%b %Y'), month_b.strftime('%b %Y')

        # Alpha's payroll manager: Beta's payslip is in no answer

        Query = self._as('payroll.data.query', self.pay_a)
        periods = Query._query_payroll_periods('which months have payslips', {})
        self.assertFalse(periods.get('access_refused'), periods)
        self.assertEqual([d['month'] for d in periods['data']], [label_a])
        self.assertEqual(periods['total_payslips'], 1)

        seen = {}
        Payslip = type(self.env['hr.payslip'])
        real_slips = Payslip.search

        def slips(records, domain, *args, **kwargs):
            found = real_slips(records, domain, *args, **kwargs)
            if records._name == 'hr.payslip':
                seen.setdefault('slips', records.browse())
                seen['slips'] |= found
            return found

        with patch.object(Payslip, 'search', slips):
            for name in ('_query_forecast_data', '_query_payroll_cost_data',
                         '_query_payroll_periods', '_query_trend_data'):
                getattr(Query, name)('payroll cost', {})
            self.assertEqual(sum(r['payslip_count'] for r in Query._query_payroll_cost_data('cost', {})['data']), 1)
        self.assertIn(slip_a, seen['slips'].sudo())
        self.assertEqual(seen['slips'].sudo().mapped('company_id'), self.co_a)

        # the same person's own record rule does NOT stop them (which is why
        # every search says the company itself) ...
        self.assertTrue(self._as('hr.payslip', self.pay_a).search([('id', '=', slip_b.id)]))
        # ... and somebody working in both companies still gets both
        both = self._as('payroll.data.query', self.pay_ab)._query_payroll_periods('', {})
        self.assertEqual([d['month'] for d in both['data']], [label_b, label_a])
        # with only Beta ticked in the top bar, only Beta
        beta = self._as('payroll.data.query', self.pay_ab, self.co_b)._query_payroll_periods('', {})
        self.assertEqual([d['month'] for d in beta['data']], [label_b])

    def test_13_who_sees_what_is_honoured_by_payai(self):
        if 'pb.group.visibility' not in self.env:
            self.skipTest('"Who sees what" is not installed on this database')
        month_b, month_a = self._months()
        self._slip(self.co_a, month_a)
        self._slip(self.co_b, month_b)
        label_a = month_a.strftime('%b %Y')
        Vis = self.env['pb.group.visibility']
        Vis.set_for(self.pay_ab.id, 'company', self.co_a.id)
        self.env.invalidate_all()
        self.assertTrue(Vis.with_user(self.pay_ab).scope_for()['restricted'],
                        'the limit did not take')
        Query = self._as('payroll.data.query', self.pay_ab)       # both companies ticked
        self.assertEqual(Query._reach('company_id'), [('company_id', 'in', [self.co_a.id])])
        periods = Query._query_payroll_periods('', {})
        self.assertEqual([d['month'] for d in periods['data']], [label_a])
        people = Query._query_headcount_data('headcount', {})
        self.assertEqual(sum(d['headcount'] for d in people['data']), 1)

    def test_13b_a_division_limit_holds_payai_to_its_departments(self):
        if 'pb.group.visibility' not in self.env:
            self.skipTest('"Who sees what" is not installed on this database')
        _month_b, month_a = self._months()
        inside = self._slip(self.co_a, month_a, 1000.0)
        outside = self._slip(self.co_a, month_a, 3000.0)
        division, dept = self._division()
        inside.employee_id.write({'department_id': dept.id})
        Vis = self.env['pb.group.visibility']
        Vis.set_for(self.pay_ab.id, 'division', division.id)
        self.env.invalidate_all()
        scope = Vis.with_user(self.pay_ab).scope_for()
        self.assertEqual((scope['restricted'], scope['kind']), (True, 'division'))
        Query = self._as('payroll.data.query', self.pay_ab)
        # with a department to hold it against: that department's rows
        self.assertEqual(
            Query._reach('company_id', 'employee_id.department_id'),
            [('company_id', 'in', [self.co_a.id]),
             ('employee_id.department_id', 'in', scope['department_ids'])])
        slips = self._as('hr.payslip', self.pay_ab).search(
            [('id', 'in', (inside | outside).ids)]
            + Query._reach('company_id', 'employee_id.department_id',
                           'employee_id.company_id'))
        self.assertEqual(slips, inside)
        # with nothing to hold it against: nothing at all
        self.assertEqual(Query._reach('company_id'), [('company_id', 'in', [])])
        periods = Query._query_payroll_periods('', {})
        self.assertEqual(periods['total_payslips'], 1)
        people = Query._query_headcount_data('headcount', {})
        self.assertEqual(sum(d['headcount'] for d in people['data']), 1)

    def test_13c_the_wage_beside_a_person_is_from_their_own_company(self):
        emp = self.env['hr.employee'].create(
            {'name': 'Privacy Twocontracts', 'company_id': self.co_a.id})
        Contract = self.env['hr.contract']
        fields_ok = {'name', 'employee_id', 'wage', 'state', 'date_start', 'company_id'}
        if not fields_ok <= set(Contract._fields):
            self.skipTest('contracts are shaped differently on this database')
        try:
            with self.env.cr.savepoint():
                Contract.create({'name': 'Beta side', 'employee_id': emp.id, 'wage': 99999.0,
                                 'state': 'open', 'date_start': '2015-01-01',
                                 'company_id': self.co_b.id})
                Contract.create({'name': 'Alpha side', 'employee_id': emp.id, 'wage': 1234.0,
                                 'state': 'open', 'date_start': '2016-01-01',
                                 'company_id': self.co_a.id})
        except Exception:                                   # noqa: BLE001
            self.skipTest('this database allows one open contract per person')
        seen = []
        real = type(Contract).search

        def spy(records, domain, *args, **kwargs):
            found = real(records, domain, *args, **kwargs)
            if records._name == 'hr.contract' and ('employee_id', '=', emp.id) in domain:
                seen.append(found.sudo())
            return found

        with patch.object(type(Contract), 'search', spy):
            self._as('payroll.data.query', self.pay_ab)._query_individual_data(
                'what does Privacy Twocontracts earn', {})
        if not seen:
            self.skipTest('the individual answer did not reach this person')
        self.assertEqual({c.company_id for c in seen}, {self.co_a})

    def test_14_a_payslip_of_no_company_counts_for_its_own_people_only(self):
        _month_b, month_a = self._months()
        slip = self._slip(self.co_b, month_a, 4000.0)
        self.env.flush_all()
        self.env.cr.execute("UPDATE hr_payslip SET company_id = NULL WHERE id = %s",
                            (slip.id,))
        self.env.invalidate_all()
        alpha = self._as('payroll.data.query', self.pay_a)._query_payroll_periods('', {})
        self.assertFalse(alpha.get('data'))
        beta = self._as('payroll.data.query', self.pay_b)._query_payroll_periods('', {})
        self.assertEqual(beta['total_payslips'], 1)
