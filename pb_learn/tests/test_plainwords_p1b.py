# -*- coding: utf-8 -*-
"""PLAINWORDS P1b — every field reachable at its label.

The finder itself runs in node (`tests/js/field_help.test.mjs` T10–T12,
run by TestPlainwordsP1.test_00): labels, `{n}`, targets inside the anchor and
`:root`, every place marked, the cap, idempotence, no button in a button, the
anchor that is its own label, removal, the moving card, the keyboard on a chip,
a tap on a touch screen, and the one-time hint. Here:

  T2  `_field_cards` passes `labels` (both spellings, whatever the language),
      `target` and `info: False`; a field without them gets none of the keys;
  T3  every one of the 99 fields of the 14 screens' manifests has an `anchor`
      or a `target`; the gate checks the new keys; coverage stays 99 of 99;
  T4  rails: "?" is PayAI's again; the hint's words exist in both languages and
      never say the brand word; the hint's storage is guarded; S4 (a) the two
      date fields keep their one-line example but no longer carry `fill`.
"""
import importlib.util
import os
import re

from odoo.modules.module import get_module_path
from odoo.tests.common import TransactionCase, tagged

from . import guide_truth as gt
from .test_payaicalm_p1 import _code, _read

PAIR = lambda en, vi: {'en': en, 'vi': vi}  # noqa: E731

#: Modules with help that can be opened on the product screen.
MODULES = ('pb_payruns', 'pb_payrun_wizard', 'pb_people', 'pb_approval_config', 'pb_clock',
           'pb_dashboard', 'pb_formula_studio', 'pb_govt_reports', 'pb_import', 'pb_pay',
           'pb_payslip_review', 'pb_records', 'pb_statutory', 'pb_time_hub', 'pb_joining')


def _manifests():
    out = {}
    for module in MODULES:
        path = get_module_path(module)
        if not path:
            continue
        spec = importlib.util.spec_from_file_location('pwb_%s' % module,
                                                      os.path.join(path, 'learn_manifest.py'))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for key, man in mod.MANIFESTS.items():
            out[key] = man
    return out


