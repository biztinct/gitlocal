"""Question help through the real client and staff gates, with a fake provider."""
from datetime import date, datetime
import json
import re
import unicodedata
from io import BytesIO
from secrets import token_urlsafe
from unittest.mock import patch

from lxml import html
from openpyxl import Workbook

from psycopg2.errors import LockNotAvailable, SerializationFailure

from odoo import Command, api, fields, SUPERUSER_ID
from odoo.exceptions import AccessError, UserError
from odoo.modules.registry import Registry
from odoo.tests import BaseCase, HttpCase, tagged, TransactionCase
from odoo.tests.common import get_db_name

from ..models.reader import ReadingRequest
from .common import start_pay_scheme


class HelpFixture:
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        params = cls.env['ir.config_parameter'].sudo()
        params.set_param('pb_settings.live', False)
        params.set_param('pb_client_setup.daily_reads', False)
        cls.company = cls.env['res.company'].create({'name': 'Pine Lantern Workshop'})
        cls.admin = cls.env['pb.cs.plan'].with_company(cls.company)
        cls.plan = cls.admin._admin_plan()
        cls.password = token_urlsafe(24)
        contacts = cls.env['pb.cs.contact']
        for name in ('Hazel Reed', 'Birch Slate'):
            login = name.replace(' ', '-').lower() + '@example.invalid'
            user = cls.env['res.users'].with_context(no_reset_password=True).create(dict(
                name=name, login=login, email=login, password=cls.password,
                company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)],
                group_ids=[Command.set(cls.env.ref('pb_client_setup.group_cs_client').ids)]))
            contacts |= contacts.create(dict(plan_id=cls.plan.id, name=name, user_id=user.id, email=login))
        cls.main, cls.other = contacts
        cls.plan.main_contact_id = cls.main
        cls.plan.area_ids.write(dict(enabled=True, owner_id=cls.main.id))
        cls.client = cls.env['pb.cs.plan'].with_user(cls.main.user_id)
        cls.guest = cls.env['pb.cs.plan'].with_user(cls.other.user_id)
        cls.question = cls.env['pb.cs.question'].create(dict(
            area_id=cls.env.ref('pb_client_setup.area_plat').id, bank_key='TEST-HELP',
            name='When do you review leave?', band='own', shape='words', detail='Choose a day.',
            example='On Friday.', usual_answer='Every Friday.'))
        cls.config = cls.env['payroll.ai.config'].create(dict(
            company_id=cls.company.id, purpose='client_setup', provider_type='ollama', is_active=True))

    def setUp(self):
        super().setUp()
        fake = patch.object(type(self.plan), '_request_reading', return_value='Choose a weekday.')
        self.provider = fake.start()
        self.addCleanup(fake.stop)

    def ask(self, action, text='', item=0):
        row = self.client._answer_for(self.question.id)[-1]
        return self.client._payai_action(self.question.id, row.revision or 0, action, text, item)

    def upload(self):
        book, data = Workbook(), BytesIO()
        book.active.title = 'Annual Leave'
        book.active.append(['Review every Monday.'])
        book.save(data)
        book.close()
        source = self.client._start_upload('handbook', 'Private policy title.xlsx', data.getvalue())
        self.provider.return_value = json.dumps(dict(requirements=[dict(
            source='document_1', kind='draft', topic='leave',
            quote='Review every Monday.', statement='Review on Monday.', payload={})]))
        return source


