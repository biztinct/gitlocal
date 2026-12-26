"""RIZECALL P1. Only the Hiring estimates change, never the original money."""
import re
from datetime import timedelta
from unittest.mock import patch

import polib
from lxml import html

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tools import format_amount

from .test_privacy_p4 import PrivacyCase
from .test_requests_p3 import P3Case
from .test_role_studio_static import ROOT, _py_strings, _xml_texts


@tagged('post_install', '-at_install', 'rizecall_p1')
class TestHiringMoney(P3Case):

    def setUp(self):
        super().setUp()
        self.usd = self.env.ref('base.USD')
        self.vnd = self.env.ref('base.VND')
        self.idr = self.env.ref('base.IDR')
        self.usd.active = True
        self.vnd.active = True
        self.co.currency_id = self.vnd
        self.today = fields.Date.context_today(self.co)
        self.money = self.env['pb.hiring.money']
        self.rate = self.env['pb.hiring.rate']
        self.leader = self._facade(self.lead)
        self.studio = self.env['pb.hiring.role.studio'].with_user(self.recruiter).with_company(self.co)
        self.shared = self.env['res.currency.rate'].sudo().search_count([])

    def _act(self, verb, **values):
        result = self.leader.act(verb, values)
        self.assertEqual(self.env['res.currency.rate'].sudo().search_count([]), self.shared)
        return result

    def _base(self):
        return self._act('currency_set', currency_id=self.usd.id)

    def _save(self, *pairs, day=None):
        return self._act('rates_save', date_from=str(day or self.today),
                         rates=[dict(currency_id=c.id, units=n) for c, n in pairs])

    def _undo_rates(self, saved):
        self._act('rates_save', date_from=saved['date_from'], rates=saved['before'],
                  base_currency_id=saved['base_currency_id'], remove_empty=saved['remove_empty'])

    def _budget(self):
        first, _last, _fy = self.env['pb.hiring.requisition']._fy_window()
        return self.env['pb.budget.line'].sudo().create({
            'company_id': self.co.id, 'department_id': self.dept.id,
            'period_month': first, 'forecast_cost': 300000, 'actual_cost': 50000,
            'pb_currency_id': self.vnd.id})

    def test_defaults_keep_old_roles_and_the_unconverted_revision(self):
        self._budget()
        old = self._role(title='DEMO Earlier role', budget_cost=100)
        self.assertEqual(old.currency_id, self.vnd)
        self.assertEqual(old.budget_status, 'within')
        self.assertEqual(old._chain_facts()['budget_cost'], {'value': 100, 'unit': 'VND'})
        self.assertEqual(self.studio.blank()['role']['currency_id'], self.vnd.id)
        undo = self._base()
        self.assertEqual(self.studio.blank()['role']['currency_id'], self.usd.id)
        result = self.studio.save(False, {'title': 'DEMO New role', 'department_id': self.dept.id,
                                          'country_id': self.country.id})
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['role']['currency_id'], self.usd.id)
        self.assertEqual(self._role(title='DEMO Direct role').currency_id, self.usd)
        self.assertEqual(old.currency_id, self.vnd)
        self._act('currency_set', currency_id=undo['before'])
        self.assertFalse(self.co.pb_hiring_currency_id)
        self.assertEqual(self.money.hiring_currency(self.co), self.vnd)

    def test_dated_cross_rates_blank_and_undo(self):
        self._base()
        earlier = self.today - timedelta(days=4)
        self._save((self.vnd, 25000), (self.idr, '16,500'), day=earlier)
        self._save((self.vnd, 26000))
        self._save((self.vnd, 27000), day=self.today + timedelta(days=1))
        about = self.money.about
        self.assertEqual(about(3, self.usd, self.vnd, self.co, earlier)['amount'], 75000)
        self.assertEqual(about(2, self.usd, self.vnd, self.co)['amount'], 52000)
        self.assertEqual(about(26234, self.vnd, self.usd, self.co)['amount'], 1.01)
        cross = about(52000, self.vnd, self.idr, self.co)
        self.assertEqual((cross['amount'], cross['date']), (33000, earlier))
        self.assertFalse(about(1, self.vnd, self.idr, self.co, earlier - timedelta(days=1))['known'])
        same = about(26, self.idr, self.idr, self.co)
        self.assertEqual((same['known'], same['amount'], same['date']), (True, 26, False))
        changed = self._save((self.vnd, ''), (self.idr, 17000))
        self.assertFalse(about(1, self.usd, self.vnd, self.co)['known'])
        self.assertFalse(about(1, self.vnd, self.idr, self.co)['known'])
        self._undo_rates(changed)
        self.assertEqual(about(1, self.usd, self.vnd, self.co)['amount'], 26000)
        self.assertEqual(about(1, self.usd, self.idr, self.co)['amount'], 16500)

    def test_resaving_the_same_date_keeps_hidden_blanks_until_undo(self):
        self._base()
        sgd = self.env.ref('base.SGD')
        earlier = self.today - timedelta(days=60)
        self._save((sgd, 1.3), (self.vnd, 25000), day=earlier)
        cleared = self._save((sgd, ''))
        edit = self._save((self.idr, 16500))
        self.assertFalse(self.money.about(1, self.usd, sgd, self.co)['known'])
        self.assertNotIn(sgd.id, self.money._rates(self.co))
        history = self.leader._money_setup()['history']
        self.assertEqual(history[str(self.today)], {sgd.id: '', self.idr.id: 16500})
        changed = self._save((self.vnd, ''), (self.idr, 17000))
        self._undo_rates(changed)
        self.assertEqual(self.leader._money_setup()['history'], history)
        self._undo_rates(edit)
        self.assertEqual(self.leader._money_setup()['history'][str(self.today)], {sgd.id: ''})
        self._undo_rates(cleared)
        self.assertNotIn(str(self.today), self.leader._money_setup()['history'])
        self.assertEqual(self.money.about(1, self.usd, sgd, self.co)['amount'], 1.3)

    def test_existing_usd_role_without_rates_keeps_original_facts(self):
        req = self._role(title='DEMO Existing USD role', currency_id=self.usd.id, budget_cost=12)
        self.assertFalse(self.co.pb_hiring_currency_id)
        self.assertEqual(req._chain_facts(), {
            'over_budget': {'value': False, 'unit': ''},
            'budget_known': {'value': False, 'unit': ''},
            'headcount': {'value': 1, 'unit': 'people'},
            'budget_cost': {'value': 12.0, 'unit': 'USD'},
            'role_type': {'value': 'new_role', 'unit': ''},
            'department': {'value': self.dept.name, 'unit': ''},
            'named_approver': {'value': bool(self.co.pb_mr_approver_id), 'unit': ''},
        })
        self._base()
        self._save((self.vnd, 25000))
        req.write({'budget_cost': 0})
        self.assertEqual(req._chain_facts()['budget_cost'], {'value': 0.0, 'unit': 'USD'})

    def test_budget_and_signoff(self):
        self._base()
        self._budget()
        req = self._role(title='DEMO Budget', budget_cost=12)
        self.assertEqual(req.budget_status, 'unknown')
        self.assertNotIn('Type a rate', req.budget_note)
        self.assertIn('Type a rate', req.with_user(self.lead).budget_display_note)
        reader_note = req.with_user(self.recruiter).budget_display_note
        self.assertEqual(reader_note, 'This request is priced in USD and the budget for %s is kept in VND.'
                         % self.dept.name)
        vals = {'department_id': self.dept.id, 'budget_cost': 12}
        self.assertNotIn('Type a rate', self.studio.budget_check(vals)['note'])
        self.assertIn('Type a rate', self.studio.with_user(self.lead).budget_check(vals)['note'])
        self.assertEqual(req._chain_facts()['budget_cost'], {'value': 12.0, 'unit': 'USD'})
        original = req._chain_revision_values()
        self._save((self.vnd, 25000))
        factors = self.studio.blank()['options']['money'][self.co.id]['rates']
        self.assertEqual(factors[self.vnd.id]['units'], 25000)
        self.assertEqual(factors[self.vnd.id]['date'], str(self.today))
        self.assertEqual(req._chain_revision_values(), original)
        self.assertEqual(req._chain_facts()['budget_cost'], {'value': 300000, 'unit': 'VND'})
        ctx = req._approval_context()
        self.assertEqual((ctx['amount'], ctx['currency_id']), (12, self.usd.id))
        included, reason = self.env['biz.approval.engine']._step_included(
            {'tiers': {'enabled': True, 'fact': 'budget_cost'}}, {'min_amount': 250000}, ctx)
        self.assertTrue(included)
        self.assertIn(format_amount(self.env, 250000, self.vnd), reason)
        self.assertEqual(req.budget_status, 'over')
        self.assertEqual(req.budget_currency_id, self.vnd)
        self.assertEqual(req.budget_over_by, 50000)
        self.assertIn(req._money(50000, self.vnd), req.budget_note)
        self.assertIn('Worked out at the rate of', req.budget_note)
        preview = self.studio.budget_check({'department_id': self.dept.id, 'budget_cost': 12})
        self.assertEqual((preview['over_by'], preview['cost']), (50000, 300000))
        self.assertEqual(preview['currency']['id'], self.vnd.id)
        req.write({'budget_cost': 9})
        self.assertEqual(req.budget_status, 'within')
        req.write({'budget_confirmed': 8})
        req._refresh_budget()
        self.assertEqual((req.budget_status, req.budget_over_by, req.budget_currency_id),
                         ('over', 1, self.usd))
        self.assertIn('Worked out at the rate of', req.budget_note)

    def test_board_and_staff_email_use_the_saved_overrun_currency(self):
        self._base()
        self._budget()
        self._save((self.vnd, 25000))
        req = self._role(title='DEMO Two limits', budget_cost=12, budget_confirmed=10)
        row = self.leader._row(req.with_user(self.lead))
        self.assertEqual((row['budget_over_by'], row['budget_currency'], row['currency']),
                         (50000, 'VND', 'USD'))
        mail = self.env['pb.hiring'].sudo().with_company(self.co)
        key = 'mail_template_budget_flag'
        tokens = mail._pb_staff_values(req, key, 'en_US')
        body = mail._pb_render_staff(mail._pb_staff_row(key, self.co), tokens, 'en_US')['body']
        self.assertIn('Over by: ' + mail._pb_money(50000, self.vnd, 'en_US'), body)
        self.assertIn('Currency: VND', body)
        self.assertIn(self.dept.name, tokens['budget_basis'])
        self.assertNotIn('cannot be worked out', body)
        self.assertIn(mail._pb_money(12, self.usd, 'en_US'), body)

    def test_budget_sentence_follows_reader_and_respects_saved_answer(self):
        self._base()
        line = self._budget()
        self._save((self.vnd, 25000))
        req = self._role(title='DEMO Reader', budget_cost=12)
        saved = (req.budget_note, req.budget_checked_on, req.write_date)
        for lang, words in (('vi_VN', 'Tính theo tỷ giá ngày'), ('id_ID', 'Dihitung dengan kurs tanggal')):
            if not self.env['res.lang']._lang_get(lang):
                self.env['res.lang']._activate_lang(lang)
            reader = self.leader.with_context(lang=lang)
            role = reader.get_requisition(req.id)
            note = role['request']['figures']['note']
            self.assertIn(words, note)
            self.assertEqual(role['budget_note'], note)
            studio = self.studio.with_context(lang=lang)
            card = studio._request_card(req)
            self.assertEqual(card['rows'][-1][1], note)
        line.write({'forecast_cost': 500000})
        self.assertEqual(req._read_budget()[0], 'within')
        self.assertEqual(req.budget_status, 'over')
        self.assertEqual(req.budget_display_note, 'Over budget by ' + req._money(50000, self.vnd))
        self.assertEqual((req.budget_note, req.budget_checked_on, req.write_date), saved)

    def test_one_failed_role_does_not_undo_rates_or_other_refreshes(self):
        self._base()
        self._budget()
        good = self._role(title='DEMO Healthy', budget_cost=12)
        broken = self._role(title='DEMO Failed update', budget_cost=12)
        write = type(broken).write

        def fail_after_write(rec, vals):
            result = write(rec, vals)
            if rec == broken and 'budget_status' in vals:
                raise ValidationError('DEMO budget write failed')
            return result

        with patch.object(type(broken), 'write', fail_after_write):
            self._save((self.vnd, 25000))
        self.assertEqual(broken.budget_status, 'unknown')
        self.assertEqual((good.budget_status, good.budget_over_by), ('over', 50000))
        self.assertEqual(self.money.about(1, self.usd, self.vnd, self.co)['amount'], 25000)

    def test_about_and_setup_use_the_same_reader_date(self):
        self._base()
        self._save((self.idr, 16500))
        sheet = self.env['pb.hiring.rate.set'].sudo().search([('company_id', '=', self.co.id)], limit=1)
        for lang in ('en_US', 'vi_VN', 'id_ID'):
            if not self.env['res.lang']._lang_get(lang):
                self.env['res.lang']._activate_lang(lang)
            reader = self.leader.with_context(lang=lang)
            data = reader._money_setup()
            rates = self.studio.with_context(lang=lang)._preview_rates(self.co)
            date = rates[self.idr.id]['date_label']
            self.assertEqual(date, data['date_labels'][str(self.today)])
            saved_day = fields.Date.context_today(reader, timestamp=sheet.write_date)
            self.assertIn(self.money.with_context(lang=lang)._rate_date(saved_day), data['last'])
            about = self.money.with_context(lang=lang)._line(8, self.usd, self.idr, self.co)
            self.assertIn(date, about)
            sep = self.env['res.lang']._lang_get(lang).thousands_sep
            number = '132' + sep + '000'
            amount = (self.idr.symbol + number if self.idr.position == 'before'
                      else number + '\u00a0' + self.idr.symbol)
            self.assertIn(amount + ' (', about)

    def test_rate_and_currency_changes_refresh_active_budgets_quietly(self):
        self._budget()
        self._base()
        draft = self._role(title='DEMO Setup', budget_cost=12)
        opened = self._role(title='DEMO Open', budget_cost=12, budget_confirmed=13)
        opened._chain_state_write('open')
        opened._request_write('agreed')
        closed = self._role(title='DEMO Closed', budget_cost=12)
        closed._chain_state_write('closed')
        local = self._role(title='DEMO Local', currency_id=self.vnd.id, budget_cost=100)
        untouched = closed | local
        untouched.write({'budget_checked_on': False})

        def counts():
            self.env.flush_all()
            self.env.cr.precommit.run()  # include deferred tracking messages
            return {name: self.env[name].sudo().search_count([]) for name in
                    ('mail.mail', 'mail.activity', 'mail.message', 'mail.notification')}

        before = counts()
        self.assertEqual(draft.budget_status, 'unknown')
        self.assertEqual(opened.budget_currency_id, self.usd)
        self._save((self.vnd, 25000))
        for req in (draft, opened):
            self.assertEqual((req.budget_status, req.budget_over_by), ('over', 50000))
        undo = self._save((self.vnd, 20000))
        self.assertEqual(draft.budget_status, 'within')
        self.assertEqual(opened.budget_status, 'within')
        self._undo_rates(undo)
        self.assertEqual(opened.budget_status, 'over')
        undo = self._act('currency_set', currency_id=False)
        self.assertEqual(draft.budget_status, 'unknown')
        self.assertEqual(opened.budget_status, 'within')
        self._act('currency_set', currency_id=undo['before'])
        self.assertEqual(draft.budget_over_by, 50000)
        self.assertEqual(opened.budget_over_by, 50000)
        self.assertFalse(untouched.filtered('budget_checked_on'))
        self.assertEqual(counts(), before)

    def test_rates_typed_ahead_reach_saved_answers_on_their_day(self):
        self._budget()
        self._base()
        req = self._role(title='DEMO Ahead', budget_cost=12)
        self._save((self.vnd, 25000), day=self.today + timedelta(days=5))
        self.assertEqual(req.budget_status, 'unknown')
        Auto = self.env['pb.hiring.automation'].sudo()
        Auto._cron_daily()
        self.assertEqual(req.budget_status, 'unknown')
        # Their day came nine days ago and no run has happened since.
        for model in ('pb.hiring.rate', 'pb.hiring.rate.set'):
            self.env[model].sudo().search([
                ('company_id', '=', self.co.id)]).date_from = self.today - timedelta(days=9)
        req.budget_checked_on = fields.Datetime.now() - timedelta(days=12)
        Auto.run_now()      # the button runs the same steps as the nightly job
        self.assertEqual((req.budget_status, req.budget_over_by), ('over', 50000))
        checked = req.budget_checked_on = fields.Datetime.now() - timedelta(days=1)
        Auto._cron_daily()
        self.assertEqual(req.budget_checked_on, checked, 'a repeat run writes nothing')

    def test_saved_note_with_a_confirmed_figure_and_no_rate_is_one_answer(self):
        self._budget()
        self._base()
        req = self._role(title='DEMO Confirmed', budget_cost=12, budget_confirmed=13)
        self.assertEqual(req.budget_status, 'within')
        self.assertNotIn('nobody can say', req.budget_note)
        self.assertIn('within the confirmed', req.budget_note)

    def test_optional_rates_do_not_change_the_missing_chip(self):
        self._base()
        earlier = self.today - timedelta(days=1)
        self._save((self.vnd, 25000), (self.idr, 16500), day=earlier)
        self._save((self.vnd, 25500), (self.idr, ''))
        data = self.leader.get_setup()['money']
        self.assertEqual(data['chip'], 'Up to date')
        self.assertNotIn(self.idr.id, data['needed'])
        self.assertEqual(data['history'][str(earlier)][self.idr.id], 16500)
        self.assertFalse(data['history'][str(self.today)][self.idr.id])
        self._save((self.vnd, ''), (self.idr, 16500))
        self.assertEqual(self.leader.get_setup()['money']['chip'], 'Rates missing')

    def test_request_defaults_and_only_the_selected_pair(self):
        other = self.env['res.company'].create({
            'name': 'DEMO Second employer', 'pb_hiring_currency_id': self.usd.id})
        dept = self.env['hr.department'].sudo().create({
            'name': 'DEMO Other department', 'company_id': other.id})
        self.stranger.sudo().write({'company_ids': [(4, other.id)]})
        studio = self.studio.with_user(self.stranger).with_context(
            allowed_company_ids=[self.co.id, other.id])
        options = studio.blank()['options']
        self.assertEqual(options['money'], {
            self.co.id: {'base': self.vnd.id}, other.id: {'base': self.usd.id}})
        selected = next(d for d in options['departments'] if d['id'] == dept.id)
        self.assertEqual(options['money'][selected['company_id']]['base'], self.usd.id)
        self._base()
        self._save((self.vnd, 25000), (self.idr, 16500))
        vals = {'department_id': self.dept.id, 'currency_id': self.usd.id,
                'country_id': self.country.id, 'budget_cost': 100}
        preview = studio.budget_check(vals)
        self.assertEqual(set(preview['rates']), {self.usd.id, self.idr.id})
        self.assertNotIn('rates', studio.budget_check(dict(vals, country_id=False)))
        self.assertNotIn('rates', studio.budget_check(dict(vals, department_id=dept.id)))

    def test_request_check_over_by_uses_the_department_currency(self):
        self._base()
        self._budget()
        self._save((self.vnd, 25000))
        studio = self.studio.with_user(self.stranger).with_company(self.co)
        result = studio.request_check({
            'title': 'DEMO Request over budget', 'department_id': self.dept.id,
            'country_id': self.country.id, 'currency_id': self.usd.id, 'budget_cost': 12})
        warnings = [row['title'] for row in result['checks']['rows']
                    if row['kind'] == 'warn' and row['field'] == 'budget_cost']
        expected = self.env['pb.hiring.requisition']._money(50000, self.vnd)
        self.assertEqual(warnings, ['Over budget by ' + expected])

    def test_write_gates_bad_rates_and_company_boundary(self):
        for person in (self.recruiter, self.hr):
            for verb in ('currency_set', 'rates_save', 'currency_switch_on'):
                with self.assertRaises(AccessError):
                    self._facade(person).act(verb, {})
        self._base()
        self._save((self.vnd, 25000))
        for value in (0, -1, False, 'NaN', float('inf'), 'many', '1,2'):
            with self.assertRaisesRegex(UserError, 'VND'):
                self._save((self.vnd, value))
        with self.assertRaisesRegex(UserError, 'USD'):
            self._save((self.vnd, 10), day=self.today + timedelta(days=367))
        with self.assertRaisesRegex(UserError, 'USD'):
            self._save((self.usd, 1))
        self.assertEqual(self.money.about(1, self.usd, self.vnd, self.co)['amount'], 25000)
        other = self.env['res.company'].create({'name': 'DEMO Other company',
                                               'pb_hiring_currency_id': self.usd.id})
        vals = dict(company_id=other.id, base_currency_id=self.usd.id,
                    currency_id=self.idr.id, date_from=self.today, units=12000)
        foreign = self.rate.sudo().create(vals)
        self.assertFalse(self.money.about(1, self.usd, self.idr, self.co)['known'])
        own = self.rate.with_user(self.recruiter).with_company(self.co).search([])
        self.assertNotIn(foreign.id, own.ids)
        self.assertEqual(own.mapped('company_id'), self.co)
        with self.assertRaises(AccessError):
            own.write({'units': 1})
        with self.assertRaises(AccessError):
            self.rate.with_user(self.lead).create(dict(vals, company_id=self.co.id))
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.rate.sudo().create(dict(vals, company_id=self.co.id, units=-1))

    def test_activation_and_setup_status(self):
        self._base()
        self.env['pb.hiring.country.rule'].sudo().create({
            'company_id': self.co.id, 'country_id': self.country.id,
            'recruiter_id': self.recruiter.id})
        currency = self.env['res.currency'].with_context(active_test=False).search(
            [('active', '=', False)], limit=1)
        self.assertTrue(currency)
        for _n in range(2):
            self._act('currency_switch_on', currency_id=currency.id)
            self.assertTrue(currency.active)
        setup = self._facade(self.recruiter).get_setup()
        self.assertEqual([c['key'] for c in setup['cards'][:2]], ['countries', 'money'])
        self.assertFalse(setup['money']['can_edit'])
        self.assertIn(self.idr.id, setup['money']['needed'])
        self.assertEqual(setup['money']['chip'], 'Rates missing')
        self._save((self.vnd, 25000), (self.idr, 16500), day=self.today - timedelta(days=91))
        self.assertEqual(self.leader.get_setup()['money']['chip'], 'Check the rates')
        self._save((self.vnd, 25500), (self.idr, 16500))
        saved = self.leader.get_setup()['money']
        self.assertTrue(saved['can_edit'])
        self.assertEqual(saved['chip'], 'Up to date')
        self.assertIn(self.lead.name, saved['last'])


