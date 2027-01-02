# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""SETTINGSFLOW P3 — small settings answered right on the Settings step.

T1–T6 call the server the way the page does (as a real user); T7 reads the
inline layer's words and code back out of the files.
"""
import logging
import re
import smtplib
from unittest.mock import MagicMock, patch

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools import config

from odoo.addons.pb_settings.models.native_sections import INLINE_SECTIONS, SECTIONS
from .test_settings import _code, _icons, _pb_js
from .test_settings_studio import _block_after, _words

_INLINE_JS = 'static/src/js/settings_inline.js'
_INLINE_XML = 'static/src/xml/settings_inline.xml'
_PASSWORD = 'sf-p3-never-shown-9137'


def _src(rel):
    return _pb_js('pb_settings', rel)


@tagged('post_install', '-at_install')
class TestInlineSections(TransactionCase):
    """T1–T4: read, save, rights and the person picker."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.other = cls.env['res.company'].create({'name': 'SF P3 other company'})
        cls.admin.company_ids = [(4, cls.other.id)]
        cls.Settings = cls.env['res.config.settings'].with_user(cls.admin)
        cls.basic = new_test_user(cls.env, login='sf_p3_basic', groups='base.group_user')

    def _has(self, *names):
        missing = [n for n in names if n not in self.Settings._fields]
        if missing:
            self.skipTest('optional module absent: %s' % missing)

    def _read(self, section, company=None):
        return self.Settings.with_company(company or self.admin.company_id).pb_read_section(section)

    # ------------------------------------------------------------------ T1
    def test_t1_read_returns_what_save_wrote_for_this_company_only(self):
        # SETTINGSFLOW P6 (SF-R18) adds Zoho single sign-on and Branding (tested in test_settings_inplace)
        self.assertEqual(set(INLINE_SECTIONS), {'attendance_approvals', 'pay_run_review', 'employee_self_service',
                                                'ask_hr', 'payai_can_act', 'zoho_sso', 'branding'})
        # attendance approvals: company fields
        self._has('pb_timesheet_payroll', 'pb_timesheet_block_run')
        other_before = self._read('attendance_approvals', self.other)
        self.Settings.pb_save_section('attendance_approvals', {'pb_timesheet_payroll': False, 'pb_timesheet_block_run': True})
        self.assertEqual(self._read('attendance_approvals'), {'pb_timesheet_payroll': False, 'pb_timesheet_block_run': True})
        self.assertEqual(self._read('attendance_approvals', self.other), other_before)
        self.Settings.pb_save_section('attendance_approvals', {'pb_timesheet_payroll': True, 'pb_timesheet_block_run': False})
        self.assertEqual(self._read('attendance_approvals'), {'pb_timesheet_payroll': True, 'pb_timesheet_block_run': False})

    def test_t1b_review_limit_round_trip(self):
        self._has('pb_review_change_pct')
        for value in (15, 0, 30):
            self.Settings.pb_save_section('pay_run_review', {'pb_review_change_pct': value})
            self.assertEqual(self._read('pay_run_review'), {'pb_review_change_pct': value})

    def test_t1c_self_service_round_trip_per_company(self):
        self._has('pb_ess_portal_clock', 'pb_me_project_time_enabled')
        other_before = self._read('employee_self_service', self.other)
        for clock, project in ((False, True), (True, False)):
            self.Settings.pb_save_section('employee_self_service',
                                          {'pb_ess_portal_clock': clock, 'pb_me_project_time_enabled': project})
            self.assertEqual(self._read('employee_self_service'),
                             {'pb_ess_portal_clock': clock, 'pb_me_project_time_enabled': project})
            self.assertEqual(self._read('employee_self_service', self.other), other_before)

    def test_t1d_ask_hr_owner_round_trip_per_company(self):
        self._has('pb_ask_hr_owner_id')
        hr = new_test_user(self.env, login='sf_p3_hr', groups='base.group_user', name='SF P3 Person')
        other_before = self._read('ask_hr', self.other)
        self.Settings.pb_save_section('ask_hr', {'pb_ask_hr_owner_id': hr.id})
        self.assertEqual(self._read('ask_hr'), {'pb_ask_hr_owner_id': {'id': hr.id, 'display_name': hr.display_name}})
        self.assertEqual(self._read('ask_hr', self.other), other_before)
        self.Settings.pb_save_section('ask_hr', {'pb_ask_hr_owner_id': False})
        self.assertEqual(self._read('ask_hr'), {'pb_ask_hr_owner_id': False})

    def test_t1e_payai_round_trip_per_company(self):
        self._has('payai_tier_look', 'payai_tier_prepare', 'payai_tier_decide', 'payai_voice_go_ahead')
        fields = SECTIONS['payai_can_act']
        other_before = {f: self.other[f] for f in fields}
        values = {'payai_tier_look': True, 'payai_tier_prepare': False, 'payai_tier_decide': True,
                  'payai_voice_go_ahead': False}
        self.Settings.pb_save_section('payai_can_act', values)
        self.assertEqual(self._read('payai_can_act'), values)
        self.assertEqual({f: self.other[f] for f in fields}, other_before)
        values = {f: not v for f, v in values.items()}
        self.Settings.pb_save_section('payai_can_act', values)
        self.assertEqual(self._read('payai_can_act'), values)

    def test_t1f_secret_sections_are_never_read_back(self):
        # SETTINGSFLOW P6: zoho_sso and branding are read now, without their secret / picture bytes
        # (test_settings_inplace T2, T3); anything that is not a section is still refused.
        for section in ('nope', 'demo_data', None, 7):
            with self.assertRaises(ValidationError):
                self.Settings.pb_read_section(section)

    # ------------------------------------------------------------------ T2
    def test_t2_non_administrators_are_refused(self):
        Settings = self.Settings.with_user(self.basic)
        with self.assertRaises(AccessError):
            Settings.pb_read_section('pay_run_review')
        with self.assertRaises(AccessError):
            Settings.pb_save_section('payai_can_act', {})
        with self.assertRaises(AccessError):
            self.env['pb.settings'].with_user(self.basic).askhr_people('Adm')
        with self.assertRaises(AccessError):
            self.env['pb.settings'].with_user(self.basic).email_test()
        # and the page's one call simply carries no values for them
        answer = self.env['pb.settings'].with_user(self.basic).step_facts([], sections=list(INLINE_SECTIONS))
        self.assertEqual(answer['values'], {})

    # ------------------------------------------------------------------ T3
    def test_t3_payai_save_takes_its_four_fields_on_this_company_only(self):
        self._has('payai_tier_decide')
        with self.assertRaises(ValidationError):
            self.Settings.pb_save_section('payai_can_act', {'pb_timesheet_block_run': True})
        with self.assertRaises(ValidationError):
            self.Settings.pb_save_section('payai_can_act', {'payai_tier_decide': True, 'module_crm': True})
        self.other.payai_tier_decide = False
        self.Settings.with_company(self.other).pb_save_section('payai_can_act', {'payai_tier_decide': True})
        self.assertTrue(self.other.payai_tier_decide)
        self.admin.company_id.payai_tier_decide = True
        self.Settings.pb_save_section('payai_can_act', {'payai_tier_decide': False})
        self.assertFalse(self.admin.company_id.payai_tier_decide)
        self.assertTrue(self.other.payai_tier_decide)

    # ------------------------------------------------------------------ T4
    def test_t4_people_are_active_internal_users_of_this_company(self):
        People = self.env['pb.settings'].with_user(self.admin)
        mine = [new_test_user(self.env, login='sf_p3_zq_%d' % n, groups='base.group_user', name='Zqx Person %02d' % n)
                for n in range(10)]
        gone = new_test_user(self.env, login='sf_p3_zq_gone', groups='base.group_user', name='Zqx Gone')
        gone.active = False
        portal = new_test_user(self.env, login='sf_p3_zq_portal', groups='base.group_portal', name='Zqx Portal')
        elsewhere = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Zqx Elsewhere', 'login': 'sf_p3_zq_else', 'company_id': self.other.id,
            'company_ids': [(6, 0, [self.other.id])], 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        found = People.askhr_people('Zqx')
        self.assertEqual(len(found), 8)
        ids = {p['id'] for p in found}
        self.assertLessEqual(ids, {u.id for u in mine})
        self.assertFalse(ids & {gone.id, portal.id, elsewhere.id})
        self.assertEqual(set(found[0]), {'id', 'name', 'avatar_url'})
        self.assertEqual(People.askhr_people('Z'), [], 'a search starts at two letters')
        self.assertEqual(People.askhr_people(None), [])
        # an owner from another company is refused by the existing validation
        self._has('pb_ask_hr_owner_id')
        with self.assertRaises(ValidationError):
            self.Settings.pb_save_section('ask_hr', {'pb_ask_hr_owner_id': elsewhere.id})


