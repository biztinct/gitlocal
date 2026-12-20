# -*- coding: utf-8 -*-
"""PAYAI P0 — three small rails in the assistant.

1. Pulse alerts are read with the reader's rights, not the detector's sudo.
2. The Anthropic provider keeps every system turn (product prompt + screen note).
3. The chat never picks a document-OCR engine as its configuration.
"""
from odoo.tests.common import TransactionCase, tagged

from odoo.addons.pb_payroll_ai_insights.tests.common import payai_group_ids


class _FakeMessages:
    def __init__(self, sink):
        self.sink = sink

    def create(self, **kw):
        self.sink.append(kw)

        class _Block:
            type = 'text'
            text = '{"response": "ok"}'

        class _Resp:
            content = [_Block()]
        return _Resp()


class _FakeClient:
    def __init__(self, sink):
        self.messages = _FakeMessages(sink)


@tagged('post_install', '-at_install')
class TestP0Gates(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        # Both hold PayAI (a role since 2026-10-20): what differs between them
        # is the payslip right the pulse test is about.
        payai = payai_group_ids(cls.env)
        cls.plain = Users.create({
            'name': 'P0 plain user', 'login': 'p0.plain@test.invalid',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id] + payai)]})
        cls.manager = Users.create({
            'name': 'P0 payroll manager', 'login': 'p0.manager@test.invalid',
            'group_ids': [(6, 0, [
                cls.env.ref('base.group_user').id,
                cls.env.ref('om_hr_payroll.group_hr_payroll_manager').id] + payai)]})

    # ------------------------------------------------------------ 1. pulse
    def test_pulse_alerts_follow_the_readers_payslip_right(self):
        Pulse = self.env['payroll.ai.pulse']
        Pulse.create({'name': 'P0 probe alert', 'severity': 'critical',
                      'category': 'cost', 'summary': 'Retail +40%',
                      'state': 'new'})
        for user in (self.plain, self.manager):
            may_read = self.env['hr.payslip'].with_user(user).has_access('read')
            got = Pulse.with_user(user).rpc_get_active_alerts()
            if may_read:
                self.assertTrue(any(a['name'] == 'P0 probe alert' for a in got),
                                '%s may read payslips but saw no alert' % user.login)
            else:
                self.assertEqual(got, [], '%s may not read payslips but saw alerts'
                                 % user.login)
        # the manager is the positive branch; make sure it was exercised
        self.assertTrue(self.env['hr.payslip'].with_user(self.manager)
                        .has_access('read'))

    # -------------------------------------------------------- 2. anthropic
    def test_anthropic_keeps_every_system_turn(self):
        from odoo.addons.pb_payroll_ai_insights.ai_providers.anthropic_provider \
            import AnthropicProvider
        sink = []
        provider = AnthropicProvider({'api_key': 'x', 'model_name': 'm'})
        provider._client = _FakeClient(sink)
        provider.generate_chat([
            {'role': 'system', 'content': 'PRODUCT FACTS'},
            {'role': 'system', 'content': 'The user is on Pay › Runs'},
            {'role': 'user', 'content': 'hi'},
        ])
        self.assertEqual(len(sink), 1)
        self.assertIn('PRODUCT FACTS', sink[0]['system'])
        self.assertIn('Pay › Runs', sink[0]['system'])
        self.assertEqual([m['role'] for m in sink[0]['messages']], ['user'])

    # ----------------------------------------------------------- 3. config
    def test_chat_config_never_picks_the_ocr_engine(self):
        Cfg = self.env['payroll.ai.config']
        Cfg.search([]).write({'is_active': False})
        ocr = Cfg.create({'provider_type': 'tesseract',
                          'purpose': 'doc_ocr', 'is_active': True,
                          'company_id': self.env.company.id})
        self.assertNotEqual(Cfg.get_active_config(), ocr)
        chat = Cfg.create({'provider_type': 'openai',
                           'purpose': 'insights', 'is_active': True,
                           'api_key': 'k', 'company_id': self.env.company.id})
        self.assertEqual(Cfg.get_active_config(), chat)

    def test_provider_settings_keep_credentials_server_side(self):
        from odoo.exceptions import AccessError, UserError

        configs = self.env['payroll.ai.config'].with_user(self.env.ref('base.user_admin'))
        row = configs.create({'provider_type': 'openai', 'purpose': 'insights',
                              'api_key': 'test-value', 'is_active': False})
        saved = configs.settings_change_connection('insights', row.id, True)
        entry = next(item for item in saved if item['id'] == row.id)
        self.assertEqual(set(entry), {'id', 'name', 'company', 'model', 'enabled', 'ready'})
        self.assertTrue(entry['enabled'])
        with self.assertRaises(UserError):
            configs.settings_change_connection('doc_ocr', row.id, False)
        with self.assertRaises(AccessError):
            configs.with_user(self.env.ref('base.public_user')).settings_change_connection(
                'insights', row.id, False)
        configs.settings_change_connection('insights', row.id, False)
        self.assertFalse(row.is_active)
        self.assertEqual(row.api_key, 'test-value')

    def test_onboarding_model_edit_only_for_insights(self):
        from odoo.exceptions import UserError
        configs = self.env['payroll.ai.config'].with_user(self.env.ref('base.user_admin'))
        row = configs.create(dict(provider_type='openai', purpose='insights', api_key='example-only'))
        args = ['insights', row.id, row.write_date.isoformat(), 'openai', 'gpt-4o-mini', 60, 500, 0, '']
        configs.settings_save_provider(*args, 'gpt-5.4')
        panel = configs.settings_provider_panel('insights')
        self.assertEqual(next(r for r in panel['rows'] if r['id'] == row.id)['onboarding_model'], 'gpt-5.4')
        self.assertNotIn('example-only', str(panel))
        args[2] = row.write_date.isoformat()
        configs.settings_save_provider(*args)
        self.assertEqual(row.onboarding_model, 'gpt-5.4')
        args[2] = row.write_date.isoformat()
        for value in (False, 'bad model', 'x' * 201):
            with self.assertRaises(UserError):
                configs.settings_save_provider(*args, value)
        configs.settings_save_provider(*args, '')
        self.assertFalse(row.onboarding_model)
        self.assertEqual(row.api_key, 'example-only')
        with self.assertRaises(UserError):
            configs.settings_save_provider('doc_ocr', *args[1:], 'gpt-5.4')

    def test_completion_budget_for_onboarding(self):
        from unittest.mock import Mock
        from ..ai_providers.openai_provider import OpenAIProvider
        for model in ('gpt-5.4', 'gpt-5.4-mini', 'gpt-4o-mini'):
            provider = OpenAIProvider(dict(model_name=model))
            provider._client = Mock()
            create = provider._client.chat.completions.create
            create.return_value.choices = [Mock()]
            provider.generate_chat([], max_tokens=5000, temperature=0)
            options = create.call_args.kwargs
            self.assertEqual(options['model'], model)
            modern = model.startswith('gpt-5')
            self.assertEqual(options['max_completion_tokens' if modern else 'max_tokens'], 5000)
            self.assertEqual('temperature' in options, not modern)

    def test_provider_panel_setup_and_edit(self):
        from odoo.exceptions import AccessError, UserError

        configs = self.env['payroll.ai.config'].with_user(self.env.ref('base.user_admin'))
        configs.search([('purpose', '=', 'doc_ocr')]).unlink()
        panel = configs.settings_provider_panel('doc_ocr')
        self.assertIn('openai', panel['available'])
        args = ['doc_ocr', 0, '', 'openai', 'demo', 60, 500, 0]
        with self.assertRaises(AccessError):
            configs.with_user(self.env.ref('base.public_user')).settings_save_provider(*args)
        with self.assertRaises(UserError):
            configs.settings_save_provider(*args)
        row = configs.browse(configs.settings_save_provider(*args, 'example-only'))
        self.assertFalse(row.is_active)
        self.assertEqual(row.get_provider_config_dict()['temperature'], 0)
        panel = configs.settings_provider_panel('doc_ocr')
        self.assertNotIn('example-only', str(panel))
        self.assertNotIn('openai', panel['available'])
        with self.assertRaises(UserError):
            configs.settings_save_provider(*args, 'duplicate')
        args[1:3] = [row.id, panel['rows'][0]['revision']]
        for index, bad in [(0, 'insights'), (2, 'old'), (3, 'anthropic'), (4, '  '),
                           (5, -1), (6, 0), (6, 1.1), (7, 1.5)]:
            with self.assertRaises(UserError):
                configs.settings_save_provider(*(args[:index] + [bad] + args[index+1:]))
        args[4:] = ['updated', 90, 850, 0.3]
        configs.settings_save_provider(*args)
        self.assertEqual(row.api_key, 'example-only')
        self.assertEqual((row.model_name, row.timeout, row.max_tokens), ('updated', 90, 850))
        args[2] = row.write_date.isoformat()
        configs.settings_save_provider(*args, 'replacement')
        self.assertEqual(row.api_key, 'replacement')
        row.base_url = 'https://example.invalid'
        args[2] = row.write_date.isoformat()
        with self.assertRaises(UserError):
            configs.settings_save_provider(*args, 'do-not-send')
