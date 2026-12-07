# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""SETTINGSFLOW P8b — the big screens inside Settings, part 3b (handover §3).

Formula Engine, Approvals, Integrations and Mapping, Documents, Insurance & Tax, Bank layouts, Group, Application
forms, Review forms, Form builder (Field library and the My Payobook page), Guided setup and Companies & Tenants are
the SAME screens shown inside their Settings step. Each screen got an additive "inside Settings" mode in its own
module, keyed on `props.inSettings` (SF67): its page title / back door is left out, the Mapping board does not take
the helper's place over, the guided setup never writes the address. Opened as a normal client action, every screen
draws exactly what it drew before (T1: each guarded element is still in the template, behind `!props.inSettings`
only). A step with several screens shows them as tabs (`kind: "tabs"`).
"""
import re
from unittest import SkipTest

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged

from .test_settings import _code, _pb_js
from .test_settings_p8a import _other, _src
from .test_settings_studio import _block_after

_JS = 'static/src/js/settings_inplace.js'
_STUDIO_JS = 'static/src/js/settings_studio.js'
_XML = 'static/src/xml/settings_inplace.xml'
_STUDIO_XML = 'static/src/xml/settings_studio.xml'
_SCSS = 'static/src/scss/settings_studio.scss'

#: INPLACE ref -> embed name (one screen per step)
_BUILDERS = {
    'formula': 'formula',
    'approvals': 'approvals',
    'documents': 'doc_studio',
    'documents/doc_studio': 'doc_studio',
    'statutory': 'statutory',
    'statutory/statutory': 'statutory',
    'bank_layouts': 'bank_layouts',
    'bank_layouts/bank_layouts': 'bank_layouts',
    'hiring/hiring_forms': 'hiring_forms',
    'reviews': 'review_forms',
    'reviews/review_forms': 'review_forms',
    'guided_setup': 'blueprint',
}

#: tab steps -> [(card, kind, embed or list)]
_TABS = {
    'integrations': [('integrations', 'builder', 'integrations'), ('mapping', 'builder', 'mapping')],
    'form_builder': [('form_builder', 'builder', 'field_library'), ('my_payobook_page', 'builder', 'page_builder')],
    'group': [('group', 'builder', 'group'), ('rates', 'list', 'rates')],
    'org': [('companies', 'list', 'companies'), ('tenants', 'builder', 'tenants')],
}

#: embed name -> the client action tag its finder looks up
_TAGS = {
    'formula': 'pb_formula_studio', 'approvals': 'pb_approval_matrix', 'integrations': 'pb_integrations',
    'mapping': 'pb_mapping_studio', 'doc_studio': 'pb_doc_studio', 'statutory': 'pb_statutory',
    'bank_layouts': 'pb_bank_layouts', 'group': 'pb_group', 'hiring_forms': 'pb_hiring_forms',
    'review_forms': 'pb_review_forms_studio', 'field_library': 'pb_form_library', 'page_builder': 'pb_page_builder',
    'blueprint': 'pb_blueprint', 'tenants': 'pb_tenants',
}

#: (module, template file, the element now behind `!props.inSettings`, a line that proves it is otherwise unchanged)
_GUARDED = [
    ('pb_approval_config', 'static/src/xml/matrix_room.xml',
     '<div t-if="!props.inSettings" class="pbim-hero-id">', '<h1 class="pbim-h1">Approval Matrix</h1>'),
    ('pb_integrations', 'static/src/xml/integrations.xml',
     '<div class="ppl-head">\n          <div t-if="!props.inSettings">', '<h1 class="pbim-h1">Integrations</h1>'),
    ('pb_formula_studio', 'static/src/xml/mapping_studio.xml',
     '<div t-if="!props.inSettings" class="pbms-brand">', '<span class="pbms-brand__t">Mapping</span>'),
    ('pb_doc_studio', 'static/src/xml/doc_studio.xml',
     '<div t-if="!props.inSettings" class="pbds-top">', '<h1>Documents</h1>'),
    ('pb_doc_studio', 'static/src/xml/doc_studio.xml',
     '<div t-if="!props.inSettings" class="pbds-hero-t">', '<span t-if="!props.inSettings" class="pbds-hero-ic"'),
    ('pb_statutory', 'static/src/xml/statutory.xml',
     '<div class="ppl-head">\n          <div t-if="!props.inSettings">', 'Statutory · Insurance &amp; Tax</h1>'),
    ('pb_pay_delivery', 'static/src/xml/bank_layouts.xml',
     '<div t-if="!props.inSettings" class="pbbl-hero-txt">', '<h1>Bank layouts</h1>'),
    ('pb_group', 'static/src/xml/group_room.xml',
     '<div t-if="!props.inSettings" class="grp-head-id">', '<h2 class="grp-h">Your group</h2>'),
    ('pb_hiring', 'static/src/xml/hiring_forms.xml',
     '<div t-if="!props.inSettings" class="pbhr-head-id">', '<h1 class="pbim-h1">Application forms</h1>'),
    ('pb_hiring', 'static/src/xml/hiring_forms.xml',
     '<button t-if="!props.inSettings" class="pbim-btn ghost" t-on-click="openSetup">', 'Back to Hiring set-up</button>'),
    ('pb_review_forms', 'static/src/xml/review_forms_studio.xml',
     '<div t-if="!props.inSettings" class="pbrf-st-head">', '<h2 class="pbrf-st-h">Review forms</h2>'),
    ('pb_form_studio', 'static/src/xml/field_library.xml',
     '<div t-if="!props.inSettings" class="pbfb-libtop">', '<h1>Form builder</h1>'),
    ('pb_form_studio', 'static/src/xml/field_library.xml',
     '<button t-if="!props.inSettings" type="button" class="pbfb-back"', '<span t-esc="backLabel"/>'),
    ('pb_form_studio_portal', 'static/src/xml/page_builder.xml',
     '<button t-if="!props.inSettings" type="button" class="pbfb-btn ghost icon" title="Close the page builder"',
     't-on-click="close">'),
    ('pb_tenants', 'static/src/xml/tenants.xml',
     '<div class="tnx-head">\n        <div t-if="!props.inSettings">', '<h1 class="pbim-h1">Tenant Mission Control</h1>'),
    ('pb_blueprint', 'static/src/xml/blueprint.xml',
     '<HubBackChip t-if="!props.inSettings" back="backChip"', '<header class="pbbp-top">'),
    ('pb_blueprint', 'static/src/xml/blueprint.xml',
     '<button t-if="created or !props.inSettings" class="pbim-btn outline pbim-btn-sm pbbp-saveclose"',
     't-on-click="saveAndClose">'),
]

#: (module, file) of every P8b screen: none may write the address bar, except the guided setup, which is guarded
_SCREEN_FILES = [
    ('pb_formula_studio', 'static/src/js/formula_studio.js'),
    ('pb_formula_studio', 'static/src/js/mapping/mapping_studio.js'),
    ('pb_approval_config', 'static/src/js/matrix_room.js'),
    ('pb_integrations', 'static/src/js/integrations.js'),
    ('pb_doc_studio', 'static/src/js/doc_studio.js'),
    ('pb_statutory', 'static/src/js/statutory.js'),
    ('pb_pay_delivery', 'static/src/js/bank_layouts.js'),
    ('pb_group', 'static/src/js/group_room.js'),
    ('pb_hiring', 'static/src/js/hiring_forms.js'),
    ('pb_review_forms', 'static/src/js/review_forms_studio.js'),
    ('pb_form_studio', 'static/src/js/field_library.js'),
    ('pb_form_studio_portal', 'static/src/js/page_builder.js'),
    ('pb_tenants', 'static/src/js/tenants.js'),
]


def _key(ref):
    return '"%s"' % ref if ('/' in ref or '.' in ref) else ref


@tagged('post_install', '-at_install')
class TestP8bStatic(TransactionCase):

    # ------------------------------------------------------------------ T1 / T2: the steps
    def test_t1_each_step_is_wired(self):
        code = _code(_src())
        block = _block_after(code, 'export const INPLACE = ')
        for ref, embed in _BUILDERS.items():
            self.assertRegex(block, r'\n\s{4}%s:\s*\{\s*kind:\s*"builder",\s*embed:\s*"%s"[^\n]*more:\s*false' % (
                re.escape(_key(ref)), embed), ref)
        for ref, tabs in _TABS.items():
            start = block.index('\n    %s: { kind: "tabs"' % ref)
            step = block[start:block.index('] },', start)]
            for card, kind, name in tabs:
                field = 'embed' if kind == 'builder' else 'list'
                self.assertRegex(step, r'card:\s*"%s"[^}]*?spec:\s*\{\s*kind:\s*"%s",\s*%s:\s*"%s",\s*card:\s*"%s"' % (
                    card, kind, field, name, card), '%s/%s' % (ref, card))
        # the old one-list specs of Group and Companies & Tenants are gone (no duplicate keys)
        self.assertNotIn('group: { kind: "list"', block)
        self.assertNotIn('org: { kind: "list"', block)
        finders = _block_after(code, 'const BUILDERS = ')
        for embed, tag in _TAGS.items():
            self.assertRegex(finders, r'\b%s: \(\) => clientAction\("%s"' % (embed, tag), embed)
        # found at run time, never imported
        for module in ('pb_formula_studio', 'pb_approval_config', 'pb_integrations', 'pb_doc_studio', 'pb_statutory',
                       'pb_pay_delivery', 'pb_group', 'pb_review_forms', 'pb_form_studio', 'pb_form_studio_portal',
                       'pb_blueprint', 'pb_tenants'):
            for rel in (_JS, _STUDIO_JS):
                self.assertNotIn('from "@%s/' % module, _src(rel), '%s imports %s' % (rel, module))

    def test_t1_tabs_are_steps_drawn_inside_the_step(self):
        code = _code(_src())
        self.assertIn('SettingsInPlace.components = { ...SettingsInPlace.components, SettingsInPlace };', code)
        tabs = _block_after(code, '    get tabs() ')
        # a tab whose card is missing, padlocked or refused is left out
        self.assertIn('if (!card || this.state.gone[t.id] || this.cardLocked(t.card)) return null;', tabs)
        gone = _block_after(code, '    tabGone(id) ')
        self.assertIn('if (!this.tabs.length) this.props.unavailable();', gone)
        load = _block_after(code, '    async load() ')
        self.assertIn('} else if (this.kind === "tabs") {', load)
        xml = _src(_XML)
        self.assertIn('<t t-if="props.place === \'main\' and kind === \'tabs\'">', xml)
        self.assertIn('<t t-elif="props.place === \'main\'">', xml)
        self.assertIn('spec="currentTab.spec"', xml)
        self.assertIn('bar="false"/>', xml)
        # Full screen opens the open tab's own card (the studio's door takes a card id)
        studio = _code(_src(_STUDIO_JS))
        full = _block_after(studio, '    fullScreen(step) ')
        self.assertIn('const pick = (id && cards.find((c) => c.id === id)) || card;', full)
        self.assertIn('lock.bind="lock"', _src(_STUDIO_XML))

    def test_t1_screens_unchanged_when_opened_on_their_own(self):
        for module, rel, guarded, kept in _GUARDED:
            try:
                xml = _other(module, rel)
            except SkipTest:
                continue
            self.assertIn(guarded, xml, '%s/%s' % (module, rel))
            self.assertIn(kept, xml, '%s/%s' % (module, rel))
            # the ONLY new condition is the Settings one (opened on its own, `inSettings` is undefined)
            for cond in re.findall(r't-if="([^"]*inSettings[^"]*)"', xml):
                self.assertIn(cond, ('!props.inSettings', 'created or !props.inSettings'), '%s/%s' % (module, rel))

    def test_t2_no_address_no_place_no_page_name(self):
        for module, rel in _SCREEN_FILES:
            try:
                src = _code(_other(module, rel))
            except SkipTest:
                continue
            for word in ('router.pushState', 'updateActionState', 'router.replaceState'):
                self.assertNotIn(word, src, '%s/%s: %s' % (module, rel, word))
        # the guided setup writes the address on its own screen only
        try:
            bp = _code(_other('pb_blueprint', 'static/src/js/blueprint.js'))
        except SkipTest:
            bp = ''
        if bp:
            remember = _block_after(bp, '    _rememberInUrl(configId) ')
            self.assertLess(remember.index('if (this.props.inSettings) return;'), remember.index('router.pushState(state);'))
        # the Mapping board leaves the helper's "where am I" to the Settings page
        try:
            mp = _code(_other('pb_formula_studio', 'static/src/js/mapping/mapping_studio.js'))
        except SkipTest:
            mp = ''
        if mp:
            place = _block_after(mp, '    _publishPlace() ')
            self.assertLess(place.index('if (this.props.inSettings) return;'), place.index('publishPlace(this, {'))
        # Insurance & Tax: a policy started from the step comes back to the step; opened on its own, as before
        try:
            sta = _code(_other('pb_statutory', 'static/src/js/statutory.js'))
            wiz = _code(_other('pb_statutory', 'static/src/js/statutory_wizards.js'))
        except SkipTest:
            sta = wiz = ''
        if sta:
            self.assertIn('this.props.inSettings ? { props: { backToCaller: true } } : {}', sta)
            self.assertIn('if (this.props.backToCaller && this.env.config && this.env.config.historyBack)', wiz)
            self.assertIn('this.action.doAction("pb_statutory.action_pb_statutory", { clearBreadcrumbs: true });', wiz)
        # page names: every screen is drawn inside SettingsEmbed, which neutralises setDisplayName (P8a)
        embed = _block_after(_code(_src()), 'export class SettingsEmbed extends Component ')
        self.assertIn('setDisplayName: () => {}', embed)

    # ------------------------------------------------------------------ T3
    def test_t3_tab_steps_slim_the_list_and_workbenches_get_a_frame(self):
        code = _code(_src())
        self.assertRegex(code, r'export const BUILDER_KINDS = \["builder", "tabs"\];')
        studio = _code(_src(_STUDIO_JS))
        self.assertIn('["embed", ...BUILDER_KINDS].includes(INPLACE[left.ref].kind)', studio)   # SF64 on leaving
        scss = _src(_SCSS)
        part = scss[scss.index('// P8b'):]
        self.assertIn('.pbsf-embed--tall {', part)
        self.assertIn('height: calc(100vh - 150px);', part)
        self.assertIn('.pbsf-embed--tall > .pbfb.pbfb-overlay { position: absolute; inset: 0; z-index: 1; }', part)
        self.assertIn('@media (min-width: 1101px)', part)
        self.assertNotIn(':has(', part)
        # the shell's `button { font: inherit; color: inherit }` (0,2,1) is answered one notch above it, (0,2,2),
        # and only inside a builder; never with a bare element selector that would reach the shell's own buttons
        self.assertIn('$pbsf-in: ":where(.pbsf-embed--builder) div.pbim";', scss)
        for line in scss.splitlines():
            if line.startswith('#{$pbsf-in}'):
                for sel in line.split(' { ', 1)[0].split(','):
                    if sel.strip():
                        self.assertIn('#{$pbsf-in}', sel, line)
        self.assertIn('#{$pbsf-in} button.pbim-btn { font-size: 13px; font-weight: 800; }', scss)
        self.assertNotRegex(part, r'(?<!")min\((?!220px, 60vw\)")', 'libsass: a bare min() (SF14)')
        # every P8b rule is scoped to a screen shown inside Settings
        for rule in re.findall(r'\n\s+(\.pbsf-embed[^{]*)\{', part):
            self.assertTrue(rule.startswith('.pbsf-embed--'), rule)

    # ------------------------------------------------------------------ T6
    def test_t6_shared_shell_untouched(self):
        for rel in ('static/src/js/guided_studio.js', 'static/src/xml/guided_studio.xml',
                    'static/src/scss/guided_studio.scss', 'static/src/js/parts.js'):
            src = _other('pb_guided_studio', rel)
            for word in ('pbsf', 'builder', 'pinned', 'tabbed'):
                self.assertNotIn(word, src, '%s: %s' % (rel, word))

    # ------------------------------------------------------------------ T7
    def test_t7_new_words_translated_and_never_the_old_name(self):
        pot = _src('i18n/pb_settings.pot')
        vi = _pb_js('pb_settings', 'i18n/vi_VN.po')
        for word in ('Field library',):
            self.assertNotRegex(word, r'(?i)\bodoo\b')
            for catalogue in (pot, vi):
                at = catalogue.index('msgid "%s"\n' % word)
                self.assertIn('#. odoo-javascript', catalogue[catalogue.rfind('#. module', 0, at):at], word)


@tagged('post_install', '-at_install')
class TestP8bReaders(TransactionCase):
    """T4 — a reader without a screen's role: its own server half refuses, so the screen inside the step draws its
    own sentence (never a broken page). The Settings step itself is only offered behind the same gate."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.plain = new_test_user(cls.env, login='sf_p8b_plain', groups='base.group_user')

    def test_t4_hiring_forms_refuse_a_plain_user(self):
        if 'pb.hiring' not in self.env or not hasattr(self.env['pb.hiring'], 'get_forms'):
            raise SkipTest('Application forms not installed')
        with self.assertRaises(AccessError):
            self.env['pb.hiring'].with_user(self.plain).get_forms()

    def test_t4_bank_layouts_refuse_a_plain_user(self):
        model = 'pb.bank.layout.studio'
        if model not in self.env:
            raise SkipTest('Bank layouts not installed')
        with self.assertRaises(AccessError):
            self.env[model].with_user(self.plain).set_other_name_policy('leave_out')
