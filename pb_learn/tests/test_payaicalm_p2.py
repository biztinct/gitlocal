# -*- coding: utf-8 -*-
"""PAYAI CALM P2 — the calm details, asserted on the shipped source.

The behaviour runs in node (`tests/js/calm2.test.mjs`, test_00 below: the
Earlier fold, the suggestion row, the moved-screen block, the given name, the
words). These are the static facts that must stay true whatever a later edit
does:

  T8   the PayAI command cards' styles have no gradient; none of the files
       this phase touched shows the word "Odoo" to a user;
  T3   the suggestion row is drawn by the one pure renderer, which never
       offers the Screen guide (`c-guide`) or Explain (`c-explain`) — owner
       decision D3 — in either stream;
  C9   the chat hears the Earlier fold and a lesson in front through its
       `place` prop; C2 the pill is a declared `data-act`.

Source-only apart from test_00 (node): nothing here touches the database.
"""
import os
import re
import shutil
import subprocess

from odoo.modules.module import get_module_path
from odoo.tests.common import TransactionCase, tagged

from .test_payaicalm_p1 import _code, _read

HERE = os.path.dirname(os.path.abspath(__file__))

# Every file this phase changed, as (module, path). The brand check reads the
# user-visible parts of each (strings, not identifiers or comments).
TOUCHED = (
    ('pb_learn', 'static/src/coach/coach.js'),
    ('pb_learn', 'static/src/coach/coach.xml'),
    ('pb_learn', 'static/src/coach/guide_panel.js'),
    ('pb_learn', 'static/src/coach/guide.scss'),
    ('pb_payroll_ai_insights', 'static/src/components/ai_insight_chat/ai_insight_chat.js'),
    ('pb_payroll_ai_insights', 'static/src/components/ai_insight_chat/ai_insight_chat.xml'),
    ('pb_payai_actions', 'static/src/scss/cards.scss'),
)
NEW_KEYS = ('earlierN', 'suggestedQs', 'movedTo', 'hiNoName',
            'gOpenInGuide', 'swGuideTitle', 'swGuideBody', 'capExplain')


