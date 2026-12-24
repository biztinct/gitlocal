# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""SETTINGSFLOW P6 — "everything in place", part 1 (ledger SF-R18).

T1–T4, T6 and T8 call the server the way the Settings page does, as a real
user; T10 reads the new words and code back out of the files. The list
editor's contract (T7) and the shell's additivity (T9) are tested in
pb_guided_studio; Job structure in pb_org_structure; Demo data (T5) in
pb_demo_seed — each module tests the seam it owns.
"""
import json
import re
from unittest import SkipTest

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged

from odoo.addons.pb_settings.models.native_sections import (
    INLINE_SECTIONS, NOT_READ, SECTIONS, WRITE_ONLY,
)
from .test_settings import _code, _icons, _pb_js
from .test_settings_studio import _block_after, _words

_JS = 'static/src/js/settings_inplace.js'
_XML = 'static/src/xml/settings_inplace.xml'
_SECRET = 'sf-p6-never-read-back-4471'
_PASSWORD = 'sf-p6-smtp-never-shown-8812'
#: a 1x1 transparent PNG
_PNG = ('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA'
        '60e6kgAAAABJRU5ErkJggg==')


def _src(rel):
    return _pb_js('pb_settings', rel)


def _po(module, lang):
    return _pb_js(module, 'i18n/%s.po' % lang)


@tagged('post_install', '-at_install')
class TestInPlaceSections(TransactionCase):
    """T1–T3: Zoho single sign-on and Branding, read and saved in place."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.Settings = cls.env['res.config.settings'].with_user(cls.admin)
        cls.basic = new_test_user(cls.env, login='sf_p6_basic', groups='base.group_user')

    def _has(self, *names):
        missing = [n for n in names if n not in self.Settings._fields]
        if missing:
            self.skipTest('optional module absent: %s' % missing)

    # ------------------------------------------------------------------ T1
    def test_t1_each_section_saves_only_its_own_fields(self):
        self._has('pb_zoho_sso_enabled', 'biz_debrand_brand_name')
        self.assertIn('zoho_sso', INLINE_SECTIONS)
        self.assertIn('branding', INLINE_SECTIONS)
        # a field of another section is refused, whatever the section
        for section, field in (('zoho_sso', 'biz_debrand_brand_name'), ('branding', 'pb_zoho_sso_client_id'),
                               ('branding', 'pb_review_change_pct'), ('zoho_sso', 'name')):
            with self.assertRaises(ValidationError):
                self.Settings.pb_save_section(section, {field: 'x'})
        # a reader without the platform permission reads and saves nothing
        Basic = self.Settings.with_user(self.basic)
        for section in ('zoho_sso', 'branding'):
            with self.assertRaises(AccessError):
                Basic.pb_read_section(section)
            with self.assertRaises(AccessError):
                Basic.pb_save_section(section, {})
        # and their values never come with the page's facts either
        answer = self.env['pb.settings'].with_user(self.basic).step_facts(
            ['zoho_sso', 'branding'], sections=['zoho_sso', 'branding'])
        self.assertEqual(answer['values'], {})

    # ------------------------------------------------------------------ T2
    def test_t2_the_zoho_secret_is_never_read_back(self):
        self._has('pb_zoho_sso_client_secret')
        self.assertIn('pb_zoho_sso_client_secret', WRITE_ONLY)
        self.Settings.pb_save_section('zoho_sso', {'pb_zoho_sso_client_secret': _SECRET,
                                                   'pb_zoho_sso_client_id': 'sf-p6-client'})
        values = self.Settings.pb_read_section('zoho_sso')
        self.assertNotIn('pb_zoho_sso_client_secret', values)
        self.assertNotIn(_SECRET, json.dumps(values, default=str))
        self.assertIs(values['pb_zoho_sso_client_secret__set'], True)
        self.assertEqual(values['pb_zoho_sso_client_id'], 'sf-p6-client')
        # through the page's one call too
        answer = self.env['pb.settings'].with_user(self.admin).step_facts(['zoho_sso'], sections=['zoho_sso'])
        self.assertNotIn(_SECRET, json.dumps(answer, default=str))
        # a blank secret keeps the saved one (the box is never a way to clear it)
        self.Settings.pb_save_section('zoho_sso', {'pb_zoho_sso_client_secret': '   '}, in_place=True)
        self.assertEqual(self.env['ir.config_parameter'].sudo().get_param('pb_zoho_sso.client_secret'), _SECRET)
        # a region outside the approved list is refused (the secret is posted there)
        with self.assertRaises(ValidationError):
            self.Settings.pb_save_section('zoho_sso', {'pb_zoho_sso_accounts_url': 'https://evil.example'}, in_place=True)
        self.Settings.pb_save_section('zoho_sso', {'pb_zoho_sso_accounts_url': 'https://accounts.zoho.eu'}, in_place=True)
        self.assertEqual(self.Settings.pb_read_section('zoho_sso')['pb_zoho_sso_accounts_url'], 'https://accounts.zoho.eu')

    def test_t2b_the_email_password_is_never_read_back(self):
        self.admin.company_id.pb_outgoing_mail_server_id = False
        PbSettings = self.env['pb.settings'].with_user(self.admin)
        sender = PbSettings.email_sender_save({'host': 'smtp.example.invalid', 'port': 465, 'security': 'ssl',
                                               'user': 'hr@example.invalid', 'password': _PASSWORD,
                                               'from': 'hr@example.invalid'})
        self.assertTrue(sender['exists'])
        self.assertFalse(sender['on'], 'a new sender starts switched off')
        self.assertTrue(sender['password_set'])
        self.assertNotIn(_PASSWORD, json.dumps(sender))
        self.assertNotIn(_PASSWORD, json.dumps(PbSettings.email_sender()))
        self.assertNotIn('password', {k for k in sender if k != 'password_set'})
        server = self.admin.company_id.pb_outgoing_mail_server_id
        self.assertEqual(server.smtp_pass, _PASSWORD)
        # one field at a time; a blank password keeps the saved one
        sender = PbSettings.email_sender_save({'port': 587, 'security': 'starttls', 'password': ''})
        self.assertEqual((sender['port'], sender['security']), (587, 'starttls'))
        self.assertEqual(server.smtp_pass, _PASSWORD)
        sender = PbSettings.email_sender_save({'on': True})
        self.assertTrue(sender['on'] and server.active)
        # the wizard's own checks still run
        with self.assertRaises(ValidationError):
            PbSettings.email_sender_save({'from': 'not an address'})
        with self.assertRaises(ValidationError):
            PbSettings.email_sender_save({'smtp_pass': 'x'})
        # no transient keeps the password
        self.assertFalse(self.env['pb.company.mail.settings'].search([('smtp_pass', '!=', False)]))
        # T1: the same rights pair as the pop-up
        with self.assertRaises(AccessError):
            self.env['pb.settings'].with_user(self.basic).email_sender()
        with self.assertRaises(AccessError):
            self.env['pb.settings'].with_user(self.basic).email_sender_save({'port': 25})

    # ------------------------------------------------------------------ T3
    def test_t3_branding_round_trip_and_the_logo_as_an_address(self):
        self._has('biz_debrand_brand_name', 'biz_debrand_loader_logo')
        self.assertIn('biz_debrand_loader_logo', NOT_READ)
        self.Settings.pb_save_section('branding', {'biz_debrand_brand_name': 'SF P6 Payroll',
                                                   'biz_debrand_theme_color': '#1565C0',
                                                   'biz_debrand_brand_website': 'https://sf-p6.example'})
        values = self.Settings.pb_read_section('branding')
        self.assertEqual(values['biz_debrand_brand_name'], 'SF P6 Payroll')
        self.assertEqual(values['biz_debrand_theme_color'], '#1565C0')
        self.assertEqual(values['biz_debrand_brand_website'], 'https://sf-p6.example')
        self.assertNotIn('biz_debrand_loader_logo', values)
        self.Settings.pb_save_section('branding', {'biz_debrand_loader_logo': _PNG})
        values = self.Settings.pb_read_section('branding')
        self.assertRegex(values['biz_debrand_loader_logo_url'], r'^/web/image/\d+$')
        self.assertNotIn(_PNG[:40], json.dumps(values))
        # what the step refuses
        with self.assertRaises(ValidationError):
            self.Settings.pb_save_section('branding', {'biz_debrand_theme_color': 'blue'}, in_place=True)
        with self.assertRaises(ValidationError):
            self.Settings.pb_save_section('branding', {'biz_debrand_brand_name': '  '}, in_place=True)