@tagged('post_install', '-at_install')
class TestPayai(HelpFixture, TransactionCase):
    def test_shared_connection_from_another_company(self):
        configs = self.env['payroll.ai.config'].search([])
        configs.write({'is_active': False})
        self.assertFalse(self.plan._payai_state()['enabled'])
        owner = self.env['res.company'].create({'name': 'Cedar Holding'})
        shared, own = [self.env['payroll.ai.config'].create(dict(
            company_id=company.id, purpose=purpose, provider_type='ollama', is_active=True))
            for company, purpose in ((owner, 'doc_ocr'), (self.company, 'insights'))]
        own.is_active = False
        # A connection kept for reading pictures never answers questions.
        self.assertFalse(self.plan._connection())
        shared.purpose = 'insights'
        self.assertEqual(self.client._answer_actor()[0]._connection(), shared)
        self.assertIn('text', self.ask('explain'))
        own.is_active = True
        self.assertEqual(self.plan._connection(), own)
        own.is_active = False
        settings = self.plan._payai_settings()
        with patch.object(type(self.plan), '_payai_settings', return_value=dict(settings, enabled=False)):
            self.assertFalse(self.plan._payai_state()['enabled'])

    def test_cache_scope_language_and_no_follow_up_retention(self):
        self.client._save_answer(self.question.id, 0, 'save', {'words': 'Secret answer about lunch.'})
        self.client._attach_answer_file(self.question.id, 1, 'Secret file.txt', b'No file in explanations.')
        self.provider.return_value = 'easy ' * 103
        first = self.ask('explain')
        self.assertEqual(len(first['text'].split()), 90)
        self.assertEqual(self.ask('explain'), first)
        self.provider.assert_called_once()
        self.assertIsInstance(self.provider.call_args.args[-1], ReadingRequest)
        body = json.loads(self.provider.call_args.args[-1][-1]['content'])
        self.assertEqual(set(body), {'question', 'detail', 'example', 'choices', 'country', 'people', 'language'})
        self.assertEqual(body['language'], 'English')
        self.assertNotIn('Secret', str(body))
        self.assertNotIn('No file', str(body))
        self.question.detail = 'Choose your usual day.'
        self.ask('explain')
        self.assertEqual(self.provider.call_count, 2)
        for locale, language in [('vi_VN', 'Vietnamese'), ('id_ID', 'Indonesian')]:
            if self.env['res.lang']._lang_get(locale):
                self.client.with_context(lang=locale)._payai_action(self.question.id, 2, 'explain')
                self.assertEqual(json.loads(self.provider.call_args.args[-1][-1]['content'])['language'], language)
        self.provider.reset_mock()
        text = ('Can Hazel Reed at fern@example.invalid check Annual Leave for the whole team '
                'before the new policy takes effect next month?')
        for _ in range(2):
            self.ask('follow', text)
        self.assertEqual(self.provider.call_count, 2)
        sent = str(self.provider.call_args)
        self.assertIn('Annual Leave', sent)
        for secret in ['Hazel Reed', 'fern@example.invalid', 'Pine Lantern', 'Secret answer']:
            self.assertNotIn(secret, sent)
        follow = self.env['pb.cs.read'].search([('plan_id', '=', self.plan.id), ('action', '=', 'follow')])
        self.assertFalse(any(follow.mapped('cache_key') + follow.mapped('explanation')))
        self.provider.return_value = 'OUT_OF_SCOPE'
        self.assertIn('only help', self.ask('follow', 'Plan my holiday')['text'])
        self.provider.reset_mock()
        for bad in ['a\nb', 'a' * 301, 'Password: example123']:
            self.assertIn('error', self.ask('follow', bad))
        self.provider.assert_not_called()
        self.assertEqual(self.client._answer_for(self.question.id)[-1].value['words'], 'Secret answer about lunch.')

    def test_handbook_and_own_file_propose_then_use_and_check(self):
        handbook = self.upload()
        own = self.client._attach_answer_file(self.question.id, 0, 'A note.txt', b'Head Office only.')
        self.pending_people()
        private = self.env.ref('pb_client_setup.q_pe_06')
        self.client._attach_answer_file(private.id, 0, 'Payroll.txt', b'Private employee list.')
        self.client._collect('note', 'Private meeting', body='Unrelated confidential note')
        self.client._start_upload('pay', 'Wages.csv', b'Person,Pay\nBluebell,876543')
        another = self.env.ref('pb_client_setup.q_ws_01')
        self.client._attach_answer_file(another.id, 0, 'Elsewhere.txt', b'Unrelated address suggestion.')
        self.provider.return_value = self.provider.return_value.replace('document_1', 'document_2')
        draft, = self.ask('fill')['drafts']
        sent = str(self.provider.call_args)
        self.assertEqual(json.loads(self.provider.call_args.args[-1][1]['content']), {
            'language': 'English', 'question': self.question.name, 'format': {},
            'sources': {'document_1': 'Head Office only.', 'document_2': 'Review every Monday.'}})
        self.assertIn('Head Office', sent)
        self.assertNotIn('Private policy title', sent)
        self.assertNotIn('Unrelated confidential note', sent)
        for secret in ['Bluebell', 'Wages.csv', '876543', 'Unrelated address suggestion']:
            self.assertNotIn(secret, sent)
        proof, = draft['proof']
        self.assertIn('Private policy title.xlsx', proof['name'])
        self.assertIn('Sheet Annual Leave', proof['name'])
        self.assertEqual(proof['quote'], 'Review every Monday.')
        self.assertFalse(self.client._answer_for(self.question.id)[-1].value)
        self.ask('drop', item=draft['id'])
        with self.assertRaises(UserError):
            self.ask('use', item=draft['id'])
        draft, = self.ask('fill')['drafts']
        self.ask('use', item=draft['id'])
        answer = self.client._answer_for(self.question.id)[-1]
        self.assertEqual(answer.value, {'words': proof['quote']})
        self.assertEqual(answer.state, 'open')
        self.assertTrue(answer._awaiting_confirmation())
        self.assertIn('f%s' % own.file_ids.id, self.plan._inventory(self.main, self.question))
        self.client._save_answer(self.question.id, answer.revision, 'save', answer.value)
        self.assertFalse(answer._awaiting_confirmation())
        self.assertEqual(answer.state, 'answered')

    def test_replace_requires_confirmation_and_current_private_draft(self):
        answer = self.client._save_answer(self.question.id, 0, 'save', {'words': 'Every Tuesday.'})
        self.upload()
        draft, = self.ask('fill')['drafts']
        self.assertTrue(draft['replace'])
        args = (self.question.id, draft['revision'], 'use')
        self.assertEqual(draft['revision'], answer.revision)
        with self.assertRaises(UserError):
            self.client._payai_action(*args, item=draft['id'])
        self.plan.area_ids.filtered(lambda a: a.area_id == self.question.area_id).owner_id = self.other
        with self.assertRaises(UserError):
            self.guest._payai_action(*args, item=draft['id'], replace=True)
        self.assertEqual(answer.value, {'words': 'Every Tuesday.'})
        self.assertTrue(self.client._payai_action(*args, item=draft['id'], replace=True)['ok'])
        self.assertEqual(answer.value, {'words': 'Review every Monday.'})
        self.assertEqual(answer.state, 'open')
        self.assertTrue(answer._awaiting_confirmation())
        self.assertEqual(answer.revision, draft['revision'] + 1)

    def test_own_typing_keeps_file_proof_but_not_an_old_revision(self):
        self.upload()
        answer = self.client._attach_answer_file(self.question.id, 0, 'Review.txt', b'Review every Monday.')
        draft, = self.ask('fill')['drafts']
        self.assertIn('Review.txt', draft['proof'][0]['name'])
        for day in ('Tuesday', 'Wednesday'):
            self.client._save_answer(self.question.id, answer.revision, 'save', {'words': 'Every %s.' % day})
        with self.assertRaises(UserError):
            self.client._payai_action(self.question.id, draft['revision'], 'use', item=draft['id'], replace=True)
        with self.assertRaises(UserError):
            self.ask('use', item=draft['id'])
        self.assertEqual(answer.value['words'], 'Every Wednesday.')
        self.client._payai_action(self.question.id, answer.revision, 'use', item=draft['id'], replace=True)
        self.assertEqual(answer.value['words'], 'Review every Monday.')
        self.provider.assert_called_once()

    def test_typing_does_not_restore_changed_sources(self):
        self.upload()
        draft, = self.ask('fill')['drafts']
        self.client._collect('files', upload=('Extra.pdf', b'%PDF-1.4\n%%EOF'))
        answer = self.client._save_answer(self.question.id, 0, 'save', {'words': 'Every Tuesday.'})
        with self.assertRaises(UserError):
            self.client._payai_action(self.question.id, answer.revision, 'use', item=draft['id'], replace=True)

    def test_typing_cannot_reuse_a_draft_for_a_changed_question(self):
        self.upload()
        draft, = self.ask('fill')['drafts']
        self.question.name = 'When do you review time off?'
        self.client._save_answer(self.question.id, 0, 'save', {'words': 'Every Friday.'})
        with self.assertRaises(UserError):
            self.ask('drop', item=draft['id'])

    def test_card_warns_about_a_missing_number_without_blocking_use(self):
        self.question.write(dict(shape='choice', name='Do you review leave?'))
        quote = 'Yes. Review leave after 15 days.'
        row = self.client._attach_answer_file(self.question.id, 0, 'Guide.txt', quote.encode())
        self.provider.return_value = json.dumps(dict(requirements=[dict(
            source='document_1', kind='draft', topic='leave', quote=quote,
            statement='Review leave.', payload={'choice': 'Yes'})]))
        draft, = self.ask('fill')['drafts']
        self.assertEqual(draft['warning'], 'The file also mentions 15. Check this before you use it.')
        self.ask('use', item=draft['id'])
        self.assertEqual(row.value['choice'], 'yes')
        self.provider.assert_called_once()

    def test_replacement_refuses_moved_and_locked_answers(self):
        answer = self.client._save_answer(self.question.id, 0, 'save', {'words': 'Every Tuesday.'})
        self.upload()
        draft, = self.ask('fill')['drafts']
        self.admin._save_answer(self.question.id, answer.revision, 'save', {'words': 'Every Wednesday.'})
        plan, person, _, question, row = self.client._answer_for(self.question.id)
        self.assertFalse(plan._payai_drafts(question, person, row))
        with self.assertRaises(UserError):
            self.client._payai_action(self.question.id, draft['revision'], 'use', item=draft['id'], replace=True)
        with self.assertRaises(UserError):
            self.client._payai_action(self.question.id, answer.revision, 'use', item=draft['id'], replace=True)
        draft, = self.ask('fill')['drafts']
        decision = self.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=answer.revision))
        for state in ('pending', 'accepted', 'updated', False):
            decision.decision = state
            answer.released_current = not state
            with self.assertRaises(UserError):
                self.client._payai_action(self.question.id, draft['revision'], 'use', item=draft['id'], replace=True)
            self.assertEqual(answer.value, {'words': 'Every Wednesday.'})
            self.assertEqual(answer.revision, draft['revision'])

    def test_missing_proof_and_changed_answer(self):
        self.upload()
        first, = self.ask('fill')['drafts']
        self.provider.return_value = self.provider.return_value.replace('Monday', 'Thursday')
        self.assertFalse(self.ask('fill')['drafts'])
        with self.assertRaises(UserError):
            self.ask('use', item=first['id'])

    def test_explanation_survives_autosave_but_drafts_do_not(self):
        self.upload()
        reply = self.provider.return_value

        def change(*args):
            self.client._save_answer(self.question.id, 0, 'save', {'words': 'My decision.'})
            return 'Choose the day for each review.'

        self.provider.side_effect = change
        self.assertEqual(self.ask('explain')['text'], 'Choose the day for each review.')
        self.assertEqual(self.ask('explain')['text'], 'Choose the day for each review.')
        self.provider.assert_called_once()

        def change_again(*args):
            self.client._save_answer(self.question.id, 1, 'save', {'words': 'My new decision.'})
            return reply

        self.provider.side_effect = change_again
        self.assertIn('changed', self.ask('fill')['error'])
        self.assertFalse(self.env['pb.cs.line'].search_count([('plan_id', '=', self.plan.id), ('card_draft', '=', True)]))

    def test_builtin_accounts_and_real_names(self):
        public = self.env.ref('base.public_user')
        plan = self.env['pb.cs.plan'].with_company(public.company_id)._admin_plan()
        names = plan._payai_names()
        for key in ('base.public_user', 'base.user_root', 'base.template_portal_user_id', 'base.default_user'):
            builtin = self.env.ref(key, raise_if_not_found=False)
            if builtin and builtin._name == 'res.users':
                self.assertNotIn(builtin.name, names)
        self.assertEqual(plan._payai_masker().clean('Public holiday'), 'Public holiday')
        plan = self.plan
        rates = plan.env.ref('pb_client_setup.q_wf_11')
        self.assertFalse(plan._payai_card(rates, plan.main_contact_id, plan.env['pb.cs.answer'], None)['file_reason'])
        self.env['res.partner'].create(dict(name='Public Example', company_id=plan.company_id.id, active=False))
        masker = plan._payai_masker()
        self.assertIn('Public Example', masker.identities)
        self.assertNotIn('Public', masker.clean('Public Example'))
        self.assertTrue(plan._payai_card(rates, plan.main_contact_id, plan.env['pb.cs.answer'], None)['file_reason'])
        self.assertIn('cannot fill', plan._payai_reason(plan.env.ref('pb_client_setup.q_wf_05'), files=True))
        self.provider.assert_not_called()

    def pending_people(self):
        return self.env['pb.cs.upload'].create(dict(
            plan_id=self.plan.id, kind='people', uploaded_by=self.main.user_id.id,
            state='read', current=True, name='Private people.xlsx',
            rows=[dict(name='Siti Nurhaliza Putri', staff='STAFF789012', email='siti@example.invalid')]))

    def test_pending_and_archived_names_both_paths(self):
        self.pending_people()
        self.env['hr.employee'].with_company(self.company).create(dict(
            name='Nguyễn Thị Mai', company_id=self.company.id, active=False))
        self.env['res.partner'].create(dict(name='Budi Santoso', company_id=self.company.id))
        examples = [unicodedata.normalize('NFD', 'Nguyễn Thị Mai'), 'Nguyễn  Thị Mai', 'Nguyễn\nThị Mai',
                    'Nguyễn\u00a0Thị Mai', 'mai nguyen thi', 'Nguyễn Mai', 'siti putri', 'santoso, budi',
                    'NGUYỄN THỊ HOA', 'Nguyen Thi Hoa', 'SITI PUTRI', 'nurhaliza', 'Rp15000000',
                    'USD 5000', '$1,500', '15 triệu', '1234 5678 9012 3456', '+65 9123 4567',
                    '+91 12345 67890', 'C1234567', '123 456 7890']
        body = ' | '.join(examples)
        self.client._attach_answer_file(self.question.id, 0, 'Rules.txt', body.encode())
        self.provider.return_value = '{"requirements":[]}'
        self.assertIn('Rules.txt', self.ask('fill')['message'])
        self.provider.assert_not_called()
        prose = ('Review the leave policy before the end of every month. ' * 6 + 'Ask siti putri first.')
        self.client._attach_answer_file(self.question.id, 1, 'Guide.txt', prose.encode())
        self.ask('fill')
        sent = json.loads(self.provider.call_args.args[-1][1]['content'])
        masked, = sent['sources'].values()
        self.assertRegex(masked, r'Ask \[person-\d+\] first\.')
        self.assertNotIn('siti', masked)
        self.provider.return_value = 'Check the leave policy.'
        for item in examples:
            if '\n' in item:
                # The follow-up is a single line. Reject before any send.
                self.provider.reset_mock()
                self.assertIn('error', self.ask('follow', item))
                self.provider.assert_not_called()
                continue
            line = 'Please explain how this leave policy works for someone with these details: ' + item
            self.assertIn('text', self.ask('follow', line))
            request = json.loads(self.provider.call_args.args[-1][1]['content'])
            self.assertNotIn(item, request['follow_up'])
            self.assertRegex(request['follow_up'], r'\[(?:(?:name|person)-\d+|amount|number|phone)\]$')
        self.provider.reset_mock()
        for personal in ['Tran Van Nam 15000000, bank 12345678, +62 812 3456 7890, NIK C1234567',
                         'USD 5000, ' * 30]:
            self.assertIn('personal or pay', self.ask('follow', personal)['error'])
        self.provider.assert_not_called()
        policy = 'Do we allow 14 days after 3 months, at 25% from 1 January 2027?'
        self.ask('follow', policy)
        self.assertEqual(json.loads(self.provider.call_args.args[-1][1]['content'])['follow_up'], policy)

    def test_mixed_workbook_on_both_routes(self):
        book, data = Workbook(), BytesIO()
        book.active.append(['Name', 'Bank account', 'Salary'])
        book.active.append(['Jono bin Teru', 376185, 850000])
        book.active.append(['Talu', 482936, 3500])
        book.active.append(['rivo', 420193, 4200])
        book.active.append(['Roe', 371852, '5,250.00'])
        book.active.append(['Hazel Reed', 693141, 925000])
        book.create_sheet('Policy').append(['Review every Monday.'])
        book.create_sheet('Note').append(['Your contact is Perin in Human Resources.'])
        book.save(data)
        book.close()
        self.client._collect('files', upload=('Guide.xlsx', data.getvalue()))
        self.provider.return_value = '{"requirements":[]}'
        for read, field in [(lambda: self.ask('fill'), 'message'), (self.client._read_collection, 'warning')]:
            result = read()
            self.assertIn('Guide.xlsx, Sheet Sheet', result[field])
            self.assertNotIn('Sheet Note', result[field])
            self.assertIsInstance(self.provider.call_args.args[-1], ReadingRequest)
            sent = json.loads(self.provider.call_args.args[-1][1]['content'])
            self.assertEqual(list(sent['sources']), ['document_1'])
            safe = sent['sources']['document_1']
            self.assertIn('Review every Monday.', safe)
            self.assertIn('Your contact is [name-', safe)
            self.assertNotRegex(safe, 'Perin|Hazel|376185|850000')
            if field == 'warning':
                self.assertTrue(all(re.fullmatch(r'question_\d+', k) for k in sent['targets']))
                self.assertEqual(list(sent['areas']), [str(i+1) for i in range(len(sent['areas']))])
        self.assertEqual(self.provider.call_count, 2)
        plan, person = self.client._document_actor()
        self.assertIn('Guide.xlsx', str(plan._read_status(person)['private_warnings']))

    def test_typed_questions_before_dispatch(self):
        for question in ['Jam kerja 08.00 - 17.00?', 'What is Severance Pay?', 'Is Christmas Day a holiday?']:
            self.assertIn('text', self.ask('follow', question))
            self.assertEqual(json.loads(self.provider.call_args.args[-1][1]['content'])['follow_up'], question)
        for question in ['Teru earns 3500 a month here, what applies?',
                         'Gaji karyawan saya Tala Rp. 850.000 per minggu', 'Hazel Reed gets 925000 a month']:
            self.assertIn('text', self.ask('follow', question))
            request = self.provider.call_args.args[-1]
            self.assertIsInstance(request, ReadingRequest)
            self.assertNotRegex(request[1]['content'], 'Teru|3500|Tala|850|Hazel|925000')
        self.assertEqual(self.provider.call_count, 6)

    def test_changed_during_extraction_never_sends(self):
        self.upload()

        def change(*args):
            self.client._save_answer(self.question.id, 0, 'save', {'words': 'New rule.'})
            return 'An old rule.'

        with patch.object(type(self.plan), '_source_text', side_effect=change):
            self.assertIn('changed', self.ask('fill')['error'])
        self.provider.assert_not_called()
        self.assertEqual(self.plan._payai_usage()[0], 0)

    def test_people_band_changes_cache(self):
        with patch.object(type(self.plan), '_payai_people_band', side_effect=['1–50', '1–50', '51–200']):
            for _ in range(3):
                self.ask('explain')
        self.assertEqual([json.loads(c.args[-1][1]['content'])['people']
                          for c in self.provider.call_args_list], ['1–50', '51–200'])

    def test_own_file_first_and_size_notice(self):
        self.client._collect('files', upload=('Handbook.docx', self.large_handbook()))
        row = self.client._attach_answer_file(self.question.id, 0, 'Rule.txt', b'rule ' * 1000)
        self.provider.return_value = '{"requirements":[]}'
        result = self.ask('fill')
        self.assertTrue(result['message'].startswith('PayAI found no answer.'))
        self.assertIn('Handbook.docx (too long)', result['message'])
        self.assertEqual(list(json.loads(self.provider.call_args.args[-1][1]['content'])['sources']),
                         ['document_1'])
        self.provider.return_value = json.dumps(dict(requirements=[dict(
            source='document_1', kind='draft', topic='leave', quote='This is not in the file.',
            statement='Check the date.', payload={})]))
        refused = self.ask('fill')
        self.assertFalse(refused['drafts'])
        self.assertEqual(refused['message'], result['message'])

    @staticmethod
    def large_handbook():
        from zipfile import ZipFile
        data = BytesIO()
        with ZipFile(data, 'w') as archive:
            archive.writestr('word/document.xml',
                '<w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:t>'
                + 'policy ' * 11143 + '</w:t></w:p>')
        return data.getvalue()

    def test_list_name_restored_amount_explained(self):
        self.question.write(dict(shape='list', answer_hint='Reviewer'))
        self.pending_people()
        row = self.client._attach_answer_file(self.question.id, 0, 'Rule.txt', b'Check the document with the reviewer before the end of each month. ' * 5
                                               + b'Our reviewer is siti putri. The total is USD 5000.')
        for token in ['[person-1]', '[amount]']:
            self.provider.return_value = json.dumps(dict(requirements=[dict(
                source='document_1', kind='draft', topic='review',
                quote=('Our reviewer is ' if token.startswith('[person') else 'The total is ') + token + '.',
                statement='Check the reviewer.', payload={'rows': [{'Reviewer': token}]})]))
            result = self.ask('fill')
            if token == '[amount]':
                self.assertFalse(result['drafts'])
                self.assertIn('hid an amount', result['message'])
            else:
                draft, = result['drafts']
                line = self.env['pb.cs.line'].browse(draft['id'])
                self.assertEqual(line.proposal['rows'], [{'0': 'siti putri'}])
                self.assertEqual(draft['proof'][0]['quote'], 'Our reviewer is siti putri.')

    def test_bank_fill_formats(self):
        from ..models.reader import validated
        if 'pb.leave.setup' in self.env:
            self.company.country_id = self.env.ref('base.in')
            self.plan.env['pb.leave.setup'].save_kind(0, dict(
                name='Factory break', counted=True, unit='day', pay='paid', funding='employer',
                earning='monthly', days_per_year=12, earn_from='2025-01-01',
                hr_only=False, backdate_ok=False, backdate_alert=True, document=False))
        masker = self.plan._payai_masker()
        offered = set()

        def example(node):
            if isinstance(node, list):
                return [example(node[0])]
            if 'options' in node:
                options = node['options']
                return 'Factory break' if 'Factory break' in options else options[0]
            if node.get('type') == 'text':
                return 'office'
            if node.get('type') == 'number':
                return max(node.get('min', 0), min(2, node.get('max', 2)))
            return {label: example(field) for label, field in node.items()}

        for question in self.plan.env['pb.cs.question'].search([]):
            with self.subTest(question=question.bank_key):
                shape = self.plan._card_format(question)
                if not shape:
                    continue
                request = shape.request('English', {}, masker)
                if question.bank_key == 'WF-16':
                    # This retired editor has a column label that is a given name.
                    self.assertTrue(question.retired_into)
                    self.assertIsNone(request)
                    continue
                self.assertTrue(request)
                offered.add(question.bank_key)
                raw = example(request['format'])
                if 'rows' in raw:
                    quote = 'We use this rule\n' + ' | '.join(raw['rows'][0].values())
                elif raw.keys() == {'kind', 'Days each year'}:
                    # Leave days are only accepted beside their own leave type.
                    quote = 'We use this rule\n%s | %s' % (raw['kind'], raw['Days each year'])
                else:
                    quote = 'We use this rule ' + json.dumps(raw, ensure_ascii=False)
                text, mapping = masker.prepare(quote)
                request['sources']['document_1'] = text
                reply = dict(source='document_1', quote=text, statement='Check this rule.',
                             kind='draft', topic='answer', payload=example(request['format']))
                checked, = validated(json.dumps(dict(requirements=[reply])), {
                    'document_1': dict(text=quote, safe=text, mapping=mapping)})
                self.assertTrue(shape.decode(checked['payload'], checked['quote']), request['format'])
                self.assertFalse(shape.decode(dict(raw, unexpected=True), quote))
        self.assertIn(self.question.bank_key, offered)
        self.assertNotIn('WF-07', offered)
        if 'pb.leave.setup' in self.env:
            self.assertIn('LV-07', offered)
        self.provider.assert_not_called()

    def test_editor_with_automatic_rows_is_explain_only(self):
        q = self.plan.env.ref('pb_client_setup.q_wf_07')
        self.assertFalse(self.plan._card_format(q))
        card = self.plan._payai_card(q, self.main, self.env['pb.cs.answer'], None)
        self.assertIn('cannot fill', card['file_reason'])
        self.provider.assert_not_called()

    def test_rejected_replies_still_cost_one_read(self):
        self.upload()
        for used, (action, reply) in enumerate([('explain', '<tag>'), ('follow', '{text}'),
                                                 ('fill', 'no JSON')], 1):
            self.provider.return_value = reply
            self.assertIn('used one read', self.ask(action, 'How?')['error'])
            self.assertEqual(self.plan._payai_usage()[0], used)
        self.provider.side_effect = TimeoutError
        self.assertIn('still have your read', self.ask('fill')['error'])
        self.assertEqual(self.plan._payai_usage()[0], 3)

    def test_team_limits_contacts_and_other_company(self):
        self.plan.area_ids.filtered(lambda a: a.area_id == self.question.area_id).owner_id = self.other
        other_plan = self.env['pb.cs.plan'].with_company(
            self.env['res.company'].create({'name': 'Cedar Glass Works'}))._admin_plan()
        with patch.object(type(self.plan), '_team_notify') as notify:
            last = 0
            for i in range(10):
                self.assertTrue(self.ask('ask', 'Please explain day %s.' % i, last)['ok'])
                last = self.plan._team_events(self.question, self.main)[-1].id
            notify.assert_called_once()
            q = self.env.ref('pb_client_setup.q_ws_01')
            self.assertIn('10 messages', self.client._payai_action(q.id, 0, 'ask', 'One more?')['error'])
            self.assertEqual(len(self.plan._team_events(self.question, self.main)), 10)
            plan, other, _, question, answer = self.guest._answer_for(self.question.id)
            self.assertFalse(plan._payai_card(question, other, answer, None)['messages'])
            with self.assertRaises(UserError):
                self.guest._payai_action(question.id, answer.revision, 'ask', 'Reply?', last)
            self.guest._payai_action(question.id, answer.revision, 'ask', 'A different question.')
            self.assertEqual(notify.call_count, 2)
            self.assertEqual(len(plan._team_events(question, other)), 1)
            with self.assertRaises(UserError):
                self.env['pb.cs.plan'].with_company(other_plan.company_id).answer_payai_message(last, 'Wrong company')
            other_line = self.env['pb.cs.line'].create(dict(
                plan_id=other_plan.id, area_id=question.area_id.id, author_id=self.env.uid,
                statement='Other site', source='files', quote='Private', kind='manual',
                card_draft=True, from_question_id=question.id))
            with self.assertRaises(UserError):
                self.ask('use', item=other_line.id)
        self.provider.assert_not_called()

    def test_company_day_and_reader_time(self):
        self.company.resource_calendar_id.tz = 'Asia/Jakarta'
        self.main.user_id.tz = 'Asia/Singapore'
        instant = datetime(2027, 1, 1, 17, 29, 6)
        with patch.object(fields.Datetime, 'now', return_value=instant):
            self.assertEqual(self.plan._payai_day(), date(2027, 1, 2))
            plan, _ = self.client._answer_actor()
            self.assertEqual(plan._payai_when(instant), '2 Jan 2027, 1:29 am')
            self.assertEqual(plan._payai_log(self.question, 'explain', 'cached').day, date(2027, 1, 2))

    def test_saved_explanation_at_limit(self):
        self.admin.save_payai_settings(dict(self.plan._payai_settings(), setup=1))
        self.assertEqual(self.ask('explain'), self.ask('explain'))
        plan, person, _, question, answer = self.client._answer_for(self.question.id)
        card = plan._payai_card(question, person, answer, None)
        self.assertIn('tomorrow', card['reason'])
        self.assertEqual(card['saved'], 'Choose a weekday.')
        self.assertIn('0', card['remaining'])
        self.assertIn('error', self.ask('follow', 'Why?'))
        self.provider.assert_called_once()

    def test_file_cache_tracks_version_and_people(self):
        self.upload()
        model = type(self.plan)
        with patch.object(model, '_source_text', autospec=True, side_effect=model._source_text) as extract:
            self.ask('fill')
            self.ask('fill')
            self.assertEqual(extract.call_count, 1)
            self.pending_people()
            self.ask('fill')
            self.assertEqual(extract.call_count, 2)
            self.client._attach_answer_file(self.question.id, 0, 'Rule.txt', b'Review every Friday.')
            self.ask('fill')
            self.assertEqual(extract.call_count, 3)

    def test_fallback_history_and_admin_only(self):
        self.assertEqual(self.plan._payai_usage(), (0, 200))
        params = self.env['ir.config_parameter'].sudo()
        params.set_param('pb_client_setup.daily_reads', 7)
        old = self.plan._payai_settings()
        self.assertEqual((old['setup'], old['live'], old['mode']), (7, 7, 'formulas'))
        with self.assertRaises(AccessError):
            self.client.save_payai_settings(old)
        for bad in [dict(mode='raw'), dict(live=-1), dict(setup=True), dict(enabled=1)]:
            with self.assertRaises(UserError):
                self.admin.save_payai_settings(dict(old, **bad))
        saved = self.admin.save_payai_settings(dict(old, setup=12, live=3, mode='hidden'))
        self.assertEqual(saved['history'][0]['by'], self.admin.env.user.name)
        self.assertTrue(saved['history'][0]['at'])
        with self.assertRaises(UserError):
            self.admin.save_payai_settings(old)
        params.set_param('pb_client_setup.daily_reads', 2)
        self.assertEqual(self.plan._remaining_reads(), 12)
        self.assertEqual(self.admin.read_plan()['payai']['values'], saved['values'])
        params.set_param('pb_settings.live', 'yes')
        self.assertEqual(self.plan._remaining_reads(), 3)

    def test_private_questions_can_explain_but_never_read_files(self):
        start_pay_scheme(self.plan)
        self.upload()
        self.provider.return_value = 'Check the rule.'
        checked = []
        for key in ('py_02', 'ws_03', 'ws_19'):
            q = self.env.ref('pb_client_setup.q_' + key)
            if q not in self.plan._question_scope(self.main):
                continue
            checked.append(key)
            self.provider.reset_mock()
            self.assertIn('error', self.client._payai_action(q.id, 0, 'fill'))
            self.provider.assert_not_called()
            for action in ('explain', 'follow'):
                self.assertIn('text', self.client._payai_action(q.id, 0, action, 'What does it mean?'))
                self.assertNotIn('sources', json.loads(self.provider.call_args.args[-1][1]['content']))
            self.assertTrue(self.client._payai_action(q.id, 0, 'usual')['ok'])
        self.assertIn('py_02', checked)

    def test_off_limit_private_and_live(self):
        self.upload()
        for options in [dict(enabled=False), dict(enabled=True, setup=0), dict(enabled=True, setup=5)]:
            self.admin.save_payai_settings(dict(self.plan._payai_settings(), **options))
            self.config.is_active = options.get('setup') != 5
            for action in ('fill', 'explain', 'follow'):
                self.assertIn('error', self.ask(action, 'Why?'))
            self.assertTrue(self.ask('usual')['ok'])
        self.provider.assert_not_called()
        self.config.is_active = True
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'yes')
        self.assertIn('error', self.ask('fill'))
        self.provider.assert_not_called()
        self.question.band = 'later'
        draft, = self.ask('fill')['drafts']
        self.assertIn('Monday', self.ask('use', item=draft['id'])['draft'])
        self.assertFalse(self.client._answer_for(self.question.id)[-1])

    def test_usual_for_another_band_and_refund(self):
        offer = self.plan._usual_choice(self.question, self.env['pb.cs.answer'], self.main)
        self.ask('usual')
        self.client._keep_usual(self.question.area_id.id, [dict(id=self.question.id, token=offer['token'])])
        self.assertEqual(self.client._answer_for(self.question.id)[-1].value['words'], 'Every Friday.')
        self.provider.assert_not_called()
        self.provider.side_effect = TimeoutError
        self.assertIn('error', self.ask('follow', 'Why Friday?'))
        self.assertEqual(self.plan._remaining_reads(), 200)
        self.provider.side_effect = None
        self.ask('explain')
        self.ask('explain')
        self.assertEqual(self.plan._remaining_reads(), 199)
        self.assertIn('1 of 200', self.admin.review_settings()['payai']['usage'])

    def test_team_at_limit_sends_one_generic_notice(self):
        self.admin.save_payai_settings(dict(self.plan._payai_settings(), setup=0))
        self.env['ir.mail_server'].sudo().search([]).write({'active': False})
        server = self.env['ir.mail_server'].sudo().create(dict(
            name='Test only', smtp_host='example.invalid', smtp_debug=False))
        analyst = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Fern Oak', login='fern-oak@example.invalid', email='fern-oak@example.invalid',
            company_id=self.company.id, company_ids=[Command.set(self.company.ids)],
            group_ids=[Command.set(self.env.ref('base.group_user').ids)]))
        self.plan.analyst_id = analyst
        message = 'Please explain the Monday rule.'
        # Never deliver mail, even when an outgoing server is present.
        with patch.object(type(self.env['mail.mail']), 'send') as send:
            self.ask('ask', message)
            with self.assertRaises(UserError):
                self.ask('ask', message)
            notice, = self.env['mail.mail'].sudo().search([('mail_server_id', '=', server.id)])
            self.assertEqual(notice.email_to, analyst.email)
            self.assertNotIn(message, notice.body_html)
            self.assertNotIn(self.main.name, notice.body_html)
            self.assertIn('client-setup-review', notice.body_html)
            send.assert_not_called()
        self.assertEqual(self.plan._payai_usage(), (0, 0))
        self.provider.assert_not_called()

    def test_team_conversation_scope_and_no_outgoing_mail(self):
        self.env['ir.mail_server'].sudo().search([]).write({'active': False})
        self.config.is_active = False
        analyst = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Sage Finch', login='sage-finch@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)], group_ids=[Command.set(self.env.ref('base.group_user').ids)]))
        self.plan.analyst_id = analyst
        domain = [('user_id', '=', analyst.id)]
        activities = self.env['mail.activity'].sudo()
        before = activities.search_count(domain)
        queued = self.env['mail.mail'].sudo().search_count([])
        self.client._attach_answer_file(self.question.id, 0, 'Rules.txt', b'Still here.')
        self.ask('ask', 'Which day should we use?')
        self.assertEqual(self.client._answer_for(self.question.id)[-1].state, 'talk')
        self.assertEqual(activities.search_count(domain), before + 1)
        self.assertEqual(self.env['mail.mail'].sudo().search_count([]), queued)
        thread, = self.admin.read_plan()['payai']['threads']
        self.assertTrue(thread['waiting'])
        self.assertEqual(thread['name'], self.main.name)
        for op in ('ask', 'close', 'follow', 'fill', 'usual', 'explain'):
            with self.assertRaises(AccessError):
                self.guest._payai_action(self.question.id, 1, op, 'Who?', thread['id'])
        with self.assertRaises(AccessError):
            self.client.answer_payai_message(thread['id'], 'Pretend reply')
        reply, = self.admin.answer_payai_message(thread['id'], 'Use the last Friday.')
        self.assertFalse(reply['waiting'])
        with self.assertRaises(UserError):
            self.admin.answer_payai_message(thread['id'], 'Duplicate reply')
        self.ask('ask', 'Every month?', reply['id'])
        follow, = self.admin.review_settings()['payai']['threads']
        reply, = self.admin.answer_payai_message(follow['id'], 'Yes.')
        row = self.client._answer_for(self.question.id)[-1]
        original = row.state, row.revision
        self.ask('close', item=reply['id'])
        self.assertEqual((row.state, row.revision), original)
        self.assertIn('f%s' % row.file_ids.id, self.plan._inventory(self.main, self.question))
        self.assertFalse(self.plan._team_threads())
        self.assertEqual(len(self.plan._team_events(self.question, self.main)), 5)
        self.assertFalse(self.plan._team_events(self.question, self.other))
        self.provider.assert_not_called()


