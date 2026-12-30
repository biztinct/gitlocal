"""Run with unittest outside the application registry."""
import ast
import os
from pathlib import Path
import re
import subprocess
import unittest
from xml.etree import ElementTree as ET

from runpy import run_path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = re.compile(
    r'\.(?:sudo|search|search_read|search_count|_search|search_fetch|read|read_group|_read_group|'
    r'browse|with_user|filtered_domain|with_env|with_company)\s*\('
    r'|\b(?:env|execute|getattr)\s*\(|\benv\s*\.\s*cr\b|\b(?:allowed_company_ids|_cr)\b')
BRAND = re.compile(r'\b' + 'od' + 'oo' + r'\b', re.I)


class ReportHygiene(unittest.TestCase):
    def test_providers_use_only_access_doors(self):
        for name in ('report_measures', 'report_engine'):
            self.assertNotRegex((ROOT / 'models' / (name + '.py')).read_text(), FORBIDDEN)

    def test_forbidden_examples(self):
        for call in ('search_count', '_search', 'search_fetch', 'read', 'filtered_domain', 'with_env',
                     'with_company', 'env', 'execute'):
            self.assertRegex('record.' + call + ' (x)', FORBIDDEN)
        for expr in ('self._cr', 'allowed_company_ids', 'getattr(self.env[model], name)', 'self.env.cr'):
            self.assertRegex(expr, FORBIDDEN)

    def test_no_product_brand_in_visible_words(self):
        for path in ROOT.rglob('*'):
            if not path.is_file() or '__pycache__' in path.parts:
                continue
            with self.subTest(file=str(path)):
                if path.suffix != '.py':
                    source = path.read_text()
                    if path.suffix == '.js':
                        # Only the framework import specifier is technical.
                        source = re.sub(r'(?m)^import \{[\w, ]+\} from "@od[o]o/owl";$', '', source)
                    if path.suffix == '.po':
                        # Translator comments and source markers are never displayed.
                        source = re.sub(r'(?m)^#.*$', '', source)
                    if path == ROOT / 'security/report_security.xml':
                        source = re.sub(r'(?m)^</?od[o]o>$', '', source)
                    self.assertNotRegex(source, BRAND)
                    continue
                # Check all literals, including errors, test fixtures and the access kernel.
                tree = ast.parse(path.read_text())
                scopes = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
                docs = {node.body[0].value for node in ast.walk(tree)
                        if isinstance(node, scopes) and ast.get_docstring(node) is not None}
                if path == ROOT / 'reports/wording.py':
                    # The list of words rejected by the wording check.
                    for assignment in tree.body:
                        if isinstance(assignment, ast.Assign) and ast.unparse(assignment.targets[0]) == 'FORBIDDEN_TEXT':
                            docs.update(assignment.value.elts)
                for node in ast.walk(tree):
                    if node not in docs and isinstance(node, ast.Constant) and isinstance(node.value, str):
                        if path == ROOT / 'tests/test_report_store.py' and re.fullmatch(
                                r'od[o]o\.addons\.pb_payai_reports\.models\.[\w.]+', node.value):
                            continue
                        if path == ROOT / 'tests/offline/test_rules_planner.py' and re.fullmatch(
                                r'made in Od[o]o', node.value):
                            continue  # rejected input
                        self.assertNotRegex(node.value, BRAND)

    def test_plain_modules(self):
        for path in (ROOT / 'reports').glob('*.py'):
            self.assertNotRegex(path.read_text(), r'\b(?:from|import)\s+od[o]o\b')

    def test_labels(self):
        tree = ast.parse((ROOT / 'models/report_engine.py').read_text())
        method = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == '_labels')
        mapping = method.body[0].value
        labels = {}
        for key, call in zip(mapping.keys, mapping.values):
            self.assertEqual(ast.unparse(call.func), 'self.env._')
            labels[key.value] = ast.literal_eval(call.args[0])
        catalogue = run_path(str(ROOT / 'reports/catalogue.py'))
        measures = catalogue['MEASURES']
        expected = {key: spec['label'] for key, spec in measures.items()}
        expected.update(catalogue['DIMENSIONS'])
        expected.update({k + '_help': v['help'] for k, v in measures.items() if v['help']})
        self.assertEqual(labels, expected)


