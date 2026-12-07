# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""SETTINGSFLOW P4 — "First time": needed-first steps, Check and go live, the
post-migrate that keeps existing databases in Later on, and the email rule
SF-R13.

Every reading call is made as a real user (never the superuser): the data rules
are read under the reader's own rights (SF-R8).
"""
import os
import re
from datetime import date

from odoo.exceptions import AccessError, UserError
from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, new_test_user, tagged

from odoo.addons.pb_settings.models import setup_progress as progress_module
from .test_settings import _code, _icons, _pb_js


def _src(rel):
    return _pb_js('pb_settings', rel)


class _Base(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.basic = new_test_user(cls.env, login='sf_p4_basic', groups='base.group_user')
        cls.Param = cls.env['ir.config_parameter'].sudo()
        # start from a database with no flag at all
        cls.Param.search(['|', ('key', '=like', 'pb_settings.live%'),
                          ('key', '=like', 'pb_settings.confirmed.%')]).unlink()

    def _progress(self, user=None, **kw):
        return self.env['pb.settings'].with_user(user or self.admin).setup_progress(**kw)

    def _page(self, page, user=None, **kw):
        return self._progress(user, **kw)['pages'][page]


@tagged('post_install', '-at_install')
class TestSetupProgress(_Base):
    """T1, T2 — what is needed, and when it counts as done."""

    def test_t1_nothing_confirmed_then_confirm_and_undo(self):
        main = self._page('main')
        # The admin of this test database: every needed step whose rule they can read.
        self.assertLessEqual(set(main['needed']), set(progress_module.NEEDED['main']))
        self.assertIn('access', main['needed'], 'Access & delegation has no data rule: always on the page')
        self.assertEqual(main['confirmable'], ['access'])
        self.assertNotIn('access', main['done'])
        self.assertFalse(main['live'])
        # the order of the table
        order = [r for r in progress_module.NEEDED['main'] if r in main['needed']]
        self.assertEqual(main['needed'], order)
        Settings = self.env['pb.settings'].with_user(self.admin)
        Settings.confirm_step('access')
        self.assertIn('access', self._page('main')['done'])
        stamp = self.Param.get_param('pb_settings.confirmed.access')
        self.assertRegex(stamp, r'^%d\|\d{4}-\d\d-\d\d$' % self.admin.id)
        Settings.confirm_step('access', on=False)
        self.assertNotIn('access', self._page('main')['done'])
        self.assertFalse(self.Param.get_param('pb_settings.confirmed.access'))

    def test_t1b_a_company_nobody_named_is_not_done(self):
        company = self.env.company
        company.write({'name': 'My Company', 'country_id': False})
        self.assertNotIn('company', self._page('main')['done'])
        company.write({'name': 'SF P4 Farms', 'country_id': self.env.ref('base.vn').id})
        self.assertIn('company', self._page('main')['done'])

    def test_t1c_only_needed_steps_without_a_rule_can_be_confirmed(self):
        Settings = self.env['pb.settings'].with_user(self.admin)
        for ref in ('formula', 'company', 'email', 'no_such_ref', 42):
            with self.assertRaises(UserError, msg=ref):
                Settings.confirm_step(ref)

    def test_t1d_the_page_draws_what_it_shows(self):
        """`visible` = the refs the reader's page draws: nothing else is counted."""
        main = self._page('main', visible={'main': ['access', 'pay_run_review']})
        self.assertEqual(main['needed'], ['access'])
        # a menu the answer was not asked for is not answered
        self.assertEqual(set(self._progress(visible={'main': ['access']})['pages']), {'main'})

    def test_t2_data_rules_follow_the_records(self):
        Settings = self.env['pb.settings'].with_user(self.admin)
        checked = 0
        if 'hr.job' in self.env:
            self.env['hr.job'].search([]).write({'active': False})
            self.assertFalse(Settings._done_jobs())
            self.env['hr.job'].create({'name': 'SF P4 job'})
            self.assertTrue(Settings._done_jobs())
            checked += 1
        if 'hr.leave.type' in self.env:
            self.env['hr.leave.type'].search([]).write({'active': False})
            self.assertFalse(Settings._done_leave_kinds())
            self.env['hr.leave.type'].create({'name': 'SF P4 leave'})
            self.assertTrue(Settings._done_leave_kinds())
            checked += 1
        if 'pb.goal.cycle' in self.env:
            Cycle = self.env['pb.goal.cycle']
            self.env.cr.execute("UPDATE pb_goal_cycle SET state = 'closed' WHERE state = 'open'")
            Cycle.invalidate_model(['state'])
            self.assertFalse(Settings._done_goal_years())
            Cycle.create({'name': 'SF P4 goal year', 'company_id': self.env.company.id,
                          'date_start': date(2026, 1, 1), 'date_end': date(2026, 12, 31), 'state': 'open'})
            self.assertTrue(Settings._done_goal_years())
            checked += 1
        self.assertGreaterEqual(checked, 2, 'at least two of the three rules must be on a test database')
        # a rule whose page answer goes with it
        if 'hr.leave.type' in self.env:
            workforce = self._page('workforce', visible={'workforce': ['leave_kinds/leave_kinds']})
            self.assertEqual(workforce['done'], ['leave_kinds/leave_kinds'])

    def test_t2b_every_rule_names_a_needed_step(self):
        needed = progress_module.needed_refs()
        self.assertLessEqual(set(progress_module._RULES), needed)
        self.assertEqual(needed - set(progress_module._RULES), {'access'},
                         'only Access & delegation relies on "This is right"')
        for method in progress_module._RULES.values():
            self.assertTrue(hasattr(self.env['pb.settings'], method), method)


