# -*- coding: utf-8 -*-
"""SETTINGSFLOW tidy 3 (2026-12-09) — T1: Vietnamese on the main screens.

Two traps hid Vietnamese that was already written (ledger SF90, SF100):
a `.po` entry missing from a module's PARTIAL `.pot` becomes obsolete when the
two are merged, and a `.po` entry with no `#:` occurrence line is never yielded
by `PoFileReader` at all. Tidy 3 gave every entry of the main-screen modules its
real occurrence (or dropped it when the words are no longer in the code). This
test keeps it so: for each module below that is installed here, every
Vietnamese entry is read the way the server reads it, code rows carry their
`odoo-python` / `odoo-javascript` marker, nothing is obsolete, no "Odoo" in a
Vietnamese string, and one entry the phase repaired reaches the reader.

Lives in pb_settings (installed on every database) so one suite covers modules
that do not depend on each other; a module not installed here is skipped.
The six older country add-ons are out of scope (owner, 2026-12-09).
"""
import logging
import os

import polib

from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged
from odoo.tools.translate import PoFileReader, code_translations

#: module -> (a repaired msgid, its Vietnamese, 'py' | 'js'), or None when the
#: phase only dropped dead entries there.
MODULES = {
    'pb_pay': ('%s people', '%s người', 'py'),
    'pb_budget': ('Budget upload · %(n)s line(s)', None, 'py'),
    'pb_approval_config': None,
    'pb_form_studio': ('All details', 'Tất cả chi tiết', 'js'),
    'pb_form_studio_people': None,
    'pb_settings': None,
    'biz_access': ('Manage roles', None, 'js'),
    'biz_approval_workflow': ('This cannot be published yet:\n%s', 'Chưa thể công bố:\n%s', 'py'),
    'pb_close': None,
    'pb_govt_reports': ('To', None, 'py'),
    'pb_statutory': ('No', 'Không', 'py'),
    'pb_people_advanced': ('Yes', None, 'py'),
    'pb_demo_seed': None,
    'pb_demo': ('This is not a demo database, so the demo world is not built until somebody agrees to it. '
                'It is with %s.', None, 'py'),
    'pb_hr_fullandfinal': None,
    'pb_hr_payroll_vietnam': None,
    'pb_lifecycle': None,
    'pb_payruns': ('This payslip belongs to a pay run, so it cannot be finished on its own. Send the pay run in '
                   'for approval — every payslip in it is finished together, once the approval is complete.',
                   None, 'py'),
    'pb_tenants': ('Yes', None, 'py'),
    'pb_timesheet_approval': ('h', 'giờ', 'py'),
}


def _readable(po_path):
    """{msgid} exactly as the server reads the file (the module's .pot merged in, SF83)."""
    log = logging.getLogger('odoo.tools.translate')
    log.disabled = True
    try:
        with open(po_path, 'rb') as fh:
            return {row['src'] for row in PoFileReader(fh) if row['value']}
    finally:
        log.disabled = False


@tagged('post_install', '-at_install')
class TestTidy3Vietnamese(TransactionCase):

    def _installed(self):
        names = self.env['ir.module.module'].search(
            [('name', 'in', list(MODULES)), ('state', '=', 'installed')]).mapped('name')
        self.assertIn('pb_settings', names)
        return sorted(names)

    def test_t1_every_entry_readable(self):
        for module in self._installed():
            with self.subTest(module=module):
                po_path = os.path.join(get_module_path(module), 'i18n', 'vi_VN.po')
                pofile = polib.pofile(po_path)
                self.assertFalse([e.msgid for e in pofile if e.obsolete], 'obsolete entries')
                entries = [e for e in pofile if e.msgid and e.msgstr]
                readable = _readable(po_path)
                lost = sorted(e.msgid for e in entries if e.msgid not in readable)
                self.assertFalse(lost[:20], 'Vietnamese entries no screen can read')
                pot_path = os.path.join(get_module_path(module), 'i18n', '%s.pot' % module)
                pot = {(e.msgctxt, e.msgid): e for e in polib.pofile(pot_path)} if os.path.exists(pot_path) else {}
                wrong = []
                for e in entries:
                    src = pot.get((e.msgctxt, e.msgid), e)   # the .pot's comments win when merged (SF83)
                    for occurrence, _line in src.occurrences:
                        if occurrence.startswith('code:'):
                            need = 'odoo-python' if occurrence.endswith('.py') else 'odoo-javascript'
                            if need not in (src.comment or ''):
                                wrong.append('%s (%s)' % (e.msgid, need))
                self.assertFalse(wrong[:20], 'code entries without their marker')
                self.assertFalse([e.msgid for e in entries if 'odoo' in e.msgstr.lower()])

    def test_t1_a_repaired_entry_reaches_the_reader(self):
        for module in self._installed():
            sample = MODULES[module]
            if not sample:
                continue
            msgid, expected, kind = sample
            with self.subTest(module=module):
                if kind == 'py':
                    got = code_translations.get_python_translations(module, 'vi_VN').get(msgid)
                else:
                    web = code_translations.get_web_translations(module, 'vi_VN')
                    got = {m['id']: m['string'] for m in web.get('messages', [])}.get(msgid)
                self.assertTrue(got, msgid)
                if expected:
                    self.assertEqual(got, expected)

    def test_t1_pay_band_condition_words(self):
        """pb_pay: the Approval Matrix's condition words for a band change were plain English (SF97, SF100)."""
        if 'pb.bands.proposal' not in self.env:
            self.skipTest('pb_pay not installed')
        self.env['res.lang']._activate_lang('vi_VN')
        model = self.env['pb.bands.proposal']
        vi = model.with_context(lang='vi_VN')._approval_capabilities()['facts']
        en = model.with_context(lang='en_US')._approval_capabilities()['facts']
        self.assertEqual(en['bands_changed']['label'], 'Bands changed')
        self.assertEqual(en['max_move_pct']['label'], 'Biggest move (%)')
        self.assertEqual(en['employees_affected']['label'], 'People in those bands')
        for key in ('bands_changed', 'max_move_pct', 'employees_affected'):
            self.assertNotEqual(vi[key]['label'], en[key]['label'], key)
        # the spec itself keeps its plain English (the shared layer's contract)
        self.assertEqual(model._proposal_fact_specs['bands_changed']['label'], 'Bands changed')

    def test_t1_statutory_yes_no_follow_the_reader(self):
        if 'pb.statutory' not in self.env:
            self.skipTest('pb_statutory not installed')
        self.env['res.lang']._activate_lang('vi_VN')
        fields_ = [{'label': 'on', 'value': True}, {'label': 'off', 'value': False, 'keep_false': True}]
        en = self.env['pb.statutory'].with_context(lang='en_US')._section('X', fields_)
        vi = self.env['pb.statutory'].with_context(lang='vi_VN')._section('X', fields_)
        self.assertEqual([f['value'] for f in en['fields']], ['Yes', 'No'])
        self.assertEqual([f['value'] for f in vi['fields']], ['Có', 'Không'])
