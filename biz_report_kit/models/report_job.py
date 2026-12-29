"""Bounded batches of private reports. Files inherit read access from their parent."""
import logging
import re
from datetime import timedelta
from time import monotonic

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..kit.charts.base import plain

_logger = logging.getLogger(__name__)


class ReportJob(models.Model):
    _name = 'biz.report.job'
    _description = 'Report download'
    _order = 'id desc'

    name = fields.Char(required=True)
    company_id = fields.Many2one('res.company', required=True, index=True, ondelete='cascade')
    state = fields.Selection([('queued', 'Waiting'), ('running', 'Preparing'),
                              ('done', 'Ready'), ('failed', 'Could not finish')],
                             default='queued', required=True, index=True)
    doc_json = fields.Json(string='Report details', groups='base.group_system')
    fmt = fields.Selection([('html', 'Web page'), ('pdf', 'PDF'), ('xlsx', 'Excel'),
                            ('docx', 'Word'), ('pptx', 'PowerPoint')], required=True, string='File type')
    step = fields.Char()
    progress = fields.Integer(default=0)
    filename = fields.Char(string='File name')
    attachment_id = fields.Many2one('ir.attachment', ondelete='set null', string='File')
    started_at = fields.Datetime(index=True)
    finished_at = fields.Datetime(index=True)

    @api.model
    def _language(self, asker, requested=None):
        installed = dict(self.env['res.lang'].sudo().get_installed())
        if isinstance(requested, str) and requested in installed:
            return requested
        return asker.lang if asker.lang in installed else 'en_US'

    @api.model
    def _wake(self):
        self.env.ref('biz_report_kit.cron_report_next').sudo()._trigger()

    @api.private
    @api.model
    def enqueue(self, doc, fmt, name=None):
        asker = self.env.user
        owner = self.with_user(asker).sudo().with_context(lang=self._language(asker))
        kit = owner.env['biz.report.kit']
        if isinstance(doc, dict) and isinstance(doc.get('meta'), dict):
            meta = doc['meta']
            doc = dict(doc, meta=dict(meta, lang=self._language(asker, meta.get('lang'))))
        checked = kit.validate(doc)
        if fmt not in kit.formats_available():
            raise UserError(owner.env._('This file type is not set up yet.'))
        title = plain(checked['meta']['title'], checked)
        slug = re.sub(r'[^\w]+', '-', title.lower()).strip('-')[:60] or 'report'
        job = owner.create({
            'company_id': self.env.company.id, 'name': name or title, 'fmt': fmt,
            'doc_json': checked, 'step': owner.env._('Waiting to start.'),
            'filename': f'{slug}-{fields.Date.context_today(self)}.{fmt}',
        })
        owner._wake()
        return job.id

    @api.model
    def rpc_status(self, job_id):
        job = self.search([('id', '=', job_id), ('create_uid', '=', self.env.uid),
                           ('company_id', 'in', self.env.companies.ids)], limit=1) if type(job_id) is int else None
        if not job:
            raise AccessError(self.env._('This report is not available to you.'))
        url = False
        if job.state == 'done' and job.attachment_id:
            url = f'/web/content/{job.attachment_id.id}?download=true'
        return {'state': job.state, 'step': job.step, 'progress': job.progress,
                'filename': job.filename, 'download_url': url}

    def _build_file(self):
        self.ensure_one()
        # The language might have been deactivated since the request was saved.
        meta = self.doc_json['meta']
        lang = self._language(self.create_uid, meta.get('lang'))
        kit = self.env['biz.report.kit'].with_context(lang=lang)
        content = kit.render(dict(self.doc_json, meta=dict(meta, lang=lang)), self.fmt)
        mime = {
            'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
        }.get(self.fmt, 'application/pdf')
        if self.fmt == 'html':
            content = ('<!doctype html><meta charset="utf-8"><meta name="viewport" '
                       'content="width=device-width,initial-scale=1"><style>' +
                       content['css'] + '</style>' + content['html']).encode('utf8')
            mime = 'text/html'
        # Never publish a result after cleanup has expired its claim.
        self.flush_recordset(['state'])
        self.env.cr.execute('SELECT state FROM biz_report_job WHERE id = %s FOR UPDATE', (self.id,))
        if self.env.cr.fetchone() != ('running',):
            return
        if self.started_at < fields.Datetime.now() - timedelta(minutes=15):
            self._timeout()
            return
        attachment = self.env['ir.attachment'].create({
            'name': self.filename, 'raw': content, 'mimetype': mime, 'public': False,
            'company_id': self.company_id.id, 'res_model': self._name, 'res_id': self.id,
        })
        self.write({'state': 'done', 'step': self.env._('Ready to download.'), 'progress': 100,
                    'attachment_id': attachment.id, 'finished_at': fields.Datetime.now(), 'doc_json': False})

    def _timeout(self):
        self.write({'state': 'failed', 'progress': 0, 'finished_at': fields.Datetime.now(),
                    'doc_json': False, 'step': self.env._('This file took too long. Please ask for it again.')})

    @api.model
    def _expire_stale(self):
        self.flush_model(['state', 'started_at', 'write_date'])
        self.env.cr.execute("""
            SELECT id FROM biz_report_job WHERE state = 'running'
            AND COALESCE(started_at, write_date) < %s FOR UPDATE SKIP LOCKED
        """, (fields.Datetime.now() - timedelta(minutes=15),))
        for job in self.sudo().browse([r[0] for r in self.env.cr.fetchall()]):
            job.with_context(lang=self._language(job.create_uid))._timeout()

    @api.model
    def _run_next(self):
        deadline = monotonic() + 50
        jobs = self.sudo()
        jobs._expire_stale()
        cron = self.env['ir.cron'] if self.env.context.get('cron_id') else None
        for _index in range(5):
            if monotonic() >= deadline:
                break
            jobs.flush_model(['state'])
            self.env.cr.execute("""
                SELECT id FROM biz_report_job WHERE state = 'queued'
                ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED
            """)
            row = self.env.cr.fetchone()
            if not row:
                return
            job = jobs.browse(row[0])
            job = job.with_context(lang=jobs._language(job.create_uid))
            job.write({'state': 'running', 'step': job.env._('Preparing your report.'),
                       'started_at': fields.Datetime.now(), 'progress': 20})
            # Publish the claim, then commit the result separately. Direct calls
            # outside the scheduler retain their caller's transaction.
            if cron is not None:
                cron._commit_progress(remaining=1)
            try:
                with self.env.cr.savepoint():
                    job._build_file()
            except Exception:
                _logger.exception('Could not build report %s', job.id)
                job.write({'state': 'failed', 'step': job.env._('The file could not be made. Try again.'),
                           'progress': 0, 'finished_at': fields.Datetime.now(), 'doc_json': False})
            if cron is not None and not cron._commit_progress(1, remaining=0):
                break
        if jobs.search_count([('state', '=', 'queued')], limit=1):
            jobs._wake()

    @api.model
    def _cron_clean(self):
        self.sudo()._expire_stale()
        cutoff = fields.Datetime.now() - timedelta(days=7)
        old = self.sudo().search([('state', 'in', ['done', 'failed']), '|',
                                  ('finished_at', '<', cutoff), '&',
                                  ('finished_at', '=', False), ('write_date', '<', cutoff)])
        old.mapped('attachment_id').unlink()
        old.unlink()
