import base64
from io import BytesIO

from openpyxl import load_workbook

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from .common import plain_section, start_pay_scheme


@tagged('post_install', '-at_install')
class TestSheets(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.company = cls.env['res.company'].create({'name': 'Fern Meadow Training'})
        cls.service = cls.env['pb.cs.plan'].with_context(lang='en_US').with_company(cls.company)
        cls.plan = cls.service._admin_plan()

    def export(self):
        result = self.service.download_questions()
        book = load_workbook(BytesIO(base64.b64decode(result['file_b64'])))
        self.assertEqual(len(book.worksheets), 1 + len(self.plan.area_ids.filtered('enabled')))
        self.assertEqual(result['questions'], len(self.plan._question_scope(False)))
        return book

    @staticmethod
    def encoded(book):
        stream = BytesIO()
        book.save(stream)
        return base64.b64encode(stream.getvalue()).decode()

    @staticmethod
    def rows(book):
        return {(r[0].value, r[4].value): r for sheet in book.worksheets[1:] for r in sheet.iter_rows(min_row=2)}

    def test_skip_only_private_cells_and_name_their_locations(self):
        book = self.export()
        rows = self.rows(book)
        questions = self.plan._question_scope(False).filtered(lambda q: q.shape == 'choice' and not q._pack())
        good, mixed, split = questions[:3]
        rows[good.name, good.example][1].value = good._choices()[0]['label']
        safe, private = rows[mixed.name, mixed.example][1:3]
        safe.value = mixed._choices()[0]['label']
        private.value = 'secret key=example9'
        label, secret = rows[split.name, split.example][1:3]
        label.value, secret.value = 'Email password:', 'hunter2x'
        sheet = book.worksheets[1]
        sheet.append([None, 'PIN: 1234', 'Ask the team on Monday.', None, None, None])
        unknown = sheet.cell(sheet.max_row, 2)
        result = self.service.import_questions(self.encoded(book))
        self.assertEqual((result['matched'], result['remarks'], result['unclear']), (2, 2, 1))
        self.assertEqual(len(result['messages']), 2)
        for cell in (private, unknown):
            self.assertTrue(any(cell.coordinate in msg and cell.parent.title in msg for msg in result['messages']))
        lines = self.env['pb.cs.line'].search([('plan_id', '=', self.plan.id)])
        self.assertCountEqual(lines.mapped('quote'), [
            'Ask the team on Monday.', split.name + '\nhunter2x',
            'Please check this answer. %s Email password:' % split.name])
        for value in ('secret key', '1234'):
            self.assertNotIn(value, str(result) + str(lines.mapped('quote')))

    def test_t1_t13_t19_round_trip(self):
        drop = self.env.ref('pb_client_setup.q_ws_01')
        self.service.change_plan('include_question', drop.id, False)
        book = self.export()
        rows = self.rows(book)
        self.assertNotIn((drop.name, drop.example), rows)
        questions = self.plan._question_scope(False)
        for q in questions:
            cells = rows[q.name, q.example]
            self.assertEqual(cells[4].value, q.example)
            self.assertEqual(cells[5].value, q.detail)
            self.assertFalse(cells[1].value)
            self.assertFalse(cells[2].value)
        # A free-text cell can only supply an ordinary words answer.
        # Guided forms such as the two first-day boxes are tested separately.
        chosen = questions.filtered(lambda q: q.shape == 'choice' or (q.shape == 'words' and not q._pack()))[:10]
        self.assertEqual(len(chosen), 10)
        for q in chosen:
            rows[q.name, q.example][1].value = q._choices()[0]['label'] if q.shape == 'choice' else 'Start on Monday.'
        other = (questions - chosen).filtered(lambda q: q.shape == 'choice')[0]
        rows[other.name, other.example][1].value = 'We are unsure.'
        rows[chosen[0].name, chosen[0].example][2].value = 'Send a reminder on Friday.'
        raw = self.encoded(book)
        for _ in range(2):
            result = self.service.import_questions(raw)
            self.assertEqual(result, {'read': 11, 'matched': 10, 'unclear': 1,
                                      'remarks': 1, 'questions': [other.name]})
        answers = self.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id)])
        self.assertEqual(set(answers.question_id.ids), set(chosen.ids))
        self.assertEqual(set(answers.mapped('sheet_revision')), {1})
        self.assertEqual(self.env['pb.cs.line'].search_count([('plan_id', '=', self.plan.id)]), 2)
        self.assertFalse(self.env['pb.cs.requirement'].search([('answer_id', 'in', answers.ids)]))
        self.assertTrue(all(not r[1].value for r in self.rows(self.export()).values()))

    def expected_setup_questions(self):
        # Use the installed apps, independently of the question scope and
        # the pack registry, so a missing question fails the round trip.
        expected = {'payai_actions'}
        if 'pb_ask_hr_owner_id' in self.env['res.config.settings']._fields:
            expected.add('ask_hr_owner')
        if 'pb.updates.desk' in self.env:
            expected.add('sheet_details')
        if 'pb.policy.desk' in self.env:
            expected.add('policy_questions')
        if 'learn.settings' in self.env:
            expected.add('learning_guide')
        if 'pb.training' in self.env:
            expected.update({'course_reminders', 'certificate_reminders', 'course_limit',
                             'course_feedback', 'training_reports', 'country_courses'})
        if 'pb.hiring' in self.env:
            expected.update({'hiring_people', 'budget_people', 'joining_list', 'interview_rules', 'agency_wait'})
            if 'pb.joining.board' in self.env:
                expected.add('joining_papers')
        if 'pb.review.form' in self.env:
            expected.update({'review_date', 'review_scores'})
        return expected

    def test_setup_yes_no_workbook_across_languages(self):
        self.plan.area_ids.write({'enabled': True})
        for code in ('vi_VN', 'id_ID'):
            self.env['res.lang']._activate_lang(code)
        samples = {
            'policy_questions': ['yes', '4', '40'],
            'course_reminders': ['yes', '17', '45'],
            'certificate_reminders': ['yes', '72'],
            'course_feedback': ['yes', 'no', '8'],
            'training_reports': ['yes', 'weekly', 'training@example.invalid'],
            'learning_guide': ['yes'],
            'country_courses': ['yes', 'no', 'no', 'yes'],
            'interview_rules': ['yes', 'no', 'yes'],
            'joining_papers': ['on_accept', 'no', 'Front desk', 'Work pass'],
        }
        self.assertEqual(len(samples), 9)
        expected = self.expected_setup_questions() & samples.keys()
        if not expected:
            self.skipTest('No optional app with Yes or No questions is installed.')
        labels = {'vi_VN': ('Có', 'Không'), 'en_US': ('Yes', 'No'), 'id_ID': ('Ya', 'Tidak')}
        for source, target in [('vi_VN', 'en_US'), ('en_US', 'vi_VN')]:
            writer = self.service.with_context(lang=source)
            reader = self.service.with_context(lang=target)
            plan = writer._admin_plan()
            questions = plan._question_scope(False).filtered(lambda q: q.adapter_key in samples)
            self.assertCountEqual(questions.mapped('adapter_key'), expected)
            book = load_workbook(BytesIO(base64.b64decode(writer.download_questions()['file_b64'])))
            rows = self.rows(book)
            for answers_in in (source, 'id_ID'):
                with self.subTest(source=source, target=target, answers_in=answers_in):
                    for q in questions:
                        cells = rows[q.name, q.example]
                        self.assertIn(' / '.join(labels[source]), cells[3].value, q.adapter_key)
                        options = q._pack().choices(self.company)
                        parts = []
                        for spec, key in zip(options.values(), samples[q.adapter_key], strict=True):
                            if key in ('yes', 'no'):
                                yes, no = labels[answers_in]
                                parts.append(yes if key == 'yes' else no)
                            else:
                                parts.append(spec.get('choices', {}).get(key, key))
                        cells[1].value = ' | '.join(parts)
                    result = reader.import_questions(self.encoded(book))
                    self.assertEqual(result, dict(read=len(expected), matched=len(expected), unclear=0,
                                                  remarks=0, questions=[]))
                    saved = self.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id)])
                    self.assertCountEqual(saved.mapped('question_id.adapter_key'), expected)

    def test_setup_workbook_round_trip(self):
        # Exercise every installed stage 8 pack, including choices, whole
        # numbers, names and multi-row tables. Nothing is applied on import.
        from ..models.reading import _LOCAL_SETUP
        self.plan.area_ids.write({'enabled': True})
        person = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Sample recruiter', login='sample-recruiter@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)], group_ids=[Command.set(self.env.ref('base.group_user').ids)]))
        if 'pb.review.form' in self.env:
            year = self.service.env['pb.goal.cycle'].create(dict(name='Example year', company_id=self.company.id,
                date_start='2031-01-01', date_end='2031-12-31'))
            self.service.env['pb.review.form'].create(dict(cycle_id=year.id))
        samples = {
            'payai_actions': 'Look things up',
            'sheet_details': 'Yes',
            'ask_hr_owner': person.login,
            'policy_questions': 'Yes | 4 | 40',
            'course_reminders': 'Yes | 17 | 45',
            'certificate_reminders': 'Yes | 72',
            'course_limit': '12',
            'course_feedback': 'Yes | No | 8',
            'training_reports': 'Yes | Weekly | training@example.invalid',
            'learning_guide': 'Yes',
            'country_courses': 'Yes | No | No | Yes',
            'hiring_people': f'All other countries | {person.login} | | {person.name} | 2031-03-01 | 2031-03-08',
            'budget_people': person.name,
            'joining_list': 'Prepare a desk | To-do | HR | -3\nWelcome call | Meet the team | Hiring manager | 0',
            'joining_papers': 'When the candidate accepts the offer | No | Front desk | Work pass',
            'interview_rules': 'Yes | No | Yes',
            'agency_wait': '6',
            'review_scores': 'Example year | 50 | 30 | 20',
            'review_date': 'Example year | From a date HR chooses | 2031-11-10',
        }
        self.assertEqual(set(samples), set(_LOCAL_SETUP))
        book = self.export()
        rows = self.rows(book)
        questions = self.plan._question_scope(False).filtered(lambda q: q.adapter_key in samples)
        expected = self.expected_setup_questions()
        self.assertCountEqual(questions.mapped('adapter_key'), expected)
        for q in questions:
            cells = rows[q.name, q.example]
            self.assertNotIn('Leave this cell blank', cells[3].value)
            self.assertNotIn(person.login, cells[3].value)
            self.assertNotIn(person.name, cells[3].value)
            self.assertNotIn('Example year', cells[3].value)
            if q.shape == 'choice':
                lists = [rule for rule in cells[1].parent.data_validations.dataValidation
                         if cells[1].coordinate in rule.sqref]
                if q.adapter_key == 'review_date':
                    self.assertFalse(lists)  # The mode alone would omit the goal year.
                else:
                    self.assertEqual(len(lists), 1)
                    self.assertIn(samples[q.adapter_key], lists[0].formula1)
            cells[1].value = samples[q.adapter_key]
        raw = self.encoded(book)
        for _ in range(2):
            result = self.service.import_questions(raw)
            self.assertEqual(result, dict(read=len(questions), matched=len(questions), unclear=0, remarks=0, questions=[]))
        answers = self.plan.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id)])
        self.assertEqual(len(answers), len(questions))
        values = {a.question_id.adapter_key: a.value for a in answers}
        self.assertEqual(set(values), expected)
        self.assertEqual(values['payai_actions'], dict(look=True, prepare=False))
        self.assertTrue(all(a.sheet_revision == 1 and a._awaiting_confirmation() for a in answers))
        if 'ask_hr_owner' in expected:
            self.assertEqual(values['ask_hr_owner'], dict(owner=person.id))
        if 'pb.hiring' in self.env:
            self.assertEqual(values['agency_wait'], dict(months=6))
            self.assertEqual(values['budget_people'], dict(people=person.ids))
            self.assertEqual(values['hiring_people']['rows'][0]['recruiter'], person.id)
            self.assertEqual(values['joining_list']['lang'], 'en_US')
            self.assertEqual([r['days'] for r in values['joining_list']['rows']], [-3, 0])
        if 'pb.review.form' in self.env:
            self.assertEqual(values['review_date']['cycle'], str(year.id))
        self.assertFalse(self.plan.env['pb.cs.requirement'].search([('answer_id', 'in', answers.ids)]))

    def test_setup_workbook_old_dropdown_and_unrecognised_choice(self):
        q = self.service.env.ref('pb_client_setup.q_ws_16')
        book = self.export()
        cells = self.rows(book)[q.name, q.example]
        cells[3].value = 'Answer this question in Answers. Leave this cell blank.'
        cells[1].value = 'Decide'
        self.assertEqual(self.service.import_questions(self.encoded(book))['unclear'], 1)
        cells[1].value = next(c['label'] for c in q._choices() if c['key'] == 'prepare')
        self.assertEqual(self.service.import_questions(self.encoded(book))['matched'], 1)
        saved = self.plan.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id), ('question_id', '=', q.id)])
        self.assertEqual(saved.value, dict(prepare=True))

    def test_plain_workbook_answer_needs_individual_review(self):
        q = plain_section(self)
        self.plan.area_ids.filtered(lambda area: area.area_id == q.area_id).enabled = True
        book = self.export()
        self.rows(book)[q.name, q.example][1].value = next(c['label'] for c in q._choices() if c['key'] == 'clock')
        self.assertEqual(self.service.import_questions(self.encoded(book), 'Answers.xlsx')['matched'], 1)
        answer = self.plan.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id), ('question_id', '=', q.id)])
        self.service._save_answer(q.id, answer.revision, 'clarify', dict(words='Morning team'))
        self.assertEqual(answer.sheet_revision, answer.revision)
        review = self.service.review_settings()
        row = review['rows'][0]
        self.assertTrue(row['individual_only'])
        self.assertIn('Answers.xlsx', row['source'])
        self.assertEqual(row['kind'], 'draft')
        with self.assertRaisesRegex(UserError, 'Select settings'):
            self.service.change_review(review['token'], 'update', value=[answer.id])
        accepted = self.service.change_review(review['token'], 'accept', answer.id)
        self.service.change_review(accepted['token'], 'apply', answer.id)
        self.service._save_answer(q.id, answer.revision, 'clarify', dict(words='All staff'))
        saved = self.service.review_settings()['rows'][0]
        self.assertEqual(saved['kind'], 'updated')
        self.assertIn('Answers.xlsx', saved['source'])
        self.service._save_answer(q.id, answer.revision, 'save', dict(choice='both'))
        self.assertTrue(answer._awaiting_confirmation())
        self.assertIn('Entered by staff', self.service.review_settings()['rows'][0]['source'])

    def test_first_day_workbook_text_is_kept_for_clarification(self):
        question = self.env.ref('pb_client_setup.q_pe_15')
        book = self.export()
        cells = self.rows(book)[question.name, question.example]
        self.assertEqual(cells[3].value, 'Answer this question in Answers. Leave this cell blank.')
        cells[1].value = 'Start on Monday.'
        raw = self.encoded(book)
        for attempt in range(2):
            self.assertEqual(self.service.import_questions(raw), dict(
                read=1, matched=0, unclear=1, remarks=0, questions=[question.name]))
        self.assertFalse(self.env['pb.cs.answer'].search_count([
            ('plan_id', '=', self.plan.id), ('question_id', '=', question.id)]))
        lines = self.env['pb.cs.line'].search([
            ('plan_id', '=', self.plan.id), ('source', '=', 'sheet'), ('kind', '=', 'ask')])
        self.assertEqual(len(lines), 1)
        self.assertIn(question.name, lines.quote)
        self.assertIn(cells[1].value, lines.quote)

    def test_t13_t18_bad_file_other_company_and_live(self):
        book = self.export()
        raw = self.encoded(book)
        with self.assertRaises(UserError):
            self.env['pb.cs.plan'].import_questions(raw)
        with self.assertRaises(AccessError):
            self.service.with_user(self.env.ref('base.public_user')).download_questions()
        with self.assertRaises(AccessError):
            self.service.with_user(self.env.ref('base.public_user')).import_questions(raw)
        book.worksheets[1]['B2'] = '=1+1'
        for value in [self.encoded(book), 'not a sheet', None]:
            with self.assertRaises(UserError):
                self.service.import_questions(value)
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'training')
        with self.assertRaises(UserError):
            self.service.import_questions(raw)

    def test_old_sheet_skips_only_the_deferred_payday_answer(self):
        if 'pb.blueprint.studio' not in self.env:
            self.skipTest('Pay calendar is optional.')
        payday = self.env.ref('pb_client_setup.q_py_02')
        other = self.env.ref('pb_client_setup.q_ws_01')
        self.plan.area_ids.filtered(lambda line: line.area_id == payday.area_id).enabled = True
        with self.env.cr.savepoint() as point:
            start_pay_scheme(self.plan)
            book = self.export()
            rows = self.rows(book)
            rows[payday.name, payday.example][1].value = 'Last working day'
            rows[payday.name, payday.example][2].value = 'Keep this separate note.'
            rows[other.name, other.example][1].value = 'Fern'
            data = self.encoded(book)
            point.rollback()  # The draft no longer exists when the file returns.
        self.assertNotIn(payday, self.plan._question_scope(False))
        result = self.service.import_questions(data)
        self.assertEqual(result['messages'], ['We left out the payday answer because pay set-up has not started.'])
        self.assertEqual((result['matched'], result['unclear'], result['remarks']), (1, 0, 1))
        answers = self.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id)])
        self.assertEqual(answers.question_id, other)
        self.assertEqual(answers.value, {'words': 'Fern'})
        self.service.change_plan('include_question', payday.id, False)
        with self.assertRaisesRegex(UserError, 'changed or left the plan'):
            self.service.import_questions(data)

    def test_t13_t20_referred_and_changed_answers(self):
        q = self.env.ref('pb_client_setup.q_ws_01')
        book = self.export()
        cell = self.rows(book)[q.name, q.example][1]
        cell.value = 'Fern'
        self.service.import_questions(self.encoded(book))
        cell.value = 'Pine'
        self.assertEqual(self.service.import_questions(self.encoded(book))['unclear'], 1)
        answer = self.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id)])
        self.assertEqual(answer.value, {'words': 'Fern'})
        answer.delegated_to = self.env['pb.cs.contact'].create({'plan_id': self.plan.id,
            'name': 'Lake Spring', 'email': 'spring@example.invalid'})
        with self.assertRaises(UserError):
            self.service.import_questions(self.encoded(book))
        self.assertEqual(answer.value, {'words': 'Fern'})

    def test_t13_multiple_shifts_and_paths(self):
        # The fractional example needs a currency that accepts cents.
        usd = self.env.ref('base.USD')
        usd.active = True
        self.company.currency_id = usd
        book = self.export()
        rows = self.rows(book)
        q = self.env.ref('pb_client_setup.q_wf_01')
        rows[q.name, q.example][1].value = 'Day | 07:30 | 16:30 | 60\nNight | 19:30 | 04:30 | 60'
        path = self.service.env.ref('pb_client_setup.q_ap_17')
        currency = self.company.currency_id.name
        route = 'Their manager\nManager’s manager\nOnly above an amount | | 500 | ' + currency
        rows[path.name, path.example][1].value = route
        result = self.service.import_questions(self.encoded(book))
        self.assertEqual(result['matched'], 2)
        for answer in self.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id)]):
            if answer.question_id == path:
                answer.invalidate_recordset(['value'])
                self.assertEqual(answer.value['steps'], [{'who': 'manager'}])
                self.assertEqual(answer.value['limit'], dict(fact='amount', value=500, currency=currency,
                                                             step={'who': 'manager2'}))
                self.assertIs(type(answer.value['limit']['value']), int)
                self.assertIn('500 ' + currency, path._pack().preview(answer.value))
                fractional = self.service._sheet_value(path, route.replace('500', '500.25'))
                self.assertEqual(fractional['limit']['value'], 500.25)
                self.assertIn('500.25 ' + currency, path._pack().preview(fractional))
                self.assertTrue(self.service.review_settings()['rows'][-1]['needs_confirmation'])
            else:
                self.assertEqual(len(answer.value['rows']), 2)

    def test_approval_sheet_distinguishes_typed_and_stored_fractional_limits(self):
        currency = self.env.ref('base.VND')
        currency.active = True
        self.company.currency_id = currency
        path = self.service.env.ref('pb_client_setup.q_ap_17')
        route = 'Their manager\nManager’s manager\nOnly above an amount | | 500.25 | VND'
        with self.assertRaisesRegex(UserError, 'This currency has no cents'):
            self.service._sheet_value(path, route)
        pack = path._pack()
        rows = [dict(kind='manager'), dict(kind='manager2'), dict(kind='amount', amount=500.25, currency='VND')]
        stored = pack.from_answer(dict(rows=rows))
        self.assertEqual(stored['limit']['value'], 500.25)
        self.assertEqual(pack.clean(stored), stored)
        self.assertIn('500.25 VND', pack.preview(stored))
        rows[-1]['amount'] = 10**12
        self.assertEqual(pack.from_answer(dict(rows=rows))['limit']['value'], 10**12)
        for bad in (True, -1, float('inf'), float('nan'), 10**15, '1000000000000'):
            rows[-1]['amount'] = bad
            with self.assertRaises(UserError):
                pack.from_answer(dict(rows=rows))

    def test_t17_t19_catalogue_and_translated_sheet(self):
        questions = self.env['pb.cs.question'].search([])
        records = questions.get_external_id()
        bank = questions.filtered(lambda q: records[q.id].startswith('pb_client_setup.q_'))
        self.assertEqual(len(set(bank.mapped('bank_key'))), 353)
        self.assertEqual(set(bank.mapped('sequence')), set(range(1, 354)))
        self.plan.area_ids.write({'enabled': True})
        for code in ('en_US', 'vi_VN', 'id_ID'):
            if code not in dict(self.env['res.lang'].get_installed()):
                continue
            local = self.service.with_context(lang=code)
            file = local.download_questions()
            book = load_workbook(BytesIO(base64.b64decode(file['file_b64'])))
            rows = self.rows(book)
            q = local.env.ref('pb_client_setup.q_ex_07')
            if q._pack().later(local.env.company):
                q = local.env.ref('pb_client_setup.q_ws_08')
            self.assertIn((q.name, q.example), rows)
            self.assertEqual(rows[q.name, q.example][5].value, q.detail)
            if code != 'en_US':
                self.assertNotEqual(q.example, q.with_context(lang='en_US').example)
                self.assertNotEqual(book.worksheets[1]['D1'].value, 'How to answer')
            for sheet in book:
                self.assertFalse(any('odoo' in str(cell.value).lower() for line in sheet for cell in line))
            rows[q.name, q.example][1].value = q._choices()[0]['label']
            self.assertEqual(self.service.import_questions(self.encoded(book))['matched'], 1)
