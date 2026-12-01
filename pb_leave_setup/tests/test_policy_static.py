"""Screen text, translations, icons and action entry points."""
import re
from pathlib import Path

from lxml import etree
from odoo.tests import TransactionCase, tagged


ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = re.compile(r'\b(?:odoo|editions?|absences?|proration|funding|treatment|divisor|postings?|allocations?|native)\b', re.I)


@tagged('post_install', '-at_install', 'pb_leave_policy_studio')
class TestPolicyStatic(TransactionCase):
    def test_22_policy_assets(self):
        icon_text = (ROOT.parent / 'pb_import_kit/static/src/js/import_icons.js').read_text()
        known = set(re.findall(r'^    (\w+):', icon_text, re.M))
        pot = (ROOT/'i18n/pb_leave_setup.pot').read_text()
        for path in (ROOT/'static/src').rglob('policy_*'):
            source = path.read_text()
            self.assertNotRegex(source, '[\U0001F000-\U0001FAFF]', str(path))
            for name in re.findall(r"""\b(?:icon|gsIcon)\(\s*['"](\w+)""", source):
                self.assertIn(name, known)
            if path.suffix == '.xml':
                for msg in etree.parse(str(path)).xpath('//text() | //@title | //@aria-label'):
                    self.assertNotRegex(msg, FORBIDDEN)
            if path.suffix == '.js' and '_t(' in source:
                self.assertIn('import { _t } from "@web/core/l10n/translation";', source)
                for m in re.finditer(r'\b_t\(\s*(.)', source):
                    self.assertIn(m[1], ('"', "'"))
                for msg in re.findall(r'\b_t\(\s*"((?:\\.|[^"\\])*)"', source):
                    self.assertNotRegex(msg, FORBIDDEN)
                    self.assertIn('msgid "' + msg + '"', pot)
        for name, tag in [('home', 'pb_leave_policies'), ('studio', 'pb_leave_policy_studio')]:
            self.assertIn('add("' + tag + '"', (ROOT/('static/src/js/policy_' + name + '.js')).read_text())
            self.assertIn('>' + tag + '<', (ROOT/'views/leave_setup_actions.xml').read_text())
