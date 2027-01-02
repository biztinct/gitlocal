# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""The language files parse, and every entry has the three things the loader
needs (copied from pb_me_trip's gate):

1. `#. module: pb_remote_work` first — missing → the registry load crashes;
2. `#. odoo-python` / `#. odoo-javascript` after it for a code occurrence —
   missing → the entry is silently dropped;
3. an occurrence (`#: code:…` / `#: model_terms:…`) — missing → dropped.

Plus: no empty msgstr, no vendor name in a msgstr, every word of each page has
a line FOR THAT VIEW, and every `_()` / `_lt()` / `env._()` literal of the
module's Python is in both files.
"""
import ast
import os
import re

from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged
from odoo.tools.translate import PoFileReader, xml_translate

MODULE = 'pb_remote_work'
_FILES = ('vi_VN.po', 'id_ID.po')
_TEMPLATES = ('portal_breadcrumbs_remote', 'portal_my_home_remote', 'work_nav_remote',
              'rw_toast', 'rw_alert', 'rw_meter_row', 'rw_summary', 'rw_tz',
              'portal_my_remote', 'portal_remote_missing',
              'schedule_office_day', 'pbme_week_office_day', 'pbme_card_office_day')


def _path(name):
    return os.path.join(get_module_path(MODULE), 'i18n', name)


@tagged('post_install', '-at_install')
class TestRemotePoGate(TransactionCase):

    def _entries(self, name):
        try:
            import polib
        except ImportError:
            self.skipTest('polib is not installed on this server')
        return [e for e in polib.pofile(_path(name)) if not e.obsolete]

    def test_p01_files_parse(self):
        for name in _FILES:
            with open(_path(name), 'rb') as fh:
                self.assertTrue(list(PoFileReader(fh)), name)

    def test_p02_three_rules_and_no_empty_line(self):
        for name in _FILES:
            for entry in self._entries(name):
                comment = entry.comment or ''
                self.assertTrue(comment.startswith('module: %s' % MODULE),
                                '%s: %r has no module line' % (name, entry.msgid))
                self.assertTrue(entry.occurrences, '%s: %r has no occurrence' % (name, entry.msgid))
                if any(o[0].startswith('code:') for o in entry.occurrences):
                    self.assertTrue('odoo-python' in comment or 'odoo-javascript' in comment,
                                    '%s: %r lacks the odoo-python marker' % (name, entry.msgid))
                self.assertTrue(entry.msgstr, '%s: %r is untranslated' % (name, entry.msgid))
                self.assertNotRegex(entry.msgstr.lower(), r'\bodoo\b', entry.msgid)

    def test_p03_every_page_word_has_a_line_for_its_view(self):
        for name in _FILES:
            have = {}
            for entry in self._entries(name):
                for occurrence, _line in entry.occurrences:
                    have.setdefault(occurrence, set()).add(entry.msgid)
            missing = []
            for xmlid in _TEMPLATES:
                view = self.env.ref('%s.%s' % (MODULE, xmlid))
                terms = set()
                xml_translate(terms.add, view.with_context(lang='en_US').arch_db)
                terms = {t for t in terms if re.search(r'[A-Za-z]', t)}
                got = have.get('model_terms:ir.ui.view,arch_db:%s.%s' % (MODULE, xmlid), set())
                missing += ['%s: %s' % (xmlid, t) for t in sorted(terms - got)]
            self.assertEqual(missing, [], '%s: page words with no line for their view' % name)

    def test_p04_code_words_have_a_line(self):
        root = get_module_path(MODULE)
        for name in _FILES:
            have = {e.msgid for e in self._entries(name)}
            missing = []
            for folder in ('models', 'controllers'):
                for file_name in sorted(os.listdir(os.path.join(root, folder))):
                    if not file_name.endswith('.py'):
                        continue
                    with open(os.path.join(root, folder, file_name), encoding='utf-8') as fh:
                        tree = ast.parse(fh.read())
                    for node in ast.walk(tree):
                        if not (isinstance(node, ast.Call) and node.args
                                and isinstance(node.args[0], ast.Constant)
                                and isinstance(node.args[0].value, str)):
                            continue
                        func = node.func
                        named = isinstance(func, ast.Name) and func.id in ('_', '_lt')
                        env_call = isinstance(func, ast.Attribute) and func.attr == '_'
                        if (named or env_call) and node.args[0].value not in have:
                            missing.append('%s: %s' % (file_name, node.args[0].value))
            self.assertEqual(missing, [], '%s: code words with no line' % name)

    def test_p05_the_app_name_has_no_vendor_name(self):
        manifest = ast.literal_eval(open(os.path.join(get_module_path(MODULE), '__manifest__.py')).read())
        for key in ('name', 'summary'):
            self.assertNotRegex(manifest[key].lower(), r'\bodoo\b')
