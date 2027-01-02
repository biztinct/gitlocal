# -*- coding: utf-8 -*-
"""LEAVESETUP P3 §D, test 10 — Learn follows the Leave set-up page.

The page (pb_leave_setup, client action `pb_leave_set_up`) replaced three
places: the kind drawer's old approver choice, the Kinds of leave table under
Workforce › Settings and the Time off row on the Approvals page. Learn teaches
it with two watch-only walkthroughs and three answers:

  sc_leavesetup    "Set up leave"        the five steps
  sc_leaveapprove  "Who approves leave"  ready-made paths, your own path, a
                                         named person and stand-in, one part of
                                         the business, Try it
  leavewho / leavepart / leaveatonce     the three helper answers

Source-only (the generated content plane, the registry and the templates),
like test_anchor_registry and test_onechat_content: no database read.
"""
import json
import os
import re

from odoo.modules.module import get_module_path
from odoo.tests.common import TransactionCase, tagged

from .common import load_content

SCENARIOS = ('sc_leavesetup', 'sc_leaveapprove')
INTENTS = ('leavewho', 'leavepart', 'leaveatonce')

# The retired places, in the words they were taught with.
RETIRED_WORDS = re.compile(r'who approves it|time off route', re.I)
# White-label and the programme's internal words (handover §0). Whole words,
# English; Vietnamese "lộ trình" is the old word for a route.
INTERNAL_EN = re.compile(r'\b(odoo|route|routes|binding|workflow|workflows|adopt|adopted|engine)\b', re.I)
INTERNAL_VI = re.compile(r'odoo|lộ trình', re.I)


def _read(rel):
    module, _sep, rest = rel.partition('/')
    base = get_module_path(module)
    if not base:
        return None
    path = os.path.join(base, rest)
    if not os.path.exists(path):
        return None
    with open(path, encoding='utf-8') as fh:
        return fh.read()


def _emits(text, key):
    """test_anchor_registry.test_01's rule: a literal attribute, or the
    guided shell's `railCoach="'key'"` / `asideCoach="'key'"` prop."""
    return ('data-coach="%s"' % key in text
            or "Coach=\"'%s'\"" % key in text
            or "coach=\"'%s'\"" % key in text)


def _strings(node, path=''):
    """Every string in a content subtree, with where it sits."""
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield from _strings(v, '%s.%s' % (path, k))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _strings(v, '%s[%d]' % (path, i))


def _prose(node, path=''):
    """(path, lang, text) for every `{en, vi}` leaf — the words a reader sees."""
    if isinstance(node, dict):
        if set(node) <= {'en', 'vi'} and node and all(isinstance(v, str) for v in node.values()):
            for lang, text in node.items():
                yield path, lang, text
            return
        for k, v in node.items():
            yield from _prose(v, '%s.%s' % (path, k))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _prose(v, '%s[%d]' % (path, i))


