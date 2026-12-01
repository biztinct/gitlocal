import ast
import re
from pathlib import Path

from lxml import etree
from odoo.tests import TransactionCase, tagged


ROOT = Path(__file__).resolve().parents[1]
TECH = re.compile(r'@odoo/owl|@odoo-module|</?odoo[ >]|from odoo\b|odoo-javascript|odoo-python')


@tagged('post_install', '-at_install', 'pb_leave_policy_studio')
class TestGuidedStudioStatic(TransactionCase):

    def _sources(self):
        source = ROOT / 'static/src'
        for path in source.rglob('*'):
            if path.is_file():
                yield path, path.read_text()

    def test_22_visible_words_icons_translations_and_actions(self):
        kit = (ROOT.parent / 'pb_import_kit/static/src/js/import_icons.js').read_text()
        icons = set(re.findall(r'^    (\w+):', kit, re.M))
        manifest = ast.literal_eval((ROOT / '__manifest__.py').read_text())
        self.assertNotRegex(manifest['name'] + manifest['summary'], r'(?i)odoo')
        catalogue = (ROOT / 'i18n' / (ROOT.name + '.pot')).read_text()
        for path, source in self._sources():
            self.assertNotRegex(TECH.sub('', source), r'(?i)\bodoo\b', str(path))
            self.assertNotRegex(source, '[\U0001F000-\U0001FAFF]', str(path))
            for icon in re.findall(r"""\b(?:icon|gsIcon)\(\s*['"](\w+)""", source):
                self.assertIn(icon, icons)
            if path.suffix == '.js' and '_t(' in source:
                self.assertIn('import { _t } from "@web/core/l10n/translation";', source)
                for call in re.finditer(r'\b_t\(\s*(.)', source):
                    self.assertIn(call[1], ('"', "'"), str(path))
                for msg in re.findall(r'\b_t\(\s*"((?:\\.|[^"\\])*)"', source):
                    self.assertIn('msgid "' + msg + '"', catalogue, str(path))

    def test_23_shell_has_no_screen_specific_words(self):
        forbidden = r'(?i)\b(?:leave|pay|employee|policy)\b'
        for path, source in self._sources():
            if path.suffix == '.xml':
                for text in etree.fromstring(source.encode()).xpath('//text()'):
                    self.assertNotRegex(text, forbidden)
            if path.suffix == '.js':
                for text in re.findall(r'\b_t\(\s*"([^"]*)"', source):
                    self.assertNotRegex(text, forbidden)
