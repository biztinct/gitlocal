"""Guided approval routes on a new company's seeded Other request."""
import csv
import hashlib
import json
import runpy
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..question_wording import stock_wording
from ..models import approval_currency
from ..models.approval_route import ApprovalRoute, limit_facts


def steps(*who, **extra):
    return dict(mode='steps', steps=[dict(who=w) if isinstance(w, str) else w for w in who], **extra)


@tagged('post_install', '-at_install')
class TestApprovalRoute(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.company = cls.env['res.company'].with_context(pb_lp_keep_legacy=True).create(
            {'name': 'Sample workshop'})
        cls.env.user.write({'company_ids': [Command.link(cls.company.id)]})
        cls.service = cls.env['pb.cs.plan'].with_company(cls.company).with_context(lang='en_US')
        cls.plan = cls.service._admin_plan()
        cls.plan.area_ids.write({'enabled': True})
        cls.question = cls.service.env.ref('pb_client_setup.q_ap_17')
        cls.pack = cls.question._pack()

    def setUp(self):
        super().setUp()
        if self.pack.model not in self.env:
            self.skipTest('Approval Matrix is optional.')
        self.binding = self.pack._route(self.company)
        self.workflow = self.binding.workflow_id
        self.initial = self.pack.current(self.company)
        self.assertTrue(self.initial)

    def person(self, login, name='Sample approver'):
        return self.env['res.users'].with_context(no_reset_password=True).create({
            'name': name, 'login': login + '@example.invalid', 'company_id': self.company.id,
            'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})

    def confirm(self, value):
        return self.service._save_answer(self.question.id, 0, 'confirm', value)

    def review(self):
        return self.service.review_settings()['rows'][0]

    def change(self, action='apply', omit=None):
        review = self.service.review_settings()
        row, = review['rows']
        codes = [w['code'] for w in row.get('confirmations', []) if w['code'] != omit]
        return self.service.change_review(review['token'], action, row['id'], {'confirm': codes})['rows'][0]

    def publish(self, definition):
        matrix = self.service.env['pb.approval.matrix']
        draft = matrix.get_workflow(self.workflow.id)['draft']
        saved = matrix.save_draft(draft['version_id'], draft['draft_revision'], definition)
        self.assertFalse(saved['errors'])
        warnings = self.pack.engine.validate_for_publish(draft['version_id'])['warnings']
        matrix.publish(draft['version_id'], saved['draft_revision'], confirmations=[w['code'] for w in warnings])

    def test_choices_follow_capabilities_and_manager_exceptions(self):
        self.assertIsInstance(self.pack, ApprovalRoute)
        options = self.pack.choices(self.company)
        self.assertIn('manager2', options['who'])
        self.assertNotIn('platform_owner', options['roles'])
        self.assertEqual(options['facts']['amount']['unit'], self.company.currency_id.name)
        self.assertEqual(self.pack.link()['label'], 'Approval Matrix')
        self.assertFalse(self.pack.link()['context'])
        self.assertFalse(self.workflow.draft_version_id)
        with patch.object(type(self.pack.engine), '_capabilities_of', return_value={
                'manager_mode': False, 'facts': {'amount': {'type': 'float', 'label': 'Cost'}}}):
            self.assertNotIn('manager', self.pack.choices(self.company)['who'])
            self.assertFalse(self.pack.choices(self.company)['facts'])
            with self.assertRaises(UserError):
                self.pack.clean(steps('manager'))
        for num, missing in [(22, 'manager2'), (37, 'manager'), (40, 'manager2')]:
            pack = self.service.env.ref('pb_client_setup.q_ap_%s' % num)._pack()
            with patch.object(type(pack.engine), '_capabilities_of', return_value={'manager_mode': True}):
                options = pack.choices(self.company)
                self.assertNotIn(missing, options['who'])
                self.assertEqual('manager' in options['who'], num == 22)
                with self.assertRaises(UserError):
                    pack.clean(steps(missing))
        for bad in [steps(), steps('manager', 'manager'), steps(*(['manager', 'manager2'] * 3)),
                    steps(dict(who='role', role='platform_owner')), dict(mode='none', steps=[{}]),
                    steps('manager', limit=dict(fact='hours', value=1, step=dict(who='manager2')))]:
            with self.assertRaises(UserError):
                self.pack.clean(bad)

    def test_seeded_conditions_and_steps_use_the_same_verbs_in_review(self):
        route = dict(steps=[
            dict(kind='review', who=dict(mode='manager'), condition=dict(fact='has_manager', op='eq', value=True)),
            dict(kind='approve', who=dict(mode='role', role='finance'),
                 condition=dict(fact='touches_pay', op='eq', value=True)),
            dict(kind='approve', who=dict(mode='skip'))])
        line = self.pack._sentence(route)
        self.assertIn('Their manager checks it (only if they have a sign-in)', line)
        self.assertIn('then Finance approves, only when the change affects pay', line)
        self.assertIn("then their manager's manager approves", line)
        self.assertNotIn('whole company', line)
        self.assertNotIn('is yes', line)
        matrix = self.service.env['pb.approval.matrix']
        matrix.set_responsibility(self.company.id, 'finance', 'division:42', self.person('scoped').id)
        self.assertIn('Finance for the whole company', self.pack._sentence(route))

    def test_example_names_the_actual_decider(self):
        user = self.person('example-reviewer', 'Sample example reviewer')
        result = self.pack.example(steps(dict(who='person', person=user.id)), self.company, {})
        self.assertIn('would go to: 1. ' + user.name + '.', result)
        self.assertNotIn('Check who can approve', result)

    def test_route_draft_can_return_to_the_usual_choice(self):
        self.plan.write(dict(mode='analyst', analyst_id=self.person('route-analyst').id))
        plan, person, _, q, answer = self.service._answer_for(self.question.id)
        choice = plan._usual_choice(q, answer, person)
        row = dict(id=q.id, token=[0, False, False], value=steps('manager'))
        result = self.service._post_approval_page(q.id, 'routes_draft', dict(rows=[row]))
        draft = self.service._answer_for(q.id)[-1]
        self.assertEqual(draft.state, 'open')
        self.assertFalse(plan._usual_choice(q, draft, person))
        line, = plan._approval_page(person, q, {q.id: draft})['routes']
        self.assertEqual(line['restore_usual'], result['alternatives'][q.id])
        self.assertNotEqual(choice['token'], line['restore_usual']['token'])
        plan._keep_usual(q.area_id.id, [dict(id=q.id, token=line['restore_usual']['token'])], restore=True)
        self.assertTrue(draft.usual_kept)
        self.assertEqual(draft.value, choice['value'])
        self.assertEqual(self.pack.current(self.company), self.initial)
        line, = plan._approval_page(person, q, {q.id: draft})['routes']
        self.assertEqual(line['status'], 'This is how your site works today. Nothing needs to change.')
        self.assertNotIn('restore_usual', line)

    def test_usual_route_is_the_published_version_not_a_moving_default(self):
        self.plan.write(dict(mode='analyst', analyst_id=self.person('route-analyst').id))
        plan, person, _, question, answer = self.service._answer_for(self.question.id)
        choice = plan._usual_choice(question, answer, person)
        self.assertEqual(choice['text'], self.pack._sentence(self.initial['definition']))
        result = self.service._keep_usual(question.area_id.id, [choice])
        self.assertEqual(result['kept'], 1)
        answer = self.service._answer_for(question.id)[-1]
        self.assertEqual(answer._answer_text(), choice['text'])
        self.assertEqual(self.pack.current(self.company), self.initial)
        self.assertTrue(self.review()['already'])
        self.assertFalse(self.review()['usual_by_client'])
        self.assertFalse(self.service._document(plan, person)['lines'])
        with patch.object(ApprovalRoute, 'client_lines', return_value=[('', 'Reader language')]):
            self.assertEqual(self.review()['text'], 'Reader language')
        answer._write_revision(dict(revision=answer.revision + 1, clarification='For reference.'))
        self.assertEqual(answer.usual_route['text'], choice['text'])
        self.publish(self.pack._definition(steps('manager'), self.initial['definition']))
        self.assertEqual(answer._answer_text(), choice['text'])
        row = self.review()
        self.assertFalse(row['already'] or row['can_undo'])
        self.assertEqual(row['text'], choice['text'])
        self.assertEqual(self.pack.usual_values(self.company), steps('manager'))
        self.assertTrue(row['can_send_back'])
        self.assertEqual((row['kind'], row['pack']), ('draft', 'approval_route'))
        offers = plan._usual_choices(question, {question.id: answer}, person)
        page = plan._approval_page(person, question, {question.id: answer}, offers)
        self.assertFalse(page['confirmed'])
        line, = page['routes']
        self.service._keep_usual(question.area_id.id, [dict(id=question.id, token=line['usual']['token'])])
        self.assertNotEqual(answer.usual_route['version'], choice['route_version'])
        self.assertTrue(self.review()['already'])

    def test_contact_can_keep_changed_route_returned_by_analyst_review(self):
        user = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Example reader', login='returned-route@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)],
            group_ids=[Command.set(self.env.ref('pb_client_setup.group_cs_client').ids)]))
        contact = self.env['pb.cs.contact'].create(dict(
            plan_id=self.plan.id, name=user.name, email=user.login, user_id=user.id))
        analyst = self.person('route-analyst', 'Example analyst')
        self.plan.write(dict(mode='analyst', analyst_id=analyst.id, main_contact_id=contact.id))
        staff = self.service.with_user(analyst).with_context(allowed_company_ids=self.company.ids)
        plan, person, _, question, answer = staff._answer_for(self.question.id)
        choice = plan._usual_choice(question, answer, person)
        staff._keep_usual(question.area_id.id, [choice])
        self.publish(self.pack._definition(steps('manager'), self.initial['definition']))
        current = self.pack.current(self.company)
        data = self.service.review_settings()
        row, = data['rows']
        self.assertTrue(row['can_send_back'])
        self.service.change_review(data['token'], 'send_back', row['id'], {'reason': 'Please check this.'})
        client = self.service.with_user(user).with_context(allowed_company_ids=self.company.ids)
        plan, person, questions, q, answer = client._answer_for(question.id)
        self.assertEqual(answer.delegated_to, contact)
        self.assertEqual(answer.state, 'talk')
        self.assertFalse(plan._usual_choices(q, {q.id: answer}, person))
        page = plan._approval_page(person, questions, {q.id: answer})
        line, = [r for r in page['routes'] if not r['fixed']]
        self.assertFalse(line.get('kept_text') or line.get('usual'))
        self.assertEqual(line['current'], self.pack._sentence(current['definition']))
        rows = dict(rows=[dict(id=q.id, token=line['token'], value=dict(mode='keep'))])
        client._post_approval_page(q.id, 'routes_preview', rows)
        self.assertEqual(answer.usual_route['version'], choice['route_version'])
        client._post_approval_page(q.id, 'routes_confirm', rows)
        self.assertEqual(answer.usual_route, dict(version=current['version'], text=self.pack._sentence(current['definition'])))
        self.assertEqual(answer.answered_by, user)
        self.assertTrue(answer.usual_by_client and answer._current_requirement().before['already'])
        row = self.review()
        self.assertTrue(row['already'])
        self.assertFalse(row.get('can_send_back') or row.get('can_undo'))
        self.assertEqual(self.pack.current(self.company), current)
        with self.assertRaises(UserError):
            client._post_approval_page(q.id, 'routes_confirm', rows)
        self.assertEqual(self.pack.current(self.company), current)

    def test_money_limits_share_currency_precision_only_for_this_page(self):
        from ..models import approval_route
        facts = dict(facts={'amount': dict(type='decimal', label='Amount')})
        env = self.service.env
        with patch.object(approval_currency, '_currencies', return_value=self.company.currency_id) as currency, \
                patch.object(approval_route, 'money_digits', wraps=approval_route.money_digits) as digits:
            for page in (1, 2):
                cache = {}
                for key in ('contract', 'expense', 'contract'):
                    question = env['pb.cs.question'].search([('process_key', '=', key)], limit=1)
                    self.assertTrue(question)
                    pack = question._pack()
                    pack._usual_cache = cache
                    options, _warning = approval_route._fact_options(env, facts, self.company, key, pack=pack)
                    self.assertEqual(options['amount']['unit'], self.company.currency_id.name)
                self.assertEqual(currency.call_count, 2 * page)
                self.assertEqual(digits.call_count, page)
                self.assertEqual(digits.call_args.args[0], self.company.currency_id)

    def test_keep_all_paths(self):
        self.plan.write(dict(mode='analyst', analyst_id=self.person('route-analyst').id))
        plan, person, questions, q, _ = self.service._answer_for(self.question.id)
        paths = questions.filtered(lambda item: item.area_id == q.area_id and item.adapter_key == 'approval_path')
        choices = [c for c in plan._usual_choices(paths, {}, person).values() if c['route_version']]
        self.assertGreater(len(choices), 1)
        with patch.object(ApprovalRoute, '_binding_groups', autospec=True,
                          side_effect=ApprovalRoute._binding_groups) as load:
            self.assertEqual(self.service._keep_usual(q.area_id.id, choices)['kept'], len(choices))
            self.assertEqual(load.call_count, 1)
        self.assertFalse(self.service._document(plan, person)['lines'])

    def test_untouched_manager_proposal_keeps_the_mark_and_checks_the_offer(self):
        self.plan.write(dict(mode='analyst', analyst_id=self.person('route-analyst').id))
        q = self.question
        with patch.object(ApprovalRoute, '_bindings', return_value=self.binding.browse()), patch.object(
                type(self.plan), '_question_scope', return_value=q):
            choice = self.plan._usual_choices(q, {}, False)[q.id]
            row = dict(id=q.id, token=[0, False, False], value=steps('manager'), usual_token='stale')
            with self.assertRaises(UserError):
                self.service._post_approval_page(q.id, 'routes_confirm', dict(rows=[row]))
            row['usual_token'] = choice['token']
            self.service._post_approval_page(q.id, 'routes_confirm', dict(rows=[row]))
            answer = self.service._answer_for(q.id)[-1]
            self.assertTrue(answer.usual_kept)
            self.assertFalse(answer.usual_route or answer.usual_by_client)
            self.assertEqual(answer.value, steps('manager'))

    def test_missing_route_can_take_a_manager_proposal_without_publishing(self):
        self.plan.write(dict(mode='analyst', analyst_id=self.person('route-analyst').id))
        plan, person, _, q, answer = self.service._answer_for(self.question.id)
        with patch.object(ApprovalRoute, '_bindings', return_value=self.binding.browse()):
            choice = plan._usual_choice(q, answer, person)
            self.assertEqual(choice['value'], steps('manager'))
            self.assertEqual(self.service._keep_usual(q.area_id.id, [choice])['kept'], 1)
            self.assertTrue(self.pack.blocked(self.company, choice['value']))
            self.assertEqual(self.service._answer_for(q.id)[-1].value, steps('manager'))
        self.assertEqual(self.pack.current(self.company), self.initial)

    def test_keep_counts_without_a_save_row(self):
        self.assertEqual(self.pack.prefill(self.company), {'mode': 'keep'})
        self.assertEqual(self.pack.edit(steps('manager'), {'mode': 'keep'}), {'mode': 'keep'})
        answer = self.confirm({'mode': 'keep'})
        self.assertEqual(answer.state, 'answered')
        self.assertIn(self.question, self.plan._question_scope(False))
        review = self.service.review_settings()
        self.assertFalse(review['rows'])
        self.assertIn('No change', [r['reason'] for r in review['later']])
        self.assertFalse(self.env['pb.cs.requirement'].search([('answer_id', '=', answer.id)]))
        self.assertEqual(self.initial, self.pack.current(self.company))

    def test_keep_shows_an_earlier_correction_without_a_save_action(self):
        answer = self.confirm(steps('manager'))
        answer.write(dict(clarification='Check again next year', clarification_revision=answer.revision))
        old = dict(rows=[dict(kind='role', name='Earlier approver')])
        self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=answer.revision,
            decision='accepted', reviewed=old, released_reviewed=True, accepted_correction=old))
        self.service._save_answer(self.question.id, answer.revision, 'confirm', dict(mode='keep'))
        row = self.review()
        self.assertIn('Earlier approver', row['earlier_correction'])
        self.assertTrue(row['read_only'])
        self.assertEqual(row['blocked'], 'No change')
        self.assertEqual(row['text'], 'Check again next year')
        self.assertEqual(self.initial, self.pack.current(self.company))

    def test_only_changed_routes_promise_a_review(self):
        from .common import application_client
        admin = self.person('route-notes')
        admin.write(dict(group_ids=[Command.link(self.env.ref(group).id) for group in (
            'base.group_system', 'biz_approval_workflow.group_approval_admin')]))
        owner = self.service.with_user(admin).with_context(allowed_company_ids=self.company.ids)
        client = application_client(self, owner=owner)
        answer = client._save_answer(self.question.id, 0, 'confirm', dict(mode='keep'))
        self.assertFalse(self.plan._review_note(answer, self.plan.main_contact_id))
        answer = client._save_answer(self.question.id, answer.revision, 'confirm', steps('manager'))
        self.assertEqual(self.plan._review_note(answer, self.plan.main_contact_id),
                         'Your administrator will check this')

    def test_client_publishes_checked_route_but_cannot_remove_pay_checks(self):
        from .common import application_client, preview, application_offer, apply_offer, refuse_offer
        admin = self.person('grant-route')
        admin.write(dict(group_ids=[Command.link(self.env.ref(group).id) for group in (
            'base.group_system', 'biz_approval_workflow.group_approval_admin')]))
        owner = self.service.with_user(admin).with_context(allowed_company_ids=self.company.ids)
        client = application_client(self, owner=owner)
        answer, card = application_offer(self, client, self.question, steps('manager'))
        self.assertIn('Undo puts the old steps back', str(card['change_notes']))
        self.assertNotIn('Undo puts the old steps back', str(card['comparison_after_lines']))
        self.assertTrue(any('Only one person' in item['message'] for item in card['confirmations']))
        apply_offer(self, answer, card)
        self.assertNotEqual(self.pack.current(self.company)['version'], self.initial['version'])
        self.pack.process.write(dict(bulk_ok=False, money=True))
        answer = client._save_answer(self.question.id, answer.revision, 'confirm', dict(mode='none'))
        card = preview(self, answer)
        self.assertTrue(card['help_needed'])
        self.assertNotIn('confirmations', card)
        refuse_offer(self, answer, 'team needs to help',
                     lambda: (self.pack.current(self.company), self.workflow.draft_version_id.id),
                     ticks=['money_fast'])

    def test_client_cannot_remove_checks_even_on_unflagged_routes(self):
        from .common import application_client, preview, refuse_offer
        admin = self.person('grant-all-routes')
        admin.write(dict(group_ids=[Command.link(self.env.ref(group).id) for group in (
            'base.group_system', 'biz_approval_workflow.group_approval_admin')]))
        owner = self.service.with_user(admin).with_context(allowed_company_ids=self.company.ids)
        client = application_client(self, owner=owner)
        plan, contact = client._answer_actor()

        def workflows():
            rows = self.env['biz.approval.workflow'].sudo().with_context(active_test=False).search([])
            return rows.read(['published_version_id', 'draft_version_id', 'write_date'])

        for key in ('bankchange', 'contract', 'retro'):
            with self.subTest(key=key):
                question = self.service.env['pb.cs.question'].search([('process_key', '=', key)], limit=1)
                self.assertTrue(question)
                answer = self.env['pb.cs.answer'].create(dict(
                    plan_id=self.plan.id, question_id=question.id, revision=1, state='answered',
                    answered_by=client.env.uid, value=dict(mode='none')))
                # Older sites can still have these routes. Include retired
                # questions here so the scope check cannot mask the decision.
                with patch.object(type(plan), '_plan_questions', return_value=question), \
                        patch.object(ApprovalRoute, '_money', return_value=False), \
                        patch.object(ApprovalRoute, 'no_change', return_value=False) as compare, \
                        patch.object(ApprovalRoute, 'apply') as publish:
                    pack = question.with_env(owner.env)._pack()
                    self.assertFalse(pack.review_access(self.company))
                    self.assertEqual(pack.review_payload(self.company, answer.value), {'mode': 'none'})
                    card = preview(self, answer)
                    self.assertTrue(card['help_needed'])
                    self.assertNotIn('token', card)
                    self.assertNotIn('confirmations', card)
                    refuse_offer(self, answer, 'The Payobook team needs to help with this one.',
                                 workflows, exact=True)
                    compare.assert_not_called()
                    publish.assert_not_called()

    def test_one_decider_ticks_save_read_back_and_undo(self):
        answer = self.confirm(steps('manager'))
        review = self.service.review_settings()
        self.assertIn('single_person', [w['code'] for w in self.review()['confirmations']])
        self.service.change_review(review['token'], 'update', value=[answer.id])
        self.assertEqual(self.initial, self.pack.current(self.company))
        self.assertTrue(self.change(omit='single_person')['issue'])
        self.assertFalse(self.workflow.draft_version_id)
        self.assertEqual(self.initial, self.pack.current(self.company))
        row = self.change()
        self.assertTrue(row['can_undo'], row)
        self.assertIn('Their manager', str(row['read_back']))
        saved = self.plan._check_inputs(self.question.area_id)[1]['AP-17']
        self.assertEqual(saved.records, [self.workflow.id, self.workflow.published_version_id.id])
        self.assertEqual(saved.before['value'], self.initial)
        self.assertEqual(saved.reviewed, steps('manager'))
        self.assertIn('single_person', [w['code'] for w in self.workflow.published_version_id.confirmations])
        with self.assertRaises(UserError):
            self.change('undo', omit='single_person')
        self.assertEqual(self.change('undo')['kind'], 'draft')
        self.assertEqual(self.workflow.published_version_id.definition, self.initial['definition'])
        self.assertNotEqual(self.workflow.published_version_id.id, self.initial['version'])

    def test_waiting_requests_keep_their_version_and_require_a_tick(self):
        sender = self.person('sample-requester')
        result = self.service.env['pb.approval.inbox'].with_user(sender).with_company(self.company).ask(
            dict(name='Sample request', amount=10))
        request = self.service.env['biz.approval.request'].browse(result['request_id'])
        self.assertEqual(request.version_id.id, self.initial['version'])
        self.confirm(steps('manager'))
        waiting = next(w for w in self.review()['confirmations'] if w['code'] == 'waiting')
        self.assertIn('One request', waiting['message'])
        self.assertTrue(self.change(omit='waiting')['issue'])
        self.assertEqual(self.initial, self.pack.current(self.company))
        self.assertTrue(self.change()['can_undo'])
        self.assertEqual(request.version_id.id, self.initial['version'])
        self.assertNotEqual(request.version_id, self.workflow.published_version_id)
        undo = next(w for w in self.review()['confirmations'] if w['code'] == 'waiting')
        self.assertEqual(undo['message'], 'Requests already waiting keep the steps they started with.')
        for index in range(2):
            self.service.env['pb.approval.inbox'].with_user(sender).with_company(self.company).ask(
                dict(name='After the save %s' % index, amount=10))
        undo = next(w for w in self.review()['confirmations'] if w['code'] == 'waiting')
        self.assertEqual(undo['message'], '2 requests sent since the save keep the steps they started with.')

    def test_matrix_permissions_apply_to_review_and_publish(self):
        self.confirm(steps('manager'))
        matrix = self.service.env['pb.approval.matrix']
        with patch.object(type(matrix), '_can_publish', return_value=False):
            self.assertIn('permission', self.review()['blocked'])
            with self.assertRaises(UserError):
                self.change()
        with patch.object(type(matrix), '_can_config', return_value=False):
            self.assertFalse(self.review()['link']['action'])
            self.assertNotIn('before_lines', self.review())
        self.assertEqual(self.initial, self.pack.current(self.company))

    def test_money_requires_two_unconditional_deciders_and_fast_tick(self):
        self.pack.process.write(dict(bulk_ok=False, money=True))
        for value in [steps('manager'), steps('manager', limit=dict(fact='amount', value=10,
                                                                    step=dict(who='manager2')))]:
            with self.assertRaisesRegex(UserError, 'second person'):
                self.pack.clean(value)
        answer = self.confirm(dict(mode='none'))
        review = self.service.review_settings()
        batch = self.service.change_review(review['token'], 'update', value=[answer.id])
        self.assertEqual(batch['batch_summary'], {'saved': 0, 'not_saved': 1})
        self.assertEqual(self.initial, self.pack.current(self.company))
        self.assertIn('money_fast', [w['code'] for w in self.review()['confirmations']])
        self.assertTrue(self.change(omit='money_fast')['issue'])
        self.assertEqual(self.initial, self.pack.current(self.company))
        row = self.change()
        self.assertTrue(row['can_undo'], row)
        self.assertEqual(self.pack.current(self.company)['definition']['steps'][0]['kind'], 'fast')
        self.assertFalse(self.binding.active)
        self.change('undo')
        self.assertTrue(self.binding.active)
        self.assertEqual(self.pack.current(self.company)['version'], self.initial['version'])

    def test_switching_off_preserves_exception_and_checks_ended_binding(self):
        own = self.workflow.copy(dict(name='Steps for one division'))
        exception = self.binding.copy(dict(scope_key='division:42', workflow_id=own.id))
        self.confirm({'mode': 'none'})
        self.assertIn('keeps its own steps', self.review()['summary'])
        self.assertTrue(self.change()['can_undo'])
        self.assertTrue(exception.active)
        self.assertEqual(exception.workflow_id, own)
        self.binding.write(dict(note='Changed after switching off'))
        self.assertFalse(self.review()['can_undo'])
        with self.assertRaisesRegex(UserError, 'changed since'):
            self.change('undo')
        self.assertFalse(self.binding.active)

    def test_limit_only_change_is_in_the_same_review_row(self):
        self.publish(self.pack._definition(steps('manager'), self.initial['definition']))
        value = steps('manager', limit=dict(fact='amount', value=2000000, step=dict(who='manager2')))
        self.confirm(value)
        row = self.review()
        before, = row.get('comparison_before_lines', row['before_lines'])
        after, = row['comparison_after_lines']
        self.assertEqual(before[0], after[0])
        self.assertNotEqual(before[1], after[1])
        self.assertTrue(after[1].startswith(before[1]))
        self.assertIn("more than 2,000,000 %s, then their manager's manager approves." %
                      self.company.currency_id.name, after[1])
        self.assertNotIn(' · ', after[1])
        self.assertNotIn('2,000,000', str(row['change_notes']))
        self.assertEqual(self.pack.preview(value), after[1])

    def test_original_scope_stays_visible_on_narrowed_approval_questions(self):
        from ..models.released_upgrade import convert
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'yes')
        for key in ('ap_35', 'ap_48'):
            q = self.service.env.ref('pb_client_setup.q_' + key)
            answer = self.plan.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=q.id,
                value=dict(rows=[dict(kind='manager')]), revision=1, state='answered'))
            convert(self.env, rescan=True)
            rows, _skipped = self.service._form_lines(self.plan, q)
            self.assertIn(q._released_title(), rows[0][0]['text'])
            self.assertEqual(answer.revision, 1)

    def test_faithful_route_stays_confirmed(self):
        from ..models.released_upgrade import convert
        answer = self.plan.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=self.question.id,
            value=dict(rows=[dict(kind='manager')]), revision=1, state='answered'))
        convert(self.env, rescan=True)

        def item():
            return self.plan._approval_page(False, self.question, {self.question.id: answer})['routes'][0]

        self.assertEqual((answer.state, answer.revision), ('answered', 1))
        self.assertTrue(item()['confirmed'])
        self.assertNotIn('earlier', item())

    def test_accepted_route_uses_converted_correction(self):
        from ..models.released_upgrade import convert
        original = dict(rows=[dict(kind='manager'), dict(kind='manager2')])
        correction = dict(rows=[dict(kind='manager')])
        expected = self.pack.from_answer(correction)
        with self.assertRaises(UserError):
            self.pack.from_answer(dict(rows=[dict(kind='manager', name='Not a person')]))
        answer = self.plan.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=self.question.id,
            value=original, revision=1, state='answered'))
        decision = self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
            decision='accepted', reviewed=correction))
        convert(self.env, rescan=True)
        self.assertEqual(decision.reviewed, expected)
        self.assertEqual(decision.accepted_correction, expected)
        review = self.service.review_settings()
        row = next(r for r in review['rows'] if r['id'] == answer.id)
        self.assertFalse(row['blocked'])
        self.assertEqual(row['value'], expected)
        self.change()
        self.assertTrue(self.pack.equal(self.pack.current(self.company), expected))

    def test_correction_still_applies_when_original_approver_is_inactive(self):
        person = self.person('original-reviewer', 'Original reviewer')
        role = self.env['biz.approval.role'].create(dict(name='Extra check', key='sample_extra'))
        holder = self.person('replacement-reviewer', 'Replacement reviewer')
        self.service.env['pb.approval.matrix'].set_responsibility(self.company.id, role.key, '', holder.id)
        original = steps(dict(who='person', person=person.id))
        correction = steps(dict(who='role', role=role.key))
        answer = self.confirm(original)
        self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=answer.revision,
            decision='accepted', reviewed=correction, accepted_correction=correction,
            correction_base=dict(value=answer.value)))
        person.active = False
        with self.assertRaises(UserError):
            self.pack.clean(original)
        row = self.review()
        self.assertTrue(row['corrected'])
        self.assertIn(role.name, row['correction'])
        self.assertEqual(row['value'], correction)
        holders = self.service.env.ref('pb_client_setup.q_ar_03')._pack()
        self.assertIn(self.question.name, holders._needed(self.company)[role.key])
        self.assertTrue(self.change()['can_undo'])
        self.assertEqual(self.workflow.published_version_id.definition['steps'][0]['who']['role'], role.key)
        self.assertTrue(self.review()['corrected'])

    def test_money_limit_keeps_typed_text_until_checked(self):
        for code in ('VND', 'IDR', 'SGD', 'USD'):
            currency = self.env.ref('base.' + code)
            currency.active = True
            self.company.currency_id = currency
            value = steps('manager', limit=dict(fact='amount', currency=code, value='500.000', step=dict(who='manager2')))
            old = dict(rows=[dict(kind='manager'), dict(kind='manager2'), dict(kind='amount', amount='500.000', currency=' ' + code.lower() + ' ')])
            for raw in (value, old):
                if code in ('SGD', 'USD'):
                    with self.assertRaisesRegex(UserError, 'Type 1000'):
                        self.pack.from_answer(raw)
                else:
                    self.assertEqual(self.pack.from_answer(raw)['limit']['value'], 500000)
            value['limit']['value'] = '0'
            self.assertEqual(self.pack.clean(value)['limit']['value'], 0)
            if code in ('VND', 'IDR'):
                old['rows'][-1]['amount'] = '5000000.00'
                self.assertEqual(self.pack.from_answer(old)['limit']['value'], 5000000)
                old['rows'][-1]['amount'] = '1500.000'
                with self.assertRaisesRegex(UserError, 'no cents'):
                    self.pack.from_answer(old)

    def test_wrong_currency_before_amount_format(self):
        from ..models.setting_adapters import Approval
        self.company.currency_id = self.env.ref('base.USD')
        with self.assertRaisesRegex(UserError, 'company currency'):
            Approval(self.pack.env, self.question)._steps(dict(rows=[
                dict(kind='amount', currency='VND', amount='500.000')]))
        with self.assertRaisesRegex(UserError, 'currency has changed'):
            self.pack.clean(steps('manager', limit=dict(fact='amount', currency='VND',
                                                         value='500.000', step=dict(who='manager2'))))

    def test_past_approval_uses_published_currency(self):
        self.company.currency_id = self.env.ref('base.VND')
        self.confirm(steps('manager', limit=dict(fact='amount', value=1000, step=dict(who='manager2'))))
        self.assertTrue(self.change()['can_undo'])
        saved = self.plan._check_inputs(self.question.area_id)[1]
        examples = self.plan._cases_approvals(saved, 0)
        self.assertNotEqual(examples[-1]['outcome'], examples[0]['outcome'])
        for raw in ('500.000', '500 000', '500000.00', '500000,00', 500000.0, 500000.00000000006):
            result = self.plan._past_results('approvals', saved, [
                ['Example', self.question.name, raw, examples[-1]['outcome']]])
            self.assertEqual(result['same'], 1)
            self.assertEqual(result['sample']['rule'], self.question.name)
            self.assertEqual(result['sample']['detail'], self.question.name + ' · ' + str(raw))
        for unit, digits in [('VND', 0), ('IDR', 0), ('USD', 2)]:
            spec = dict(unit=unit, digits=digits)
            for raw in (500.25, '500.25', 10**13 + 0.5, '10000000000000.5', '1500000.0',
                        '500.5', '1e+16', '2.5e-5', '0.12345678', 12.345):
                self.assertEqual(self.plan._past_approval_value(raw, 'amount', spec), float(raw))
        for raw in ('1500.000', '001.000', '12.345', '500.125', '1,000.000', '1.000,000', '1500.0000', '500,5'):
            with self.assertRaisesRegex(UserError, 'Check row 2:'):
                self.plan._past_results('approvals', saved, [
                    ['Example', self.question.name, raw, examples[-1]['outcome']]])
        for raw in ('500.125', '12.345'):
            self.assertEqual(self.plan._past_approval_value(raw, 'amount', spec), float(raw))
        self.assertEqual(self.plan._past_approval_value(0.1 + 0.2, 'amount', spec), 0.3)
        with self.assertRaisesRegex(UserError, 'extra zeros'):
            self.plan._past_approval_value('500.000', 'net_total', dict(unit='SGD', digits=2))

    def test_mapped_approval_names_before_wording_change(self):
        example = dict(rule='Approval', outcome='Manager', detail='500')
        for lang in ('en_US', 'vi_VN', 'id_ID'):
            self.env['res.lang']._activate_lang(lang)
            plan = self.plan.with_context(lang=lang)
            for number in (26, 35, 45, 48):
                key = 'q_ap_%s' % number
                question = plan.env.ref('pb_client_setup.' + key)
                saved = {question.bank_key: SimpleNamespace(answer_id=SimpleNamespace(question_id=question))}
                old = stock_wording()[key]['name'][lang][0]
                cells = [['Example', old, '500.0', 'Manager']]
                with patch.object(type(plan), '_cases_approvals', return_value=[example]):
                    result = plan._past_results('approvals', saved, cells)
                self.assertEqual(result['same'], 1)
                self.assertEqual(result['sample']['rule'], old)
                self.assertEqual(result['sample']['topic'], question.bank_key)

    def test_released_past_approval_digest(self):
        # Fixed comparison generated with the released _past_compare,
        # _past_results and _case, including a match and a difference.
        question = SimpleNamespace(name='Who approves?', process_key='example')
        saved = {'AP-17': SimpleNamespace(answer_id=SimpleNamespace(question_id=question))}
        data = [['Example', question.name, '500.0', 'Manager'], ['Second', question.name, '500.5', 'Finance']]
        example = dict(rule='Approval', outcome='Manager', detail='500 VND')
        with patch.object(type(self.plan), '_cases_approvals', return_value=[example]):
            result = self.plan._past_results('approvals', saved, data)
        canonical = [result['rows'], result['total'], result['sample']]
        digest = hashlib.sha256(json.dumps([[7, 'en_US'], canonical], sort_keys=True).encode()).hexdigest()
        self.assertEqual(digest, '3456e54e916d2104dfae50c7033b218727635a4e8cbcb4e7e7e27f27fc586f60')

    def test_past_approval_upload_mapping_and_signed_detail(self):
        currency = self.env.ref('base.SGD')
        currency.active = True
        self.company.currency_id = currency
        self.confirm(steps('manager', limit=dict(fact='amount', value=1000, step=dict(who='manager2'))))
        self.assertTrue(self.change()['can_undo'])
        user = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Example contact', login='approval-file@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)],
            group_ids=[Command.set(self.env.ref('pb_client_setup.group_cs_client').ids)]))
        main = self.env['pb.cs.contact'].create(dict(
            plan_id=self.plan.id, name=user.name, email=user.login, user_id=user.id))
        self.plan.main_contact_id = main
        self.plan.area_ids.filtered('enabled').owner_id = main
        client = self.env['pb.cs.plan'].with_user(user).with_context(lang='en_US')
        key = 'approvals'
        _questions, saved, state = self.plan._check_inputs(self.question.area_id)
        example = self.plan._cases_approvals(saved, 0, values_override=[500])[0]

        def page():
            return self.plan._check_page(key, 'past')

        def upload(amounts):
            stream = StringIO()
            writer = csv.writer(stream)
            writer.writerow(['Value', 'Before', 'Question', 'Example'])
            for index, amount in enumerate(amounts, 1):
                writer.writerow([amount, example['outcome'], self.question.name, 'Example %s' % index])
            client._past_import(key, page()['token'], raw=stream.getvalue().encode())
            self.assertEqual(page()['past']['headings'], ['Value', 'Before', 'Question', 'Example'])
            client._past_import(key, page()['token'], mapping=[3, 2, 0, 1])

        with self.assertRaises(UserError) as caught:
            upload(['abc', '500.000', '500.00', '12.500', '1.250', '1.500000'])
        errors = str(caught.exception).splitlines()
        self.assertEqual(len(errors), 5)
        self.assertEqual(errors[2:], ['Check row %s: Leave out extra zeros after the decimal point. For example, write 12.5 or 12500.' % row for row in (5, 6, 7)])
        self.assertEqual(errors[0], 'Check row 2: Use numbers only, like 500000.')
        self.assertEqual(errors[1], 'Check row 3: Leave out extra zeros after the decimal point. For example, write 12.5 or 12500.')
        self.assertFalse(self.plan._past_file(key).mapping)
        upload(['500.00', '500'])
        result = page()
        self.assertEqual(result['past']['same'], 2)
        # Rebuild the signed form used before the currency parser was added.
        source = self.plan._past_file(key)
        legacy = dict(topic=self.question.bank_key, title='Example 1', detail=self.question.name + ' · 500.00',
                      outcome=example['outcome'], rule=self.question.name,
                      before=example['outcome'], count=0)
        canonical = [[], 2, legacy]
        digest = hashlib.sha256(json.dumps([state + [source.id, source.mapping], canonical],
                                           sort_keys=True).encode()).hexdigest()
        self.assertEqual(result['snapshot'], digest)
        client._decide_case(key, result['token'], 'sign', mode='past')
        self.assertTrue(page()['signed'])
        signed = self.env['pb.cs.check'].search([('plan_id', '=', self.plan.id), ('area', '=', key),
            ('mode', '=', 'past')], order='id desc', limit=1)
        self.assertTrue(signed.comparison_snapshot)
        # Recreate the released catalogue scope, including hidden and retired questions.
        available = set(self.env['biz.approval.process'].search([]).mapped('key'))
        enabled = self.plan.area_ids.filtered('enabled').area_id
        catalogue = self.env['pb.cs.question'].search([
            ('area_id', '=', self.question.area_id.id), ('bank_key', '!=', 'AP-66')]) - self.plan.omitted_ids
        scope = sorted(catalogue.filtered(lambda q: not q.process_key or (q.process_key in available
                       and (not q.applies_to_id or q.applies_to_id in enabled))).ids)
        self.assertNotEqual(scope, state[3])
        hidden = self.env.ref('pb_client_setup.q_ar_01')
        self.assertIn(hidden.id, scope)
        self.assertNotIn(hidden.id, state[3])
        earlier = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=hidden.id,
            value=dict(words='Earlier routing'), revision=1, state='answered'))
        retired = self.env['pb.cs.requirement'].create(dict(answer_id=earlier.id, revision=1, decision='rejected'))
        other = catalogue.filtered(lambda q: q.id in state[3] and q != self.question
                                   and q.adapter_key == 'approval_path')[:1]
        self.assertTrue(other)
        undecided = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=other.id,
            value=dict(rows=[dict(kind='manager')]), revision=1, state='answered'))
        state[3] = scope
        state[4].extend([(earlier.id, 1, 'answered'), (undecided.id, 1, 'answered')])
        state[5].append((retired.id, 1, 'rejected', retired.fingerprint))
        original = hashlib.sha256(json.dumps([state + [source.id, source.mapping], canonical],
                                             sort_keys=True).encode()).hexdigest()
        signed.write(dict(snapshot=original, comparison_snapshot=False))
        path = Path(__file__).parents[1] / 'migrations/19.0.17.1.9'
        added = self.env.ref('pb_client_setup.q_ap_66')
        added.active = False
        self.env.flush_all()
        runpy.run_path(str(path / 'pre-migrate.py'))['migrate'](self.env.cr, '19.0.10.0.1')
        added.active = True
        with patch.object(type(self.plan), '_check_inputs', side_effect=AssertionError('Too early')):
            runpy.run_path(str(path / 'post-migrate.py'))['migrate'](self.env.cr, '19.0.10.0.1')
        self.assertFalse(signed.comparison_snapshot)
        upgrade = path.parent / '19.0.17.18.0'
        runpy.run_path(str(upgrade / 'post-migrate.py'))['migrate'](self.env.cr, '19.0.10.0.1')
        finish = runpy.run_path(str(upgrade / 'end-migrate.py'))['migrate']
        finish(self.env.cr, '19.0.10.0.1')
        expected = 'open' if undecided.released_current or other.bank_key in ('AP-35', 'AP-48') else 'answered'
        self.assertEqual((undecided.state, undecided.revision), (expected, 1))
        self.assertTrue(signed.comparison_snapshot)
        finish(self.env.cr, '19.0.10.0.1')
        self.assertEqual(signed.snapshot, original)
        changed = page()
        self.assertFalse(changed['signed'])
        self.assertNotIn('error', changed['past'])
        self.assertEqual(changed['past']['notice'],
                         'The questions changed in an update. Please check and sign again.')
        client._decide_case(key, changed['token'], 'sign', mode='past')
        self.assertTrue(page()['signed'])
        upload(['750.00'])
        self.assertNotIn('notice', page()['past'])
        self.assertFalse(page()['signed'])

    def test_unreadable_published_threshold_only_blocks_its_own_check(self):
        self.company.currency_id = self.env.ref('base.USD')
        self.confirm(steps('manager', limit=dict(fact='amount', value=1000, step=dict(who='manager2'))))
        self.assertTrue(self.change()['can_undo'])
        saved = self.plan._check_inputs(self.question.area_id)[1]
        expected = self.plan._cases_approvals(saved, 0)
        version = self.workflow.published_version_id
        definition = deepcopy(version.definition)
        definition['steps'][-1]['condition']['value'] = '500.000'
        legacy = SimpleNamespace(process_id=self.workflow.process_id,
                                 published_version_id=SimpleNamespace(id=version.id, definition=definition))
        # Supply a legacy definition for the first lookup without rewriting a published rule.
        workflow = type(self.workflow)
        search = workflow.search
        first = [legacy]

        def lookup(model, *args, **kwargs):
            return first.pop() if first else search(model, *args, **kwargs)

        with patch.object(workflow, 'search', lookup):
            rows = self.plan._cases_approvals({'earlier': saved[self.question.bank_key], **saved}, 0)
        self.assertEqual(rows[0]['rule'], 'No matching rule')
        self.assertEqual(rows[0]['outcome'], 'We could not read the amount in this approval rule.')
        self.assertEqual(rows[1:], expected)

    def test_limits_and_preview_use_declared_fact(self):
        real = self.pack.engine._capabilities_of(self.pack.process)
        extra = dict(real, facts={'hours': dict(type='decimal', label='Hours asked for')})
        with patch.object(type(self.service.env[self.pack.process.model_name]), '_approval_capabilities', return_value=extra):
            value = steps('manager', limit=dict(fact='hours', value=5, step=dict(who='manager2')))
            example = self.pack.example(value, self.company, {})
            self.assertIn('4 hours', example)
            self.assertIn('6 hours', example)
            self.assertFalse(self.workflow.draft_version_id)
            self.confirm(value)
            self.assertTrue(self.change()['can_undo'])
            last = self.workflow.published_version_id.definition['steps'][-1]
            self.assertEqual(last['condition'], dict(fact='hours', op='gt', value=5))
            saved = self.plan._check_inputs(self.question.area_id)[1]
            cases = self.plan._cases_approvals(saved, 0)
            self.assertIn('5 hours', cases[-2]['detail'])
            self.assertNotEqual(cases[-2]['outcome'], cases[-1]['outcome'])
            self.assertEqual(self.plan._past_results('approvals', saved, [
                ['Sample', self.question.name, '6', cases[-1]['outcome']]])['same'], 1)
        with self.assertRaises(UserError):
            self.pack.clean(value)

    def test_replacing_conditional_steps_requires_tick_and_restores_everything(self):
        value = steps('manager', limit=dict(fact='amount', value=500, step=dict(who='manager2')))
        old = self.pack._definition(value, self.initial['definition'])
        old['safeguards']['due'].update(kind='working_days', days=4)
        old['safeguards']['independent'] = False
        self.publish(old)
        self.confirm(steps('manager2'))
        warning = next(w for w in self.review()['confirmations'] if w['code'] == 'replace')
        self.assertIn('500', warning['message'])
        self.assertTrue(self.change(omit='replace')['issue'])
        self.assertEqual(self.workflow.published_version_id.definition, old)
        self.assertTrue(self.change()['can_undo'])
        self.assertEqual(self.workflow.published_version_id.definition['safeguards'], old['safeguards'])
        self.change('undo')
        self.assertEqual(self.workflow.published_version_id.definition, old)

    def test_undo_after_later_publish_or_revised_binding(self):
        self.confirm(steps('manager'))
        self.assertTrue(self.change()['can_undo'])
        self.publish(deepcopy(self.workflow.published_version_id.definition))
        with self.assertRaisesRegex(UserError, 'changed since'):
            self.change('undo')

    def test_binding_revision_alone_blocks_undo(self):
        self.confirm(steps('manager'))
        self.assertTrue(self.change()['can_undo'])
        self.binding.write(dict(note='Reviewed again'))
        self.assertFalse(self.review()['can_undo'])
        with self.assertRaisesRegex(UserError, 'changed since'):
            self.change('undo')

    def test_refuse_unfinished_shared_paused_pinned_dated_and_managed(self):
        payload = steps('manager')
        for vals in [dict(mode='paused'), dict(mode='pin', pinned_version_id=self.initial['version']),
                     dict(mode='follow', date_from=fields.Datetime.now())]:
            self.binding.write(vals)
            self.assertTrue(self.pack.blocked(self.company, payload))
        self.binding.write(dict(date_from=False, pinned_version_id=False))
        self.workflow.write(dict(managed_by='another'))
        self.assertIn('Another screen', self.pack.blocked(self.company, payload))
        self.workflow.write(dict(managed_by=False))
        other = self.binding.copy(dict(scope_key='division:42'))
        self.assertIn('shared', self.pack.blocked(self.company, payload))
        other.active = False
        self.assertFalse(self.pack.blocked(self.company, payload))
        self.service.env['pb.approval.matrix'].get_workflow(self.workflow.id)
        self.assertIn('unfinished draft', self.pack.blocked(self.company, payload))
        with self.assertRaises(UserError):
            self.pack.apply(payload, self.company)

    def test_missing_holder_and_language_independent_role(self):
        role = dict(who='role', role='hr_lead')
        value = steps(role)
        holders = self.env['biz.approval.responsibility'].search([
            ('company_id', '=', self.company.id), ('role_key', '=', 'hr_lead')])
        holders.write(dict(active=False))
        self.confirm(value)
        self.assertIn(self.env.ref('pb_client_setup.q_ar_03').name, self.review()['blocked'])
        self.assertEqual(self.pack.choices(self.company)['roles']['hr_lead']['note'], 'Nobody yet')
        with self.assertRaises(UserError):
            self.change()
        user = self.person('sample-role')
        self.service.env['pb.approval.matrix'].set_responsibility(self.company.id, 'hr_lead', '', user.id)
        for lang, label in [('vi_VN', 'Trưởng nhóm nhân sự'), ('id_ID', 'Kepala SDM')]:
            self.env['res.lang']._activate_lang(lang)
            self.env.ref('pb_approval_config.role_hr_lead').with_context(lang=lang).name = label
            translated = self.question.with_context(lang=lang)._pack()
            self.assertEqual(translated.clean(value), value)
            self.assertEqual(translated.choices(self.company)['roles']['hr_lead']['label'], label)
        self.assertTrue(self.change()['can_undo'])
        who = self.workflow.published_version_id.definition['steps'][0]['who']
        self.assertEqual(who['role'], 'hr_lead')

    def test_area_holder_and_pay_data_scope(self):
        lead = self.person('sample-lead')
        self.env['biz.approval.responsibility'].search([
            ('company_id', '=', self.company.id), ('role_key', '=', 'hr_lead')]).write(dict(active=False))
        self.service.env['pb.approval.matrix'].set_responsibility(self.company.id, 'hr_lead', 'division:42', lead.id)
        self.assertTrue(self.pack.blocked(self.company, steps(dict(who='role', role='hr_lead'))))
        old = deepcopy(self.initial['definition'])
        old['steps'][0]['who'] = dict(mode='role', role='hr_lead', scope='area')
        self.publish(old)
        self.confirm(steps('manager', dict(who='role', role='hr_lead')))
        self.assertTrue(self.change()['can_undo'])
        self.assertEqual(self.workflow.published_version_id.definition['steps'][1]['who']['scope'], 'area')
        for n, scope in [(29, 'company'), (44, 'area'), (41, 'area')]:
            pack = self.service.env.ref('pb_client_setup.q_ap_%s' % n)._pack()
            self.assertEqual(pack._role_who('hr_lead', self.initial['definition'])['scope'], scope)

    def test_ambiguous_named_person_resolved_only_in_review(self):
        user = self.person('sample-first')
        other = self.person('sample-second')
        value = steps(dict(who='person', person=user.name))
        answer = self.confirm(value)
        self.assertIn('could not find', self.review()['blocked'])
        detail = self.service.review_settings(check_id=answer.id, person_search=user.name)['rows'][0]
        self.assertEqual({r['id'] for r in detail['person_choices']}, {user.id, other.id})
        other.active = False
        self.assertIn('could not find', self.review()['blocked'])
        token = self.service.review_settings()['token']
        with self.assertRaises(AccessError):
            self.service.with_user(user).change_review(token, 'resolve_people', answer.id, [user.id])
        self.service.change_review(token, 'resolve_people', answer.id, [user.id])
        self.assertEqual(answer.value, value)
        self.assertEqual(self.pack.current(self.company), self.initial)
        saved = self.change()
        self.assertTrue(saved['can_undo'])
        self.assertFalse(saved['corrected'] or saved.get('correction'))
        self.assertEqual(self.workflow.published_version_id.definition['steps'][0]['who']['user_ids'], user.ids)

    def test_mismatch_rolls_back_publication(self):
        self.confirm(steps('manager'))
        matrix = type(self.service.env['pb.approval.matrix'])
        save = matrix.save_draft

        def different_steps(service, version, revision, definition, **kwargs):
            changed = deepcopy(definition)
            changed['steps'][0]['who'] = {'mode': 'skip'}
            return save(service, version, revision, changed, **kwargs)

        with patch.object(matrix, 'save_draft', different_steps):
            self.assertIn('did not match', self.change()['issue'])
        self.assertEqual(self.pack.current(self.company), self.initial)
        self.assertFalse(self.workflow.draft_version_id)

    def test_connected_and_covered_are_checked_on_each_plan_read(self):
        answer = self.confirm(steps('manager'))
        process = self.pack.process
        original = process.model_name
        other = self.env['res.company'].create({'name': 'Second workshop'})
        self.env.user.write({'company_ids': [Command.link(other.id)]})
        process.model_name = False
        fresh = self.service.with_company(other)._admin_plan()
        self.assertNotIn(self.question, fresh._question_scope(False))
        self.assertNotIn(self.question, self.plan._question_scope(False))
        self.assertEqual(answer.value, steps('manager'))
        process.model_name = original
        process.covered_by_key = 'leave'
        self.assertNotIn(self.question, self.plan._question_scope(False))
        process.covered_by_key = False
        self.assertIn(self.question, fresh._question_scope(False))
        self.assertIn(self.question, self.plan._question_scope(False))
        self.assertEqual(self.service._answer_for(self.question.id)[-1], answer)
        remote = self.service.env.ref('pb_client_setup.q_ap_66')
        self.assertEqual(remote.process_key, 'remote_work')
        self.assertIsInstance(remote._pack(), ApprovalRoute)
        self.assertEqual(self.service.env.ref('pb_client_setup.q_ap_27')._pack().name, 'leave_approval')

    def test_disconnected_answer_remains_in_read_only_history(self):
        answer = self.confirm(steps('manager'))
        self.pack.process.model_name = False
        self.assertNotIn(self.question, self.plan._question_scope(False))
        review = self.service.review_settings()
        self.assertFalse(review['rows'])
        notice, = [item for item in review['later'] if item['id'] == self.question.id]
        self.assertIn('This kind of request is not switched on here.', notice['reason'])
        self.assertIn('Their manager', notice['reason'])
        self.assertFalse(self.env['pb.cs.requirement'].search([('answer_id', '=', answer.id)]))

    def test_disconnected_saved_limit_remains_visible_and_undoable(self):
        value = steps('manager', limit=dict(fact='amount', value=500, step=dict(who='manager2')))
        answer = self.confirm(value)
        self.assertTrue(self.change()['can_undo'])
        self.pack.process.model_name = False
        self.assertNotIn(self.question, self.plan._question_scope(False))
        self.assertNotIn('AP-17', self.plan._check_inputs(self.question.area_id)[1])
        with self.assertRaises(AccessError):
            self.service._answer_for(self.question.id)
        review = self.service.review_settings()
        row, = review['rows']
        self.assertEqual(row['blocked'], 'This kind of request is not switched on here.')
        self.assertFalse(row['question'])
        self.assertTrue(row['can_undo'], row)
        self.assertIn('500', str(row['read_back']))
        with self.assertRaises(UserError):
            self.service.change_review(review['token'], 'apply', answer.id)
        ticks = [item['code'] for item in row['confirmations']]
        self.assertIn('coverage_not_run', ticks)
        with self.assertRaises(UserError):
            self.service.change_review(review['token'], 'undo', answer.id, {'confirm': []})
        self.assertFalse(self.workflow.draft_version_id)
        result = self.service.change_review(review['token'], 'undo', answer.id, {'confirm': ticks})
        self.assertEqual(self.workflow.published_version_id.definition, self.initial['definition'])
        self.assertIn(self.question.id, [notice['id'] for notice in result['later']])
        self.assertFalse(result['rows'])

    def test_unconnected_keep_still_checks_snapshot_before_undo(self):
        answer = self.confirm(steps('manager'))
        self.assertTrue(self.change()['can_undo'])
        self.service._save_answer(self.question.id, answer.revision, 'confirm', dict(mode='keep'))
        self.pack.process.covered_by_key = 'leave'
        self.assertTrue(self.review()['can_undo'])
        self.binding.write(dict(note='Changed in settings'))
        self.assertFalse(self.review()['can_undo'])
        with self.assertRaises(UserError):
            self.change('undo')

    def test_history_survives_migration_and_legacy_paths_need_confirmation(self):
        old = {'rows': [{'kind': 'manager'}]}
        answers = self.env['pb.cs.answer']
        for source, dest in [('ap_06', 45), ('ap_21', 23), ('ap_47', 41), ('ap_49', 29),
                             ('ar_01', 1), ('ar_02', 1), ('ap_10', 0), ('ap_26', 0), ('ap_57', 0)]:
            q = self.service.env.ref('pb_client_setup.q_' + source)
            self.assertNotIn(q, self.plan._question_scope(False))
            if dest:
                self.assertEqual(q.retired_into, self.service.env.ref('pb_client_setup.q_ap_%02d' % dest))
            else:
                self.assertTrue(q.hidden_from_client)
            answers |= answers.create(dict(plan_id=self.plan.id, question_id=q.id, revision=2, state='answered',
                value=old if source != 'ar_02' else {'rows': [{'0': '500'}]}))
        legacy = answers.create(dict(plan_id=self.plan.id, question_id=self.question.id, revision=2,
                                     state='answered', value=old))
        self.assertEqual(self.pack.from_answer(old), steps('manager'))
        self.assertTrue(self.review()['blocked'])
        path = Path(__file__).parents[1] / 'migrations/19.0.13.0.0/post-migrate.py'
        spec = spec_from_file_location('route_migration', path)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        before = answers.read(['state', 'revision', 'value', 'write_date'])
        module.migrate(self.env.cr, '19.0.12.0.0')
        module.migrate(self.env.cr, '19.0.12.0.0')
        self.assertEqual(before, answers.read(['state', 'revision', 'value', 'write_date']))
        self.assertEqual(legacy.state, 'open')
        self.assertEqual(legacy.value, old)
        review = self.service.review_settings()
        self.assertFalse(review['rows'])
        self.assertTrue(set(answers.question_id.ids) <= {r['id'] for r in review['later']})
        self.assertEqual(self.initial, self.pack.current(self.company))

        # The same old path, once saved, must not be reopened or rewritten.
        legacy.state = 'answered'
        decision = self.env['pb.cs.requirement'].create(dict(
            answer_id=legacy.id, revision=legacy.revision, decision='updated', reviewed=old,
            records=[self.initial['workflow'], self.initial['version']]))
        legacy_before = legacy.read(['revision', 'state', 'value', 'write_date'])
        prior = decision.read(['revision', 'decision', 'reviewed', 'records', 'write_date'])
        module.migrate(self.env.cr, '19.0.12.0.0')
        self.assertEqual(legacy_before, legacy.read(['revision', 'state', 'value', 'write_date']))
        self.assertEqual(prior, decision.read(['revision', 'decision', 'reviewed', 'records', 'write_date']))

    def test_units_and_signoff_follow_the_record_language(self):
        self.env['res.lang']._activate_lang('vi_VN')
        capabilities = dict(self.pack.engine._capabilities_of(self.pack.process),
                            facts={'hours': {'type': 'decimal', 'label': 'Hours'}})
        with patch.object(type(self.service.env[self.pack.process.model_name]), '_approval_capabilities',
                          return_value=capabilities):
            self.confirm(steps('manager', limit=dict(fact='hours', value=5, step=dict(who='manager2'))))
            self.assertTrue(self.change()['can_undo'])
            english = self.plan.with_context(lang='en_US')._check_page('approvals')
            vietnamese = self.plan.with_context(lang='vi_VN')._check_page('approvals')
            self.assertEqual(english['snapshot'], vietnamese['snapshot'])
            self.assertIn('5 hours', english['rows'][-2]['detail'])
            self.assertIn('5 giờ', vietnamese['rows'][-2]['detail'])

    def test_mixed_currency_blocks_only_money_and_rechecks_at_save(self):
        # The generic adapter exercises the real client and review actions
        # even on a database without the payroll or travel apps.
        value = steps('manager', limit=dict(fact='amount', value=500, step=dict(who='manager2')))
        answer = self.confirm(value)
        ready = self.service.review_settings()
        other = self.env.ref('base.SGD') if self.company.currency_id != self.env.ref('base.SGD') else self.env.ref('base.USD')
        with patch.object(approval_currency, '_currencies', return_value=self.company.currency_id | other):
            warning = 'A money limit cannot be used here because requests can be in more than one currency.'
            options = self.pack.choices(self.company)
            self.assertEqual(options['currency_warning'], warning)
            self.assertNotIn('amount', options['facts'])
            self.assertIn(warning, self.pack.steps(value)[0]['hint'])
            self.assertTrue(self.pack.client_request_option())
            with self.assertRaisesRegex(UserError, 'more than one currency'):
                self.pack.clean(value)
            with self.assertRaisesRegex(UserError, 'more than one currency'):
                self.pack.apply(value, self.company)
            self.assertEqual(self.pack.blocked(self.company, value), warning)
            self.assertIn(warning, self.review()['blocked'])
            with self.assertRaises(UserError):
                self.service.change_review(ready['token'], 'apply', answer.id)
            with self.assertRaises(UserError):
                self.change()
            self.assertFalse(self.workflow.draft_version_id)
            self.assertEqual(self.pack.current(self.company), self.initial)
            self.assertEqual(self.pack.clean(steps('manager')), steps('manager'))
            words = 'Please use a separate limit for each currency.'
            self.service._change_pack_answer(self.question.id, answer.revision, 'pack_request', dict(words=words))
            wish = self.env['pb.cs.line'].search([('plan_id', '=', self.plan.id),
                                                  ('from_question_id', '=', self.question.id)])
            self.assertEqual((wish.kind, wish.quote), ('todo', words))
            self.assertEqual(self.pack.current(self.company), self.initial)
            for process, fact in [('trip', 'advance'), ('hiring_offer', 'annual_total'),
                                  ('jobchange', 'new_wage'), ('scaleraise', 'monthly_cost'),
                                  ('bankfile', 'control_total'), ('newhire', 'wage')]:
                specs = {key: dict(label='Example', type='decimal') for key in (fact, 'hours', 'pct')}
                options = limit_facts(self.service.env, dict(facts=specs), self.company, process)
                self.assertEqual(set(options), {'hours', 'pct'})

    def test_payroll_amounts_follow_this_company_schemes(self):
        if 'hr.formula.config' not in self.env:
            self.skipTest('Pay schemes are optional.')
        configs = self.env['hr.formula.config']
        self.company.currency_id = self.env.ref('base.VND')
        sg = configs.create(dict(name='Sample Singapore', code='CSROUTESG', company_id=self.company.id,
                                 country_code='SG', state='active'))
        self.assertEqual(sg.currency_id.name, 'SGD')
        other = self.env['res.company'].create(dict(name='Other scheme owner'))
        configs.create(dict(name='Other employer', code='CSROUTEOTHER', company_id=other.id,
                            country_code='VN', state='active'))
        payrun = self.service.env.ref('pb_client_setup.q_ap_41')._pack()
        facts = dict(net_total=dict(type='decimal', label='Net'), payslip_count=dict(type='int', label='Slips'))
        for key in ('payrun', 'fundpay', 'backpay', 'bankfile', 'release', 'loads', 'runonly', 'fnf'):
            self.assertEqual(approval_currency.money_unit(self.service.env, self.company, key), 'SGD', key)
        with patch.object(type(payrun.engine), '_capabilities_of', return_value=dict(facts=facts)):
            a, b, c = [dict(who='person', person=self.person('scheme-' + suffix).id) for suffix in 'abc']
            value = steps(a, b, limit=dict(fact='net_total', value=500, step=c))
            checked = payrun.clean(value)
            self.assertEqual(checked['limit']['currency'], 'SGD')
            self.assertIn('500 SGD', payrun.preview(checked) if payrun.process.connected else str(payrun.lines(checked, self.company)))
            configs.create(dict(name='Sample Vietnam', code='CSROUTEVN', company_id=self.company.id,
                                country_code='VN', state='active'))
            options = payrun.choices(self.company)
            self.assertEqual(set(options['facts']), {'payslip_count'})
            self.assertIn('A money limit cannot be used here because', options['currency_warning'])
            count = payrun.clean(steps(a, b, limit=dict(fact='payslip_count', value=500, step=c)))
            self.assertNotIn('currency', count['limit'])
            self.assertIn('500 payslips', str(payrun.lines(count, self.company)))
            with self.assertRaisesRegex(UserError, 'more than one currency'):
                payrun.clean(checked)
            with self.assertRaisesRegex(UserError, 'more than one currency'):
                payrun.apply(checked, self.company)
            sg.active = False
            with self.assertRaisesRegex(UserError, 'currency has changed'):
                payrun.clean(checked)

    def test_same_person_in_one_area_cannot_borrow_another_areas_pool(self):
        self.pack.process.write(dict(bulk_ok=False, money=True))
        first, second = self.person('area-one'), self.person('area-two')
        matrix = self.service.env['pb.approval.matrix']
        matrix.set_responsibility(self.company.id, 'finance', '', first.id)
        for number, user in [(1, first), (2, second)]:
            matrix.set_responsibility(self.company.id, 'hr_lead', 'division:%s' % number, user.id)
        old = deepcopy(self.initial['definition'])
        old['steps'][0]['who'] = dict(mode='role', role='hr_lead', scope='area')
        self.publish(old)
        value = steps(dict(who='role', role='hr_lead'), dict(who='role', role='finance'))
        self.confirm(value)
        self.assertIn('same person', self.review()['blocked'])
        with self.assertRaises(UserError):
            self.change()
        matrix.set_responsibility(self.company.id, 'hr_lead', 'division:1', first.id,
                                  pool_user_ids=[first.id, second.id])
        self.assertFalse(self.review()['blocked'])

    def test_more_cases_without_a_numeric_fact_does_not_repeat_a_route(self):
        self.confirm(steps('manager'))
        self.assertTrue(self.change()['can_undo'])
        saved = self.plan._check_inputs(self.question.area_id)[1]
        capabilities = dict(self.pack.engine._capabilities_of(self.pack.process), facts={})
        with patch.object(type(self.service.env[self.pack.process.model_name]), '_approval_capabilities',
                          return_value=capabilities):
            once = self.plan._cases_approvals(saved, 0)
            self.assertEqual(len(once), 1)
            self.assertEqual(once, self.plan._cases_approvals(saved, 4))

    def test_large_and_zero_limits_in_examples_and_signed_cases(self):
        self.company.currency_id = self.env.ref('base.USD')
        currency = self.company.currency_id.name
        old = {'rows': [dict(kind='manager'), dict(kind='manager2'),
                        dict(kind='amount', amount='5000000', currency=self.company.currency_id.name)]}
        value = self.pack.from_answer(old)
        self.assertIn('5,000,000 ' + currency, self.pack.preview(old))
        example = self.pack.example(value, self.company, {})
        for number in ('4,999,999', '5,000,001'):
            self.assertIn(number + ' ' + currency, example)
        self.confirm(value)
        self.assertTrue(self.change()['can_undo'])
        details = [r['detail'] for r in self.plan._check_page('approvals')['rows']]
        self.assertEqual(len(set(details)), 4)
        self.assertIn('5,000,000 ' + currency, details[-2])
        self.assertNotIn('e+', str(details))
        value['limit']['value'] = 0
        zero = self.pack.example(value, self.company, {})
        self.assertIn('0 ' + currency, zero)
        self.assertNotIn('-1 ' + currency, zero)
        value['limit']['value'] = 1.1
        fractional = self.pack.example(value, self.company, {})
        self.assertIn('0.1 ' + currency, fractional)
        self.assertIn('2.1 ' + currency, fractional)

    def test_undo_after_holder_leaves(self):
        lead = self.person('departing-lead')
        matrix = self.service.env['pb.approval.matrix']
        matrix.set_responsibility(self.company.id, 'hr_lead', '', lead.id)
        value = steps(dict(who='role', role='hr_lead'))
        self.confirm(value)
        self.assertTrue(self.change()['can_undo'])
        self.pack._holders(self.company).filtered(lambda h: h.role_key == 'hr_lead').write({'active': False})
        self.assertTrue(self.pack.blocked(self.company, value))
        self.assertTrue(self.review()['can_undo'])
        self.change('undo')
        self.assertEqual(self.workflow.published_version_id.definition, self.initial['definition'])

    def test_money_includes_wage_changes_pay_runs_and_final_pay(self):
        person = self.person('sample-monetary')
        for n, key in [(39, 'paychange'), (41, 'payrun'), (14, 'fnf')]:
            pack = self.service.env.ref('pb_client_setup.q_ap_%s' % n)._pack()
            self.assertEqual(pack.question.process_key, key)
            self.assertTrue(pack.choices(self.company)['money'])
            with self.assertRaisesRegex(UserError, 'second person'):
                pack.clean(steps(dict(who='person', person=person.id)))

    def test_money_counts_the_deciders_as_answered_without_reading_holders(self):
        self.pack.process.write(dict(bulk_ok=False, money=True))
        first = self.person('finance-first', 'Sample first reviewer')
        second = self.person('finance-second', 'Sample second reviewer')
        finance = dict(who='role', role='finance')
        approver = dict(who='role', role='approver')
        named = dict(who='person', person=first.id)
        with patch.object(ApprovalRoute, '_holders', side_effect=AssertionError('No holder lookups in clean')):
            for value in [steps(finance, finance), steps(named, named),
                          steps(named, dict(who='person', person=first.name)),
                          steps(dict(who='person', person='Unknown'), dict(who='person', person='unknown'))]:
                with self.assertRaises(UserError):
                    self.pack.clean(value)
            for value in [steps(finance, approver), steps(finance, named), steps('manager', named),
                          steps('manager', 'manager2'), steps(named, dict(who='person', person=second.id))]:
                self.assertEqual(self.pack.clean(value), value)

    def test_money_holder_changes_block_only_the_save(self):
        self.pack.process.write(dict(bulk_ok=False, money=True))
        first = self.person('sample-finance', 'Sample finance reviewer')
        second = self.person('sample-other', 'Sample second reviewer')
        matrix = self.service.env['pb.approval.matrix']
        for key in ('finance', 'approver'):
            matrix.set_responsibility(self.company.id, key, '', first.id)
        finance = dict(who='role', role='finance')
        value = steps(finance, dict(who='role', role='approver'))
        answer = self.confirm(value)
        message = 'The same person holds both roles. Put a different person in one of them.'
        self.assertIn(message, self.review()['blocked'])
        self.assertIn(self.service.env.ref('pb_client_setup.q_ar_03').name, self.review()['blocked'])
        with self.assertRaises(UserError):
            self.change()
        self.assertEqual(self.initial, self.pack.current(self.company))
        self.assertIn(message, self.pack.blocked(self.company, steps(finance, dict(who='person', person=first.id))))
        matrix.set_responsibility(self.company.id, 'approver', '', second.id)
        self.assertFalse(self.review()['blocked'])
        matrix.set_responsibility(self.company.id, 'finance', '', second.id)
        self.assertTrue(self.plan._pack_confirmed(answer, self.pack))
        self.assertIn(message, self.review()['blocked'])
        self.assertEqual(answer.value, value)
        matrix.set_responsibility(self.company.id, 'finance', '', first.id)
        self.assertTrue(self.change()['can_undo'])

    def test_money_pool_with_second_eligible_member(self):
        self.pack.process.write(dict(bulk_ok=False, money=True))
        first = self.person('pool-one')
        second = self.person('pool-two')
        matrix = self.service.env['pb.approval.matrix']
        matrix.set_responsibility(self.company.id, 'finance', '', first.id)
        matrix.set_responsibility(self.company.id, 'hr_lead', '', first.id,
                                  pool_user_ids=[first.id, second.id])
        value = steps(dict(who='role', role='hr_lead'), dict(who='role', role='finance'))
        self.confirm(value)
        self.assertFalse(self.review()['blocked'])
        matrix.set_responsibility(self.company.id, 'hr_lead', '', first.id, pool_user_ids=[first.id])
        self.assertIn('same person', self.review()['blocked'])

    def test_replacement_warning_compares_special_decisions(self):
        regular = self.pack._definition(steps('manager'), self.initial['definition'])
        who = dict(mode='manager')
        for label, change in [
                ('optional manager', dict(kind='review', who=dict(mode='manager', missing_manager='next'))),
                ('condition', dict(condition=dict(fact='amount', op='gt', value=5))),
                ('tier', dict(min_amount=25)),
                ('tell', dict(kind='notify', who=dict(mode='preparer'))),
                ('joint', dict(kind='joint', who=dict(mode='people', user_ids=[1, 2], all=True))),
                ('any', dict(kind='any', who=dict(mode='team', user_ids=[1, 2]))),
                ('any of', dict(who=dict(mode='people', user_ids=[1, 2], all=False))),
                ('team', dict(who=dict(mode='team', user_ids=[1]))),
                ('country', dict(who=dict(mode='country', countries={'VN': 1}))),
                ('slot', dict(who=dict(mode='adapter', slot='head')))]:
            with self.subTest(step=label):
                special = deepcopy(regular)
                special['steps'][0].update(change)
                if label == 'tier':
                    special['tiers'] = dict(enabled=True, fact='amount')
                self.assertTrue(self.pack._loses_steps(special, regular))
                self.assertFalse(self.pack._loses_steps(special, deepcopy(special)))
        review = deepcopy(regular)
        review['steps'][0].update(kind='review', who=who)
        self.assertFalse(self.pack._loses_steps(review, regular))
        self.publish(review)
        self.assertNotIn('replace', [w['code'] for w in self.pack.confirmation(steps('manager'), self.company)])

    def test_replacing_optional_manager_needs_the_tick(self):
        value = steps('manager', dict(who='role', role='approver'))
        self.service.env['pb.approval.matrix'].set_responsibility(
            self.company.id, 'approver', '', self.person('manager-fallback').id)
        definition = self.pack._definition(value, self.initial['definition'])
        definition['steps'][0].update(kind='review', who=dict(mode='manager', missing_manager='next'))
        self.publish(definition)
        self.confirm(value)
        self.assertIn('replace', [item['code'] for item in self.review()['confirmations']])
        self.assertTrue(self.change(omit='replace')['issue'])
        self.assertEqual(self.workflow.published_version_id.definition['steps'][0]['who']['missing_manager'], 'next')
        self.assertTrue(self.change()['can_undo'])

    def test_keep_preserves_previous_undo_and_shows_a_real_check(self):
        answer = self.confirm(steps('manager'))
        self.assertTrue(self.change()['can_undo'])
        before_keep = self.pack.current(self.company)
        self.service._save_answer(self.question.id, answer.revision, 'confirm', dict(mode='keep'))
        self.assertEqual(self.pack.current(self.company), before_keep)
        requirements = self.env['pb.cs.requirement'].search([('answer_id', '=', answer.id)])
        self.assertEqual(len(requirements), 1)
        self.assertLess(requirements.revision, answer.revision)
        page = self.plan._check_page('approvals')
        self.assertTrue(page['signable'])
        self.assertEqual([(r['topic'], r['rule']) for r in page['rows']], [('AP-17', 'No change')])
        self.assertNotIn('No rule was given', str(page['rows']))
        review = self.service.review_settings()
        saved, = review['rows']
        self.assertTrue(saved['can_undo'])
        self.assertEqual(saved['kind'], 'updated')
        codes = [w['code'] for w in saved['confirmations']]
        result = self.service.change_review(review['token'], 'undo', answer.id, {'confirm': codes})
        self.assertFalse(result['rows'])
        self.assertEqual(answer.value, dict(mode='keep'))
        self.assertEqual(self.workflow.published_version_id.definition, self.initial['definition'])

    def test_scoped_fast_route_has_a_clear_block_before_saving(self):
        fast = self.service.env['biz.approval.seed'].ensure_no_approval_workflow(self.company, 'generic')
        exception = self.binding.copy(dict(scope_key='division:42', workflow_id=fast.id))
        self.confirm(dict(mode='none'))
        self.assertIn('already uses', self.review()['blocked'])
        with self.assertRaises(UserError):
            self.change()
        self.assertEqual(self.pack.current(self.company), self.initial)
        self.assertEqual(exception.workflow_id, fast)

    def test_hidden_types_do_not_contribute_to_counts(self):
        hidden = self.env['pb.cs.question'].search([('bank_key', 'in', ['AP-10', 'AP-26', 'AP-57'])])
        self.assertEqual(len(hidden), 3)
        self.assertTrue(all(hidden.mapped('hidden_from_client')))
        # Make all three connected even without their optional apps.
        hidden.write({'process_key': 'generic'})
        def counts():
            topic = next(row for row in self.plan._topics(editing=True) if row['approvals'])
            return topic['count'], topic['paths']
        count, paths = counts()
        hidden.write({'hidden_from_client': False})
        self.assertEqual(counts(), (count + 3, paths + 3))
        hidden.write({'hidden_from_client': True})
        self.assertEqual(counts(), (count, paths))

    def test_real_pay_file_route_rejects_manager_and_saves_company_hr_lead(self):
        question = self.service.env.ref('pb_client_setup.q_ap_29')
        pack = question._pack()
        if not pack.process.connected:
            self.skipTest('Pay-data files are optional.')
        self.assertNotIn('manager', pack.choices(self.company)['who'])
        with self.assertRaises(UserError):
            pack.clean(steps('manager'))
        lead = self.person('sample-file-lead')
        self.service.env['pb.approval.matrix'].set_responsibility(self.company.id, 'hr_lead', '', lead.id)
        self.service._save_answer(question.id, 0, 'confirm', steps(dict(who='role', role='hr_lead')))
        self.assertNotIn('replace', [w['code'] for w in self.review()['confirmations']])
        self.assertTrue(self.change()['can_undo'])
        saved = pack.current(self.company)['definition']['steps']
        self.assertEqual(saved[0]['who'], dict(mode='role', role='hr_lead', scope='company'))

    def test_client_has_no_admin_notes_and_guided_edits_can_change_limit(self):
        def action(name, changes=None):
            answer = self.service._answer_for(self.question.id)[-1]
            edit = self.plan._pack_pending_edit(answer)
            data = dict(edit_id=edit.id, edit_revision=edit.revision, changes=changes)
            return self.service._change_pack_answer(self.question.id, answer.revision or 0, name, data)

        action('pack_submit', {'mode': 'steps'})
        action('pack_submit', {'steps': [dict(who='manager')]})
        limit = dict(fact='amount', value=500, step=dict(who='manager2'))
        action('pack_edit', {'limit': limit})
        action('pack_submit', {'limit': limit})
        answer = action('pack_confirm')
        self.assertEqual(answer.value['limit'], dict(limit, currency=self.company.currency_id.name))
        view = self.plan._pack_client_view(self.question, answer)
        self.assertNotIn('Undo puts', str(view))
        row = self.review()
        self.assertIn('Undo puts', str(row['change_notes']))
        self.assertNotIn('Undo puts', str(row['comparison_after_lines']))
        action('pack_change')
        action('pack_edit_many', {'mode': 'keep'})
        action('pack_submit_many', steps('manager', limit=dict(limit, value=800)))
        answer = action('pack_confirm')
        self.assertEqual(answer.value['limit']['value'], 800)

    def test_reader_does_not_send_current_or_typed_approvers(self):
        user = self.person('private-example', 'Marigold')
        holder = self.person('private-holder', 'Linh')
        self.service.env['pb.approval.matrix'].set_responsibility(self.company.id, 'hr_lead', '', holder.id)
        self.publish(self.pack._definition(steps(dict(who='person', person=user.id)), self.initial['definition']))
        self.assertIn('Marigold', self.pack.choices(self.company)['current'])
        value = steps(dict(who='person', person='Saffron'))
        with patch.object(type(self.plan), '_connection', return_value=True), patch.object(
                type(self.plan), '_request_reading', return_value=None) as request:
            self.plan._read_pack_words(self.question, self.pack, value, 'ask Marigold, Saffron and Linh first.')
        from ..models.reader import ReadingRequest
        self.assertIsInstance(request.call_args.args[-1], ReadingRequest)
        body = json.loads(request.call_args.args[-1][-1]['content'])
        self.assertEqual(body['target'], 'focus')
        self.assertNotIn('previous', body)
        self.assertNotIn(self.question.bank_key, str(body))
        self.assertNotIn('Marigold', str(body))
        self.assertNotIn('Saffron', str(body))
        self.assertNotIn('Linh', str(body))
        self.assertEqual(body['allowed']['who']['manager'], 'Their manager')
        self.assertEqual(body['allowed']['who']['person'], 'A named person')
        self.assertIn('[person-', body['sources']['words'])
        self.assertNotIn('current', body['allowed'])

    def test_reader_accepts_steps_and_limit_separately_with_evidence(self):
        def read(value, words, parts):
            reply = json.dumps({'requirements': [dict(source='words', quote=words, statement=words,
                topic='approvals', target=self.question.bank_key, kind='draft', payload=parts)]})
            with patch.object(type(self.plan), '_connection', return_value=True), patch.object(
                    type(self.plan), '_reading_model', return_value='example'), patch.object(
                    type(self.plan), '_request_reading', return_value=reply):
                return self.plan._read_pack_words(self.question, self.pack, value, words, focus=next(iter(parts)))

        value, ok = read(dict(mode='steps'), 'their manager approves', dict(steps=[dict(who='manager')]))
        self.assertTrue(ok)
        self.assertEqual(value, steps('manager'))
        limit = dict(fact='amount', value=500, step=dict(who='manager2'))
        words = "their manager's manager checks amounts over 500"
        result, ok = read(value, words, dict(limit=limit))
        self.assertTrue(ok)
        self.assertEqual(result, steps('manager', limit=dict(limit, currency=self.company.currency_id.name)))
        self.assertEqual(read(value, words, dict(limit=dict(limit, value=900))), (value, False))
        self.assertEqual(self.pack.current(self.company), self.initial)

    def test_assigned_analyst_sees_holder_problem(self):
        analyst = self.person('sample-analyst')
        analyst.write({'group_ids': [Command.link(self.env.ref('biz_approval_workflow.group_approval_config').id)]})
        self.pack._holders(self.company).filtered(lambda h: h.role_key == 'hr_lead').write({'active': False})
        self.confirm(steps(dict(who='role', role='hr_lead')))
        self.plan.write(dict(mode='analyst', analyst_id=analyst.id))
        row = self.service.with_user(analyst).with_company(self.company).review_settings()['rows'][0]
        self.assertIn(self.env.ref('pb_client_setup.q_ar_03').name, row['blocked'])
        self.assertNotIn('answer this question again', row['blocked'])

    def test_all_monetary_limits_pin_currency_and_nonmoney_limits_do_not(self):
        value = steps('manager', limit=dict(fact='amount', value=500, step=dict(who='manager2')))
        answer = self.confirm(value)
        self.assertEqual(answer.value['limit']['currency'], self.company.currency_id.name)
        other = self.env.ref('base.SGD') if self.company.currency_id != self.env.ref('base.SGD') else self.env.ref('base.USD')
        with patch.object(approval_currency, '_currencies', return_value=other):
            with self.assertRaisesRegex(UserError, 'currency has changed'):
                self.pack.clean(answer.value)
            self.assertIn('currency has changed', self.review()['blocked'])
        for process, keys in [('tripadvance', ['amount', 'claimed', 'unspent']),
                              ('training_request', ['amount', 'allowance_left']),
                              ('fundpay', ['amount', 'employee_share', 'employer_share']),
                              ('loads', ['amount_total']), ('runonly', ['amount_total']), ('fnf', ['net_amount'])]:
            specs = {key: dict(type='decimal', label='Value') for key in keys + ['hours']}
            with patch.object(approval_currency, '_currencies', return_value=self.company.currency_id):
                options = limit_facts(self.service.env, dict(facts=specs), self.company, process)
                for key in keys:
                    self.assertEqual(options[key]['unit'], self.company.currency_id.name)
                self.assertEqual(options['hours']['unit'], 'hours')
            with patch.object(approval_currency, '_currencies', return_value=self.company.currency_id | other):
                self.assertEqual(set(limit_facts(self.service.env, dict(facts=specs), self.company, process)), {'hours'})

    def test_sign_off_groups_kept_requests_alongside_saved_steps(self):
        for index in range(2):
            other = self.question.copy(dict(bank_key='TEST-KEEP-%s' % index))
            self.service._save_answer(other.id, 0, 'confirm', dict(mode='keep'))
        cases = self.plan._check_page('approvals')['rows']
        self.assertEqual([r['outcome'] for r in cases], ['2 requests: no change'])
        self.confirm(steps('manager'))
        self.change()
        cases = self.plan._check_page('approvals')['rows']
        self.assertEqual([r['outcome'] for r in cases if r['rule'] == 'No change'], ['2 requests: no change'])
        self.assertTrue(any(r['rule'] == 'Published approval steps' for r in cases))

    def test_omitted_holders_question_has_no_link_and_conditions_use_display_words(self):
        holders = self.env.ref('pb_client_setup.q_ar_03')
        self.pack._holders(self.company).filtered(lambda h: h.role_key == 'hr_lead').write({'active': False})
        self.confirm(steps(dict(who='role', role='hr_lead')))
        self.assertEqual(self.review()['holders_question'], holders.id)
        self.plan.omitted_ids = [Command.link(holders.id)]
        self.assertNotIn('holders_question', self.review())
        old = self.pack._definition(steps('manager'), self.initial['definition'])
        old['steps'][0]['condition'] = dict(fact='internal_code', op='in', value=['old_type', 'another_kind'])
        for lang in ['en_US', 'vi_VN', 'id_ID']:
            sentence = self.question.with_context(lang=lang)._pack()._sentence(old)
            self.assertNotIn('_', sentence)
            self.assertIn('old type', sentence)