@tagged('post_install', '-at_install')
class TestLeavesetupLessons(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tree = load_content()
        cls.registry_json = json.loads(_read('pb_learn/static/src/anchors.json'))
        cls.product = cls.registry_json['product']
        cls.scenarios = {s['key']: s for s in cls.tree.get('scenarios') or []}
        cls.intents = {i['key']: i for i in cls.tree['intents']}
        cls.screens = {s['key']: s for s in cls.tree['screens']}

    # ------------------------------------------------------------ the lessons
    def test_01_both_walkthroughs_exist_on_leave_set_up(self):
        names = {'sc_leavesetup': 'Set up leave', 'sc_leaveapprove': 'Who approves leave'}
        for key in SCENARIOS:
            sc = self.scenarios.get(key)
            self.assertTrue(sc, '%s is missing from the content plane' % key)
            self.assertEqual(sc['name']['en'], names[key])
            self.assertTrue(sc['name']['vi'])
            self.assertEqual(sc['modes'], ['watch'], 'no practice copy of the page exists')
            self.assertEqual(sc['screens'], ['leavesetup'])
            self.assertEqual(sc['entry']['nav'], 'leavesetup')
            self.assertFalse(sc['retired'])
            self.assertTrue(6 <= len(sc['steps']) <= 8, '%s: 6 to 8 short scenes, not %d'
                            % (key, len(sc['steps'])))

    def test_02_set_up_leave_walks_the_five_steps(self):
        steps = self.scenarios['sc_leavesetup']['steps']
        self.assertEqual([s['anchor'] for s in steps],
                         ['ls-rail', 'ls-kinds', 'ls-next', 'ls-next', 'ls-policies',
                          'ls-next', 'ls-next', 'ls-aside'])
        # one press of Continue per step after the first: 2, 3, 4, 5
        presses = [s for s in steps if s['act'] == 'click']
        self.assertEqual(len(presses), 4)
        self.assertTrue(all(s['anchor'] == 'ls-next' and not s['guard'] for s in presses))
        kickers = [s['kicker']['en'] for s in presses]
        self.assertEqual(kickers, ['2 · Who approves', '3 · Allowance and pay', '4 · Holidays',
                                   '5 · Check and finish'])

    def test_03_who_approves_leave_covers_the_brief(self):
        steps = self.scenarios['sc_leaveapprove']['steps']
        anchors = [s['anchor'] for s in steps]
        for needed in ('ls-lanes', 'ls-addpath', 'ls-path-part', 'ls-named', 'ls-example'):
            self.assertIn(needed, anchors)
        text = ' '.join(s[f]['en'] for s in steps for f in ('title', 'look', 'means', 'affects')
                        if isinstance(s.get(f), dict))
        for words in ('Manager only', 'Manager, then HR', 'HR only', 'No approval',
                      'Your own path', 'stand-in', 'part of the business', 'Approved at once',
                      'Nothing is sent'):
            self.assertIn(words, text)
        # the presses that are not Continue open screen-only editors, never Save
        for s in steps:
            if s['act'] == 'click':
                self.assertIn(s['anchor'], ('ls-next', 'ls-addpath', 'ls-named'))
                self.assertFalse(s['guard'])

    def test_04_every_anchor_a_scene_or_answer_names_is_on_the_page(self):
        """The lesson/anchor static rule (test_anchor_registry.test_01), asked
        of exactly what these lessons and answers point at."""
        named = set()
        for key in SCENARIOS:
            named |= {s['anchor'] for s in self.scenarios[key]['steps'] if s['anchor']}
        for key in INTENTS:
            intent = self.intents[key]
            named |= set(intent['show_me'])
            for block in intent['blocks']:
                named |= {st['anchor'] for st in block['steps'] if st['anchor']}
        self.assertTrue(named)
        problems = []
        for key in sorted(named):
            spec = self.product.get(key)
            if not spec:
                problems.append('%s is not registered' % key)
                continue
            self.assertEqual(spec['screen'], 'leavesetup', key)
            self.assertFalse(spec.get('reserved'), '%s is used, so it is not reserved' % key)
            self.assertTrue(spec['file'].startswith('pb_leave_setup/'), key)
            text = _read(spec['file'])
            if text is None or not _emits(text, key):
                problems.append('%s is not in %s' % (key, spec['file']))
        self.assertFalse(problems, '\n'.join(problems))

    def test_05_the_page_is_a_screen_the_helper_can_detect_and_open(self):
        screen = self.screens.get('leavesetup')
        self.assertTrue(screen)
        # the address that always opens on step 1 (a walkthrough starts there even when the page was left on
        # another step); the same page, the same tag
        self.assertEqual(screen['open'], 'pb_leave_setup.action_pb_leave_kinds')
        self.assertIn('pb_leave_set_up', screen['action_tags'].split(','))
        self.assertEqual(screen['name']['en'], 'Leave set-up')
        self.assertEqual(screen['name']['vi'], 'Thiết lập nghỉ phép')
        self.assertEqual([c['key'] for c in screen['suggest']][:3], list(INTENTS))
        actions = _read('pb_leave_setup/views/leave_setup_actions.xml')
        self.assertIn('id="action_pb_leave_kinds"', actions)
        self.assertIn("<field name=\"context\">{'pb_ls_step': 'kinds'}</field>", actions)
        self.assertIn('<field name="tag">pb_leave_set_up</field>', actions)

    # ------------------------------------------------------------ the answers
    def test_06_the_three_answers(self):
        labels = {
            'leavewho': 'Who approves leave?',
            'leavepart': 'How do I add an approver for one department?',
            'leaveatonce': 'Why was this leave approved at once?',
        }
        for key in INTENTS:
            intent = self.intents.get(key)
            self.assertTrue(intent, key)
            self.assertEqual(intent['label']['en'], labels[key])
            self.assertTrue(intent['label']['vi'])
            self.assertIn('leavesetup', intent['screens'].split(','))
            self.assertEqual(intent['watch'], 'sc_leaveapprove')
            body = ' '.join(b['body']['en'] for b in intent['blocks'] if isinstance(b['body'], dict))
            self.assertIn('Leave set-up', body)
        once = ' '.join(b['body']['en'] for b in self.intents['leaveatonce']['blocks']
                        if isinstance(b['body'], dict))
        self.assertIn('No approval', once)
        self.assertIn('not on approval paths yet', once)

    def test_07_change_who_approves_sends_leave_to_leave_set_up(self):
        blocks = self.intents['changeroute']['blocks']
        bodies = [b['body']['en'] for b in blocks if isinstance(b['body'], dict)]
        self.assertTrue(any('Leave set-up' in b and 'Workforce › Settings' in b for b in bodies),
                        'the Approvals answer must send leave to Leave set-up')
        # the rest of it stays about the Approvals page
        self.assertIn('Approval Matrix', bodies[0])

    # ------------------------------------------------------------ retired places
    def test_08_no_text_sends_people_to_a_retired_place(self):
        hits = [(p, t[:80]) for p, t in _strings(self.tree) if RETIRED_WORDS.search(t)]
        self.assertFalse(hits, 'content still names a retired place: %s' % hits)
        # and the authoring source, so a regenerated plane cannot bring it back
        here = os.path.dirname(get_module_path('pb_learn'))
        author = os.path.join(here, 'docs', 'tutorial_poc', 'author', 'data.js')
        if os.path.exists(author):
            with open(author, encoding='utf-8') as fh:
                src = re.sub(r'/\*.*?\*/', '', fh.read(), flags=re.S)
            self.assertFalse(RETIRED_WORDS.search(src))

    def test_09_new_words_are_white_label_and_plain(self):
        nodes = [('scenario %s' % k, self.scenarios[k]) for k in SCENARIOS]
        nodes += [('intent %s' % k, self.intents[k]) for k in INTENTS]
        nodes.append(('screen leavesetup', self.screens['leavesetup']))
        bad = []
        for where, node in nodes:
            for path, lang, text in _prose(node):
                rx = INTERNAL_VI if lang == 'vi' else INTERNAL_EN
                if rx.search(text):
                    bad.append('%s%s [%s]: %s' % (where, path, lang, text[:90]))
        self.assertFalse(bad, '\n'.join(bad))
