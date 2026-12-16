"""RIZECALL P2. The handling team, work countries and employer are distinct."""
import io
import json
from datetime import timedelta
from html import unescape
from types import SimpleNamespace
from unittest.mock import patch

import polib
from lxml import etree, html
from psycopg2.errors import LockNotAvailable
from werkzeug.datastructures import FileStorage, MultiDict

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import HttpCase, TransactionCase, tagged

from ..controllers import application, request_pages
from .test_privacy_p4 import PrivacyCase
from .test_requests_p3 import P3Case
from .test_role_studio_static import ROOT, VENDOR, _py_strings


@tagged('post_install', '-at_install', 'rizecall_p2')
class TestWorkCountries(P3Case):

    def setUp(self):
        super().setUp()
        self.studio = self.env['pb.hiring.role.studio'].with_user(self.recruiter).with_company(self.co)
        self.countries = self.env['res.country'].browse([
            self.env.ref('base.' + code).id for code in ('in', 'vn', 'sg', 'au', 'nz', 'us')])
        self.role = self._role(title='DEMO Work countries', recruiter_id=self.recruiter.id)

    def test_one_and_studio_round_trip(self):
        self.assertEqual(self.studio.blank()['role']['pb_reach'], 'one')
        role = self.studio.load(self.role.id)['role']
        self.assertEqual((role['pb_reach'], role['pb_reach_country_ids']), ('one', []))
        self.assertEqual(self.role._pb_where_words(), self.country.name)
        self.role.location = 'DEMO Office'
        self.assertEqual(self.role._pb_where_words(with_location=True), 'DEMO Office')
        values = dict(pb_reach='several', pb_reach_country_ids=self.countries[:2].ids)
        saved = self.studio.save(self.role.id, values)
        self.assertTrue(saved['ok'], saved)
        self.assertEqual(saved['role']['country_id'], self.country.id)
        self.assertCountEqual(saved['role']['pb_reach_country_ids'], self.countries[:2].ids)
        self.assertIn('DEMO Office', self.role._pb_where_words(with_location=True))
        self.assertTrue(self.studio.save(self.role.id, values)['ok'])
        for reach in ('anywhere', 'one'):
            self.role.write(self.role._pb_reach_values('several', self.countries.ids))
            self.role.write({'pb_reach': reach})
            self.assertFalse(self.role.pb_reach_country_ids)

    def test_refuse_incomplete_invalid_and_foreign(self):
        for ids in ([], [self.country.id], [self.country.id] * 2, [[6, 0, self.countries.ids]],
                    [self.country.id, 999999999]):
            result = self.studio.save(self.role.id, dict(pb_reach='several', pb_reach_country_ids=ids))
            self.assertFalse(result['ok'], result)
            self.assertEqual(result['field'], 'pb_reach_country_ids')
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.role.write({'pb_reach': 'several'})
        other = self.env['pb.hiring.requisition'].sudo().create({
            'title': 'DEMO Other company', 'company_id': self.env.company.id,
            'department_id': self.env['hr.department'].create({'name': 'DEMO Other team'}).id})
        with self.assertRaises(AccessError):
            self.studio.save(other.id, {'pb_reach': 'anywhere'})

    def test_reader_language(self):
        for lang, either, more, anywhere in (
                ('en_US', ' or ', ' and 3 more', 'Anywhere in the world'),
                ('vi_VN', ' hoặc ', ' và 3 quốc gia khác', 'Bất cứ đâu trên thế giới'),
                ('id_ID', ' atau ', ' dan 3 negara lainnya', 'Di mana saja di dunia')):
            if not self.env['res.lang']._lang_get(lang):
                self.env['res.lang']._activate_lang(lang)
            role = self.role.with_context(lang=lang)
            for n in (2, 4, 6):
                role.write(role._pb_reach_values('several', self.countries[:n].ids))
                names = sorted(role.pb_reach_country_ids.mapped('name'), key=role._pb_country_order)
                expected = ', '.join(names[:3]) + more if n == 6 else ', '.join(names[:-1]) + either + names[-1]
                self.assertEqual(role._pb_where_words(), expected)
            role.pb_reach = 'anywhere'
            self.assertEqual(role._pb_where_words(), anywhere)

    def test_alphabetical_order_is_independent_of_picks_and_usual_countries(self):
        countries = self.countries[:4]
        self.role.write(self.role._pb_reach_values('several', countries.ids[::-1]))
        names = sorted(countries.with_context(lang='en_US').mapped('name'))
        self.assertEqual(self.role.with_context(lang='en_US')._pb_where_words(),
                         ', '.join(names[:-1]) + ' or ' + names[-1])
        for lang, sample in [('vi_VN', ['Áo', 'Ấn Độ', 'Brazil', 'Đức', 'Hoa Kỳ', 'Việt Nam']),
                             ('id_ID', ['Amerika Serikat', 'Australia', 'India', 'Vietnam'])]:
            if not self.env['res.lang']._lang_get(lang):
                self.env['res.lang']._activate_lang(lang)
            role = self.role.with_context(lang=lang)
            rows = [{'name': name} for name in reversed(sample)]
            role._pb_rank_countries(rows)
            self.assertEqual([r['name'] for r in rows], sample)
            options = self.studio.with_context(lang=lang).load(role.id)['options']['countries']
            picked = sorted((c for c in options if c['id'] in countries.ids), key=lambda c: c['rank'])
            self.assertEqual([c['name'] for c in picked], sorted(
                role.pb_reach_country_ids.mapped('name'), key=role._pb_country_order))

    def test_lock_wait_is_bounded_and_timeout_is_friendly(self):
        with patch.object(type(self.role), 'try_lock_for_update', return_value=self.role.browse()):
            refused = self.studio.save(self.role.id, {'country_id': self.countries[0].id})
            self.assertFalse(refused['ok'])
            self.assertIn('Someone else is updating', refused['message'])
        self.role.pb_reach = 'anywhere'
        cr = self.env.cr
        execute = type(cr).execute
        cr.execute('SHOW lock_timeout')
        original = cr.fetchone()
        seen = []

        def busy(cursor, query, *args, **kwargs):
            if isinstance(query, str) and 'FOR NO KEY UPDATE' in query:
                execute(cursor, 'SHOW lock_timeout')
                seen.append(cursor.fetchone()[0])
                raise LockNotAvailable('DEMO technical error')
            return execute(cursor, query, *args, **kwargs)

        with patch.object(type(cr), 'execute', busy):
            with self.assertRaisesRegex(UserError, 'Someone else is updating'):
                self.role.write({'pb_reach': 'one'})
            saved = self.studio.save(self.role.id, {'pb_reach': 'one'})
            self.assertFalse(saved['ok'])
            self.assertIn('Someone else is updating', saved['message'])
        self.assertEqual(seen, ['2s', '2s'])
        cr.execute('SHOW lock_timeout')
        self.assertEqual(cr.fetchone(), original)
        self.assertEqual(self.role.pb_reach, 'anywhere')

    def test_public_labels_use_the_reader_language(self):
        for lang in ('vi_VN', 'id_ID'):
            if not self.env['res.lang']._lang_get(lang):
                self.env['res.lang']._activate_lang(lang)
            role = self.role.with_context(lang=lang)
            with patch.object(request_pages, 'request', SimpleNamespace(env=role.env)):
                opts = request_pages.PbHiringRequestPages()._options(role)
            po = polib.pofile(str(ROOT / 'i18n' / (lang + '.po')))
            for key, english in [('question', 'Where can this person work?'),
                                 ('minimum', 'Choose at least two countries.'),
                                 ('team_question', "Which country's team handles this role?"),
                                 ('team_help', 'This decides the recruiter, the talent lead and the sign-off.'),
                                 ('team', 'Team handling the role'), ('work_countries', 'Countries where they can work')]:
                self.assertEqual(opts[key], po.find(english).msgstr)
            self.assertEqual([name for key, name in opts['reach']], [
                po.find(word).msgstr for word in ('One country', 'Several countries', 'Anywhere')])

    def test_places(self):
        channel = self.env['pb.hiring.channel'].sudo().create({
            'name': 'DEMO Place', 'key': 'demo_place', 'company_id': self.co.id,
            'utm_source_id': self.env['utm.source'].sudo().create({'name': 'DEMO Place'}).id, 'active': True, 'every_country': False,
            'country_ids': [(6, 0, self.countries[:1].ids)]})
        self.assertFalse(channel._applies_to(self.role))
        self.role.write(self.role._pb_reach_values('several', self.countries[:2].ids))
        self.assertTrue(channel._applies_to(self.role))
        channel.country_ids = self.country
        self.assertTrue(channel._applies_to(self.role))
        channel.country_ids = self.countries[-1]
        self.assertFalse(channel._applies_to(self.role))
        self.role.pb_reach = 'anywhere'
        self.assertTrue(channel._applies_to(self.role))
        channel.active = False
        self.assertFalse(channel._applies_to(self.role))
        channel.active = True
        channel.company_id = self.env.company
        self.assertFalse(channel._applies_to(self.role))

    def test_team_head_request(self):
        self.env['pb.hiring.country.rule'].create(dict(
            company_id=self.co.id, country_id=self.country.id, recruiter_id=self.recruiter.id,
            ta_lead_id=self.lead.id))
        studio = self.studio.with_user(self.stranger)
        self.assertEqual(studio.blank()['role']['pb_reach'], 'one')
        vals = dict(title='DEMO Request', department_id=self.dept.id, country_id=self.country.id,
                    pb_reach='several', pb_reach_country_ids=self.countries[:2].ids,
                    reporting_manager_id=self.manager.id, pb_role_level='DEMO Senior',
                    requirements='DEMO Lead the team', budget_cost=200, headcount=1,
                    currency_id=self.co.currency_id.id, role_type='new_role',
                    pb_target_close_date=str(fields.Date.today() + timedelta(days=30)),
                    interviews=[dict(employee_id=self.manager.id, focus='DEMO Skills')])
        self.assertFalse(studio.request_check(dict(vals, pb_reach_country_ids=[]), 'role')['ok'])
        self.assertTrue(studio.request_check(vals, 'role')['ok'])
        sent = studio.send_request(vals)
        self.assertTrue(sent['ok'], sent)
        role = self.role.browse(sent['id'])
        self.assertEqual(role.pb_reach, 'several')
        self.assertCountEqual(role.pb_reach_country_ids.ids, self.countries[:2].ids)
        self.assertEqual(role.country_id, self.country)


