"""Keep only what the reader saw, through the real answer and review services."""
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger

from .test_claim_packs import ClaimCase


@tagged('post_install', '-at_install')
class TestUsualChoices(ClaimCase, TransactionCase):

    def offer(self, question, service=None):
        service = self.analyst if service is None else service
        plan, person, _, q, answer = service._answer_for(question.id)
        return plan._usual_choice(q, answer, person)

    def keep(self, q, service=None):
        service = self.analyst if service is None else service
        offer = self.offer(q, service)
        result = service._keep_usual(q.area_id.id, [dict(id=q.id, token=offer['token'])])
        self.assertEqual(result['message'], 'Kept 1 usual choice.')
        answer = service._answer_for(q.id)[-1]
        self.assertEqual(answer.value, offer['value'])
        self.assertEqual(answer.state, 'answered')
        self.assertTrue(answer.usual_kept)
        self.assertFalse(answer._awaiting_confirmation())
        self.assertEqual(answer.answered_by.id, service.env.uid)
        self.assertFalse(self.offer(q, service))
        return answer

    def test_current_snapshot_match_then_admin_apply(self):
        client = self.client_service()
        if 'pb_workforce_workspace_enabled' not in self.company._fields:
            self.skipTest('The Workforce menu is optional.')
        q = self.pack('wf_30').question
        self.company.pb_workforce_workspace_enabled = True
        answer = self.keep(q, client)
        self.assertTrue(answer.usual_by_client)
        plan, _, _, question, saved = client._answer_for(q.id)
        view = plan._pack_client_view(question, saved)
        self.assertEqual(view['lines'], [('', 'Show Workforce as one menu.')])
        self.assertEqual(view['status'], 'This is how your site works today. Nothing needs to change.')
        self.assertTrue(view['usual_kept'])
        self.assertEqual(answer.value, dict(on=True))
        self.assertTrue(answer._current_requirement().before['already'])
        self.assertTrue(self.row(answer, self.service)['usual_by_client'])
        self.company.pb_workforce_workspace_enabled = False
        self.assertEqual(plan._pack_client_view(question, saved)['status'],
                         'Saved as your answer. Our team checks it before changing anything.')
        self.assertEqual(self.row(answer, self.service)['kind'], 'draft')
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertTrue(self.company.pb_workforce_workspace_enabled)

    def test_current_snapshot_on_base_company_details(self):
        # Use the mandatory company profile service as a current-value source
        # for this test only. No optional workspace fields or services.
        client = self.client_service()
        q = self.env.ref('pb_client_setup.q_co_03')
        q.band = 'usual'
        self.company.write(dict(phone='123456', email='desk@example.invalid', website='https://example.invalid'))
        with patch.object(type(q._pack()), 'usual', 'current'):
            answer = self.keep(q, client)
        self.assertTrue(answer.usual_by_client)
        self.assertEqual(answer.value['phone'], '123456')
        self.assertTrue(answer._current_requirement().before['already'])
        self.company.phone = '654321'
        self.assertEqual(self.row(answer, self.service)['kind'], 'draft')
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(self.company.phone, '123456')

    def client_service(self):
        reader = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Example contact', login='usual-contact@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)],
            group_ids=[Command.set(self.env.ref('pb_client_setup.group_cs_client').ids)]))
        contact = self.env['pb.cs.contact'].create(dict(plan_id=self.plan.id, name=reader.name,
                                                       email=reader.login, user_id=reader.id))
        self.plan.write(dict(mode='client', main_contact_id=contact.id))
        client = self.service.with_user(reader).with_context(allowed_company_ids=self.company.ids)
        return client

    def test_contact_declarations_do_not_read_settings(self):
        client = self.client_service()
        for key in ('at_05', 'wf_24', 'py_12', 'op_16', 'ws_16', 'ws_17', 'in_07', 'op_02'):
            pack = self.pack(key)
            with patch.object(type(pack), 'current', side_effect=AssertionError):
                self.assertTrue(self.offer(pack.question, client)['neutral'])

    def test_pay_run_without_all_approvals_needs_a_separate_choice(self):
        client = self.client_service()
        q = self.env.ref('pb_client_setup.q_at_05')
        choice = self.offer(q, client)
        self.assertTrue(choice['individual'])
        extra = self.env['pb.cs.question'].create(dict(area_id=q.area_id.id, shape='words', band='usual',
            name='When do you check?', example='On Friday.', detail='Choose a day.', usual_answer='Every Friday.'))
        with self.assertRaises(UserError):
            client._keep_usual(q.area_id.id, [choice, self.offer(extra, client)])
        self.assertFalse(self.env['pb.cs.answer'].search([
            ('plan_id', '=', self.plan.id), ('question_id', 'in', (q | extra).ids)]))
        self.assertTrue(self.keep(q, client).usual_by_client)

    def test_individual_permission_and_scope(self):
        client = self.client_service()
        q = self.pack('ws_16').question
        choices = [self.offer(item, client) for item in (q, self.pack('ws_17').question)]
        self.assertTrue(all(c['individual'] for c in choices))
        with self.assertRaises(UserError):
            client._keep_usual(q.area_id.id, choices)
        self.assertFalse(self.offer(q, self.service))
        with self.assertRaises(UserError):
            self.service._keep_usual(q.area_id.id, choices[:1])
        other = self.service.with_company(self.other)._admin_plan()
        other.area_ids.write(dict(enabled=True))
        other.write(dict(mode='analyst', analyst_id=self.service.env.uid))
        foreign = other._usual_choice(q, self.env['pb.cs.answer'], False)
        with self.assertRaises(UserError):
            client._keep_usual(q.area_id.id, [foreign])
        self.plan.omitted_ids = [Command.link(q.id)]
        with self.assertRaises(UserError):
            client._keep_usual(q.area_id.id, choices[:1])
        self.assertFalse(self.env['pb.cs.answer'].search([('question_id', '=', q.id),
                                                       ('plan_id', 'in', (self.plan | other).ids)]))

    def test_retry_note_stale_and_file_fill(self):
        from ..models.start_fill import _store_fill
        q = self.env.ref('pb_client_setup.q_op_11')
        choice = self.offer(q)
        answer = self.keep(q)
        self.assertEqual(self.analyst._keep_usual(q.area_id.id, [choice])['kept'], 1)
        self.assertEqual(answer.revision, 1)
        self.analyst._save_answer(q.id, 1, 'clarify', dict(words='Please check this.'))
        self.assertTrue(answer.usual_kept)
        with self.assertRaises(UserError):
            self.analyst._keep_usual(q.area_id.id, [choice])
        upload = self.env['pb.cs.upload'].create(dict(plan_id=self.plan.id, name='People.xlsx',
                                                       kind='people', state='read', uploaded_by=self.env.uid))
        _store_fill(self.plan, upload, q, answer, answer.value, self.env.uid)
        self.assertFalse(answer.usual_kept)

    def test_plain_sentences_and_deliberate_questions(self):
        for key in ('ap_27', 'op_06', 'pe_08', 'pe_10', 'pe_13', 'ws_08', 'ws_13'):
            self.assertEqual(self.env.ref('pb_client_setup.q_' + key).band, 'own')
        for key, words in [('op_03', 'a day before'), ('py_11', 'payroll manager'), ('le_11', 'Most companies')]:
            self.assertIn(words, self.offer(self.env.ref('pb_client_setup.q_' + key))['text'])

    def test_kept_sentences_in_answers_review_and_document(self):
        client = self.client_service()
        for key in ('op_03', 'py_11', 'le_11'):
            q = self.env.ref('pb_client_setup.q_' + key)
            if q._pack() and not q._pack().available():
                continue
            sentence = self.offer(q, client)['text']
            answer = self.keep(q, client)
            plan, person, _, question, current = client._answer_for(q.id)
            self.assertEqual(answer._answer_text(rows=True), sentence)
            if question._pack():
                self.assertEqual(plan._pack_client_view(question, current)['lines'], [('', sentence)])
            row = self.row(answer, self.service)
            self.assertEqual(row['text'], sentence)
            self.assertEqual(row.get('short_summary') or row.get('summary') or row['text'], sentence)
            doc = client._document(plan, person)
            line = next(r for r in doc['lines'] if r['question'] == q.id)
            self.assertEqual(line['quote'], sentence)
            self.assertIn(sentence, line['statement'])
            if key == 'le_11':
                client._save_answer(q.id, answer.revision, 'confirm', dict(enforce_cap=200))
                self.assertFalse(answer.usual_kept)
                self.assertNotIn(sentence, answer._answer_text())

    def test_private_declaration_for_contact_then_admin_apply(self):
        pack = self.pack('ws_16')
        self.company.write(dict(payai_tier_look=True, payai_tier_prepare=True, payai_tier_decide=False))
        client = self.client_service()
        with patch.object(type(pack), 'current', side_effect=AssertionError('Private read')) as read:
            answer = self.keep(pack.question, client)
            self.assertEqual(answer.value, dict(look=False, prepare=False))
            plan, person, _, question, current = client._answer_for(pack.question.id)
            self.assertEqual((person, current), (self.plan.main_contact_id, answer))
            view = plan._pack_client_view(question, current)
            self.assertTrue(view['private_review'])
            self.assertEqual(view['status'], 'Saved as your answer. Our team checks it before changing anything.')
            self.assertFalse(view['before_lines'] or view['after_lines'])
            read.assert_not_called()
        self.assertTrue(self.company.payai_tier_look)
        self.assertTrue(self.row(answer, self.service)['usual_kept'])
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertFalse(self.company.payai_tier_look or self.company.payai_tier_prepare)

    def test_broken_or_incomplete_source_is_isolated_and_logged_once(self):
        pack = self.pack('ws_16')
        plan, person, _, q, answer = self.analyst._answer_for(pack.question.id)
        other = plan.env.ref('pb_client_setup.q_op_11')
        with patch.object(type(pack), 'usual_values', side_effect=ArithmeticError), \
                patch('odoo.addons.pb_client_setup.models.usual._logger.warning') as warn:
            for _ in range(2):
                choices = plan._usual_choices(q | other, {}, person)
                self.assertEqual(set(choices), {other.id})
            self.assertEqual(warn.call_count, 1)
        with patch.object(type(pack), 'usual_values', return_value={'look': True}):
            self.assertFalse(plan._usual_choices(q, {}, person))

    @mute_logger('odoo.sql_db')
    def test_database_failure_skips_only_the_broken_reader(self):
        plan, person = self.analyst._answer_actor()
        area = self.env.ref('pb_client_setup.area_plat')
        questions = plan.env['pb.cs.question'].create([
            dict(area_id=area.id, name=name, shape='words', band='usual', example='On Friday.',
                 detail='Choose a day.', usual_answer='Every Friday.')
            for name in ('First', 'Unavailable', 'Last')])
        read = type(questions)._written_usual

        questions[0].sequence = 919

        def broken(q):
            if q == questions[1]:
                q.env.flush_all()
                q.env.cr.execute('SELECT 1 / 0')
            return read(q)

        with patch.object(type(questions), '_written_usual', broken):
            choices = plan._usual_choices(questions, {}, person)
        self.assertEqual(set(choices), {questions[0].id, questions[2].id})
        questions.invalidate_recordset(['sequence'], flush=False)
        self.assertEqual(questions[0].sequence, 919)
        self.env.cr.execute('SELECT 1')
        self.assertEqual(self.env.cr.fetchone(), (1,))

    def test_choose_other_starts_unconfirmed_prefilled_editor(self):
        pack = self.pack('ws_16')
        q = pack.question
        offer = self.offer(q)
        self.analyst._keep_usual(q.area_id.id, [offer], edit=True)
        plan, _, _, question, answer = self.analyst._answer_for(q.id)
        self.assertFalse(answer)
        self.assertEqual(self.offer(q), offer)
        view = plan._pack_client_view(question, answer, usual=offer)
        self.assertEqual(view['value'], offer['value'])
        self.assertFalse(view['confirmed'])
        self.assertTrue(view['step'])
        draft = self.analyst._change_pack_answer(q.id, 0, 'pack_edit',
                                                 dict(usual_seed=view['usual_seed'], changes=dict(look=True)))
        self.assertTrue(draft.value['look'])
        self.assertEqual(draft.state, 'open')
        self.assertFalse(self.offer(q))
        with self.assertRaises(UserError):
            self.analyst._keep_usual(q.area_id.id, [offer], restore=True)
        alternative = plan._draft_usual(q, draft, False)
        self.analyst._keep_usual(q.area_id.id, [alternative], restore=True)
        self.assertEqual(draft.value, offer['value'])
        self.assertTrue(draft.usual_kept)
        self.assertFalse(plan._draft_usual(q, draft, False))

    def test_bulk_explains_only_the_remaining_individual_questions(self):
        client = self.client_service()
        first, second = [self.pack(key).question for key in ('ws_16', 'ws_17')]
        area = first.area_id
        self.plan.omitted_ids = self.plan._plan_questions() - (first | second)
        for count in (2, 1):
            pair = self.env['pb.cs.question'].create([
                dict(area_id=area.id, name=name, shape='words', band='usual', example='On Friday.',
                     detail='Choose a day.', usual_answer='Every Friday.') for name in ('Day one', 'Day two')])
            result = client._keep_usual(area.id, [self.offer(q, client) for q in pair])
            self.assertIn('Kept 2. 2 more need a look' if count == 2 else 'Kept 2. 1 more needs a look',
                          result['message'])
            self.assertFalse(client._answer_for(second.id)[-1])
            if count == 2:
                self.assertFalse(client._answer_for(first.id)[-1])
                self.keep(first, client)

    def test_plain_shapes_and_later_edit(self):
        words = self.env['pb.cs.question'].create(dict(area_id=self.env.ref('pb_client_setup.area_plat').id,
            name='When do you check?', shape='words', band='usual', example='On Friday.',
            detail='Choose a day.', usual_answer='Every Friday.'))
        self.assertEqual(self.keep(words).value, dict(words='Every Friday.'))
        for key, expected in [
                ('op_11', dict(choice='no', words='')),
                ('hi_02', dict(rows=[{'0': 'Screening'}, {'0': 'Interview'}, {'0': 'Offer'}])),
                ('at_07', dict(rows=[{'0': '5', '1': '10', '2': '14'}]))]:
            q = self.env.ref('pb_client_setup.q_' + key)
            answer = self.keep(q)
            self.assertEqual(answer.value, expected)
            if key == 'op_11':
                self.analyst._save_answer(q.id, answer.revision, 'save', dict(choice='yes'))
                self.assertFalse(answer.usual_kept)
                self.assertEqual(answer.value['choice'], 'yes')

    def test_closed_answers_do_not_read_the_source(self):
        q = self.env.ref('pb_client_setup.q_op_11')
        saved = self.keep(q)
        with patch.object(type(self.plan), '_usual_choice', side_effect=AssertionError) as reader:
            self.assertFalse(self.plan._usual_choices(q, {q.id: saved}, False))
            reader.assert_not_called()

    def test_topic_rollback_is_per_question_and_skips_closed_rows(self):
        self.plan.omitted_ids = self.plan._plan_questions()
        area = self.env.ref('pb_client_setup.area_plat')
        questions = self.env['pb.cs.question'].create([
            dict(area_id=area.id, name=name, shape='words', band='usual', example='On Friday.',
                 detail='Choose a day.', usual_answer='Every Friday.')
            for name in ('One', 'Two', 'Three', 'Four')])
        choices = [self.offer(q) for q in questions]
        choices[0]['value'] = dict(words='Ignore this browser value.')
        self.analyst._save_answer(questions[2].id, 0, 'save', dict(words='My answer'))
        original = type(self.analyst)._save_answer

        def fail_after_write(service, key, *args, **kwargs):
            saved = original(service, key, *args, **kwargs)
            if key == questions[1].id:
                raise UserError('Try again.')
            return saved

        with patch.object(type(self.analyst), '_save_answer', fail_after_write):
            result = self.analyst._keep_usual(area.id, choices)
        self.assertEqual(result['kept'], 2)
        self.assertCountEqual(result['missing'], ['Two', 'Three'])
        self.assertIn('Kept 2 usual choices.', result['message'])
        self.assertIn('Two', result['message'])
        self.assertIn('Three', result['message'])
        answers = [self.analyst._answer_for(q.id)[-1] for q in questions]
        self.assertFalse(answers[1])
        self.assertEqual(answers[2].value['words'], 'My answer')
        self.assertEqual([answers[i].value['words'] for i in (0, 3)], ['Every Friday.'] * 2)

    def test_changed_choices_wrong_topic_and_live_are_not_writable(self):
        q = self.env.ref('pb_client_setup.q_op_11')
        old = self.offer(q)
        q.usual_answer = 'yes'
        with self.assertRaisesRegex(UserError, 'Open the question'):
            self.analyst._keep_usual(q.area_id.id, [old])
        with self.assertRaises(UserError):
            self.analyst._keep_usual(self.env.ref('pb_client_setup.area_pay').id, [old])
        current = self.offer(q)
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', True)
        self.assertFalse(self.offer(q))
        with self.assertRaises(AccessError):
            self.analyst._keep_usual(q.area_id.id, [current])
        self.assertFalse(self.analyst._answer_for(q.id)[-1])

    def test_leave_sentences_follow_the_values_and_language(self):
        from ..models.usual import _current_sentence
        for lang, never in [('en_US', 'Unused days never run out.'),
                            ('vi_VN', 'Ngày phép chưa dùng không bao giờ hết hạn.'),
                            ('id_ID', 'Sisa cuti tidak pernah hangus.')]:
            self.env['res.lang']._activate_lang(lang)
            if lang != 'en_US':
                self.env['ir.module.module']._load_module_terms(['pb_client_setup'], [lang])
            env = self.analyst.with_context(lang=lang).env
            rows = [dict(earning='monthly', days_per_year=12, waiting_months=1, expire_months=0),
                    dict(earning='yearly', days_per_year=1, expire_months=2),
                    dict(earning='none', expire_months=0)]
            lines = [(name, 'Months · Never') for name in ('Annual', 'Other', 'Special')]
            text = _current_sentence(env, 'LV-05', dict(kinds=rows), lines, None, self.company)
            self.assertEqual(text.count(never), 1)
            self.assertNotIn(' · ', text)
            self.assertIn('12', text)
            if lang == 'en_US':
                self.assertIn('Wait 1 month after joining.', text)
                self.assertIn('Staff get 1 day each year.', text)
                self.assertIn('Unused days run out 2 months after the year ends.', text)

    def test_written_translations_load_into_the_same_columns(self):
        for lang, word in [('vi_VN', 'Sàng lọc'), ('id_ID', 'Seleksi awal')]:
            self.env['res.lang']._activate_lang(lang)
            self.env['ir.module.module']._load_module_terms(['pb_client_setup'], [lang])
            question = self.env.ref('pb_client_setup.q_hi_02')
            choice = self.offer(question, self.analyst.with_context(lang=lang))
            self.assertEqual(choice['value']['rows'][0], {'0': word})
            self.assertIn(word, choice['text'])
