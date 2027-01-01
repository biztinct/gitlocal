"""Exercise the same confirmation, comparison and undo as the settings review."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from .test_time_packs import TimePackCase
from ..question_wording import stock_wording


@tagged('post_install', '-at_install')
class TestCompanyPacks(TransactionCase):
    pack = TimePackCase.pack
    change = TimePackCase.change
    confirm = TimePackCase.confirm

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.company, cls.other = cls.env['res.company'].create([
            dict(name='Example workshop'), dict(name='Example office')])
        for company in (cls.company, cls.other):
            company.resource_calendar_id = cls.env['resource.calendar'].create(dict(
                name='Example week', company_id=company.id, tz='UTC'))
        admin = cls.staff('Setup administrator', 'company-admin', ['base.group_system', 'hr.group_hr_manager'], both=True)
        cls.service = cls.env['pb.cs.plan'].with_user(admin).with_context(
            allowed_company_ids=[cls.company.id, cls.other.id], lang='en_US', tz='UTC')
        cls.plan = cls.service._admin_plan()
        cls.plan.area_ids.write({'enabled': True})

    @classmethod
    def staff(cls, name, login, groups=(), both=False):
        companies = cls.company | cls.other if both else cls.company
        account = cls.env['res.users'].with_context(no_reset_password=True).create(dict(
            name=name, login=login + '@example.invalid', company_id=cls.company.id,
            company_ids=[Command.set(companies.ids)], group_ids=[Command.set(cls.env.ref('base.group_user').ids)]))
        account.write(dict(tz='UTC', group_ids=[Command.link(cls.env.ref(g).id) for g in groups]))
        return account

    def row(self, answer, service=None):
        review = (self.service if service is None else service).review_settings()
        return next(r for r in review['rows'] if r['id'] == answer.id)

    def other_values(self):
        names = ('name', 'vat', 'company_registry', 'street', 'street2', 'city', 'zip', 'country_id',
                 'state_id', 'phone', 'email', 'website', 'logo', 'pb_joining_day_place', 'pb_joining_day_bring')
        return self.other.with_context(bin_size=False).read([k for k in names if k in self.other._fields])[0]

    def round_trip(self, pack, raw, ticks=(), repeat=True):
        value = pack.review_payload(self.company, raw)
        before = pack.current(self.company, value)
        hidden = pack.hidden(self.company, value)
        mail = self.env['mail.mail'].sudo().search([]).ids
        other = self.other_values()
        answer = self.confirm(pack, raw)
        self.assertEqual(pack.current(self.company, value), before)
        row = self.row(answer)
        self.assertFalse(row['blocked'], row)
        self.assertEqual([w['code'] for w in row['confirmations']], list(ticks))
        if ticks:
            result = self.service.change_review(self.service.review_settings()['token'], 'update', value=[answer.id])
            self.assertEqual(result['batch_summary'], dict(saved=0, not_saved=1))
            for code in ticks:
                self.assertTrue(self.change(answer, omit=code)['save_failed'])
                self.assertEqual(pack.current(self.company, value), before)
        with patch.object(type(pack), 'verify', side_effect=UserError('Nothing was saved.')) as check:
            self.assertTrue(self.change(answer)['save_failed'])
            check.assert_called_once()
        self.assertEqual(pack.current(self.company, value), before)
        self.assertEqual(pack.hidden(self.company, value), hidden)
        saved = self.change(answer)
        self.assertEqual(self.other_values(), other)
        self.assertTrue(saved['can_undo'], saved)
        self.assertEqual(pack.current(self.company, value), value)
        self.assertEqual(saved['read_back'], pack.lines(value, self.company))
        for tick in saved['confirmations']:
            with self.assertRaises(UserError):
                self.change(answer, 'undo', omit=tick['code'])
        self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')
        self.assertEqual(self.other_values(), other)
        self.assertEqual(pack.current(self.company, value), before)
        self.assertEqual(pack.hidden(self.company, value), hidden)
        if repeat:
            self.assertTrue(self.change(answer)['can_undo'])
            self.assertTrue(pack.compare(self.company, value)['already'])
        self.assertEqual(self.other_values(), other)
        self.assertEqual(self.env['mail.mail'].sudo().search([]).ids, mail)
        return answer

    def test_name_and_contact(self):
        details = self.pack('co_01')
        value = dict(name='Example factory', vat='', company_registry='AB-12')
        for invalid in ('', 'a' * 257, 'Missing [number]'):
            with self.assertRaises(UserError) as error:
                details.clean(dict(value, name=invalid))
            self.assertEqual(error.exception.time_box['field'], 'name')
        with self.assertRaises(UserError):
            details.clean(dict(value, currency_id=self.company.currency_id.id))
        self.round_trip(details, value, ['documents'])
        contact = self.pack('co_03')
        address = dict(phone='+61 2 0000 0000', email='desk@example.invalid', website='https://example.invalid')
        for bad in (dict(email='bad'), dict(phone='[phone]'), dict(website='a' * 513)):
            with self.assertRaises(UserError):
                contact.clean(dict(address, **bad))
        answer = self.round_trip(contact, address)
        contact.apply(dict(address, phone='12345'), self.company)
        with self.assertRaises(UserError):
            self.change(answer, 'undo')

    def test_address_and_wrong_company(self):
        address = self.pack('co_02')
        country = self.env.ref('base.au')
        self.company.country_id = self.env.ref('base.nz')
        state = country.state_ids[:1]
        value = dict(street='1 Example Street', street2='', city='Example Town',
                     zip='3000', state_id=state.id, country_id=country.id)
        self.assertIn(country.id, address.choices(self.company)['country_id']['choices'])
        self.assertIn(state.id, address.steps(value)[-1]['choices'])
        with self.assertRaises(UserError):
            address.clean(dict(value, country_id=self.company.country_id.id))
        wrong = self.service.with_context(allowed_company_ids=[self.other.id, self.company.id]).env.ref(
            'pb_client_setup.q_co_02')._pack()
        self.assertTrue(wrong.blocked(self.other))
        self.assertFalse(wrong.prefill(self.other))
        self.assertFalse(address.prefill(self.other))
        self.assertEqual(address.prefill(self.company)['country_id'], self.company.country_id.id)
        with self.assertRaises(UserError):
            wrong.apply(value, self.other)
        self.assertEqual([w['code'] for w in address.confirmation(value, self.company)], ['documents', 'country'])
        self.company.country_id = country
        self.round_trip(address, value, ['documents'])

    def test_country_guard_stops_before_company_write_or_install(self):
        pack = self.pack('co_02')
        country = self.env.ref('base.au')
        self.company.country_id = False
        value = dict(street='1 Example Street', street2='', city='', zip='', state_id=False, country_id=country.id)
        modules = type(self.env['ir.module.module'])
        with (patch.object(modules, 'button_install') as install,
              patch.object(modules, 'button_immediate_install') as immediate,
              patch.object(type(self.company), 'install_l10n_modules') as hook,
              patch.object(type(self.env[pack.model]), 'save') as write):
            answer = self.confirm(pack, value)
            row = self.row(answer)
            self.assertEqual(row['blocked'], 'Ask your Payobook team to set the country.')
            self.assertTrue(row['read_only'] and row['link']['action'])
            self.assertFalse(row.get('confirmations'))
            with self.assertRaises(UserError):
                self.change(answer)
            result = self.service.change_review(self.service.review_settings()['token'], 'update', value=[answer.id])
            self.assertEqual(result['batch_summary'], dict(saved=0, not_saved=1))
            with self.assertRaisesRegex(UserError, 'set the country'):
                pack.apply(value, self.company)
            self.assertFalse(self.company.country_id)
            self.company.partner_id.country_id = self.env.ref('base.nz')
            self.assertTrue(pack.save_access(self.company, dict(value, country_id=False), undo=True))
            charts = type(self.env['account.chart.template'])
            template = dict(country_id=country.id, installed=False, module='l10n_au')
            with (patch.object(charts, '_get_chart_template_mapping', return_value={'au': template}),
                  patch.object(charts, '_guess_chart_template', return_value='au')):
                self.assertIn('set the country', self.row(answer)['blocked'])
                with self.assertRaisesRegex(UserError, 'set the country'):
                    pack.apply(value, self.company)
            write.assert_not_called()
            hook.assert_not_called()
            install.assert_not_called()
            immediate.assert_not_called()

    def test_country_must_be_safe_in_both_directions(self):
        pack = self.pack('co_02')
        old, new = self.env.ref('base.nz'), self.env.ref('base.au')
        self.company.country_id = old
        value = dict(street='Example lane', street2='', city='', zip='', state_id=False, country_id=new.id)
        ready = {new.id}
        # Control package availability independently of the test site's
        # installed countries. Exercise the actual profile save and restore.
        with (patch.object(type(pack), '_country_installed', side_effect=lambda company, key: key in ready),
              patch.object(type(self.env['ir.module.module']), 'button_install') as install,
              patch.object(type(self.env['ir.module.module']), 'button_immediate_install') as immediate):
            self.assertEqual(pack.blocked(self.company, value), 'Ask your Payobook team to set the country.')
            with self.assertRaisesRegex(UserError, 'set the country'):
                pack.apply(value, self.company)
            self.assertEqual(self.company.country_id, old)
            ready.add(old.id)
            self.round_trip(pack, value, ['documents', 'country'], repeat=False)
            self.assertEqual(self.company.country_id, old)
            install.assert_not_called()
            immediate.assert_not_called()

    def test_shared_contact_stops_confirm_and_undo(self):
        pack = self.pack('co_03')
        value = dict(phone='123', email='desk@example.invalid', website='')
        answer = self.confirm(pack, value)
        # The unique company name prevents creating this legacy condition by
        # assigning the same contact to two new companies.
        probe = self.company.new({'partner_id': self.other.partner_id.id}, origin=self.company)
        self.assertEqual(pack._shared_contact(probe), self.other)
        with patch.object(type(pack), '_shared_contact', return_value=self.other):
            row = self.row(answer)
            self.assertIn(self.other.name, row['blocked'])
            self.assertTrue(row['read_only'])
            with self.assertRaises(UserError):
                self.change(answer)
        self.assertTrue(self.change(answer)['can_undo'])
        with patch.object(type(pack), '_shared_contact', return_value=self.other):
            self.assertFalse(self.row(answer)['can_undo'])
            with self.assertRaises(UserError):
                self.change(answer, 'undo')
        self.assertEqual(pack.current(self.company), value)

    def test_changed_contact_match_keeps_today_email_and_honours_remove(self):
        pack = self.pack('co_03')
        self.company.write(dict(phone='555', email='old@example.invalid', website=False))
        answer = self.confirm(pack, dict(phone='555', email='', website={'remove': True}))
        self.assertTrue(self.row(answer)['matched_at_review'])
        self.company.email = 'new@example.invalid'
        row = self.row(answer)
        self.assertTrue(row['already'])
        self.assertEqual(row['value']['email'], self.company.email)
        self.company.website = 'https://example.invalid'
        row = self.row(answer)
        self.assertFalse(row['already'])
        self.assertEqual(row['value']['website'], '')
        saved = self.change(answer)
        self.assertFalse(saved['corrected'] or saved.get('correction'))
        self.assertEqual(self.company.email, 'new@example.invalid')
        self.assertFalse(self.company.website)
        # As on the Requirements page, resolve the administrator's company
        # and document scope before reading the private document lines.
        plan, person = self.service._document_actor()
        self.assertEqual(plan, self.plan)
        document = self.service._document(plan, person)
        self.assertFalse(next(r['edited'] for r in document['lines'] if r['question'] == answer.question_id.id))
        self.assertFalse(self.change(answer, 'undo')['corrected'])

    def test_keep_and_remove_are_separate_instructions(self):
        contact = self.pack('co_03')
        self.company.write(dict(phone='555', email='desk@example.invalid', website='https://example.invalid'))
        before = contact.current(self.company)
        value = dict(phone='  ', email={'remove': True}, website='')
        for invalid in ({'remove': 1}, {'remove': False}, {'remove': True, 'text': 'bad'}):
            with self.assertRaises(UserError):
                contact.draft(dict(value, phone=invalid))
        answer = self.confirm(contact, value)
        self.assertIn('Remove', dict(self.row(answer)['after_lines']).values())
        self.assertEqual(contact.current(self.company), before)
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(contact.current(self.company), dict(before, email=''))
        self.change(answer, 'undo')
        self.assertEqual(contact.current(self.company), before)
        details = self.pack('co_01')
        self.company.with_context(no_vat_validation=True).write(dict(vat='12345678', company_registry='AB-12'))
        name = dict(name='Example workplace', vat='', company_registry='')
        self.round_trip(details, name, ['documents'])
        self.assertEqual(self.company.vat, '12345678')
        self.assertEqual(self.company.company_registry, 'AB-12')

    def test_return_requires_a_contact_before_changing_the_answer(self):
        pack = self.pack('co_01')
        answer = self.confirm(pack, dict(name='Example new name', vat='', company_registry=''))
        revision = answer.revision
        review = self.service.review_settings()
        with self.assertRaisesRegex(UserError, 'Invite the main contact first'):
            self.service.change_review(review['token'], 'send_back', answer.id)
        self.assertEqual(answer.revision, revision)
        self.assertEqual(answer.state, 'answered')

    def test_logo_match_becomes_a_draft_when_a_logo_is_added(self):
        from odoo.addons.pb_settings.tests.test_company_profile import _PNG
        pack = self.pack('co_04')
        self.company.logo = False
        form = pack.client_form()
        self.assertIn('There is no logo yet.', form['no_logo'])
        self.assertIn('Settings › Your company', form['no_logo'])
        action = self.env.ref('pb_settings.action_pb_company_profile')
        self.assertEqual(form['logo_settings']['href'], '/bizapp/' + (action.path or 'action-%s' % action.id))
        self.assertEqual(pack.link()['action'], 'pb_settings.action_pb_company_profile')
        answer = self.confirm(pack, dict(logo_use='none'))
        self.assertTrue(self.row(answer)['matched_at_review'])
        self.company.logo = _PNG
        plan, person = self.service._answer_actor()
        view = plan._pack_client_view(answer.question_id, answer)
        self.assertEqual(view['status'], 'Sent for review')
        self.assertFalse(view['saved'])
        row = self.row(answer)
        self.assertEqual(row['kind'], 'draft')
        self.assertEqual(row['before_lines'][0][1], 'Has a logo')
        self.assertFalse(row['can_undo'] or row['already'])
        self.assertTrue(self.change(answer, omit='documents')['save_failed'])
        self.assertTrue(self.company.logo)
        saved = self.change(answer)
        self.assertTrue(saved['can_undo'])
        self.assertEqual(saved['current_lines'][0][1], 'No logo')
        self.assertFalse(self.company.logo)
        self.change(answer, 'undo')
        self.assertTrue(self.company.logo)

    def test_logo_has_no_upload_path(self):
        from odoo.addons.pb_settings.tests.test_company_profile import _PNG
        pack = self.pack('co_04')
        self.company.logo = _PNG
        with self.assertRaises(UserError):
            pack.clean(dict(logo=_PNG))
        with self.assertRaises(UserError):
            self.service._attach_answer_file(pack.question.id, 0, 'picture.jpg', b'image')
        self.assertIn('keep', pack.choices(self.company)['logo_use']['choices'])
        self.round_trip(pack, dict(logo_use='none'), ['documents'], repeat=False)
        self.assertTrue(self.company.logo)

    def test_joiner_note_and_hr_permissions(self):
        pack = self.pack('pe_15')
        value = dict(place='Front desk', bring='Signed forms')
        for bad in (dict(bring='a' * 501), dict(auto_invite=True)):
            with self.assertRaises(UserError):
                pack.clean(dict(value, **bad))
        before = self.service.env[pack.model].settings()['auto_invite']
        answer = self.round_trip(pack, value, ['joiners'])
        link = self.row(answer)['link']
        self.assertEqual(link['action'], 'pb_people_hub.action_pb_people_hub')
        self.assertTrue(self.env.ref(link['action']).exists())
        self.assertEqual(link['context'], {'pb_lens': 'joining'})
        self.assertEqual(self.service.env[pack.model].settings()['auto_invite'], before)
        admin = self.staff('Settings reviewer', 'setup-only', ['base.group_system'])
        self.assertFalse(self.env[pack.model].with_user(admin)._can_manage())
        row = self.row(answer, self.service.with_user(admin).with_context(allowed_company_ids=self.company.ids))
        self.assertIn('Ask someone in HR', row['blocked'])
        self.assertTrue(row['read_only'])
        self.assertFalse(row['link']['action'])

    def test_first_day_pasted_lines_match_the_joining_boxes(self):
        pack = self.pack('pe_15')
        raw = dict(place='Front desk\r\n  Level 2', bring='Signed forms\n\nand your ID card')
        expected = dict(place='Front desk Level 2', bring='Signed forms and your ID card')
        self.assertIn('one line', pack.client_form()['line_help'])
        self.assertEqual(pack.clean(raw), expected)
        self.round_trip(pack, raw, ['joiners'])
        settings = self.service.env[pack.model].settings()
        for key, text in expected.items():
            self.assertEqual(settings['pb_joining_day_' + key], text)

    def test_first_day_keeps_blanks_and_restores_removed_text(self):
        pack = self.pack('pe_15')
        initial = dict(place='Main entrance', bring='Photo ID')
        self.company.write({'pb_joining_day_' + key: text for key, text in initial.items()})
        value = dict(place='  ', bring={'remove': True})
        self.assertEqual(pack.review_payload(self.company, value), dict(initial, bring=''))
        self.assertCountEqual(pack.client_form()['removable'], ['place', 'bring'])
        with self.assertRaises(UserError):
            pack.clean(dict(value, place={'remove': 1}))
        self.round_trip(pack, value, ['joiners'], repeat=False)
        self.assertEqual(pack.current(self.company), initial)

    def test_brand_is_only_a_note_even_for_admin_and_matching_values(self):
        pack = self.pack('co_05')
        value = dict(name='Example portal', colour='#123abc')
        for bad in (dict(colour='blue'), dict(colour='#abcd'), dict(logo='image')):
            with self.assertRaises(UserError):
                pack.clean(dict(value, **bad))
        self.assertFalse(pack.confirmation(value, self.company))
        with patch.object(type(self.env[pack.model]), 'pb_save_section', side_effect=AssertionError('Unexpected save')):
            with self.assertRaises(UserError):
                pack.apply(value, self.company)
            # Even an exact match must not create an automatic saved decision.
            with patch.object(type(pack), 'current', return_value=value):
                answer = self.confirm(pack, value)
                row = self.row(answer)
            self.assertEqual(row['kind'], 'manual')
            self.assertTrue(row['read_only'])
            self.assertFalse(row['confirmations'] or row['can_undo'] or row['already'])
            self.assertIn('Example portal', row['text'])
            self.assertIn('#123abc', row['text'])
            if self.env.ref('biz_debrand.res_config_settings_view_form_biz_debrand', False):
                self.assertEqual(row['detail'], 'Set the name and colour on the Branding screen. '
                                 'It changes the opening screen for every company on this site.')
                self.assertEqual(row['link'], dict(action='pb_settings.action_pb_settings_hub',
                                                   context={'pb_lens': 'branding'}, label='Open in settings'))
            for action in ('apply', 'undo', 'accept', 'send_back'):
                with self.assertRaises(UserError):
                    self.change(answer, action)
            with self.assertRaises(UserError):
                self.service.change_review(self.service.review_settings()['token'], 'update', value=[answer.id])
            self.assertFalse(self.env['pb.cs.requirement'].search_count([('answer_id', '=', answer.id)]))
        reader = self.staff('Example reviewer', 'brand-reader')
        self.plan.write(dict(mode='analyst', analyst_id=reader.id))
        service = self.service.with_user(reader).with_context(allowed_company_ids=self.company.ids)
        row = self.row(answer, service)
        self.assertEqual(row['kind'], 'manual')
        self.assertFalse(row['link']['action'])
        self.assertEqual(row['detail'], 'Ask a Settings administrator to open Branding for you.')

    def test_long_people_answer_has_one_short_summary_and_full_comparison(self):
        pack = self.pack('pe_03')
        rows = [dict(job='Example job %s' % i, level='Example level') for i in range(8)]
        answer = self.confirm(pack, dict(rows=rows))
        row = self.row(answer)
        self.assertEqual(row['short_summary'], '8 rows')
        self.assertEqual(len(row['after_lines']), 8)
        self.assertEqual(row['after_lines'][-1][0], 'Example job 7')
        self.assertEqual(self.change(answer)['short_summary'], '8 rows')

    def test_summary_ends_before_the_next_label(self):
        pack = self.pack('co_01')
        first = 'Legal name · ' + 'Example ' * 8
        text = first.rstrip() + '\nRegistration number · 12345'
        self.assertEqual(pack.short_summary({}, text), first.rstrip() + '…')

    def _without_hr(self):
        admin = self.staff('Settings only', 'settings-only', ['base.group_system'], both=True)
        self.service = self.service.with_user(admin)
        self.assertFalse(self.service.env.user.has_group('hr.group_hr_manager'))

    def _settings_only_jobs(self):
        self._without_hr()
        pack = self.pack('pe_03')
        for group in ('pb_hiring.group_hiring_user', 'hr_recruitment.group_hr_recruitment_user',
                      'hr_recruitment.group_hr_recruitment_interviewer'):
            self.assertFalse(self.service.env.user.has_group(group), group)
        self.assertTrue(self.service.env['hr.job'].has_access('read'))
        self.assertFalse(self.service.env['hr.job'].has_access('write'))
        self.assertTrue(self.service.env['pb.orgchart']._may_write())
        return pack

    def _assert_closed_job(self, job):
        self.assertTrue(job.active)
        self.assertEqual(job.no_of_recruitment, 0)
        self.assertTrue(job.pb_hiring_pause_self and job.pb_hiring_paused)
        if 'is_published' in job._fields:
            self.assertFalse(job.is_published)

    def test_hiring_and_hr_admin_reuses_closed_job_and_level(self):
        self.pack('pe_03')  # Skip before looking up groups if Jobs is not installed.
        admin = self.staff('Hiring administrator', 'hiring-admin', [
            'base.group_system', 'hr.group_hr_manager', 'pb_hiring.group_hiring_user'], both=True)
        self.service = self.service.with_user(admin)
        self.assertTrue(self.service.env.user.has_group('hr_recruitment.group_hr_recruitment_user'))
        self.assertTrue(self.service.env['hr.job'].has_access('write'))
        pack = self.pack('pe_03')
        value = dict(rows=[dict(job='Workshop assistant', level='Workshop trainee')])
        answer = self.confirm(pack, value)
        self.assertTrue(self.change(answer)['can_undo'])
        job = self.env['hr.job'].browse(pack.target_ids(self.company, value)).ensure_one()
        level = job.pb_level_id
        self._assert_closed_job(job)
        self.change(answer, 'undo')
        self.assertFalse(job.active or level.active)
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(pack.target_ids(self.company, value), job.ids)
        self.assertEqual(job.pb_level_id, level)
        self.assertTrue(level.active)
        self._assert_closed_job(job)

    def test_settings_only_job_reuses_existing_level_after_undo(self):
        pack = self._settings_only_jobs()
        level = self.env['pb.job.level'].create(dict(name='Workshop trainee', company_id=self.company.id))
        value = dict(rows=[dict(job='Workshop assistant', level=level.name)])
        answer = self.confirm(pack, value)
        self.assertFalse(self.row(answer)['blocked'])
        self.assertTrue(self.change(answer)['can_undo'])
        job = self.env['hr.job'].browse(pack.target_ids(self.company, value)).ensure_one()
        self._assert_closed_job(job)
        self.change(answer, 'undo')
        self.assertFalse(job.active)
        self.assertTrue(level.active)
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(pack.target_ids(self.company, value), job.ids)
        self.assertEqual(job.pb_level_id, level)
        self._assert_closed_job(job)

    def test_settings_only_level_change_needs_no_hiring_access(self):
        pack = self._settings_only_jobs()
        job = self.env['hr.job'].create(dict(name='Workshop assistant', company_id=self.company.id,
                                             no_of_recruitment=3))
        before = pack._hiring(job)
        answer = self.confirm(pack, dict(rows=[dict(job=job.name, level='Workshop trainee')]))
        self.assertFalse(self.row(answer)['blocked'])
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(job.pb_level_id.name, 'Workshop trainee')
        self.assertEqual(pack._hiring(job), before)
        self.change(answer, 'undo')
        self.assertFalse(job.pb_level_id)
        self.assertEqual(pack._hiring(job), before)

    def test_job_without_chart_access_is_read_only_before_confirm(self):
        pack = self._settings_only_jobs()
        value = dict(rows=[dict(job='Workshop assistant', level='Workshop trainee')])
        answer = self.confirm(pack, value)
        with patch.object(type(self.env['pb.orgchart']), '_may_write', return_value=False):
            row = self.row(answer)
            self.assertTrue(row['read_only'])
            self.assertEqual(row['blocked'], 'Ask someone in Hiring to add this job.')
            with self.assertRaisesRegex(UserError, 'Ask someone in Hiring'):
                self.change(answer)
        self.assertFalse(pack.target_ids(self.company, value))
        self.assertFalse(pack._level(self.company, 'Workshop trainee'))

    def test_settings_only_job_reconfirmation_explains_level_access(self):
        pack = self._settings_only_jobs()
        value = dict(rows=[dict(job='Workshop assistant', level='Workshop trainee')])
        answer = self.confirm(pack, value)
        self.assertTrue(self.change(answer)['can_undo'])
        job = self.env['hr.job'].browse(pack.target_ids(self.company, value)).ensure_one()
        level = job.pb_level_id
        self._assert_closed_job(job)
        row = self.change(answer, 'undo')
        self.assertEqual(row['kind'], 'draft')
        self.assertTrue(row['read_only'])
        self.assertIn('Ask someone in HR', row['blocked'])
        self.assertIn(level.name, row['blocked'])
        with self.assertRaisesRegex(UserError, 'Ask someone in HR'):
            self.change(answer)
        self.assertFalse(job.active or level.active)
        # A person with the right access can finish the same confirmation.
        self.service = type(self).service
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(job.pb_level_id, level)
        self._assert_closed_job(job)

    def test_refused_vacancy_closure_rolls_back_job_and_level(self):
        self._without_hr()
        pack = self.pack('pe_03')
        row = dict(job='Workshop assistant', level='Workshop trainee')
        answer = self.confirm(pack, dict(rows=[row]))
        self.env['ir.default'].set('hr.job', 'no_of_recruitment', 2, company_id=self.company.id)
        with patch.object(type(self.env['pb.orgchart']), 'close_role', return_value={'error': 'Refused'}) as close:
            failed = self.change(answer)
            close.assert_called_once()
        self.assertTrue(failed['save_failed'], failed)
        self.assertIn('Hiring could not be paused for Workshop assistant', failed['issue'])
        for model, name in [('hr.job', row['job']), ('pb.job.level', row['level'])]:
            self.assertFalse(self.env[model].with_context(active_test=False).search([
                ('company_id', '=', self.company.id), ('name', '=', name)]))

    def test_shared_contact_reason_is_private_on_card_and_press(self):
        from .common import application_client, application_offer, refuse_offer
        client = application_client(self)
        pack = self.pack('co_03')
        answer, offer = application_offer(client, pack.question, dict(phone='123456', email='', website=''))
        self.assertIn('token', offer)
        plan, person = client._answer_actor()
        message = 'The Payobook team needs to help with this one.'
        with patch.object(type(pack), '_shared_contact', return_value=self.other):
            self.assertIn(self.other.name, pack.blocked(self.company))
            card = plan._application_card(answer, person)
            self.assertTrue(card['help_needed'])
            self.assertNotIn(self.other.name, str(card))
            self.assertNotIn('token', card)
            self.assertNotIn('blocked', card)
            refuse_offer(self, client, answer, message, lambda: (self.company.phone, self.other_values()),
                         token=offer['token'], ticks=[tick['code'] for tick in offer['ticks']], exact=True)
        with patch.object(type(pack), 'compare', return_value=dict(blocked=self.other.name)):
            card = plan._application_card(answer, person)
            self.assertTrue(card['help_needed'])
            self.assertNotIn(self.other.name, str(card))
            refuse_offer(self, client, answer, message, lambda: (self.company.phone, self.other_values()), exact=True)
        with patch.object(type(pack), 'blocked', return_value='Ask your Payobook team to set the country.'):
            card = plan._application_card(answer, person)
            self.assertEqual(card['blocked'], 'Ask your Payobook team to set the country.')
            refuse_offer(self, client, answer, message + ' ' + card['blocked'], lambda: self.company.phone, exact=True)

    def test_client_can_change_street_in_same_country(self):
        from .common import application_client, application_offer, apply_offer
        self.company.country_id = self.env.ref('base.au')
        client = application_client(self, 'everyday')
        value = dict(street='Example lane', street2='', city='', zip='', state_id=False,
                     country_id=self.company.country_id.id)
        answer, card = application_offer(client, self.pack('co_02').question, value)
        apply_offer(self, client, answer, card)
        self.assertEqual(self.company.country_id, self.env.ref('base.au'))
        self.assertEqual(self.company.street, 'Example lane')

    def test_client_can_change_contact_details_but_not_country(self):
        from .common import application_client, application_offer, apply_offer, refuse_offer
        self.company.country_id = self.env.ref('base.au')
        client = application_client(self, 'everyday')
        q = self.pack('co_03').question
        answer, card = application_offer(client, q, dict(phone='123456', email='', website=''))
        self.company.phone = '654321'
        refuse_offer(self, client, answer, 'changed while', lambda: self.company.phone,
                     token=card['token'], ticks=[tick['code'] for tick in card['ticks']])
        plan, contact = client._answer_actor()
        fresh = plan._application_card(answer, contact)
        self.assertIn('654321', fresh['before'])
        self.assertNotEqual(card['token'], fresh['token'])
        apply_offer(self, client, answer, fresh)
        self.assertEqual(self.company.phone, '123456')
        q = self.pack('co_02').question
        proposed = dict(street='Example lane', street2='', city='', zip='', state_id=False,
                        country_id=self.env.ref('base.in').id)
        answer, card = application_offer(client, q, proposed)
        self.assertTrue(card['help_needed'])
        for mode in ('everyday', 'all'):
            application_client(self, mode)
            refuse_offer(self, client, answer, 'team needs to help',
                         lambda: (self.company.country_id.id, self.company.street), ticks=['country', 'documents'])

    def test_client_applies_job_level(self):
        from .common import application_client, application_offer, apply_offer
        pack = self._settings_only_jobs()
        job = self.env['hr.job'].create(dict(name='Workshop assistant', company_id=self.company.id))
        client = application_client(self, 'everyday')
        answer, card = application_offer(client, pack.question, dict(rows=[dict(job=job.name, level='Trainee')]))
        apply_offer(self, client, answer, card)
        self.assertEqual(job.pb_level_id.name, 'Trainee')

    def test_client_cannot_change_another_company_visibility(self):
        from .common import application_client, application_offer, refuse_offer
        pack = self.pack('co_09')
        person = self.staff('Example reader', 'shared-visibility', both=True)
        value = dict(rows=[dict(person=person.id, kind='company', ref=self.company.id)])
        self.assertTrue(pack.shared and pack.private_current)
        self.assertTrue(pack._outside_plan_company(self.company, value))
        client = application_client(self)
        answer, card = application_offer(client, pack.question, value)
        self.assertFalse(card)
        read = lambda: pack._lookup(self.company, value['rows'][0])
        refuse_offer(self, client, answer, 'team will check', read, ticks=['scope-%s' % person.id])
        # Even a future reclassification cannot widen the company boundary.
        with patch.object(type(pack), 'shared', False), patch.object(type(pack), 'private_current', False):
            plan, contact = client._answer_actor()
            self.assertTrue(plan._application_card(answer, contact)['help_needed'])
            refuse_offer(self, client, answer, 'team needs to help', read)

    def test_settings_only_company_details(self):
        from odoo.addons.pb_settings.tests.test_company_profile import _PNG
        self._without_hr()
        self.company.country_id = self.env.ref('base.au')
        self.company.logo = _PNG
        for key, value in [
                ('co_01', dict(name='Example workshop office', vat='', company_registry='')),
                ('co_02', dict(street='2 Example Street', street2='', city='', zip='',
                               state_id=False, country_id=self.company.country_id.id)),
                ('co_03', dict(phone='123456', email='', website='')),
                ('co_04', dict(logo_use='none'))]:
            with self.subTest(key=key):
                answer = self.confirm(self.pack(key), value)
                self.assertTrue(self.change(answer)['can_undo'])
                self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')
                self.assertTrue(self.change(answer)['can_undo'])
        brand = self.confirm(self.pack('co_05'), dict(name='Workshop portal', colour='#123abc'))
        self.assertEqual(self.row(brand)['kind'], 'manual')

    def test_settings_only_first_day_is_blocked_before_confirm(self):
        self._without_hr()
        answer = self.confirm(self.pack('pe_15'), dict(place='Reception', bring='Photo ID'))
        row = self.row(answer)
        self.assertTrue(row['read_only'])
        self.assertIn('Ask someone in HR', row['blocked'])
        with self.assertRaisesRegex(UserError, 'Ask someone in HR'):
            self.change(answer)

    def test_settings_only_cost_centres(self):
        self._without_hr()
        team = self.env['hr.department'].create(dict(name='Shipping', company_id=self.company.id))
        self.round_trip(self.pack('pe_04'), dict(rows=[dict(name='Shipping costs', code='SHIP', team=team.id)]))

    def test_settings_only_access_limits(self):
        self._without_hr()
        person = self.staff('Example reader', 'settings-reader', both=True)
        self.round_trip(self.pack('co_09'), dict(rows=[dict(person=person.login, kind='company', ref=self.company.id)]),
                        ['scope-%s' % person.id])

    def test_vacancies_do_not_prevent_undo_of_an_existing_jobs_level(self):
        pack = self.pack('pe_03')
        job = self.env['hr.job'].create(dict(name='Workshop planner', company_id=self.company.id))
        answer = self.confirm(pack, dict(rows=[dict(job=job.name, level='Workshop grade')]))
        self.assertTrue(self.change(answer)['can_undo'])
        job.no_of_recruitment = 3
        self.assertTrue(self.row(answer)['can_undo'])
        self.change(answer, 'undo')
        self.assertFalse(job.pb_level_id)
        self.assertEqual(job.no_of_recruitment, 3)

    def _new_job_for_undo(self):
        pack = self.pack('pe_03')
        value = dict(rows=[dict(job='Workshop planner', level='Workshop grade')])
        answer = self.confirm(pack, value)
        self.assertTrue(self.change(answer)['can_undo'])
        return answer, self.env['hr.job'].browse(pack.target_ids(self.company, value)).ensure_one()

    def _check_job_undo_refused(self, answer, job, reason):
        level = job.pb_level_id
        row = self.row(answer)
        self.assertFalse(row['can_undo'])
        self.assertIn(reason, row['undo_blocked'])
        with self.assertRaisesRegex(UserError, reason):
            self.change(answer, 'undo')
        self.assertTrue(job.active and level.active)
        self.assertEqual(job.pb_level_id, level)

    def test_new_job_undo_protects_applications(self):
        answer, job = self._new_job_for_undo()
        applicant = self.env['hr.applicant'].with_company(self.company).with_context(tracking_disable=True).create(
            dict(partner_name='Sample applicant', email_from='applicant@example.invalid',
                 company_id=self.company.id, job_id=job.id))
        self._check_job_undo_refused(answer, job, 'someone has applied for Workshop planner')
        self.assertTrue(applicant.active)
        applicant.active = False
        self._check_job_undo_refused(answer, job, 'someone has applied for Workshop planner')

    def test_new_job_undo_protects_contracts_without_a_job_holder(self):
        answer, job = self._new_job_for_undo()
        employee = self.env['hr.employee'].with_company(self.company).create(dict(
            name='Sample worker', company_id=self.company.id, resource_calendar_id=self.company.resource_calendar_id.id))
        contract = self.env['hr.contract'].with_company(self.company).create(dict(
            name='Sample contract', employee_id=employee.id, company_id=self.company.id,
            wage=10000, state='draft', date_start='2026-01-01'))
        contract.job_id = job
        self.assertNotEqual(employee.job_id, job)
        self._check_job_undo_refused(answer, job, 'a contract uses Workshop planner')
        self.assertEqual(contract.job_id, job)

    def test_new_job_stays_closed_and_reuses_its_level(self):
        pack = self.pack('pe_03')
        value = dict(rows=[dict(job='Workshop planner', level='Workshop grade')])
        answer = self.confirm(pack, value)
        self.assertEqual(self.row(answer)['before_lines'][0][1], 'New job')
        saved = self.change(answer)
        self.assertTrue(saved['can_undo'], saved)
        self.assertEqual(saved['before_lines'][0][1], 'New job')
        job = self.env['hr.job'].browse(pack.target_ids(self.company, value)).ensure_one()
        level = job.pb_level_id
        self.assertEqual(job.no_of_recruitment, 0)
        self.assertTrue(job.pb_hiring_pause_self and job.pb_hiring_paused)
        if 'is_published' in job._fields:
            self.assertFalse(job.is_published)
        job.no_of_recruitment = 1
        self.assertFalse(self.row(answer)['can_undo'])
        job.no_of_recruitment = 0
        self.change(answer, 'undo')
        self.assertFalse(job.active or level.active)
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertTrue(job.active and level.active)
        self.assertEqual(job.pb_level_id, level)
        self.assertEqual(self.env['pb.job.level'].with_context(active_test=False).search([
            ('company_id', '=', self.company.id), ('name', '=', level.name)]), level)
        self.assertTrue(job.pb_hiring_paused)
        self.assertEqual(job.no_of_recruitment, 0)

    def test_jobs_keep_shared_levels_and_refuse_archived_jobs(self):
        pack = self.pack('pe_03')
        shared = self.env['pb.job.level'].create(dict(name='Example common level', company_id=False))
        existing = self.env['hr.job'].create(dict(name='Packing lead', company_id=self.company.id))
        foreign = self.env['hr.job'].create(dict(name='Packing lead', company_id=self.other.id))
        value = dict(rows=[dict(job='Packing assistant', level=shared.name),
                           dict(job=existing.name, level='Example senior level')])
        self.assertIn(dict(name=shared.name, fixed=True), pack.choices(self.company)['levels'])
        with self.assertRaises(UserError):
            pack.clean(dict(rows=value['rows'] * 2))
        self.round_trip(pack, value)
        self.assertEqual(existing.pb_level_id.company_id, self.company)
        self.assertFalse(shared.company_id or foreign.pb_level_id)
        existing.active = False
        with self.assertRaises(UserError):
            pack.clean(value)

    def test_job_and_level_use_source_names_across_languages(self):
        pack = self.pack('pe_03')
        self.env['res.lang']._activate_lang('vi_VN')
        job = self.env['hr.job'].with_context(lang='en_US').create(dict(name='Pack goods', company_id=self.company.id))
        level = self.env['pb.job.level'].with_context(lang='en_US').create(dict(name='Starter', company_id=self.company.id))
        job.update_field_translations('name', {'vi_VN': 'Đóng gói'})
        level.update_field_translations('name', {'vi_VN': 'Mới bắt đầu'})
        existing = {model: pack._records(model, self.company, archived=True).ids for model in ('hr.job', 'pb.job.level')}
        original = self.service
        self.service = original.with_context(lang='vi_VN')
        localized = self.pack('pe_03')
        value = dict(rows=[dict(job='Đóng gói', level='Mới bắt đầu')])
        self.assertEqual(localized.clean(value)['rows'], [dict(job='Pack goods', level='Starter')])
        answer = self.confirm(localized, value)
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(job.pb_level_id, level)
        self.service = original
        self.assertTrue(self.row(answer)['can_undo'])
        self.change(answer, 'undo')
        self.assertFalse(job.pb_level_id)
        for model, ids in existing.items():
            self.assertCountEqual(pack._records(model, self.company, archived=True).ids, ids)
        self.assertEqual(job.with_context(lang='vi_VN').name, 'Đóng gói')

    def test_team_cost_centres(self):
        pack = self.pack('pe_04')
        team, other = self.env['hr.department'].create([
            dict(name='Packing', company_id=c.id) for c in (self.company, self.other)])
        self.assertNotIn(other.id, pack.choices(self.company)['teams'])
        row = dict(name='Packing costs', code='PACK', team=team.id)
        with self.assertRaises(UserError):
            pack.clean(dict(rows=[dict(row, team=other.id)]))
        answer = self.round_trip(pack, dict(rows=[row]))
        self.assertEqual(team.pb_cost_centre_id.code, 'PACK')
        self.assertFalse(other.pb_cost_centre_id)
        team.pb_cost_centre_id = False
        with self.assertRaises(UserError):
            self.change(answer, 'undo')

    def test_contract_count_includes_name_and_code(self):
        pack = self.pack('pe_04')
        team = self.env['hr.department'].create(dict(name='Packing', company_id=self.company.id))
        for name in ('PACK', 'Packing costs'):
            employee = self.env['hr.employee'].with_company(self.company).create(dict(
                name=name, company_id=self.company.id, department_id=team.id,
                resource_calendar_id=self.company.resource_calendar_id.id))
            self.env['hr.contract'].with_company(self.company).create(dict(
                name=name, employee_id=employee.id, wage=10000, state='open',
                date_start='2026-01-01', company_id=self.company.id, costcenter=name))
        value = dict(rows=[dict(name='Packing costs', code='PACK', team=team.id)])
        self.assertIn('2 contracts', pack.confirmation(value, self.company)[0]['message'])
        with self.assertRaises(UserError):
            pack.apply(value, self.company)

    def test_group_choices_use_the_setup_translation(self):
        self.pack('co_09')
        self.env['res.lang']._activate_lang('id_ID')
        question = self.service.with_context(lang='id_ID').env.ref('pb_client_setup.q_co_09')
        kinds = question._pack().choices(self.company)['kinds']
        self.assertEqual([kinds[key] for key in ('all', 'country', 'company')],
                         ['Semua', 'Satu negara', 'Satu perusahaan'])

    def test_group_limits_do_not_grant_access(self):
        pack = self.pack('co_09')
        person = self.staff('Example reader', 'figures', both=True)
        row = dict(person=person.login, kind='company', ref=self.company.id)
        for bad in (dict(kind='site'), dict(ref=self.other.id), dict(person='Unknown account')):
            with self.assertRaises(UserError):
                pack.clean(dict(rows=[dict(row, **bad)]))
        self.assertIn('company', pack.choices(self.company)['kinds'])
        self.round_trip(pack, dict(rows=[row]), ['scope-%s' % person.id])
        all_figures = dict(rows=[dict(person=person.id, kind='all')])
        with self.assertRaisesRegex(UserError, 'more access'):
            pack.apply(all_figures, self.company)
        self.assertEqual(self.env['pb.group.visibility'].scope_for(person)['company_ids'], self.company.ids)

    def test_access_requires_every_affected_company_and_two_named_ticks(self):
        pack = self.pack('co_09')
        person = self.staff('Example reader', 'shared-reader', both=True)
        admin = self.staff('Local administrator', 'local-admin', ['base.group_system'])
        limited = self.service.with_user(admin).with_context(allowed_company_ids=self.company.ids)
        answer = self.confirm(pack, dict(rows=[dict(person=person.id, kind='company', ref=self.company.id)]))
        author = self.staff('Example contributor', 'access-contributor')
        answer.write({'answered_by': author.id})
        row = self.row(answer, limited)
        self.assertTrue(row['read_only'])
        self.assertIn('all the companies', row['blocked'])
        self.assertFalse(row.get('confirmations'))
        with self.assertRaises(UserError):
            limited.change_review(limited.review_settings()['token'], 'apply', answer.id, {'confirm': ['scope-%s' % person.id]})
        result = limited.change_review(limited.review_settings()['token'], 'update', value=[answer.id])
        self.assertEqual(result['batch_summary'], dict(saved=0, not_saved=1))
        self.assertFalse(pack.service(self.company).env.context.get('tracking_disable'))
        warning = self.row(answer)['confirmations'][0]
        saved = self.change(answer)
        undo = saved['confirmations'][0]
        self.assertNotEqual(warning['code'], undo['code'])
        for tick in (warning, undo):
            self.assertIn(person.name, tick['message'])
            self.assertIn(self.other.name, tick['message'])
        self.assertFalse(self.row(answer, limited)['can_undo'])
        with self.assertRaises(UserError):
            limited.change_review(limited.review_settings()['token'], 'undo', answer.id, {'confirm': [undo['code']]})
        with self.assertRaises(UserError):
            self.change(answer, 'undo', omit=undo['code'])
        self.assertEqual(self.env['pb.group.visibility'].scope_for(person)['company_ids'], self.company.ids)
        restorer = self.staff('Second administrator', 'access-restorer', ['base.group_system'], both=True)
        second = self.service.with_user(restorer)
        second.change_review(second.review_settings()['token'], 'undo', answer.id, {'confirm': [undo['code']]})
        self.assertFalse(self.env['pb.group.visibility'].search_count([('user_id', '=', person.id)]))
        self.assertCountEqual(self.env['pb.group.visibility'].scope_for(person)['company_ids'], person.company_ids.ids)
        requirement = self.env['pb.cs.requirement'].search([('answer_id', '=', answer.id)])
        history = self.env['pb.settings.source'].search([('requirement_id', 'in', requirement.ids)])
        self.assertCountEqual(history.mapped('origin'), ['form', 'manual'])
        self.assertEqual(history.filtered(lambda r: r.origin == 'form').author_id, self.service.env.user)
        self.assertEqual(history.filtered(lambda r: r.origin == 'manual').author_id, restorer)
        self.assertEqual(answer.answered_by, author)
        for entry in history:
            self.assertIn(person.name, entry.sentence)
            self.assertIn(self.other.name, entry.sentence)

    def test_missing_apps_and_no_change(self):
        for key in ('co_01', 'co_02', 'co_03', 'co_04', 'co_05', 'co_09', 'pe_03', 'pe_04', 'pe_15'):
            pack = self.service.env.ref('pb_client_setup.q_' + key)._pack()
            with patch.object(pack, 'model', 'missing.optional.service'):
                self.assertTrue(pack.blocked(self.company))
                self.assertTrue(pack.review_access(self.company))
                self.assertIsNone(pack.current(self.company))
        pack = self.pack('co_01')
        with patch.object(type(self.env[pack.model]), 'save', side_effect=AssertionError('Unexpected save')):
            answer = self.confirm(pack, pack.current(self.company))
            row = self.row(answer)
            self.assertTrue(row['matched_at_review'])
            self.assertFalse(row['can_undo'])

    def test_private_answers_and_review(self):
        pack = self.pack('co_03')
        answer = self.confirm(pack, dict(phone='123', email='local@example.invalid', website=''))
        reader = self.staff('Example analyst', 'company-reader')
        self.plan.write(dict(mode='analyst', analyst_id=reader.id))
        service = self.service.with_user(reader).with_context(allowed_company_ids=self.company.ids)
        row = self.row(answer, service)
        self.assertTrue(row['read_only'])
        self.assertFalse(row['can_undo'] or row['link']['action'])
        with self.assertRaises(AccessError):
            service.change_review(service.review_settings()['token'], 'apply', answer.id)
        self.assertFalse({'CO-01', 'CO-03', 'CO-09'} & self.plan._targets(False).keys())
        with patch.object(type(self.plan), '_connection', side_effect=AssertionError('Unexpected connection')):
            for key in ('co_01', 'co_02', 'co_03', 'co_04', 'co_05', 'co_09', 'pe_03', 'pe_04', 'pe_15'):
                question = self.env.ref('pb_client_setup.q_' + key)
                self.assertEqual(self.plan._read_pack_words(question, question._pack(), {}, 'Private text'), ({}, False))
        # The reader resolves the caller and company before listing sources.
        # The plan editor itself has no direct access to those records.
        plan, person = self.service._document_actor()
        self.assertEqual(plan, self.plan)
        for key in ('pe_05', 'pe_06', 'pe_14'):
            question = self.env.ref('pb_client_setup.q_' + key)
            item = self.service._attach_answer_file(question.id, 0, 'staff.txt', b'Private text')
            file_key = 'f%s' % item.file_ids.id
            self.assertIn(file_key, plan._inventory(person, lookup=True))
            self.assertNotIn(file_key, plan._inventory(person))
            self.assertNotIn(file_key, plan._inventory(person, question))

    def test_history_and_repeatable_translation_refresh(self):
        pack = self.pack('co_01')
        earlier = {'rows': [{'0': 'Earlier name', '1': 'K1'}]}
        self.assertIn('Earlier name', pack.preview(earlier))
        self.assertFalse(pack.read_answer(earlier))
        answer = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=pack.question.id,
                                                       state='answered', value=earlier))
        contact = self.pack('co_03')
        legacy = {'rows': [{'1': 'Earlier contact'}]}
        old = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=contact.question.id,
                                                   state='answered', value=legacy))
        current = self.confirm(self.pack('co_02'), dict(street='Example lane', street2='', city='', zip='',
                                                      country_id=self.env.ref('base.au').id, state_id=False))
        decided = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=self.pack('co_04').question.id,
                                                       state='answered', value={'words': 'Earlier decision'}))
        self.env['pb.cs.requirement'].create(dict(answer_id=decided.id, revision=decided.revision, decision='rejected'))
        stock = stock_wording()['q_co_05']
        question = self.env.ref('pb_client_setup.q_co_05')
        for lang in ('vi_VN', 'id_ID'):
            self.env['res.lang']._activate_lang(lang)
            for field, translations in stock.items():
                question.update_field_translations(field, {lang: translations[lang][0]})
            question.update_field_translations('detail', {lang: 'Local wording'})
        path = Path(__file__).parents[1] / 'migrations/19.0.16.0.0/post-migrate.py'
        spec = spec_from_file_location('company_words', path)
        migration = module_from_spec(spec)
        spec.loader.exec_module(migration)
        for attempt in range(2):
            migration.migrate(self.env.cr, '19.0.15.2.8')
            self.assertEqual(answer.state, 'open')
            self.assertEqual(answer.value, earlier)
            self.assertEqual(old.state, 'open')
            self.assertEqual(old.value, legacy)
            self.assertEqual(current.state, 'answered')
            self.assertEqual(decided.state, 'answered')
            for lang in ('vi_VN', 'id_ID'):
                for field, translations in stock.items():
                    expected = 'Local wording' if field == 'detail' else translations[lang][-1]
                    self.assertEqual(question.with_context(lang=lang)[field], expected)