@tagged('post_install', '-at_install', 'rizecall_p2')
class TestReachPage(HttpCase, P3Case):

    def test_public_request_autosave_and_reopen(self):
        role = self._role(title='DEMO Request page')
        role._ask(self.manager)
        self.env.flush_all()
        path = '/hiring/r/%s' % role.request_token
        ids = [self.country.id, self.env.ref('base.vn').id]
        for picks, status in ((ids[:1], 400), (ids, 200)):
            res = self.url_open(path + '/save', headers={'Content-Type': 'application/json'},
                                data=json.dumps(dict(pb_reach='several', pb_reach_country_ids=picks)))
            self.assertEqual(res.status_code, status)
        page = html.fromstring(self.url_open(path).content)
        self.assertEqual(page.xpath('//input[@name="pb_reach" and @checked]/@value'), ['several'])
        self.assertCountEqual(page.xpath('//select[@name="pb_reach_country_ids"]/option[@selected]/@value'),
                              list(map(str, ids)))
        # Without JavaScript, both countries must survive a normal form POST.
        more = [self.country.id, self.env.ref('base.in').id]
        self.url_open(path + '/send', data={'pb_reach': 'several', 'pb_reach_country_ids': more})
        role.invalidate_recordset()
        self.assertCountEqual(role.pb_reach_country_ids.ids, more)