@tagged('post_install', '-at_install', 'plainwords')
class TestPlainwordsP1b(TransactionCase):

    # ------------------------------------------------------------------ T2
    def test_02_field_cards_carry_where_the_field_shows(self):
        man = {'model': None, 'fields': [
            {'key': 'net', 'derived': True, 'column': PAIR('Net pay', 'Thực nhận'),
             'labels': [PAIR('Net', 'Thực'), PAIR('{n} payslips', '{n} phiếu lương')],
             'target': ' :root .pbr-sub ', 'info': False, 'use_heading': True,
             'how': PAIR('Added up.', 'Cộng lại.')},
            {'key': 'bare', 'derived': True, 'column': PAIR('Bare', 'Trống'),
             'how': PAIR('Only how.', 'Chỉ cách.'), 'info': True},
        ]}
        for lang in ('en_US', 'vi_VN'):
            cards = {c['key']: c for c in self.env['learn.guide']._field_cards(man, lang, [])}
            net = cards['net']
            # Both spellings travel whatever the person's language: the screen
            # itself may be drawn in either (as `columns`).
            self.assertEqual(net['labels'], ['Net', 'Thực', '{n} payslips', '{n} phiếu lương'])
            self.assertEqual(net['target'], ':root .pbr-sub')
            self.assertIs(net['info'], False)
            self.assertIs(net['use_heading'], True)
            for key in ('labels', 'target', 'info', 'use_heading'):
                self.assertNotIn(key, cards['bare'])

    # ------------------------------------------------------------------ T3
    def test_03_every_field_can_be_found_on_its_screen(self):
        mans = _manifests()
        fields = [(screen, f) for screen, man in mans.items() for f in man.get('fields') or ()]
        self.assertGreaterEqual(len(fields), 109, 'the original 99 fields and ten profile tiles')
        # PAYAI DESK P5: these four are read in the Fields list only. Owner ruling D3
        # wants no card popping up over the Desk's own controls.
        list_only = {'approvals.desk_switch', 'approvals.desk_row',
                     'approvals.desk_looking', 'approvals.desk_ticket'}
        lost = ['%s.%s' % (s, f['key']) for s, f in fields
                if not (f.get('anchor') or f.get('target')) and '%s.%s' % (s, f['key']) not in list_only]
        self.assertEqual(lost, [], 'a field with neither an anchor nor a target can never be pointed at')
        for screen, f in fields:
            self.assertEqual(gt.help_key_errors(f), [], '%s.%s' % (screen, f['key']))
            for pair in f.get('labels') or ():
                for lang in ('en', 'vi'):
                    self.assertNotIn('odoo', pair[lang].lower())
        self.assertEqual(gt.coverage(mans)[-1], f'coverage ALL: {len(fields)} of {len(fields)} fields have plain + example (100%)')

    def test_04_the_gate_checks_the_new_keys(self):
        catalogue = {'<span>Deductions</span>': 'Các khoản khấu trừ', 'Deductions': 'Khấu trừ'}
        self.assertEqual(gt.po_lookup(catalogue, 'Deductions'), 'Khấu trừ')
        base = {'key': 'x', 'derived': True, 'column': PAIR('X', 'X')}

        def errs(**extra):
            return gt.help_key_errors(dict(base, **extra))

        self.assertEqual(errs(labels=[PAIR('A', 'Á')], target='.a > b', info=False), [])
        self.assertTrue(any('labels must be' in e for e in errs(labels=[])))
        self.assertTrue(any('labels[0]' in e for e in errs(labels=[{'en': 'Only English'}])))
        self.assertTrue(any('labels[0]' in e for e in errs(labels=['plain string'])))
        self.assertTrue(any('target' in e for e in errs(target='  ')))
        self.assertTrue(any('target' in e for e in errs(target=7)))
        self.assertTrue(any('info' in e for e in errs(info='no')))

    # ------------------------------------------------------------------ T4
    def test_05_question_mark_is_payai_and_the_hint_is_written(self):
        coach = _read('pb_learn', 'static/src/coach/coach.js')
        key = coach.split('_onKey(ev)', 1)[1].split('\n    }\n', 1)[0]
        self.assertNotIn('toggleHelpAll', key)
        self.assertIn('ev.key === "?" && !typing && !this.state.open', key)
        menu = coach.split('get menuHTML()', 1)[1].split('\n    }\n', 1)[0]
        self.assertIn('data-act="c-helpall"', menu)
        self.assertNotIn('lrn-kbd', menu)
        # The layer is told whose hint it is.
        self.assertIn('user: user.userId', coach)
        from .common import load_content
        chrome = load_content()['chrome']
        for word in ('fhHint', 'fhGotIt'):
            for lang in ('en', 'vi'):
                self.assertTrue(chrome[word][lang].strip())
                self.assertNotIn('odoo', chrome[word][lang].lower())
            self.assertNotEqual(chrome[word]['en'], chrome[word]['vi'])
        info = _code(_read('pb_learn', 'static/src/coach/field_info.js'))
        for fn in ('hintDone', 'dismissHint'):
            body = info.split('function %s(' % fn, 1)[1].split('\n}\n', 1)[0]
            self.assertIn('try {', body, '%s guards localStorage' % fn)
        # The hint goes on the first card opened (dismissHint in openFieldCard).
        opener = info.split('export function openFieldCard(', 1)[1].split('\n}\n', 1)[0]
        self.assertIn('dismissHint(true)', opener)

    def test_06_the_date_fields_keep_their_line_but_fill_nothing(self):
        man = _manifests()['runpayroll']
        fields = {f['key']: f for f in man['fields']}
        for key in ('date_from', 'date_to'):
            self.assertNotIn('fill', fields[key])
            self.assertTrue(fields[key]['example_short']['en'] and fields[key]['example_short']['vi'])
        self.assertFalse([f['key'] for f in man['fields'] if 'fill' in f])

    def test_07_no_brand_word_in_what_the_finder_shows(self):
        code = _code(_read('pb_learn', 'static/src/coach/field_info.js'))
        shown = re.findall(r'"(?:[^"\\\n]|\\.)*"|`(?:[^`\\]|\\.)*`', code)
        shown = [s for s in shown if not re.match(r'^["`]@?odoo[./]', s) and 'odoo-module' not in s]
        for text in shown:
            self.assertNotRegex(text.lower(), r'\bodoo\b', text[:120])