@tagged('post_install', '-at_install')
class TestInlineEmail(TransactionCase):
    """T5 (Send a test email to me) and T6 (the email warning rule, SF-R13 since P4)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.Mail = cls.env['ir.mail_server']
        cls.Mail.search([]).write({'active': False})
        cls.admin.company_id.pb_outgoing_mail_server_id = False
        cls.PbSettings = cls.env['pb.settings'].with_user(cls.admin)

    def _company_server(self, active=True):
        server = self.Mail.create({'name': 'SF P3 server', 'smtp_host': 'smtp.example.invalid', 'smtp_port': 465,
                                   'smtp_encryption': 'ssl', 'smtp_authentication': 'login',
                                   'smtp_user': 'hr@example.invalid', 'smtp_pass': _PASSWORD,
                                   'from_filter': 'hr@example.invalid', 'active': active})
        self.admin.company_id.pb_outgoing_mail_server_id = server
        return server

    def _test(self, connect=None):
        Model = type(self.Mail)
        with patch.object(Model, '_connect__', autospec=True, **(connect or {})), \
                self.assertLogs('odoo.addons.pb_settings', level='INFO') as logs:
            logging.getLogger('odoo.addons.pb_settings').info('sf p3 marker')
            result = self.PbSettings.email_test()
        return result, '\n'.join(logs.output)

    # ------------------------------------------------------------------ T5
    def test_t5_no_server_no_address_refused_and_sent(self):
        self.admin.email = 'admin.sf.p3@example.invalid'
        with patch.dict(config.options, {'smtp_server': 'localhost'}):
            result = self.PbSettings.email_test()
        self.assertEqual(result, {'ok': False, 'to': 'admin.sf.p3@example.invalid',
                                  'reason': 'no mail server is set up here'})
        self._company_server()
        result, logs = self._test({'side_effect': smtplib.SMTPConnectError(421, b'down')})
        self.assertFalse(result['ok'])
        self.assertEqual(result['reason'], 'the mail server did not answer')
        self.assertNotIn(_PASSWORD, repr(result) + logs)
        result, logs = self._test({'side_effect': smtplib.SMTPAuthenticationError(535, b'no')})
        self.assertEqual(result['reason'], 'the mail server refused the sign-in')
        self.assertNotIn(_PASSWORD, repr(result) + logs)
        result, logs = self._test({'side_effect': smtplib.SMTPSenderRefused(553, b'no', 'hr@example.invalid')})
        self.assertEqual(result['reason'], 'the mail server refused the sender address')
        session = MagicMock(from_filter=False, smtp_from=False)
        result, logs = self._test({'return_value': session})
        self.assertEqual(result, {'ok': True, 'to': 'admin.sf.p3@example.invalid', 'reason': ''})
        self.assertNotIn(_PASSWORD, repr(result) + logs)
        # no address on the user: said plainly, nothing tried
        self.admin.email = False
        with patch.object(type(self.Mail), '_connect__') as connect:
            result = self.PbSettings.email_test()
            connect.assert_not_called()
        self.assertEqual(result, {'ok': False, 'to': '', 'reason': 'Add an email address to your user first.'})

    # ------------------------------------------------------------------ T6
    def test_t6_failures_warn_unless_the_site_is_quiet(self):
        """SETTINGSFLOW P4 (SF-R13, replaces SF-R12): failures this week are amber with or without a
        server; only a site marked quiet (`pb_settings.email_quiet`) stays calm, "Off on purpose"."""
        self.env['mail.mail'].create({'subject': 'SF P3 T6', 'body_html': '<p>x</p>',
                                      'email_to': 'nobody@example.invalid', 'state': 'exception'})
        with patch.dict(config.options, {'smtp_server': 'localhost'}):
            rows = self.PbSettings.step_facts(['email'])['facts']['email']
        self.assertEqual(rows[0]['value'], 'Not set up here')
        self.assertEqual(rows[0]['tone'], 'off')
        self.assertEqual(len([r for r in rows if r.get('tone') == 'warn']), 1, rows)
        with patch.dict(config.options, {'smtp_server': ''}):
            rows = self.PbSettings.step_facts(['email'])['facts']['email']
        self.assertEqual(rows[0]['tone'], 'off')
        self.assertEqual(len([r for r in rows if r.get('tone') == 'warn']), 1, rows)
        # a quiet site: calm, whatever failed
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.email_quiet', '1')
        with patch.dict(config.options, {'smtp_server': 'localhost'}):
            rows = self.PbSettings.step_facts(['email'])['facts']['email']
        self.assertEqual(rows[0]['value'], 'Off on purpose')
        self.assertFalse([r for r in rows if r.get('tone') == 'warn'])
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.email_quiet', False)
        # a server named in the configuration file counts as a server
        with patch.dict(config.options, {'smtp_server': 'smtp.example.invalid'}):
            rows = self.PbSettings.step_facts(['email'])['facts']['email']
        self.assertTrue([r for r in rows if r.get('tone') == 'warn'], rows)
        # and so does an active server row
        self._company_server()
        with patch.dict(config.options, {'smtp_server': 'localhost'}):
            rows = self.PbSettings.step_facts(['email'])['facts']['email']
        self.assertEqual(rows[0]['value'], 'SF P3 server')
        self.assertEqual(rows[1]['value'], 'hr@example.invalid')
        warn = [r for r in rows if r.get('tone') == 'warn']
        self.assertEqual(len(warn), 1, rows)
        self.assertIn('failed this week', warn[0]['value'])
        self.assertNotIn(_PASSWORD, repr(rows))


@tagged('post_install', '-at_install')
class TestReviewPreviewAndMenus(TransactionCase):
    """The Pay run review picture and At a glance's menus (SF21)."""

    def test_review_preview_without_a_run_is_empty(self):
        Run = self.env['hr.payslip.run'] if 'hr.payslip.run' in self.env else None
        answer = self.env['pb.settings'].review_preview()
        if Run is None or not Run.search([('slip_ids', '!=', False)], limit=1):
            self.assertEqual(answer, {})
        else:
            self.assertEqual(set(answer), {'run', 'always', 'changes'})
            self.assertTrue(all(c >= 0 for c in answer['changes']))

    def test_review_limit_can_be_asked_without_saving(self):
        Run = self.env['hr.payslip.run'] if 'hr.payslip.run' in self.env else None
        if Run is None or not hasattr(Run, 'pb_review_change_pct'):
            self.skipTest('payslip review absent')
        self.assertEqual(Run.with_context(pb_review_pct=0).pb_review_change_pct(), 0.0)
        self.assertEqual(Run.with_context(pb_review_pct=12).pb_review_change_pct(), 12.0)
        saved = Run.pb_review_change_pct()
        self.assertEqual(Run.with_context(pb_review_pct=-3).pb_review_change_pct(), saved)
        self.assertEqual(Run.with_context(pb_review_pct='9').pb_review_change_pct(), saved)

    def test_sf21_a_menu_with_no_step_for_the_reader_gets_no_tile(self):
        hub = 'pb_settings.action_pb_settings_hub'
        basic = new_test_user(self.env, login='sf_p3_menus', groups='base.group_user')
        Facts = self.env['pb.settings']
        empty = {'cats': [], 'present': [], 'shortcuts': [], 'lens': False}
        self.assertFalse(Facts.step_facts([], hubs=[hub], menus={hub: empty})['hubs'][hub])
        self.assertTrue(Facts.step_facts([], hubs=[hub], menus={hub: dict(empty, lens=True)})['hubs'][hub])
        # a shortcut the reader may not use: no step for them, a step for the administrator
        short = dict(empty, shortcuts=[{'xmlid': hub, 'groups': ['base.group_system']}])
        self.assertTrue(Facts.step_facts([], hubs=[hub], menus={hub: short})['hubs'][hub])
        self.assertFalse(Facts.with_user(basic).step_facts([], hubs=[hub], menus={hub: short})['hubs'].get(hub))
        # a category card: its gate and its action both have to say yes
        cats = dict(empty, cats=[{'key': 'sfp3', 'groups': [], 'cards': [{'id': 'c', 'xmlid': hub, 'needs': [hub]}]}],
                    present=[hub])
        self.assertTrue(Facts.step_facts([], hubs=[hub], menus={hub: cats})['hubs'][hub])
        gone = dict(empty, cats=[{'key': 'sfp3', 'groups': [], 'cards': [{'id': 'c', 'needs': ['nope.gone']}]}])
        self.assertFalse(Facts.step_facts([], hubs=[hub], menus={hub: gone})['hubs'][hub])
        # without `menus` the P2 answer is unchanged
        self.assertTrue(Facts.step_facts([], hubs=[hub])['hubs'][hub])