@tagged('post_install', '-at_install', 'rizecall_p1')
class TestPublicCurrency(HttpCase, P3Case):

    def test_manager_page_uses_role_default_and_preserves_it(self):
        usd = self.env.ref('base.USD')
        usd.active = True
        self.co.currency_id = self.env.ref('base.VND')
        self._facade(self.lead).act('currency_set', {'currency_id': usd.id})
        req = self._role(title='DEMO Request page')
        req._ask(self.manager)
        self._facade(self.lead).act('currency_set', {'currency_id': False})
        self.env.flush_all()
        page = self.url_open('/hiring/r/%s' % req.sudo().request_token)
        self.assertEqual(page.status_code, 200)
        selected = html.fromstring(page.content).xpath(
            '//select[@name="currency_id"]/option[@selected]/@value')
        self.assertEqual(selected, [str(usd.id)])
        self.assertNotIn('rate of ', page.text)


@tagged('post_install', '-at_install', 'rizecall_p1')
class TestPrivateAmounts(PrivacyCase):

    def test_only_shared_or_visible_money_gets_a_conversion(self):
        usd, vnd = self.env.ref('base.USD'), self.env.ref('base.VND')
        self.company.sudo().pb_hiring_currency_id = usd
        self.req.sudo().write({'country_id': self.env.ref('base.vn').id,
                               'reporting_manager_id': self.panel_one.id,
                               'currency_id': usd.id, 'budget_cost': 1200})
        self.facade.with_user(self.lead).act('rates_save', {
            'date_from': str(fields.Date.context_today(self.req)),
            'rates': [{'currency_id': vnd.id, 'units': 25000}]})
        self.app.sudo().write({'salary_expected': 25000000})
        offer = self.offer()
        self.assertEqual(offer.currency_id, vnd)
        role = self.facade.get_requisition(self.req.id)
        self.assertIn('expected_about', role['request']['figures'])
        locked = self.facade.with_user(self.panel_user).get_requisition(self.req.id)
        self.assertTrue(locked['request']['figures_locked'])
        self.assertIsNone(locked['request']['figures'])
        self.assertFalse(any('about' in key for key in locked))
        reader = self.facade.with_user(self.lm)
        self.assertIsNone(reader.get_candidate(self.app.id)['money'])
        self.assertIn('about', self.facade.get_candidate(self.app.id)['money'])
        self.share(['expected_pay'])
        self.assertIn('about', reader.get_candidate(self.app.id)['money'])
        hidden = reader.get_requisition(self.req.id)['offers'][0]
        self.assertTrue(hidden['money_locked'])
        self.assertFalse(any('about' in key for key in hidden))
        for key in ('monthly_total_about', 'annual_total_about'):
            self.assertIn(key, self.facade._offer_row(offer, full=True))
            self.assertNotIn(key, offer.page_facts())


