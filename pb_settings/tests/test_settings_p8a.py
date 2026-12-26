# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""SETTINGSFLOW P8a — the big screens inside Settings, part 3a (handover §3).

Pay scales, Journeys, Report definitions, Hiring set-up and Countries, Access & delegation, Navigation and Vendors
are the SAME screens shown inside their Settings step (`SettingsBuilder`, kind `builder`). These tests read the
code back out of the files (T1–T3, T6, T7) and ask the screens' own server halves as a reader without their role
(T4): the screen then draws its own refusal, the step never breaks.
"""
import re
from unittest import SkipTest

from odoo.exceptions import AccessError
from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, new_test_user, tagged

from .test_settings import _code, _pb_js
from .test_settings_studio import _block_after

_JS = 'static/src/js/settings_inplace.js'
_STUDIO_JS = 'static/src/js/settings_studio.js'
_XML = 'static/src/xml/settings_inplace.xml'
_STUDIO_XML = 'static/src/xml/settings_studio.xml'
_SCSS = 'static/src/scss/settings_studio.scss'

#: the builders P8a shows: INPLACE ref -> embed name
_BUILDERS = {
    'pb_pay_scales.action_pb_pay_scales': 'pay_scales',
    'journeys': 'journeys',
    'journeys/journeys': 'journeys',
    'report_builder': 'lens',
    'hiring/hiring_setup': 'hiring_setup',
    'hiring/hiring_rules': 'hiring_setup',
    'access': 'access',
    'nav': 'access',
    'vendors': 'vendors',
    # P8c
    'workflow_studio': 'workflow_studio',
    'workforce_workspace': 'workforce_setup',
    'workforce_workspace/setup': 'workforce_setup',
    'attendance_connectors': 'workforce_setup',
    'attendance_connectors/attendance_connectors': 'workforce_setup',
}

#: (module, file) of every screen shown inside a step: none of them may write the address bar
_SCREEN_FILES = [
    ('pb_pay_scales', 'static/src/js/scales_tab.js'),
    ('pb_lifecycle', 'static/src/js/journeys.js'),
    ('pb_report_builder', 'static/src/js/report_builder.js'),
    ('pb_hiring', 'static/src/js/hiring_setup.js'),
    ('pb_hiring', 'static/src/js/hiring_f2.js'),
    ('pb_hiring', 'static/src/js/hiring_p5.js'),
    ('pb_hiring', 'static/src/js/hiring_p6.js'),
    ('pb_hiring', 'static/src/js/hiring_p7.js'),
    ('pb_hiring', 'static/src/js/hiring_p8.js'),
    ('biz_access', 'static/src/js/access_board.js'),
    ('biz_access', 'static/src/js/access_studio.js'),
    ('pb_vendor_access', 'static/src/js/vendors_board.js'),
    # P8c (not setup_studio.js: its optional `updateActionState?.(` calls are checked by test_settings_p8c instead)
    ('pb_lifecycle', 'static/src/js/workflow_studio.js'),
]


def _src(rel=_JS):
    return _pb_js('pb_settings', rel)


def _other(module, rel):
    if not get_module_path(module, display_warning=False):
        raise SkipTest('%s is not in the addons path' % module)
    return _pb_js(module, rel)


@tagged('post_install', '-at_install')
class TestP8aStatic(TransactionCase):

    # ------------------------------------------------------------------ T1 / T2
    def test_t1_each_builder_step_is_wired(self):
        code = _code(_src())
        block = _block_after(code, 'export const INPLACE = ')
        for ref, embed in _BUILDERS.items():
            key = '"%s"' % ref if ('/' in ref or '.' in ref) else ref
            self.assertRegex(block, r'\n\s{4}%s:\s*\{\s*kind:\s*"builder",\s*embed:\s*"%s"[^\n]*more:\s*false' % (
                re.escape(key), embed), ref)
        finders = _block_after(code, 'const BUILDERS = ')
        for embed in set(_BUILDERS.values()):
            self.assertRegex(finders, r'\b%s:' % embed)
        # found at run time, never imported: pb_settings depends on none of these modules
        raw = _src()
        for module in ('pb_pay', 'pb_pay_scales', 'pb_lifecycle', 'pb_report_builder', 'pb_hiring', 'biz_access',
                       'pb_vendor_access', 'pb_insights_hub', 'pb_people_hub'):
            for rel in (_JS, _STUDIO_JS):
                self.assertNotIn('from "@%s/' % module, _src(rel), '%s imports %s' % (rel, module))
        for name in ('"pb_pay_tabs"', '"pb_journeys"', '"pb_access_board"', '"pb_vendors_board"', '"pb_settings_embed"'):
            self.assertIn(name, raw)

    def test_t2_builders_get_no_back_chip_no_page_name_no_address(self):
        code = _code(_src())
        find = _block_after(code, 'export function findBuilder(')
        # the hub-lens contract (embedded) and the Settings mode (inSettings), then the step's own start values
        self.assertRegex(find, r'embedded:\s*true,\s*inSettings:\s*true,\s*\.\.\.\(spec\.props')
        embed = _block_after(code, 'export class SettingsEmbed extends Component ')
        self.assertIn('breadcrumbs: []', embed)
        self.assertIn('setDisplayName: () => {}', embed)
        builder = _block_after(code, 'export class SettingsBuilder extends Component ')
        self.assertIn('onError(', builder)
        # built ONCE per step (a fresh props object every repaint would redraw the whole screen)
        load = _block_after(code, '    async load() ')
        # (P8b: a card with a padlock finds nothing, so the step goes back to facts + its padlock)
        self.assertIn('this.found = this.cardLocked(this.props.spec.card) ? null : findBuilder(this.props.spec, this.props.step);',
                      load)
        self.assertIn('if (!this.found) return this.props.unavailable();', load)
        # none of the screens writes the address bar or the action's own state
        for module, rel in _SCREEN_FILES:
            try:
                src = _code(_other(module, rel))
            except SkipTest:
                continue
            for word in ('router.pushState', 'updateActionState', 'router.replaceState'):
                self.assertNotIn(word, src, '%s/%s: %s' % (module, rel, word))

    def test_t1_builders_unchanged_when_opened_on_their_own(self):
        # Hiring set-up: the header and the page name are dropped ONLY inside Settings (`inSettings`), never for
        # the Hiring menu's own Set-up tab, which has always passed `embedded`
        xml = _other('pb_hiring', 'static/src/xml/hiring_setup.xml')
        self.assertIn('<div t-if="!props.inSettings" class="pbhr-head">', xml)
        self.assertIn('<h1 class="pbim-h1">Hiring set-up</h1>', xml)
        js = _other('pb_hiring', 'static/src/js/hiring_setup.js')
        self.assertIn('if (!this.props.inSettings && this.env.config && this.env.config.setDisplayName) {', js)
        self.assertRegex(js, r'registry\.category\("pb_settings_embed"\)\.add\("hiring_setup", \{ Component: PbHiringSetup \}\)')
        # Access board: the lens prop wins only when given; otherwise the action's context decides, as before
        board = _other('biz_access', 'static/src/js/access_board.js')
        self.assertIn('const asked = this.props.startLens || (this.props.action && this.props.action.context', board)
        studio = _other('biz_access', 'static/src/js/access_studio.js')
        self.assertIn('const asked = this.props.startLens || this.props.action?.context?.pb_lens;', studio)

    # ------------------------------------------------------------------ T3
    def test_t3_slim_list_only_for_builder_steps(self):
        code = _code(_src())
        # P8b added "tabs" (a step whose screens are tabs) to both lists
        self.assertRegex(code, r'export const BUILDER_KINDS = \["builder", "tabs"\];')
        self.assertRegex(code, r'export const WIDE_KINDS = \[[^\]]*"builder", "tabs"\];')
        studio = _code(_src(_STUDIO_JS))
        self.assertIn('get builderStep()', studio)
        self.assertIn('BUILDER_KINDS.includes(spec.kind)', studio)
        # the pin is remembered per browser and never needed: every storage call is guarded
        for call in re.finditer(r'window\.localStorage\.(?:get|set)Item\(PIN_KEY', studio):
            line_start = studio.rfind('\n', 0, call.start())
            self.assertIn('try {', studio[line_start:call.start()], 'unguarded storage call')
        xml = _src(_STUDIO_XML)
        self.assertIn("+ railClass +", xml)
        self.assertIn('<div t-if="builderStep" class="pbsf-pinrow">', xml)
        # leaving a builder step reads its facts again (SF64)
        self.assertIn('["embed", ...BUILDER_KINDS].includes(INPLACE[left.ref].kind)', studio)
        scss = _src(_SCSS)
        part = scss[scss.index('// SETTINGSFLOW P8a'):]
        self.assertIn('@media (min-width: 1040px)', part)
        self.assertIn('@media (max-width: 1039px)', part)
        self.assertIn('.pbgs-side { display: none; }', part)
        self.assertIn('grid-template-columns: 56px minmax(0, 1fr);', part)
        self.assertIn('grid-template-columns: 240px minmax(0, 1fr);', part)
        self.assertIn('width: 260px;', part)
        # every slim-list rule hangs off `.pbsf--builder`, which only a builder step adds (other steps untouched)
        # (P8b: only the two slim-list queries; P8b's own nested query is scoped to a screen inside Settings)
        for block in re.findall(r'@media \((?:min-width: 1040px|max-width: 1039px)\)[^{]*\{\s*([^{]+)\{', part):
            self.assertIn('.pbsf.pbsf--builder', block)
        self.assertNotRegex(part, r'(?<!")min\((?!220px, 60vw\)")', 'libsass: a bare min() (SF14)')

    # ------------------------------------------------------------------ T6
    def test_t6_shared_shell_untouched(self):
        for rel in ('static/src/js/guided_studio.js', 'static/src/xml/guided_studio.xml',
                    'static/src/scss/guided_studio.scss', 'static/src/js/parts.js'):
            src = _other('pb_guided_studio', rel)
            for word in ('pbsf', 'builder', 'pinned'):
                self.assertNotIn(word, src, '%s: %s' % (rel, word))

    # ------------------------------------------------------------------ T7
    def test_t7_new_words_translated_and_never_the_old_name(self):
        pot = _src('i18n/pb_settings.pot')
        vi = _pb_js('pb_settings', 'i18n/vi_VN.po')
        words = ['Full screen', 'This screen could not be shown inside Settings.', 'Open it full screen',
                 'Open this screen on its own, full screen', 'Shrink list', 'Keep list open',
                 'Shrink the list to icons', 'Keep the full list of settings open']
        for word in words:
            self.assertNotRegex(word, r'(?i)\bodoo\b')
            for catalogue in (pot, vi):
                at = catalogue.index('msgid "%s"\n' % word)
                self.assertIn('#. odoo-javascript', catalogue[catalogue.rfind('#. module', 0, at):at], word)


@tagged('post_install', '-at_install')
class TestP8aReaders(TransactionCase):
    """T4 — a reader without a screen's role: its own server half refuses or reads nothing, so the screen inside
    the step draws its own sentence (never a broken page). The Settings step is only offered behind the same gate."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.plain = new_test_user(cls.env, login='sf_p8a_plain', groups='base.group_user')

    def test_t4_hiring_setup_refuses_a_plain_user(self):
        if 'pb.hiring' not in self.env:
            raise SkipTest('Hiring not installed')
        with self.assertRaises(AccessError):
            self.env['pb.hiring'].with_user(self.plain).get_setup()

    def test_t4_pay_scales_read_nothing_for_a_plain_user(self):
        if 'pb.pay.scales' not in self.env:
            raise SkipTest('Pay scales not installed')
        answer = self.env['pb.pay.scales'].with_user(self.plain).get_scales()
        self.assertFalse(answer['allowed'])
        self.assertFalse(answer['can_write'])
        self.assertTrue(answer['reason'])
        self.assertNotRegex(answer['reason'], r'(?i)\bodoo\b')

    def test_t4_vendors_refuse_a_plain_user(self):
        if 'pb.vendors' not in self.env:
            raise SkipTest('Vendors not installed')
        with self.assertRaises(AccessError):
            self.env['pb.vendors'].with_user(self.plain).get_head()