@tagged('post_install', '-at_install', 'rizecall_p2')
class TestReachCandidate(PrivacyCase):

    def setUp(self):
        super().setUp()
        self.vn, self.india = self.env.ref('base.vn'), self.env.ref('base.in')
        self.usd = self.env.ref('base.USD')
        self.company.pb_hiring_currency_id = self.usd
        self.req.write({'country_id': self.india.id})
        self.app.write({'pb_country_id': self.vn.id})
        self.req.selected_applicant_id = self.app
        self.rules = self.env['pb.hiring.country.rule'].sudo().with_context(active_test=False)
        self.rules.search([('company_id', '=', self.company.id), ('country_id', '=', self.vn.id)]).write(
            {'active': False})

    def _activate_line(self):
        rule = self.rules.search([('company_id', '=', self.company.id), ('country_id', '=', self.vn.id)])
        values = dict(recruiter_id=self.recruiter.id, signer_id=self.lead.id, active=True)
        if rule:
            rule.write(values)
        else:
            self.rules.create(dict(values, company_id=self.company.id, country_id=self.vn.id))

    def _draft(self):
        return self.env['pb.hiring.offer'].draft_for(self.req.id)

    def test_one_candidate_and_offer(self):
        self.assertEqual(application.HiringApplications()._pb_role_country(self.req.job_id, self.req), self.india)
        self.assertEqual(self.req._pb_application_currency(), self.india.currency_id)
        offer = self._draft()
        self.assertEqual(offer.pb_hire_country_id, self.india)
        self.assertEqual(offer._pb_hire_country(), self.india)
        self.assertEqual(offer.currency_id, self.india.currency_id)
        self.assertNotIn('hire_countries', self.facade._offer_row(offer, full=True))

    def test_single_country_edit_keeps_draft_submitted_and_signed_offers(self):
        offer = self._draft()
        offer.write(dict(pb_company_signer_id=self.lead.id, rendered_html='<p>DEMO Letter</p>',
                         pb_cost_result='<p>DEMO Cost</p>', pb_envelope_id='DEMO Envelope', pb_sign_status='draft'))
        keep = ('currency_id', 'letter_template_id', 'pb_company_signer_id', 'rendered_html',
                'pb_cost_result', 'pb_envelope_id', 'pb_sign_status')
        saved = {key: offer[key] for key in keep}
        with patch.object(type(self.req), '_pb_lock_reach', side_effect=AssertionError('unexpected role lock')):
            offer._pb_check_send_country()
            for state, country in [('draft', self.vn), ('submitted', self.india),
                                   ('sent', self.vn), ('signed', self.env.ref('base.id'))]:
                offer.sudo().write({'state': state})
                self.req.write({'country_id': country.id})
                self.assertEqual(offer.pb_hire_country_id, country)
                self.assertEqual(offer._doc_set()['code'], country.code)
                self.assertEqual({key: offer[key] for key in keep}, saved, state)

    def test_one_without_country_keeps_role_currency_and_empty_local_fields(self):
        self.company.country_id = self.vn
        self.req.write({'country_id': False, 'currency_id': self.india.currency_id.id})
        offer = self._draft()
        self.assertFalse(offer.pb_role_country_id)
        self.assertFalse(offer.pb_local_currency_id)
        self.assertEqual(offer.currency_id, self.india.currency_id)
        self.assertIn(self.india.currency_id, offer.salary_currency_ids)
        offices = self.env['hr.work.location'].search([('company_id', '=', self.company.id)])
        if self.vn not in offices.address_id.country_id:
            self.assertNotIn(self.vn.currency_id, offer.salary_currency_ids)
        self.assertEqual(offer._pb_hire_country(), self.vn)

    def test_wider_sends_and_signoff_check_the_employer(self):
        self._activate_line()
        self.req.pb_reach = 'anywhere'
        offer = self._draft()
        with patch.object(type(self.req), '_pb_lock_reach', side_effect=UserError('DEMO busy')) as lock:
            for send in (offer.action_send_to_candidate, offer.action_send_esign):
                with self.assertRaisesRegex(UserError, 'DEMO busy'):
                    send()
            self.assertEqual(lock.call_count, 2)
        offer.sudo().write({'state': 'submitted'})
        with self.assertRaisesRegex(ValidationError, 'sent for sign-off'), self.env.cr.savepoint():
            self.req.pb_reach = 'one'

    def test_legacy_expected_pay_keeps_the_original_currency(self):
        self.app.write({'salary_expected': 3000, 'pb_form_answers': {}})
        for reach in ('one', 'several', 'anywhere'):
            self.req.write(self.req._pb_reach_values(reach, [self.india.id, self.vn.id]))
            pay = self.facade.get_candidate(self.app.id)['money']
            self.assertEqual((pay['expected'], pay['currency']), (3000, self.india.currency_id.name))
        self.app.pb_form_answers = {'expected_pay': {'amount': 3000, 'currency': self.usd.name}}
        self.assertEqual(self.facade._pb_expected_currency(self.app), self.usd.name)

    def test_offer_countries_prioritize_suggestions_without_restricting_choices(self):
        self._activate_line()
        self.req.write(self.req._pb_reach_values('several', [self.vn.id, self.india.id]))
        offer = self._draft()
        countries = self.env['res.country'].search([])
        for reach in ('several', 'anywhere'):
            if reach == 'anywhere':
                self.req.pb_reach = reach
            preferred = (self.req.pb_reach_country_ids if reach == 'several' else self.rules.search([
                ('company_id', '=', self.company.id), ('active', '=', True)]).country_id)
            options = self.facade._offer_row(offer, full=True)['hire_countries']
            self.assertEqual(options, offer.pb_hire_country_options)
            self.assertCountEqual([c['id'] for c in options[:len(preferred)]], preferred.ids)
            self.assertCountEqual([c['id'] for c in options], countries.ids)

    def test_application_outside_countries_and_privacy(self):
        Form = self.env['pb.hiring.form']
        Form._ensure_templates()
        form = Form.search([('company_id', '=', self.company.id), ('is_template', '=', True),
                            ('template_key', '=', 'standard')], limit=1)
        page = application.HiringApplications()
        for reach in ('anywhere', 'several'):
            self.req.write(self.req._pb_reach_values(reach, [self.india.id, self.env.ref('base.sg').id]))
            default = page._pb_role_country(self.req.job_id, self.req)
            self.assertFalse(default)
            currency = self.req._pb_application_currency()
            self.assertEqual(currency, self.usd)
            with patch.object(application, 'request', SimpleNamespace(env=self.env)):
                rows = page._pb_fields(form, {}, {}, False, {}, currency.name, default)
            by_key = {row['key']: row for row in rows}
            self.assertFalse(by_key['country']['value'])
            self.assertEqual(by_key['expected_pay']['currency'], self.usd.name)
            self.assertNotIn('reach_note', str(rows))
            self.assertNotIn('rate of ', str(rows))
        post = MultiDict(dict(name='DEMO Outside', country=str(self.vn.id), city='DEMO City',
                              email='demo.outside@example.com', phone='+84 912 345 678',
                              expected_pay='3400', relocation='0', consent='1'))
        files = MultiDict({'cv': FileStorage(io.BytesIO(b'%PDF-1.4\n% DEMO CV\n'), filename='DEMO.pdf')})
        clean, answers, uploads, errors = form._pb_check(post, files, {'currency': currency.name})
        self.assertFalse(errors, errors)
        self.assertEqual(answers['expected_pay'], {'amount': 3400, 'currency': self.usd.name})
        app = form._pb_make_applicant(self.req.job_id, self.req, clean, answers, uploads, 'en_US')
        self.assertEqual(app.pb_country_id, self.vn)
        note = "Lives outside this role's countries"
        self.assertEqual(self.facade.get_candidate(app.id)['reach_note'], note)
        cards = {c['id']: c for c in self.facade._candidates(self.req)}
        self.assertEqual(cards[app.id]['reach_note'], note)
        self.share(['profile'], apps=app)
        reader = self.facade.with_user(self.lm)
        self.assertNotIn('reach_note', reader.get_candidate(app.id))
        self.assertTrue(all('reach_note' not in card for card in reader._candidates(self.req)))
        self.req.pb_reach = 'anywhere'
        self.assertFalse(self.facade.get_candidate(app.id).get('reach_note'))

    def test_missing_country_blocks_both_sends_and_country_change_keeps_pay(self):
        self.req.pb_reach = 'anywhere'
        offer = self._draft()
        self.assertFalse(offer.pb_hire_country_id)
        self.assertEqual(offer._pb_hire_country(), self.india)
        for send in (offer.action_send_to_candidate, offer.action_send_esign, offer.action_prepare_esign):
            with self.assertRaisesRegex(UserError, 'country that employs'):
                send()
        self._activate_line()
        self.facade.act('offer_set', {'offer_id': offer.id, 'pb_hire_country_id': self.vn.id})
        self.assertEqual(offer.currency_id, self.vn.currency_id)
        self.assertEqual(offer.pb_company_signer_id, self.lead)
        self.assertIn(self.usd, offer.salary_currency_ids)
        offer.action_add_line(dict(name='DEMO Basic', amount=12345678, period='monthly', kind='earning'))
        offer.write({'rendered_html': '<p>DEMO old letter</p>'})
        offer.pb_hire_country_id = self.india
        self.assertEqual(offer.currency_id, self.vn.currency_id)
        self.assertEqual(offer.line_ids.amount, 12345678)
        self.assertFalse(offer.rendered_html)
        offer.currency_id = self.usd
        self.assertEqual(offer.line_ids.amount, 12345678)

    def test_employer_decides_signer_letter_cost_and_joining(self):
        self._activate_line()
        self.req.write(self.req._pb_reach_values('several', [self.vn.id, self.india.id]))
        offer = self._draft()
        self.assertEqual(offer.pb_hire_country_id, self.vn)
        self.assertEqual(offer.pb_company_signer_id, self.lead)
        self.assertEqual(offer.currency_id, self.vn.currency_id)
        self.assertEqual(offer.pb_local_currency_id, self.vn.currency_id)
        self.assertEqual(offer.pb_role_country_id, self.vn)
        self.assertEqual(offer._doc_set()['code'], self.vn.code)
        self.assertEqual(offer.letter_template_id, offer._pick_template(self.req, self.vn))
        if hasattr(offer, '_pbds_offer_country'):
            self.assertEqual(offer._pbds_offer_country(), self.vn)
        config = self.env['hr.formula.config'].create(dict(
            name='DEMO Employer costs', code='DEMO_REACH', country_code='VN', company_id=self.company.id))
        gross, extra = self.env['hr.formula.rule'].create([
            dict(config_id=config.id, name='DEMO Monthly', code='DEMOGROSS', column_type='input', sequence=1),
            dict(config_id=config.id, name='DEMO Contribution', code='DEMOEXTRA', column_type='formula',
                 sequence=2, excel_formula='=A1*0.1')])
        profile = self.env['pb.hiring.cost.profile'].create(dict(
            name='DEMO Vietnam', company_id=self.company.id, config_id=config.id, country_id=self.vn.id,
            gross_input_id=gross.id, employer_rule_ids=[(6, 0, extra.ids)], effective_from=fields.Date.today()))
        offer.action_country_offer_setup()
        self.assertEqual(offer.pb_cost_profile_id, profile)
        offer.action_add_line(dict(name='DEMO Monthly', amount=10000000))
        offer.action_calculate_employer_cost()
        self.assertIn(offer._money(11000000), unescape(str(offer.pb_cost_result)))
        with patch.object(type(self.env['pb.hiring.money']), 'about', side_effect=AssertionError):
            self.assertNotIn('reach_note', offer.page_facts())
            self.assertNotIn('rate of ', str(offer.page_facts()))
            self.assertNotIn('about', str(offer._placeholder_values()).lower())
        offer.sudo().write({'state': 'signed'})
        if 'pb.joining' in self.env:
            joining = self.env['pb.joining'].sudo()
            with patch.object(type(joining), '_send_link', return_value=True):
                self.assertEqual(joining._open_for_offer(offer).payroll_country, self.vn.code)
        if 'pb.new.hire' in self.env:
            draft = self.env['pb.new.hire'].offer_draft(offer.id)
            self.assertEqual(draft['draft']['payroll_country'], self.vn.code)
        if 'pb.pay.package' in self.env:
            self.assertEqual(self.env['pb.pay.package']._offer_country(offer), self.vn.code)

    def test_switch_to_one_refreshes_draft_defaults(self):
        self._activate_line()
        self.req.pb_reach = 'anywhere'
        offer = self._draft()
        self.assertEqual(offer.pb_hire_country_id, self.vn)
        offer.rendered_html = '<p>DEMO Old letter</p>'
        self.req.pb_reach = 'one'
        self.assertEqual(offer.pb_hire_country_id, self.india)
        self.assertEqual(offer.currency_id, self.india.currency_id)
        self.assertFalse(offer.rendered_html)
        self.assertEqual(offer.pb_company_signer_id, self.req._pb_country_signer())

    def test_live_role_cannot_exclude_sent_offer(self):
        self._activate_line()
        self.req.pb_reach = 'anywhere'
        offer = self._draft()
        offer.sudo().write({'state': 'sent'})
        studio = self.env['pb.hiring.role.studio'].with_user(self.recruiter)
        for state, reach, ids in [
                (state, reach, ids) for state in ('sent', 'joined')
                for reach, ids in [('one', []), ('several', [self.india.id, self.env.ref('base.sg').id])]]:
            offer.sudo().write({'state': state})
            res = studio.save(self.req.id, dict(pb_reach=reach, pb_reach_country_ids=ids))
            self.assertFalse(res['ok'], res)
            self.assertEqual(res['field'], 'pb_reach')
            self.assertEqual(self.req.pb_reach, 'anywhere')
        self.assertTrue(studio.save(self.req.id, dict(pb_reach='several',
                        pb_reach_country_ids=[self.vn.id, self.india.id]))['ok'])


