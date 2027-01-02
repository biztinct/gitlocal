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
            '85891234', '5258319', '6857432', '89276']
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
                          89276 if index == 0 else 4301 + index,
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
                                               targets=['D', 'Z'], cause=cause)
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
                        self.assertEqual(body['difference']['draft'], '=C*[number]%+[number]')
                    else:
                        self.assertEqual(body['targets'], ['D'])
                    if mode == 'formulas':
                        self.assertNotIn('rows', body)
                        self.assertNotIn('4302', json.dumps(body))
                        self.assertNotIn('2026-11', json.dumps(body))
                    else:
                        self.assertGreaterEqual(body['values_not_sent'], 10)
                        self.assertEqual(len(body['rows']), 20)
                        self.assertEqual(body['rows'][0]['person'], 'Person 1')
                        cells = [p['values'] for p in body['rows']]
                        self.assertTrue(all(set(p) == {'C'} for p in cells))
                        self.assertNotIn('2026-11', json.dumps(body))
                        amounts = [p['C'] for p in cells]
                        self.assertNotEqual(amounts, sorted(amounts))
                        self.assertEqual(body, self.request(mode, cause))

    def test_generated_protocol_only(self):
        for lang in ('English', 'Vietnamese', 'Indonesian'):
            self.request(lang=lang)
        for raw in ('=C+123456%', '=C+123456', '=C+1.234567', '=C+2026'):
            self.assertIn('[number]', pay._formula(pay._tokens(raw), {'C':'C'}, {}, self.masker))
        for text in ('=D+\'Zafri bin Ruzlan\'!A', '=D+"Mistral Bank"', '=Wulandari(C)',
                     '=SUM(C,OtherWorkbook!B)', '=D+FIXED_H998872'):
            self.assertIn('[hidden word]', pay._formula(pay._tokens(text), {'C':'C', 'D':'D'}, {}, self.masker))
        self.assertEqual(pay._formula(pay._tokens('=D[-1]+ROUND(C/26,0)'), {'D':'D','C':'C'}, {}, self.masker, shared=True),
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
                        self.assertEqual(body['rows'], [])
                        self.assertEqual(body['people'], 'fewer than 5')

    def test_short_and_long_identifiers_and_mixed_text(self):
        data = pay_reader.read_pay_file(
            b'Staff number,Other,Basic pay,Reference,Notes,Extra\n'
            b'712540,665201,712540,832148,text,87\n'
            b'712541,665202,712541,832149,59247,88\n', 'Test.csv')
        self.source = data
        body = self.request('hidden')
        self.assertEqual(body['rows'], [])
        self.assertEqual(body['values_not_sent'], 6)

    def test_saved_formula_groups(self):
        book, output = Workbook(), BytesIO()
        sheet = book.active
        sheet.append(['Staff number', 'Basic pay', 'Extra pay', 'Lunch', 'Travel pay',
                      'Bonus', 'Fuel', 'Other pay', 'Total'])
        for r in range(2, 12):
            sheet.append([f'J{r}', 3760 + r, f'=B{r}*7%+81' if r <= 6 else 12,
                          f'={r+35}+{r+57}', f'=B{r}+63' if r <= 5 else 46,
                          '=11+13', f'=H{r}+5', 21 + r, 350])
        book.save(output)
        book.close()
        self.source = pay_reader.read_pay_file(output.getvalue(), 'Wages.xlsx')
        for mode in ('formulas', 'hidden'):
            cause = dict(self.cause, source='C', draft='=A*7%+81', letters={'A': 'B'})
            body = self.request(mode, cause)
            columns = {c['column']: c for c in body['columns']}
            self.assertEqual(columns['C']['formula'], '=B*7%+81')
            self.assertEqual(body['difference']['draft'], '=B*7%+81')
            self.assertEqual(columns['D']['kind'], 'typed')
            self.assertNotIn('formula', columns['D'])
            self.assertEqual(columns['E']['formula'], '=B+[number]')
            self.assertEqual(columns['F']['formula'], '=[number]+[number]')
        self.assertEqual({k for r in body['rows'] for k in r['values']}, {'B', 'C', 'H'})
        self.assertEqual(body['values_not_sent'], 6)
        self.source['review']['hidden_rows'] = [3]
        body = self.request('hidden', cause)
        self.assertEqual(body['difference']['draft'], '=B*[number]%+[number]')
        self.assertEqual({k for r in body['rows'] for k in r['values']}, {'H'})

    def test_only_calculation_inputs_and_results(self):
        # Use the saved reading format so each field can be checked independently.
        labels = dict(B='Base pay', C='Lunch', D='Extra pay', E='Tax amount', F='Hours',
                      G='Annual pay', H='Overtime', I='Basic pay', J='Other pay', K='Bonus')
        cols = [dict(column=k, label=v, kind='typed') for k, v in labels.items()]
        cols[-1].update(kind='formula', relative='=SUM(B,C,D,E,F,G,H,I)', formula_rows=list(range(7, 17)))
        views = [dict(column=c['column'], use='pay') for c in cols]
        rows = [dict(row=n, details=dict(staff=f'Q-{n:04d}-8'),
                     values=dict(B=3200+n, C=n*10+8, D=501700+n, E=4738200+n, F=37,
                                 G=1960+n, H=12, I=13, J=870, K=57+n)) for n in range(7, 17)]
        self.source = dict(rows=rows, columns=cols, review=dict(columns=views))
        cols[6]['mixed_text'] = True
        views[7]['original_label'] = 'Kode pos'
        body = self.request('hidden')
        self.assertEqual(len(body['rows']), 10)
        self.assertTrue(all(set(r['values']) == {'B', 'F', 'K'} for r in body['rows']))
        self.assertEqual(body['values_not_sent'], len(cols) - 3)
        for label in ('Số con', 'Tahun lahir', 'Jumlah tanggungan', 'Ngày sinh', 'Sex',
                      'Sickness', 'Kartu', 'Postal code', 'Age in years', 'Số thẻ', 'Usia'):
            with self.subTest(label=label):
                cols[4]['label'] = label
                self.assertTrue(all('F' not in r['values'] for r in self.request('hidden')['rows']))
        for row in rows[:5]:
            row['values']['C'] = 4
        self.assertTrue(all('C' in r['values'] for r in self.request('hidden')['rows']))
        rows[0]['values']['C'] = 78
        self.assertTrue(all('C' not in r['values'] for r in self.request('hidden')['rows']))

    def test_sample_counts_match_the_preview(self):
        for size in range(1, 6):
            self.source['matches'] = {str(i + 5): i + 1 for i in range(size)}
            result = self.request('hidden')
            self.assertEqual(len(result['rows']), size if size == 5 else 0)
            self.assertEqual(result['values_not_sent'], result['column_count'] - (size == 5))
            if size < 5:
                self.assertEqual(result['rows_omitted'], 'fewer than 5')
        self.source['matches']['9'] = 1
        self.assertFalse(self.request('hidden')['rows'])
        self.source.pop('matches')
        selected = pay._sample(self.source['rows'][1:], b'example key')
        for person in selected:
            person['values'].pop('C')
        result = self.request('hidden')
        self.assertFalse(result['rows'])
        self.assertEqual(result['values_not_sent'], result['column_count'])

    def test_fitted_inputs_still_need_numeric_checks(self):
        source = pay_reader.read_pay_file(
            ('Staff number,Basic pay,Transport,Fees,Tax,Net pay\n' +
             ''.join(f'K{n},3790,31,{n},{830000+n},3800\n' for n in range(71, 79))).encode(), 'Pay.csv')

        def sample(fitted):
            return pay.build_package(source, 'hidden', 'English', self.masker, b'test',
                                     money='BCDEF', fitted=fitted)[1]

        self.assertFalse(sample([])['rows'])
        result = sample(['B', 'C', 'D', 'E'])
        self.assertEqual(len(result['rows']), 8)
        self.assertTrue(all(set(row['values']) == {'B', 'C'} for row in result['rows']))
        self.assertEqual(result['values_not_sent'], 4)

    def test_vietnamese_labels_and_reply_screening(self):
        for word in ('anh', 'chị', 'cô', 'ông', 'bà', 'cho'):
            self.assertNotIn('minh', pay._words('tiền xe ' + word + ' minh an', self.masker))
        body = self.request()

        def answer(sentence):
            raw = dict(column='D', role='earning', item='bonus', sentence=sentence)
            reply = '```json\n' + json.dumps(dict(columns=[raw])) + '\n```'
            return pay.checked_reply(reply, body, self.masker)

        self.assertTrue(answer('A regular bonus.'))
        for name in [*self.names, 'fern', 'WULA\u2060NDARI', 'ＯＤＯＯ', 'o-d\u00ado o']:
            self.assertIsNone(answer('A bonus for ' + name + '.'))

    def test_untrusted_column_choices(self):
        body = self.request()
        good = dict(column='D', role='earning', sentence='This looks like a travel payment.', item='allowance')
        for bad in [dict(column='Z'), dict(column='C'), dict(role='net'), dict(role=[]),
                    dict(sentence='<img src=x>'), dict(sentence='First. Second.'),
                    dict(sentence='a'*181), dict(sentence='Visit https://example.invalid'),
                    dict(sentence='[name-1]'), dict(column=None)]:
            self.assertIsNone(pay.checked_reply(json.dumps(dict(columns=[dict(good, **bad)])), body, self.masker))
        reply = json.dumps(dict(columns=[good, dict(good, role='info')]))
        self.assertEqual(pay.checked_reply(reply, body, self.masker)['D']['role'], 'earning')
        for item in ('tax', '<script>', 'new'):
            result = pay.checked_reply(json.dumps(dict(columns=[dict(good, item=item)])), body, self.masker)
            self.assertEqual(result['D']['item'], 'unknown')
        for bad in (None, '', '{}', '[]', '[', 'x'*64001):
            self.assertIsNone(pay.checked_reply(bad, body, self.masker))

    def test_unoffered_fix_is_not_a_sentence_or_an_action(self):
        body = self.request(cause=self.cause)
        for fix in ('limit', '<b>round</b>', 'use_fix', {}, None):
            result = pay.checked_reply(json.dumps(dict(reason='round', fix=fix, text='<script>')), body, self.masker)
            self.assertEqual(result, dict(reason='round', fix=None))
        self.assertIsNone(pay.checked_reply('{"reason":"limit","fix":"limit"}', body, self.masker))
        self.assertEqual(pay.checked_reply('{"reason":"round","fix":"round"}', body, self.masker)['fix'], 'round')
        body = self.request(cause=dict(self.cause, fix=False))
        self.assertIsNone(pay.checked_reply('{"reason":"round","fix":"round"}', body, self.masker)['fix'])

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
            from plain_pay.pay_help import PayHelp, _fitted_inputs
        cls.fitted_inputs = staticmethod(_fitted_inputs)
        cls.model = PayHelp

    def test_fitted_total_uses_source_columns(self):
        rule = dict(kind='sum', columns=['12', '14'], signs=[1, -1], matched_people=18)
        items = {col: dict(key=str(n), state='converted', role='earning')
                 for n, col in enumerate('LMNO', 12)}
        items['O'].update(state='waiting', suggestion=rule, total='net')
        self.assertEqual(self.fitted_inputs(items), {'L', 'N'})
        items['O']['state'] = 'accepted'
        self.assertEqual(self.fitted_inputs(items), {'L', 'N'})
        for change in [dict(matched_people=3), dict(kind='equal'), dict(columns=['12', '21'])]:
            items['O']['suggestion'] = dict(rule, **change)
            self.assertFalse(self.fitted_inputs(items))
        items['O'].update(suggestion=rule, total=None)
        self.assertFalse(self.fitted_inputs(items))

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
        service._pay_help_scope = lambda *args: (reading, {'C':'17'}, set(), None)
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
        self.assertNotIn('700001', second['text'])
        self.assertIn('"rows": []', second['text'])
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
