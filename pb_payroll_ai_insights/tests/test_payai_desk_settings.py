# -*- coding: utf-8 -*-
"""PAYAI DESK P2 — the four Desk settings, and the answer that keeps its cost."""
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import polib

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..ai_providers.anthropic_provider import AnthropicProvider
from ..ai_providers.base_provider import BaseAIProvider
from ..ai_providers.ollama_provider import OllamaProvider
from ..ai_providers.openai_provider import OpenAIProvider

ROOT = Path(__file__).resolve().parents[1]
ASK = [{'role': 'system', 'content': 'Say JSON.'}, {'role': 'user', 'content': 'Why?'}]


@tagged('post_install', '-at_install', 'payai_desk')
class TestPayaiDeskSettings(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.configs = cls.env['payroll.ai.config'].with_user(cls.env.ref('base.user_admin'))
        # as the server: the administrator reads the connections of their own
        # companies only (PAYAIPRIVACY), and these tests need a clean database
        cls.configs.sudo().search([]).write({'is_active': False})

    def _beta(self):
        """A second company the administrator also works in — a connection is
        created, read and changed only by people of its company."""
        beta = self.env['res.company'].create({'name': 'DEMO Beta'})
        self.env.ref('base.user_admin').write({'company_ids': [(4, beta.id)]})
        return beta

    def row(self, **vals):
        return self.configs.create(dict({
            'provider_type': 'openai', 'purpose': 'insights', 'api_key': 'example-only',
            'is_active': True}, **vals))

    def save(self, row, desk, **kw):
        return self.configs.settings_save_provider(
            'insights', row.id, row.write_date.isoformat(), row.provider_type,
            row.model_name, 60, 500, 0, '', None, desk)

    def shown(self, row):
        panel = self.configs.settings_provider_panel('insights')
        self.assertNotIn('example-only', str(panel))
        return next(r for r in panel['rows'] if r['id'] == row.id)['desk']

    def test_defaults(self):
        self.assertEqual(self.shown(self.row()), {
            'enabled': True, 'model': 'gpt-6-luna', 'hard_model': '', 'limit': 100})

    def test_save_and_reopen(self):
        row = self.row(onboarding_model='gpt-6-sol')
        want = {'enabled': False, 'model': 'gpt-6-sol', 'hard_model': 'gpt-6.3-astra', 'limit': 0}
        self.save(row, want)
        self.assertEqual(self.shown(row), want)
        self.assertEqual((row.api_key, row.is_active, row.model_name, row.onboarding_model),
                         ('example-only', True, 'gpt-6-luna', 'gpt-6-sol'))
        self.save(row, None)                        # an older page sends nothing
        self.assertEqual(self.shown(row), want)
        self.save(row, dict(want, hard_model=''))
        self.assertFalse(row.desk_hard_model)

    def test_bad_values_are_refused(self):
        row = self.row()
        good = {'enabled': True, 'model': 'gpt-6-luna', 'hard_model': '', 'limit': 5}
        for bad in ({'enabled': 1}, {'limit': -1}, {'limit': '5'}, {'limit': True},
                    {'limit': 100001}, {'model': 'two words'}, {'hard_model': None},
                    {'model': 'x' * 201}):
            with self.assertRaises(UserError):
                self.save(row, dict(good, **bad))
        with self.assertRaises(UserError):
            self.save(row, 'yes')
        ocr = self.row(purpose='doc_ocr')
        with self.assertRaises(UserError):
            self.configs.settings_save_provider(
                'doc_ocr', ocr.id, ocr.write_date.isoformat(), 'openai', 'gpt-4o-mini',
                60, 500, 0, '', None, good)
        with self.assertRaises(AccessError):
            row.with_user(self.env.ref('base.public_user')).settings_save_provider(
                'insights', row.id, '', 'openai', 'x', 60, 500, 0, '', None, good)

    NO_ROW = {'enabled': True, 'limit': 100, 'model': '', 'hard_model': ''}

    def test_what_the_desk_reads(self):
        Config = self.env['payroll.ai.config']
        self.configs.search([('purpose', '=', 'insights')]).unlink()
        self.assertEqual(Config._desk_settings(), self.NO_ROW)      # no row at all
        self.assertFalse(Config._desk_connection())                 # ... and no AI
        row = self.row(desk_model=False, desk_monthly_limit=-5, model_name='gpt-6-sol')
        self.assertEqual(Config._desk_settings(), {
            'enabled': True, 'limit': 0, 'model': 'gpt-6-sol', 'hard_model': ''})
        self.assertEqual(Config._desk_connection(), row)
        # switched off or without a key: no AI, but its word still counts
        for off in ({'is_active': False}, {'is_active': True, 'api_key': False}):
            row.write(dict(off, desk_enabled=False, desk_monthly_limit=5))
            got = Config._desk_settings()
            self.assertEqual((got['enabled'], got['limit']), (False, 5))
            self.assertFalse(Config._desk_connection())
        row.unlink()
        other = self.row(provider_type='anthropic', model_name='claude-x',
                         desk_hard_model='gpt-6-sol')
        got = Config._desk_settings()
        self.assertEqual((got['model'], got['hard_model']), ('claude-x', ''))
        self.assertEqual(self.shown(other)['model'], '')
        self.assertNotIn('example-only', str(got))

    def read(self, company=None):
        """(settings, connection) as the Desk gets them."""
        Config = self.env['payroll.ai.config'].with_company(company or self.env.company)
        return Config._desk_settings(), Config._desk_connection()

    def two_companies(self):
        self.configs.search([]).unlink()
        beta = self._beta()
        return beta, self.row(company_id=beta.id, desk_monthly_limit=900,
                              desk_model='gpt-6-astra', desk_hard_model='gpt-6-sol')

    def test_own_row_on_decides(self):
        beta, theirs = self.two_companies()
        mine = self.row(desk_monthly_limit=5)
        self.assertEqual(self.read(), ({
            'enabled': True, 'limit': 5, 'model': 'gpt-6-luna', 'hard_model': ''}, mine))
        self.assertEqual(self.read(beta)[1], theirs)

    def test_own_row_off_beats_another_companys_row(self):
        _beta, theirs = self.two_companies()
        mine = self.row(desk_enabled=False, desk_monthly_limit=5)
        want = {'enabled': False, 'limit': 5, 'model': 'gpt-6-luna', 'hard_model': ''}
        for off in ({'is_active': False}, {'is_active': True, 'api_key': False}):
            mine.write(off)
            settings, connection = self.read()
            self.assertEqual(settings, want)
            self.assertFalse(connection)
        mine.is_active = False
        self.assertEqual(self.configs.get_active_config(), theirs)      # the chat goes on

    def test_no_own_row_uses_the_chats_connection(self):
        _beta, theirs = self.two_companies()
        self.row(purpose='doc_ocr')                     # ours, and never in the way
        self.assertEqual(self.read(), ({
            'enabled': True, 'limit': 900, 'model': 'gpt-6-astra', 'hard_model': 'gpt-6-sol'},
            theirs))
        theirs.desk_enabled = False
        self.assertFalse(self.read()[0]['enabled'])
        theirs.is_active = False                        # nothing the chat could use
        settings, connection = self.read()
        self.assertEqual(settings, self.NO_ROW)
        self.assertFalse(connection)

    def test_only_a_document_row_is_no_ai(self):
        self.configs.search([]).unlink()
        ocr = self.row(purpose='doc_ocr', desk_enabled=False, desk_monthly_limit=3)
        self.assertEqual(self.configs.get_active_config(), ocr)
        settings, connection = self.read()
        self.assertEqual(settings, self.NO_ROW)
        self.assertFalse(connection)

    def test_saving_without_a_key(self):
        self.configs.search([('purpose', '=', 'insights')]).unlink()
        want = {'enabled': False, 'model': 'gpt-6-sol', 'hard_model': '', 'limit': 7}
        args = ['insights', 0, '', 'openai', 'gpt-6-luna', 60, 500, 0, '', None]
        with self.assertRaises(UserError):                  # an older page: as before
            self.configs.settings_save_provider(*args)
        row = self.configs.browse(self.configs.settings_save_provider(*args, want))
        self.assertEqual((self.shown(row), row.is_active, row.api_key), (want, False, False))
        got = self.env['payroll.ai.config']._desk_settings()
        self.assertEqual((got['enabled'], got['limit'], got['model']), (False, 7, 'gpt-6-sol'))
        self.save(row, dict(want, enabled=True, limit=9))
        self.assertEqual(self.shown(row)['limit'], 9)
        with self.assertRaises(UserError):
            self.save(row, None)
        with self.assertRaises(UserError):                  # AI itself still needs one
            self.configs.settings_change_connection('insights', row.id, True)
        self.assertFalse(self.configs.get_active_config())

    def test_one_choice_for_all_connections_of_the_company(self):
        self.configs.search([('purpose', '=', 'insights')]).unlink()
        beta = self._beta()
        theirs = self.row(company_id=beta.id)
        first, second = self.row(), self.row(provider_type='anthropic', model_name='claude-x')
        self.save(second, {'enabled': False, 'model': '', 'hard_model': '', 'limit': 3})
        self.assertEqual((first.desk_enabled, first.desk_monthly_limit, first.desk_model),
                         (False, 3, 'gpt-6-luna'))
        self.assertEqual((theirs.desk_enabled, theirs.desk_monthly_limit), (True, 100))

    # ------------------------------------------------------------- providers
    def test_openai_json_with_cost(self):
        provider = OpenAIProvider(dict(model_name='gpt-6-luna', api_key='example-only'))
        provider._client = Mock()
        create = provider._client.chat.completions.create
        create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='{}'))],
            usage=SimpleNamespace(prompt_tokens=90, completion_tokens=8,
                                  prompt_tokens_details=SimpleNamespace(cached_tokens=64)))
        self.assertEqual(provider.generate_json(ASK, model='gpt-6-sol'), {
            'text': '{}', 'tokens_in': 90, 'tokens_out': 8, 'tokens_cached': 64})
        self.assertEqual(create.call_args.kwargs['model'], 'gpt-6-sol')
        self.assertEqual(create.call_args.kwargs['max_completion_tokens'], 400)
        self.assertEqual(provider.model, 'gpt-6-luna')      # this one call only
        create.return_value.usage = None
        self.assertEqual(provider.generate_json(ASK)['tokens_in'], 0)
        self.assertEqual(create.call_args.kwargs['model'], 'gpt-6-luna')

    def test_anthropic_json_with_cost(self):
        provider = AnthropicProvider(dict(model_name='a', api_key='example-only'))
        provider._client = Mock()
        create = provider._client.messages.create
        create.return_value = SimpleNamespace(
            content=[SimpleNamespace(type='text', text='{}')],
            usage=SimpleNamespace(input_tokens=7, output_tokens=3, cache_read_input_tokens=0))
        self.assertEqual(provider.generate_json(ASK, model='b'), {
            'text': '{}', 'tokens_in': 7, 'tokens_out': 3, 'tokens_cached': 0})
        self.assertEqual(create.call_args.kwargs['system'], 'Say JSON.')
        self.assertEqual((create.call_args.kwargs['model'], provider.model), ('b', 'a'))

    def test_ollama_and_plain_json(self):
        provider = OllamaProvider(dict(model_name='a'))
        with patch('odoo.addons.pb_payroll_ai_insights.ai_providers.ollama_provider'
                   '.requests.post') as post:
            post.return_value.json.return_value = {
                'message': {'content': '{}'}, 'prompt_eval_count': 5, 'eval_count': 2}
            self.assertEqual(provider.generate_json(ASK, model='b'),
                             {'text': '{}', 'tokens_in': 5, 'tokens_out': 2})
            self.assertEqual(post.call_args.kwargs['json']['model'], 'b')

        class Plain(BaseAIProvider):
            model = 'a'

            def generate_text(self, prompt, **kw):
                return self.model
        self.assertEqual(Plain().generate_json(ASK, model='b')['text'], 'b')

    # ----------------------------------------------------------------- words
    def test_words(self):
        source = (ROOT / 'static/src/components/provider_settings/provider_settings.xml'
                  ).read_text()
        group = source[source.index('<fieldset'):source.index('</fieldset>')]
        texts = {t.strip() for t in re.findall(r'>([^<>]+)<', group) if t.strip()}
        texts |= set(re.findall(r'placeholder="([^"]+)"', group))
        self.assertGreaterEqual(len(texts), 10)
        texts |= {'You can save without a key. PayAI Desk still works, but without AI.',
                  'Saved. PayAI Desk works without AI until you add an API key.'}
        known = {e.msgid: e.msgstr for e in polib.pofile(str(ROOT / 'i18n/vi_VN.po'))}
        for text in texts:
            self.assertTrue(known.get(text), text)
            self.assertNotRegex(text + known[text], r'(?i)odoo|[\U0001F000-\U0001FAFF]')
