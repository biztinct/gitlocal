from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..models.setup_packs import PolicyQuestions
from .common import start_pay_scheme


@tagged('post_install', '-at_install')
class TestSetupAnswers(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.company = cls.env['res.company'].create({'name': 'Orchid Lake Studio'})
        cls.plan = cls.env['pb.cs.plan'].with_company(cls.company)._admin_plan()
        start_pay_scheme(cls.plan)
        cls.people = cls.env['pb.cs.contact']
        for name, login in [('Linden North', 'north-answers@example.invalid'), ('Mira Brook', 'brook-answers@example.invalid')]:
            user = cls.env['res.users'].with_context(no_reset_password=True).create({
                'name': name, 'login': login, 'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)],
                'group_ids': [Command.set(cls.env.ref('pb_client_setup.group_cs_client').ids)]})
            cls.people |= cls.env['pb.cs.contact'].create({'plan_id': cls.plan.id, 'name': name,
                                                          'email': login, 'user_id': user.id})
        cls.main, cls.pay_owner = cls.people
        cls.plan.main_contact_id = cls.main
        cls.plan.area_ids.filtered('enabled').owner_id = cls.main
        cls.plan.area_ids.filtered(lambda row: row.area_id == cls.env.ref('pb_client_setup.area_pay')).owner_id = cls.pay_owner
        cls.service = cls.env['pb.cs.plan'].with_user(cls.main.user_id)
        cls.shifts = cls.env.ref('pb_client_setup.q_wf_01')
        cls.late = cls.env.ref('pb_client_setup.q_wf_07')
        cls.payday = cls.env.ref('pb_client_setup.q_py_02')

    def test_administrator_can_answer_without_reassigning(self):
        def staff(name, group):
            return self.env['res.users'].with_context(no_reset_password=True).create({
                'name': name, 'login': name + '@example.invalid', 'company_id': self.company.id,
                'company_ids': [Command.set(self.company.ids)],
                'group_ids': [Command.set(self.env.ref(group).ids)]})

        user = staff('setup-admin', 'base.group_system')
        analyst = staff('setup-analyst', 'base.group_user')
        admin = self.env['pb.cs.plan'].with_user(user)
        assigned = self.env['pb.cs.plan'].with_user(analyst)
        with self.assertRaises(AccessError):
            assigned._answer_for(self.payday.id)
        value = {'rule': 'fixed', 'day': 25}
        saved = admin._save_answer(self.payday.id, 0, 'save', value)
        self.assertEqual(saved.answered_by, user)
        self.assertEqual(self.service._answer_for(self.payday.id)[-1], saved)
        admin.change_plan('mode', False, 'analyst')
        admin.change_plan('analyst', False, analyst.login)
        assigned._save_answer(self.payday.id, saved.revision, 'skip')
        self.assertEqual(admin._save_answer(self.payday.id, saved.revision, 'restore').value, value)
        self.assertEqual(self.plan.analyst_id, analyst)
        self.assertEqual(self.plan.main_contact_id, self.main)
        admin.change_plan('include_question', self.payday.id, False)
        with self.assertRaises(AccessError):
            admin._answer_for(self.payday.id)
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'ready')
        with self.assertRaises(UserError):
            admin._save_answer(self.shifts.id, 0, 'talk')

    def test_t1_t3_overnight_shifts_restore(self):
        shifts = {'rows': [{'name': name, 'start': start, 'end': end, 'break': '30'}
                           for name, start, end in [('Morning', '07:30', '16:30'), ('Evening', '12:00', '21:00'),
                                                   ('Night', '19:30', '04:30')]]}
        saved = self.service._save_answer(self.shifts.id, 0, 'save', shifts)
        self.assertEqual(saved.value, shifts)
        self.plan.change_plan('include_question', self.shifts.id, False)
        with self.assertRaises(AccessError):
            self.service._answer_for(self.shifts.id)
        self.plan.change_plan('include_question', self.shifts.id, True)
        self.assertEqual(self.service._answer_for(self.shifts.id)[-1].value, shifts)
        with self.assertRaises(UserError):
            self.service._save_answer(self.shifts.id, 0, 'save', {'rows': []})
        self.assertEqual(saved.value, shifts)

    def test_t4_t5_other_and_skip(self):
        own = {'choice': 'other', 'words': 'The Wednesday after the boat returns.'}
        with self.assertRaises(UserError):
            self.service._save_answer(self.payday.id, 0, 'confirm', own)
        own = {'rule': 'fixed', 'day': 25}
        saved = self.service._save_answer(self.payday.id, 0, 'confirm', own)
        self.assertEqual(saved.value, own)
        self.service._save_answer(self.payday.id, saved.revision, 'skip')
        self.assertEqual(saved.state, 'skipped')
        self.service._save_answer(self.payday.id, saved.revision, 'restore')
        self.assertEqual((saved.state, saved.value), ('open', own))

    def test_t2_scoped_answers(self):
        reader = self.env['pb.cs.plan'].with_user(self.pay_owner.user_id)
        self.assertEqual(reader._answer_for(self.payday.id)[3], self.payday)
        with self.assertRaises(AccessError):
            reader._save_answer(self.shifts.id, 0, 'save', {'rows': []})
        with self.assertRaises(AccessError):
            reader._attach_answer_file(self.shifts.id, 0, 'sample.txt', b'sample')
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'ready')
        with self.assertRaises(UserError):
            reader._save_answer(self.payday.id, 0, 'talk')

    def test_t19_help_is_separate(self):
        questions = self.service._answer_for(False)[2]
        self.assertTrue(questions)
        self.assertTrue(all(q.example and q.detail for q in questions))
        self.assertFalse(self.env['pb.cs.answer'].search_count([('plan_id', '=', self.plan.id)]))

    def test_words_and_private_file(self):
        question = self.env.ref('pb_client_setup.q_in_16')
        words = 'We check the paper sheet every Friday.'
        row = self.service._save_answer(question.id, 0, 'save',
            {'words': words, 'statement': 'Check the paper sheet on Friday.', 'confirmed': True})
        self.assertEqual(row.value['quote'], words)
        self.assertTrue(row.value['edited'])
        self.service._attach_answer_file(question.id, row.revision, 'orchid-notice.txt', words.encode())
        self.assertEqual(row.file_ids.name, 'orchid-notice.txt')
        self.assertFalse(row.file_ids.attachment_id.public)


    def test_invalid_or_skipped_answer_keeps_previous_state(self):
        with self.assertRaises(UserError):
            self.service._save_answer(self.payday.id, 0, 'save', {'choice': 'invalid'})
        self.assertFalse(self.service._answer_for(self.payday.id)[-1])
        skipped = self.service._save_answer(self.payday.id, 0, 'skip')
        with self.assertRaises(UserError):
            self.service._attach_answer_file(self.payday.id, skipped.revision, 'example.txt', b'example')
        with self.assertRaises(UserError):
            self.service._save_answer(self.payday.id, skipped.revision, 'save', {'choice': 'next_5'})
        self.assertEqual(skipped.state, 'skipped')
        self.assertFalse(skipped.file_ids)

    def test_worked_example_uses_real_shift_and_rule(self):
        if 'pb.attendance.policy' not in self.env:
            self.skipTest('Attendance is optional on this database.')
        shift = self.service._save_answer(self.shifts.id, 0, 'save', {
            'rows': [{'name': 'Night', 'start': '21:00', 'end': '06:00', 'break': '60'}]})
        rule = {'from': '10', 'to': '', 'who': 'all', 'outcome': 'half_hour'}
        late = self.service._save_answer(self.late.id, 0, 'save', {'rows': [rule]})
        rows = {self.shifts.id: shift, self.late.id: late}
        example = self.plan._worked_example(self.shifts, rows)['text']
        self.assertIn('7.5 hours', example)
        self.assertIn('The rule for this arrival is “30 minutes are not paid”. Paid time:', example)
        self.service._save_answer(self.late.id, late.revision, 'save', {'rows': [dict(rule, **{'from': '15'})]})
        self.assertIn('No rule covers', self.plan._worked_example(self.shifts, rows)['text'])
        self.service._save_answer(self.late.id, late.revision, 'save', {'rows': [rule, rule]})
        self.assertIn('Two rules cover', self.plan._worked_example(self.shifts, rows)['text'])

    def test_pass_one_blank_question_to_a_new_colleague(self):
        self.service._pass_question(self.shifts.id, 0, 0, 'Sol Moss', 'sol-questions@example.invalid')
        contact = self.plan.contact_ids.filtered(lambda c: c.email == 'sol-questions@example.invalid')
        self.assertTrue(contact.user_id.share)
        self.assertTrue(contact.user_id._has_group('pb_client_setup.group_cs_client'))
        reader = self.env['pb.cs.plan'].with_user(contact.user_id)
        self.assertEqual(reader._answer_for(False)[2], self.shifts)
        self.assertEqual(self.plan._welcome(contact)['total'], 1)
        with self.assertRaises(AccessError):
            reader._answer_for(self.payday.id)
        with self.assertRaises(UserError):
            self.service._save_answer(self.shifts.id, 1, 'talk')
        reader._save_answer(self.shifts.id, 1, 'save', {'rows': [{'name': 'Night'}]})
        self.assertEqual(self.service._answer_for(self.shifts.id)[-1].value['rows'][0]['name'], 'Night')
        self.assertEqual(self.env['mail.mail'].search_count([('email_to', '=', contact.email),
                                                            ('subject', '=', 'A set-up question for you')]), 1)

    def test_existing_files_and_answers_stay_private_when_passing(self):
        draft = self.service._save_answer(self.shifts.id, 0, 'save', {'rows': [{'name': 'Orchid private shift'}]})
        old_file = self.service._attach_answer_file(self.shifts.id, draft.revision, 'orchid-private.txt', b'Invented pay').file_ids
        self.service._pass_question(self.shifts.id, draft.revision, self.pay_owner.id, None, None)
        reader = self.env['pb.cs.plan'].with_user(self.pay_owner.user_id)
        current = reader._answer_for(self.shifts.id)[-1]
        self.assertNotEqual(current, draft)
        self.assertFalse(current.value)
        self.assertFalse(current.file_ids)
        self.assertFalse(draft.active)
        self.assertEqual(current.prior_answer_id, draft)
        self.assertEqual(current.passed_by, self.main.user_id)
        self.assertEqual(current.prior_answer_id.file_ids, old_file)
        self.assertEqual(old_file.attachment_id.res_id, draft.id)
        with self.assertRaises(AccessError):
            old_file.attachment_id.with_user(self.pay_owner.user_id).read(['datas'])
        self.assertEqual(reader.with_context(active_test=False)._answer_for(self.shifts.id)[-1], current)
        with self.assertRaises(UserError):
            reader._save_answer(self.shifts.id, draft.revision, 'save', {'rows': [{'name': 'New shift'}]})
        reader._save_answer(self.shifts.id, current.revision, 'save', {'rows': [{'name': 'New shift'}]})
        self.assertEqual(draft.value['rows'][0]['name'], 'Orchid private shift')
        self.assertEqual(current.value['rows'][0]['name'], 'New shift')
        mail = self.env['mail.mail'].search([('email_to', '=', self.pay_owner.email)], limit=1)
        self.assertTrue(mail)
        self.assertNotIn('Orchid private shift', mail.body_html)
        self.assertNotIn(old_file.name, mail.body_html)
        self.assertFalse(mail.attachment_ids)

    def test_t19_localized_question_help_and_columns(self):
        import polib
        from odoo.tools import file_open

        questions = self.env['pb.cs.question'].with_context(lang='en_US').search([('bank_key', '!=', False)])
        xmlids = questions.get_external_id()
        for lang in ('vi_VN', 'id_ID'):
            with file_open('pb_client_setup/i18n/%s.po' % lang, mode='r') as source:
                entries = {e.msgid: e for e in polib.pofile(source.read())}
            for question in questions:
                for field in ('name', 'example', 'detail', 'answer_hint'):
                    english = question[field]
                    if not english:
                        continue
                    translation = entries.get(english)
                    self.assertTrue(translation and translation.msgstr.strip(), (lang, question.bank_key, field))
                    self.assertIn(('model:pb.cs.question,%s:%s' % (field, xmlids[question.id]), ''),
                                  translation.occurrences)
                    self.assertEqual(len(translation.msgstr.splitlines()), len(english.splitlines()))

    def test_cannot_copy_leave_over_other_requests(self):
        self.plan.area_ids.write({'enabled': True})
        leave = self.env.ref('pb_client_setup.q_ap_27')
        target = self.env.ref('pb_client_setup.q_ap_17')
        value = dict(steps=[{'kind': 'head'}], scope='all', long_days=5)
        source = self.service._save_answer(leave.id, 0, 'confirm', value)
        old = self.service._save_answer(target.id, 0, 'confirm', {'mode': 'keep'})
        with self.assertRaises(UserError):
            self.service._save_answer(target.id, old.revision, 'copy_leave', {})
        self.assertFalse(hasattr(self.service, '_copy_leave_steps'))
        self.assertEqual(old.value, {'mode': 'keep'})
        self.assertEqual(source.value, value)

    def test_other_plan_contact_cannot_read_or_write_pack_answer(self):
        own = self.service._save_answer(self.payday.id, 0, 'confirm', {'rule': 'fixed', 'day': 25})
        company = self.env['res.company'].create({'name': 'Cedar Workshop'})
        plan = self.env['pb.cs.plan'].with_company(company)._admin_plan()
        start_pay_scheme(plan)
        plan.area_ids.write({'enabled': True})
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Another reader', 'login': 'other-guided-reader@example.invalid',
            'company_id': company.id, 'company_ids': [Command.set(company.ids)],
            'group_ids': [Command.set(self.env.ref('pb_client_setup.group_cs_client').ids)]})
        plan.main_contact_id = self.env['pb.cs.contact'].create({
            'plan_id': plan.id, 'name': user.name, 'email': user.login, 'user_id': user.id})
        service = self.env['pb.cs.plan'].with_user(user)
        self.assertFalse(service._answer_for(self.payday.id)[-1])
        with self.assertRaises(AccessError):
            own.with_user(user).read(['value'])
        with self.assertRaises(AccessError):
            own.with_user(user).write({'value': {'rule': 'last_working'}})
        with self.assertRaises(UserError):
            service._change_pack_answer(self.payday.id, own.revision, 'pack_change', {})
        other = service._change_pack_answer(self.payday.id, 0, 'pack_submit', {'changes': {'rule': 'last_working'}})
        self.assertEqual(other.plan_id, plan)
        self.assertEqual(own.value, {'rule': 'fixed', 'day': 25})

    def test_guided_labels_have_translatable_code_sources(self):
        import ast
        import polib
        from odoo.tools import file_open

        with file_open('pb_client_setup/controllers/answers.py', mode='r') as source:
            labels = next(node for node in ast.walk(ast.parse(source.read()))
                          if isinstance(node, ast.FunctionDef) and node.name == '_pack_labels')
        keys = [key.value for key in labels.body[0].value.keys]
        self.assertEqual(len(keys), len(set(keys)), 'Pack labels must have distinct keys')
        strings = {call.args[0].value for call in ast.walk(labels)
                   if isinstance(call, ast.Call) and call.args and isinstance(call.args[0], ast.Constant)}
        for lang in ('vi_VN', 'id_ID'):
            with file_open('pb_client_setup/i18n/%s.po' % lang, mode='r') as source:
                translations = polib.pofile(source.read())
            for label in ('Previous question', 'Next question'):
                entry = translations.find(label)
                self.assertTrue(entry and entry.msgstr)
                self.assertIn(('model_terms:ir.ui.view,arch_db:pb_client_setup.answers', ''), entry.occurrences)
            self.assertNotEqual(translations.find('Before').msgstr, translations.find('Earlier than').msgstr)
            self.assertTrue(translations.find('Standard').msgstr)
            approval = translations.find('Who should approve?')
            self.assertTrue(approval and approval.msgstr)
            self.assertIn('odoo-javascript', approval.comment)
            self.assertIn(('code:addons/pb_client_setup/static/src/review.xml', '0'), approval.occurrences)
            for label in strings:
                entry = translations.find(label)
                self.assertTrue(entry and entry.msgstr, (lang, label))
                self.assertIn(('code:addons/pb_client_setup/controllers/answers.py', '0'), entry.occurrences)
                self.assertIn('odoo-python', entry.comment)

    def test_answers_styles_compile_with_the_server_compiler(self):
        import sass
        from odoo.tools import file_open

        with file_open('pb_client_setup/static/src/setup.scss', mode='r') as source:
            css = sass.compile(string=source.read())
        self.assertIn('.cs-all-questions', css)

    def test_live_history(self):
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'ready')
        q = self.payday
        admin = self.env['pb.cs.plan'].with_company(self.company)
        def info():
            return self.plan._progress(q)[q.id]
        self.assertTrue(admin.read_plan()['topics'])
        first = info()['token']
        self.service._follow_up(q.id, first, 'answer', 'Last Friday')
        with self.assertRaises(UserError):
            self.service._follow_up(q.id, first, 'answer', 'Tuesday')
        with self.assertRaises(AccessError):
            self.service._follow_up(q.id, info()['token'], 'complete')
        admin._follow_up(q.id, info()['token'], 'complete', 'Verified', next_review='2099-01-01')
        self.service._follow_up(q.id, info()['token'], 'sign')
        self.assertTrue(info()['signed'])
        with self.assertRaises(AccessError):
            self.service._follow_up(q.id, info()['token'], 'answer', 'Overwrite')
        self.service._follow_up(q.id, info()['token'], 'request', 'Thursday', 'Earlier banking', '2028-02-01')
        self.assertEqual(info()['status'], 'pending')
        self.assertEqual(info()['history'][-1].text, 'Last Friday')
        self.assertFalse(info()['answer'])
        analyst = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Silver Creek', 'login': 'creek-analyst@example.invalid', 'company_id': self.company.id,
            'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})
        admin.change_plan('analyst', False, analyst.login)
        admin.change_plan('mode', False, 'analyst')
        assigned = self.env['pb.cs.plan'].with_user(analyst)
        assigned._follow_up(q.id, info()['token'], 'request', 'Friday', 'Bank')
        self.assertEqual(info()['last'].actor_id, analyst)
        with self.assertRaises(AccessError):
            self.service._follow_up(q.id, info()['token'], 'request', 'Friday', 'Bank')
        with self.assertRaises(UserError):
            admin._admin_plan(edit=True)

    @patch.object(PolicyQuestions, 'available', lambda self: False)
    def test_missing_policy_desk_does_not_block_signoff_or_send_reminders(self):
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'ready')
        policy = self.env.ref('pb_client_setup.q_ws_17')
        self.plan.area_ids.filtered(lambda a: a.area_id == policy.area_id).enabled = True
        assigned = self.plan._assigned_questions(False)
        self.assertNotIn(policy, assigned)
        other = assigned.filtered(lambda q: q.area_id == policy.area_id)[:1]
        self.assertTrue(other)
        self.plan.omitted_ids = assigned - other
        self.plan._record_followup(other, 'sign')
        self.assertEqual(self.plan._assigned_questions(self.main), other)
        self.assertEqual(self.plan._welcome_progress(self.main)['left'], 0)
        topic = next(t for t in self.plan._snapshot()['topics'] if t['id'] == policy.area_id.id)
        self.assertNotIn(policy.id, [q['id'] for q in topic['questions']])
        self.assertEqual(topic['count'], 1)
        self.assertTrue(topic['signed'])
        notices = self.plan._review_later(self.plan)
        self.assertTrue(any(n['id'] == policy.id and n.get('status') == 'Not available here' for n in notices))
        self.plan.omitted_ids |= other
        self.assertFalse(self.plan._question_scope(self.main))
        mail = self.env['mail.mail'].sudo()
        before = mail.search([]).ids
        with self.assertRaisesRegex(UserError, 'There is nobody to remind'):
            self.plan._remind_people()
        self.assertEqual(mail.search([]).ids, before)

    @patch.object(PolicyQuestions, 'available', lambda self: False)
    def test_missing_policy_desk_keeps_stored_answer_only_in_admin_review(self):
        policy = self.env.ref('pb_client_setup.q_ws_17')
        self.plan.area_ids.filtered(lambda a: a.area_id == policy.area_id).enabled = True
        words = 'Please allow four questions per person each day.'
        answer = self.plan.env['pb.cs.answer'].create(dict(
            plan_id=self.plan.id, question_id=policy.id, answered_by=self.main.user_id.id,
            state='answered', revision=1, value=dict(on=True, person_day=4, company_day=40),
            guided_input=dict(source_words=words)))
        for live in (False, 'ready'):
            self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', live)
            with self.subTest(live=live):
                for person in (False, self.main):
                    self.assertNotIn(policy, self.plan._question_scope(person))
                    document = self.plan._document(self.plan, person)
                    self.assertNotIn(policy.id, [row['question'] for row in document['lines']])
                for reader in (self.plan, self.service):
                    with self.assertRaises(AccessError):
                        reader._answer_for(policy.id)
                for include in (False, True):
                    sheets = self.plan._sheet_questions(include_later=include)
                    self.assertFalse(any(policy in questions for _, questions in sheets.values()))
                lines, _ = self.plan._review_lines(self.plan)
                row, = [row for row, saved, *_ in lines if saved == answer]
                self.assertTrue(row['read_only'])
                self.assertFalse(row['can_undo'] or row['can_send_back'] or row['link'])
                self.assertEqual(row['words'], words)
                review = self.plan.review_settings()
                self.assertNotIn(answer.id, [r['id'] for r in review['rows']])
                notice, = [r for r in review['later'] if r['id'] == policy.id]
                self.assertEqual(notice['status'], 'Not available here')
                self.assertEqual(notice['words'], words)
                self.assertIn('Questions per company each day · 40', notice['text'])
                self.assertTrue(notice['read_only'])
                self.assertFalse(notice['link'])

    def test_live_review_round_and_scope(self):
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'ready')
        admin = self.env['pb.cs.plan'].with_company(self.company)
        self.assertTrue(self.plan._welcome(self.main)['live'])
        other = self.env['pb.cs.plan'].with_user(self.pay_owner.user_id)
        with self.assertRaises(AccessError):
            other._follow_up(self.shifts.id, '', 'answer', 'Outside scope')
        with self.assertRaises(AccessError):
            self.service.read_plan()
        with self.assertRaises(UserError):
            self.service._check_actor(change=True, area='payroll')
        admin.change_plan('review_area', self.payday.area_id.id)
        self.assertTrue(self.plan._live_round('payroll'))
        self.service._check_actor(change=True, area='payroll')
        with self.assertRaises(UserError):
            self.service._check_actor(change=True, area='attendance')
        with self.assertRaises(AccessError):
            other._check_actor(change=True, area='payroll')

    def test_live_compare_and_reopen(self):
        from unittest.mock import patch
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'ready')
        q = self.env.ref('pb_client_setup.q_co_01')
        def info():
            return self.plan._progress(q)[q.id]
        self.assertEqual(info()['status'], 'configured')
        self.service._follow_up(q.id, info()['token'], 'confirm')
        self.assertEqual(info()['status'], 'done')
        with patch.object(type(self.plan), '_known_values', return_value={'CO-01': 'New name'}):
            self.assertEqual(info()['status'], 'changed')
        admin = self.env['pb.cs.plan'].with_company(self.company)
        admin._follow_up(q.id, info()['token'], 'reopen')
        self.assertEqual(info()['status'], 'open')
        self.assertEqual(self.company.name, 'Orchid Lake Studio')
        self.assertFalse(self.env['pb.cs.answer'].search_count([('plan_id', '=', self.plan.id)]))
