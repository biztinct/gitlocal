# -*- coding: utf-8 -*-
"""SETTINGSFLOW — fixes from the independent review of the in-place Settings
work (P6–P8b), 2026-12-08. One test per fix that can be checked from here;
the job archive fixes are tested in pb_org_structure, the shell's (number
typos, the row panel's Escape) in pb_guided_studio, the approval kind label
in pb_pay.
"""
import logging
import os
import re
from unittest import SkipTest
from unittest.mock import patch

from odoo.exceptions import AccessError, ValidationError
from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools.translate import PoFileReader

from .test_settings import _code, _pb_js

_JS = 'static/src/js/settings_inplace.js'


def _src(rel):
    return _pb_js('pb_settings', rel)


@tagged('post_install', '-at_install')
class TestReviewFixesServer(TransactionCase):

    # -------------------------------------------------- 1: How claims are paid, read gate
    def test_f1_claims_pay_refuses_a_portal_user_before_working_anything_out(self):
        if 'pb.expense.pay.setup' not in self.env:
            raise SkipTest('Expense claims not installed')
        portal = new_test_user(self.env, login='sf_fix_claims_portal', groups='base.group_portal')
        Setup = type(self.env['pb.expense.pay.setup'])
        with patch.object(Setup, 'default_get', autospec=True, side_effect=AssertionError('worked out')) as seen:
            with self.assertRaises(AccessError):
                self.env['pb.settings'].with_user(portal).claims_pay()
        self.assertFalse(seen.called, 'nothing is worked out for a caller the pop-up refuses')
        # an internal user still reads it (read-only without the pop-up's gate), as before
        basic = new_test_user(self.env, login='sf_fix_claims_basic', groups='base.group_user')
        self.assertFalse(self.env['pb.settings'].with_user(basic).claims_pay()['can_write'])

    # -------------------------------------------------- 2 / 8: Kinds of leave, Undo of Pay
    def _undo_payload(self, was, value):
        """What the list's Undo sends (settings_inplace.js LISTS.leave.save with `was`)."""
        vals = {'pay': value, 'funding': was['funding']}
        if was.get('pay_pct') is not None:
            vals['pay_pct'] = was['pay_pct']
        if was.get('employer_pct') is not None:
            vals['employer_pct'] = was['employer_pct']
        return vals

    def _list_row(self, Setup, kind_id):
        kind = self.env['hr.leave.type'].with_context(active_test=False).browse(kind_id)
        return Setup._row(kind)

    def test_f2_undo_of_a_pay_change_puts_back_who_pays_and_the_shares(self):
        if 'pb.leave.setup' not in self.env:
            raise SkipTest('Kinds of leave not installed')
        hr = new_test_user(self.env, login='sf_fix_leave_hr', groups='base.group_user,hr.group_hr_manager')
        Setup = self.env['pb.leave.setup'].with_user(hr)
        cases = (
            {'pay': 'paid', 'funding': 'external'},                                   # social insurance pays
            {'pay': 'paid', 'funding': 'mixed', 'employer_pct': 40},                  # the company pays 40%
            {'pay': 'partial', 'funding': 'employer', 'pay_pct': 60},                 # paid at 60%
        )
        for n, start in enumerate(cases):
            kind = Setup.save_kind(0, {'name': 'SF fix pay undo %s' % n})
            Setup.save_kind(kind['id'], start)
            was = self._list_row(Setup, kind['id'])
            self.assertIn('pay_pct', was)            # the list row carries both shares
            self.assertIn('employer_pct', was)
            # the person picks another Pay (what the list sends forward), then presses Undo
            new = 'unpaid' if start['pay'] != 'unpaid' else 'paid'
            Setup.save_kind(kind['id'], {'pay': new, 'funding': 'none' if new == 'unpaid' else 'employer'})
            Setup.save_kind(kind['id'], self._undo_payload(was, was['pay']))
            now = self._list_row(Setup, kind['id'])
            for key in ('pay', 'funding', 'pay_pct', 'employer_pct'):
                self.assertEqual(now[key], was[key], '%s: %s' % (start, key))
        # the screen code: Undo hands the adapter the row before the change, and the adapter sends its funding.
        # LEAVESETUP P3 moved the Kinds of leave list into Leave set-up's step 3 (pb_leave_setup): the same
        # adapter, now there; the Settings page's generic list Undo is unchanged.
        js = _code(_src(_JS))
        self.assertIn('const was = { ...row };', js)
        self.assertIn('apply(this.state.rows.find((r) => r.id === row.id) || row, before, was)', js)
        moved = _code(_pb_js('pb_leave_setup', 'static/src/js/leave_set_up_allowance.js'))
        self.assertIn('const was = { ...row };', moved)
        self.assertIn('saveKindCell(this.orm, now, key, before, was)', moved)
        self.assertIn('const vals = { pay: value, funding: was.funding };', moved)
        self.assertIn('vals.pay_pct = was.pct', moved)
        self.assertIn('vals.employer_pct = was.employerPct', moved)

    # -------------------------------------------------- 3: a new journey checklist starts switched off
    def test_f3_a_new_checklist_is_not_used_until_it_is_switched_on(self):
        if 'pb.journey.template' not in self.env:
            raise SkipTest('Journeys not installed')
        js = _code(_src(_JS))
        block = js.split('    journeys: ormList({', 1)[1].split('\n    }),', 1)[0]
        self.assertIn('create: (self, text) => ({ name: text, active: false, company_id: activeCompanyId() })', block)
        self.assertIn('switched off', block)
        # what that protects: the first switched-on checklist of a kind is the one new journeys use
        Template = self.env['pb.journey.template']
        company = self.env.company
        shipped = Template.create({'name': 'SF fix shipped probation', 'case_type': 'probation',
                                   'sequence': 30, 'company_id': company.id})
        new = Template.create({'name': 'SF fix new probation', 'case_type': 'probation', 'active': False,
                               'company_id': company.id})
        self.assertEqual(new.sequence, 10)
        picked = Template.pick_for('probation', company_id=company.id)
        self.assertNotEqual(picked, new)
        self.assertTrue(picked)
        self.assertTrue(shipped.exists())

    # -------------------------------------------------- 6: the full native form saves as before
    def test_f6_the_native_form_clears_the_zoho_secret_as_before(self):
        Settings = self.env['res.config.settings'].with_user(self.env.ref('base.user_admin'))
        if 'pb_zoho_sso_client_secret' not in Settings._fields:
            raise SkipTest('Zoho single sign-on not installed')
        params = self.env['ir.config_parameter'].sudo()
        Settings.pb_save_section('zoho_sso', {'pb_zoho_sso_client_secret': 'sf-fix-leaked-1'})
        self.assertEqual(params.get_param('pb_zoho_sso.client_secret'), 'sf-fix-leaked-1')
        # the Settings page's own box: an empty value keeps the saved secret
        Settings.pb_save_section('zoho_sso', {'pb_zoho_sso_client_secret': ''}, in_place=True)
        self.assertEqual(params.get_param('pb_zoho_sso.client_secret'), 'sf-fix-leaked-1')
        # the full native form (More options): clearing it removes it, as before the in-place work
        Settings.pb_save_section('zoho_sso', {'pb_zoho_sso_client_secret': False})
        self.assertFalse(params.get_param('pb_zoho_sso.client_secret'))
        # the page's checks apply to the page only
        if 'biz_debrand_theme_color' in Settings._fields:
            with self.assertRaises(ValidationError):
                Settings.pb_save_section('branding', {'biz_debrand_theme_color': 'blue'}, in_place=True)
        # the code: the page sends `in_place`, the native form does not
        studio = _code(_src('static/src/js/settings_studio.js'))
        self.assertIn('"pb_save_section", [section, changes], { in_place: true }', studio)
        native = _code(_src('static/src/js/native_settings.js'))
        self.assertNotIn('in_place', native)