@tagged('post_install', '-at_install', 'rizecall_p2')
class TestReachTranslations(TransactionCase):

    def test_words_and_sources(self):
        sources = {
            'models/role_reach.py': _py_strings((ROOT / 'models/role_reach.py').read_text()),
            'controllers/request_pages.py': {'Country', 'Choose…', 'One country', 'Several countries', 'Anywhere',
                                             'Where can this person work?', 'Countries where they can work',
                                             'Choose at least two countries.', "Which country's team handles this role?",
                                             'This decides the recruiter, the talent lead and the sign-off.',
                                             'Team handling the role'},
            'models/forms_p2.py': {"Lives outside this role's countries"},
            'models/offer.py': {'Employing countries', 'Choose the country that employs them before sending the offer.'},
            'models/countries_f2.py': {'You can only choose a country on a draft offer for several countries or anywhere.',
                                       'Choose countries from the list.'},
            'static/src/xml/hiring_board.xml': {'Country that employs them', 'Salary currency'},
            'static/src/xml/role_studio.xml': {'Countries where they can work', 'Where can this person work?', 'Choose at least two countries.',
                                              "Which country's team handles this role?",
                                              'This decides the recruiter, the talent lead and the sign-off.'},
            'static/src/js/role_studio_steps.js': {'One country', 'Several countries', 'Anywhere',
                                                  'Anywhere in the world', 'Team handling the role',
                                                  '%(places)s or %(last)s', '%(places)s and %(count)s more'},
        }
        for lang in ('vi_VN', 'id_ID'):
            po = polib.pofile(str(ROOT / 'i18n' / (lang + '.po')))
            for suffix in ('data', 'requests', 'p7'):
                xml = etree.parse(str(ROOT / 'data' / ('mail_template_%s.xml' % suffix)))
                body, = xml.xpath('//field[@name="body_html"][.//t[contains(@t-out, "_pb_where_words")]]')
                english = ''.join(etree.tostring(child, encoding='unicode') for child in body)
                entry = po.find(english)
                self.assertTrue(entry and 'object._pb_where_words(' in entry.msgstr)
                self.assertNotRegex(entry.msgstr, VENDOR)
            for source, words in sources.items():
                for word in words:
                    entry = po.find(word)
                    self.assertTrue(entry and entry.msgstr, (lang, word))
                    self.assertNotRegex(word + ' ' + entry.msgstr, VENDOR)
                    self.assertIn('module: pb_hiring', entry.comment)
                    self.assertIn('odoo-python' if source.endswith('.py') else 'odoo-javascript', entry.comment)
                    self.assertIn(('code:addons/pb_hiring/' + source, '0'), entry.occurrences)
            for key, label in [('one', 'One country'), ('several', 'Several countries'), ('anywhere', 'Anywhere')]:
                self.assertTrue(any(path.endswith('selection__pb_hiring_requisition__pb_reach__' + key)
                                    for path, _line in po.find(label).occurrences))
