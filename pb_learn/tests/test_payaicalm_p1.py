# -*- coding: utf-8 -*-
"""Source checks for the PayAI window, guide panels and More menu."""
import os
import re
import shutil
import subprocess

from odoo.modules.module import get_module_path
from odoo.tests.common import TransactionCase, tagged

HERE = os.path.dirname(os.path.abspath(__file__))
MODULES = ('pb_learn', 'pb_payroll_ai_insights', 'pb_payai_actions')


def _read(module, rel):
    base = get_module_path(module)
    if not base:
        return None
    path = os.path.join(base, rel)
    if not os.path.exists(path):
        return None
    with open(path, encoding='utf-8') as fh:
        return fh.read()


def _code(src):
    """JS / XML / SCSS without comments: a word in a comment is not shipped."""
    src = re.sub(r'/\*.*?\*/', '', src, flags=re.S)
    src = re.sub(r'<!--.*?-->', '', src, flags=re.S)
    return re.sub(r'(?<![:"\'])//[^\n]*', '', src)


def _sources(module):
    """Every shipped JS / XML / SCSS file of a module (static/src)."""
    base = get_module_path(module)
    out = {}
    if not base:
        return out
    root = os.path.join(base, 'static', 'src')
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            if name.endswith(('.js', '.xml', '.scss')):
                path = os.path.join(dirpath, name)
                with open(path, encoding='utf-8') as fh:
                    out[os.path.relpath(path, base)] = fh.read()
    return out


@tagged('post_install', '-at_install', 'payaicalm')
class TestPayaiCalmP1(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.coach = _read('pb_learn', 'static/src/coach/coach.js')
        cls.coach_xml = _read('pb_learn', 'static/src/coach/coach.xml')
        cls.guide_scss = _read('pb_learn', 'static/src/coach/guide.scss')
        cls.coach_scss = _read('pb_learn', 'static/src/coach/coach.scss')

    def _header(self):
        xml = _code(self.coach_xml)
        return xml.split('<header class="lrn-dhead">', 1)[1].split('</header>', 1)[0]

    # ------------------------------------------------------------------ T00
    def test_00_the_calm_suite_runs_in_node(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed here; run pb_learn/tests/js/calm.test.mjs by hand.')
        version = subprocess.run([node, '--version'], capture_output=True, text=True,
                                 check=False).stdout.strip()
        major = re.match(r'v(\d+)', version)
        if not major or int(major.group(1)) < 18:
            self.skipTest('node %s is too old for the calm test (18+).' % version)
        root = os.path.dirname(get_module_path('pb_learn'))
        if not os.path.isdir(os.path.join(root, 'pb_hub')):
            self.skipTest('pb_hub is not beside pb_learn on this addons path')
        env = dict(os.environ, PB_SRC_ROOT=root)
        suites = ['calm.test.mjs']
        if os.path.isdir(os.path.join(root, 'pb_time_hub')):
            suites.append('guide_tab.test.mjs')      # PAYAI DESK P1
        for suite in suites:
            out = subprocess.run([node, os.path.join(HERE, 'js', suite)],
                                 capture_output=True, text=True, timeout=180, env=env, check=False)
            self.assertEqual(out.returncode, 0, out.stdout[-4000:] + out.stderr[-2000:])
            self.assertRegex(out.stdout, r'\d+ passed, 0 failed')

    # ------------------------------------------------------------------ T11
    def test_11_one_header_with_chat_controls(self):
        xml = _code(self.coach_xml)
        head = self._header()
        order = [head.index(part) for part in (
            'lrn-dmark', 'coachName', 'data-act="c-lpask"', 'data-act="c-clear"',
            'data-panel-open="past"', 'data-act="c-more"', 'data-act="c-close"',
        )]
        self.assertEqual(order, sorted(order))
        for removed in ('lrn-gask', 'lrn-dplace', 'lrn-gpill'):
            self.assertNotIn(removed, xml)
        self.assertIn('t-on-input="onGuideInput"', xml.split('<aside', 1)[0])
        self.assertIn('t-att-disabled="chatBusy or state.past.busy"', head)
        self.assertIn('t-if="chat"', head)

    # ------------------------------------------------------------------ T12
    def test_12_more_menu_language_and_dock(self):
        menu = self.coach.split('get menuHTML() {', 1)[1].split('\n    }\n', 1)[0]
        self.assertIn('data-act="c-lang" data-lang="${code}"', menu)
        self.assertIn('["en", "English"]', menu)
        self.assertIn('["vi", "Tiếng Việt"]', menu)
        self.assertIn('menuitemradio', menu)
        self.assertIn('data-act="c-gdock"', menu)
        self.assertIn('window.innerWidth >= DOCK_MIN_PX', menu)
        self.assertIn('this.guideOn', menu)
        # The language row comes first, Dock / Float next, then the old items
        # in their old order.
        at = [menu.index(s) for s in ('c-lang', 'c-gdock', 'c-readaloud', 'c-usevoice')]
        self.assertEqual(at, sorted(at))
        self.assertNotIn('data-act="c-clear"', menu)
        self.assertNotIn('data-act="c-practice"', menu)
        # Reading the reactive language subscribes the drawer (test_coach).
        self.assertIn('this.state.lang', menu)
        # Arrow keys walk every item, radio ones included.
        self.assertIn("[role^='menuitem']", self.coach.split('onMenuKey(ev) {', 1)[1].split('\n    }', 1)[0])

    # ------------------------------------------------------------------ T13
    def test_13_the_fold_is_gone(self):
        scss = _code(self.guide_scss + self.coach_scss)
        self.assertNotIn('.lrn-gask', scss)
        self.assertNotIn('--lrn-guide-max', scss)
        self.assertNotIn('lrn-convo', scss)
        for module in MODULES:
            for rel, src in _sources(module).items():
                code = _code(src)
                for name in ('c-gshow', 'gFolded', 'c-gsec', '_chatSent', 'pbLearnGuideShow', 'pbLearnGuideSec'):
                    self.assertNotIn(name, code, '%s still referenced in %s/%s' % (name, module, rel))

    # --------------------------------------------------------- safety rails
    def test_20_cards_go_through_the_one_renderer_and_the_access_filter(self):
        body = self.coach.split('get windowPanelBody() {', 1)[1].split('\n    }', 1)[0]
        for renderer in ('guideCardHTML', 'fieldsCardHTML', 'nowCardHTML'):
            self.assertIn(renderer, body)
        turn = self.coach.split('_guideTurnHTML(t) {', 1)[1].split('\n    }', 1)[0]
        self.assertIn('quietLineHTML', turn)
        panel = _read('pb_learn', 'static/src/coach/guide_panel.js')
        card = panel.split('export function guideCardHTML(', 1)[1].split('\n}\n', 1)[0]
        self.assertIn('dropAccess(guide)', card)
        self.assertNotIn('rpc_note_turn', self.coach)

    def test_21_no_brand_word_and_no_emoji_in_the_new_words(self):
        from .common import load_content
        chrome = load_content()['chrome']
        keys = [key for key in chrome if key.startswith(('window', 'past', 'chatClear'))]
        emoji = re.compile('[\U0001F300-\U0001FAFF☀-➿]')
        for key in keys:
            pair = chrome[key]
            for lang in ('en', 'vi'):
                self.assertTrue(pair[lang].strip(), '%s.%s is empty' % (key, lang))
                self.assertNotIn('odoo', pair[lang].lower(), key)
                self.assertFalse(emoji.search(pair[lang]), key)
