from io import BytesIO
from zipfile import ZipFile

from lxml import etree
from PIL import Image

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..controllers.requirements import word_document

from .common import plain_section, start_pay_scheme


@tagged('post_install', '-at_install')
class TestDocument(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.company = cls.env['res.company'].create({'name': 'Maple Lake Workshop'})
        cls.admin = cls.env['pb.cs.plan'].with_company(cls.company)
        cls.plan = cls.admin._admin_plan()
        start_pay_scheme(cls.plan)
        contacts = cls.env['pb.cs.contact']
        for name in ['Maple Lake', 'Lake Ash']:
            login = name.replace(' ', '-').lower() + '@example.invalid'
            user = cls.env['res.users'].with_context(no_reset_password=True).create({
                'name': name, 'login': login, 'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)],
                'group_ids': [Command.set(cls.env.ref('pb_client_setup.group_cs_client').ids)]})
            contacts |= contacts.create({'plan_id': cls.plan.id, 'name': name, 'email': login, 'user_id': user.id})
        cls.main, cls.other = contacts
        cls.plan.main_contact_id = cls.main
        cls.plan.area_ids.filtered('enabled').owner_id = cls.main
        cls.client = cls.env['pb.cs.plan'].with_user(cls.main.user_id)
        cls.guest = cls.env['pb.cs.plan'].with_user(cls.other.user_id)
        cls.area = cls.env.ref('pb_client_setup.area_pay').id
        cls.zalo = 'chat-%s' % cls.env.ref('pb_client_setup.chat_zalo').id

    def doc(self, actor=None):
        service = self.client if actor is None else actor
        return service._document(*service._document_actor())

    def add(self, text='Receipts for claims over 500.', kind='todo'):
        self.client._change_document('add', self.doc()['token'], statement=text, area=self.area,
                                      source=self.zalo, kind=kind)
        return self.doc()['lines'][-1]

    def test_private_answers_and_files_stay_out_of_reading(self):
        self.plan.area_ids.filtered(lambda r: r.area_id in self.plan._stage_eight_areas()).write(
            dict(enabled=True, owner_id=self.main.id))
        for code in ('ws_19', 'ws_09', 'cm_09', 'hi_01', 'le_13', 'in_06'):
            q = self.plan.env.ref('pb_client_setup.q_' + code)
            if q._pack() and not q._pack().available():
                continue  # Optional app. Its questions are deferred on this database.
            answer = self.client._attach_answer_file(q.id, 0, 'private.txt', b'Example only')
            self.client._save_answer(q.id, answer.revision, 'clarify', {'words': 'Keep this here'})
            self.assertFalse(self.plan._inventory(self.main, q))
            self.assertNotIn(q.bank_key, self.plan._targets(self.main))
            self.assertTrue(self.plan._inventory(self.main, q, lookup=True))
            with self._reader([]) as provider:
                with self.assertRaisesRegex(UserError, 'Add a file, message or note first'):
                    self.client._read_collection(q.id, answer.revision)
                provider.assert_not_called()
        self.assertFalse(self.plan._inventory(self.main))

    def test_passwords_refused_before_saving(self):
        q = self.env.ref('pb_client_setup.q_ws_19')
        self.plan.area_ids.filtered(lambda r: r.area_id == q.area_id).write(dict(enabled=True, owner_id=self.main.id))
        for upload in (lambda: self.client._attach_answer_file(q.id, 0, 'Password - hunter2.pdf', b'%PDF-1.4'),
                       lambda: self.client._collect('files', upload=('Password - hunter2.pdf', b'%PDF-1.4'))):
            with self.assertRaisesRegex(UserError, 'Remove the password or key'):
                upload()
        for action, payload in [('save', {'rows': [{'0': 'Password: example9'}]}),
                                ('save', {'rows': [{'0': 'Email', '1': 'Password: hunter2x'}]}),
                                ('clarify', {'words': 'API key = example9'})]:
            with self.assertRaisesRegex(UserError, 'Remove the password or key'):
                self.client._save_answer(q.id, 0, action, payload)
        self.assertFalse(self.env['pb.cs.answer'].search_count([
            ('plan_id', '=', self.plan.id), ('question_id', '=', q.id)]))

    def test_history_files_are_only_for_this_plans_administrator(self):
        for key in ('ws_14', 'cm_07'):
            q = self.env.ref('pb_client_setup.q_' + key)
            self.plan.area_ids.filtered(lambda r: r.area_id == q.area_id).write(dict(enabled=True, owner_id=self.main.id))
            answer = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=q.id, state='answered'))
            attachment = self.env['ir.attachment'].create(dict(
                name=key + '.pdf', raw=b'%PDF-1.4', res_model=answer._name, res_id=answer.id))
            item = self.env['pb.cs.answer.file'].create(dict(
                answer_id=answer.id, attachment_id=attachment.id, name=attachment.name, added_by=self.main.user_id.id))
            history = self.admin.review_settings()['later']
            row = next(r for r in history if r.get('history_key') == 'answer-%s' % answer.id)
            self.assertEqual(row['files'], [dict(id=item.id, name=attachment.name)])
            self.assertEqual(self.admin._topic_file(item.id).id, attachment.id)
            self.assertNotIn(item, self.plan._topic_files(False))
            for actor in (self.client, self.guest, self.env['pb.cs.plan']):
                with self.assertRaises(AccessError):
                    actor._topic_file(item.id)

    def test_t2_files_messages_and_isolation(self):
        pdf = self.client._collect('files', upload=('demo.pdf', b'%PDF-1.4\n%%EOF'))
        self.assertFalse(pdf.attachment_id.public)
        self.assertEqual(self.admin._source_file(pdf.id).attachment_id.raw, b'%PDF-1.4\n%%EOF')
        for service in (self.guest, self.env['pb.cs.plan']):
            with self.assertRaises(AccessError):
                service._source_file(pdf.id)
        with self.assertRaises(UserError):
            self.client._collect('files', upload=('large.pdf', b'%PDF-' + b'x' * (10 * 1024 * 1024)))
        with self.assertRaises(UserError):
            self.client._collect('files', upload=('demo.pdf', b'<script>bad</script>'))
        self.client._collect(self.zalo, 'Jun', '2026-08-02', 'Message two')
        self.client._collect(self.zalo, 'Fern', '2026-08-01', 'Message one')
        items = self.env['pb.cs.source'].search([('plan_id', '=', self.plan.id), ('kind', '=', self.zalo)])
        self.assertEqual(items.mapped('body'), ['Message one', 'Message two'])
        teams = self.env['pb.cs.channel'].create({'name': 'Teams'})
        self.client._collect('chat-%d' % teams.id, 'Sam', body='A third message')

    def test_page_edit_markup_and_picture(self):
        image = BytesIO()
        Image.new('RGB', (5, 5)).save(image, 'PNG')
        picture = self.client._collect('picture', upload=('fern.png', image.getvalue()))
        html = '<h2 onclick="bad()">Tea</h2><ul><li><b>Mint</b></li></ul><script>bad()</script>'
        html += '<img src="/client-setup/source?item=%s"/>' % picture.id
        page = self.client._collect('call', 'Team', body=html)
        self.assertNotIn('bad()', page.body)
        self.assertIn('<h2>Tea</h2><ul><li><b>Mint</b></li></ul>', page.body)
        self.assertIn('src="/client-setup/source?', page.body)
        self.admin._collect('call', 'Meeting', body=html, item=page.id, revision=1)
        with self.assertRaises(UserError):
            self.client._collect('call', 'Team', item=page.id, revision=1)
        with self.assertRaises(AccessError):
            self.guest._collect('note', 'Private', body=html)
        with self.assertRaises(UserError):
            self.client._collect('note', 'Picture', body='<img src="https://example.invalid">')

    def test_t7_t9_receipt_edit_drop_and_review(self):
        row = self.add()
        self.assertEqual(row['number'], 'R-01')
        doc = self.doc()
        review = self.admin.review_settings()
        self.assertEqual(review['rows'][0]['kind'], 'todo')
        self.admin.change_review(review['token'], 'todo', review['rows'][0]['id'], 'planned')
        self.assertEqual(self.admin.review_settings()['rows'][0]['todo'], 'planned')
        self.client._change_document('edit', doc['token'], row['number'], 'Receipts above 600.')
        updated = self.doc()['lines'][0]
        self.assertEqual(updated['quote'], row['statement'])
        self.assertEqual(updated['number'], row['number'])
        self.assertTrue(updated['edited'])
        with self.assertRaises(UserError):
            self.client._change_document('drop', doc['token'], row['number'])
        self.client._change_document('drop', self.doc()['token'], row['number'])
        self.assertFalse(self.admin.review_settings()['rows'])
        self.assertTrue(self.env['pb.cs.line'].browse(row['entry']).dropped)
        self.assertEqual(self.add()['number'], 'R-02')

    def test_t10_t11_send_confirm_comment_language_and_stale(self):
        self.add('When do we pay?', 'ask')
        self.add('We pay at noon.', 'manual')
        doc = self.doc(self.admin)
        self.assertEqual(doc['sources'][self.zalo], 2)
        self.assertEqual(doc['counts']['ask'], 1)
        self.assertEqual(self.doc(self.guest)['lines'], [])
        token = doc['token']
        self.admin._change_document('send', token)
        self.assertTrue(self.doc()['asks'][0]['sent'])
        with self.assertRaises(UserError):
            self.admin._change_document('send', token)
        self.admin._change_document('share', token)
        with self.assertRaises(AccessError):
            self.admin._change_document('confirm', token)
        self.client.with_context(lang='vi_VN')._change_document('confirm', token)
        self.assertEqual(self.doc(self.admin)['confirmation'], 'confirm')
        self.client._change_document('comment', token, doc['lines'][0]['number'], 'Please check Friday.')
        self.assertEqual(self.doc(self.admin)['confirmation'], 'share')
        self.assertIn('Please check Friday.', self.doc(self.admin)['lines'][0]['comments'][0])
        self.add()
        self.assertFalse(self.doc()['confirmation'])

    def test_staff_warning_is_private_to_review_and_client_resave_keeps_decision(self):
        q = plain_section(self)
        self.plan.area_ids.filtered(lambda area: area.area_id == q.area_id).enabled = True
        answer = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=q.id,
            answered_by=self.env.uid, state='answered', revision=1, sheet_revision=1,
            sheet_filename='Access.xlsx', value=dict(choice='clock', words='')))
        self.admin._save_answer(q.id, answer.revision, 'save', dict(choice='both'))
        review = self.admin.review_settings()
        row = next(r for r in review['rows'] if r['id'] == answer.id)
        self.assertIn('Entered by staff', row['source'])
        doc = self.doc()
        line = next(r for r in doc['lines'] if r['question'] == q.id)
        self.assertEqual(line['origin'], 'Set-up form, ' + answer.answered_by.name)
        with ZipFile(BytesIO(word_document(self.company.name, 'Requirements', doc))) as archive:
            text = ''.join(etree.fromstring(archive.read('word/document.xml')).itertext())
        self.assertIn(line['origin'], text)
        self.assertNotIn('the client has not checked this', text)
        self.assertNotIn('Access.xlsx', text)
        accepted = self.admin.change_review(review['token'], 'accept', answer.id)
        self.admin.change_review(accepted['token'], 'apply', answer.id)
        self.client._attach_answer_file(q.id, answer.revision, 'note.txt', b'Morning staff')
        self.client._save_answer(q.id, answer.revision, 'save', dict(choice='both'))
        self.assertFalse(answer._awaiting_confirmation())
        saved = next(r for r in self.admin.review_settings()['rows'] if r['id'] == answer.id)
        self.assertEqual(saved['kind'], 'updated')
        self.assertFalse(saved.get('individual_only'))

    def test_t12_word_and_long_document(self):
        self.env['pb.cs.line'].create([{'plan_id': self.plan.id, 'source': 'note', 'area_id': self.area,
            'author_id': self.main.user_id.id, 'statement': 'Training <line> & %d' % i,
            'quote': 'Topic %d' % i, 'kind': 'manual'} for i in range(600)])
        doc = self.doc()
        self.assertEqual(len(doc['lines']), 600)
        self.assertEqual(len({r['number'] for r in doc['lines']}), 600)
        with ZipFile(BytesIO(word_document(self.company.name, 'Requirements', doc))) as archive:
            xml = etree.fromstring(archive.read('word/document.xml'))
            self.assertIn('Training <line> & 599', ''.join(xml.itertext()))

    def test_t18_t20_live_and_referral(self):
        q = self.env.ref('pb_client_setup.q_py_02')
        self.client._save_answer(q.id, 0, 'clarify', {'words': 'Private day'})
        self.client._attach_answer_file(q.id, 1, 'private.pdf', b'%PDF-1.4')
        self.assertIn('Private day', self.doc()['lines'][0]['statement'])
        item = self.plan.sudo()._topic_files(self.main)
        self.assertEqual(self.client._topic_file(item.id).name, 'private.pdf')
        self.client._pass_question(q.id, 2, self.other.id, None, None)
        for actor in (self.guest, self.client, self.admin):
            with self.assertRaises(AccessError):
                actor._topic_file(item.id)
        self.assertFalse(self.doc(self.guest)['lines'])
        self.guest._save_answer(q.id, 3, 'save', {'choice': 'last_working'})
        self.assertNotIn('private', str(self.doc(self.guest)['lines']).lower())
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'training')
        with self.assertRaises(UserError):
            self.client._collect('note', 'Live')
        with self.assertRaises(UserError):
            self.add()

    def _reader(self, result):
        from unittest.mock import patch
        import json
        if not self.env['payroll.ai.config'].search_count([('company_id', '=', self.company.id)]):
            self.env['payroll.ai.config'].create({'provider_type': 'ollama', 'company_id': self.company.id,
                                                  'purpose': 'client_setup', 'is_active': True})
        return patch.object(type(self.client), '_request_reading', return_value=json.dumps({'requirements': result}))

    def _proposal(self, source, statement, **values):
        return dict({'topic': 'pay_day', 'kind': 'draft', 'area': self.area, 'source': 's%s' % source.id,
                     'quote': statement, 'statement': statement}, **values)

    def test_read_skips_old_private_notes_and_files_without_sending_them(self):
        note = self.client._collect('note', 'Sign-in rules', body='<p>Use a work password.</p>')
        note.body = '<p>Password: hunter2</p>'  # Saved before the upload checks existed.
        with self._reader([]) as provider:
            result = self.client._read_collection()
            provider.assert_not_called()
        self.assertIn(note.name, result['warning'])
        plan, person = self.client._document_actor()
        self.assertEqual(plan._read_status(person)['skipped_total'], 1)
        from openpyxl import Workbook
        book = Workbook()
        book.active.append(['PIN: 1234'])
        data = BytesIO()
        book.save(data)
        file = self.client._collect('files', upload=('Sign-in.xlsx', data.getvalue()))
        book = Workbook()
        book.active.append(['For questions about refunds, contact the office during working hours.'])
        book.active.append(['Email:hr@company.com'])
        book.active.append(['Pay on Friday.'])
        data = BytesIO()
        book.save(data)
        good = self.client._collect('files', upload=('Handbook.xlsx', data.getvalue()))
        with self._reader([self._proposal(good, 'Pay on Friday.')]) as provider:
            result = self.client._read_collection()
            sent = str(provider.call_args)
        self.assertTrue(result['ids'])
        self.assertIn('Pay on Friday.', sent)
        self.assertIn('Email:[email]', sent)
        self.assertNotIn('hr@company.com', sent)
        status = plan._read_status(person)
        self.assertEqual((status['read_total'], status['skipped_total']), (1, 2))
        for key, title in [('s%s' % note.id, note.name), ('s%s' % file.id, file.name)]:
            self.assertIn(title, result['warning'])
            self.assertIn(title, status['read_sources'][key])
            self.assertIn('password or key', status['read_sources'][key])
        for secret in ('hunter2', 'PIN: 1234'):
            self.assertNotIn(secret, sent + str(result) + str(status['last_read'].skipped))

    def test_read_summary_includes_large_sources_and_marks_skips(self):
        from unittest.mock import patch
        items = [self.client._collect(self.zalo, 'Lee', body=str(n)) for n in range(4)]
        texts = ['x' * 40000, 'y' * 23000, 'z' * 18000, '']
        with self._reader([self._proposal(items[0], 'Missing quote.')]), patch.object(
                type(self.client), '_source_text', side_effect=texts):
            self.client._read_collection()
        plan, person = self.client._document_actor()
        status = plan._read_status(person)
        self.assertEqual((status['read_total'], status['skipped_total']), (2, 2))
        last = status['last_read']
        self.assertEqual((last.suggested, last.verified, last.accepted), (1, 0, 0))
        self.assertEqual(set(e['reason'] for e in last.skipped.values()), {'empty', 'limit'})
        self.assertNotIn('new', status['read_label'])
        self.assertFalse(self.plan._read_status(self.main)['has_read'])
        with self._reader([]) as provider:
            provider.side_effect = TimeoutError()
            self.assertIn('error', self.client._read_collection())
        status = plan._read_status(person)
        self.assertTrue(status['read_failed'])
        self.assertEqual(status['last_read'], last)

    def test_model_routing_and_fallback(self):
        from unittest.mock import patch
        from ..models import reading
        config = self.env['payroll.ai.config'].create(dict(
            provider_type='openai', company_id=self.company.id, purpose='insights',
            model_name='gpt-4o-mini', onboarding_model='gpt-5.4', is_active=True))
        self.client._collect('note', 'Pay', body='Pay on Friday.')
        with patch.object(reading, 'get_provider') as factory:
            factory.return_value.generate_chat.return_value = '{"requirements":[]}'
            for expected in ('gpt-5.4', 'gpt-4o-mini'):
                self.client._read_collection()
                self.assertEqual(factory.call_args.args[1]['model_name'], expected)
                self.assertEqual(config.get_provider_config_dict()['model_name'], 'gpt-4o-mini')
                plan, person = self.client._document_actor()
                self.assertEqual(plan._read_status(person)['last_read'].model_used, expected)
                config.onboarding_model = False

    def test_unreadable_chat_picture_keeps_the_message(self):
        from unittest.mock import patch
        from ..models import reading
        image = BytesIO()
        Image.new('RGB', (5, 5)).save(image, 'PNG')
        self.client._collect(self.zalo, 'Fern', body='Review every Monday.', upload=('rule.png', image.getvalue()))
        for failure in (None, ValueError('unreadable')):
            with self._reader([]) as provider, patch.object(reading, 'file_text', return_value='', side_effect=failure):
                result = self.client._read_collection()
            self.assertIn('could not read the picture', result['warning'])
            self.assertIn('Review every Monday.', provider.call_args.args[-1][1]['content'])
            plan, person = self.client._document_actor()
            self.assertIn('could not read the picture', str(plan._read_status(person)['private_warnings']))

    def test_t8_verbatim_only_and_redaction(self):
        source = self.client._collect('note', 'Pay', body='<p>Send to Maple Lake at maple@example.invalid.</p><p>Pay on Friday.</p>')
        good = self._proposal(source, 'Pay on Friday.')
        bad = self._proposal(source, 'Pay on Fridays.')
        with self._reader([bad, good, dict(good, source='unknown'), dict(good, statement='')]) as provider:
            result = self.client._read_collection()
        prompt = provider.call_args.args[-1][1]['content']
        self.assertNotIn('Maple Lake', prompt)
        self.assertNotIn('maple@example.invalid', prompt)
        self.assertEqual(len(result['ids']), 1)
        rows = self.doc()['lines']
        self.assertEqual(rows[0]['quote'], 'Pay on Friday.')
        self.assertEqual(len(rows[0]['proof']), 1)
        self.assertFalse(self.doc(self.guest)['lines'])

    def test_t9_protect_edited_and_dropped_on_reread(self):
        source = self.client._collect(self.zalo, 'Lou', body='Pay on Friday.')
        p = self._proposal(source, 'Pay on Friday.')
        with self._reader([p]):
            self.client._read_collection()
            row = self.doc()['lines'][0]
            self.client._change_document('edit', self.doc()['token'], row['number'], 'Friday before noon.')
            self.client._read_collection()
            edited = self.doc()['lines'][0]
            self.assertEqual(edited['statement'], 'Friday before noon.')
            self.assertEqual(edited['number'], row['number'])
            self.client._change_document('drop', self.doc()['token'], edited['number'])
            self.client._read_collection()
            self.assertFalse(self.doc()['lines'])

    def test_t10_agreement_conflict_and_send(self):
        left = self.client._collect(self.zalo, 'Lou', body='Pay on Friday.')
        right = self.client._collect('note', 'Pay', body='Pay on Friday.')
        rows = [self._proposal(source, 'Pay on Friday.') for source in (left, right)]
        with self._reader(rows):
            self.client._read_collection()
        doc = self.doc()
        self.assertEqual(len(doc['lines']), 1)
        self.assertEqual(len(doc['lines'][0]['proof']), 2)
        self.assertEqual(doc['sources']['note'], 1)
        self.client._collect('note', 'Pay', body='Pay on Monday.', item=right.id, revision=1)
        rows[1] = self._proposal(right, 'Pay on Monday.')
        with self._reader(rows):
            self.client._read_collection()
        doc = self.doc()
        self.assertEqual(len(doc['asks']), 1)
        self.assertEqual([r['quote'] for r in doc['asks'][0]['proof']], ['Pay on Friday.', 'Pay on Monday.'])
        self.admin._change_document('send', doc['token'])
        self.assertTrue(self.doc()['asks'][0]['sent'])

    def test_t7_requires_a_person_and_an_administrator(self):
        text = 'Pay on the last working day.'
        source = self.client._collect(self.zalo, 'Lou', body=text)
        proposal = self._proposal(source, text, target='PY-02', payload={'choice': 'last_working'}, kind='set')
        with self._reader([proposal]):
            result = self.client._read_collection()
        self.assertFalse(self.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id)]))
        preview = self.doc()['lines'][0]
        self.assertTrue(preview['proposal'])
        self.assertIn('working day', preview['preview'])
        self.assertEqual(self.admin.review_settings()['rows'][0]['kind'], 'manual')
        with self.assertRaises(AccessError):
            self.guest._decide_proposal(result['ids'][0], 1, 'accept')
        self.client._decide_proposal(result['ids'][0], 1, 'accept')
        review = self.admin.review_settings()['rows']
        self.assertEqual(len(review), 1)
        self.assertEqual(review[0]['kind'], 'draft')
        self.assertEqual(self.doc()['lines'][0]['proof'][0]['quote'], text)
        self.assertEqual(self.doc()['lines'][0]['number'], preview['number'])
        # An accepted document proposal is not a confirmed calendar answer.
        dates = self.env.ref('pb_client_setup.q_py_04').with_company(self.company)._pack()
        self.assertNotIn('PY-02', dates._answers(self.company))
        with self.assertRaises(AccessError):
            self.client._decide_proposal(result['ids'][0], 1, 'accept')

    def test_disconnected_failure_budget_and_live(self):
        self.client._collect('call', 'Schedule', body='Pay on Tuesday.')
        with self.assertRaises(UserError):
            self.client._read_collection()
        params = self.env['ir.config_parameter'].sudo()
        params.set_param('pb_client_setup.daily_reads', 1)
        with self._reader([]) as provider:
            provider.side_effect = TimeoutError()
            self.assertTrue(self.client._read_collection().get('error'))
            self.assertEqual(self.plan._remaining_reads(), 1)
            provider.side_effect = None
            self.assertTrue(self.client._read_collection()['ok'])
            with self.assertRaises(UserError):
                self.client._read_collection()
            params.set_param('pb_settings.live', 'yes')
            with self.assertRaises(UserError):
                self.client._read_collection()
            self.assertEqual(provider.call_count, 2)

    def test_wide_workbook_includes_last_rule_or_reports_limit(self):
        from openpyxl import Workbook
        from ..models.reader import WorkbookLimit, workbook_text

        book = Workbook()
        sheet = book.active
        sheet.cell(1, 16000).number_format = '0.00'
        sheet.cell(201, 59, 'Pay on Friday.')
        data = BytesIO()
        book.save(data)
        self.assertIn('Pay on Friday.', workbook_text(data.getvalue()))
        sheet.cell(201, 129, 'Another rule.')
        data = BytesIO()
        book.save(data)
        with self.assertRaises(WorkbookLimit):
            workbook_text(data.getvalue())
        book.close()

    def test_word_file_read_back(self):
        from ..models.reader import file_text
        self.add('Friday is a working day.')
        file = word_document('Training company', 'Requirements', self.doc())
        item = self.client._collect('files', upload=('training.docx', file))
        self.assertIn('Friday is a working day.', file_text(item.attachment_id))

    def test_words_private_after_referral(self):
        q = self.env.ref('pb_client_setup.q_in_16')
        answer = self.client._save_answer(q.id, 0, 'save', {'words': 'Use the back door at noon.'})
        proposal = self._proposal(answer, 'Use the back door at noon.', source_key='own')
        proposal['source'] = 'w%s' % answer.id
        with self._reader([proposal]):
            self.client._read_collection(q.id, answer.revision)
        self.assertTrue(any(line.get('proof') for line in self.doc()['lines']))
        self.client._pass_question(q.id, answer.revision, self.other.id, None, None)
        self.assertFalse(self.doc(self.guest)['lines'])
        self.assertFalse(self.doc()['lines'])

    def test_t9_dropped_line_stays_dropped_even_if_provider_renames_topic(self):
        source = self.client._collect(self.zalo, 'Lou', body='Pay on Friday.')
        rule = self._proposal(source, 'Pay on Friday.')
        with self._reader([rule]):
            self.client._read_collection()
        doc = self.doc()
        self.client._change_document('drop', doc['token'], doc['lines'][0]['number'])
        with self._reader([dict(rule, topic='friday_policy')]):
            self.client._read_collection()
        self.assertFalse(self.doc()['lines'])

    def test_t7_receipt_amount_cannot_become_a_pay_setting(self):
        words = 'A receipt is needed above 500.'
        item = self.client._collect('note', 'Expenses', body=words)
        rule = self._proposal(item, words, kind='set', target='PY-02', payload={'choice': 'last_working'})
        with self._reader([rule]):
            self.client._read_collection()
        self.assertEqual(self.doc()['lines'][0]['kind'], 'todo')
        self.assertEqual(self.admin.review_settings()['rows'][0]['kind'], 'todo')

    def test_t8_missing_source_never_reads_a_screen_example(self):
        with self._reader([]) as provider:
            with self.assertRaises(UserError):
                self.client._read_collection()
            provider.assert_not_called()
        self.client._collect('note', 'Schedule', body='Meet after lunch.')
        with self._reader([{'source': 's0', 'quote': 'Meet after lunch.', 'statement': 'Another request.'}]):
            result = self.client._read_collection()
            self.assertFalse(result['ids'])

    def test_unquoted_late_threshold_does_not_fill_the_answer(self):
        text = 'Arrive late and lose one hour.'
        item = self.client._collect('call', 'Time', body=text)
        rule = self._proposal(item, text, target='WF-07', payload={
            'rows': [{'from': '10', 'to': '', 'who': 'all', 'outcome': 'hour'}]})
        with self._reader([rule]):
            result = self.client._read_collection()
        lines = self.doc()['lines']
        self.assertEqual(len(lines), 1)
        self.assertFalse(lines[0]['proposal'])
        self.client._decide_proposal(result['ids'][0], 1, 'accept')
        self.assertFalse(self.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id)]))

    def test_t20_individual_words_show_only_the_recipients_own_proposal(self):
        q = self.env.ref('pb_client_setup.q_ws_01')
        private = self.client._save_answer(q.id, 0, 'save', {'words': 'Keep this answer private.'})
        self.client._pass_question(q.id, private.revision, self.other.id, None, None)
        text = 'Use the name mint.'
        answer = self.guest._save_answer(q.id, 2, 'save', {'words': text})
        proposal = dict(self._proposal(answer, text, area=q.area_id.id), source='w%s' % answer.id)
        with self._reader([proposal]) as provider:
            result = self.guest._read_collection(q.id, answer.revision)
        self.assertNotIn('Keep this answer private.', str(provider.call_args))
        self.assertNotIn('w%s' % answer.id, self.plan._inventory(self.other))
        self.assertFalse(self.plan._read_status(self.other)['has_read'])
        self.assertTrue(any(row.get('proof') for row in self.doc(self.guest)['lines']))
        self.guest._decide_proposal(result['ids'][0], 1, 'drop')
        self.assertFalse(any(row.get('proof') for row in self.doc(self.guest)['lines']))

    def test_t14_t15_cases(self):
        from ..models.cases import edges
        self.assertIn(9, edges([{'minimum': 10, 'maximum': None}]))
        self.assertIn(10, edges([{'minimum': 10, 'maximum': None}]))
        self.plan.area_ids.write({'enabled': True, 'owner_id': self.main.id})
        with self.assertRaises(AccessError):
            self.guest._check_actor()
        with self.assertRaises(AccessError):
            self.admin._check_actor(change=True)
        self.assertEqual(len(self.plan._check_summary()), 6)
        with self.assertRaisesRegex(UserError, 'sign each area'):
            self.env['pb.settings'].go_live()
        for lang in ('vi_VN', 'id_ID'):
            if lang in dict(self.env['res.lang'].get_installed()):
                translated = self.plan.with_context(lang=lang)._check_page('attendance')
                original = self.plan._check_page('attendance')
                self.assertEqual(translated['token'], original['token'])
                self.assertNotEqual(translated['name'], original['name'])
        for key in self.plan._check_areas():
            page = self.plan._check_page(key)
            self.assertTrue(page['rows'])
            with self.assertRaises(UserError):
                self.client._decide_case(key, page['token'], 'sign')
            for row in page['rows']:
                self.client._decide_case(key, page['token'], 'ok', row['index'])
                with self.assertRaises(UserError):
                    self.client._decide_case(key, page['token'], 'ok', row['index'])
                page = self.plan._check_page(key)
            self.client._decide_case(key, page['token'], 'sign')
        self.assertTrue(self.plan._all_signed())
        page = self.plan._check_page('attendance')
        self.client._decide_case('attendance', page['token'], 'no', 0)
        self.assertFalse(self.plan._all_signed())
        self.assertTrue(self.plan._check_page('attendance')['redo'])
        self.assertTrue(self.plan._check_page('payroll')['signed'])

    def test_past_match_sign_and_change(self):
        self.plan.area_ids.write({'enabled': True, 'owner_id': self.main.id})
        key = 'expenses'

        def page():
            return self.plan._check_page(key, 'past')

        yes = self.company.pb_expense_allow_over
        same, different = ('Yes', 'No') if yes else ('No', 'Yes')
        source = f'Before,Example\n{different},Lake\n{different},Hill\n{same},Sky'.encode()
        with self.assertRaises(AccessError):
            self.guest._past_import(key, page()['token'], raw=source)
        with self.assertRaises(UserError):
            self.client._past_import(key, page()['token'], raw=b'bad')
        for row in self.plan._check_page(key)['rows']:
            self.client._decide_case(key, self.plan._check_page(key)['token'], 'ok', row['index'])
        self.client._decide_case(key, self.plan._check_page(key)['token'], 'sign')
        self.assertTrue(self.plan._check_page(key)['signed'])
        self.client._past_import(key, page()['token'], raw=source)
        self.assertFalse(self.plan._check_page(key)['signed'])
        with self.assertRaises(UserError):
            self.client._past_import(key, page()['token'], mapping=[0, 0])
        self.client._past_import(key, page()['token'], mapping=[1, 0])
        result = page()
        self.assertEqual(result['past']['total'], 3)
        for lang in ('vi_VN', 'id_ID'):
            if lang in dict(self.env['res.lang'].get_installed()):
                translated = self.plan.with_context(lang=lang)._check_page(key, 'past')
                self.assertEqual(translated['token'], result['token'])
                for name in ('rule', 'outcome', 'before'):
                    self.assertNotEqual(translated['rows'][0][name], result['rows'][0][name])
        self.assertEqual(result['past']['same'], 1)
        self.assertEqual(result['past']['sample']['title'], 'Sky')
        self.assertEqual(len(result['rows']), 1)
        self.assertEqual(result['rows'][0]['count'], 2)
        with self.assertRaises(UserError):
            self.client._decide_case(key, result['token'], 'sign', mode='past')
        self.client._decide_case(key, result['token'], 'ok', 0, 'past')
        self.client._decide_case(key, page()['token'], 'sign', mode='past')
        self.assertTrue(page()['signed'])
        self.client._decide_case(key, page()['token'], 'no', 0, 'past')
        self.assertFalse(page()['signed'])
        self.client._past_import(key, page()['token'], raw=f'Example,Before\nSky,{same}'.encode())
        self.client._past_import(key, page()['token'], mapping=[0, 1])
        self.assertFalse(page()['rows'])
        self.client._decide_case(key, page()['token'], 'sign', mode='past')
        self.assertTrue(page()['signed'])
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', True)
        with self.assertRaises(UserError):
            self.client._past_import(key, page()['token'], raw=source)

    def test_past_excel_validation(self):
        from openpyxl import Workbook
        book = Workbook()
        sheet = book.active
        sheet.append(['Example', 'Before'])
        sheet.append(['Maple', 'Yes'])
        stream = BytesIO()
        book.save(stream)
        self.assertEqual(self.plan._past_cells(stream.getvalue())[1], ['Maple', 'Yes'])
        sheet['B2'] = '=1+1'
        stream = BytesIO()
        book.save(stream)
        with self.assertRaises(UserError):
            self.plan._past_cells(stream.getvalue())
        for data in (b'Example,Example\na,b', b'a,b\n' + b'c,d\n'*501, b'PKbad'):
            with self.assertRaises(UserError):
                self.plan._past_cells(data)

    def test_guided_roles_and_hidden_questions(self):
        steps = self.plan._journey('answers', self.other)['steps']
        self.assertEqual([step['label'] for step in steps], ['Start pack', 'My answers', 'Files', 'Review answers'])
        self.assertEqual(len(self.plan._journey('files', self.main)['steps']), 5)
        self.assertEqual(len(self.admin.read_plan()['journey']['steps']), 6)
        q = self.env.ref('pb_client_setup.q_py_02')
        row = self.client._save_answer(q.id, 0, 'save', {'choice': 'last_working'})
        self.admin.change_plan('include_question', q.id, False)
        with self.assertRaises(AccessError):
            self.client._answer_for(q.id)
        self.assertFalse(self.admin.review_settings()['rows'])
        self.admin.change_plan('include_question', q.id, True)
        self.assertEqual(self.client._answer_for(q.id)[-1], row)

    def test_old_overtime_rows_are_history_only(self):
        question = self.env.ref('pb_client_setup.q_wf_15')
        self.assertEqual(question.retired_into, self.env.ref('pb_client_setup.q_wf_13'))
        value = {'rows': [{'0': 'Standard', '1': 'Full blocks', '4': '2027-01-01'}]}
        self.assertIn('Full blocks', question._summary(value))
        with self.assertRaises(AccessError):
            self.client._save_answer(question.id, 0, 'save', value)
        self.assertNotIn(question, self.plan._question_scope(self.main))

    def test_payday_clarification_stays_local(self):
        question = self.env.ref('pb_client_setup.q_py_02')
        answer = self.client._save_answer(question.id, 0, 'clarify', {'words': 'We pay monthly.'})
        with self._reader([]) as provider:
            with self.assertRaisesRegex(UserError, 'Add a file, message or note first'):
                self.client._read_collection(question.id, answer.revision)
            provider.assert_not_called()
        plan, contact = self.client._document_actor()
        self.assertIn('w%s' % answer.id, plan._inventory(contact, question, lookup=True))

    def test_guided_clarification_to_draft_or_todo(self):
        # Use a question that accepts document suggestions from its own notes.
        q = self.env.ref('pb_client_setup.q_wf_01')
        if q._pack().model not in self.env:
            self.skipTest('Workforce setup is optional.')
        self.plan.area_ids.filtered(lambda row: row.area_id == q.area_id).write(
            {'enabled': True, 'owner_id': self.main.id})
        answer = self.client._save_answer(q.id, 0, 'clarify', {'words': 'We have a night shift.'})
        source = 'w%s' % answer.id
        proposal = dict(source=source, quote='We have a night shift.', topic='night_shift',
                        statement='What time does it start?', kind='ask', target='WF-01')
        with self._reader([proposal]) as provider:
            self.client._read_collection(q.id, answer.revision)
            self.assertIn('"focus"', provider.call_args.args[-1][-1]['content'])
        self.assertTrue(any(r['statement'] == 'What time does it start?' for r in self.doc()['asks']))
        shift = 'Night runs from 20:00 to 04:00 with 30 minutes unpaid.'
        text = shift + ' Also print the roster for the canteen.'
        answer = self.client._save_answer(q.id, answer.revision, 'clarify', {'words': text})
        with self.assertRaises(UserError):
            self.client._read_collection(q.id, 1)
        with self.assertRaises(AccessError):
            self.guest._read_collection(q.id, answer.revision)
        payload = dict(rows=[dict(name='Night', start='20:00', end='04:00', break_minutes=30)])
        proposal.update(quote=shift, statement=shift, kind='set', payload=payload)
        extra = dict(source=source, quote='print the roster for the canteen', topic='print_roster',
                     statement='Print the roster for the canteen.', kind='todo')
        with self._reader([proposal, extra]):
            result = self.client._read_collection(q.id, answer.revision)
        lines = self.env['pb.cs.line'].browse(result['ids'])
        draft = lines.filtered('target_id')
        todo = lines.filtered(lambda line: line.kind == 'todo')
        self.assertTrue(todo)
        self.assertFalse(todo.target_id)
        self.assertEqual(draft.target_id, q)
        self.assertFalse(answer.value)
        self.client._decide_proposal(draft.id, draft.revision, 'accept')
        self.assertEqual(answer.value, payload)
        self.assertCountEqual([r['kind'] for r in self.admin.review_settings()['rows']], ['draft', 'todo'])

    def test_department_names_only_from_scoped_workbook(self):
        from openpyxl import Workbook
        book = Workbook()
        for row in [('Staff', 'Department'), ('A', 'Finance'), ('B', ' finance '), ('C', 'Projects')]:
            book.active.append(row)
        buffer = BytesIO()
        book.save(buffer)
        source = self.client._collect('files', upload=('Teams.xlsx', buffer.getvalue()))
        key = 's%s' % source.id
        q = self.env.ref('pb_client_setup.q_pe_01')
        self.assertEqual(self.client._departments(q.id, 0, key)['names'], ['Finance', 'Projects'])
        with self.assertRaises(AccessError):
            self.guest._departments(q.id, 0, key)
        self.assertFalse(self.client._answer_for(q.id)[-1])

    def test_shift_reading_asks_about_unstated_break(self):
        text = 'Night runs from 20:00 to 04:00.'
        source = self.client._collect('call', 'Shifts', body=text)
        row = dict(name='Night', start='20:00', end='04:00')
        for fields in [row, dict(row, break_minutes=0), dict(row, break_minutes=30)]:
            proposal = self._proposal(source, text, target='WF-01', payload={'rows': [fields]})
            with self._reader([proposal]):
                result = self.client._read_collection()
            line = self.env['pb.cs.line'].browse(result['ids'])
            self.assertEqual(line.kind, 'ask')
            self.assertIn('How many minutes are unpaid?', line.statement)
            self.assertFalse(line.proposal)
            self.assertEqual(line.quote, text)

    def test_late_reading_compares_quoted_quantities(self):
        for i, (words, hours, expected) in enumerate([
                ('1 hour', 1, True), ('1.0 hours', 1, True), ('one hour', 1, True),
                ('an hour', 1, True), ('half an hour', .5, True), ('30 minutes', .5, True),
                ('half an hour', 1, False), ('1.25 hours', 1, False), ('15 minutes', .5, False)]):
            text = 'From 10 minutes late, take off %s.' % words
            source = self.client._collect('call', 'Late arrivals', body=text)
            raw = {'rows': [{'from': '10', 'to': '', 'who': 'all',
                             'outcome': 'hour' if hours == 1 else 'half_hour'}]}
            proposal = self._proposal(source, text, target='WF-07', payload=raw, topic='late_%s' % i)
            with self._reader([proposal]):
                result = self.client._read_collection()
            line = self.env['pb.cs.line'].browse(result['ids'])
            self.assertEqual(bool(line.proposal), expected, text)
            if expected:
                self.assertEqual(line.proposal['groups']['worker'][-1]['hours'], hours)

    def test_blocked_access_can_go_back_without_changing_the_limit(self):
        question = self.env.ref('pb_client_setup.q_co_09')
        if question._pack().model not in self.env:
            self.skipTest('Group figures are optional.')
        self.plan.area_ids.filtered(lambda r: r.area_id == question.area_id).write(
            {'enabled': True, 'owner_id': self.main.id})
        person = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Example reader', login='group-reader@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)], group_ids=[Command.set(self.env.ref('base.group_user').ids)]))
        person.write({'tz': 'UTC'})
        visibility = self.env['pb.group.visibility']
        visibility.set_for(person.id, 'company', self.company.id)
        answer = self.client._save_answer(question.id, 0, 'confirm', dict(rows=[
            dict(person=person.login, kind='all', ref=False)]))
        review = self.admin.review_settings()
        row = next(item for item in review['rows'] if item['id'] == answer.id)
        self.assertIn('Keep their current limit', row['blocked'])
        self.assertTrue(row['read_only'] and row['can_send_back'])
        self.assertFalse(row.get('confirmations'))
        with self.assertRaises(UserError):
            self.admin.change_review(review['token'], 'apply', answer.id)
        self.admin.change_review(review['token'], 'send_back', answer.id)
        self.assertEqual(answer.state, 'talk')
        self.assertEqual(visibility.scope_for(person)['kind'], 'company')
        plan, contact = self.client._document_actor()
        self.assertEqual(plan._pack_client_view(answer.question_id, answer)['return_reason'],
                         'Your Payobook team asked you to check this answer.')
        self.assertTrue(next(line for line in self.doc()['lines'] if line['question'] == question.id)['sent'])

    def test_assigned_reviewer_can_return_an_incomplete_company_answer(self):
        question = self.env.ref('pb_client_setup.q_co_03')
        self.plan.area_ids.filtered(lambda r: r.area_id == question.area_id).write(
            {'enabled': True, 'owner_id': self.main.id})
        reviewer = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Example analyst', login='case-review@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)], group_ids=[Command.set(self.env.ref('base.group_user').ids)]))
        reviewer.write({'tz': 'UTC'})
        self.plan.write(dict(mode='analyst', analyst_id=reviewer.id))
        answer = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=question.id,
            answered_by=self.main.user_id.id, state='answered', value={'rows': [{'1': 'Earlier answer'}]}))
        service = self.env['pb.cs.plan'].with_user(reviewer).with_context(allowed_company_ids=self.company.ids)
        review = service.review_settings()
        row = next(item for item in review['rows'] if item['id'] == answer.id)
        self.assertTrue(row['blocked'] and row['can_send_back'])
        with self.assertRaises(AccessError):
            service.change_review(review['token'], 'apply', answer.id)
        service.change_review(review['token'], 'send_back', answer.id)
        self.assertEqual(answer.state, 'talk')
        self.assertEqual(answer.delegated_to, self.main)

    def test_send_guided_draft_back_to_client(self):
        question = self.env.ref('pb_client_setup.q_wf_01')
        if question._pack().model not in self.env:
            self.skipTest('The owning app is optional.')
        self.plan.area_ids.filtered(lambda row: row.area_id == question.area_id).write(
            {'enabled': True, 'owner_id': self.main.id})
        plan, person, questions, question, prior = self.admin._answer_for(question.id)
        answer = self.admin._save_answer(question.id, prior.revision or 0, 'confirm', {
            'rows': [{'name': 'Day', 'start': '09:00', 'end': '17:00', 'break_minutes': 30}]})
        answer.write({'clarification': 'Eight hours with a half-hour break.',
                      'clarification_revision': answer.revision})
        review = self.admin.review_settings()
        prior_revision = answer.revision
        reason = 'Please check the break length.'
        result = self.admin.change_review(review['token'], 'send_back', answer.id, {'reason': '  ' + reason})
        self.assertEqual(plan._pack_client_view(answer.question_id, answer)['return_reason'], reason)
        self.assertEqual(answer.revision, prior_revision + 1)
        self.assertEqual(answer.clarification_revision, answer.revision)
        self.assertEqual(answer.state, 'talk')
        self.assertEqual(answer.clarification, 'Eight hours with a half-hour break.')
        self.assertEqual(next(row for row in result['rows'] if row['id'] == answer.id)['kind'], 'ask')
        number = plan._document_numbers()[answer.id]
        row = next(row for row in self.doc(self.admin)['lines'] if row['number'] == number)
        self.assertTrue(row['sent'])
