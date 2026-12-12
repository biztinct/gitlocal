# -*- coding: utf-8 -*-
"""PLAINWORDS P2b — lessons and ready-made answers get an Example.

The drawing runs in node (`tests/js/plainwords_p2b.test.mjs`, test_00: the
amber box after "It affects" on every step surface, the `eg` answer block in
both streams, escaped, nothing when absent). Here, against the generated
content the server serves:

  T3b  the shipped content plane: an Example is `{en, vi}` with `vi` "" until
       it is translated (never English copied into vi), only on steps and in
       `eg` answer blocks; the server hands an `eg` block through `_one` with
       the English as the Vietnamese fallback;
  T4   lesson L2 and the answers whoapproves / stuckwaiting carry the new
       English and an Example; the old Vietnamese is still in place;
  rails no "Odoo" in any Example; the server's block kinds pass `eg` through.
"""
import os
import re
import shutil
import subprocess

from odoo.modules.module import get_module_path
from odoo.tests.common import TransactionCase, tagged

from .common import load_content
from ..models.learn_intent import _one

HERE = os.path.dirname(os.path.abspath(__file__))
ODOO = re.compile(r'odoo', re.I)


def _examples(node, path=''):
    if isinstance(node, dict):
        for k, v in node.items():
            here = '%s.%s' % (path, k)
            if k == 'eg' and isinstance(v, dict):
                yield here, v
            elif k == 'blocks' and isinstance(v, list):
                for i, b in enumerate(v):
                    if isinstance(b, dict) and b.get('kind') == 'eg':
                        yield '%s[%d].body' % (here, i), b.get('body')
                    yield from _examples(b, '%s[%d]' % (here, i))
            else:
                yield from _examples(v, here)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _examples(v, '%s[%d]' % (path, i))


@tagged('post_install', '-at_install', 'plainwords')
class TestPlainwordsP2b(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.content = load_content()

    def test_00_the_example_suite_runs_in_node(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed here; run pb_learn/tests/js/plainwords_p2b.test.mjs by hand.')
        version = subprocess.run([node, '--version'], capture_output=True, text=True,
                                 check=False).stdout.strip()
        major = re.match(r'v(\d+)', version)
        if not major or int(major.group(1)) < 18:
            self.skipTest('node %s is too old (18+).' % version)
        root = os.path.dirname(get_module_path('pb_learn'))
        for need in ('pb_hub', 'pb_payroll_ai_insights'):
            if not os.path.isdir(os.path.join(root, need)):
                self.skipTest('%s is not beside pb_learn on this addons path' % need)
        env = dict(os.environ, PB_SRC_ROOT=root)
        out = subprocess.run([node, os.path.join(HERE, 'js', 'plainwords_p2b.test.mjs')],
                             capture_output=True, text=True, timeout=240, env=env, check=False)
        self.assertEqual(out.returncode, 0, out.stdout[-4000:] + out.stderr[-2000:])
        self.assertRegex(out.stdout, r'\d+ passed, 0 failed')

    def test_01_examples_ship_as_pairs_with_an_honest_vietnamese(self):
        found = list(_examples(self.content))
        self.assertGreater(len(found), 60, 'expected the Examples of L1, L2, the answers and the field steps')
        for path, pair in found:
            self.assertIsInstance(pair, dict, path)
            self.assertEqual(set(pair), {'en', 'vi'}, path)
            self.assertTrue(pair['en'].strip(), path)
            # Not translated yet = "", never the English copied across.
            self.assertNotEqual(pair['en'], pair['vi'], path)
            self.assertFalse(ODOO.search(pair['en'] + pair['vi']), path)
            self.assertTrue('.steps[' in path or '.blocks[' in path, path)

    def test_02_the_server_falls_back_to_english_for_an_untranslated_example(self):
        pair = {'en': 'An is paid 10,000,000 ₫.', 'vi': ''}
        self.assertEqual(_one(pair, 'vi_VN'), pair['en'])
        self.assertEqual(_one({'en': 'E', 'vi': 'V'}, 'vi_VN'), 'V')
        intent = next(i for i in self.content['intents'] if i['key'] == 'whoapproves')
        blocks = self.env['learn.intent']._blocks_for(intent, 'any', None)
        kinds = [b['kind'] for b in blocks]
        self.assertIn('eg', kinds)
        eg = blocks[kinds.index('eg')]
        self.assertIn('Ms Hà has it now', eg['body']['en'])

    def test_03_lesson_l2_and_two_answers_carry_the_new_text(self):
        st = next(s for s in self.content['stations'] if s['key'] == 'payruns')
        steps = st['lessons'][0]['steps']
        self.assertIn("how this month's payroll is going", steps[0]['look']['en'])
        self.assertTrue(steps[0]['look']['vi'].startswith('Thẻ Tháng này'))
        self.assertTrue(all(s.get('eg') for s in steps))
        self.assertIn('throw this pay run away', steps[6]['look']['en'])
        intents = {i['key']: i for i in self.content['intents']}
        wa = intents['whoapproves']['blocks']
        self.assertTrue(wa[0]['body']['en'].startswith('Before staff can be paid'))
        self.assertEqual(wa[1]['kind'], 'eg')
        sw = intents['stuckwaiting']['blocks']
        self.assertTrue(sw[0]['body']['en'].startswith('Waiting does not mean something is broken'))
        self.assertEqual(sw[1]['kind'], 'eg')
        self.assertIn("Lan's deputy", sw[1]['body']['en'])
