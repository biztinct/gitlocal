# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""SETTINGSFLOW P8c — the last big screens inside Settings (design `SETTINGSFLOW_P8C_DESIGN.md`).

Workflow Studio (pb_lifecycle, an iframe app), Set up Workforce (pb_workforce_setup's SetupStudio, itself a
guided-studio shell) and Attendance connectors (the same studio opened on "Time clocks") are ordinary builder steps.
Each owning module changes only behind `props.inSettings`; the Settings page keeps the outer shell's rules away from
the inner shell (child-anchored slim list + a scoped give-back block), lets the Workforce studio own its keys while
mounted (`keys: "own"`), and runs the studio's step guards before any Settings move (`pbSettingsGuard`).
These tests read the code back out of the files.
"""
import re
from unittest import SkipTest

from odoo.tests import TransactionCase, tagged

from .test_settings import _code
from .test_settings_p8a import _other, _src
from .test_settings_studio import _block_after

_JS = 'static/src/js/settings_inplace.js'
_STUDIO_JS = 'static/src/js/settings_studio.js'
_SCSS = 'static/src/scss/settings_studio.scss'

_WFS_JS = 'static/src/js/setup_studio.js'
_WFS_XML = 'static/src/xml/setup_studio.xml'
_WFL_JS = 'static/src/js/workflow_studio.js'

#: the five P8c INPLACE lines, exactly
_LINES = [
    'workflow_studio: { kind: "builder", embed: "workflow_studio", more: false },',
    'workforce_workspace: { kind: "builder", embed: "workforce_setup", keys: "own", more: false },',
    '"workforce_workspace/setup": { kind: "builder", embed: "workforce_setup", keys: "own", more: false },',
    'attendance_connectors: { kind: "builder", embed: "workforce_setup", props: { startStep: "clocks" }, keys: "own", '
    'more: false },',
    '"attendance_connectors/attendance_connectors": { kind: "builder", embed: "workforce_setup", '
    'props: { startStep: "clocks" }, keys: "own", more: false },',
]

#: SetupStudio.initialStep before P8c: it must follow the new inside-Settings branch byte for byte
_OLD_INITIAL_STEP = '''        const keys = STEP_KEYS;
        const ctx = this.props.action?.context || {};
        const cur = router.current || {};
        const mine = [this.props.action?.id, this.props.action?.xml_id, this.props.action?.path, ACTION_XMLID]
            .filter(Boolean).map(String);
        if (cur.step && keys.includes(cur.step) && mine.includes(String(cur.action))) {
            return cur.step;
        }
        for (const asked of [ctx.pb_wfs_step, ctx.pb_setup_step, SECTION_STEP[ctx.pb_workspace_section]]) {
            if (asked && keys.includes(asked)) {
                return asked;
            }
        }
        return null;
    }'''

_SCSS_COMMENT = re.compile(r'//[^\n]*')


def _media(scss, query):
    """The body of the slim-list `@media` block that starts with `query` (brace matched)."""
    # (comments are stripped first, which leaves blank lines between the query and its first selector)
    at = re.search(re.escape(query) + r' \{\s*\.pbim\.pbgs\.pbsf\.pbsf--builder', scss).start()
    return _block_after(scss[at:], query)


@tagged('post_install', '-at_install')
class TestP8cStatic(TransactionCase):

    # ------------------------------------------------------------------ T3a: the steps and the finders
    def test_t3_steps_finders_and_no_imports(self):
        code = _code(_src())
        block = _block_after(code, 'export const INPLACE = ')
        for line in _LINES:
            self.assertIn('\n    %s\n' % line, block, line)
        finders = _block_after(code, 'const BUILDERS = ')
        self.assertIn('workforce_setup: () => clientAction("pb_workforce_setup_studio", '
                      '"pbsf-embed--tall pbsf-embed--studio"),', finders)
        self.assertIn('workflow_studio: () => clientAction("pb_workflow_studio", "pbsf-embed--tall pbsf-embed--frame"),',
                      finders)
        # never the old tag: pb_workforce_setup force-maps it, and without that module it is the old panel
        self.assertNotIn('"pb_workforce_setup"', finders)
        for rel in (_JS, _STUDIO_JS):
            for module in ('pb_workforce_setup', 'pb_lifecycle', 'pb_workforce_workspace', 'pb_clock'):
                self.assertNotIn('from "@%s/' % module, _src(rel), '%s imports %s' % (rel, module))

    # ------------------------------------------------------------------ T3a / T11: the CSS
    def test_t3_slim_list_is_child_anchored_and_the_studio_gets_its_values_back(self):
        scss = _src(_SCSS)
        bare = _SCSS_COMMENT.sub('', scss)   # comments hold quotes and backticks the brace matcher would follow
        for query in ('@media (min-width: 1040px)', '@media (max-width: 1039px)'):
            body = _media(bare, query)
            # every selector that names the Settings root's own shell parts reaches them as a CHILD chain
            for sel_list in re.findall(r'([^{};]+)\{', body):
                for sel in sel_list.split(','):
                    sel = ' '.join(sel.split())
                    for part in ('.pbgs-work', '.pbgs-steps', '.pbgs-side'):
                        for hit in re.finditer(re.escape(part) + r'(?![\w-])', sel):
                            self.assertEqual(sel[:hit.start()].rstrip()[-1:], '>', '%s: %s' % (query, sel))
        part = scss[scss.index('// P8c: the Workforce set-up studio'):]
        part = part[:part.index('\n}\n')]
        self.assertIn('.pbsf-embed--studio > .pbim.pbgs.pbws { height: 100%; }', part)
        self.assertIn('@media (min-width: 760px) {', part)
        self.assertIn('.pbsf-embed--studio > .pbim.pbgs.pbws > .pbgs-work { grid-template-columns: 210px minmax(0, 1fr); }',
                      part)
        self.assertNotIn(':has(', part)
        self.assertNotRegex(part, r'(?<![\w"])(?:min|max)\(', 'libsass: a bare min()/max() (SF14)')
        for rule in re.findall(r'\n\s+(\.[^{\n]*)\{', part):
            self.assertTrue(rule.startswith('.pbsf-embed--'), rule)
        self.assertIn('.pbsf-embed--frame { min-height: 602px; }', scss)
        # T11: the rail-scroll effect looks at the page's OWN rail only (never a nested studio's current step)
        studio = _code(_src(_STUDIO_JS))
        self.assertIn('querySelector(":scope > .pbgs-work > .pbgs-steps .pbgs-step.is-cur")', studio)
        self.assertNotIn('querySelector(".pbgs-steps .pbgs-step.is-cur")', studio)

    # ------------------------------------------------------------------ T8: keys
    def test_t8_the_workforce_studio_owns_its_keys_while_mounted(self):
        code = _code(_src())
        block = _block_after(code, 'export const INPLACE = ')
        lines = [ln for ln in block.splitlines() if 'keys: "own"' in ln]
        # LEAVESETUP P3: the leave step's Leave set-up page is the same kind of guest (two more lines)
        self.assertEqual(len(lines), 6, lines)
        for ln in block.splitlines():
            if 'embed: "workforce_setup"' in ln or 'embed: "leave_set_up"' in ln:
                self.assertIn('keys: "own"', ln)
            if 'embed: "workflow_studio"' in ln:
                self.assertNotIn('keys:', ln)
        studio = _code(_src(_STUDIO_JS))
        self.assertIn('inactive: () => this.ownKeys,', studio)
        own = _block_after(studio, '    get ownKeys() ')
        self.assertIn('spec.keys !== "own"', own)
        # only once the screen is drawn in its frame, and only for keys typed inside it or with nothing focused
        self.assertIn('querySelector(".pbsf-embed--studio")', own)
        self.assertIn('frame.querySelector(":scope > .pbim.pbgs")', own)
        self.assertIn('at === document.body', own)
        self.assertIn('frame.contains(at)', own)

    # ------------------------------------------------------------------ T9: guards
    def test_t9_settings_moves_run_the_screens_guards(self):
        studio = _code(_src(_STUDIO_JS))
        self.assertIn('useSubEnv({ pbSettingsGuard: (fn) => {', studio)
        self.assertIn('onLeaveStep: () => (this.leaveGuards.size ? this.runLeaveGuards() : true),', studio)
        mode = _block_after(studio, '    async setMode(mode) ')
        self.assertIn('if (this.leaveGuards.size && !(await this.runLeaveGuards())) return;', mode)
        self.assertLess(mode.index('runLeaveGuards'), mode.index('this.applyMode(mode);'))
        # every other Settings step change goes through the shell's `go` (which runs onLeaveStep)
        self.assertEqual(studio.count('this.studio.select('), 1)   # applyMode, behind setMode's guard
        try:
            wfs = _code(_other('pb_workforce_setup', _WFS_JS))
        except SkipTest:
            return
        self.assertIn('const off = this.env.pbSettingsGuard(() => this.runGuards());', wfs)
        self.assertIn('this.env.pbWorkforce.guard = guard;', wfs)

    # ------------------------------------------------------------------ T1 / T2 / T10: the Workforce studio
    def test_t1_t2_t10_workforce_studio_changes_only_inside_settings(self):
        try:
            raw = _other('pb_workforce_setup', _WFS_JS)
            xml = _other('pb_workforce_setup', _WFS_XML)
        except SkipTest:
            raise
        code = _code(raw)
        start = _block_after(code, '    initialStep() ')
        # inside Settings: the start value, else the kept step, never the address (returns before router.current)
        branch = start[:start.index('const keys = STEP_KEYS;')]
        self.assertIn('if (this.props.inSettings) {', branch)
        self.assertIn('if (STEP_KEYS.includes(this.props.startStep)) {', branch)
        self.assertIn('return STEP_KEYS.includes(kept) ? kept : null;', branch)
        self.assertNotIn('router', branch)
        self.assertLess(start.index('if (this.props.inSettings)'), start.index('router.current'))
        # and the own screen's body is byte-identical after it
        self.assertIn(_OLD_INITIAL_STEP, raw)
        self.assertIn('const SETTINGS_STEP_KEY = "pbws.settings.step";', code)
        keep = _block_after(code, '    keepSettingsStep(key) ')
        self.assertIn('if (!this.props.inSettings || this.props.startStep) {', keep)
        self.assertIn('onSelect: (key) => { this.state.step = key; this.keepSettingsStep(key); },', code)
        # T2: the action state is only ever touched optionally (absent inside Settings); no page name, no address
        self.assertEqual(code.count('updateActionState'), code.count('updateActionState?.('))
        for word in ('setDisplayName', 'router.pushState', 'router.replaceState'):
            self.assertNotIn(word, code)
        # every new piece hangs off `inSettings`
        self.assertIn('if (this.props.inSettings) {\n            // SETTINGSFLOW P8c, inside a Settings step', raw)
        # template: the crumb's bold title is the only change
        self.assertIn('<b t-if="!props.inSettings">Workforce setup</b>', xml)
        self.assertEqual(re.findall(r't-if="([^"]*inSettings[^"]*)"', xml), ['!props.inSettings'])

    # ------------------------------------------------------------------ T1 / T5 / T13: Workflow Studio
    def test_t1_t5_workflow_studio_inside_settings(self):
        raw = _other('pb_lifecycle', _WFL_JS)
        code = _code(raw)
        # the own screen's iframe key and query stay as they were
        self.assertIn('const q = new URLSearchParams({v: "wf2-p6e", company:', code)
        self.assertIn('q.set("settings", "1");', code)
        self.assertLess(code.index('if (this.props.inSettings) {'), code.index('q.set("settings", "1");'))
        # T5e: the only write to the action's context is behind the branch that returns for Settings / no action
        branch = code.index('(this.props.inSettings || !this.props.action)')
        write = code.index('this.props.action.context = {')
        self.assertLess(branch, write)
        between = code[branch:write]
        self.assertIn('return openHub(this.action, {tag: action.tag, context: action.context || {}, clearBreadcrumbs: false});',
                      between)
        self.assertNotIn('back:', between)
        self.assertEqual(code.count('this.props.action.context = {'), 1)
        # the hand-back: one shot, ten minutes, removed as soon as it is read
        self.assertIn('const SETTINGS_ORIGIN_KEY = "pbsf.wfs.origin";', code)
        self.assertIn('const SETTINGS_ORIGIN_MS = 10 * 60 * 1000;', code)
        take = _block_after(code, 'function takeSettingsOrigin() ')
        self.assertLess(take.index('removeItem(SETTINGS_ORIGIN_KEY)'), take.index('JSON.parse'))
        # T13: the home page's hero only; only app.js's cache key moved
        html = _other('pb_lifecycle', 'static/workflow/index.html')
        self.assertIn('<script src="app.js?v=sf-p8c"></script>', html)
        self.assertEqual(len(re.findall(r'\?v=sf-p8c', html)), 1)
        app = _other('pb_lifecycle', 'static/workflow/app.js')
        self.assertIn("const IN_SETTINGS=query.get('settings')==='1';", app)
        self.assertEqual(app.count('IN_SETTINGS'), 2)

    # ------------------------------------------------------------------ T6 / T6b: the shared shell
    def test_t6_shared_shell_untouched(self):
        for rel in ('static/src/js/guided_studio.js', 'static/src/xml/guided_studio.xml',
                    'static/src/scss/guided_studio.scss', 'static/src/js/parts.js'):
            src = _other('pb_guided_studio', rel)
            for word in ('pbsf', 'inSettings', 'ownKeys', 'pbSettingsGuard'):
                self.assertNotIn(word, src, '%s: %s' % (rel, word))
        # (its version is not pinned here: the shell moves on its own, SF40)

    def test_t6b_shell_modifier_rules_are_the_ones_given_back(self):
        scss = _SCSS_COMMENT.sub('', _other('pb_guided_studio', 'static/src/scss/guided_studio.scss'))
        targets = set()
        for rule in re.finditer(r'([^{};]*&\.pbgs--(?:index|wide|notop)[^{]*)\{', scss):
            for sel in rule.group(1).split(','):
                hit = re.search(r'&(?:\.pbgs--(?:index|wide|notop))+\s+\.pbgs-([\w-]+(?:\s+[a-z]+)?)\s*$', sel.strip())
                if hit:
                    targets.add(hit.group(1))
        self.assertEqual(targets, {'steps', 'rail-top', 'step', 'step small', 'step-t', 'side', 'work'},
                         'a new shell modifier rule: check the Workforce set-up studio inside Settings (SETTINGSFLOW P8c)')

    # ------------------------------------------------------------------ T7: no new words
    def test_t7_no_new_words(self):
        studio = _code(_src(_STUDIO_JS))
        for name in ('    get ownKeys() ', '    async runLeaveGuards() '):
            self.assertNotIn('_t(', _block_after(studio, name))
        code = _code(_src())
        block = _block_after(code, 'export const INPLACE = ')
        p8c = block[block.index('workflow_studio: {'):]
        self.assertNotIn('_t(', p8c)
        try:
            wfs = _code(_other('pb_workforce_setup', _WFS_JS))
            wfl = _code(_other('pb_lifecycle', _WFL_JS))
        except SkipTest:
            return
        self.assertNotIn('_t(', _block_after(wfs, '    keepSettingsStep(key) '))
        self.assertNotIn('_t(', _block_after(wfl, 'function takeSettingsOrigin() '))
