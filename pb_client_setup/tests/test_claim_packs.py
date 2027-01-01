"""Claims and travel through the real review, with three different logins."""
from datetime import date
import json
import runpy
from unicodedata import normalize
from pathlib import Path
from importlib.util import module_from_spec, spec_from_file_location
from types import SimpleNamespace
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from .test_time_packs import TimePackCase
from ..models.money import AMOUNT_RULES, money_digits, money_labels, parse_money
from ..question_wording import stock_wording


class ClaimCase:
    pack = TimePackCase.pack
    change = TimePackCase.change

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.company, cls.other = cls.env['res.company'].create([
            dict(name='Example workshop'), dict(name='Example office')])
        for company in (cls.company | cls.other):
            company.resource_calendar_id = cls.env['resource.calendar'].create(dict(
                name='Example week', company_id=company.id, tz='UTC'))

        def login(name, groups):
            user = cls.env['res.users'].with_context(no_reset_password=True).create(dict(
                name=name, login='claim-' + name.lower() + '@example.invalid', company_id=cls.company.id,
                company_ids=[Command.set((cls.company | cls.other).ids)],
                group_ids=[Command.set(cls.env.ref('base.group_user').ids)]))
            user.write(dict(tz='UTC', group_ids=[Command.link(cls.env.ref(g).id)
                                                 for g in groups if cls.env.ref(g, False)]))
            return user

        manager = login('Manager', ['base.group_system', 'hr.group_hr_manager', 'hr_expense.group_hr_expense_manager'])
        cls.service = cls.env['pb.cs.plan'].with_user(manager).with_context(
            allowed_company_ids=(cls.company | cls.other).ids, lang='en_US', tz='UTC')
        cls.settings = cls.service.with_user(login('Settings', ['base.group_system']))
        cls.analyst = cls.service.with_user(login('Analyst', []))
        cls.plan = cls.service._admin_plan()
        cls.plan.area_ids.write({'enabled': True})
        cls.plan.write(dict(mode='analyst', analyst_id=cls.analyst.env.uid))

    def confirm(self, pack, value):
        answer = self.service._answer_for(pack.question.id)[-1]
        return self.service._save_answer(pack.question.id, answer.revision or 0, 'confirm', value)

    def historical_choice(self, key, choice):
        question = self.env.ref('pb_client_setup.q_' + key)
        answer = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=question.id,
            value=dict(choice=choice), state='answered', revision=1))
        self.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1, decision='updated'))
        return answer

    def row(self, answer, service):
        return next(r for r in service.review_settings()['rows'] if r['id'] == answer.id)

    def client_view(self, answer):
        # Resolve the signed-in actor, plan and assigned question just as the
        # answer page does. The plan editor has no direct access to private lines.
        self.assertFalse(self.service.env.su)
        plan, _person, _questions, question, current = self.service._answer_for(answer.question_id.id)
        self.assertEqual((plan.id, current.id), (self.plan.id, answer.id))
        return plan._pack_client_view(question, current)


