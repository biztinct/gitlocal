# -*- coding: utf-8 -*-
"""Source checks for the shared guide and past-chat controls."""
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
NEW_KEYS = ('hiNoName', 'windowQuestions', 'windowGuide', 'windowFields',
            'windowTodo', 'windowPractise', 'pastChats', 'pastSearch', 'chatBack',
            'chatLastPending', 'pastAnswerPending')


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

    def test_03_both_streams_share_the_panels_and_tools(self):
        xml = _code(self.coach_xml)
        chat = _code(self.chat_xml).split('t-name="pb_payroll_ai_insights.AiInsightChatEmbedded"', 1)[1]
        self.assertIn('t-slot="tools"', chat)
        self.assertIn('t-slot="panel"', chat)
        self.assertLess(chat.index('t-slot="tools"'), chat.index('class="payai-embed-input"'))
        self.assertEqual(xml.count('t-out="windowTools"'), 2)
        self.assertEqual(xml.count('t-call="pb_learn.WindowPanel"'), 2)
        self.assertNotIn('suggestRowHTML', self.panel)
        self.assertNotIn('earlierGroups', self.panel)

    def test_09_saved_rows_are_escaped_and_disabled_while_waiting(self):
        xml = _code(self.coach_xml)
        self.assertIn('t-esc="row.title"', xml)
        self.assertIn('t-att-disabled="row.pending or chatBusy or state.past.busy"', xml)
        self.assertIn("row.pending ? _word('pastAnswerPending') : row.time", xml)
        self.assertIn('"c-past-keep"', self.coach)
        self.assertIn('request === this._pastRequest', self.coach)
        self.assertNotIn('movedCardHTML', self.panel)
        self.assertRegex(_code(self.chat_xml), r'<t t-foreach="state\.messages"[^>]*>\s*<div ')