@tagged('post_install', '-at_install')
class TestInPlaceCompany(TransactionCase):
    """T4 — Your company changes the CURRENT company only (the company page's own guard)."""

    def test_t4_only_the_readers_own_company_changes(self):
        admin = self.env.ref('base.user_admin')
        other = self.env['res.company'].create({'name': 'SF P6 other company', 'vat': 'OTHER-1'})
        admin.company_ids = [(4, other.id)]
        own = admin.company_id
        Profile = self.env['pb.company.profile'].with_user(admin)
        vn = self.env.ref('base.vn')
        before = {'name': other.name, 'vat': other.vat, 'country_id': other.country_id.id}
        # even with the other company in the request's context
        Profile.with_context(allowed_company_ids=[other.id, own.id]).save(
            {'name': 'SF P6 Own Co', 'vat': '0312456789', 'country_id': vn.id, 'logo': _PNG})
        self.assertEqual((own.name, own.vat, own.country_id), ('SF P6 Own Co', '0312456789', vn))
        self.assertTrue(own.logo)
        self.assertEqual({'name': other.name, 'vat': other.vat, 'country_id': other.country_id.id}, before)
        # the page reads back a URL for the logo, never its bytes
        profile = Profile.profile()
        self.assertTrue(profile['logo_url'].startswith('/web/image/res.company/%s/logo' % own.id))
        self.assertNotIn(_PNG[:40], json.dumps(profile, default=str))
        # a plain user may not
        basic = new_test_user(self.env, login='sf_p6_co_basic', groups='base.group_user')
        with self.assertRaises(AccessError):
            self.env['pb.company.profile'].with_user(basic).save({'name': 'x'})
        # the P4 done rule follows the country (Your company)
        own.country_id = False
        self.assertNotIn('company', self.env['pb.settings'].with_user(admin).setup_progress(
            visible={'main': ['company']})['pages']['main']['done'])
        own.country_id = vn
        self.assertIn('company', self.env['pb.settings'].with_user(admin).setup_progress(
            visible={'main': ['company']})['pages']['main']['done'])


