# -*- coding: utf-8 -*-
"""PLAINWORDS P1 — field help at the label: the server half and the rails.

The behaviour runs in node (`tests/js/field_help.test.mjs`, test_00 below:
the card, the tabs, hover intent, W2, the line under a box, Use the example,
the pin and its dock, the ? key, placement). Here:

  T10  `_field_cards` passes the new keys in the asked language; a field
       without them gets a card exactly as before, with no error;
  T11  the truth gate fails a one-language key, the brand word in a new key,
       a bad note_kind and values_when on a field with choices, and prints a
       non-failing coverage line;
  T12  the 21 sample fields carry plain, example, note and note_kind in EN and
       VI; the five Run payroll fields whose label sits over a box carry
       example_short;
  rails  the new words are written in both languages, none says "Odoo"; the
       menu item is a declared act; Show all help is Guide-gated.
"""
import importlib.util
import os
import re
import shutil
import subprocess

from odoo.modules.module import get_module_path
from odoo.tests.common import TransactionCase, tagged

from . import guide_truth as gt
from .test_payaicalm_p1 import _code, _read

HERE = os.path.dirname(os.path.abspath(__file__))

SAMPLE = {
    ('pb_payruns', 'payruns'): ('stage', 'net', 'gross', 'people', 'balance', 'unsourced',
                                'waiting_on_you'),
    ('pb_payrun_wizard', 'runpayroll'): ('scheme', 'batch_name', 'date_from', 'date_to',
                                         'pay_data_mode', 'coverage', 'need_review'),
    ('pb_people', 'employees'): ('not_ready', 'ready_share', 'headcount', 'running', 'expiring',
                                 'wage', 'contract_button'),
}
CONTROL_FIELDS = ('scheme', 'batch_name', 'date_from', 'date_to', 'pay_data_mode')
NEW_WORDS = ('fhExample', 'fhChoices', 'fhChanges', 'fhWhere', 'fhMistake', 'fhKnow', 'fhDo',
             'fhUseExample', 'fhShowMe', 'fhAskPayai', 'fhKeepOpen', 'fhPrev', 'fhNext',
             'fhWhatIsThis', 'fhFilled', 'fhShowAll', 'fhHideAll')
PAIR = lambda en, vi: {'en': en, 'vi': vi}  # noqa: E731


