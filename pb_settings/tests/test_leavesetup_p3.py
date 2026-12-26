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

    def test_09_ready_strip_links_reach_the_step_through_the_guard(self):
        code = _js('static/src/js/settings_studio.js')
        xml = _pb_js('pb_settings', 'static/src/xml/settings_studio.xml')
        jump = code.split('    jump(step) {', 1)[1].split('\n    }', 1)[0]
        self.assertIn('this.state.query = "";', jump)
        self.assertIn('this.state.category = "all";', jump)
        self.assertIn('return this.studio.go(step.key);', jump)
        self.assertIn('this.jump(this.nextNeeded)', xml)
        self.assertIn('this.jump(row.step)', xml)
        self.assertIn('pageProgress and !live', xml)