@tagged('post_install', '-at_install', 'rizecall_p1')
class TestMoneyStrings(TransactionCase):

    def test_catalogues_and_white_label(self):
        sources = {
            'models/hiring_money.py': _py_strings((ROOT / 'models/hiring_money.py').read_text()),
            'models/requisition.py': {'Worked out at the rate of %s.',
                                      'Type a rate in Hiring set-up to compare them.',
                                      'This request is priced in %(asked)s and the budget for %(dept)s '
                                      'is kept in %(held)s.',
                                      'Over budget by %s', 'This fits within the budget.',
                                      'We could not check this against the budget.'},
            'static/src/xml/hiring_money.xml': _xml_texts(
                (ROOT / 'static/src/xml/hiring_money.xml').read_text()),
            'static/src/js/role_studio_steps.js': {'About %(amount)s (rate of %(date)s)'},
        }
        for lang in ('vi_VN', 'id_ID'):
            po = polib.pofile(str(ROOT / 'i18n' / (lang + '.po')))
            model_labels = {
                'Hiring currency': ['res_company__pb_hiring_currency_id',
                                    'pb_hiring_rate__base_currency_id',
                                    'pb_hiring_rate_set__base_currency_id'],
                'Company': ['pb_hiring_rate__company_id', 'pb_hiring_rate_set__company_id'],
                'Rates from': ['pb_hiring_rate__date_from', 'pb_hiring_rate_set__date_from'],
                'Currency': ['pb_hiring_rate__currency_id'],
                'Units': ['pb_hiring_rate__units'],
                'What the budget says': ['pb_hiring_requisition__budget_display_note'],
                'Currencies without a rate': ['pb_hiring_rate_set__blank_ids'],
            }
            for label, names in model_labels.items():
                entry = po.find(label)
                self.assertTrue(entry and entry.msgstr, (lang, label))
                self.assertIn('module: pb_hiring', entry.comment)
                for name in names:
                    ref = 'model:ir.model.fields,field_description:pb_hiring.field_' + name
                    self.assertIn(ref, [source for source, _line in entry.occurrences])
            for path, messages in sources.items():
                marker = 'odoo-javascript' if path.startswith('static/') else 'odoo-python'
                for msg in messages:
                    entry = po.find(msg)
                    self.assertTrue(entry and entry.msgstr, (lang, msg))
                    self.assertNotRegex(msg + entry.msgstr, re.compile(r'\bodoo\b', re.I))
                    self.assertIn('module: pb_hiring', entry.comment)
                    self.assertIn(marker, entry.comment)
                    self.assertIn(('code:addons/pb_hiring/' + path, '0'), entry.occurrences)