@tagged('post_install', '-at_install')
class TestGoLive(_Base):
    """T3, T4 — Go live / Finish, and who may press them."""

    def _user(self, login, groups, action=None):
        user = new_test_user(self.env, login=login, groups=groups)
        if action:
            user.action_id = self.env['ir.actions.actions'].browse(action.id)
        return user

    def test_t3_go_live_refuses_then_marks_and_moves_only_settings_admins(self):
        settings = self.env.ref('pb_settings.action_pb_settings_hub')
        home = (self.env.ref('pb_home_hub.action_pb_home_hub', raise_if_not_found=False)
                or self.env.ref('pb_dashboard.action_pb_dashboard', raise_if_not_found=False))
        if not home:
            self.skipTest('neither Home nor the dashboard is on this database')
        other = self.env['ir.actions.client'].create({'name': 'SF P4 other', 'tag': 'sf_p4_other'})
        admin_a = self._user('sf_p4_a', 'base.group_user,base.group_system', settings)
        admin_b = self._user('sf_p4_b', 'base.group_user,base.group_system', other)
        staff = self._user('sf_p4_c', 'base.group_user', settings)
        Settings = self.env['pb.settings'].with_user(self.admin)
        with self.assertRaises(UserError):
            Settings.go_live('main', visible=['access'])
        self.assertFalse(self.Param.get_param('pb_settings.live'))
        self.assertEqual(admin_a.action_id.id, settings.id)
        Settings.confirm_step('access')
        answer = Settings.go_live('main', visible=['access'])
        self.assertTrue(answer['live'])
        self.assertRegex(self.Param.get_param('pb_settings.live'), r'^%d\|' % self.admin.id)
        self.assertTrue(self._page('main')['live'])
        self.assertEqual(admin_a.action_id.id, home.id, 'an administrator who started on Settings now starts on Home')
        self.assertEqual(admin_b.action_id.id, other.id, 'another first screen is untouched')
        self.assertEqual(staff.action_id.id, settings.id, 'only administrators are moved')

    def test_t3b_a_menu_finishes_without_moving_anybody(self):
        Settings = self.env['pb.settings'].with_user(self.admin)
        answer = Settings.go_live('home', visible=[])
        self.assertEqual(answer['moved'], 0)
        self.assertTrue(self.Param.get_param('pb_settings.live.home'))
        self.assertTrue(self._page('home')['live'])
        self.assertFalse(self._page('main')['live'])
        with self.assertRaises(UserError):
            Settings.go_live('no_such_page')

    def test_t4_non_administrators_may_read_but_not_press(self):
        Settings = self.env['pb.settings'].with_user(self.basic)
        with self.assertRaises(AccessError):
            Settings.confirm_step('access')
        with self.assertRaises(AccessError):
            Settings.go_live('main', visible=[])
        answer = self._progress(self.basic, visible={'main': ['access']})
        self.assertFalse(answer['can_confirm'])
        self.assertEqual(answer['pages']['main']['needed'], ['access'])
        # without the page's list: only what the reader may read (a pay scheme is the
        # payroll team's; a basic user may not read it, so the step is not counted)
        main = self._page('main', self.basic)
        if 'hr.formula.config' in self.env:
            self.assertNotIn('formula', main['needed'])
            # and when their page shows it, it is listed as theirs NOT to check
            shown = self._page('main', self.basic, visible={'main': ['access', 'formula']})
            self.assertEqual(shown['skipped'], ['formula'])
        # a customer's own Tenant administrator (no platform permission) may press both
        role = self.env.ref('pb_vendor_access.role_tenant_administrator', raise_if_not_found=False)
        if role and role.sudo().membership_group_id:
            tenant_admin = new_test_user(self.env, login='sf_p4_tenant_admin', groups='base.group_user')
            tenant_admin.sudo().write({'group_ids': [(4, role.sudo().membership_group_id.id)]})
            if not tenant_admin.has_group('base.group_system'):
                Tenant = self.env['pb.settings'].with_user(tenant_admin)
                self.assertTrue(Tenant.setup_progress(visible={'main': ['access']})['can_confirm'])
                Tenant.confirm_step('access')
                self.assertIn('access', self._page('main')['done'])
                Tenant.go_live('home', visible=[])
                self.assertTrue(self.Param.get_param('pb_settings.live.home'))
                Tenant.confirm_step('access', on=False)
        # the page's own flag is read for everybody (the mode must be right for them too)
        self.Param.set_param('pb_settings.live', '1|2026-12-07')
        self.assertTrue(self._page('main', self.basic)['live'])


