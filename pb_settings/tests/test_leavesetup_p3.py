# -*- coding: utf-8 -*-
"""LEAVESETUP P3 — tests 8 and 9 (the Settings page's side of Leave set-up).

8: Workforce › Settings' leave step shows the Leave set-up page in place: a
builder step found through the actions registry (pb_settings never imports
pb_leave_setup and does not depend on it), the old kinds list is gone, the
step says what it is now.
9: the "is set up" card's links reach their step. pb_settings has no JS test
runner of its own (no hoot precedent here), so this is read from the code; the
browser walk clicks it (LEAVESETUP_P3_REPORT §4).
"""
import ast
import os
import re

from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged

from .test_settings import _code, _pb_js
from .test_settings_studio import _block_after


def _js(rel):
    return _code(_pb_js('pb_settings', rel))


@tagged('post_install', '-at_install')
class TestLeaveSetUpInSettings(TransactionCase):

    def test_08_the_leave_step_is_leave_set_up(self):
        code = _js('static/src/js/settings_inplace.js')
        inplace = _block_after(code, 'export const INPLACE = ')
        for ref in ('leave_kinds', '"leave_kinds/leave_kinds"'):
            self.assertIn('%s: { kind: "builder", embed: "leave_set_up", keys: "own", more: false }' % ref, inplace)
        builders = _block_after(code, 'const BUILDERS = ')
        self.assertIn('leave_set_up: () => clientAction("pb_leave_set_up", "pbsf-embed--tall pbsf-embed--studio")',
                      builders)
        # the old kinds list is gone: no adapter, no row shaper, no second set of save_kind calls
        lists = _block_after(code, 'export const LISTS = ')
        self.assertNotRegex(lists, r'(?m)^\s{4}leave:\s*\{')
        self.assertNotIn('function leaveRow(', code)
        self.assertNotIn('pb.leave.setup', code)
        # the step's words
        studio = _js('static/src/js/settings_studio.js')
        self.assertIn('"leave_kinds/leave_kinds": W(_t("How is leave set up?"), '
                      '_t("Kinds, who approves, allowance and holidays — one page.")', studio)
        self.assertNotIn('Which kinds of leave do people take?', studio)
        # soft lookup only: no import of pb_leave_setup anywhere in pb_settings, not a dependency
        root = get_module_path('pb_settings')
        for folder, _dirs, files in os.walk(os.path.join(root, 'static')):
            for name in files:
                if name.endswith('.js'):
                    with open(os.path.join(folder, name), encoding='utf-8') as fh:
                        self.assertNotIn('@pb_leave_setup', fh.read(), name)
        with open(os.path.join(root, '__manifest__.py'), encoding='utf-8') as fh:
            manifest = ast.literal_eval(fh.read())
        self.assertNotIn('pb_leave_setup', manifest['depends'])
        # the screen is registered under the tag the finder asks for, and knows it is inside Settings
        screen = _pb_js('pb_leave_setup', 'static/src/js/leave_set_up.js')
        self.assertIn('registry.category("actions").add("pb_leave_set_up", PbLeaveSetUp);', screen)
        self.assertIn('get inSettings() { return Boolean(this.props.inSettings); }', screen)
        page = _pb_js('pb_leave_setup', 'static/src/xml/leave_set_up.xml')
        self.assertRegex(page, r'<GuidedStudio [^>]*top="!inSettings"')
        # the step is still "done" the way it was (setup_progress unchanged)
        self.assertIn('def _done_leave_kinds', _pb_js('pb_settings', 'models/setup_progress.py'))

    def test_09_the_is_set_up_card_links_reach_their_step(self):
        code = _js('static/src/js/settings_studio.js')
        # the card is drawn only while it has not been left for a step ...
        self.assertIn('get doneCard() { return this.firstTime && this.live && !this.state.doneSeen; }', code)
        # ... a link leaves it first, then goes to the step (the same jump the side card's links use) ...
        jump = code[code.index('    jump(step) {'):]
        jump = jump[:jump.index('\n    }\n') + 6]
        self.assertLess(jump.index('this.state.doneSeen = true'), jump.index('return this.studio.go(step.key)'))
        # ... and it comes back on Check and finish, or when First time is chosen again
        self.assertIn('if (key === "finish") this.state.doneSeen = false;', code)
        apply = code[code.index('    applyMode(mode, initial = false) {'):]
        self.assertIn('this.state.doneSeen = false;', apply[:apply.index('\n    }\n')])
        # every link under THIS AREA and on the card goes through `jump`
        xml = _pb_js('pb_settings', 'static/src/xml/settings_studio.xml')
        side = xml[xml.index('<t t-set-slot="facts">'):xml.index('<t t-set-slot="example">')]
        self.assertEqual(len(re.findall(r't-on-click="\(\) => this\.jump\(', side)), 2)
        # First time's footer (Back / Next) is there once the card is left
        self.assertIn('footer="firstTime and !doneCard"', xml)
