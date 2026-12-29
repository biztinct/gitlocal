"""Run with unittest outside the application registry."""
import ast
from pathlib import Path
import re
import unittest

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
                    self.assertNotRegex(path.read_text(), BRAND)
                    continue
                # Check all literals, including errors, test fixtures and the access kernel.
                tree = ast.parse(path.read_text())
                scopes = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
                docs = {node.body[0].value for node in ast.walk(tree)
                        if isinstance(node, scopes) and ast.get_docstring(node) is not None}
                for node in ast.walk(tree):
                    if node not in docs and isinstance(node, ast.Constant) and isinstance(node.value, str):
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
