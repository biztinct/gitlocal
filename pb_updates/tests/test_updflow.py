"""The workbook is the source of truth for the five job previews."""
import ast
import base64
import hashlib
import io
import json
import os
import re
import time
from pathlib import Path
from unittest.mock import patch

from lxml import etree
import openpyxl
import polib
from freezegun import freeze_time

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tools.translate import PoFileReader
from .test_updates_p3a import csv_b64
from .test_updates_p3b import HEAD, P3bCommon

ROOT = Path(__file__).resolve().parents[1]


def workbook_signature(book):
    """Include the hidden sheets and comments, independent of ZIP timestamps."""
    contents = [
        (sheet.title, sheet.sheet_state, [
            (cell.coordinate, cell.value, (cell.comment.text, cell.comment.author) if cell.comment else None)
            for row in sheet for cell in row
        ]) for sheet in book
    ]
    return hashlib.sha256(json.dumps(contents, default=str, ensure_ascii=False).encode()).hexdigest()


@tagged('post_install', '-at_install', 'pb_updates', 'pb_updflow')
class TestUpdateFlow(P3bCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.service = cls.env['pb.updates.desk']
        category = cls.env['hr.salary.rule.category'].search([], limit=1)
        cls.env['hr.formula.rule'].create({
            'name': 'DEMO Flow bonus', 'code': 'FLOWBON', 'column_type': 'input',
            'config_id': cls.monthly.id, 'sequence': 10, 'default_value': 0,
            'value_kind': 'money', 'net_role': 'earning', 'appears_on_payslip': True,
            'category_id': category.id,
        })
        cls.leave_type = cls.env['hr.leave.type'].create({
            'name': 'DEMO Flow annual', 'requires_allocation': True,
            'request_unit': 'day', 'company_id': cls.company.id,
            'country_id': False, 'allocation_validation_type': 'no_validation',
            'pb_policy_category': 'annual',
        })

    def compare(self, job, service=None, **options):
        service = self.service if service is None else service
        method = {'new': 'download_joiner_sheet', 'change': 'download_sheet',
                  'oneoff': 'download_oneoff_sheet', 'leave': 'download_leave_sheet',
                  'ytd': 'download_ytd_sheet'}[job]
        actual = service.sheet_headings(job, **options)
        args = dict(options)
        if job == 'ytd':
            args['covers_to'] = args.pop('cutover')
        result = getattr(service, method)(**args)
        self.assertTrue(result['ok'], result.get('msg'))
        self.assertTrue(actual['ok'], actual.get('msg'))
        wb = openpyxl.load_workbook(io.BytesIO(base64.b64decode(result['file_b64'])))
        self.assertEqual([h['label'] for h in actual['heads']], [c.value for c in wb.active[1]])
        self.assertEqual(actual['people'], result['rows'])
        self.assertEqual(actual['total'], len(actual['heads']))
        return actual, wb

    def test_01_topic_combinations(self):
        keys = [t['key'] for t in self.service.get_home()['topics'] if t['count']]
        for selection in [[k] for k in keys] + [keys, [k for k in keys if k != 'bank']]:
            with self.subTest(selection=selection):
                self.compare('change', topic_keys=selection)

    def test_filtered_downloads_and_previews(self):
        home = self.service.get_home()
        scope = {'pbf': {'department': [self.kitchen.id]}}
        disjoint = {'pbf': {'department': [self.dining.id]}, 'search': self.ann.name}
        for job, options in [('change', {'topic_keys': ['employee', 'component']}),
                             ('oneoff', {'month': home['oneoff']['this_month']}),
                             ('leave', {'cutover': home['leave']['today']}),
                             ('ytd', {'cutover': home['ytd']['default']})]:
            with self.subTest(job=job):
                result, book = self.compare(job, filters=scope, **options)
                self.assertEqual(result['people'], 1)
                self.assertEqual(book.active['B2'].value, self.ann.name)
                empty = self.service.sheet_headings(job, filters=disjoint, **options)
                self.assertTrue(empty['empty_selection'])
                self.assertEqual(empty['people'], 0)
        blank = self.service.sheet_headings('new', filters=scope)
        self.assertEqual(blank, self.service.sheet_headings('new'))

    def test_02_joiner_schemes_and_required_columns(self):
        for config in [0, self.monthly.id]:
            for advance in (True, False):
                with patch.object(type(self.service), '_company_has_advances', return_value=advance):
                    result, wb = self.compare('new', config_id=config)
                    needed = [h['label'] for h in result['heads'] if h['need']]
                    self.assertEqual(len(needed), 3)
                    cards = self.service._desk()._cards(0)
                    self.assertCountEqual(needed, [wb.active['B1'].value,
                        cards['f:hr.employee:department_id']['label'],
                        cards['f:hr.contract:date_start']['label']])
                    self.assertEqual('Mid-month advance' in [h['label'] for h in result['heads']], advance)

    def test_03_oneoff_month(self):
        self.compare('oneoff', month=fields.Date.today().replace(day=1).isoformat())

    def test_04_leave_policy_columns(self):
        policy = self.env['pb.leave.policy.edition'].with_company(self.company).create({
            'name': 'DEMO Flow policy', 'code': 'DEMO_FLOW', 'company_id': self.company.id,
            'country_id': self.env.ref('base.vn').id, 'effective_from': '2026-01-01',
            'source_reference': 'DEMO Flow leave fixture',
        })
        self.ann.pb_leave_policy_id = policy
        result, _book = self.compare('leave', cutover=self.service._leave_today().isoformat(),
                                     type_ids=[self.leave_type.id])
        self.assertEqual(result['total'], 6)

    def test_05_year_to_date_source(self):
        result, _book = self.compare('ytd', cutover=self.service.get_home()['ytd']['default'])
        self.assertEqual(result['heads'][-1]['label'], 'Source')

    def test_07_large_preview_latency(self):
        if not os.environ.get('UPDFLOW_TIMING_FIXTURE'):
            self.skipTest('Requires the 2,000-person DEMO fixture')
        admin = self.env.ref('base.user_admin')
        service = self.service.with_user(admin).with_context(allowed_company_ids=[admin.company_id.id])
        home = service.get_home()
        self.assertGreaterEqual(home['people_count'], 2000)
        for job, args in [('new', {}), ('change', {'topic_keys': [t['key'] for t in home['topics']]}),
                          ('oneoff', {'month': home['oneoff']['this_month']}),
                          ('leave', {'cutover': home['leave']['today']}),
                          ('ytd', {'cutover': home['ytd']['default']})]:
            start = time.perf_counter()
            self.assertTrue(service.sheet_headings(job, **args)['ok'])
            self.assertLess(time.perf_counter() - start, .4, job)

    def test_08_refusals(self):
        self.assertFalse(self.service.sheet_headings('other')['ok'])
        self.assertEqual(self.service.sheet_headings('change', topic_keys=[]), self.service.download_sheet([]))
        with patch.object(type(self.service), '_ytd_may_read', return_value=False):
            with self.assertRaises(AccessError) as refusal:
                self.service.download_ytd_sheet()
            self.assertEqual(self.service.sheet_headings('ytd'), {'ok': False, 'msg': str(refusal.exception)})
        with self.assertRaisesRegex(UserError, 'access to employee records'):
            self.service.with_user(self.env.ref('base.public_user')).sheet_headings('new')

    def test_09_row_and_column_counts(self):
        result, _book = self.compare('new')
        self.assertEqual(result['people'], 0)
        result, _book = self.compare('change', topic_keys=['employee'])
        self.assertGreater(result['people'], 0)

    def test_10_vietnamese_headings(self):
        self.env['res.lang']._activate_lang('vi_VN')
        self.compare('new', self.service.with_context(lang='vi_VN'))

    def test_11_read_only(self):
        models = ['pb.updates.batch', 'pb.updates.layout', 'mail.message']
        def counts():
            return [self.env[model].search_count([]) for model in models]
        home = self.service.get_home()
        options = {
            'new': {},
            'change': {'topic_keys': ['employee']},
            'oneoff': {'month': home['oneoff']['this_month']},
            'leave': {'cutover': home['leave']['today']},
            'ytd': {'cutover': home['ytd']['default']},
        }
        before = counts()
        for job, args in options.items():
            with self.subTest(job=job):
                response = self.service.sheet_headings(job, **args)
                self.assertTrue(response['ok'], response.get('msg'))
                self.assertEqual(before, counts())

    def test_12_many_at_once_contract(self):
        if 'pb.new.hire' not in self.env:
            self.skipTest('Studio is optional')
        with patch.object(type(self.service), '_hire_route', return_value='fast'):
            action = self.env['pb.new.hire'].many_at_once()
        self.assertEqual(action['action'], 'pb_updates.action_pb_updates_desk')
        self.assertTrue(action['context']['pb_nh_joiners_sheet'])

    def test_13_job_round_trips_in_draft(self):
        contents = csv_b64([HEAD, self.row('', 'DEMO New intake')])
        saved = self.Upd.save_draft(0, 'lasting', None, 'DEMO intake.csv', contents,
                                    self.jcols(), {'job': 'new'}, 'unknown')
        self.assertTrue(saved['ok'], saved.get('msg'))
        restored = self.Upd.open_draft(saved['draft_id'])
        self.assertEqual(restored['kind'], 'lasting')
        self.assertEqual(restored['choices']['job'], 'new')
        self.assertEqual(restored['step'], 'match')

    def test_14_judging_joiners_and_cap(self):
        rows = [HEAD, self.row('', 'DEMO New intake')]
        unmatched = self.payload(self.review(rows))
        answer = self.Upd.judge_joiners(unmatched)
        self.assertTrue(answer['ok'], answer.get('msg'))
        self.assertEqual(len(answer['rows']), len(rows) - 1)
        too_many = self.Upd.judge_joiners([dict(unmatched[0], row=i+2) for i in range(201)])
        self.assertFalse(too_many['ok'])
        self.assertIn('200', too_many['msg'])

    def test_15_existing_name_matches_in_blank_sheet(self):
        downloaded = self.Upd.download_joiner_sheet()
        book = openpyxl.load_workbook(io.BytesIO(base64.b64decode(downloaded['file_b64'])))
        book.active.cell(2, 2, self.ann.name)
        book.active.cell(2, 4, self.kitchen.name)
        stream = io.BytesIO()
        book.save(stream)
        data = base64.b64encode(stream.getvalue()).decode()
        answer = self.Upd.review(data, 'DEMO existing.xlsx', self.jcols(used={4: 'f:hr.employee:department_id'}))
        self.assertTrue(answer['ok'], answer.get('msg'))
        self.assertFalse(answer['unmatched'])
        self.assertEqual(answer['rows'][0]['emp_id'], self.ann.id)

    def test_16_file_card_metadata(self):
        data = csv_b64([HEAD, self.row('', 'DEMO New intake')])
        read = self.Upd.read_columns(data, 'DEMO intake.csv')
        self.assertTrue(read['ok'], read.get('msg'))
        self.assertTrue({'from_sheet', 'rows', 'columns', 'truncated'} <= read.keys())
        self.assertEqual(read['rows'], 1)
        self.assertEqual(len(read['columns']), len(HEAD))

    def test_17_flow_templates(self):
        files = list((ROOT / 'static/src/xml').glob('*.xml'))
        templates = {name for path in files for name in etree.parse(str(path)).xpath('//@t-name')}
        flow = etree.parse(str(ROOT / 'static/src/xml/updates_flow.xml'))
        self.assertFalse(set(flow.xpath('//@t-call')) - templates)
        reserved = {'lt', 'gt', 'lte', 'gte', 'and', 'or', 'not'}
        self.assertFalse(reserved.intersection(flow.xpath('//@t-as|//@t-set')))
        for node in flow.iter():
            for key, value in node.attrib.items():
                if key in ('t-esc', 't-out') or key.startswith(('t-att-', 't-attf-')):
                    self.assertNotRegex(value, r'\b(?:String\(|Number\(|JSON\.|Math\.|Object\.|parseInt\()')

    def test_18_flow_icons(self):
        registry = (ROOT.parent / 'pb_import_kit/static/src/js/import_icons.js').read_text()
        review = (ROOT / 'static/src/js/updates_review.js').read_text()
        local = review.split('const LOCAL_GLYPHS = {', 1)[1].split('};', 1)[0]
        known = set(re.findall(r"^\s*([a-zA-Z]\w*)\s*:", registry + '\n' + local, re.M))
        sources = [(ROOT / 'static/src' / name).read_text() for name in ('xml/updates_flow.xml', 'js/updates_flow.js')]
        source = '\n'.join(sources)
        used = re.findall(r"""\bicon\(\s*['"]([\w]+)['"]""", source)
        used += re.findall(r"""\bicon:\s*['"]([\w]+)['"]""", source)
        self.assertFalse(set(used) - known)

    def test_19_flow_styles(self):
        css = (ROOT / 'static/src/scss/updates_flow.scss').read_text()
        # The pre-existing root is the host for the screen and container queries.
        names = re.findall(r'\.([a-zA-Z][\w-]*)', css.replace('.pbim.pbu-root', ''))
        self.assertFalse([name for name in names if not name.startswith(('pbu-fl-', 'is-'))])
        self.assertNotRegex(css, r'(?<![-\w])(?:min|max)\(')
        self.assertTrue(all('prefers-reduced-motion' in rule for rule in re.findall(r'@media([^{}]+)', css)))

    def test_20_flow_assets(self):
        bundle = ast.literal_eval((ROOT / '__manifest__.py').read_text())['assets']['web.assets_backend']
        for asset in ('xml/updates_flow.xml', 'js/updates_flow.js', 'scss/updates_flow.scss'):
            self.assertEqual(bundle.count('pb_updates/static/src/' + asset), 1)
        scripts = [bundle.index('pb_updates/static/src/js/' + name + '.js')
                   for name in ('updates_desk', 'updates_flow', 'updates_ytd')]
        self.assertEqual(scripts, sorted(scripts))

    def test_21_white_label(self):
        for file in ['xml/updates_flow.xml', 'js/updates_flow.js']:
            self.assertNotIn('odoo', (ROOT / 'static/src' / file).read_text().lower())

    def test_22_retired_copy(self):
        text = (ROOT / 'static/src/xml/updates_desk.xml').read_text()
        self.assertIn('Setting them needs the HR officer role', text)
        for line in ['They stay until changed again', 'Blank sheet for new employees',
                     'Which leave types?', 'Pick the topics. The sheet you download',
                     'Headings only: name, team, contract start']:
            self.assertNotIn(line, text)


    def test_23_flow_translations(self):
        template = etree.parse(str(ROOT / 'static/src/xml/updates_flow.xml'))
        script = (ROOT / 'static/src/js/updates_flow.js').read_text()
        keys = set(re.findall(r'_t\(\s*"([^"\n]+)"', script))
        for node in template.iter():
            if not isinstance(node.tag, str):
                continue
            terms = [node.text, node.tail] + [node.get(k) for k in ('label', 'title', 'aria-label', 'placeholder', 'alt')]
            keys.update(text.strip() for text in terms if text and re.search('[A-Za-z]', text))
        for language in ('vi_VN', 'id_ID'):
            path = ROOT / 'i18n' / (language + '.po')
            po = polib.pofile(str(path))
            with path.open('rb') as handle:
                loaded = list(PoFileReader(handle))
            loaded_js = {row['src'] for row in loaded if row.get('type') == 'code' and row.get('value')}
            for key in sorted(keys):
                with self.subTest(language=language, msgid=key):
                    entry = po.find(key)
                    self.assertTrue(entry and entry.msgstr.strip())
                    self.assertIn('module: pb_updates', entry.comment)
                    self.assertIn('odoo-javascript', entry.comment)
                    self.assertTrue(any('addons/pb_updates/static/' in source for source, _ in entry.occurrences))
                    self.assertIn(key, loaded_js)

    def test_24_working_step_word_budgets(self):
        tree = etree.parse(str(ROOT / 'static/src/xml/updates_flow.xml'))
        names = {node.get('t-name'): node for node in tree.xpath('//*[@t-name]')}
        checked = set()

        def check(name):
            if name in checked or name not in names:
                return
            checked.add(name)
            for node in names[name].iter():
                if not isinstance(node.tag, str):
                    continue
                if not node.xpath('ancestor-or-self::*[@data-long="1"]'):
                    for value in (node.text, node.tail):
                        self.assertLessEqual(len((value or '').split()), 16, (name, value))
                if node.get('t-call'):
                    check(node.get('t-call'))

        for step in ('FlowJob', 'FlowSheet', 'FlowMatch', 'FlowApply'):
            check('pb_updates.' + step)


@tagged('post_install', '-at_install', 'pb_updates', 'pb_updflow')
class TestUpdateDownloads(TransactionCase):

    def test_06_before_and_after_workbooks(self):
        # The release harness provides a baseline from the identical, unmodified
        # local DEMO data. A database with other employees needs its own snapshot.
        path = os.environ.get('UPDFLOW_WORKBOOK_BASELINE')
        if not path:
            self.skipTest('Requires a matching pre-change workbook snapshot')
        snapshot = json.loads(Path(path).read_text())
        # Dates form part of the workbook headings, including the cutover.
        with freeze_time(snapshot['captured_utc']):
            self.check_workbooks(snapshot['workbooks'])

    def check_workbooks(self, baseline):
        service = self.env['pb.updates.desk'].with_user(self.env.ref('base.user_admin')).with_context({})
        home = service.get_home()
        jobs = {
            'change': ('download_sheet', {'topic_keys': [t['key'] for t in home['topics']]}),
            'new': ('download_joiner_sheet', {}),
            'oneoff': ('download_oneoff_sheet', {'month': home['oneoff']['this_month']}),
            'leave': ('download_leave_sheet', {'cutover': home['leave']['today']}),
            'ytd': ('download_ytd_sheet', {'covers_to': home['ytd']['default']}),
        }
        for key, (method, options) in jobs.items():
            with self.subTest(job=key):
                answer = getattr(service, method)(**options)
                self.assertTrue(answer['ok'], answer.get('msg'))
                book = openpyxl.load_workbook(io.BytesIO(base64.b64decode(answer['file_b64'])))
                self.assertEqual(workbook_signature(book), baseline[key])