@tagged('post_install', '-at_install')
class TestInPlaceOvertime(TransactionCase):
    """T6 — Overtime ceilings, this company only, under the reader's own rights."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if 'pb.ot.ceiling' not in cls.env:
            raise SkipTest('Overtime ceilings not installed')
        cls.manager = new_test_user(cls.env, login='sf_p6_ot_manager',
                                    groups='base.group_user,hr_attendance.group_hr_attendance_manager')
        cls.officer = new_test_user(cls.env, login='sf_p6_ot_officer',
                                    groups='base.group_user,hr_attendance.group_hr_attendance_officer')
        cls.basic = new_test_user(cls.env, login='sf_p6_ot_basic', groups='base.group_user')
        cls.other = cls.env['res.company'].create({'name': 'SF P6 OT other'})
        Ceiling = cls.env['pb.ot.ceiling']
        Ceiling.search([('company_id', '!=', False)]).write({'active': False})
        cls.shared = Ceiling.search([('company_id', '=', False), ('active', '=', True)], limit=1) or Ceiling.create(
            {'name': 'shared', 'monthly_cap': 40, 'annual_cap': 200, 'daily_cap': 4})

    def test_t6_caps_for_this_company_only(self):
        PbSettings = self.env['pb.settings'].with_user(self.manager)
        answer = PbSettings.ot_ceiling()
        self.assertTrue(answer['can_write'])
        self.assertFalse(answer['own'])
        self.assertEqual(answer['caps']['monthly_cap'], self.shared.monthly_cap)
        shared_before = {f: self.shared[f] for f in ('monthly_cap', 'annual_cap', 'daily_cap')}
        answer = PbSettings.ot_ceiling_save({'monthly_cap': 30})
        self.assertTrue(answer['own'])
        self.assertEqual(answer['caps']['monthly_cap'], 30)
        self.assertEqual(answer['caps']['annual_cap'], shared_before['annual_cap'], 'copied from the shared caps')
        self.assertEqual(answer['defaults']['monthly_cap'], shared_before['monthly_cap'])
        self.assertEqual({f: self.shared[f] for f in shared_before}, shared_before, 'the shared caps never move')
        own = self.env['pb.ot.ceiling'].search([('company_id', '=', self.manager.company_id.id), ('active', '=', True)])
        self.assertEqual(len(own), 1)
        self.assertEqual(self.env['pb.ot.ceiling']._for_company(self.other).monthly_cap, shared_before['monthly_cap'])
        # a second change writes the same row
        PbSettings.ot_ceiling_save({'annual_cap': 150})
        self.assertEqual(len(self.env['pb.ot.ceiling'].search([('company_id', '=', self.manager.company_id.id)])), 1)
        # what is refused: negative hours, more hours than the period has, other fields
        for bad in ({'monthly_cap': -1}, {'daily_cap': 25}, {'weekly_cap': 200}, {'name': 'x'}, {'company_id': 1}):
            with self.assertRaises(ValidationError):
                PbSettings.ot_ceiling_save(bad)
        # the model has no legal-cap rule of its own (T6 "if the model has the rule"): nothing to refuse above it
        self.assertFalse([f for f in self.env['pb.ot.ceiling']._fields if 'legal' in f])

    def test_t6b_readers_without_the_right(self):
        answer = self.env['pb.settings'].with_user(self.officer).ot_ceiling()
        self.assertFalse(answer['can_write'])
        with self.assertRaises(AccessError):
            self.env['pb.settings'].with_user(self.officer).ot_ceiling_save({'monthly_cap': 10})
        with self.assertRaises(AccessError):
            self.env['pb.settings'].with_user(self.basic).ot_ceiling()


@tagged('post_install', '-at_install')
class TestInPlaceLeaveKinds(TransactionCase):
    """T8 — Kinds of leave, saved through the Kinds of leave screen's own server half."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if 'pb.leave.setup' not in cls.env:
            raise SkipTest('Kinds of leave not installed')
        cls.hr = new_test_user(cls.env, login='sf_p6_leave_hr', groups='base.group_user,hr.group_hr_manager')
        cls.reader = new_test_user(cls.env, login='sf_p6_leave_reader',
                                   groups='base.group_user,hr_holidays.group_hr_holidays_user')

    def test_t8_add_edit_switch_and_read_only(self):
        Setup = self.env['pb.leave.setup'].with_user(self.hr)
        kind = Setup.save_kind(0, {'name': 'SF P6 Study leave'})
        self.assertEqual(kind['state'], 'off', 'a new kind starts switched off')
        page = Setup.get_kinds_page({}, None, None, 0, 50)
        row = next((r for r in page['rows'] if r['id'] == kind['id']), None)
        if row:      # the list row carries what the step edits (P6)
            self.assertIn('days_per_year', row)
            self.assertIn('pay', row)
        kind = Setup.save_kind(kind['id'], {'name': 'SF P6 Study leave 2'})
        self.assertEqual(kind['name'], 'SF P6 Study leave 2')
        with self.assertRaises(UserError):
            Setup.set_active(kind['id'], True)      # its pay is not decided yet
        kind = Setup.save_kind(kind['id'], {'pay': 'paid', 'funding': 'employer'})
        kind = Setup.set_active(kind['id'], True)
        self.assertEqual(kind['state'], 'on')
        kind = Setup.set_active(kind['id'], False)   # archive, never delete
        self.assertEqual(kind['state'], 'off')
        self.assertTrue(self.env['hr.leave.type'].with_context(active_test=False).browse(kind['id']).exists())
        # a reader without the right: read-only rows, every save refused
        Reader = self.env['pb.leave.setup'].with_user(self.reader)
        self.assertFalse(Reader.get_board()['can_write'])
        self.assertTrue(Reader.get_kinds_page({}, None, None, 0, 50)['total'] >= 0)
        with self.assertRaises(AccessError):
            Reader.save_kind(kind['id'], {'name': 'x'})
        with self.assertRaises(AccessError):
            Reader.set_active(kind['id'], True)


