"""Run here with python3 -B -m unittest pay_package_cases. No server or provider."""
from datetime import date
import hmac
from io import BytesIO
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
import unittest

from openpyxl import Workbook
from openpyxl.comments import Comment

ROOT = Path(__file__).resolve().parents[1]
package = sys.modules['plain_pay'] = ModuleType('plain_pay')
package.__path__ = [str(ROOT / 'models')]
with patch.dict(sys.modules, {'odoo.modules.module': SimpleNamespace(get_module_path=lambda name: ROOT.parent / name)}):
    from plain_pay import pay_package as pay, pay_reader, reader
    package.pay_package = pay


class PayPackageCases(unittest.TestCase):
    def setUp(self):
        self.names = ['Lê Mây Quỳnh', 'Sari Wulandari', 'Zafri bin Ruzlan', 'Fern Brookfield']
        self.plants = self.names + ['Mistral Bank', 'PX-784953', '881779923', '771284317',
            '663378892', '910246', '49972118', 'orchid@example.invalid', '+62 812 3456 7551',
            '85891234', '5258319', '6857432', '7812459']
        book = Workbook()
        sheet = book.active
        sheet.title = self.names[2]
        sheet.merge_cells('A1:L1')
        sheet['A1'] = ' '.join(self.plants)
        sheet['A2'] = self.names[3]
        sheet['B2'] = 5258319
        sheet.append(['Staff number', 'Name', 'Basic pay', 'Other', 'Bank account', 'Tax ID',
                      'Social insurance number', 'Reference', 'Note', self.names[0], 'Start date',
                      'Other pay', 'Mistral Bank', 'Extra', 'Email', 'Phone'])
        for index in range(25):
            n = index + 4
            sheet.append(['PX-%d' % (784953 + index), self.names[index % 4],
                          7812459 if index == 0 else 403001 + index,
                          '=C%d*10%%+$B$2+6857432+IF(C%d>0,0,"%s")' % (n, n, self.names[1]),
                          881779923 + index, 771284317 + index, 663378892 + index, 910246 + index,
                          ' '.join(self.plants), 15, date(2026, 11, 27), 49972118, 11, 85891234,
                          'orchid@example.invalid', '+62 812 3456 7551'])
        sheet.row_dimensions[4].hidden = True
        sheet.column_dimensions['L'].hidden = True
        sheet.column_dimensions['N'].hidden = True
        sheet['D5'].comment = Comment(' '.join(self.plants), self.names[1])
        buf = BytesIO()
        book.save(buf)
        book.close()
        self.source = pay_reader.read_pay_file(buf.getvalue(), self.names[3] + '.xlsx')
        self.assertEqual(self.source['people'], 25)
        self.masker = reader.Masker(self.names)
        self.cause = dict(column=self.names[1], reason=' '.join(self.plants), people=2,
                          months=['2026-02'], kind='round', fix=True, draft='=A*10%+6857432',
                          letters={'A': 'C'})

    def request(self, mode='formulas', cause=None, lang='English'):
        request = reader.ReadingRequest.for_pay(self.source, mode, lang, self.masker, b'example key',
                                               targets=['D', 'Z'], money=['C'], cause=cause)
        self.assertIs(type(request), reader.ReadingRequest)
        messages = request.messages()
        self.assertIn({'English': 'simple English', 'Vietnamese': 'tiếng Việt', 'Indonesian': 'bahasa Indonesia'}[lang],
                      messages[0]['content'])
        blob = json.dumps(messages, ensure_ascii=False)
        for value in self.plants:
            self.assertNotIn(value, blob)
        return json.loads(messages[1]['content'])

    def test_real_workbook_both_actions_and_settings(self):
        for mode in ('formulas', 'hidden'):
            for cause in (None, self.cause):
                with self.subTest(mode=mode, difference=bool(cause)):
                    body = self.request(mode, cause)
                    self.assertEqual((body['file'], body['sheet']), ('File 1', 'Sheet 1'))
                    cols = {c['column']: c for c in body['columns']}
                    self.assertIn('=C*10%+Fixed 1+[number]', cols['D']['formula'])
                    self.assertIn('[hidden word]', cols['D']['formula'])
                    self.assertIn('[hidden word]', cols['D']['fixed']['Fixed 1'])
                    self.assertEqual(cols['C']['heading'], 'Basic pay')
                    if cause:
                        self.assertEqual(body['difference']['people'], 'fewer than 5')
                        self.assertEqual(body['difference']['draft'], '=C*10%+[number]')
                    else:
                        self.assertEqual(body['targets'], ['D'])
                    if mode == 'formulas':
                        self.assertNotIn('rows', body)
                        self.assertNotIn('40300', json.dumps(body))
                        self.assertNotIn('2026-11', json.dumps(body))
                    else:
                        self.assertGreaterEqual(body['dropped_columns'], 10)
                        self.assertEqual(len(body['rows']), 20)
                        self.assertEqual(body['rows'][0]['person'], 'Person 1')
                        cells = [p['values'] for p in body['rows']]
                        self.assertTrue(all(p['K'] == '2026-11' for p in cells))
                        amounts = [p['C'] for p in cells]
                        self.assertNotEqual(amounts, sorted(amounts))
                        self.assertEqual(body, self.request(mode, cause))

    def test_generated_protocol_only(self):
        for lang in ('English', 'Vietnamese', 'Indonesian'):
            self.request(lang=lang)
        for raw in ('=C+123456%', '=C+123456', '=C+1.234567', '=C+2026'):
            self.assertIn('[number]', pay._formula(raw, {'C':'C'}, {}, self.masker))
        for text in ('=D+\'Zafri bin Ruzlan\'!A', '=D+"Mistral Bank"', '=Wulandari(C)',
                     '=SUM(C,OtherWorkbook!B)', '=D+FIXED_H998872'):
            self.assertIn('[hidden word]', pay._formula(text, {'C':'C', 'D':'D'}, {}, self.masker))
        self.assertEqual(pay._formula('=D[-1]+ROUND(C/26,0)', {'D':'D','C':'C'}, {}, self.masker),
                         '=D[-1]+ROUND(C/26,0)')

    def test_unknown_names_without_a_directory_and_numeric_codes(self):
        self.masker = reader.Masker([])
        for name in self.names + ['E27', '72', 'Mistral Bank', '771284317']:
            for col in self.source['columns']:
                if col['column'] == 'D':
                    col['label'] = name
            self.request()
        for n in [4, 2, 1]:
            self.source['rows'] = self.source['rows'][:n]
            self.assertEqual(self.request()['people'], 'fewer than 5')
        self.assertFalse(self.request('hidden')['rows'])

    def test_all_text_fields_both_modes_and_excluded_people(self):
        self.source['matches'] = {'5': 1, '6': 2}
        column = next(c for c in self.source['columns'] if c['column'] == 'D')
        for value in [*self.names, 'DBS', 'E-88214', 'Mistral Bank', 'PX-784953', '99123231']:
            column['label'] = value
            column['relative'] = '=C+FIXED_B2+IF(C>0,0,"%s")' % value
            column['fixed']['FIXED_B2']['label'] = value
            self.cause.update(column=value, reason=value)
            for mode in ('formulas', 'hidden'):
                with self.subTest(mode=mode, value=value):
                    body = self.request(mode, self.cause)
                    self.assertNotIn(value, json.dumps(body, ensure_ascii=False))
                    if mode == 'hidden':
                        self.assertEqual({r['values']['C'] for r in body['rows']}, {403002, 403003})
                        self.assertEqual(body['people'], 'fewer than 5')

    def test_short_and_long_identifiers_and_mixed_text(self):
        data = pay_reader.read_pay_file(
            b'Staff number,Other,Basic pay,Reference,Notes,Extra\n'
            b'712540,665201,712540,832148,text,87\n'
            b'712541,665202,712541,832149,59247,88\n', 'Test.csv')
        self.source = data
        body = self.request('hidden')
        self.assertTrue(body['rows'])
        for row in body['rows']:
            self.assertEqual(set(row['values']), {'F'})
        self.assertEqual(body['dropped_columns'], 5)

    def test_untrusted_column_choices(self):
        body = self.request()
        good = dict(column='D', role='earning', sentence='This looks like a travel payment.', item='allowance')
        for bad in [dict(column='Z'), dict(column='C'), dict(role='net'), dict(role=[]),
                    dict(sentence='<img src=x>'), dict(sentence='First. Second.'),
                    dict(sentence='a'*181), dict(sentence='Visit https://example.invalid'),
                    dict(sentence='[name-1]'), dict(column=None)]:
            self.assertIsNone(pay.checked_reply(json.dumps(dict(columns=[dict(good, **bad)])), body))
        reply = json.dumps(dict(columns=[good, dict(good, role='info')]))
        self.assertEqual(pay.checked_reply(reply, body)['D']['role'], 'earning')
        for item in ('tax', '<script>', 'new'):
            result = pay.checked_reply(json.dumps(dict(columns=[dict(good, item=item)])), body)
            self.assertEqual(result['D']['item'], 'unknown')
        for bad in (None, '', '{}', '[]', '[', 'x'*64001):
            self.assertIsNone(pay.checked_reply(bad, body))

    def test_unoffered_fix_is_not_a_sentence_or_an_action(self):
        body = self.request(cause=self.cause)
        for fix in ('limit', '<b>round</b>', 'use_fix', {}, None):
            result = pay.checked_reply(json.dumps(dict(reason='round', fix=fix, text='<script>')), body)
            self.assertEqual(result, dict(reason='round', fix=None))
        self.assertIsNone(pay.checked_reply('{"reason":"limit","fix":"limit"}', body))
        self.assertEqual(pay.checked_reply('{"reason":"round","fix":"round"}', body)['fix'], 'round')
        body = self.request(cause=dict(self.cause, fix=False))
        self.assertIsNone(pay.checked_reply('{"reason":"round","fix":"round"}', body)['fix'])

    def test_approval_bound_to_actor_company_file_revisions_setting_body_and_last_send(self):
        def sign(value):
            return hmac.digest(b'test only', value.encode(), 'sha256').hex()
        scope = [3, 7, 8, 9, 2, 11, 'formulas', sign('example'), 90, 'columns']
        ok, key = pay.approval_token(sign, scope, 10)
        self.assertFalse(ok)
        self.assertTrue(pay.approval_token(sign, scope, 11, key)[0])
        for other in [None, {}, '11:invalid', key+'a']:
            self.assertFalse(pay.approval_token(sign, scope, 11, other)[0])
        for n in range(len(scope)):
            changed = scope.copy()
            changed[n] = 'hidden' if n == 6 else 'other'
            self.assertFalse(pay.approval_token(sign, changed, 11, key)[0])
        self.assertFalse(pay.approval_token(sign, scope, 610, key)[0])