class ReportPageHygiene(unittest.TestCase):
    src = ROOT / 'static/src'

    @unittest.skipUnless(os.getenv('PAYAI_R5_BASE'), 'set PAYAI_R5_BASE to check the worker diff')
    def test_worker_scope(self):
        # The document workshop has its own worker in this checkout.
        def git(*args):
            return subprocess.check_output(['git', *args], cwd=ROOT.parent, text=True)

        base = os.environ['PAYAI_R5_BASE']
        scope = ['--', '.', ':(exclude)biz_report_kit/**']
        changed = git('diff', '--name-only', base, *scope).splitlines()
        changed += git('ls-files', '--others', '--exclude-standard', *scope).splitlines()
        for name in changed:
            self.assertTrue(name == 'pb_payai_reports/__manifest__.py' or name.startswith(
                ('pb_payai_reports/static/', 'pb_payai_reports/tests/')), name)
        old = ast.literal_eval(git('show', base + ':pb_payai_reports/__manifest__.py'))
        current = ast.literal_eval((ROOT / '__manifest__.py').read_text())
        for manifest in (old, current):
            manifest.pop('assets', None)
        if 'pb_payai_desk' not in old['depends']:
            old['depends'].insert(old['depends'].index('pb_payai_actions') + 1, 'pb_payai_desk')
        self.assertEqual(current, old)

    def test_assets_are_local_and_complete(self):
        manifest = ast.literal_eval((ROOT / '__manifest__.py').read_text())
        self.assertIn('pb_payai_desk', manifest['depends'])
        assets = manifest['assets']['web.assets_backend']
        expected = [str(p.relative_to(ROOT.parent)) for p in self.src.rglob('*') if p.is_file()]
        self.assertCountEqual(assets, expected)
        for name in assets:
            self.assertTrue((ROOT.parent / name).resolve().is_relative_to(self.src.resolve()))

    def test_template_copy_comes_from_js_or_the_report(self):
        tree = ET.parse(self.src / 'report_page.xml')
        for node in tree.iter():
            with self.subTest(tag=node.tag, attrs=node.attrib):
                if node.tag == 'div' and node.get('class') == 'par-message-copy':
                    self.assertEqual((node.text or '').strip(), '$0')
                elif node.tag != 'attribute':
                    self.assertFalse((node.text or '').strip())
                self.assertFalse((node.tail or '').strip())
                self.assertFalse({'placeholder', 'title', 'aria-label', 'alt'} & node.attrib.keys())
                for key, expr in node.items():
                    if key in ('t-esc', 't-out', 't-att-title', 't-att-aria-label', 't-att-placeholder'):
                        self.assertNotRegex(expr, r'''["'`]''')
        self.assertEqual([node.get('t-out') for node in tree.iter() if 't-out' in node.attrib],
                         ['page.html'])
        self.assertEqual(len(list(tree.iter('style'))), 1)

    def test_javascript_copy_is_translated(self):
        technical = {
            '', ' ', r'\n', '0', 'orm', 'string', 'user', 'assistant', 'pb.payai.report', 'biz.report.job',
            'sheet', 'document', 'controls', 'details', 'mine', 'done', 'failed', 'ds:', 'fig:',
            'a', 'button', 'TABLE', 'title', 'role', 'tabindex', 'aria-label', 'Enter', 'Escape',
            'change', 'keydown', 'pointerdown', '(max-width: 600px)', '[data-fig], [data-ds]',
            '[aria-expanded=true]', 'sheetTitle', '.brk-chart, .brk-scroll', 'region',
        }
        for path in self.src.glob('*.js'):
            source = path.read_text()
            # After removing translations, the remaining literals are only
            # identifiers, selectors, keys, imports and punctuation.
            source = re.sub(r'_t\("(?:[^"\\]|\\.)*"', '_t(', source)
            for line in source.splitlines():
                if line.strip().startswith(('import ', '//', 'static template = ')):
                    continue
                for _, word in re.findall(r'''(["'`])(.*?)\1''', line):
                    with self.subTest(file=path.name, literal=word):
                        if not re.fullmatch(r'rpc_[a-z_]+', word):
                            self.assertIn(word, technical)

    def test_chat_extensions_target_existing_elements(self):
        # Pin each insertion to a single real host, without changing the hosts.
        folder = ROOT.parent / 'pb_payroll_ai_insights/static/src/components/ai_insight_chat'
        hosts = {t.get('t-name'): t for path in folder.glob('*.xml') for t in ET.parse(path).getroot()}
        extensions = ET.parse(self.src / 'report_page.xml').findall('t[@t-inherit]')
        self.assertEqual(len(extensions), 3)
        for extension in extensions:
            host = hosts[extension.get('t-inherit')]
            self.assertEqual(extension.get('t-inherit-mode'), 'extension')
            for xpath in extension.findall('xpath'):
                name = re.fullmatch(r"//div\[hasclass\('([^']+)'\)\]", xpath.get('expr')).group(1)
                matches = [el for el in host.iter('div') if name in el.get('class', '').split()]
                self.assertEqual(len(matches), 1, name)

    def test_saved_report_date_contrast(self):
        tokens = (ROOT.parent / 'biz_theme/static/src/scss/vu_tokens.scss').read_text()
        palette = dict(re.findall(r'(--vuf-[\w-]+):\s*#([0-9a-fA-F]{6});', tokens))
        styles = (self.src / 'report_page.scss').read_text()
        menu = styles.split('.par-menu {', 1)[1].split('\n}', 1)[0]
        self.assertIn('small { display: block; color: var(--pc-ink); }', menu)
        self.assertIn('background: var(--pc-card);', menu)
        self.assertIn('&:hover, &:focus-visible { background: var(--pc-brand-soft); }', menu)

        def lightness(name):
            token = re.search(r'--pc-' + name + r': var\((--vuf-[\w-]+),', styles).group(1)
            rgb = bytes.fromhex(palette[token])
            values = [channel / 255 for channel in rgb]
            linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in values]
            return sum(w * v for w, v in zip((.2126, .7152, .0722), linear)) + .05

        for state, bg in [('rest', 'card'), ('hover', 'brand-soft'), ('focus', 'brand-soft')]:
            self.assertGreaterEqual(lightness(bg) / lightness('ink'), 4.5, state)

    def test_desk_and_sheet_controls(self):
        tree = ET.parse(self.src / 'report_page.xml')
        for name in ('Panel', 'Changing'):
            node = tree.find(f"t[@t-name='pb_payai_reports.{name}']")[0]
            self.assertIn('!reportBlocked', node.get('t-if'))
        title = tree.find(".//h2[@t-ref='sheetTitle']")
        self.assertEqual(title.get('tabindex'), '-1')
        self.assertIn('autofocus', title.attrib)
        self.assertIn('page.title', title.get('t-esc'))
        self.assertIn('ui.detail.titles.get(col)', tree.find('.//th').get('t-esc'))
        self.assertEqual(tree.find('.//td').get('t-esc'), 'row[col]')