@tagged('post_install', '-at_install')
class TestMarkExistingLive(_Base):
    """T5 — the post-migrate."""

    def test_t5_an_existing_database_is_marked_live(self):
        self.Param.set_param('pb_tenants.template_db', 'sf_p4_somewhere_else')
        made = self.env['pb.settings']._mark_existing_live()
        self.assertIn('pb_settings.live', made)
        self.assertTrue(self.Param.get_param('pb_settings.live'))
        for key in self.env['pb.settings']._menus_installed():
            self.assertTrue(self.Param.get_param('pb_settings.live.%s' % key), key)
        self.assertTrue(self._page('main')['live'])
        # run again: nothing new
        self.assertEqual(self.env['pb.settings']._mark_existing_live(), [])

    def test_t5b_the_tenant_template_is_never_marked(self):
        self.Param.set_param('pb_tenants.template_db', self.env.cr.dbname)
        self.assertEqual(self.env['pb.settings']._mark_existing_live(), [])
        self.assertFalse(self.Param.get_param('pb_settings.live'))
        self.Param.set_param('pb_tenants.template_db', False)
        is_template, rule = self.env['pb.settings']._is_tenant_template()
        self.assertEqual(is_template, self.env.cr.dbname == 'payobook_template')
        self.assertIn('default template name', rule)

    def test_t5c_the_migration_calls_it_and_only_on_upgrade(self):
        path = os.path.join(get_module_path('pb_settings'), 'migrations', '19.0.1.13.0', 'post-migrate.py')
        src = open(path, encoding='utf-8').read()
        self.assertIn("env['pb.settings']._mark_existing_live()", src)
        self.assertRegex(src, r'if not version:\s*\n\s*return')
        manifest = _src('__manifest__.py')
        # SETTINGSFLOW P5 bumped the module past 1.13.0: the migration still sits
        # at or below the manifest version, so an upgrade from before P4 runs it.
        version = re.search(r"'version': '([\d.]+)'", manifest).group(1)
        self.assertGreaterEqual(tuple(map(int, version.split('.'))), (19, 0, 1, 13, 0))


