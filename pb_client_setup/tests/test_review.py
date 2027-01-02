from pathlib import Path
import runpy
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..models.setting_adapters import Approval
from .common import plain_section


@tagged('post_install', '-at_install')
class TestReview(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.company = cls.env['res.company'].create({'name': 'Fern Hollow Training'})
        cls.service = cls.env['pb.cs.plan'].with_company(cls.company)
        cls.plan = cls.service._admin_plan()

    def answer(self, key, value, state='answered'):
        question = plain_section(self) if key == 'plain' else self.env.ref('pb_client_setup.q_' + key)
        self.plan.area_ids.filtered(lambda area: area.area_id == question.area_id).enabled = True
        return self.env['pb.cs.answer'].create({'plan_id': self.plan.id, 'question_id': question.id,
            'state': state, 'value': value, 'revision': 1, 'answered_by': self.env.uid})

    def change(self, action='update', answer=None, value=None):
        return self.service.change_review(self.service.review_settings()['token'], action, answer and answer.id, value)

    def test_t3_shifts_retry_and_provenance(self):
        if 'pb.workforce.setup' not in self.env:
            self.skipTest('Workforce is optional.')
        shifts = [{'name': name, 'start': first, 'end': last, 'break': '30'} for name, first, last in [
            ('Dawn', '06:00', '14:00'), ('Day', '14:00', '22:00'), ('Night', '22:00', '06:00')]]
        answer = self.answer('wf_01', {'rows': shifts})
        token = self.service.review_settings()['token']
        self.assertEqual(self.change()['rows'][0]['kind'], 'draft')
        result = self.change(value=[answer.id])
        self.assertEqual(result['rows'][0]['kind'], 'updated', result)
        with self.assertRaises(UserError):
            self.service.change_review(token, 'update')
        self.change()
        answer.revision += 1
        self.assertEqual(self.change()['rows'][0]['kind'], 'updated')
        actual = self.env['hr.shift.template'].search([('company_id', '=', self.company.id)])
        self.assertEqual(len(actual), 3)
        self.assertEqual(actual.filtered('is_overnight').name, 'Night')
        facts = self.env['pb.settings'].with_company(self.company).step_facts(['workforce_workspace/setup'])
        self.assertIn('Night', facts['sources']['workforce_workspace/setup']['sentence'])
        self.assertEqual(self.env['pb.settings.source'].search_count([('company_id', '=', self.company.id)]), 1)

    def test_t4_t5_t18_draft_skip_and_live(self):
        payday = self.answer('py_02', {'choice': 'other', 'words': 'After the last boat arrives.'})
        self.answer('co_01', {'rows': [{'0': 'Never applied'}]}, 'skipped')
        data = self.change()
        self.assertEqual([row['kind'] for row in data['rows']], ['draft'])
        self.assertEqual(len(data['skipped']), 1)
        self.assertEqual(self.company.name, 'Fern Hollow Training')
        self.assertEqual(self.change('reject', payday)['rows'][0]['kind'], 'rejected')
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'yes')
        self.assertTrue(self.service.review_settings()['live'])
        with self.assertRaises(UserError):
            self.change()

    def test_t6_extra_approver_above_threshold(self):
        if 'biz.approval.workflow' not in self.env:
            self.skipTest('Approvals are optional.')
        from odoo.addons.biz_approval_workflow.models.definition import condition_holds
        adapter = Approval(self.service.env, self.env.ref('pb_client_setup.q_ar_01'))
        steps = adapter._steps({'rows': [{'kind': 'manager'}, {'kind': 'manager2'},
            {'kind': 'amount', 'amount': '500', 'currency': self.company.currency_id.name}]})
        self.assertEqual([s['who']['mode'] for s in steps], ['manager', 'skip'])
        self.assertFalse(condition_holds(steps[-1]['condition'], {'amount': 500}))
        self.assertTrue(condition_holds(steps[-1]['condition'], {'amount': 501}))
        for code in ('VND', 'SGD'):
            self.company.currency_id = self.env.ref('base.' + code)
            amount = dict(kind='amount', amount='500.000', currency=code)
            raw = dict(rows=[dict(kind='manager'), dict(kind='manager2'), amount])
            if code == 'VND':
                self.assertEqual(adapter._steps(raw)[-1]['condition']['value'], 500000)
            else:
                with self.assertRaisesRegex(UserError, 'Type 1000'):
                    adapter._steps(raw)
            amount['amount'] = '0'
            with self.assertRaises(UserError):
                adapter._steps(raw)

    def test_t6_published_route_walks_two_amounts(self):
        if 'pb.approval.inbox' not in self.env:
            self.skipTest('Approvals are optional.')

        def make_user(name):
            return self.env['res.users'].with_context(no_reset_password=True).create({
                'name': name, 'login': name.lower().replace(' ', '-') + '@example.invalid',
                'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
                'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})

        first, second, sender = map(make_user, ('Ivy Willow', 'Juniper Field', 'Pearl Hill'))
        row = self.answer('ap_17', dict(mode='steps', steps=[dict(who='person', person=first.id)],
            limit=dict(fact='amount', value=500, step=dict(who='person', person=second.id))))
        warnings = self.service.review_settings()['rows'][0]['confirmations']
        result = self.change('apply', row, {'confirm': [w['code'] for w in warnings]})
        self.assertEqual(result['rows'][0]['kind'], 'updated', result)
        cases = self.plan._check_page('approvals')['rows']
        self.assertGreaterEqual(len(cases), 3)
        _, saved, _ = self.plan._check_inputs(self.plan._check_areas()['approvals'][0])
        compared = self.plan._past_results('approvals', saved,
            [['Aspen', cases[-1]['title'], '501', cases[-1]['outcome']]])
        self.assertEqual(compared['same'], 1)
        self.assertNotEqual(cases[-1]['outcome'], cases[-2]['outcome'])
        inbox = self.env['pb.approval.inbox'].with_company(self.company)
        for amount, path in [(500, [first]), (501, [first, second])]:
            made = inbox.with_user(sender).ask({'name': 'New chairs', 'amount': amount})
            request = self.env['biz.approval.request'].browse(made['request_id'])
            for user in path:
                step = request.step_ids.filtered(lambda s: s.status == 'active')
                self.assertEqual(step.seat_ids.acting_user_id, user)
                inbox.with_user(user).decide(request.id, step.key, 'approve')
            self.assertIn(request.state, ('approved', 'applied'))

    def test_t7_overtime_needs_review(self):
        if 'pb.work.rules' not in self.env:
            self.skipTest('Dated rules are optional.')
        self.env['hr.shift.template'].create(dict(name='Office', code='T7', company_id=self.company.id,
                                                   start_hour=8, end_hour=16, break_duration=0))
        start = self.env.ref('pb_client_setup.q_wf_13')._pack()._suggested()
        row = self.answer('wf_13', dict(rules=dict(date_from=start, groups=[
            dict(key='standard', name='Standard', method='blocks', block=30)])))
        self.assertEqual(self.change()['rows'][0]['kind'], 'draft')
        rules = self.env['pb.work.rules'].with_company(self.company)
        self.assertFalse(rules.load_settings()['id'])
        result = self.change('apply', row)
        self.assertEqual(result['rows'][0]['kind'], 'updated', result)
        actual = rules.load_settings()
        self.assertEqual(actual['state'], 'active')
        sample = {'start': 480, 'normal_end': 960, 'end': 960, 'first': 480, 'last': 1004}
        self.assertEqual(rules.preview(actual['values'], sample)[0]['overtime_hours'], .5)

    def test_todo_stale_and_denied(self):
        row = self.answer('co_06', {'rows': [{'0': 'Vietnamese'}]})
        self.assertEqual(self.change('todo', row, 'planned')['rows'][0]['todo'], 'planned')
        old = self.service.review_settings()
        row.revision += 1
        with self.assertRaises(UserError):
            self.service.change_review(old['token'], 'todo', row.id, 'done')
        client = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Lime Orchard', 'login': 'lime-review@example.invalid',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('pb_client_setup.group_cs_client').ids)]})
        with self.assertRaises(AccessError):
            self.service.with_user(client).review_settings()

    def test_home_company_mismatch_stops_profile_change(self):
        original = self.env.user.company_id.phone
        company = self.answer('co_03', dict(phone='555 0102', email='', website=''))
        result = self.change(value=[company.id])
        self.assertTrue(result['rows'][0]['read_only'])
        self.assertIn('main company', result['rows'][0]['issue'])
        self.assertEqual(original, self.env.user.company_id.phone)
        self.assertFalse(self.company.phone)

    def test_one_failure_rolls_back_its_shifts_only(self):
        if 'pb.workforce.setup' not in self.env:
            self.skipTest('Workforce is optional.')
        admin = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Maple Brook', 'login': 'maple-review@example.invalid',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set([self.env.ref('base.group_system').id,
                                       self.env.ref('hr_attendance.group_hr_attendance_manager').id])]})
        self.service = self.service.with_user(admin)
        shifts = self.answer('wf_01', {'rows': [
            {'name': 'Early', 'start': '06:00', 'end': '14:00', 'break': '0'},
            {'name': 'Late', 'start': '10:00', 'end': '10:00', 'break': '0'}]})
        company = self.answer('co_03', dict(phone='555 0102', email='', website=''))
        result = self.change(value=[company.id, shifts.id])
        self.assertEqual(self.company.phone, '555 0102', result)
        self.assertTrue(result['rows'][-1]['blocked'])
        self.assertFalse(self.env['hr.shift.template'].search_count([('company_id', '=', self.company.id)]))

    def test_plain_correction_survives_notes_files_and_restore(self):
        answer = self.answer('plain', dict(choice='clock', words=''))
        correction = dict(choice='both', words='')
        self.change('accept', answer, correction)
        self.change(value=[answer.id])
        self.assertEqual(self.service.review_settings()['rows'][0]['kind'], 'updated')

        def check():
            row = self.service.review_settings()['rows'][0]
            self.assertTrue(row['corrected'])
            self.assertEqual((row['kind'], row['value']), ('updated', correction))

        self.service._save_answer(answer.question_id.id, answer.revision, 'clarify', dict(words='Morning team'))
        check()
        self.service._attach_answer_file(answer.question_id.id, answer.revision, 'team.txt', b'Morning team')
        check()
        for action in ('skip', 'restore'):
            self.service._save_answer(answer.question_id.id, answer.revision, action)
        check()
        answer.sheet_revision = answer.revision
        self.service._save_answer(answer.question_id.id, answer.revision, 'save', dict(choice='clock'))
        check()
        self.service._save_answer(answer.question_id.id, answer.revision, 'save', dict(choice='other', words='Ask first'))
        row = self.service.review_settings()['rows'][0]
        self.assertFalse(row['corrected'])
        self.assertEqual(row['value'], answer.value)

    def _plain_line(self, choice='clock'):
        q = plain_section(self)
        self.plan.area_ids.filtered(lambda area: area.area_id == q.area_id).enabled = True
        source = self.plan.env['pb.cs.source'].create(dict(plan_id=self.plan.id, author_id=self.env.uid,
            day=fields.Date.today(), name='Policies.pdf', kind='files'))
        return self.plan.env['pb.cs.line'].create(dict(plan_id=self.plan.id, area_id=q.area_id.id,
            target_id=q.id, author_id=self.env.uid, source='files', kind='manual',
            statement='Access policy', quote='Access policy', proposal=dict(choice=choice, words=''),
            evidence=[dict(key='s%s' % source.id, kind='files', quote='Access policy', revision=source.revision)]))

    def test_individual_plain_failure_is_cleaned_and_recorded(self):
        from ..models.setting_adapters import Section
        line = self._plain_line()
        self.plan._accept_proposal(line, False)
        answer = line.accepted_id
        self.change('accept', answer)
        sources = self.env['pb.settings.source'].sudo()
        before = sources.search([('company_id', '=', self.company.id)]).ids
        setting = self.service.env.ref('pb_client_setup.q_wf_24')._pack()
        original = setting.current(self.company)
        with patch.object(Section, 'apply', side_effect=UserError('private_field_name')):
            row = self.change('apply', answer)['rows'][0]
        self.assertEqual(setting.current(self.company), original)
        self.assertTrue(row['save_failed'])
        self.assertEqual(row['issue'], 'Open this setting and check the details before trying again.')
        self.assertNotIn('private_field_name', str(row))
        self.assertEqual(answer._current_requirement().decision, 'accepted')
        self.assertEqual(sources.search([('company_id', '=', self.company.id)]).ids, before)

    def test_file_source_survives_notes_files_skip_restore_and_requires_individual_acceptance(self):
        line = self._plain_line()
        self.plan._accept_proposal(line, False)
        answer = line.accepted_id

        def check():
            row = self.service.review_settings()['rows'][0]
            self.assertEqual(row['kind'], 'draft')
            self.assertEqual(line.accepted_revision, answer.revision)
            self.assertTrue(row['individual_only'])
            self.assertFalse(row.get('read_only') or row.get('needs_confirmation'))
            self.assertIn("From the client's file Policies.pdf", row['source'])
            self.assertIn('the client has not checked this', row['source'])
            with self.assertRaisesRegex(UserError, 'Select settings'):
                self.change(value=[answer.id])

        check()
        self.service._save_answer(line.target_id.id, answer.revision, 'clarify', dict(words='Morning team'))
        check()
        self.service._attach_answer_file(line.target_id.id, answer.revision, 'note.txt', b'Morning team')
        check()
        for action in ('skip', 'restore'):
            self.service._save_answer(line.target_id.id, answer.revision, action)
            self.assertEqual(line.accepted_revision, answer.revision)
        check()
        lines, skipped = self.service._review_lines(self.plan)
        with self.assertRaisesRegex(UserError, 'accept this answer'):
            self.service._apply_answer(*lines[0][1:], individual=True)
        self.assertEqual(self.change('accept', answer)['rows'][0]['kind'], 'set')
        with self.assertRaisesRegex(UserError, 'Select settings'):
            self.change(value=[answer.id])
        self.assertEqual(self.change()['rows'][0]['kind'], 'set')
        self.assertEqual(self.change('apply', answer)['rows'][0]['kind'], 'updated')
        def still_saved():
            row = self.service.review_settings()['rows'][0]
            self.assertEqual(row['kind'], 'updated')
            self.assertIn('Policies.pdf', row['source'])
            self.assertTrue(row['individual_only'])
            self.assertEqual(line.accepted_revision, answer.revision)

        self.service._save_answer(line.target_id.id, answer.revision, 'clarify', dict(words='All teams'))
        still_saved()
        for action in ('skip', 'restore'):
            self.service._save_answer(line.target_id.id, answer.revision, action)
        still_saved()
        self.service._attach_answer_file(line.target_id.id, answer.revision, 'extra.txt', b'All teams')
        still_saved()
        self.service._save_answer(line.target_id.id, answer.revision, 'save', dict(choice='clock'))
        still_saved()
        self.service._save_answer(line.target_id.id, answer.revision, 'save', dict(choice='both'))
        self.assertTrue(answer._awaiting_confirmation())
        changed = self.service.review_settings()['rows'][0]
        self.assertTrue(changed['individual_only'])
        self.assertEqual(changed['kind'], 'draft')
        self.assertIn('Entered by staff', changed['source'])
        self.assertNotIn('Policies.pdf', changed['source'])
        with self.assertRaisesRegex(UserError, 'Select settings'):
            self.change(value=[answer.id])

    def test_hidden_correction_does_not_hide_a_matching_save(self):
        answer = self.answer('plain', dict(choice='clock', words=''))
        self.change('accept', answer, dict(choice='both'))
        self.assertEqual(self.change(value=[answer.id])['rows'][0]['kind'], 'updated')
        self.service._save_answer(answer.question_id.id, answer.revision, 'save', dict(choice='both'))
        row = self.service.review_settings()['rows'][0]
        self.assertFalse(row['corrected'])
        self.assertEqual(row['kind'], 'updated')
        self.service._save_answer(answer.question_id.id, answer.revision, 'save', dict(choice='clock'))
        row = self.service.review_settings()['rows'][0]
        self.assertTrue(row['corrected'])
        self.assertEqual(row['kind'], 'updated')
        self.assertEqual(row['value']['choice'], 'both')

    def test_document_warns_about_a_missing_number_without_blocking_use(self):
        line = self._plain_line()
        quote = 'Section 4. Clock access starts after 15 days.'
        line.write(dict(quote=quote, evidence=[dict(line.evidence[0], quote=quote)]))
        doc = self.service._document(self.plan, self.plan.env['pb.cs.contact'])
        item = next(r for r in doc['lines'] if r['entry'] == line.id)
        self.assertEqual(item['warning'], 'The file also mentions 15. Check this before you use it.')
        self.service._change_document('accept', doc['token'], item['number'])
        self.assertEqual(line.accepted_id.value['choice'], 'clock')

    def test_document_replacement_checks_the_answer_revision_too(self):
        answer = self.answer('plain', dict(choice='both', words=''))
        line = self._plain_line()
        doc = self.service._document(self.plan, self.plan.env['pb.cs.contact'])
        item = next(r for r in doc['lines'] if r['entry'] == line.id)
        self.assertEqual(item['replace_revision'], answer.revision)
        with self.assertRaises(UserError):
            self.service._decide_proposal(line.id, line.revision, 'accept', answer_revision=answer.revision)
        with self.assertRaises(UserError):
            self.service._decide_proposal(line.id, line.revision, 'accept', replace=True,
                                           answer_revision=answer.revision - 1)
        self.assertFalse(line.accepted_id)
        self.assertEqual(answer.value['choice'], 'both')
        self.service._change_document('accept', doc['token'], item['number'], replace=True,
                                      answer_revision=item['replace_revision'])
        self.assertEqual(line.accepted_id, answer)
        self.assertEqual(answer.value['choice'], 'clock')
        self.assertEqual(answer.revision, item['replace_revision'] + 1)

    def test_equal_plain_suggestion_keeps_saved_decision(self):
        answer = self.answer('plain', dict(choice='both', words=''))
        self.change('accept', answer)
        self.change(value=[answer.id])
        line = self._plain_line('both')
        revision = answer.revision
        with self.assertRaisesRegex(UserError, 'Already answered this way'):
            self.plan._accept_proposal(line, False)
        self.assertEqual(answer.revision, revision)
        self.assertFalse(line.accepted_id)
        document = self.service._document(self.plan, self.plan.env['pb.cs.contact'])
        item = next(r for r in document['lines'] if r['entry'] == line.id)
        self.assertFalse(item['proposal'])
        self.assertTrue(item['already_answered'])
        self.assertEqual(self.service.review_settings()['rows'][0]['kind'], 'updated')

    def test_plain_autosave_hides_correction_until_original_returns(self):
        answer = self.answer('plain', dict(choice='clock', words=''))
        self.change('accept', answer, dict(choice='both'))

        def save(choice):
            self.service._save_answer(answer.question_id.id, answer.revision, 'save', dict(choice=choice))
            return self.service.review_settings()['rows'][0]

        self.assertFalse(save('both')['corrected'])
        restored = save('clock')
        self.assertTrue(restored['corrected'])
        self.assertEqual(restored['value']['choice'], 'both')
        self.assertFalse(save('both')['corrected'])
        self.change('accept', answer)
        self.assertFalse(save('clock')['corrected'])

    def test_rejected_correction_cannot_return_on_another_note(self):
        answer = self.answer('plain', dict(choice='clock', words=''))
        self.change('accept', answer, dict(choice='both'))
        self.service._save_answer(answer.question_id.id, answer.revision, 'clarify', dict(words='Morning team'))
        self.change('reject', answer)
        self.service._save_answer(answer.question_id.id, answer.revision, 'clarify', dict(words='Both teams'))
        row = self.service.review_settings()['rows'][0]
        self.assertFalse(row['corrected'])
        self.assertEqual(row['value'], answer.value)

    def test_older_correction_needs_a_matching_original(self):
        answer = self.answer('plain', dict(choice='clock', words=''))
        self.change('accept', answer, dict(choice='both'))
        answer.revision += 1
        self.service._save_answer(answer.question_id.id, answer.revision, 'clarify', dict(words='Morning team'))
        self.assertTrue(self.service.review_settings()['rows'][0]['corrected'])
        answer.write(dict(revision=answer.revision + 1, value=dict(choice='other', words='Ask first')))
        self.service._save_answer(answer.question_id.id, answer.revision, 'clarify', dict(words='Both teams'))
        self.assertFalse(self.service.review_settings()['rows'][0]['corrected'])

    def test_only_an_actual_change_on_accept_is_a_correction(self):
        answer = self.answer('plain', dict(choice='clock', words='Morning team'))
        for choice in ('clock', 'both'):
            answer.revision += 1
            row = self.change('accept', answer, dict(choice=choice))['rows'][0]
            self.assertEqual(row['corrected'], choice != 'clock')
            requirement = self.env['pb.cs.requirement'].search([
                ('answer_id', '=', answer.id), ('revision', '=', answer.revision)])
            self.assertEqual(requirement.accepted_correction or False,
                             requirement.reviewed if choice != 'clock' else False)

    def test_roles_are_notes_even_after_an_earlier_acceptance(self):
        from ..models.setting_adapters import adapter_for
        value = {'rows': [{'0': 'Shift lead', '1': 'Payroll', '2': self.company.name}]}
        answer = self.answer('ws_19', value)
        self.assertIsNone(adapter_for(self.env, answer.question_id))
        self.service._save_review(answer, answer._current_requirement(), dict(decision='accepted', reviewed=value))

        def counts():
            return [self.env[model].search_count([]) for model in (
                'res.users', 'pb.access.request', 'pb.access.delegation', 'mail.mail')]

        before = counts()
        row = self.change()['rows'][0]
        self.assertEqual(row['kind'], 'manual')
        self.assertEqual(row['link']['action'], 'biz_access.action_pb_access_board')
        self.assertIn('Shift lead', row['text'])
        for action, posted in [('apply', value), ('accept', value), ('update', [answer.id])]:
            with self.assertRaises(UserError):
                self.change(action, answer, posted)
        self.assertEqual(counts(), before)

    def test_earlier_review_completion_means_the_manager_finished(self):
        answer = self.answer('ta_06', dict(choice='complete', words=''))
        migration = Path(__file__).parents[1] / 'migrations/19.0.18.0.0/end-migrate.py'
        runpy.run_path(str(migration))['migrate'](self.env.cr, '19.0.17.18.0')
        self.assertEqual(answer.value['choice'], 'manager_done')
        self.assertEqual(answer.released_value['choice'], 'complete')
        self.assertEqual((answer.revision, answer.state), (1, 'answered'))

    def test_stage_eight_upgrade_keeps_old_headings_and_review_choices(self):
        path = Path(__file__).parents[1] / 'migrations/19.0.18.0.0'
        role = self.answer('ws_19', {'rows': [{'0': 'Coordinator', '3': 'April', '4': 'Training', '5': 'Deputy'}]})
        supplier = self.answer('ws_21', {'rows': [{'0': 'Printing', '4': 'No access'}]})
        review = self.answer('ta_06', {'choice': 'release'})
        for stage in ('pre', 'post', 'end'):
            runpy.run_path(str(path / (stage + '-migrate.py')))['migrate'](self.env.cr, '19.0.17.18.0')
        self.assertEqual(role.revision, 1)
        self.assertIn('Access dates: April', role._answer_text())
        self.assertIn('Cover: Deputy', role._answer_text())
        self.assertIn('Allowed access: No access', supplier._answer_text())
        self.assertEqual(supplier.state, 'open')
        self.assertEqual(review.state, 'open')
        self.assertIn('When it is shared', review._answer_text())
        self.assertEqual([c['key'] for c in review.question_id._choices()], ['manager_done', 'date'])
        with self.assertRaises(UserError):
            review.question_id._clean_answer({'choice': 'release'})
        rows = self.service.review_settings()['rows']
        self.assertEqual([(r['id'], r['kind']) for r in rows], [(role.id, 'manual')])

    def test_stage_eight_upgrade_keeps_evidence_visible_and_skips_current_answers(self):
        migration = Path(__file__).parents[1] / 'migrations/19.0.18.0.0/end-migrate.py'
        migrate = runpy.run_path(str(migration))['migrate']
        old = self.answer('ws_21', {'rows': [{'0': 'Printing', '4': 'No access'}]})
        old.write(dict(clarification='Check with our team.', clarification_revision=old.revision))
        attachment = self.env['ir.attachment'].create(dict(
            name='Terms.pdf', raw=b'%PDF-1.4', res_model=old._name, res_id=old.id))
        item = self.env['pb.cs.answer.file'].create(dict(
            answer_id=old.id, name=attachment.name, attachment_id=attachment.id, added_by=self.env.uid))
        migrate(self.env.cr, '19.0.17.18.0')
        self.assertEqual(old.state, 'talk')
        self.assertIn(item, self.plan._topic_files(False))
        row = next(r for r in self.service.review_settings()['rows'] if r['id'] == old.id)
        self.assertIn(old.clarification, row['text'])
        self.assertIn(attachment.name, row['text'])
        original = old.released_value
        old.write(dict(value={'rows': [{'0': 'Office supplies'}]}, state='answered'))
        current_key = old.current_value_key
        self.assertTrue(current_key)
        migrate(self.env.cr, '19.0.17.18.0')
        self.assertEqual((old.state, old.current_value_key, old.released_value), ('answered', current_key, original))
        self.assertFalse(old.released_current)

    def test_stage_eight_review_links(self):
        for key, action, lens in (
                ('ws_01', False, None), ('ws_19', 'biz_access.action_pb_access_board', None),
                ('ws_13', 'pb_tenancy.action_support_access', None),
                ('ws_17', 'pb_home_hub.action_pb_home_hub', 'policies'),
                ('hi_01', 'pb_hiring.action_pb_hiring_countries', None),
                ('op_02', 'pb_hiring.action_pb_hiring_hub', 'workspace_settings'),
                ('le_12', 'pb_learning_hub.action_pb_learning_hub', 'workspace_settings'),
                ('ta_05', 'pb_talent_hub.action_pb_talent_hub', 'workspace_settings'),
                ('in_11', 'pb_people_hub.action_pb_people_hub', 'plan')):
            with self.subTest(question=key):
                q = self.env.ref('pb_client_setup.q_' + key)
                link = self.service._manual_link(q)
                self.assertEqual(link['action'], action if action and self.env.ref(action, False) else False)
                self.assertEqual(link['context'].get('pb_lens'), lens)

    def test_existing_access_request_does_not_repeat(self):
        self._check_access_request(imported=False)

    def test_imported_role_keeps_the_same_pending_request_after_a_note(self):
        self._check_access_request(imported=True)

    def test_corrected_role_keeps_one_request_through_client_edits_and_approval(self):
        self._check_access_request(imported=True, corrected=True)

    def test_refusal_after_note_without_correction(self):
        self._check_access_request(imported=True, reject=True)

    def test_refusal_after_note_and_file_with_correction(self):
        self._check_access_request(imported=True, corrected=True, reject=True)

    def test_refusal_while_skipped_survives_restore(self):
        self._check_access_request(imported=True, reject=True, during='skip')

    def test_corrected_refusal_while_skipped_survives_restore(self):
        self._check_access_request(imported=True, corrected=True, reject=True, during='skip')

    def test_refusal_while_talking_survives_saving_the_same_role(self):
        self._check_access_request(imported=True, reject=True, during='talk')

    def test_corrected_refusal_while_talking_survives_saving_the_same_role(self):
        self._check_access_request(imported=True, corrected=True, reject=True, during='talk')

    def test_refusal_leaves_a_different_role_as_a_note(self):
        self._check_access_request(imported=True, reject=True, during='change')

    def test_refusal_clears_hidden_correction_after_a_different_role(self):
        self._check_access_request(imported=True, corrected=True, reject=True, during='change')

    def test_busy_plan_defers_only_the_later_revisions(self):
        self._check_access_request(imported=True, corrected=True, reject=True, during='busy')

    def test_busy_plan_recovers_refusal_without_a_carried_row(self):
        self._check_access_request(imported=True, reject=True, during='busy')

    def test_note_after_refused_discussion_reopens_the_role(self):
        self._check_access_request(imported=True, corrected=True, reject=True, during='talk', after='note')

    def test_file_after_refused_discussion_reopens_the_role(self):
        self._check_access_request(imported=True, reject=True, during='talk', after='file')

    def test_note_after_deferred_refusal_reopens_the_role(self):
        self._check_access_request(imported=True, corrected=True, reject=True, during='busy', after='note')

    def _check_access_request(self, *, imported, corrected=False, reject=False, during=None, after=None):
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Meadow Stone', 'login': 'meadow-review@example.invalid',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})
        group = self.env['res.groups'].create({'name': 'Fern Hollow training register'})
        ability = self.env['pb.role.ability'].create({
            'technical_key': 'training-register-role-review', 'name': 'Read training register',
            'description': 'Training example', 'area': 'system', 'group_ids': [Command.set(group.ids)]})
        role = self.env['pb.role.profile'].create({
            'name': 'Training register reader', 'description': 'Training example', 'area': 'system',
            'ability_ids': [Command.set(ability.ids)]})
        accepted = {'rows': [{'0': user.name, '1': role.name, '2': self.company.name}]}
        original = {'rows': [{**accepted['rows'][0], '1': 'Earlier role'}]} if corrected else accepted
        row = self.answer('ws_19', original)
        actor = self.service
        self.env['pb.access.request']._approval_seed_default(self.company)
        if corrected or reject:
            users = self.env['res.users'].with_context(no_reset_password=True)
            contact_user = users.create(dict(name='Fern Lane', login='role-contact@example.invalid',
                company_id=self.company.id, company_ids=[Command.set(self.company.ids)],
                group_ids=[Command.set(self.env.ref('pb_client_setup.group_cs_client').ids)]))
            self.plan.main_contact_id = self.env['pb.cs.contact'].create(dict(plan_id=self.plan.id,
                name=contact_user.name, email=contact_user.login, user_id=contact_user.id))
            actor = self.env['pb.cs.plan'].with_user(contact_user)
            approver = users.create(dict(name='Willow Glen', login='role-checker@example.invalid',
                company_id=self.company.id, company_ids=[Command.set(self.company.ids)],
                group_ids=[Command.set(self.env.ref('base.group_user').ids)]))
            approver.write({'group_ids': [Command.link(self.env.ref('biz_access.group_access_manager').id)]})
            responsibility = self.env['biz.approval.role'].search([('key', '=', 'approver')], limit=1)
            holders = self.env['biz.approval.responsibility']
            holders.search([('company_id', '=', self.company.id),
                            ('role_id', '=', responsibility.id)]).write({'active': False})
            holders.create(dict(company_id=self.company.id, role_id=responsibility.id, scope_key='',
                                scope_label=self.company.name, user_id=approver.id))
        if imported:
            row.write(dict(sheet_revision=row.revision, sheet_filename='Roles.xlsx'))
        # Recreate an already submitted request on the owning board. There
        # is no longer a route from a new answer to a role request.
        board = self.env['pb.access'].with_company(self.company)
        self.assertTrue(board._roles_route_live())
        pending = board.grant(role.id, user.id)
        self.assertTrue(pending.get('pending'), pending)
        self.env['pb.cs.requirement'].create(dict(
            answer_id=row.id, revision=row.revision, decision='pending', reviewed=accepted,
            request_ref=pending['request_id'], records=[pending['access_request_id']],
            fingerprint=self.service._fingerprint(row, accepted),
            accepted_correction=accepted if corrected else False,
            correction_base=dict(value=original) if corrected else False))
        migration = Path(__file__).parents[1] / 'migrations/19.0.18.0.0/end-migrate.py'
        runpy.run_path(str(migration))['migrate'](self.env.cr, '19.0.17.18.0')
        result = self.service.review_settings()['rows'][0]
        self.assertEqual(result['kind'], 'pending', result)
        if imported:
            actor._save_answer(row.question_id.id, row.revision, 'clarify', dict(words='Morning staff'))
            pending = self.service.review_settings()['rows'][0]
            self.assertEqual((pending['kind'], pending['request']), ('pending', result['request']))
            self.assertIn('Roles.xlsx', pending['source'])
            if corrected:
                self.assertTrue(pending['corrected'])
                actor._attach_answer_file(row.question_id.id, row.revision, 'hours.txt', b'Morning staff')
                if not reject:
                    actor._save_answer(row.question_id.id, row.revision, 'save', original)
                    self.assertFalse(row._awaiting_confirmation())
                pending = self.service.review_settings()['rows'][0]
                self.assertEqual((pending['kind'], pending['request']), ('pending', result['request']))
                self.assertTrue(pending['corrected'])
            with self.assertRaisesRegex(UserError, 'Choose a current row'):
                self.change('apply', row)
        self.assertEqual(self.change()['rows'][0]['request'], result['request'])
        request = self.env['biz.approval.request'].browse(result['request'])
        saved = self.env['pb.cs.requirement'].search([('answer_id', '=', row.id), ('decision', '=', 'pending')])
        self.assertEqual(len(saved), 1)
        source = self.env['pb.access.request'].browse(saved.records)
        self.assertEqual(source.approval_request_id, request)
        self.assertEqual(len(source), 1)
        self.assertNotIn(group, user.all_group_ids)
        if reject:
            if during in ('skip', 'talk'):
                actor._save_answer(row.question_id.id, row.revision, during)
            elif during == 'change':
                different = {'rows': [{**original['rows'][0], '1': 'Another role'}]}
                actor._save_answer(row.question_id.id, row.revision, 'save', different)
            step = request.step_ids.filtered(lambda item: item.status == 'active')
            engine = self.env['biz.approval.engine'].with_user(approver).with_company(self.company)

            def refuse():
                engine.decide(request.id, step.key, 'reject', 'Please check who needs this role.')
                self.env.invalidate_all()
                self.assertEqual(source.state, 'rejected')
                self.assertEqual(saved.decision, 'rejected')
                self.assertNotIn(group, user.all_group_ids)

            def add_information():
                if after == 'file':
                    actor._attach_answer_file(row.question_id.id, row.revision, 'reason.txt', b'New duties')
                else:
                    actor._save_answer(row.question_id.id, row.revision, 'clarify', dict(words='New duties'))

            if during == 'busy':
                from psycopg2.errors import LockNotAvailable
                from ..models.review import _logger
                with patch.object(type(source), '_lock_refusal_plan', side_effect=LockNotAvailable()), \
                        self.assertLogs(_logger, level='WARNING'):
                    refuse()
                refused_revision = row.revision
                self.assertEqual(saved.refusal_revision, refused_revision)
                if after:
                    add_information()
                    self.assertGreater(row.revision, refused_revision)
                self.assertFalse(row._current_requirement().decision)
                plan, _contact = actor._document_actor()
                lines, _skipped = plan._form_lines(plan, row.question_id, document=True)
                expected = 'manual' if after else 'rejected'
                self.assertEqual(lines[0][0]['kind'], expected)
                self.assertFalse(lines[0][0]['corrected'])
                self.assertEqual(saved.refusal_revision, refused_revision)
                self.assertEqual(self.service.review_settings()['rows'][0]['kind'], expected)
                self.assertFalse(saved.refusal_revision)
            else:
                refuse()
                if after:
                    self.assertEqual(row._current_requirement().decision, 'rejected')
                    add_information()
            later = self.env['pb.cs.requirement'].search([
                ('answer_id', '=', row.id), ('revision', '>', saved.revision)])
            self.assertFalse(later.filtered(lambda r: r.accepted_correction or r.correction_base))
            if after:
                draft = self.service.review_settings()['rows'][0]
                self.assertEqual(draft['kind'], 'manual')
                self.assertIn(original['rows'][0]['1'], draft['text'])
                self.assertFalse(draft['corrected'] or draft.get('request'))
                self.assertIn('reason.txt' if after == 'file' else 'New duties', draft['text'])
                with self.assertRaises(UserError):
                    self.change('accept', row, accepted)
                return
            if during == 'change':
                draft = self.service.review_settings()['rows'][0]
                self.assertEqual(draft['kind'], 'manual')
                self.assertIn(different['rows'][0]['1'], draft['text'])
                self.assertFalse(draft['corrected'])
                actor._save_answer(row.question_id.id, row.revision, 'save', original)
                self.assertFalse(self.service.review_settings()['rows'][0]['corrected'])
                return
            if during in ('skip', 'talk'):
                self.assertEqual(row._current_requirement().decision, 'rejected')
                if during == 'skip':
                    actor._save_answer(row.question_id.id, row.revision, 'restore')
                else:
                    actor._save_answer(row.question_id.id, row.revision, 'save', original)
            current = row._current_requirement()
            self.assertNotEqual(current, saved)
            for decision in (current, saved):
                self.assertEqual(decision.decision, 'rejected')
                self.assertFalse(decision.accepted_correction or decision.correction_base or decision.fingerprint)
            refused = self.change()['rows'][0]
            self.assertEqual(refused['kind'], 'rejected')
            self.assertFalse(refused['corrected'] or refused.get('request'))
            with self.assertRaisesRegex(UserError, 'Choose a current row'):
                self.change('apply', row)
            if during:
                return
            actor._save_answer(row.question_id.id, row.revision, 'clarify', dict(words='Confirmed by the team'))
            draft = self.change()['rows'][0]
            self.assertEqual(draft['kind'], 'manual')
            self.assertFalse(draft['corrected'])
            self.assertIn(original['rows'][0]['1'], draft['text'])
            for action in ('accept', 'apply'):
                with self.assertRaises(UserError):
                    self.change(action, row, accepted)
            domain = [('company_id', '=', self.company.id), ('target_user_id', '=', user.id)]
            self.assertEqual(self.env['pb.access.request'].search(domain), source)
            return
        if corrected:
            step = request.step_ids.filtered(lambda item: item.status == 'active')
            self.env['biz.approval.engine'].with_user(approver).with_company(self.company).decide(
                request.id, step.key, 'approve')
            self.env.invalidate_all()
            self.assertEqual(source.state, 'applied')
            self.assertIn(group, user.all_group_ids)
            self.assertEqual(self.env['pb.access.request'].search([
                ('company_id', '=', self.company.id), ('target_user_id', '=', user.id)]), source)
            updated = self.service.review_settings()['rows'][0]
            self.assertEqual((updated['kind'], updated['corrected']), ('updated', True))
            self.assertEqual(updated['value'], accepted)
            return
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'yes')
        with self.assertRaisesRegex(UserError, 'Set-up has changed'):
            source._approval_apply(request)
        self.assertNotIn(group, user.all_group_ids)

    def test_week_and_staff_assignment(self):
        if 'pb.workforce.setup' not in self.env:
            self.skipTest('Workforce is optional.')
        staff = self.env['hr.employee'].create({'name': 'Aspen Glen', 'company_id': self.company.id})
        shifts = self.answer('wf_01', {'rows': [{'name': 'Day', 'start': '08:00', 'end': '16:00', 'break': '0'}]})
        self.change('apply', shifts)
        studio = self.service.env['pb.workforce.setup']
        shift = self.env['hr.shift.template'].search([('company_id', '=', self.company.id), ('name', '=', 'Day')])
        week = self.answer('wf_02', dict(rows=[dict(name='Oak week', weeks=[[shift.id] * 5 + [False, False]])]))
        self.change('apply', week)
        people = self.answer('wf_04', dict(rows=[dict(audience='names', people=[staff.name],
            week_id=studio._week_rows()[0]['id'], date_from=str(studio._today()))]))
        self.change('resolve_people', people, [staff.id])
        result = self.change(value=[people.id])
        self.assertEqual([r['kind'] for r in result['rows']], ['updated'] * 3, result)
        member = self.env['pb.shift.pattern.member'].search([('employee_id', '=', staff.id)])
        self.assertEqual(member.pattern_id.name, 'Oak week')
        self.assertEqual(len(self.plan._check_page('roster')['rows']), 7)
        self.assertTrue(self.plan._check_page('roster')['can_more'])
        _, saved, _ = self.plan._check_inputs(self.plan._check_areas()['roster'][0])
        self.assertEqual(self.plan._past_results('roster', saved, [
            ['Sky', 'Oak week', '2028-01-31', self.plan._check_page('roster')['rows'][0]['outcome']]])['same'], 1)

    def test_t17_review_languages(self):
        self.answer('co_03', {'rows': [{'1': '555 0123'}]})
        for lang in ('vi_VN', 'id_ID'):
            if lang not in dict(self.env['res.lang'].get_installed()):
                continue
            row = self.service.with_context(lang=lang).review_settings()['rows'][0]
            self.assertNotIn('Contact details', row['name'])
            self.assertNotIn('Set-up form', row['source'])
            self.assertNotIn('Settings', row['link']['label'])
            self.assertNotIn('odoo', str(row).lower())

    def test_shift_breaks_and_night_rules(self):
        if 'pb.workforce.setup' not in self.env:
            self.skipTest('Workforce is optional.')
        shifts = self.answer('wf_01', {'rows': [{'name': 'Dusk', 'start': '14:00', 'end': '22:00', 'break': '45'}]})
        self.change('apply', shifts)
        shift = self.env['hr.shift.template'].search([('company_id', '=', self.company.id), ('name', '=', 'Dusk')])
        week = self.answer('wf_02', dict(rows=[dict(name='Elm week', weeks=[[shift.id] * 5 + [False, False]])]))
        self.change('apply', week)
        late = self.answer('wf_07', {'rows': [{'who': 'all', 'from': '5', 'outcome': 'minutes'}]})
        result = self.change('apply', late)
        self.assertEqual(result['rows'][-1]['kind'], 'updated', result)
        ident = self.env['pb.workforce.setup'].with_company(self.company).rules()['shifts'][0]['shift_id']
        times = self.answer('wf_06', {'rows': [dict(shift_id=ident, overtime_from='21:00', break_start='17:30',
            break_minutes=30, second_break_start='19:00', second_break_minutes=15)]})
        night = self.answer('wf_10', {'on': True, 'from': '20:00', 'to': '06:00', 'extra': 20})
        result = self.change(value=[times.id, night.id])
        self.assertTrue(all(r['kind'] == 'updated' for r in result['rows']), result)
        saved = self.env['pb.workforce.setup'].with_company(self.company).rules()
        self.assertEqual(saved['rates']['night'], 20)
        self.assertTrue(saved['night']['on'])
        self.assertEqual(saved['shifts'][0]['second_break_minutes'], 15)

    def test_dated_attendance_and_caps(self):
        if 'pb.work.rules' not in self.env:
            self.skipTest('Dated rules are optional.')
        self.env['hr.shift.template'].create(dict(name='Day', code='DT', company_id=self.company.id,
                                                   start_hour=8, end_hour=16, break_duration=0))
        start = self.env.ref('pb_client_setup.q_wf_13')._pack()._suggested()
        page = self.answer('wf_13', dict(rules=dict(date_from=start, absence='review', holiday_base_when_worked=True,
            groups=[dict(key='standard', name='Standard', minimum=45, minimum_mode='above', allow_late=False)])))
        self.change('apply', page, {'confirm': ['review']})
        caps = self.env['pb.settings'].with_company(self.company).ot_ceiling()['caps']
        cap = self.answer('wf_12', dict(caps, daily_cap=3, weekly_cap=12, annual_cap=180, annual_cap_special=220))
        self.change('apply', cap, {'confirm': ['bonus']})
        result = self.change()
        self.assertTrue(all(r['kind'] == 'updated' for r in result['rows']), result)
        saved = self.env['pb.work.rules'].with_company(self.company).load_settings()['values']
        self.assertEqual(saved['absence'], 'review')
        self.assertTrue(saved['holiday_base_when_worked'])
        self.assertEqual(saved['groups'][0]['minimum'], 45)
        self.assertFalse(saved['groups'][0]['allow_late'])
        caps = self.env['pb.settings'].with_company(self.company).ot_ceiling()['caps']
        self.assertEqual(caps['weekly_cap'], 12)
        self.assertEqual(caps['annual_cap_special'], 220)

    def test_adoption_needs_the_offered_tick_and_rolls_back_failed_readback(self):
        if 'pb.leave.setup' not in self.env:
            self.skipTest('Leave setup is optional.')
        self.company._lp_unadopt()
        kind = self.service.env['hr.leave.type'].create(dict(
            name='Review leave', requires_allocation=False, company_id=self.company.id,
            leave_validation_type='manager', pb_pay_treatment='paid', pb_pay_funding='employer'))
        answer = self.answer('ap_27', dict(scope=kind.ids, steps=[dict(kind='hr')]))
        pack = answer.question_id.with_company(self.company)._pack()
        before = pack._path_stamp(self.company)
        studio = self.service.env[pack.model]
        with patch.object(type(studio), 'adopt_paths', side_effect=AssertionError('Unexpected adoption')) as adopt:
            row = self.change('apply', answer, {'confirm': ['single_person']})['rows'][0]
            self.assertIn('Tick the box', row['issue'], row)
            adopt.assert_not_called()
        with patch.object(type(pack), 'verify', side_effect=UserError('Read-back failed.')):
            row = self.change('apply', answer, {'confirm': ['adopt_paths']})['rows'][0]
        self.assertIn('Read-back failed', row['issue'], row)
        self.assertEqual(row['kind'], 'draft')
        self.assertFalse(self.company.pb_lp_adopted)
        self.assertEqual(pack._path_stamp(self.company), before)

    def test_deferred_payday_is_information_only_and_keeps_old_answers(self):
        if 'pb.blueprint.studio' not in self.env:
            self.skipTest('Pay calendar is optional.')
        q = self.env.ref('pb_client_setup.q_py_02')
        self.plan.area_ids.filtered(lambda area: area.area_id == q.area_id).enabled = True
        review = self.service.review_settings()
        self.assertFalse(review['rows'])
        item, = [item for item in review['later'] if item['id'] == q.id]
        self.assertEqual(item['name'], q.name)
        self.assertEqual(item['reason'], 'Not asked yet: there is no draft pay scheme.')
        self.assertEqual(item['link']['label'], self.env.ref(item['link']['action']).name)
        self.assertNotIn(q, self.plan._check_inputs(q.area_id)[0])
        self.assertFalse(self.plan._cases_payroll({}, 0))
        self.assertNotIn('payroll', self.plan._check_areas())
        self.assertNotIn('payroll', [item['area'] for item in self.plan._check_summary()])
        value = {'rule': 'fixed', 'day': 24}
        with self.assertRaises(AccessError):
            self.service._save_answer(q.id, 0, 'confirm', value)
        answer = self.answer('py_02', value)
        review = self.service.review_settings()
        self.assertNotIn(q.id, [item['id'] for item in review['later']])
        self.assertIn('no draft pay scheme', review['rows'][0]['blocked'])
        self.assertEqual(review['rows'][0]['question'], q.id)
        self.assertEqual(self.service._answer_for(q.id)[-1], answer)
        self.assertIn(q, self.plan._check_inputs(q.area_id)[0])
        self.assertIn('payroll', self.plan._check_areas())
        self.assertEqual(answer.value, value)
        self.assertEqual(answer.state, 'answered')

    def test_pay_calendar_preserves_the_selected_scheme(self):
        if 'pb.blueprint.studio' not in self.env:
            self.skipTest('Pay calendar is optional.')
        studio = self.env['pb.blueprint.studio'].with_company(self.company)
        self.answer('py_02', {'choice': 'last_working'})
        self.assertEqual(self.service.review_settings()['rows'][0]['link']['context'], {})
        created = studio.bp_start({'name': 'Fern Hollow monthly', 'country_code': 'VN',
            'cycle_type': 'regular', 'template_key': 'blank', 'situations': {}}, 'fern-hollow-calendar')
        self.assertTrue(created.get('ok'), created)
        question = self.env.ref('pb_client_setup.q_py_03')
        cutoff = self.service._save_answer(question.id, 0, 'confirm', dict(rule='fixed', day=21, late_inputs='off_cycle'))
        self.change('apply', cutoff, {'confirm': ['team_date']})
        result = self.change()
        for row in result['rows']:
            self.assertEqual(row['kind'], 'updated', result)
            self.assertEqual(row['link']['context']['config_id'], created['config_id'])
        data = studio.bp_calendar_data(created['config_id'])
        self.assertEqual(len(self.plan._check_page('payroll')['rows']), 3)
        _, saved, _ = self.plan._check_inputs(self.plan._check_areas()['payroll'][0])
        result = self.plan._past_results('payroll', saved, [['Sky', '2028-02', '2028-02-01']])
        self.assertTrue(result['rows'][0]['outcome'].startswith('2028-02-'))
        self.assertEqual(data['calendar']['cutoff_day'], 21)
        self.assertEqual(data['calendar']['late_inputs'], 'off_cycle')
        self.assertEqual(data['calendar']['payday_rule'], 'last_working')

    def test_t7_no_setting_for_departments_or_receipts(self):
        for key in ('pe_01', 'ex_04'):
            self.answer(key, {'rows': [{'0': 'Packing'}]})
        self.assertEqual([row['kind'] for row in self.change()['rows']], ['todo', 'todo'])

    def test_more_reviewed_settings(self):
        self.env.user.write({'company_ids': [Command.link(self.company.id)]})
        answers = []
        if 'pb.org.structure' in self.env:
            team = self.env['hr.department'].create(dict(name='West', company_id=self.company.id))
            centre = self.answer('pe_04', dict(rows=[dict(name='Plant', code='PLANT', team=team.id)]))
            answers.append(centre)
        start = self.change()['rows']
        self.assertEqual(len(start), len(answers))
        self.assertTrue(all(r['kind'] == 'draft' for r in start), [(r['name'], r['kind']) for r in start])
        self.assertFalse(self.env['pb.settings.source'].search_count([('company_id', '=', self.company.id)]))
        result = self.change(value=[answer.id for answer in answers])['rows'] if answers else []
        self.assertEqual([(r['name'], r['issue']) for r in result if r['kind'] != 'updated'], [])
        self.assertEqual(self.env['pb.settings.source'].search_count([('company_id', '=', self.company.id)]), len(answers))
        if 'pb.org.structure' in self.env:
            self.assertEqual(self.env['pb.cost.centre'].search([('company_id', '=', self.company.id),
                                                               ('code', '=', 'PLANT')]).name, 'Plant')

    def test_past_leave_from_review(self):
        if 'pb.leave.setup' not in self.env:
            self.skipTest('Time off is optional.')
        row = self.answer('lv_02', {'kinds': [dict(id=False, name='Study break', on=False)]})
        result = self.change('apply', row)
        self.assertEqual(result['rows'][0]['kind'], 'updated', result)
        _, saved, _ = self.plan._check_inputs(self.plan._check_areas()['leave'][0])
        kind_id = saved['LV-02'].records[0]
        self.env['pb.leave.setup'].with_company(self.company).save_kind(
            kind_id, {'name': 'Study break', 'pay': 'unpaid'}, switch_on=True)
        compared = self.plan._past_results('leave', saved, [['Aspen', 'Study break', 'No']])
        self.assertEqual(compared['total'], 1)
        self.assertEqual(self.plan._check_page('leave')['rows'][0]['detail'], 'Study break')

    def test_attendance_midnight_edge(self):
        if 'pb.attendance.policy' not in self.env:
            self.skipTest('Attendance policy is optional.')
        from types import SimpleNamespace
        shift = SimpleNamespace(template_id=SimpleNamespace(start_hour=22),
                                normal_end_offset=8, _break_offsets=lambda: [(4, 0.5)])
        bands = [dict(category='worker', minimum=0, maximum=10, confirmed=True,
                      hours=0, pay_late_minutes=True),
                 dict(category='worker', minimum=10, maximum=None, confirmed=True,
                      hours=1, pay_late_minutes=False)]
        self.assertEqual(self.plan._arrival(shift, bands, 'worker', 9)['normal_hours'], 7.5)
        self.assertLess(self.plan._arrival(shift, bands, 'worker', 10)['normal_hours'], 6.5)

    def test_only_selected_settings_are_applied(self):
        admin = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Fern Admin', 'login': 'fern-admin@example.invalid',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set([self.env.ref('base.group_system').id])]})
        self.service = self.service.with_user(admin)
        first = self.answer('co_01', dict(name='Fern Grove', vat='', company_registry=''))
        second = self.answer('co_03', dict(phone='555 0110', email='', website=''))
        snapshot = self.service.review_settings()
        with self.assertRaises(UserError):
            self.service.change_review(snapshot['token'], 'update', value=[-1])
        name = self.company.name
        result = self.service.change_review(snapshot['token'], 'update', value=[second.id])
        self.assertEqual([r['kind'] for r in result['rows']], ['draft', 'updated'])
        self.assertEqual(self.company.phone, '555 0110')
        self.assertEqual(self.company.name, name)
        self.change('apply', first, {'confirm': ['documents']})
        self.assertEqual(self.company.name, 'Fern Grove')
