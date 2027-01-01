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
MOCK_TARGET_FILES = {ROOT / 'tests' / name for name in ('test_report_store.py', 'test_insights.py')}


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
                    if path.suffix == '.xml':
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
                        if path in MOCK_TARGET_FILES and re.fullmatch(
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
            'explainButton', 'insightsTitle', 'finding', 'unusual', 'check', 'nearest', 'smooth', '.par-chart-explanation',
            'payai_report', 'report', '[data-par-chart-id="${chart.id}"]',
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

    def test_explanation_markup_escapes_text_and_wires_both_controls(self):
        tree = ET.parse(self.src / 'report_page.xml')
        panel = tree.find(".//section[@class='par-insights']")
        self.assertEqual(panel.get('t-if'), 'groups.length')
        self.assertEqual(panel.get('t-att-aria-label'), 'labels.insights')
        self.assertEqual(panel.find('.//h2').get('tabindex'), '-1')
        self.assertEqual(panel.find('.//li').get('t-esc'), 'item.text')
        self.assertIsNone(panel.find('.//*[@t-out]'))
        self.assertNotIn('innerHTML', (self.src / 'report_page.js').read_text())
        drawer = tree.find(".//t[@t-name='pb_payai_reports.ReportPage']")
        header = drawer.find('.//header')
        controls = list(header.iter('button'))
        explain = next(button for button in controls if button.get('t-on-click') == 'props.explain')
        update = next(button for button in controls if button.get('t-on-click') == 'props.refresh')
        self.assertEqual(explain.get('t-if'), 'showExplain')
        self.assertEqual(explain.get('t-att-disabled'), '!!report.pending')
        button_group = next(group for group in header.findall('t') if explain in list(group))
        self.assertEqual(button_group.get('t-if'), 'page')
        self.assertEqual(controls.index(explain) + 1, controls.index(update))
        suggestions = drawer.find(".//div[@class='payai-followups par-suggestions']")
        self.assertEqual(suggestions[0].get('t-if'), 'canSuggestExplanation')
        self.assertEqual(suggestions[0].get('t-on-click'), 'props.explain')
        self.assertEqual(drawer.find(".//div[@role='alert']").get('t-esc'), 'report.error')

    def test_chart_explanation_extends_the_chat_chart_and_escapes_text(self):
        manifest = ast.literal_eval((ROOT / '__manifest__.py').read_text())
        assets = manifest['assets']['web.assets_backend']
        prefix = 'pb_payai_reports/static/src/'
        chat = assets.index(prefix + 'chat_patch.js')
        self.assertEqual(assets[chat + 1:chat + 3],
                         [prefix + 'chart_explain_patch.' + ext for ext in ('js', 'xml')])
        template = ET.parse(self.src / 'chart_explain_patch.xml')
        extension = template.find("t[@t-inherit='pb_payroll_ai_insights.ChatChart']")
        self.assertEqual(extension.get('t-inherit-mode'), 'extension')
        xpath = extension.find('xpath')
        self.assertEqual(xpath.get('position'), 'after')
        host = ROOT.parent / 'pb_payroll_ai_insights/static/src/components/chart_renderer/chart_renderer.xml'
        chart = ET.parse(host).find("t[@t-name='pb_payroll_ai_insights.ChatChart']")
        anchor = re.fullmatch(r"//button\[hasclass\('([^']+)'\)\]", xpath.get('expr')).group(1)
        self.assertEqual(len(chart.findall(f"button[@class='{anchor}']")), 1)
        button = xpath.find('.//button')
        self.assertEqual(button.get('t-if'), 'canExplainChart')
        self.assertEqual(button.get('t-att-disabled'), '!!props.message.explaining')
        self.assertIn('props.message.explaining', button.get('t-att-aria-busy'))
        self.assertEqual(xpath.find(".//div[@role='status']").get('t-esc'), 'props.message.explainNote')
        panel = xpath.find(".//section[@class='par-insights']")
        self.assertEqual(panel.get('t-if'), 'groups.length')
        self.assertEqual(panel.find('.//li').get('t-esc'), 'item.text')
        for ext in ('js', 'xml'):
            self.assertNotRegex((self.src / f'chart_explain_patch.{ext}').read_text(), r't-out|\bmarkup\b|innerHTML')
        grouping = (self.src / 'report_page.js').read_text().split('export class ReportPage', 1)[0]
        self.assertEqual(re.findall(r'kind: "([a-z]+)"', grouping), ['finding', 'unusual', 'check'])
        self.assertIn('.filter((group) => group.items.length)', grouping)

    def test_explanation_translations_have_source_markers(self):
        field_path = ROOT / 'models/report_config.py'
        field = next(node.value for node in ast.walk(ast.parse(field_path.read_text()))
                     if isinstance(node, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id == 'report_insights' for t in node.targets))
        field_help = next(ast.literal_eval(k.value) for k in field.keywords if k.arg == 'help')
        expected = {
            'static/src/report_page.js': [
                'Explain this report', 'Reading the report…', 'What this report shows', 'AI',
                'Close report explanation', 'Main findings', 'Unusual values', 'Worth checking',
                'Written by AI from the figures in this report. Every number comes from the report itself.',
                'Report explained',
            ],
            'static/src/chat_patch.js': [
                'Explain this report', 'I have explained your report: %s',
                'I have explained the chart above.',
            ],
            'static/src/chart_explain_patch.js': [
                'Explain this chart', 'Explaining…', 'Explain again', 'What this chart shows', 'AI',
                'Written by AI from the figures in this chart. Every number comes from the chart itself.',
                'I could not explain this chart this time. Please try again.',
            ],
            'models/report_store.py': [
                'Explain this report', 'Report explained', 'I have explained your report: %s',
                'There are no figures in this report to explain.',
                'I could not explain this report this time. Please try again.',
                'PayAI needs an AI connection to explain a report. Please ask your administrator.',
                'Please make or open a report first. Then ask me to explain it.',
                'These figures were made for other companies. Press Update figures, then ask again.',
                'Explaining reports with AI is switched off for a company in this report. '
                'An administrator can switch it on in Settings, under AI providers.',
            ],
            'models/report_config.py': ['Explain reports with AI', field_help],
            'models/provider_settings.py': ['Choose whether PayAI can explain reports.'],
        }
        for path in (ROOT / 'i18n').glob('*.po'):
            entries = {}
            for block in path.read_text().split('\n\n'):
                match = re.search(r'^msgid (".*"(?:\n".*")*)\nmsgstr (".*"(?:\n".*")*)', block, re.M)
                if match:
                    entries[ast.literal_eval(f'({match[1]})')] = (block, ast.literal_eval(f'({match[2]})'))
            for source, messages in expected.items():
                marker = 'javascript' if source.endswith('.js') else 'python'
                for message in messages:
                    with self.subTest(language=path.stem, source=source, message=message):
                        block, translation = entries[message]
                        self.assertTrue(translation)
                        self.assertIn('#. module: pb_payai_reports', block)
                        self.assertIn('#. od' + 'oo-' + marker, block)
                        self.assertIn('#: code:addons/pb_payai_reports/' + source + ':0', block)
            for message, field_name in [('Explain reports with AI', 'field_description'), (field_help, 'help')]:
                self.assertIn(f'#: model:ir.model.fields,{field_name}:'
                              'pb_payai_reports.field_payroll_ai_config__report_insights', entries[message][0])

    def test_settings_switch_extends_both_connection_editors(self):
        from lxml import etree

        parent = ROOT.parent / 'pb_payroll_ai_insights'
        component = etree.parse(str(parent / 'static/src/components/provider_settings/provider_settings.xml'))
        patch = ET.parse(self.src / 'provider_settings_patch.xml')
        extension = patch.find("t[@t-inherit]")
        template = component.find(f"t[@t-name='{extension.get('t-inherit')}']")
        self.assertIsNotNone(template)
        xpath = extension.find('xpath')
        matches = template.xpath('.' + xpath.get('expr'))
        self.assertEqual(len(matches), 1)
        self.assertIsNotNone(matches[0].find("input[@name='desk_enabled']"))
        callers = component.find("t[@t-name='pb_payroll_ai_insights.ProviderConnections']")
        self.assertTrue(callers.findall(f".//t[@t-call='{extension.get('t-inherit')}']"))
        self.assertEqual(xpath.get('position'), 'after')
        self.assertEqual(xpath.find('.//input').get('t-model'), 'state.reportInsights')
        self.assertEqual(xpath.find('.//small').get('t-esc'), 'state.report_insights_field.help')

        form = ET.parse(ROOT / 'views/report_config_views.xml')
        view = ET.parse(parent / 'views/payroll_ai_config_views.xml')
        self.assertIsNotNone(view.find(".//record[@id='view_payroll_ai_config_form']//field[@name='is_active']"))
        self.assertEqual(form.find(".//field[@name='inherit_id']").get('ref'),
                         'pb_payroll_ai_insights.view_payroll_ai_config_form')
        self.assertEqual(form.find(".//field[@name='report_insights']").get('invisible'), "purpose != 'insights'")