@tagged('post_install', '-at_install', 'payaicalm')
class TestPayaiCalmP2(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.coach = _read('pb_learn', 'static/src/coach/coach.js')
        cls.coach_xml = _read('pb_learn', 'static/src/coach/coach.xml')
        cls.panel = _read('pb_learn', 'static/src/coach/guide_panel.js')
        cls.chat_js = _read('pb_payroll_ai_insights', 'static/src/components/ai_insight_chat/ai_insight_chat.js')
        cls.chat_xml = _read('pb_payroll_ai_insights', 'static/src/components/ai_insight_chat/ai_insight_chat.xml')
        cls.cards_scss = _read('pb_payai_actions', 'static/src/scss/cards.scss')

    # ------------------------------------------------------------------ T00
    def test_00_the_calm2_suite_runs_in_node(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed here; run pb_learn/tests/js/calm2.test.mjs by hand.')
        version = subprocess.run([node, '--version'], capture_output=True, text=True,
                                 check=False).stdout.strip()
        major = re.match(r'v(\d+)', version)
        if not major or int(major.group(1)) < 18:
            self.skipTest('node %s is too old for the calm test (18+).' % version)
        root = os.path.dirname(get_module_path('pb_learn'))
        for sibling in ('pb_hub', 'pb_payroll_ai_insights'):
            if not os.path.isdir(os.path.join(root, sibling)):
                self.skipTest('%s is not beside pb_learn on this addons path' % sibling)
        env = dict(os.environ, PB_SRC_ROOT=root)
        out = subprocess.run([node, os.path.join(HERE, 'js', 'calm2.test.mjs')],
                             capture_output=True, text=True, timeout=180, env=env, check=False)
        self.assertEqual(out.returncode, 0, out.stdout[-4000:] + out.stderr[-2000:])
        self.assertRegex(out.stdout, r'\d+ passed, 0 failed')

    # ------------------------------------------------------------------ T08
    def test_08_cards_have_no_gradient(self):
        self.assertIsNotNone(self.cards_scss)
        self.assertNotIn('gradient', _code(self.cards_scss).lower())
        # S4 is looks only: the P2 block sets the family values.
        block = self.cards_scss.split('PAYAI CALM P2 (S4)', 1)[1]
        for value in ('border-radius: 16px', '#E4E1F2', '#5A4BB0', 'padding: 14px 14px 0'):
            self.assertIn(value, block)

    def test_08b_no_brand_word_a_user_can_see(self):
        """White-label: no "Odoo" in a string literal, an XML text node or a
        title / placeholder / aria-label in the files this phase touched."""
        for module, rel in TOUCHED:
            src = _read(module, rel)
            self.assertIsNotNone(src, '%s/%s is missing' % (module, rel))
            code = _code(src)
            if rel.endswith('.js'):
                # Quoted strings and template literals, not identifiers.
                shown = re.findall(r'"(?:[^"\\\n]|\\.)*"|`(?:[^`\\]|\\.)*`', code)
                shown = [s for s in shown if not re.match(r'^["`]@?odoo[./]', s)
                         and not s.startswith('"@web/') and 'odoo-module' not in s]
            elif rel.endswith('.xml'):
                shown = re.findall(r'>([^<]+)<', code) + re.findall(
                    r'(?:title|placeholder|aria-label|alt)="([^"]*)"', code)
            else:
                shown = re.findall(r'content:\s*"([^"]*)"', code)
            for text in shown:
                self.assertNotRegex(text.lower(), r'\bodoo\b', '%s/%s shows: %s' % (module, rel, text[:120]))
        from .common import load_content
        chrome = load_content()['chrome']
        for key in NEW_KEYS:
            for lang in ('en', 'vi'):
                self.assertTrue(chrome[key][lang].strip(), '%s.%s is empty' % (key, lang))
                self.assertNotIn('odoo', chrome[key][lang].lower(), key)

    # ------------------------------------------------------------------ T03
    def test_03_the_row_never_offers_the_screen_guide(self):
        """D3: the one renderer of the row above the typing box offers only
        c-suggest and c-say, and both streams draw it through that renderer."""
        row = self.panel.split('export function suggestRowHTML(', 1)[1].split('\n}\n', 1)[0]
        self.assertEqual(sorted(set(re.findall(r'data-act="([a-z-]+)"', row))), ['c-say', 'c-suggest'])
        self.assertNotIn('c-guide', row)
        self.assertNotIn('c-explain', row)
        self.assertIn('SAME_AS_GUIDE', row)
        self.assertIn('T("screenGuide")', row)
        self.assertIn('T("explainScreen")', row)
        # Both streams: the chat asks the drawer's helper; the guide-only
        # stream reads `rowLocal`; each sits directly above its composer.
        self.assertIn('suggestRowHTML(this.props.lang', self.chat_js)
        tmpl = _code(self.chat_xml).split('t-name="pb_payroll_ai_insights.AiInsightChatEmbedded"', 1)[1]
        self.assertLess(tmpl.index('t-value="suggestRow"'), tmpl.index('class="payai-embed-input"'))
        self.assertGreater(tmpl.index('t-value="suggestRow"'), tmpl.index('class="payai-embed-body"'))
        xml = _code(self.coach_xml)
        self.assertLess(xml.index('t-value="rowLocal"'), xml.index('<form class="lrn-dask lrn-composer"'))

    # ------------------------------------------------------------------ C9 / C2
    def test_09_the_chat_hears_the_fold_and_the_lesson(self):
        place = self.coach.split('get chatPlace() {', 1)[1].split('\n    }\n', 1)[0]
        self.assertIn('s.earlierOpen', place)
        self.assertIn('this.lpFront', place)
        self.assertIn('"c-earlier"', self.coach.split('export const COACH_ACTIONS', 1)[1].split(']);', 1)[0])
        # The moved-screen block is the compact renderer, not the opening card.
        turn = self.coach.split('_turnHTML(t, opts) {', 1)[1].split('\n    }\n', 1)[0]
        # PLAINWORDS P1b (S4b): the call passes the turn's opts since 60ffe0885 (C23).
        self.assertIn('this._movedHTML(opts || {})', turn)
        self.assertIn('movedCardHTML(', self.coach)
        # cards.xml still extends the loop's message div (the fold is drawn
        # before the loop, never between it and its div).
        self.assertRegex(_code(self.chat_xml), r'<t t-foreach="state\.messages"[^>]*>\s*<div ')
