from datetime import timedelta
from importlib import import_module
from io import BytesIO
from zipfile import ZipFile
from unittest.mock import call, patch
from types import SimpleNamespace

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools.pdf import PdfFileReader

from ..kit.demo import demo_deck, demo_one_page, demo_report
from ..models import report_job, report_kit


@tagged('post_install', '-at_install', 'report_kit')
class TestReportKit(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.kit = cls.env['biz.report.kit']
        cls.jobs = cls.env['biz.report.job']
        cls.asker = new_test_user(cls.env, login='report_owner', groups='base.group_user')
        cls.other = new_test_user(cls.env, login='report_reader', groups='base.group_user')

    def test_formats(self):
        expected = {'pdf', 'html', 'xlsx'}
        for fmt in ('docx', 'pptx'):
            try:
                import_module(fmt)
            except ImportError:
                with self.assertRaisesRegex(UserError, 'not set up'):
                    self.kit.render(demo_report(), fmt)
            else:
                expected.add(fmt)
        self.assertEqual(set(self.kit.formats_available()), expected)
        self.assertIn('html', self.kit.render(demo_report(), 'html'))
        with patch.object(report_kit, 'import_module', side_effect=ImportError):
            self.assertEqual(set(self.kit.formats_available()), {'pdf', 'html', 'xlsx'})
            for fmt in ('docx', 'pptx'):
                with self.assertRaisesRegex(UserError, 'not set up'):
                    self.jobs.with_user(self.asker).enqueue(demo_report(), fmt)

    def test_xlsx(self):
        from openpyxl import load_workbook
        book = load_workbook(BytesIO(self.kit.render(demo_report(), 'xlsx')))
        self.assertEqual(book['Summary']['A6'].value, '=Figures!C2')
        self.assertEqual(book['Figures']['C2'].value, 1380)
        self.assertIn('SUMIFS', book['Orders by channel (pivot)']['B5'].value)

    def test_docx(self):
        if 'docx' not in self.kit.formats_available():
            self.skipTest('Word library unavailable')
        from docx import Document
        file = Document(BytesIO(self.kit.render(demo_report(), 'docx')))
        self.assertIn('1,380', file.tables[0].cell(0, 0).text)
        self.assertIn('Confidential', file.sections[0].footer.paragraphs[0].text)

    def test_pptx(self):
        if 'pptx' not in self.kit.formats_available():
            self.skipTest('Slides library unavailable')
        from pptx import Presentation
        file = Presentation(BytesIO(self.kit.render(demo_report(), 'pptx')))
        self.assertEqual(len(file.slides), 8)
        self.assertTrue(any(shape.has_chart for shape in file.slides[2].shapes))

    def test_office_job(self):
        owner = self.jobs.with_user(self.asker)
        for fmt, part, mime in [('xlsx', 'xl/workbook.xml', 'spreadsheetml.sheet'),
                                ('docx', 'word/document.xml', 'wordprocessingml.document'),
                                ('pptx', 'ppt/presentation.xml', 'presentationml.presentation')]:
            if fmt not in self.kit.formats_available():
                continue
            key = owner.enqueue(demo_report(), fmt, 'Orders')
            self.jobs._run_next()
            status = owner.rpc_status(key)
            self.assertEqual(status['state'], 'done')
            self.assertTrue(status['filename'].endswith('.' + fmt))
            file = self.jobs.sudo().browse(key).attachment_id
            self.assertEqual(file.mimetype, 'application/vnd.openxmlformats-officedocument.' + mime)
            self.assertEqual((file.res_model, file.res_id), ('biz.report.job', key))
            with ZipFile(BytesIO(file.with_user(self.asker).raw)) as archive:
                self.assertIn(part, archive.namelist())
            with self.assertRaises(AccessError):
                file.with_user(self.other).read(['raw'])

    def test_pdf(self):
        for demo in (demo_report, demo_one_page, demo_deck):
            doc = demo()
            if demo == demo_deck:
                doc['brand']['name'] = ''
            data = self.kit.render_pdf(doc)
            self.assertTrue(data.startswith(b'%PDF'))
            reader = PdfFileReader(BytesIO(data))
            props = reader.metadata if hasattr(reader, 'metadata') else reader.getDocumentInfo()
            self.assertEqual(props['/Title'], doc['meta']['title'])
            self.assertEqual(props['/Author'], doc['brand']['name'])
            expected = doc['brand']['name'] or 'Report kit'
            self.assertEqual(props['/Creator'], expected)
            self.assertEqual(props['/Producer'], expected)
            framework_name = fields.__name__.split('.')[0].casefold()
            self.assertNotIn(framework_name, str(props).casefold())
            if demo == demo_report:
                self.assertEqual(reader.getNumPages(), 2)
            if demo == demo_one_page:
                self.assertEqual(reader.getNumPages(), 1)
                page = reader.getPage(0)
                box = page.mediabox if hasattr(page, 'mediabox') else page.mediaBox
                self.assertGreater(box[2] - box[0], box[3] - box[1])

    def test_job(self):
        owner = self.jobs.with_user(self.asker)
        job_id = owner.enqueue(demo_one_page(), 'pdf', 'Summary')
        self.assertEqual(owner.browse(job_id).create_uid, self.asker)
        self.assertEqual(owner.rpc_status(job_id)['state'], 'queued')
        self.jobs._run_next()
        status = owner.rpc_status(job_id)
        self.assertEqual(status['state'], 'done')
        self.assertEqual(status['progress'], 100)
        job = self.jobs.sudo().browse(job_id)
        file = job.attachment_id
        self.assertEqual(status['download_url'], f'/web/content/{file.id}?download=true')
        self.assertEqual((file.res_model, file.res_id), (job._name, job_id))
        self.assertTrue(file.with_user(self.asker).raw.startswith(b'%PDF'))
        with self.assertRaises(AccessError):
            file.with_user(self.other).read(['raw'])
        self.jobs._cron_clean()
        self.assertTrue(job.exists())
        job.finished_at = fields.Datetime.now() - timedelta(days=8)
        self.jobs._cron_clean()
        self.assertFalse(file.exists())
        self.assertFalse(job.exists())

    def test_access(self):
        owner, other = self.jobs.with_user(self.asker), self.jobs.with_user(self.other)
        key = owner.enqueue(demo_report(), 'html', 'Private report')
        self.assertFalse(other.search([('id', '=', key)]))
        with self.assertRaises(AccessError):
            other.rpc_status(key)
        with self.assertRaises(AccessError):
            owner.browse(key).write({'state': 'done'})
        with self.assertRaises(AccessError):
            owner.create({'name': 'New report', 'company_id': self.env.company.id, 'fmt': 'pdf'})
        company = self.env['res.company'].create({'name': 'Second example company'})
        self.jobs.sudo().browse(key).company_id = company
        self.assertFalse(owner.search([('id', '=', key)]))
        with self.assertRaises(AccessError):
            owner.rpc_status(key)

    def test_failed_job_is_not_retried(self):
        key = self.jobs.enqueue(demo_report(), 'html', 'Example')
        with patch.object(type(self.jobs), '_build_file', side_effect=ValueError('internal detail')):
            with self.assertLogs(level='ERROR'):
                self.jobs._run_next()
        status = self.jobs.rpc_status(key)
        self.assertEqual(status['state'], 'failed')
        self.assertNotIn('internal detail', status['step'])
        self.assertFalse(status['download_url'])
        next_key = self.jobs.enqueue(demo_deck(), 'html', 'Next')
        self.jobs._run_next()
        self.assertEqual(self.jobs.rpc_status(key)['state'], 'failed')
        self.assertEqual(self.jobs.rpc_status(next_key)['state'], 'done')

    def test_timeouts(self):
        now = fields.Datetime.now()
        for action in (self.jobs._run_next, self.jobs._cron_clean):
            job = self.jobs.sudo().browse(self.jobs.enqueue(demo_report(), 'html'))
            job.write({'state': 'running', 'started_at': now - timedelta(minutes=14)})
            action()
            self.assertEqual(job.state, 'running')
            job.started_at = now - timedelta(minutes=16)
            action()
            self.assertEqual(job.state, 'failed')
            self.assertEqual(job.step, 'This file took too long. Please ask for it again.')
            self.assertFalse(job.doc_json)
            self.assertFalse(job.attachment_id)
            self.jobs._cron_clean()
            self.assertTrue(job.exists())
            job.finished_at = now - timedelta(days=8)
            self.jobs._cron_clean()
            self.assertFalse(job.exists())

    def test_language(self):
        self.env['res.lang']._activate_lang('vi_VN')
        self.asker.lang = 'vi_VN'
        owner = self.jobs.with_user(self.asker).with_context(lang='en_US')
        self.assertEqual(owner._language(SimpleNamespace(lang='unknown'), 'missing'), 'en_US')
        doc = demo_report()
        doc['meta']['lang'] = 'not_installed'
        key = owner.enqueue(doc, 'html')
        job = self.jobs.sudo().browse(key)
        self.assertEqual(job.doc_json['meta']['lang'], 'vi_VN')
        # Simulate a language that was removed between enqueue and execution.
        job.doc_json = doc
        seen = []
        original = type(self.jobs).write

        def track(record, values):
            if 'step' in values:
                seen.append((values['state'], record.env.lang))
            return original(record, values)

        with patch.object(type(self.jobs), 'write', track):
            self.jobs.with_context(lang='en_US')._run_next()
            self.assertEqual(job.state, 'done')
            self.assertIn(b'lang="vi-VN"', job.attachment_id.raw)
            failed = owner.enqueue(demo_report(), 'html')
            with patch.object(type(self.jobs), '_build_file', side_effect=ValueError('example')):
                with self.assertLogs(level='ERROR'):
                    self.jobs.with_context(lang='en_US')._run_next()
            self.assertEqual(owner.rpc_status(failed)['state'], 'failed')
        self.assertEqual(seen, [(state, 'vi_VN') for state in ('running', 'done', 'running', 'failed')])

    def test_scheduler(self):
        cron = self.env.ref('biz_report_kit.cron_report_next')
        with patch.object(type(cron), '_trigger', autospec=True) as trigger:
            keys = [self.jobs.enqueue(demo_report(), 'html') for _ in range(6)]
            self.assertEqual(trigger.call_count, 6)
            self.assertEqual(trigger.call_args.args[0].id, cron.id)
            with patch.object(type(cron), '_commit_progress', return_value=60) as commit:
                self.jobs.with_context(cron_id=cron.id)._run_next()
            self.assertEqual(commit.call_args_list, [call(remaining=1), call(1, remaining=0)] * 5)
            self.assertEqual([self.jobs.browse(k).state for k in keys], ['done'] * 5 + ['queued'])
            self.assertEqual(trigger.call_count, 7)

    def test_deadline(self):
        keys = [self.jobs.enqueue(demo_report(), 'html') for _ in range(2)]
        with patch.object(report_job, 'monotonic', side_effect=[0, 0, 50]):
            self.jobs._run_next()
        self.assertEqual([self.jobs.browse(k).state for k in keys], ['done', 'queued'])