@tagged('post_install', '-at_install')
class TestReviewFixesStatic(TransactionCase):

    # -------------------------------------------------- 4: every screen word reaches the browser in Vietnamese
    def test_f4_every_screen_word_is_in_the_vietnamese_browser_catalogue(self):
        texts = []
        for rel in (_JS, 'static/src/js/settings_inline.js'):
            texts += re.findall(r'\b_t\(\s*"((?:\\.|[^"\\])*)"', _code(_src(rel)))
        for rel in ('static/src/xml/settings_inplace.xml', 'static/src/xml/settings_inline.xml'):
            clean = re.sub(r'<!--[\s\S]*?-->', '', _src(rel))
            texts += re.findall(r'\w+\.translate="([^"]+)"', clean)
            texts += [t.strip() for t in re.findall(r'>([^<>{}]*[A-Za-z][^<>{}]*)<', clean) if t.strip()]
        texts = {t.replace('&quot;', '"').replace('\\"', '"') for t in texts}
        self.assertGreater(len(texts), 300)
        # read the way the browser's catalogue is built (the .pot merged in, odoo-javascript rows only)
        web = {}
        path = os.path.join(get_module_path('pb_settings'), 'i18n', 'vi_VN.po')
        logging.getLogger('odoo.tools.translate').disabled = True
        try:
            with open(path, 'rb') as fh:
                for row in PoFileReader(fh):
                    if row.get('type') == 'code' and row.get('value') and 'odoo-javascript' in row['comments']:
                        web[row['src']] = row['value']
        finally:
            logging.getLogger('odoo.tools.translate').disabled = False
        missing = sorted(texts - set(web))
        self.assertFalse(missing, 'shown in English to a Vietnamese reader: %s' % missing)

    # -------------------------------------------------- 9: Show more after Add
    def test_f9_show_more_counts_only_the_servers_rows(self):
        js = _code(_src(_JS))
        self.assertIn('this.addedIds = new Set();', js)
        self.assertIn('this.addedIds.add(row.id);', js)
        self.assertIn('const offset = this.state.rows.filter((r) => !this.addedIds.has(r.id)).length;', js)
        self.assertIn('this.state.total = page.rows.length ? page.total : this.state.rows.length;', js)
        self.assertNotIn('this.list.load(this, this.state.rows.length)', js)

    # -------------------------------------------------- 11: the loading-screen logo preview after a replacement
    def test_f11_a_replaced_loading_logo_is_fetched_again(self):
        js, xml = _code(_src(_JS)), _src('static/src/xml/settings_inplace.xml')
        self.assertIn('preview="loaderPreview"', xml)
        self.assertNotIn('preview="v.biz_debrand_loader_logo_url"', xml)
        self.assertIn('onCommit="(v) => this.saveLoaderLogo(v)"', xml)
        self.assertIn('unique=${this.state.pictureBump}', js)
        self.assertIn('if (ok) this.state.pictureBump = Date.now();', js)
