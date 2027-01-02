# -*- coding: utf-8 -*-
"""The words: no brand, no emoji, and a Vietnamese twin for every string."""
import ast
import re
from pathlib import Path
from odoo.modules.module import get_module_path

import polib

from odoo.tests import TransactionCase, tagged

ROOT = Path(__file__).resolve().parents[1]
EMOJI = re.compile('[\U0001F000-\U0001FAFF\u2600-\u27BF]')


def python_words():
    """Every literal handed to `_`, `env._` or `_lt` in the module."""
    out = set()
    for folder in ('desk', 'models'):
        for path in (ROOT / folder).glob('*.py'):
            for node in ast.walk(ast.parse(path.read_text())):
                if not isinstance(node, ast.Call) or not node.args:
                    continue
                name = getattr(node.func, 'attr', getattr(node.func, 'id', ''))
                first = node.args[0]
                if name in ('_', '_lt') and isinstance(first, ast.Constant):
                    out.add(first.value)
    return out


@tagged('post_install', '-at_install', 'payai_desk')
class TestDeskWords(TransactionCase):

    def test_every_word_has_a_twin(self):
        po = polib.pofile(str(ROOT / 'i18n/vi_VN.po'))
        entries = {e.msgid: e for e in po}
        words = python_words()
        self.assertGreater(len(words), 60)
        self.assertFalse(sorted(words - set(entries)))
        for entry in entries.values():
            self.assertTrue(entry.msgstr, entry.msgid)
            self.assertFalse(EMOJI.search(entry.msgid + entry.msgstr))
            self.assertNotRegex(entry.msgid + entry.msgstr, r'(?i)odoo')
            holes = re.compile(r'%(?:\(\w+\))?s')
            self.assertEqual(sorted(holes.findall(entry.msgid)),
                             sorted(holes.findall(entry.msgstr)), entry.msgid)

    def test_vietnamese_reaches_the_reader(self):
        if not self.env['res.lang']._get_data(code='vi_VN'):
            self.skipTest('Vietnamese is not installed')
        from ..desk.registry import CHECKS
        env = self.env(context=dict(self.env.context, lang='vi_VN'))
        self.assertEqual(env._(CHECKS['biz.approval.request'][1]['label']),
                         'Đã kiểm tra yêu cầu có bị kẹt không')

    def test_labels_have_no_brand(self):
        for model in ('payai.desk.case', 'payroll.ai.config'):
            for name, info in self.env[model].fields_get().items():
                text = '%s %s' % (info.get('string'), info.get('help') or '')
                if name.startswith('desk_') or model == 'payai.desk.case':
                    self.assertNotRegex(text, r'(?i)odoo', name)


    def test_async_desk_answers_check_the_chat_before_showing(self):
        root = Path(get_module_path('pb_payai_desk')) / 'static/src/js'
        embedded = (root / 'desk_chat.js').read_text()
        local = (root / 'desk_coach.js').read_text()
        self.assertIn('if (!work.visible()) return;', embedded)
        self.assertIn('if (work.visible() && (spoken || this.state.ttsOn))', embedded)
        self.assertIn('if (!this._sameChat(null, version)) return;', local)
