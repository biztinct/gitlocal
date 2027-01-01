"""Question help through the real client and staff gates, with a fake provider."""
import json
import unicodedata
from io import BytesIO
from secrets import token_urlsafe
from unittest.mock import patch

from lxml import html
from openpyxl import Workbook

from odoo import Command, api, SUPERUSER_ID
from odoo.exceptions import AccessError, UserError
from odoo.modules.registry import Registry
from odoo.tests import BaseCase, HttpCase, tagged, TransactionCase
from odoo.tests.common import get_db_name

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
            source='s%s' % source.id, target=self.question.bank_key, kind='draft', topic='leave',
            quote='Review every Monday.', statement='Review on Monday.', payload={})]))
        return source


@tagged('post_install', '-at_install')
class TestPayai(HelpFixture, TransactionCase):
    def test_cache_scope_language_and_no_follow_up_retention(self):
        self.client._save_answer(self.question.id, 0, 'save', {'words': 'Secret answer about lunch.'})
        self.client._attach_answer_file(self.question.id, 1, 'Secret file.txt', b'No file in explanations.')
        self.provider.return_value = 'easy ' * 103
        first = self.ask('explain')
        self.assertEqual(len(first['text'].split()), 90)
        self.assertEqual(self.ask('explain'), first)
        self.provider.assert_called_once()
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
        draft, = self.ask('fill')['drafts']
        sent = str(self.provider.call_args)
        self.assertEqual(json.loads(self.provider.call_args.args[-1][1]['content']), {
            'language': 'English', 'areas': {str(self.question.area_id.id): self.question.area_id.name},
            'targets': {'TEST-HELP': {'question': self.question.name, 'rows': {'0': 'Your answer'}}},
            'focus': {'question': self.question.name, 'target': 'TEST-HELP', 'fields': []},
            'sources': {'f%s' % own.file_ids.id: 'Head Office only.',
                        's%s' % handbook.id: 'Review every Monday.'}})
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

    def test_missing_proof_and_changed_answer(self):
        self.upload()
        first, = self.ask('fill')['drafts']
        self.provider.return_value = self.provider.return_value.replace('Monday', 'Thursday')
        self.assertFalse(self.ask('fill')['drafts'])
        with self.assertRaises(UserError):
            self.ask('use', item=first['id'])

        def change(*args):
            self.client._save_answer(self.question.id, 0, 'save', {'words': 'My decision.'})
            return 'A stale explanation.'

        self.provider.side_effect = change
        self.assertIn('changed', self.ask('explain')['error'])
        self.assertFalse(self.env['pb.cs.read'].search_count([
            ('plan_id', '=', self.plan.id), ('cache_key', '!=', False)]))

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
        self.ask('fill')
        sent = json.loads(self.provider.call_args.args[-1][1]['content'])
        masked, = sent['sources'].values()
        for token in masked.split(' | '):
            self.assertRegex(token, r'^\[(?:person-\d+|amount|number|phone)\]$')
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
            self.assertRegex(request['follow_up'], r'\[(?:person-\d+|amount|number|phone)\]$')
        self.provider.reset_mock()
        for personal in ['Tran Van Nam 15000000, bank 12345678, +62 812 3456 7890, NIK C1234567',
                         'USD 5000, ' * 30]:
            self.assertIn('personal or pay', self.ask('follow', personal)['error'])
        self.provider.assert_not_called()
        policy = 'Do we allow 14 days after 3 months, at 25% from 1 January 2027?'
        self.ask('follow', policy)
        self.assertEqual(json.loads(self.provider.call_args.args[-1][1]['content'])['follow_up'], policy)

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
        self.assertIn('Handbook.docx (too long)', result['message'])
        self.assertEqual(list(json.loads(self.provider.call_args.args[-1][1]['content'])['sources']),
                         ['f%s' % row.file_ids.id])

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
        row = self.client._attach_answer_file(self.question.id, 0, 'Rule.txt', b'siti putri | USD 5000')
        for token in ['[person-1]', '[amount]']:
            self.provider.return_value = json.dumps(dict(requirements=[dict(
                source='f%s' % row.file_ids.id, target=self.question.bank_key, kind='draft', topic='review',
                quote=token, statement='Check the reviewer.', payload={'rows': [{'0': token}]})]))
            result = self.ask('fill')
            if token == '[amount]':
                self.assertFalse(result['drafts'])
                self.assertIn('hid an amount', result['message'])
            else:
                draft, = result['drafts']
                line = self.env['pb.cs.line'].browse(draft['id'])
                self.assertEqual(line.proposal['rows'], [{'0': 'siti putri'}])
                self.assertEqual(draft['proof'][0]['quote'], 'siti putri')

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
                self.ask('ask', 'Please explain day %s.' % i, last)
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
    def login_card(self, contact):
        self.authenticate(None, None)
        login = html.fromstring(self.url_open('/web/login').content)
        self.url_open('/web/login', data=dict(
            login=contact.user_id.login, password=self.password, redirect='/client-setup',
            csrf_token=login.xpath('//input[@name="csrf_token"]/@value')[0]))
        page = html.fromstring(self.url_open('/client-setup/answers').content)
        self.csrf = page.xpath('//input[@name="csrf_token"]/@value')[0]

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
        self.assertEqual(card.xpath('.//summary/text()'),
                         ['Explain this question', 'What most companies choose', 'Ask the Payobook team'])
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

        def scope(plan, person):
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
