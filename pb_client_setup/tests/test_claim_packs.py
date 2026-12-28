"""Claims and travel through the real review, with three different logins."""
from datetime import date
import json
from pathlib import Path
from importlib.util import module_from_spec, spec_from_file_location
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tools.misc import file_path
from odoo.tools.translate import TranslationImporter

from .test_time_packs import TimePackCase
from ..models.money import AMOUNT_RULES, money_digits, money_labels, parse_money
from ..question_wording import stock_wording


class ClaimCase:
    single_company = False
    pack = TimePackCase.pack
    change = TimePackCase.change

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        if cls.single_company:
            cls.company = cls.env['res.company'].create(dict(name='Example travel office'))
            cls.other = cls.env['res.company']
        else:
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
class TestSingleCompanyTripCosts(ClaimCase, TransactionCase):
    single_company = True

    def setUp(self):
        super().setUp()
        self.costs = self.pack('ex_05')
        service = self.env[self.costs.model].with_company(self.company)
        # On a populated multi-company test database, isolate only the company
        # count. All trip lines, translations, permissions and saves remain real.
        if service._setup_shared():
            count = patch.object(type(service), '_setup_shared', return_value=False)
            count.start()
            self.addCleanup(count.stop)
        self.assertFalse(self.costs.choices(self.company)['shared'])
        self.item = service.create(dict(name='Example road travel'))
        service.create(dict(name='Example other cost'))
        employee = self.env['hr.employee'].with_company(self.company).create(dict(name='Example traveller', company_id=self.company.id,
            resource_calendar_id=self.company.resource_calendar_id.id))
        self.trip = self.env['pb.business.trip'].with_company(self.company).with_context(tracking_disable=True).create(dict(
            employee_id=employee.id, company_id=self.company.id, date_from='2028-03-06', date_to='2028-03-07',
            purpose='Example visit', currency_id=self.company.currency_id.id))
        self.lines = self.env['pb.business.trip.line'].with_company(self.company).create([
            dict(trip_id=self.trip.id, category_id=self.item.id, amount=10) for i in range(2)])
        self.mail = self.env['mail.mail'].sudo().search([]).ids

    def save_cost(self, answer):
        review = self.row(answer, self.service)
        self.assertFalse(review['blocked'], review)
        self.assertTrue(self.row(answer, self.analyst)['read_only'])
        self.assertTrue(self.row(answer, self.settings)['blocked'].startswith('Ask '))
        tick, = review['confirmations']
        self.assertIn('1', tick['message'])
        self.assertTrue(self.change(answer, omit=tick['code'])['save_failed'])
        self.assertTrue(self.change(answer)['can_undo'])

    def test_translated_name_is_not_a_rename_and_usage_uses_page_language(self):
        for lang, label in [('vi_VN', 'Đi đường bộ'), ('id_ID', 'Perjalanan darat')]:
            self.env['res.lang']._activate_lang(lang)
            self.item.update_field_translations('name', {lang: label})
        names = self.item._setup_names()
        for lang in ('vi_VN', 'id_ID'):
            local = self.costs.question.with_context(lang=lang)._pack()
            label = names[lang]
            row = dict(id=self.item.id, name=label, sequence=self.item.sequence + 1)
            clean = local.clean(dict(rows=[row]))
            self.assertEqual(clean['rows'][0]['name'], names['en_US'])
            off = local.clean(dict(rows=[dict(row, active=False)]))
            self.assertIn(label, local.save_access(self.company, off))
            self.assertIn(label, local.confirmation(off, self.company)[0]['message'])
            answer = self.confirm(self.costs, clean)
            self.assertTrue(self.change(answer)['can_undo'])
            self.assertEqual(self.item.sequence, row['sequence'])
            self.assertEqual(self.item._setup_names(), names)
            self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')

    def test_rename_keeps_the_clients_intent_in_another_review_language(self):
        self.env['res.lang']._activate_lang('vi_VN')
        label = 'Xe đi công tác'
        self.item.update_field_translations('name', {'vi_VN': label})
        answer = self.confirm(self.costs, dict(rows=[dict(id=self.item.id, name=label)]))
        self.service = self.service.with_context(lang='vi_VN')
        review = self.row(answer, self.service)
        self.assertEqual(review['kind'], 'draft')
        self.assertFalse(review['already'])
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(self.item.with_context(lang='en_US').name, label)
        self.change(answer, 'undo')
        self.assertEqual(self.item.with_context(lang='en_US').name, 'Example road travel')

    def test_same_cost_cannot_be_renamed_and_added_together(self):
        rename = dict(id=self.item.id, name='Example station cab')
        for name in (self.item.name, rename['name']):
            add = dict(name=name)
            for rows in ([rename, add], [add, rename]):
                with self.assertRaisesRegex(UserError, 'already in use'):
                    self.costs.clean(dict(rows=rows))

    def test_translated_reuse_lines_ticks_and_refusals(self):
        item = self.env[self.costs.model].create(dict(name='Example old cab', active=False))
        for lang, label in [('vi_VN', 'Xe cũ'), ('id_ID', 'Taksi lama')]:
            self.env['res.lang']._activate_lang(lang)
            item.update_field_translations('name', {lang: label})
            local = self.costs.question.with_context(lang=lang)._pack()
            value = local.clean(dict(rows=[dict(name=label)]))
            row = value['rows'][0]
            self.assertEqual(row['id'], item.id)
            self.assertEqual(local.lines(value, self.company)[0][0], label)
            self.assertEqual(local.lines(dict(rows=[dict(row, id=0)]), self.company)[0][0], label)
            self.assertIn(label, local.confirmation(value, self.company)[0]['message'])
            for rows in ([row, dict(name=label)], [dict(row, active='yes')]):
                with self.assertRaisesRegex(UserError, label):
                    local.clean(dict(rows=rows))

    def test_rename_and_undo_every_language(self):
        for lang, name in [('vi_VN', 'Đi đường bộ'), ('id_ID', 'Perjalanan darat')]:
            self.env['res.lang']._activate_lang(lang)
            self.item.update_field_translations('name', {lang: name})
        before = self.item._setup_names()
        answer = self.confirm(self.costs, dict(rows=[dict(id=self.item.id, name='Example taxi')]))
        self.save_cost(answer)
        installed = {'en_US', *dict(self.env['res.lang'].get_installed())}
        self.assertEqual(self.item._setup_names(), {**before, **dict.fromkeys(installed, 'Example taxi')})
        self.item.update_field_translations('name', {'vi_VN': 'Xe khác'})
        self.assertFalse(self.row(answer, self.service)['can_undo'])
        self.assertFalse(self.client_view(answer)['saved'])
        self.item.update_field_translations('name', {'vi_VN': 'Example taxi'})
        self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')
        self.assertEqual(self.item._setup_names(), before)
        self.assertEqual(self.mail, self.env['mail.mail'].sudo().search([]).ids)

    def test_undo_restores_missing_translations_after_language_install(self):
        languages = self.env['res.lang']
        for code in ('vi_VN', 'id_ID'):
            languages._activate_lang(code)
        self.item.update_field_translations('name', {'vi_VN': False, 'id_ID': False})
        before = self.item._setup_names()
        self.assertFalse({'vi_VN', 'id_ID'}.intersection(before))
        answer = self.confirm(self.costs, dict(rows=[dict(id=self.item.id, name='Example cab')]))
        self.save_cost(answer)
        for code in ('vi_VN', 'id_ID'):
            self.assertEqual(self.item._setup_names()[code], 'Example cab')
        later = languages.with_context(active_test=False).search([('active', '=', False)], limit=1)
        if later:
            languages._activate_lang(later.code)
        self.assertTrue(self.row(answer, self.service)['can_undo'])
        self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')
        self.assertEqual(self.item._setup_names(), before)
        self.item.with_context(lang='en_US').name = 'Example new English name'
        for code in ('vi_VN', 'id_ID', *([later.code] if later else [])):
            self.assertEqual(self.item.with_context(lang=code).name, 'Example new English name')

    def test_undo_keeps_shipped_translation_loaded_after_confirm(self):
        languages = self.env['res.lang'].with_context(active_test=False)
        item = self.env.ref('pb_business_trip.cat_lodging').with_context(lang='en_US')
        # Never deactivate a website language. Use Vietnamese if it is new,
        # otherwise load the same shipped file into an unused test language.
        unused = languages.search([('active', '=', False), ('code', 'not in', list(item._setup_names()))])
        later = unused.filtered(lambda lang: lang.code == 'vi_VN') or unused[:1]
        self.assertTrue(later)
        self.assertNotIn(later.code, item._setup_languages())
        self.assertEqual(item.name, 'Lodging')
        answer = self.confirm(self.costs, dict(rows=[dict(id=item.id, name='Example hotel')]))
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(item.name, 'Example hotel')
        self.assertNotIn(later.code, item._setup_names())
        languages._activate_lang(later.code)
        if later.code == 'vi_VN':
            self.env['ir.module.module'].search([('name', '=', 'pb_business_trip')])._update_translations(['vi_VN'])
        else:
            self.env.flush_all()
            importer = TranslationImporter(self.env.cr)
            importer.load_file(file_path('pb_business_trip/i18n/vi_VN.po'), later.code)
            importer.save()
            self.env.invalidate_all()
        self.assertEqual(item._setup_names()[later.code], 'Chỗ ở')
        self.assertTrue(self.client_view(answer)['saved'])
        self.assertTrue(self.row(answer, self.service)['can_undo'])
        self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')
        self.assertEqual(item.name, 'Lodging')
        self.assertEqual(item.with_context(lang=later.code).name, 'Chỗ ở')

    def test_undo_skips_language_deactivated_after_confirm(self):
        languages = self.env['res.lang']
        languages._activate_lang('vi_VN')
        later = languages.with_context(active_test=False).search([('active', '=', False)], limit=1)
        self.assertTrue(later)
        languages._activate_lang(later.code)
        self.item.update_field_translations('name', {'vi_VN': 'Đi đường bộ', later.code: 'Example road'})
        answer = self.confirm(self.costs, dict(rows=[dict(id=self.item.id, name='Example cab')]))
        self.save_cost(answer)
        later.active = False
        self.assertTrue(self.row(answer, self.service)['can_undo'])
        self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')
        self.assertEqual(self.item.name, 'Example road travel')
        self.assertEqual(self.item.with_context(lang='vi_VN').name, 'Đi đường bộ')
        self.assertEqual(self.item._setup_names()[later.code], 'Example cab')

    def test_switch_off_protects_drafts_then_undo(self):
        answer = self.confirm(self.costs, dict(rows=[dict(id=self.item.id, name=self.item.name, active=False)]))
        self.assertIn('draft trips', self.row(answer, self.service)['blocked'])
        self.assertTrue(self.item.active)
        self.trip.with_context(tracking_disable=True)._chain_state_write('submitted')
        self.save_cost(answer)
        self.assertFalse(self.item.active)
        self.assertEqual(self.lines.mapped('category_id'), self.item)
        self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')
        self.assertTrue(self.item.active)
        self.assertEqual(self.mail, self.env['mail.mail'].sudo().search([]).ids)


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
                         ('ex_02', dict(kind=kind.id, year=2028, amount=240, currency=self.company.currency_id.name))]:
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

    def test_trip_cost_types(self):
        pack = self.pack('ex_05')
        service = self.env[pack.model]
        item = service.create(dict(name='Example train'))
        self.assertTrue(pack.choices(self.company)['shared'])
        self.assertIn(item.id, [r['id'] for r in pack.choices(self.company)['items']])
        self.assertIn('Taxi', pack.previous_text(dict(rows=[{'0': 'Taxi'}])))
        for row in [dict(id=item.id, name='Changed'), dict(id=item.id, name=item.name, active=False),
                    dict(id=item.id, name=item.name, sequence=23), dict(name='Taxi', sequence=-1)]:
            with self.assertRaises(UserError):
                pack.clean(dict(rows=[row]))
        name = 'Example airport parking'
        self.exercise(pack, dict(rows=[dict(name=name)]), ['shared'],
                      lambda: service.search([('name', '=', name)]).write(dict(name='Changed parking')))
        self.assertEqual(item.name, 'Example train')
        self.assertTrue(item.active)

    def test_resubmit_new_cost_and_keep_a_manual_addition(self):
        pack = self.pack('ex_05')
        service = self.env[pack.model]
        first = dict(name='Example station parking', sequence=8)
        answer = self.confirm(pack, dict(rows=[first]))
        self.assertTrue(self.change(answer)['can_undo'])
        created = service.search([('name', '=', first['name'])])
        created.write(dict(sequence=11, name=first['name'].upper()))
        self.service._change_pack_answer(pack.question.id, answer.revision, 'pack_change', {})
        edit = self.plan._pack_pending_edit(answer)
        bound, = edit.value['rows']
        self.assertEqual((bound['id'], bound['sequence']), (created.id, 11))
        rows = [dict(bound, sequence=12), dict(name='Example coach ticket')]
        self.service._change_pack_answer(pack.question.id, answer.revision, 'pack_submit_many',
            dict(edit_id=edit.id, edit_revision=edit.revision, changes=dict(rows=rows)))
        answer = self.service._change_pack_answer(pack.question.id, answer.revision, 'pack_confirm',
            dict(edit_id=edit.id, edit_revision=edit.revision))
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(service.search_count([('name', '=ilike', first['name'])]), 1)
        self.assertEqual(created.sequence, 12)
        self.assertTrue(self.client_view(answer)['saved'])
        self.change(answer, 'undo')
        self.assertEqual(created.sequence, 11)
        manual = dict(name='Example ferry seat', sequence=4)
        answer = self.confirm(pack, dict(rows=[manual]))
        added = service.create(dict(manual, sequence=9, name=manual['name'].upper()))
        review = self.row(answer, self.service)
        self.assertEqual(added.sequence, 9)
        self.assertTrue(review['already'] or review.get('matched_at_review'), review)
        self.assertFalse(review.get('can_undo'))
        self.assertTrue(self.client_view(answer)['saved'])

    def test_shared_cost_undo_checks_another_answer_by_id_or_name(self):
        pack = self.pack('ex_05')
        name = 'Example shuttle stop'
        answer = self.confirm(pack, dict(rows=[dict(name=name)]))
        self.assertTrue(self.change(answer)['can_undo'])
        item = self.env[pack.model].search([('name', '=', name)])
        other = self.service.with_company(self.other)._admin_plan()
        second = self.env['pb.cs.answer'].create(dict(plan_id=other.id, question_id=pack.question.id,
            value=dict(rows=[dict(id=0, name=name)]), state='answered', revision=1))
        for row in [dict(id=0, name=name), dict(id=item.id)]:
            second.value = dict(rows=[row])
            review = self.row(answer, self.service)
            self.assertFalse(review['can_undo'])
            self.assertEqual(review['undo_blocked'], 'Other companies also use this list. Ask your Payobook team.')
            with self.assertRaisesRegex(UserError, 'Other companies'):
                self.change(answer, 'undo')
            self.assertTrue(item.active)

        for state in ('open', 'talk', 'passed', 'skipped'):
            second.state = state
            self.assertTrue(self.row(answer, self.service)['can_undo'], state)
        second.write(dict(state='answered', sheet_revision=second.revision))
        self.assertTrue(self.row(answer, self.service)['can_undo'])
        second.sheet_revision = 0
        rejected = self.env['pb.cs.requirement'].create(dict(
            answer_id=second.id, revision=second.revision, decision='rejected'))
        self.assertTrue(self.row(answer, self.service)['can_undo'])
        rejected.decision = 'accepted'
        self.assertFalse(self.row(answer, self.service)['can_undo'])
        second.value = dict(rows=[dict(name='Example unrelated cost')])
        self.env['pb.cs.answer.edit'].create(dict(answer_id=second.id, user_id=self.service.env.uid,
            base_revision=second.revision, value=dict(rows=[dict(id=item.id, name=name)])))
        self.assertTrue(self.row(answer, self.service)['can_undo'])
        self.change(answer, 'undo')
        self.assertFalse(item.active)

    def test_shared_cost_reactivation_requires_tick_and_restores_order(self):
        pack = self.pack('ex_05')
        service = self.env[pack.model].with_context(active_test=False)
        item = service.create(dict(name='Example river boat', sequence=18, active=False))
        answer = self.confirm(pack, dict(rows=[dict(name='example RIVER boat', sequence=6)]))
        tick = 'restore-%s' % item.id
        warnings = {t['code']: t['message'] for t in self.row(answer, self.service)['confirmations']}
        self.assertIn(item.name, warnings[tick])
        self.assertTrue(self.change(answer, omit=tick)['save_failed'])
        self.assertFalse(item.active)
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertTrue(item.active)
        self.assertEqual(item.sequence, 6)
        self.assertEqual(service.search_count([('name', '=ilike', item.name)]), 1)
        self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')
        self.assertFalse(item.active)
        self.assertEqual(item.sequence, 18)

    def test_shared_cost_undo_leaves_a_later_translation_in_place(self):
        pack = self.pack('ex_05')
        self.assertTrue(pack.choices(self.company)['shared'])
        self.assertTrue(pack.choices(self.other)['shared'])
        name = 'Example ferry ticket'
        answer = self.confirm(pack, dict(rows=[dict(name=name)]))
        self.assertTrue(self.change(answer)['can_undo'])
        item = self.env[pack.model].with_company(self.other).search([('name', '=', name)])
        languages = self.env['res.lang']
        later = languages.with_context(active_test=False).search([('active', '=', False)], limit=1)
        self.assertTrue(later)
        languages._activate_lang(later.code)
        item.update_field_translations('name', {later.code: 'Example ferry'})
        self.assertTrue(self.row(answer, self.service)['can_undo'])
        self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')
        self.assertFalse(item.active)
        self.assertEqual(item._setup_names()[later.code], 'Example ferry')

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
        self.assertIn('draft trips', draft['undo_blocked'])
        with self.assertRaisesRegex(UserError, 'draft trips'):
            self.change(answer, 'undo')
        trip.with_context(tracking_disable=True)._chain_state_write('submitted')
        row = self.row(answer, self.service)
        self.assertTrue(row['can_undo'])
        self.assertEqual([t['code'] for t in row['confirmations']], ['shared', 'trips-%s-1' % item.id])
        with self.assertRaises(UserError):
            self.change(answer, 'undo', omit=row['confirmations'][-1]['code'])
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
        for code, places in [('VND', 0), ('IDR', 0), ('SGD', 2), ('USD', 2), ('KWD', 3), ('BHD', 3)]:
            digits = money_digits(self.env.ref('base.' + code))
            self.assertEqual(digits, places)
            for raw, *expected in cases:
                with self.subTest(currency=code, raw=raw):
                    wanted = expected[(0, 2, 3).index(digits)]
                    if isinstance(wanted, str):
                        with self.assertRaises(UserError) as refused:
                            parse_money(self.service.env, raw, digits)
                        self.assertEqual(str(refused.exception), reasons[wanted] % {'digits': digits})
                    else:
                        self.assertEqual(parse_money(self.service.env, raw, digits), wanted)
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
            choice = next(r for r in translated.choices(self.company)['items'] if r['id'] == item.id)
            self.assertEqual(choice['name'], label)
            self.assertEqual(translated.clean(dict(rows=[choice]))['rows'][0]['name'], item.name)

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