@tagged('post_install', '-at_install')
class TestClaimPacks(ClaimCase, TransactionCase):
    def exercise(self, pack, raw, ticks, change_after):
        company = self.company
        value = pack.clean(raw)
        before = pack.current(company, value)
        mail = self.env['mail.mail'].sudo().search([]).ids
        answer = self.confirm(pack, raw)
        self.assertEqual(pack.current(company, value), before)
        row = self.row(answer, self.service)
        self.assertFalse(row['blocked'], row)
        self.assertEqual(row['link']['context'], {'pb_lens': 'workspace_settings'})
        self.assertEqual(row['link']['expense_step'], pack.ref)
        self.assertEqual(row['link']['open_label'], 'Open ' + pack.label)
        self.assertEqual([t['code'] for t in row['confirmations']], ticks)
        reader = self.row(answer, self.analyst)
        self.assertTrue(reader['read_only'] and reader['blocked'].startswith('Ask '))
        self.assertFalse(reader['link']['action'])
        with self.assertRaises(AccessError):
            self.analyst.change_review(self.analyst.review_settings()['token'], 'apply', answer.id)
        result = self.service.change_review(self.service.review_settings()['token'], 'update', value=[answer.id])
        self.assertEqual(result['batch_summary'], dict(saved=0, not_saved=1))
        for tick in ticks:
            self.assertTrue(self.change(answer, omit=tick)['save_failed'])
            self.assertEqual(pack.current(company, value), before)
        with patch.object(type(pack), 'verify', side_effect=UserError('Nothing was saved.')) as verify:
            self.assertTrue(self.change(answer)['save_failed'])
            verify.assert_called_once()
        self.assertEqual(pack.current(company, value), before)
        saved = self.change(answer)
        self.assertTrue(saved['can_undo'], saved)
        self.assertEqual(saved['read_back'], pack.lines(value, company))
        self.assertEqual(pack.current(company, value), value)
        self.assertTrue(self.client_view(answer)['saved'])
        for warning in saved.get('confirmations', []):
            with self.assertRaises(UserError):
                self.change(answer, 'undo', omit=warning['code'])
        self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')
        self.assertFalse(pack.equal(pack.current(company, value), value))
        limited = self.row(answer, self.settings)
        if pack.name in ('trip_cost_types', 'claim_year_limits') or not self.settings.env[pack.model]._pb_can_setup():
            self.assertTrue(limited['blocked'].startswith('Ask '), limited)
            self.assertTrue(limited['can_send_back'] and limited['read_only'])
            self.assertFalse(limited['link']['action'])
            with self.assertRaises(UserError):
                self.settings.change_review(self.settings.review_settings()['token'], 'apply', answer.id)
        else:
            self.assertFalse(limited['blocked'], limited)
            self.service = self.settings
        self.assertTrue(self.change(answer)['can_undo'])
        change_after()
        view = self.client_view(answer)
        self.assertEqual(view['status'], 'Sent for review')
        self.assertFalse(view['saved'])
        self.assertFalse(self.row(answer, self.service)['can_undo'])
        with self.assertRaises(UserError):
            self.change(answer, 'undo')
        self.assertEqual(mail, self.env['mail.mail'].sudo().search([]).ids)

    def test_manual_note_cannot_be_decided_as_a_draft(self):
        question = self.env.ref('pb_client_setup.q_ex_06')
        answer = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=question.id,
            value=dict(words='Pay a daily allowance.'), state='answered', revision=1))
        row = self.row(answer, self.settings)
        self.assertEqual(row['kind'], 'manual')
        self.assertTrue(row['read_only'])
        self.assertFalse(row['issue'] or row['link']['action'])
        self.assertIn('HR manager', row['blocked'])
        for service, reason in [(self.settings, 'HR manager'), (self.service, 'Check this note')]:
            for action in ('accept', 'reject'):
                with self.assertRaisesRegex(UserError, reason):
                    service.change_review(service.review_settings()['token'], action, answer.id)

    def test_unchanged_claim_choices_do_not_show_as_edited(self):
        for key, choice, field in [('ex_03', 'yes', 'allow_over'), ('ex_07', 'payrun', 'paid_by')]:
            pack = self.pack(key)
            answer = self.historical_choice(key, choice)
            decision = self.env['pb.cs.requirement'].search([('answer_id', '=', answer.id)])
            decision.reviewed = {field: choice}
            plan, person = self.service._answer_actor()
            doc = self.service._document(plan, person)
            line = next(row for row in doc['lines'] if row['question'] == pack.question.id)
            self.assertFalse(line['edited'])

    def test_old_claim_choices_recheck_settings_without_inventing_undo(self):
        self.company.write(dict(pb_claims_paid_by='payrun', pb_expense_allow_over=True))
        for key, choice, field, change in [('ex_03', 'yes', 'allow_over', dict(pb_expense_allow_over=False)),
                                          ('ex_07', 'payrun', 'paid_by', dict(pb_claims_paid_by='finance'))]:
            pack = self.pack(key)
            answer = self.historical_choice(key, choice)
            self.assertEqual(pack.read_answer(answer.value), {field: choice})
            self.assertEqual(pack.preview(answer.value), pack.preview({field: choice}))
            view = self.client_view(answer)
            self.assertTrue(view['confirmed'] and view['saved'], view)
            self.assertEqual(view['status'], 'Saved in settings')

            def document_status():
                plan, person = self.service._answer_actor()
                document = self.service._document(plan, person)
                return next(line['kind'] for line in document['lines'] if line.get('question') == pack.question.id)

            self.assertEqual(document_status(), 'set')
            self.assertFalse(self.row(answer, self.service).get('can_undo'))
            with self.assertRaises(UserError):
                self.change(answer, 'undo')
            self.company.write(change)
            self.assertFalse(self.client_view(answer)['saved'])
            self.assertEqual(document_status(), 'draft')

    def _upgrade_released_answer(self, key, value, expected, words):
        pack = self.pack(key)
        other = self.service.with_company(self.other)._admin_plan()
        unanswered, settled = self.env['pb.cs.answer'].create([
            dict(plan_id=plan.id, question_id=pack.question.id, state='answered', revision=1, value=value)
            for plan in (self.plan, other)])
        decision = self.env['pb.cs.requirement'].create(dict(answer_id=settled.id, revision=1, decision='updated'))
        evidence = [dict(key='s1', quote=words, revision=1)]
        line = self.env['pb.cs.line'].create(dict(plan_id=self.plan.id, area_id=pack.question.area_id.id,
            author_id=self.env.uid, statement=words, source='file', quote=words, kind='manual',
            target_id=pack.question.id, proposal=value, evidence=evidence))
        self.env.flush_all()
        root = Path(__file__).parents[1] / 'migrations'
        self.env['ir.config_parameter'].sudo().set_param('pb_client_setup.released_answers_10', False)
        # The loader runs every pre step before loading data, then post and end.
        versions = ['19.0.11.0.0', '19.0.17.0.0', '19.0.17.1.5', '19.0.17.1.8', '19.0.17.1.9', '19.0.17.18.0']
        for stage in ('pre', 'post', 'end'):
            for version in versions:
                path = root / version / (stage + '-migrate.py')
                if path.exists():
                    runpy.run_path(str(path))['migrate'](self.env.cr, '19.0.10.0.1')
                    self.assertEqual(unanswered.value, value)
                    self.assertEqual(settled.value, value)
                    self.assertEqual(line.proposal, value)
                    if stage == 'post':
                        self.assertEqual(unanswered.state, 'answered')
                        self.assertFalse(line.dropped)
        self.assertEqual(unanswered.state, 'answered' if expected else 'open')
        self.assertEqual(settled.state, 'answered')
        self.assertEqual(decision.decision, 'updated')
        self.assertEqual((line.evidence, line.quote, line.source), (evidence, words, 'file'))
        self.assertEqual(pack.read_answer(value), expected)
        self.assertFalse(pack.no_change(value))
        if expected:
            self.assertEqual(pack.from_answer(value), expected)
            self.assertFalse(line.dropped)
        else:
            self.assertIn(words, pack.previous_text(value))
            self.assertEqual(pack.comparison_value(value), value)
            with self.assertRaises(UserError):
                pack.from_answer(value)
            view = self.client_view(unanswered)
            self.assertFalse(view['complete'])
            self.assertIn(words, str(view['lines']))
            self.assertFalse(other._pack_confirmed(settled, pack))
            with self.assertRaises(UserError):
                self.service._change_pack_answer(pack.question.id, unanswered.revision, 'pack_confirm', {})
            self.assertEqual(unanswered.value, value)
            if key == 'ex_05':
                for action in ('save', 'confirm'):
                    for rows in ([], [dict(name='')]):
                        with self.assertRaises(UserError):
                            self.service._save_answer(pack.question.id, unanswered.revision, action, dict(rows=rows))
                        self.assertEqual(unanswered.value, value)

    def test_upgrade_released_trip_costs(self):
        self._upgrade_released_answer('ex_05', {'rows': [
            {'0': 'Train', '1': '1', '2': 'Yes'}, {'0': 'Hotel'}]}, {}, 'Train')

    def test_upgrade_released_limits(self):
        self.kind()
        self._upgrade_released_answer('ex_02', {'rows': [
            {'0': '2028', '1': 'Books', '2': 'Everyone', '3': '1200', '4': 'SGD', '5': 'Study'}]}, {}, 'Books')

    def test_upgrade_released_over_limit(self):
        self._upgrade_released_answer('ex_03', dict(choice='yes', words='Ask first'), dict(allow_over='yes'), 'Ask first')

    def test_upgrade_released_payment(self):
        self._upgrade_released_answer('ex_07', dict(choice='payrun', words='Monthly'), dict(paid_by='payrun'), 'Monthly')

    def test_unavailable_payment_choices_stay_readable_and_locked(self):
        for key, value, words in [('ex_07', dict(paid_by='payrun'), 'In the next pay run'),
                                  ('ex_03', dict(allow_over='yes'), 'Yes')]:
            pack = self.pack(key)
            answer = self.confirm(pack, value)
            with patch.object(type(self.env[pack.model]), '_pb_can_setup', None):
                self.assertEqual(pack.previous_text(value), words)
                view = self.client_view(answer)
                self.assertTrue(view['readonly'])
                self.assertIn('update Expenses', view['status'])
                self.assertIn(words, str(view['lines']))
                self.assertIn(words, self.row(answer, self.service)['text'])
                with self.assertRaisesRegex(UserError, 'update Expenses'):
                    self.service._change_pack_answer(pack.question.id, answer.revision, 'pack_change', {})
                self.assertEqual(answer.value, value)

    def test_claim_note_requires_an_administrator(self):
        for key in ('ex_01', 'ex_04'):
            question = self.env.ref('pb_client_setup.q_' + key)
            link = self.analyst._manual_link(question)
            self.assertFalse(link['action'])
            self.assertEqual(link['reason'], 'Ask an administrator for this company to check this answer.')

    def test_old_expense_services_ask_for_an_update(self):
        for key, method in [('ex_02', '_setup_kinds'), ('ex_05', '_setup_lock')]:
            pack = self.pack(key)
            with patch.object(type(self.env[pack.model]), method, None):
                self.assertIn('update Expenses', pack.later(self.company)['client'])
                self.assertIn('update Expenses', pack.review_access(self.company))
                self.assertFalse(pack.choices(self.company))
                self.assertIsNone(pack.current(self.company, dict(rows=[])))

    def test_saved_comparison_when_supporting_methods_are_missing(self):
        kind = self.kind()
        for key, row in [('ex_05', dict(name='Example local cab')),
                         ('ex_02', dict(kind=kind.id, year=2028, amount=0, currency=self.company.currency_id.name))]:
            pack = self.pack(key)
            answer = self.confirm(pack, dict(rows=[row]))
            self.assertTrue(self.change(answer)['can_undo'])
            with patch.object(type(self.env[pack.model]), '_setup_state', None):
                saved = pack.saved_payload(self.company, answer.value, answer.value)
                info = pack.compare(self.company, saved)
                self.assertIn('update Expenses', info['blocked'])
                self.assertEqual(pack.hidden(self.company, saved), [])
                self.assertFalse(pack.confirmation(saved, self.company))
                view = self.client_view(answer)
                self.assertTrue(view['readonly'])
                self.assertIn('update Expenses', view['status'])
                review = self.service.review_settings()
                visible = [r for r in review['rows'] if r['id'] == answer.id]
                reasons = [r['blocked'] for r in visible] + [r['reason'] for r in review['later']]
                self.assertTrue(any('update Expenses' in (reason or '') for reason in reasons))

    def test_main_contact_applies_claim_payment(self):
        from .common import application_client, application_offer, apply_offer
        pack = self.pack('ex_07')
        self.company.pb_claims_paid_by = 'finance'
        client = application_client(self)
        answer, card = application_offer(client, pack.question, dict(paid_by='payrun'))
        apply_offer(self, client, answer, card)
        self.assertEqual(self.company.pb_claims_paid_by, 'payrun')

    def test_payment(self):
        pack = self.pack('ex_07')
        self.assertEqual(pack.choices(self.company), {route['value']: route['label']
                         for route in self.service.env['pb.settings'].claims_pay()['routes']})
        self.assertTrue(pack.previous_text({'choice': 'payrun', 'words': ''}))
        with self.assertRaises(UserError):
            pack.clean(dict(paid_by='card'))
        self.company.pb_claims_paid_by = 'finance'
        old = self.other.pb_claims_paid_by
        self.exercise(pack, dict(paid_by='payrun'), ['pay'], lambda: self.company.write(dict(pb_claims_paid_by='finance')))
        self.assertEqual(self.other.pb_claims_paid_by, old)

    def test_payment_counts_schemes_and_keeps_approved_claims(self):
        pack = self.pack('ex_07')
        self.company.pb_claims_paid_by = 'finance'
        company = self.company
        currency = self.env.ref('base.VND')
        currency.active = True
        company.currency_id = self.env.ref('base.USD')
        for employer, code in [(company, 'CURRENT'), (self.other, 'OTHER')]:
            self.env['hr.formula.config'].with_company(employer).create(dict(
                name='Example monthly ' + code, code='GUIDEDCLAIM' + code, company_id=employer.id,
                cycle_type='end_cycle', country_code='VN', state='active'))
        worker = self.env['hr.employee'].with_company(company).create(dict(
            name='Example worker', company_id=company.id, resource_calendar_id=company.resource_calendar_id.id))
        claim = self.env['pb.expense.claim'].with_company(company).with_context(tracking_disable=True).create(
            dict(employee_id=worker.id, company_id=company.id, state='approved', pb_pay_route='payrun'))
        ticks = pack.confirmation(dict(paid_by='payrun'), company)
        self.assertEqual([tick['code'] for tick in ticks], ['pay', 'manual', 'waiting'])
        self.assertIn('1', ticks[1]['message'])
        self.assertEqual(ticks[2]['message'], pack.service(company).new(dict(company_id=company.id)).waiting_words)
        self.assertEqual(claim.pb_pay_route, 'payrun')

    def test_over_limit(self):
        pack = self.pack('ex_03')
        if pack.later(self.company):
            self.skipTest('Yearly claim limits are optional.')
        self.assertEqual(set(pack.choices(self.company)), {'yes', 'no'})
        self.assertTrue(pack.previous_text({'choice': 'no'}))
        with self.assertRaises(UserError):
            pack.clean(dict(allow_over='sometimes'))
        old = self.other.pb_expense_allow_over
        self.company.pb_expense_allow_over = False
        self.exercise(pack, dict(allow_over='yes'), ['over'], lambda: self.company.write(dict(pb_expense_allow_over=False)))
        self.assertEqual(self.other.pb_expense_allow_over, old)

    def test_missing_payment_and_limit_fields(self):
        company = SimpleNamespace(_fields={})
        self.assertIn('update Expenses', self.pack('ex_02')._zero_note(company))
        for key in ('ex_07', 'ex_03'):
            pack = self.pack(key)
            self.assertTrue(pack.later(company))
            self.assertIsNone(pack.current(company))
            with patch.object(type(self.env[pack.model]), '_pb_can_setup', None):
                self.assertTrue(pack.later(self.company))
                self.assertFalse(pack.confirmation({}, self.company))
                self.assertFalse(pack.choices(self.company))

    def test_trip_cost_types(self):
        pack = self.pack('ex_05')
        service = self.env[pack.model]
        item = service.create(dict(name='Example train'))
        self.assertIn(item.name, pack.choices(self.company)['items'])
        self.assertTrue(pack.choices(self.company)['url'])
        restricted = pack.question.with_user(self.settings.env.user).sudo()._pack()
        self.assertFalse(restricted.choices(self.company)['url'])
        contact = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Travel contact', login='travel-contact@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)],
            group_ids=[Command.set(self.env.ref('pb_client_setup.group_cs_client').ids)]))
        client = pack.question.with_user(contact).with_context(allowed_company_ids=self.company.ids).sudo()._pack()
        choices = client.client_steps({})[0]['choices']
        self.assertFalse(choices['url'] or choices['path'] or choices['step'])
        self.assertEqual(choices['help'], 'Ask your administrator to rename a cost or switch one off.')
        for row in [dict(id=item.id, name='Changed'), dict(name=item.name, active=False),
                    dict(name=item.name, sequence=23)]:
            with self.assertRaises(UserError):
                pack.clean(dict(rows=[row]))
        name = 'Example airport parking'
        self.exercise(pack, dict(rows=[dict(name=name)]), ['shared'],
                      lambda: service.search([('name', '=', name)]).write(dict(name='Changed parking')))
        self.assertTrue(item.active)

    def test_trip_cost_unknown_cells_are_history(self):
        pack = self.pack('ex_05')
        for row in [{'0': 'Train'}, {'name': 'Train', 'other': 'Unexpected'}, {'old': 'Train'}]:
            raw = dict(rows=[dict(name='Parking'), row])
            self.assertEqual(pack.read_answer(raw), {})
            self.assertIn('Train', pack.previous_text(raw))
            self.assertFalse(pack.no_change(raw))
            self.assertEqual(pack.comparison_value(raw), raw)
            with self.assertRaises(UserError):
                pack.from_answer(raw)

    def test_trip_cost_no_change_is_visible_in_review_and_document(self):
        pack = self.pack('ex_05')
        self.confirm(pack, dict(rows=[]))
        review = self.service.review_settings()
        self.assertIn((pack.question.id, 'No change'), [(r['id'], r['reason']) for r in review['later']])
        plan, person = self.service._answer_actor()
        document = self.service._document(plan, person)
        row = next(line for line in document['lines'] if line.get('question') == pack.question.id)
        self.assertEqual(row['kind'], 'set')
        self.assertIn('No change', row['statement'])

    def test_trip_match_tracks_cost_and_folds_accents(self):
        pack = self.pack('ex_05')
        name = 'Phí đỗ xe'
        alternative = normalize('NFD', ' PHÍ   ĐỖ XE ')
        with self.assertRaises(UserError):
            pack.clean(dict(rows=[dict(name=name), dict(name=alternative)]))
        item = self.env[pack.model].create(dict(name=name))
        answer = self.confirm(pack, dict(rows=[dict(name=alternative)]))
        self.assertTrue(self.client_view(answer)['saved'])
        item.name = name.upper()
        self.assertTrue(self.client_view(answer)['saved'])
        self.assertTrue(self.row(answer, self.service)['already'])
        item.active = False
        self.assertFalse(self.client_view(answer)['saved'])

    def test_old_edits_and_unchanged_submission(self):
        pack = self.pack('ex_05')
        service = self.env[pack.model]
        item = service.create(dict(name='Example train'))
        old = dict(id=item.id, name='Example rename', sequence=18, active=True, rename=True)
        value = dict(rows=[old, dict(old, rename=False, active=False), dict(old, rename=False)])
        for validate in (pack.clean, pack.from_answer):
            with self.assertRaisesRegex(UserError, 'Row 1. Enter only the trip cost name'):
                validate(value)
        answer = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=pack.question.id,
            value=value, state='answered', revision=1))
        view = self.client_view(answer)
        self.assertNotEqual(view['status'], 'No change')
        expected = ' · '.join(['Category: Example rename'] * 3)
        self.assertEqual(view['lines'], [('', expected)])
        self.assertEqual(pack.previous_text(value), expected)
        self.assertEqual(self.row(answer, self.service)['text'], expected)
        self.assertEqual(pack.read_answer(value), {})
        self.assertEqual(pack.from_answer(dict(rows=[])), dict(rows=[]))
        for row in [old, dict(old, id=0, rename=False), *[
                {'name': old['name'], field: old[field]} for field in ('id', 'rename', 'active', 'sequence')]]:
            with self.assertRaises(UserError):
                pack.from_answer(dict(rows=[dict(name='New cost'), row]))
        answer = self.confirm(pack, dict(rows=[dict(name='Example ferry')]))
        self.assertTrue(self.change(answer)['can_undo'])
        revision = answer.revision
        self.service._change_pack_answer(pack.question.id, revision, 'pack_change', {})
        edit = self.plan._pack_pending_edit(answer)
        same = self.service._change_pack_answer(pack.question.id, revision, 'pack_confirm',
            dict(edit_id=edit.id, edit_revision=edit.revision))
        self.assertEqual(same.revision, revision)
        self.assertTrue(self.row(answer, self.service)['can_undo'])
        self.assertEqual(item.name, 'Example train')
        self.assertTrue(item.active)

    def test_single_company_add_and_existing_match(self):
        pack = self.pack('ex_05')
        service = self.env[pack.model]
        with patch.object(type(service), '_setup_shared', return_value=False):
            first = dict(name='Example station parking')
            answer = self.confirm(pack, dict(rows=[first]))
            self.assertFalse(self.row(answer, self.service)['confirmations'])
            self.assertTrue(self.change(answer)['can_undo'])
            self.change(answer, 'undo')
            name = 'Example ferry seat'
            service.create(dict(name=name))
            answer = self.confirm(pack, dict(rows=[dict(name=name.upper())]))
            review = self.row(answer, self.service)
            self.assertTrue(review['already'] or review.get('matched_at_review'), review)
            self.assertFalse(review.get('can_undo'))
            self.assertEqual(service.search_count([('name', '=ilike', name)]), 1)

    def test_shared_cost_undo_counts_settled_revisions_only(self):
        pack = self.pack('ex_05')
        name = 'Example shuttle stop'
        value = dict(rows=[dict(name=name)])
        answer = self.confirm(pack, value)
        self.assertTrue(self.change(answer)['can_undo'])
        item = self.env[pack.model].search([('name', '=', name)])
        other = self.service.with_company(self.other)._admin_plan()
        second = self.env['pb.cs.answer'].create(dict(plan_id=other.id, question_id=pack.question.id,
            value=value, state='answered', revision=1))
        self.assertTrue(self.row(answer, self.service)['can_undo'])
        settled = self.env['pb.cs.requirement'].create(dict(
            answer_id=second.id, revision=1, decision='updated', reviewed=value))
        self.assertFalse(self.row(answer, self.service)['can_undo'])
        settled.reviewed = False
        second.value = dict(rows=[dict(name=name.lower())])
        self.assertFalse(self.row(answer, self.service)['can_undo'])
        settled.write(dict(records=[item.id], reviewed=False))
        second.write(dict(revision=2, state='talk', value=dict(rows=[])))
        self.env['pb.cs.requirement'].create(dict(answer_id=second.id, revision=2, decision='rejected'))
        review = self.row(answer, self.service)
        self.assertFalse(review['can_undo'])
        self.assertEqual(review['undo_blocked'], 'Other companies also use this list. Ask your Payobook team.')
        with self.assertRaisesRegex(UserError, 'Other companies'):
            self.change(answer, 'undo')
        replacement = self.env['pb.cs.requirement'].create(dict(
            answer_id=second.id, revision=3, decision='updated', reviewed=dict(rows=[dict(name='Other cost')])))
        second.write(dict(state='answered', revision=3, value=replacement.reviewed))
        self.assertTrue(self.row(answer, self.service)['can_undo'])
        replacement.decision = False
        self.assertFalse(self.row(answer, self.service)['can_undo'])
        settled.decision = False
        self.assertTrue(self.row(answer, self.service)['can_undo'])
        self.change(answer, 'undo')
        self.assertFalse(item.active)

    def test_reactivation_requires_tick_and_reuses_cost(self):
        pack = self.pack('ex_05')
        service = self.env[pack.model].with_context(active_test=False)
        item = service.create(dict(name='Example river boat', sequence=18, active=False))
        answer = self.confirm(pack, dict(rows=[dict(name='example RIVER boat')]))
        tick = 'restore-%s' % item.id
        warnings = {t['code']: t['message'] for t in self.row(answer, self.service)['confirmations']}
        self.assertIn(item.name, warnings[tick])
        self.assertTrue(self.change(answer, omit=tick)['save_failed'])
        self.assertFalse(item.active)
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertTrue(item.active)
        self.assertEqual(item.sequence, 18)
        self.assertEqual(service.search_count([('name', '=ilike', item.name)]), 1)
        self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')
        self.assertFalse(item.active)

    def test_shared_cost_undo_checks_all_companies_privately(self):
        pack = self.pack('ex_05')
        name = 'Example shuttle tickets'
        answer = self.confirm(pack, dict(rows=[dict(name=name)]))
        self.assertTrue(self.change(answer)['can_undo'])
        item = self.env[pack.model].search([('name', '=', name)])
        employee = self.env['hr.employee'].with_company(self.other).create(dict(
            name='Example passenger', company_id=self.other.id, resource_calendar_id=self.other.resource_calendar_id.id))
        trip = self.env['pb.business.trip'].with_company(self.other).with_context(tracking_disable=True).create(dict(
            employee_id=employee.id, company_id=self.other.id, date_from='2028-02-07', date_to='2028-02-08',
            purpose='Example meeting', currency_id=self.other.currency_id.id))
        self.env['pb.business.trip.line'].with_company(self.other).create([
            dict(trip_id=trip.id, category_id=item.id, amount=10) for i in range(2)])
        draft = self.row(answer, self.service)
        self.assertFalse(draft['can_undo'])
        self.assertEqual(draft['undo_blocked'], 'Other companies also use this list. Ask your Payobook team.')
        with self.assertRaisesRegex(UserError, 'Other companies'):
            self.change(answer, 'undo')
        trip.with_context(tracking_disable=True)._chain_state_write('submitted')
        self.service.env.user.sudo().write({'company_ids': [Command.set(self.company.ids)]})
        self.service = self.service.with_context(allowed_company_ids=self.company.ids)
        blocked = self.row(answer, self.service)
        self.assertFalse(blocked['can_undo'])
        self.assertEqual(blocked['undo_blocked'], 'Other companies also use this list. Ask your Payobook team.')
        self.assertFalse(blocked.get('confirmations'))
        with self.assertRaisesRegex(UserError, 'Other companies'):
            self.change(answer, 'undo')
        self.assertTrue(item.active)

    def kind(self):
        return self.env['product.product'].with_company(self.company).create(dict(
            name='Example supplies', can_be_expensed=True, standard_price=0, company_id=self.company.id))

    def test_money_grammar_and_precision(self):
        # The browser receives these rules from the controller. Check that the
        # isolated browser tests use exactly the same fixture.
        js = (Path(__file__).parents[1] / 'static/tests/review.test.js').read_text()
        self.assertEqual(json.loads(js.split('const moneyRules = ', 1)[1].split(';', 1)[0]), AMOUNT_RULES)
        reasons = json.loads(js.split('const moneyReasons = ', 1)[1].split(';', 1)[0])
        self.assertEqual(money_labels(self.service.env), dict(reasons, rules=AMOUNT_RULES))
        cases = json.loads(js.split('const moneyCases = ', 1)[1].split(';', 1)[0])
        history_cases = json.loads(js.split('const historyMoneyCases = ', 1)[1].split(';', 1)[0])
        for code, places in [('VND', 0), ('IDR', 0), ('SGD', 2), ('USD', 2), ('KWD', 3), ('BHD', 3)]:
            digits = money_digits(self.env.ref('base.' + code))
            self.assertEqual(digits, places)
            for history, examples in ((False, cases), (True, history_cases)):
                for raw, *expected in examples:
                    with self.subTest(currency=code, raw=raw, history=history):
                        wanted = expected[(0, 2, 3).index(digits)]
                        if isinstance(wanted, str):
                            with self.assertRaises(UserError) as refused:
                                parse_money(self.service.env, raw, digits, history=history)
                            self.assertEqual(str(refused.exception), reasons[wanted] % {'digits': digits})
                        else:
                            self.assertEqual(parse_money(self.service.env, raw, digits, history=history), wanted)
            with self.assertRaises(UserError):
                parse_money(self.service.env, '0', digits, positive=True)
            with self.assertRaises(UserError):
                parse_money(self.service.env, float('inf'), digits)

    def test_visible_amount_and_reopening(self):
        pack = self.pack('ex_02')
        kind = self.kind()
        for code in ('VND', 'IDR', 'SGD', 'USD'):
            currency = self.env.ref('base.' + code)
            currency.active = True
            self.company.currency_id = currency
            row = dict(kind=kind.id, year=2028, currency=code, amount='500.000')
            if code in ('USD', 'SGD'):
                with self.assertRaisesRegex(UserError, 'Type 1000') as caught:
                    pack.clean(dict(rows=[row]))
                self.assertEqual(caught.exception.time_box['field'], 'amount')
                row['amount'] = '500,000.00'
            value = pack.clean(dict(rows=[row]))
            self.assertEqual(pack.lines(value, self.company)[0][1], code + ' 500,000')
            self.assertEqual(pack.clean(pack.draft(value)), value)

    def test_expense_choices_use_page_language(self):
        limits, costs = self.pack('ex_02'), self.pack('ex_05')
        kind = self.kind()
        item = self.env[costs.model].create(dict(name='Example local travel'))
        for lang, label in [('vi_VN', 'Đi lại'), ('id_ID', 'Perjalanan')]:
            self.env['res.lang']._activate_lang(lang)
            kind.product_tmpl_id.update_field_translations('name', {lang: label})
            item.update_field_translations('name', {lang: label})
            local = limits.question.with_context(lang=lang)._pack()
            self.assertEqual(local.choices(self.company)['kinds'][kind.id], label)
            raw = dict(kind=kind.id, year=2028, currency=self.company.currency_id.name, amount=500, name=label)
            canonical = local.clean(dict(rows=[raw]))
            self.assertEqual(limits.clean(canonical), canonical)
            zero = local.clean(dict(rows=[dict(raw, amount=0)]))
            self.assertIn(label, local.confirmation(zero, self.company)[1]['message'])
            with self.assertRaisesRegex(UserError, label):
                local.clean(dict(rows=[dict(raw, currency='XXX')]))
            translated = costs.question.with_context(lang=lang)._pack()
            self.assertIn(label, translated.choices(self.company)['items'])
            canonical = translated.clean(dict(rows=[dict(name=label)]))
            self.assertEqual(canonical['rows'][0]['name'], item.name)
            self.assertEqual(translated.lines(canonical, self.company)[0][0], label)
            self.assertEqual(translated.steps(canonical)[0]['choices']['names'], {item.name: label})

    def test_limit_keeps_kind_after_rename(self):
        pack, kind = self.pack('ex_02'), self.kind()
        answer = self.confirm(pack, dict(rows=[dict(kind=kind.id, year=2028, amount=1200,
            currency=self.company.currency_id.name)]))
        kind.product_tmpl_id.name = 'Books and courses'
        self.assertEqual(pack.clean(answer.value)['rows'][0]['name'], 'Books and courses')
        self.assertIn('Books and courses', str(self.client_view(answer)['lines']))
        self.assertTrue(self.change(answer)['can_undo'])
        kind.product_tmpl_id.name = 'Study materials'
        self.assertTrue(self.client_view(answer)['saved'])
        self.assertIn('Study materials', str(self.client_view(answer)['lines']))
        self.assertTrue(self.row(answer, self.service)['can_undo'])
        self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')

    def test_year_limits(self):
        pack = self.pack('ex_02')
        kind = self.kind()
        with patch.object(fields.Date, 'context_today', return_value=date(2027, 11, 1)):
            choices = pack.choices(self.company)
        self.assertEqual(choices['year'], 2028)
        self.assertIn(kind.id, choices['kinds'])
        self.assertIn('Books', pack.previous_text(dict(rows=[{'0': '2028', '1': 'Books'}])))
        row = dict(kind=kind.id, year=2028, amount='0', currency=self.company.currency_id.name)
        for allowed, words in [(True, 'For staff without their own limit, every claim for this in 2028 goes over the limit. The approver decides.'),
                               (False, 'Staff without their own limit cannot claim this in 2028.')]:
            self.company.pb_expense_allow_over = allowed
            value = pack.clean(dict(rows=[row]))
            self.assertIn(words, pack.preview(value))
            self.assertIn(words, pack.lines(value, self.company)[0][1])
            self.assertIn(words, pack.confirmation(value, self.company)[1]['message'])
        for changes in [dict(currency='XXX'), dict(year=1999), dict(amount='-1'), dict(amount='SGD 100'),
                        dict(kind=False), dict(employee=1), dict(amount='')]:
            with self.assertRaises(UserError):
                pack.clean(dict(rows=[dict(row, **changes)]))
        limit = self.env[pack.model].with_company(self.company).create(dict(
            product_id=kind.id, year=2028, amount=1200, active=False, note='Keep this note'))
        self.exercise(pack, dict(rows=[row]), ['limits', 'zero0'], lambda: limit.write(dict(amount=1100)))
        self.assertEqual(limit.note, 'Keep this note')
        self.assertTrue(limit.active)
        self.assertFalse(self.env[pack.model].search_count([('company_id', '=', self.other.id)]))

    def test_limit_tick_and_undo_after_submission(self):
        pack, kind = self.pack('ex_02'), self.kind()
        company = self.company
        employee = self.env['hr.employee'].with_company(company).create(dict(
            name='Example worker', company_id=company.id, resource_calendar_id=company.resource_calendar_id.id))

        def submit():
            claim = self.env['pb.expense.claim'].with_company(company).with_context(tracking_disable=True).create(
                dict(employee_id=employee.id, company_id=company.id))
            self.env['hr.expense'].with_company(company).with_context(tracking_disable=True).create(dict(
                name='Example supplies', company_id=company.id, currency_id=company.currency_id.id, date='2028-01-05',
                employee_id=employee.id, product_id=kind.id, total_amount_currency=250, pb_claim_id=claim.id))
            claim._chain_engine_write('submitted')
            return claim

        previous = submit()
        self.assertEqual(previous.state, 'submitted')
        self.assertEqual(previous.expense_ids.product_id, kind)
        raw = dict(rows=[dict(kind=kind.id, year=2028, currency=company.currency_id.name, amount='100')])
        answer = self.confirm(pack, raw)
        row = self.row(answer, self.service)
        self.assertEqual([t['code'] for t in row['confirmations']], ['limits', 'above0-1'])
        self.assertIn('1', row['confirmations'][1]['message'])
        self.assertTrue(self.change(answer, omit='above0-1')['save_failed'])
        self.assertIsNone(pack.current(company, pack.clean(raw))['rows'][0]['amount'])
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(pack.service(company)._setup_over_count(pack.clean(raw)['rows'][0]), 1)
        new_claim = submit()
        self.assertNotEqual(previous, new_claim)
        review = self.row(answer, self.service)
        self.assertFalse(review['can_undo'])
        self.assertIn('One claim', review['undo_blocked'])
        with self.assertRaisesRegex(UserError, 'One claim'):
            self.change(answer, 'undo')
        value = pack.clean(raw)
        self.assertEqual(pack.current(company, value), value)

    def test_currency_changes_and_personal_limits(self):
        pack = self.pack('ex_02')
        kind = self.kind()
        currency = self.company.currency_id
        foreign = self.env.ref('base.EUR') if currency.name != 'EUR' else self.env.ref('base.USD')
        foreign.active = True
        person = self.env['hr.employee'].with_company(self.company).create(dict(
            name='Example worker', company_id=self.company.id, resource_calendar_id=self.company.resource_calendar_id.id))
        service = self.env[pack.model].with_company(self.company)
        service.create([dict(product_id=kind.id, year=2028, amount=400, employee_id=person.id),
                        dict(product_id=kind.id, year=2029, amount=600, currency_id=foreign.id)])
        rows = [r for r in pack.choices(self.company)['limits'] if r['kind'] == kind.id]
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r['fixed'] and person.name not in str(r) for r in rows))
        personal, = [r for r in rows if r['personal']]
        self.assertEqual(personal, dict(kind=kind.id, year=2028, personal=True, fixed=True,
                                        label='1 person has their own limit.'))
        row = dict(year=2028, kind=kind.id, amount='1200', currency=currency.name)
        with self.assertRaises(UserError):
            pack.clean(dict(rows=[dict(row, year=2029)]))
        answer = self.confirm(pack, dict(rows=[row]))
        self.company.currency_id = foreign
        review = self.row(answer, self.service)
        self.assertIn(foreign.name, review['blocked'])
        self.assertTrue(review['can_send_back'])
        self.assertFalse(service.search_count([('product_id', '=', kind.id), ('year', '=', 2028), ('employee_id', '=', False)]))

    def test_no_expense_kinds_is_later(self):
        pack = self.pack('ex_02')
        service = self.env[pack.model]
        with patch.object(type(service), '_setup_kinds', return_value=self.env['product.product']):
            self.assertTrue(pack.later(self.company))
            self.assertNotIn(pack.question, self.plan._question_scope(False))
            with self.assertRaises(AccessError):
                self.confirm(pack, dict(rows=[]))
        self.kind()
        self.assertIn(pack.question, self.plan._question_scope(False))

    def test_hidden_history_and_private_answers(self):
        scope = self.plan._question_scope(False)
        for key in ('ex_08', 'ns_09', 'ns_10'):
            q = self.env.ref('pb_client_setup.q_' + key)
            self.assertNotIn(q, scope)
            self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=q.id,
                clarification='Previous answer', revision=1, clarification_revision=1, state='talk'))
        notices = self.service.review_settings()['later']
        notice = next(item for item in notices if item['id'] == self.env.ref('pb_client_setup.q_ex_08').id)
        self.assertIn('business trips, expense claims and trip cash advance settlements', notice['reason'])
        self.assertNotRegex(notice['reason'], r'[A-Z]{2}-\d{2}')
        self.assertFalse({'EX-02', 'EX-03', 'EX-05', 'EX-07'} & self.plan._targets(False).keys())

    def test_claim_help_upgrade_keeps_local_wording(self):
        path = Path(__file__).parents[1] / 'migrations' / '19.0.17.1.5'
        question = self.env.ref('pb_client_setup.q_ex_03')
        versions = stock_wording()['q_ex_03']['detail']
        for lang in ('vi_VN', 'id_ID'):
            self.env['res.lang']._activate_lang(lang)
        question.update_field_translations('detail', {lang: words[-2] for lang, words in versions.items()})
        question.update_field_translations('name', {'en_US': 'Our own question'})
        self.env.flush_all()
        for attempt in range(2):
            for file in ('pre-migrate.py', 'post-migrate.py'):
                spec = spec_from_file_location('claim_help', path / file)
                migration = module_from_spec(spec)
                spec.loader.exec_module(migration)
                migration.migrate(self.env.cr, '19.0.17.1.4')
                if file == 'pre-migrate.py':
                    question.update_field_translations('name', {'en_US': 'A replacement title'})
            self.assertEqual(question.with_context(lang='en_US').name, 'Our own question')
            for lang, words in versions.items():
                self.assertEqual(question.with_context(lang=lang).detail, words[-1])
            self.env.flush_all()

    def test_upgrade_keeps_custom_text_and_old_answers(self):
        path = Path(__file__).parents[1] / 'migrations' / '19.0.17.0.0'
        question = self.env.ref('pb_client_setup.q_ex_02')
        stock = stock_wording()['q_ex_02']
        old = dict(rows=[{'0': '2028', '1': 'Books'}])
        answer = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=question.id,
                                                     value=old, state='answered', revision=1))
        for lang in ('id_ID', 'vi_VN'):
            self.env['res.lang']._activate_lang(lang)
            for field, copy in stock.items():
                question.update_field_translations(field, {lang: copy[lang][0]})
        settled = self.historical_choice('ex_03', 'yes')
        languages = self.env['res.lang'].with_context(active_test=False)
        later = languages.search([('active', '=', False)], limit=1)
        self.assertTrue(later, 'This test needs one language that is switched off.')
        languages._activate_lang(later.code)
        question.update_field_translations('name', {later.code: 'Keep this translation'})
        later.active = False
        question.update_field_translations('name', {'en_US': 'Our local title'})
        self.env.flush_all()
        for attempt in range(2):
            for file in ['pre-migrate.py', 'post-migrate.py']:
                spec = spec_from_file_location('claim_wording', path / file)
                migration = module_from_spec(spec)
                spec.loader.exec_module(migration)
                migration.migrate(self.env.cr, '19.0.16.10.0')
                if file == 'pre-migrate.py':
                    question.update_field_translations('name', {'en_US': 'A replacement title'})
            self.env.flush_all()
            self.assertEqual(question.with_context(lang='en_US').name, 'Our local title')
            self.assertEqual(question._fields['name']._get_stored_translations(question)[later.code],
                             'Keep this translation')
            self.assertEqual(settled.state, 'answered')
            self.assertEqual(settled.value, dict(choice='yes'))
        for lang in ('id_ID', 'vi_VN'):
            for field, copy in stock.items():
                self.assertEqual(question.with_context(lang=lang)[field], copy[lang][-1])
        self.assertEqual(answer.value, old)
        self.assertEqual(answer.state, 'open')