@tagged('post_install', '-at_install')
class TestPayaiHttp(HelpFixture, HttpCase):
    def test_typing_after_fill_and_reloading_keeps_the_same_suggestion(self):
        self.upload()
        self.login_card(self.main)
        args = dict(question=self.question.id, csrf_token=self.csrf, revision=0)
        path = '/client-setup/payai'
        draft, = self.url_open(path, data=dict(args, action='fill')).json()['drafts']
        self.assertFalse(draft['replace'])
        result = self.url_open('/client-setup/answers/save', data=dict(
            args, action='save', has_drafts='1', value=json.dumps({'words': 'Every Friday.'}))).json()
        self.assertEqual(result['card'], dict(ids=[draft['id']], replace=True))
        doc = html.fromstring(self.url_open('/client-setup/answers?question=%s' % self.question.id).content)
        current, = json.loads(doc.xpath('//*[@data-ai-drafts]/@data-initial')[0])
        self.assertEqual(current, dict(draft, replace=True, revision=result['revision']))
        args.update(action='use', item=current['id'], revision=current['revision'])
        self.assertEqual(self.url_open(path, data=args).status_code, 409)
        page = self.url_open(path, data=dict(args, replace='1')).json()['page']
        self.assertIn('Review every Monday.', page)
        self.provider.assert_called_once()

    def login_card(self, contact):
        self.authenticate(None, None)
        login = html.fromstring(self.url_open('/web/login').content)
        self.url_open('/web/login', data=dict(
            login=contact.user_id.login, password=self.password, redirect='/client-setup',
            csrf_token=login.xpath('//input[@name="csrf_token"]/@value')[0]))
        page = html.fromstring(self.url_open('/client-setup/answers').content)
        self.csrf = page.xpath('//input[@name="csrf_token"]/@value')[0]

    def test_card_language_on_regular_and_private_questions(self):
        start_pay_scheme(self.plan)
        self.login_card(self.main)
        private = self.env.ref('pb_client_setup.q_py_02')
        for lang in ('vi_VN', 'id_ID'):
            self.env['res.lang']._activate_lang(lang)
            self.env['ir.module.module']._load_module_terms(['pb_client_setup'], [lang])
            self.url_open('/client-setup/language', data=dict(
                csrf_token=self.csrf, lang=lang, stage='answers', question=self.question.id))
            for question in (self.question, private):
                doc = html.fromstring(self.url_open('/client-setup/answers?question=%s' % question.id).content)
                card, = doc.xpath('//*[@data-payai]')
                text = card.text_content()
                for english in ('In simple words', 'PayAI is reading', 'PayAI draft', 'Use this',
                                'PayAI reads the shared files', 'Fill it from my files', 'Try again',
                                'Ask about this question only', 'PayAI reads left today', 'Replace my answer',
                                'Keep my answer', 'A new explanation uses one read.'):
                    self.assertNotIn(english, text)
                self.assertIn('Dùng nội dung này' if lang == 'vi_VN' else 'Gunakan ini', text)
                self.assertTrue(card.xpath('.//*[@data-ai-action="explain"]'))
                self.assertEqual(bool(card.xpath('.//*[@data-ai-action="fill"]')), question == self.question)
                self.assertFalse(card.xpath('.//*[@class="cs-ai-evidence"]//*[@data-ai-action]'))
        self.provider.assert_not_called()

    def test_card_retries_before_sending(self):
        self.login_card(self.main)
        data = dict(csrf_token=self.csrf, action='explain', question=self.question.id, revision=0)
        model = type(self.plan)
        for error in (SerializationFailure, LockNotAvailable):
            with patch.object(model, '_lock_for_change', side_effect=error) as lock:
                response = self.url_open('/client-setup/payai', data=data)
                self.assertEqual(response.status_code, 409)
                self.assertIn('PayAI is busy', response.json()['error'])
                self.assertEqual(lock.call_count, 2)
                self.provider.assert_not_called()
        with patch.object(model, '_lock_for_change', side_effect=[SerializationFailure(), None, None]):
            response = self.url_open('/client-setup/payai', data=data)
            self.assertEqual(response.status_code, 200)
        self.provider.assert_called_once()

    def test_busy_after_reply_refunds_without_repeating_the_call(self):
        self.login_card(self.main)
        data = dict(csrf_token=self.csrf, action='explain', question=self.question.id, revision=0)
        with patch.object(type(self.plan), '_lock_for_change',
                          side_effect=[None, LockNotAvailable(), SerializationFailure()]) as lock:
            response = self.url_open('/client-setup/payai', data=data)
        self.assertEqual(response.status_code, 409)
        self.assertIn('PayAI is busy', response.json()['error'])
        self.assertEqual(lock.call_count, 3)
        self.provider.assert_called_once()
        self.assertEqual(self.plan._payai_usage()[0], 0)

    def test_off_blocks_legacy_and_guided_routes(self):
        start_pay_scheme(self.plan)
        self.upload()
        self.admin.save_payai_settings(dict(self.plan._payai_settings(), enabled=False))
        self.login_card(self.main)
        for question in [0, self.question.id]:
            response = self.url_open('/client-setup/read', data=dict(
                csrf_token=self.csrf, question=question, revision=0))
            self.assertEqual(response.status_code, 409)
            self.assertIn('not switched on', response.json()['error'])
        payday = self.env.ref('pb_client_setup.q_py_02')
        response = self.url_open('/client-setup/answers/save', data=dict(
            csrf_token=self.csrf, question=payday.id, revision=0, action='pack_read',
            value=json.dumps(dict(words='We pay on day 25.'))))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['pack_view']['failed_read'])
        self.provider.assert_not_called()

    def test_post_only_scoped_and_no_store(self):
        self.login_card(self.main)
        url = '/client-setup/answers?question=%s' % self.question.id
        doc = html.fromstring(self.url_open(url).content)
        card, = doc.xpath('//*[@data-payai]')
        self.assertEqual(card.xpath('.//summary/span/text() | .//summary/text()[normalize-space()]'),
                         ['Explain this question', 'What most companies choose', 'Ask the Payobook team'])
        self.assertIn('uses one read', card.xpath('.//*[@data-ai-explain]/summary')[0].text_content())
        self.assertTrue(card.xpath('.//*[@data-ai-action="fill"]'))
        self.assertTrue(card.xpath('.//*[@data-ai-keep]'))
        data = dict(csrf_token=self.csrf, action='explain', question=self.question.id, revision=0)
        response = self.url_open('/client-setup/payai', data=data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['text'], 'Choose a weekday.')
        self.assertIn('no-store', response.headers['Cache-Control'])
        self.assertNotEqual(self.url_open('/client-setup/payai', allow_redirects=False).status_code, 200)
        self.assertIn(self.url_open('/client-setup/payai', data=dict(data, csrf_token='bad')).status_code, (400, 403))
        self.assertEqual(self.url_open('/client-setup/payai', data=dict(data, action='apply')).status_code, 403)
        self.login_card(self.other)
        self.assertEqual(self.url_open(url).status_code, 403)
        self.assertEqual(self.url_open('/client-setup/payai', data=dict(
            data, csrf_token=self.csrf, action='follow', text='Why?')).status_code, 403)
        self.provider.assert_called_once()


