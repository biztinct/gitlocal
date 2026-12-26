"""Screen text, translations, icons and action entry points."""
import ast
import re

import polib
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

    def test_22_visible_messages_and_action_names_in_both_languages(self):
        module = ROOT.name
        manifest = ast.literal_eval((ROOT/'__manifest__.py').read_text())
        self.assertNotRegex(manifest['name']+' '+manifest['summary'], r'(?i)odoo')
        model = ast.parse((ROOT/'models/policy_studio.py').read_text())
        messages = {expr.args[0].value for expr in ast.walk(model) if isinstance(expr, ast.Call)
                    and isinstance(expr.func, ast.Name) and expr.func.id=='_' and expr.args
                    and isinstance(expr.args[0], ast.Constant)}
        for path in (ROOT/'static/src').rglob('policy_*'):
            if path.suffix == '.js':
                messages.update(re.findall(r'_t\(\s*"([^"]+)"', path.read_text()))
            if path.suffix == '.xml':
                messages.update(t.strip() for t in etree.parse(str(path)).xpath('//text()')
                                if re.search(r'[A-Za-z]', t.strip()))
        for msg in messages:
            self.assertNotRegex(msg, FORBIDDEN)
        for name in (module+'.pot', 'vi_VN.po', 'id_ID.po'):
            catalog=polib.pofile(str(ROOT/'i18n'/name))
            for msg in messages:
                entry=catalog.find(msg)
                self.assertIsNotNone(entry, (name, msg))
                if name.endswith('.po'):
                    self.assertTrue(entry.msgstr, (name, msg))
                    self.assertNotRegex(entry.msgstr, r'(?i)odoo')
        palette=(ROOT/'static/src/js/leave_setup_palette.js').read_text().split('palette.add("wf_leave_policies"',1)[1]
        self.assertIn('hr_holidays.group_hr_holidays_manager',palette)
        self.assertIn('pb_leave_setup.action_pb_leave_policies',palette)

    def test_23_existing_policy_fields_use_the_studio(self):
        links = {
            'policy_operation_form': 'edition_id',
            'policy_year_opening_list': 'edition_id',
            'policy_year_opening_form': 'edition_id',
            'policy_posting_form': 'edition_id',
            'policy_settlement_form': 'edition_id',
            'policy_employee_form': 'pb_leave_policy_id',
        }
        for view_id, field in links.items():
            with self.subTest(view=view_id):
                arch = self.env.ref('pb_timeoff.' + view_id)._get_combined_arch()
                self.assertEqual(arch.xpath('//field[@name=$field]/@widget', field=field),
                                 ['pblp_policy_link'])