@tagged('post_install', '-at_install')
class TestInPlaceStatic(TransactionCase):
    """T10 — the new words and code keep the product's rules."""

    def test_t10_words_icons_translations_and_refs(self):
        known = _icons()
        pot = _src('i18n/pb_settings.pot')
        vi = _po('pb_settings', 'vi_VN')
        js, xml = _src(_JS), _src(_XML)
        inline_js, inline_xml = _src('static/src/js/settings_inline.js'), _src('static/src/xml/settings_inline.xml')
        for rel, src in ((_JS, js), (_XML, xml), ('inline js', inline_js), ('inline xml', inline_xml)):
            self.assertNotRegex(src, '[\U0001F000-\U0001FAFF]', rel)
            for name in re.findall(r"""\b(?:icon|ic|gsIcon)\(\s*(?:[^,()]*\?\s*)?['"](\w+)""", src):
                self.assertIn(name, known, '%s: icon %s' % (rel, name))
            for name in re.findall(r"""\?\s*['"](\w+)['"]\s*:\s*['"](\w+)['"]\s*,\s*1[45]\)""", src):
                for icon in name:
                    self.assertIn(icon, known)
        texts = []
        for src in (js, inline_js):
            code = _code(src)
            for call in re.finditer(r'\b_t\(\s*(.)', code):
                self.assertIn(call[1], ('"', "'"), '_t needs a literal')
            texts += re.findall(r'\b_t\(\s*"((?:\\.|[^"\\])*)"', code)
        self.assertGreater(len(texts), 60)
        # the templates' own words (static text and .translate attributes)
        for src in (xml, inline_xml):
            clean = re.sub(r'<!--[\s\S]*?-->', '', src)
            self.assertNotRegex(clean, r'(?i)\bodoo\b')
            texts += re.findall(r'\w+\.translate="([^"]+)"', clean)
            texts += [t.strip() for t in re.findall(r'>([^<>{}]*[A-Za-z][^<>{}]*)<', clean) if t.strip()]
        for msg in texts:
            msg = msg.replace('&quot;', '\\"')
            self.assertNotRegex(msg, r'(?i)\bodoo\b')
            self.assertIn('msgid "%s"' % msg, pot, msg)
            self.assertIn('msgid "%s"' % msg, vi, 'vi_VN: ' + msg)
        # every INPLACE ref is a real step ref; every section a real, readable SECTIONS key
        words, same = _words()
        block = _block_after(_code(js), 'export const INPLACE = ')
        refs = re.findall(r'^\s{4}(?:"([^"]+)"|(\w+)):\s*\{\s*kind:\s*"(\w+)"(?:,\s*(?:section|list):\s*"(\w+)")?', block, re.M)
        # P6: 8, P7a: +13 lists, P7b: +15, P8a: +9 builders, P8b: +12 builders +4 tab steps -2 (Group and
        # Companies & Tenants moved from a list to tabs), P8c: +5 builders (Workflow Studio, Set up Workforce and
        # Attendance connectors, the last two with their main-page refs)
        self.assertEqual(len(refs), 64, block)
        for quoted, bare, kind, extra in refs:
            ref = quoted or bare
            self.assertTrue(ref in words or ref in same, 'INPLACE ref %s is no step' % ref)
            if kind in ('branding', 'zoho'):
                self.assertIn(extra, SECTIONS)
                self.assertIn(extra, INLINE_SECTIONS)
        # SF-R18 withdraws SF-R11: Zoho, Branding and Demo data are changed in place
        for ref in ('zoho_sso', 'branding', 'demo_data', 'company'):
            self.assertRegex(block, r'\b%s\b' % ref)
        # secrets: the client never asks for a saved password or secret back
        for src in (js, inline_js):
            self.assertNotIn('smtp_pass', src)
            self.assertNotRegex(src, r'pb_read_section[^\n]*secret')
        # every list save goes through the owning screen's own server half (LEAVESETUP P3: the kinds of leave list
        # moved into Leave set-up's step 3, where it still saves through `save_kind`; switching on is step 1's)
        for method in ('"save_job"', '"add_job"', '"set_job_active"'):
            self.assertIn(method, js)
        self.assertIn('"save_kind"', _pb_js('pb_leave_setup', 'static/src/js/leave_set_up_allowance.js'))