@tagged('post_install', '-at_install')
class TestPayaiReservation(BaseCase):
    """A second request runs while the first is inside its fake provider.

    Real cursors are necessary here. Only use the disposable database test suite.
    No artificial sleeps, no commit on a TransactionCase cursor.
    """

    def test_last_read_and_unlocked_plan(self):
        registry = Registry(get_db_name())
        with registry.cursor() as cr:
            env = api.Environment(cr, SUPERUSER_ID, {})
            # Use an existing company. Creating one also creates approval
            # bindings and other records that a test must not try to delete.
            company_id = env.company.id
            plan = env['pb.cs.plan'].search([('company_id', '=', company_id)], limit=1)
            created = not plan
            if created:
                plan = env['pb.cs.plan'].create({'company_id': company_id})
            plan_id = plan.id
            qid = env['pb.cs.question'].create(dict(
                area_id=env.ref('pb_client_setup.area_plat').id, bank_key='TEST-' + token_urlsafe(12),
                name='Which day?', detail='Choose a weekday.', example='Monday.', shape='words')).id
            baseline = plan._payai_usage()[0]
        context = dict(allowed_company_ids=[company_id], lang='en_US')
        logs, extracted = [], []
        model = registry['pb.cs.plan']
        original_log = model._payai_log

        def audit(plan, *args, **kwargs):
            row = original_log(plan, *args, **kwargs)
            logs.append(row.id)
            return row

        def cleanup():
            with registry.cursor() as cr:
                env = api.Environment(cr, SUPERUSER_ID, {})
                env['pb.cs.read'].search([('id', 'in', logs), ('plan_id', '=', plan_id)]).unlink()
                env['pb.cs.question'].browse(qid).unlink()
                if created:
                    env['pb.cs.plan'].browse(plan_id).unlink()

        self.addCleanup(cleanup)

        def scope(plan, person, **kwargs):
            return plan.env['pb.cs.question'].browse(qid)

        def inventory(plan, *args, **kwargs):
            source = plan.env['pb.cs.source'].new({'name': 'Rule.txt'})
            return {'s1': (source, 'files', 1)}

        def extract(*args):
            with registry.cursor() as cr:
                cr.execute('SELECT id FROM pb_cs_plan WHERE id = %s FOR UPDATE NOWAIT', [plan_id])
                extracted.append(cr.fetchone()[0])
            return 'Choose an address.'

        # Capture exceptions in the second transaction outside the provider:
        # a provider exception normally becomes a friendly failure.
        second, issues = [], []

        def while_reading(*args):
            if provider.call_count != 1:
                issues.append('The second request wrongly reached the provider.')
                return None
            try:
                with registry.cursor() as cr:
                    cr.execute('SELECT id FROM pb_cs_plan WHERE id = %s FOR UPDATE NOWAIT', [plan_id])
                    self.assertEqual(cr.fetchone()[0], plan_id)
                    service = api.Environment(cr, SUPERUSER_ID, context)['pb.cs.plan']
                    second.append(service._payai_action(qid, 0, 'follow', 'Why?'))
            except Exception as exc:
                issues.append(exc)
            return '{"requirements":[]}'

        settings = dict(version=0, enabled=True, mode='formulas', setup=baseline + 1, live=1)
        with (patch.object(model, '_is_live', return_value=False),
              patch.object(model, '_payai_settings', return_value=settings),
              patch.object(model, '_question_scope', scope),
              patch.object(model, '_inventory', inventory),
              patch.object(model, '_source_text', side_effect=extract),
              patch.object(model, '_merge_reading', return_value=[]),
              patch.object(model, '_payai_log', audit),
              patch.object(model, '_connection', return_value=True),
              patch.object(model, '_reading_model', return_value='fake'),
              patch.object(model, '_request_reading', side_effect=while_reading) as provider,
              registry.cursor() as cr):
            service = api.Environment(cr, SUPERUSER_ID, context)['pb.cs.plan']
            result = service._payai_transaction(lambda reader: reader._payai_action(qid, 0, 'fill'))
            self.assertEqual(extracted, [plan_id])
            self.assertFalse(issues, issues)
            self.assertEqual(result['drafts'], [])
            self.assertIn('error', second[0])
            provider.assert_called_once()
            self.assertEqual(service.browse(plan_id)._payai_usage(), (baseline + 1, baseline + 1))