@tagged('post_install', '-at_install')
class TestSettingsInlineStatic(TransactionCase):
    """T7 — the inline layer's words and code keep the product's rules."""

    def test_t7_words_icons_translations_and_refs(self):
        known = _icons()
        pot = _src('i18n/pb_settings.pot')
        js, xml = _src(_INLINE_JS), _src(_INLINE_XML)
        for rel, src in ((_INLINE_JS, js), (_INLINE_XML, xml)):
            self.assertNotRegex(src, '[\U0001F000-\U0001FAFF]', rel)
            for name in re.findall(r"""\b(?:icon|ic|gsIcon)\(\s*(?:[^,()]*\?\s*)?['"](\w+)""", src):
                self.assertIn(name, known, '%s: icon %s' % (rel, name))
            for name in re.findall(r"""['"](\w+)['"]\s*:\s*['"](?:send|loader)""", src):
                self.assertIn(name, known)
        code = _code(js)
        for call in re.finditer(r'\b_t\(\s*(.)', code):
            self.assertIn(call[1], ('"', "'"), '_t needs a literal')
        texts = re.findall(r'\b_t\(\s*"((?:\\.|[^"\\])*)"', code)
        self.assertGreater(len(texts), 30)
        for msg in texts:
            self.assertNotRegex(msg, r'(?i)\bodoo\b')
            self.assertIn('msgid "%s"' % msg, pot, msg)
        # the template's own words
        for msg in ("Send a test email to me", "Mark a payslip when take-home pay moves more than", "0 = off",
                    "Pay reads approved weeks only", "Stop a pay run while weeks wait", "Clock in and out",
                    "Record project time", "New questions go to", "Pick a person, or choose the HR team queue",
                    "Payslips marked Need review", "When is my contract renewed?", "Book Friday off for me",
                    "Example", "Unapproved weeks are left out of pay", "Pay reads every recorded hour"):
            self.assertIn(msg, xml)
            self.assertIn('msgid "%s"' % msg, pot, msg)
        self.assertNotRegex(re.sub(r'<!--[\s\S]*?-->', '', xml), r'(?i)\bodoo\b')
        # every INLINE ref is a real step ref, every section a real SECTIONS key
        words, same = _words()
        block = _block_after(code, 'export const INLINE = ')
        refs = re.findall(r'^\s{4}(?:"([^"]+)"|(\w+)):\s*\{\s*section:\s*"(\w*)"', block, re.M)
        self.assertEqual(len(refs), 8, block)
        for quoted, bare, section in refs:
            ref = quoted or bare
            self.assertTrue(ref in words or ref in same, 'INLINE ref %s is no step' % ref)
            if section:
                self.assertIn(section, SECTIONS)
                self.assertIn(section, INLINE_SECTIONS)
            else:
                self.assertEqual(ref, 'email', 'only Outgoing email saves nothing')
        # SF-R11 is withdrawn by SF-R18 (P6): Zoho, Branding and Demo data are changed in place, by
        # settings_inplace.js (test_settings_inplace T10), not by this P3 layer
        for ref in ('zoho_sso', 'branding', 'demo_data'):
            self.assertNotRegex(block, r'\b%s\b' % ref)
        # every save goes through the one seam, with Undo
        studio = _code(_src('static/src/js/settings_studio.js'))
        self.assertIn('"pb_save_section", [section, changes]', studio)
        self.assertIn('label: _t("Undo")', studio)
        self.assertNotIn('smtp_pass', js + xml + studio)