@tagged('post_install', '-at_install')
class TestBusinessMail(TransactionCase):
    def setUp(self):
        super().setUp()
        self.settings = self.env['pb.settings'].with_user(self.env.ref('base.user_admin'))
        self.company = self.settings.env.user.company_id.sudo()
        self.company.email = 'office@firm.org'
        self.company.pb_outgoing_mail_server_id = False
        self.Mail = self.env['mail.mail']
        self.address = 'person@firm.org'
        self.other = 'other@firm.org'
        self.settings.email_sender_save({'excluded': 'PERSON@firm.org, person@firm.org'})

    def test_admin_and_company(self):
        from odoo.addons.pb_settings.models.business_mail import excluded_addresses
        self.assertEqual(self.settings.email_sender()['excluded'], self.address)
        self.assertFalse(excluded_addresses(self.env['res.company'].create({'name': 'Demo other'})))
        for value in ['office@firm.org', 'a bad address', 'Name <person@firm.org>', 12]:
            with self.assertRaises(ValidationError):
                self.settings.email_sender_save({'excluded': value})
        other = new_test_user(self.env, login='mail_setting_employee', groups='base.group_user')
        with self.assertRaises(AccessError):
            self.settings.with_user(other).email_sender_save({'excluded': ''})
        self.assertFalse(self.settings.email_sender_save({'excluded': ''})['excluded'])

    def test_recipient_and_partner_filter(self):
        person = self.env['res.partner'].create({'name': 'Person', 'email': self.address})
        other = self.env['res.partner'].create({'name': 'Other', 'email': self.other})
        mixed = self.Mail.create({'subject': 'Demo', 'email_to': 'Person <PERSON@firm.org>, keep@firm.org',
                                  'email_cc': 'Person <person@firm.org>, second@firm.org',
                                  'recipient_ids': [(6, 0, [person.id, other.id])]})
        self.assertTrue(mixed._pb_filter_business_mail({self.address}))
        self.assertEqual(mixed.email_to, 'keep@firm.org')
        self.assertEqual(mixed.email_cc, 'second@firm.org')
        self.assertEqual(mixed.recipient_ids, other)
        for values in mixed._prepare_outgoing_list():
            self.assertNotIn(self.address, values['email_to_normalized'])
        skipped = self.Mail.create({'subject': 'Demo', 'recipient_ids': [(4, person.id)]})
        skipped.with_context(_pb_account_notice=True).send()
        self.assertEqual(skipped.state, 'cancel')

    def test_mixed_mail_transport(self):
        from unittest.mock import MagicMock, patch
        server = type(self.env['ir.mail_server'])
        mail = self.Mail.create({'subject': 'Demo', 'body_html': '<p>Welcome</p>',
                                 'email_from': self.address, 'reply_to': self.address,
                                 'email_to': self.address + ', ' + self.other})
        delivered = []

        def deliver(server, msg, **kwargs):
            delivered.append(msg)
            return '<demo@firm.org>'

        with patch.object(server, '_connect__', return_value=MagicMock()) as connect, \
                patch.object(server, 'send_email', deliver), \
                patch.object(server, '_disable_send', return_value=False):
            mail.send(raise_exception=True)
        self.assertEqual(mail.state, 'sent')
        self.assertNotIn(self.address, connect.call_args.kwargs['smtp_from'] or '')
        msg, = delivered
        self.assertEqual(str(msg['From']), 'office@firm.org')
        self.assertEqual(str(msg['Reply-To']), 'office@firm.org')
        self.assertEqual(str(msg['To']), self.other)

    def test_account_notices(self):
        from unittest.mock import patch
        user = new_test_user(self.env, login='mail_settings_account', email=self.address, groups='base.group_user')
        seen = []
        def capture(mails, *args, **kwargs):
            seen.extend(mails.mapped('email_to'))
            return True
        with patch.object(type(self.Mail), '_split_by_mail_configuration',
                          lambda mails: (capture(mails) and iter(()))):
            user._notify_security_setting_update('Security alert', 'Account changed')
            user._action_reset_password(signup_type='reset')
            if self.env.ref('auth_totp_mail.mail_template_totp_mail_code', raise_if_not_found=False):
                # No HTTP request in this transaction test. Only exercise email routing.
                with patch.object(type(user), '_totp_rate_limit'), patch.object(
                        type(user), '_get_totp_mail_code', return_value=('000000', 'one hour')):
                    user.sudo()._send_totp_mail_code()
                self.assertEqual(len(seen), 3)
            else:
                self.assertEqual(len(seen), 2)
        self.assertTrue(all(self.address in value for value in seen))