class ServiceCases(unittest.TestCase):
    """Call the actual public method. Stand in only for the framework and stored records."""

    @classmethod
    def setUpClass(cls):
        from unittest.mock import Mock
        api = SimpleNamespace(model=lambda fn: fn, depends=lambda *args: lambda fn: fn)
        tools = SimpleNamespace(hmac=lambda env, purpose, value:
            hmac.digest(b'test only', (purpose + value).encode(), 'sha256').hex())
        imports = {
            'odoo': SimpleNamespace(api=api, fields=Mock(), models=SimpleNamespace(Model=object), tools=tools),
            'odoo.exceptions': SimpleNamespace(AccessError=PermissionError, UserError=ValueError),
            'plain_pay.pay_draft': SimpleNamespace(_digest=None),
            'plain_pay.reader': reader,
        }
        with patch.dict(sys.modules, imports):
            from plain_pay.pay_help import PayHelp
        cls.model = PayHelp

    def test_direct_access_denied_before_file_or_transaction(self):
        for share, group in [(True, 'client'), (True, 'client_admin'), (False, 'analyst'),
                             (False, 'payroll_manager'), (False, 'setup_manager'), (True, 'base.group_system'),
                             (False, 'base.group_system')]:
            service = self.model()
            user = SimpleNamespace(share=share, _has_group=lambda key: group == key)
            service.env = SimpleNamespace(user=user, _=str)
            service._is_live = lambda: group == 'base.group_system'
            for cause in (None, 12):
                with self.subTest(group=group, cause=cause), self.assertRaises(PermissionError):
                    service.pay_file_help(1, 2, 'old', cause=cause, run=6)

    def test_show_send_change_settings_refuse_old_token_and_hide_history(self):
        from unittest.mock import MagicMock, Mock
        service = self.model()
        service.id = 51
        service.env = MagicMock()
        service.env.uid = 3
        service.env.user.share = False
        service.env.user._has_group.side_effect = lambda name: name == 'base.group_system'
        service.env._ = str
        service.company_id = service.env.company = SimpleNamespace(id=8)
        service.env.user.company_ids = [service.company_id]
        service.env.__getitem__.return_value.with_context.return_value.search.return_value.mapped.return_value = []
        last = SimpleNamespace(id=False)
        service.env.__getitem__.return_value.search.return_value = last
        service.with_context = lambda *a, **kw: service
        service.sudo = lambda: service
        service.search = lambda *a, **kw: service
        service._payai_transaction = lambda fn: fn(service)
        service._is_live = lambda: False
        service._payai_reason = lambda: ''
        service._payai_lock_fresh = Mock()
        service.pay_draft_id = Mock()
        service._connection = lambda: True
        service._remaining_reads = lambda: 5
        settings = dict(mode='formulas', enabled=True, version=1)
        service._payai_settings = lambda: settings.copy()
        service._payai_names = lambda: []
        service._pay_help_history = lambda: []
        masker = reader.Masker([])
        masker.identities = []
        service._payai_masker = lambda names: masker
        service._payai_language = lambda: 'English'
        data = pay_reader.read_pay_file(b'Staff number,Basic pay,Fuel\nX0,700001,21\nX1,700002,23\n', 'Test.csv')
        upload = SimpleNamespace(id=1, revision=3, name='Test.csv')
        reading = SimpleNamespace(upload_id=upload, columns=data['columns'], review=data['review'],
                                  matches={'2': 8, '3': 9}, _rows=lambda: data['rows'])
        service._pay_help_scope = lambda *args: (reading, {'C':'17'}, {'B'}, None)
        sent = []

        def send(question, action, config, messages, **audit):
            self.assertIs(type(messages), reader.ReadingRequest)
            sent.append((messages, audit))
            last.id = 12
            return SimpleNamespace(outcome='done'), json.dumps(dict(columns=[
                dict(column='C', sentence='This could cover travel.', role='earning', item='allowance')]))
        service._payai_call = send

        def ask(key=None):
            return service.pay_file_help(1, 3, 'draft', approval=key)

        first = ask()['preview']
        self.assertNotIn('700001', first['text'])
        settings.update(mode='hidden', version=2)
        second = ask(first['approval'])['preview']
        self.assertIn('700001', second['text'])
        for field in ('user', 'company'):
            if field == 'user':
                service.env.uid += 1
            else:
                service.company_id.id += 1
            self.assertTrue(ask(second['approval'])['preview']['changed'])
            service.env.uid, service.company_id.id = 3, 8
        self.assertFalse(sent)
        self.assertEqual(ask(second['approval'])['suggestions']['17']['role'], 'earning')
        self.assertTrue(ask(second['approval'])['preview']['changed'])
        (messages, audit), = sent
        self.assertEqual(second['text'], '\n'.join(m['content'] for m in messages.messages()))
        self.assertEqual(audit['pay_bytes'], sum(len(m['content'].encode()) for m in messages.messages()))
        self.assertEqual(audit['pay_mode'], 'hidden')
        self.assertNotIn('700001', json.dumps(audit))
        service.payai_off = True
        self.assertIsNone(service._pay_help_panel())
        service.payai_off = False
        service.env.user.share = True
        self.assertIsNone(service._pay_help_panel())


if __name__ == '__main__':
    unittest.main()
