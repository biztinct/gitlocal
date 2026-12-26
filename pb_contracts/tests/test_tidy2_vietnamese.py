# -*- coding: utf-8 -*-
"""SETTINGSFLOW tidy 2 (2026-12-09), item 1 — T1 and T2.

A PARTIAL `.pot` silently drops a module's Vietnamese: `PoFileReader` merges
the `.pot` into `vi_VN.po`, every `.po` entry missing from the `.pot` becomes
obsolete, and obsolete entries are skipped (ledger SF90 — before this phase
only 11 of the 349 entries here reached a screen). The `.pot` is now a full
export, and this test keeps it that way: every Vietnamese entry must be
readable, carry the right code flag, and a sample must reach the reader.
"""
import logging
import os

import polib

from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged
from odoo.tools.translate import PoFileReader, code_translations

from odoo.addons.pb_contracts.models.contract_approval import FACT_WORDS, TERM_WORDS

MODULE = 'pb_contracts'


def _po_paths(module):
    root = os.path.join(get_module_path(module), 'i18n')
    return os.path.join(root, 'vi_VN.po'), os.path.join(root, '%s.pot' % module)


def _readable(po_path):
    """{msgid: [rows]} exactly as the server reads the file (with the .pot merged)."""
    out = {}
    log = logging.getLogger('odoo.tools.translate')
    log.disabled = True
    try:
        with open(po_path, 'rb') as fh:
            for row in PoFileReader(fh):
                out.setdefault(row['src'], []).append(row)
    finally:
        log.disabled = False
    return out


class Tidy2PoChecks:
    """Shared by pb_contracts and pb_group (each test module sets MODULE)."""

    MODULE = None

    def _check_every_entry_readable(self):
        po_path, pot_path = _po_paths(self.MODULE)
        self.assertTrue(os.path.exists(pot_path))
        entries = [e for e in polib.pofile(po_path) if e.msgid and e.msgstr and not e.obsolete]
        self.assertGreater(len(entries), 300)
        readable = _readable(po_path)
        lost = sorted(e.msgid for e in entries if e.msgid not in readable)
        self.assertFalse(lost, 'Vietnamese entries no screen can read (obsolete against the .pot): %s' % lost[:20])
        pot_ids = {e.msgid for e in polib.pofile(pot_path)}
        self.assertFalse(sorted({e.msgid for e in entries} - pot_ids)[:20], 'entries missing from the .pot')
        # every code row carries the flag its occurrence needs
        wrong = []
        for e in entries:
            for occurrence, _line in e.occurrences:
                if not occurrence.startswith('code:'):
                    continue
                need = 'odoo-python' if occurrence.endswith('.py') else 'odoo-javascript'
                if need not in (e.comment or ''):  # `#. odoo-python` is an extracted comment, not a `#,` flag
                    wrong.append('%s (%s)' % (e.msgid, need))
        self.assertFalse(wrong[:20], 'code entries without their flag')
        # T2: no product name leaks into a Vietnamese string
        self.assertFalse([e.msgid for e in entries if 'odoo' in e.msgstr.lower()])


@tagged('post_install', '-at_install')
class TestTidy2Vietnamese(TransactionCase, Tidy2PoChecks):

    MODULE = MODULE

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('vi_VN')
        cls.env['ir.module.module']._load_module_terms([MODULE], ['vi_VN'], overwrite=True)

    def test_t1_every_entry_readable(self):
        self._check_every_entry_readable()

    def test_t1_sample_reaches_the_reader(self):
        vi = self.env(context=dict(self.env.context, lang='vi_VN'))
        # 1 + 2: the request rows and the Approval Matrix's condition words (python, marked `_lt`)
        # (a word is taken out of its dict first: a literal inside `_(...)` would be exported as a term, SF97)
        wage, new_wage = TERM_WORDS['wage'], FACT_WORDS['wage']
        self.assertEqual(vi._(wage), 'Lương tháng')
        facts = self.env['pb.contract.proposal'].with_context(lang='vi_VN')._approval_capabilities()['facts']
        self.assertEqual(facts['wage']['label'], vi._(new_wage))
        self.assertNotEqual(facts['wage']['label'], 'New monthly pay')
        en = self.env['pb.contract.proposal'].with_context(lang='en_US')._approval_capabilities()['facts']
        self.assertEqual(en['wage']['label'], 'New monthly pay')
        # 3 + 4: the board's words (browser catalogue)
        web = code_translations.get_web_translations(MODULE, 'vi_VN')
        messages = {m['id']: m['string'] for m in web.get('messages', [])}
        self.assertEqual(messages.get('Try again'), 'Thử lại')
        self.assertEqual(messages.get('Ending soon'), 'Sắp kết thúc')
        # 5: a field label stored in the database
        field = self.env['ir.model.fields']._get('pb.contract.proposal', 'title_text')
        self.assertEqual(field.with_context(lang='vi_VN').field_description, 'Tiêu đề')