@tagged('post_install', '-at_install')
class TestEmailRuleR13(TransactionCase):
    """T7 — SF-R13: amber when emails failed this week, unless the site is quiet."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.env['ir.mail_server'].search([]).write({'active': False})
        cls.admin.company_id.pb_outgoing_mail_server_id = False
        cls.Param = cls.env['ir.config_parameter'].sudo()
        cls.Param.set_param('pb_settings.email_quiet', False)
        # this week's real failures on the database copy are not this test's
        cls.env['mail.mail'].search([('state', '=', 'exception')]).unlink()

    def _rows(self):
        from unittest.mock import patch
        from odoo.tools import config
        with patch.dict(config.options, {'smtp_server': self.smtp}):
            return self.env['pb.settings'].with_user(self.admin).step_facts(['email'])['facts']['email']

    def _fail(self):
        self.env['mail.mail'].create({'subject': 'SF P4 T7', 'body_html': '<p>x</p>',
                                      'email_to': 'nobody@example.invalid', 'state': 'exception'})

    def test_t7_quiet_no_server_failures(self):
        self.smtp = 'localhost'
        self._fail()
        # not quiet, no server, failures: amber (payobook.com today)
        rows = self._rows()
        self.assertEqual(rows[0]['value'], 'Not set up here')
        self.assertIs(rows[0]['on'], False, 'the lead says "Email is off here"')
        warn = [r for r in rows if r.get('tone') == 'warn']
        self.assertEqual(len(warn), 1, rows)
        self.assertIn('failed this week', warn[0]['value'])
        # quiet (sudima, p0clone): "Off on purpose", never amber
        self.Param.set_param('pb_settings.email_quiet', '1')
        rows = self._rows()
        self.assertEqual(rows[0]['value'], 'Off on purpose')
        self.assertEqual(rows[0]['tone'], 'off')
        self.assertFalse([r for r in rows if r.get('tone') == 'warn'])

    def test_t7b_a_working_sender_warns_too_and_says_so(self):
        self.smtp = 'smtp.example.invalid'
        rows = self._rows()
        self.assertIs(rows[0]['on'], True, 'the lead stays "Works already"')
        self.assertFalse([r for r in rows if r.get('tone')])
        self._fail()
        self.assertEqual(len([r for r in self._rows() if r.get('tone') == 'warn']), 1)
        self.Param.set_param('pb_settings.email_quiet', '1')
        rows = self._rows()
        self.assertIs(rows[0]['on'], True)
        self.assertFalse([r for r in rows if r.get('tone') == 'warn'])


@tagged('post_install', '-at_install')
class TestFirstTimeStatic(TransactionCase):
    """T8 — the new words and code keep the product's static rules."""

    def test_t8_words_translations_icons(self):
        js = _src('static/src/js/settings_studio.js')
        xml = _src('static/src/xml/settings_studio.xml')
        pot = _src('i18n/pb_settings.pot')
        po = _src('i18n/vi_VN.po')
        known = _icons()
        for src in (js, xml):
            self.assertNotRegex(src, '[\U0001F000-\U0001FAFF]')
            for name in re.findall(r"""\b(?:icon|ic|gsIcon)\(\s*['"](\w+)""", src):
                self.assertIn(name, known, name)
        code = _code(js)
        words = re.findall(r'\b_t\(\s*"((?:\\.|[^"\\])*)"', code)
        for word in words + ["First time", "Later on", "This is right", "Change", "See every setting",
                             "Only an administrator can do this.", "How this page is shown"]:
            self.assertNotRegex(word, r'(?i)\bodoo\b')
            self.assertIn('msgid "%s"' % word, pot, word)
            self.assertIn('msgid "%s"' % word, po, word)
        for word in ("Check and go live", "Check and finish", "Go live now?", "Needed first · %(done)s of %(total)s",
                     # P6 (SF-R18): the sender is added on the step itself, so the lead says so
                     "Show %s more", "Fold away", "Email is off here. Add a sender below.", "%s is live"):
            self.assertIn(word, words)
        # the server's new words, and no vendor name in any of them
        server = _src('models/setup_progress.py') + _src('models/step_facts.py')
        for _quote, word in re.findall(r"""\.env\._\(\s*(['"])((?:\\.|(?!\1).)*)\1""", server):
            self.assertNotRegex(word, r'(?i)\bodoo\b')
            self.assertIn('msgid "%s"' % word.replace('"', '\\"'), pot, word)

    def test_t8b_the_mode_switch_is_per_page_and_the_shell_parts_are_used(self):
        js = _code(_src('static/src/js/settings_studio.js'))
        self.assertIn('`pbst.mode.${this.page}`', js)
        self.assertIn('window.sessionStorage.setItem(this.storageKey, mode)', js)
        self.assertIn('"pb.settings", "setup_progress"', js)
        self.assertIn('"pb.settings", "go_live"', js)
        self.assertIn('"pb.settings", "confirm_step"', js)
        xml = _src('static/src/xml/settings_studio.xml')
        for part in ('<GsDone ', '<GsRing ', 'fold="fold"', 'meter="meter"', 't-set-slot="primary"'):
            self.assertIn(part, xml)
        self.assertIn('page="\'main\'"', _src('static/src/xml/settings_hub.xml'))
        self.assertIn('page="props.workspace"', _src('static/src/xml/workspace_settings.xml'))
        # Learn's place contract is unchanged (SF12): the mode is not a lens
        hub = _code(_src('static/src/js/settings_hub.js'))
        place = hub.split('_publishPlace() {', 1)[1].split('\n    }', 1)[0]
        self.assertNotIn('mode', place)