def _manifest(module, screen):
    path = os.path.join(get_module_path(module), 'learn_manifest.py')
    spec = importlib.util.spec_from_file_location('pw_%s' % module, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.MANIFESTS[screen]


@tagged('post_install', '-at_install', 'plainwords')
class TestPlainwordsP1(TransactionCase):

    # ------------------------------------------------------------------ T00
    def test_00_the_field_help_suite_runs_in_node(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed here; run pb_learn/tests/js/field_help.test.mjs by hand.')
        version = subprocess.run([node, '--version'], capture_output=True, text=True,
                                 check=False).stdout.strip()
        major = re.match(r'v(\d+)', version)
        if not major or int(major.group(1)) < 18:
            self.skipTest('node %s is too old for the field help test (18+).' % version)
        root = os.path.dirname(get_module_path('pb_learn'))
        if not os.path.isdir(os.path.join(root, 'pb_hub')):
            self.skipTest('pb_hub is not beside pb_learn on this addons path')
        env = dict(os.environ, PB_SRC_ROOT=root)
        out = subprocess.run([node, os.path.join(HERE, 'js', 'field_help.test.mjs')],
                             capture_output=True, text=True, timeout=240, env=env, check=False)
        self.assertEqual(out.returncode, 0, out.stdout[-4000:] + out.stderr[-2000:])
        self.assertRegex(out.stdout, r'\d+ passed, 0 failed')

    # ------------------------------------------------------------------ T10
    def test_10_field_cards_carry_the_new_keys(self):
        man = {'model': None, 'fields': [
            {'key': 'stage', 'derived': True, 'column': PAIR('Where it is', 'Đang ở đâu'),
             'values': {'draft': PAIR('Draft', 'Nháp'), 'done': PAIR('Done', 'Hoàn tất')},
             'values_when': {'draft': PAIR('Still working.', 'Vẫn đang làm.')},
             'how': PAIR('Worked out.', 'Được tính.'),
             'plain': PAIR('A pay run is a job.\n\nIt has stops.', 'Một đợt lương.\n\nCó các trạm.'),
             'example': PAIR('December.', 'Tháng 12.'),
             'example_short': PAIR('One line.', 'Một dòng.'),
             'note': PAIR('Cannot change it.', 'Không đổi được.'), 'note_kind': 'know',
             'fill': '2026-12-01'},
            {'key': 'bare', 'derived': True, 'column': PAIR('Bare', 'Trống'),
             'how': PAIR('Only how.', 'Chỉ cách.'), 'note_kind': 'know'},
        ]}
        guide = self.env['learn.guide']
        for lang, want in (('en_US', 'en'), ('vi_VN', 'vi')):
            missing = []
            cards = {c['key']: c for c in guide._field_cards(man, lang, missing)}
            self.assertEqual(missing, [])
            st = cards['stage']
            f = man['fields'][0]
            for key in ('plain', 'example', 'example_short', 'note'):
                self.assertEqual(st[key], f[key][want], key)
            self.assertEqual(st['note_kind'], 'know')
            self.assertEqual(st['fill'], '2026-12-01')
            when = {v['value']: v['when'] for v in st['values']}
            self.assertEqual(when['draft'], f['values_when']['draft'][want])
            self.assertEqual(when['done'], '')
            bare = cards['bare']
            for key in ('plain', 'example', 'example_short', 'note', 'fill'):
                self.assertNotIn(key, bare)
            # A note_kind without a note travels nowhere.
            self.assertNotIn('note_kind', bare)
        # A real field (non-derived) keeps its registry part and gains the keys.
        real = {'model': 'hr.payslip.run', 'fields': [
            {'key': 'batch_name', 'field': 'name', 'column': PAIR('Batch name', 'Tên đợt'),
             'plain': PAIR('The name.', 'Tên.'), 'example': PAIR('Eg.', 'Vd.')}]}
        missing = []
        card = self.env['learn.guide']._field_cards(real, 'en_US', missing)[0]
        self.assertEqual((card['plain'], card['example'], card['field']), ('The name.', 'Eg.', 'name'))
        self.assertNotIn('note', card)

    # ------------------------------------------------------------------ T11
    def test_11_the_truth_gate_checks_the_new_keys(self):
        base = {'key': 'x', 'derived': True, 'column': PAIR('X', 'X'), 'values': {'a': PAIR('A', 'A')}}

        def errs(**extra):
            return gt.help_key_errors(dict(base, **extra))

        self.assertEqual(errs(plain=PAIR('Fine.', 'Tốt.'), note=PAIR('n', 'n'), note_kind='do'), [])
        self.assertTrue(any('no vi text' in e for e in errs(plain={'en': 'Only English.'})))
        self.assertTrue(any('must be {en, vi}' in e for e in errs(example='A plain string.')))
        self.assertTrue(any('Odoo' in e for e in errs(note=PAIR('Open Odoo.', 'Mở.'), note_kind='know')))
        self.assertTrue(any('note_kind' in e for e in errs(note=PAIR('n', 'n'), note_kind='tip')))
        self.assertTrue(any('needs a note_kind' in e for e in errs(note=PAIR('n', 'n'))))
        self.assertTrue(any('not one of its values' in e
                            for e in errs(values_when={'zz': PAIR('w', 'w')})))
        self.assertTrue(any('choices_when' in e for e in gt.help_key_errors(
            {'key': 'y', 'field': 'f', 'values_when': {'a': PAIR('w', 'w')}})))
        self.assertTrue(any('fill' in e for e in errs(fill=7)))
        # Wired into check_files (the gate the build runs).
        man = {'templates': [], 'fields': [dict(base, note=PAIR('n', 'n'), note_kind='bad')]}
        out = gt.check_files('zz', man, lambda rel: None, {'screens': []}, {}, lambda m: {})
        self.assertTrue(any('field x: note_kind' in e for e in out), out)
        # The coverage line never fails and counts plain + example.
        lines = gt.coverage({'a': {'fields': [dict(base, plain=PAIR('p', 'p'), example=PAIR('e', 'e')),
                                              base]}})
        self.assertIn('coverage a: 1 of 2 fields have plain + example (1 without)', lines)
        self.assertTrue(lines[-1].startswith('coverage ALL: 1 of 2'))
        src = _read('pb_learn', 'tests/test_guide_truth.py')
        self.assertIn('gt.coverage(self.manifests)', src)

    # ------------------------------------------------------------------ T12
    def test_12_the_21_sample_fields(self):
        total = 0
        for (module, screen), keys in SAMPLE.items():
            fields = {f['key']: f for f in _manifest(module, screen)['fields']}
            for key in keys:
                f = fields[key]
                total += 1
                for attr in ('plain', 'example', 'note'):
                    for lang in ('en', 'vi'):
                        self.assertTrue(f[attr][lang].strip(), '%s.%s.%s' % (key, attr, lang))
                        self.assertNotIn('odoo', f[attr][lang].lower())
                    self.assertNotEqual(f[attr]['en'], f[attr]['vi'])
                self.assertIn(f['note_kind'], gt.NOTE_KINDS)
                self.assertEqual(gt.help_key_errors(f), [], key)
                if screen == 'runpayroll' and key in CONTROL_FIELDS:
                    self.assertTrue(f['example_short']['en'].strip() and f['example_short']['vi'].strip(), key)
        self.assertEqual(total, 21)

    # ------------------------------------------------------------------ rails
    def test_20_words_and_white_label(self):
        from .common import load_content
        chrome = load_content()['chrome']
        for key in NEW_WORDS:
            for lang in ('en', 'vi'):
                self.assertTrue(chrome[key][lang].strip(), '%s.%s' % (key, lang))
                self.assertNotIn('odoo', chrome[key][lang].lower())
            self.assertNotEqual(chrome[key]['en'], chrome[key]['vi'], key)
        for rel in ('static/src/coach/field_info.js', 'static/src/coach/guide_panel.js',
                    'static/src/coach/coach.js'):
            code = _code(_read('pb_learn', rel))
            shown = re.findall(r'"(?:[^"\\\n]|\\.)*"|`(?:[^`\\]|\\.)*`', code)
            shown = [s for s in shown if not re.match(r'^["`]@?odoo[./]', s)
                     and not s.startswith('"@web/') and 'odoo-module' not in s]
            for text in shown:
                self.assertNotRegex(text.lower(), r'\bodoo\b', '%s shows: %s' % (rel, text[:120]))

    def test_21_show_all_is_guide_gated_and_declared(self):
        coach = _read('pb_learn', 'static/src/coach/coach.js')
        actions = coach.split('export const COACH_ACTIONS', 1)[1].split(']);', 1)[0]
        self.assertIn('"c-helpall"', actions)
        # PLAINWORDS P1b (S3): "?" opens PayAI again everywhere; it no longer
        # lights the labels (that is only the More menu's item now).
        key = coach.split('_onKey(ev)', 1)[1].split('\n    }\n', 1)[0]
        self.assertNotIn('toggleHelpAll()', key)
        self.assertIn('ev.key === "?" && !typing && !this.state.open', key)
        menu = coach.split('get menuHTML()', 1)[1].split('\n    }\n', 1)[0]
        self.assertIn('this.guideOn && hasHelpOnPage()', menu)
        ground = coach.split('_ground(key) {', 1)[1].split('\n    }\n', 1)[0]
        for call in ('closeFieldCard(false)', 'removeLine()', 'setHelpAll(false)'):
            self.assertIn(call, ground)
        # The layer (hover, line, pin) only runs with the Guide on.
        start = coach.split('_startInfo() {', 1)[1].split('\n    }\n', 1)[0]
        self.assertLess(start.index('!this.guideOn'), start.index('installFieldHelp()'))
