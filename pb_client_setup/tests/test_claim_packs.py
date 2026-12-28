"""Claims and travel through the real review, with three different logins."""
from datetime import date
from pathlib import Path
from importlib.util import module_from_spec, spec_from_file_location
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from .test_time_packs import TimePackCase
from ..question_wording import stock_wording


@tagged('post_install', '-at_install')
class TestClaimPacks(TransactionCase):
    pack = TimePackCase.pack
    confirm = TimePackCase.confirm
    change = TimePackCase.change

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.company, cls.other = cls.env['res.company'].create([
            dict(name='Example workshop'), dict(name='Example office')])
        for company in (cls.company, cls.other):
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
            allowed_company_ids=[cls.company.id, cls.other.id], lang='en_US', tz='UTC')
        cls.settings = cls.service.with_user(login('Settings', ['base.group_system']))
        cls.analyst = cls.service.with_user(login('Analyst', []))
        cls.plan = cls.service._admin_plan()
        cls.plan.area_ids.write({'enabled': True})
        cls.plan.write(dict(mode='analyst', analyst_id=cls.analyst.env.uid))

    def row(self, answer, service):
        return next(r for r in service.review_settings()['rows'] if r['id'] == answer.id)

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
        self.assertTrue(self.plan._pack_client_view(pack.question.sudo(), answer)['saved'])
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
        view = self.plan._pack_client_view(pack.question.sudo(), answer)
        self.assertEqual(view['status'], 'Sent for review')
        self.assertFalse(view['saved'])
        self.assertFalse(self.row(answer, self.service)['can_undo'])
        with self.assertRaises(UserError):
            self.change(answer, 'undo')
        self.assertEqual(mail, self.env['mail.mail'].sudo().search([]).ids)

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
                    dict(name=' example TRAIN '), dict(name='Taxi', sequence=-1)]:
            with self.assertRaises(UserError):
                pack.clean(dict(rows=[row]))
        name = 'Example airport parking'
        self.exercise(pack, dict(rows=[dict(name=name)]), ['shared'],
                      lambda: service.search([('name', '=', name)]).write(dict(name='Changed parking')))
        self.assertEqual(item.name, 'Example train')
        self.assertTrue(item.active)

    def kind(self):
        return self.env['product.product'].with_company(self.company).create(dict(
            name='Example supplies', can_be_expensed=True, standard_price=0, company_id=self.company.id))

    def test_year_limits(self):
        pack = self.pack('ex_02')
        kind = self.kind()
        with patch.object(fields.Date, 'context_today', return_value=date(2027, 11, 1)):
            choices = pack.choices(self.company)
        self.assertEqual(choices['year'], 2028)
        self.assertIn(kind.id, choices['kinds'])
        self.assertIn('Books', pack.previous_text(dict(rows=[{'0': '2028', '1': 'Books'}])))
        row = dict(kind=kind.id, year=2028, amount='0', currency=self.company.currency_id.name)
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
        for code in ('AP-62', 'AP-11', 'AP-63'):
            self.assertIn(code, notice['reason'])
        self.assertFalse({'EX-02', 'EX-03', 'EX-05', 'EX-07'} & self.plan._targets(False).keys())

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
        question.update_field_translations('name', {'en_US': 'Our local title'})
        for attempt in range(2):
            for file in ['pre-migrate.py', 'post-migrate.py']:
                spec = spec_from_file_location('claim_wording', path / file)
                migration = module_from_spec(spec)
                spec.loader.exec_module(migration)
                migration.migrate(self.env.cr, '19.0.16.10.0')
        self.assertEqual(question.with_context(lang='en_US').name, 'Our local title')
        for lang in ('id_ID', 'vi_VN'):
            for field, copy in stock.items():
                self.assertEqual(question.with_context(lang=lang)[field], copy[lang][-1])
        self.assertEqual(answer.value, old)
        self.assertEqual(answer.state, 'open')
