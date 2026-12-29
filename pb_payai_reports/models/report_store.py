# -*- coding: utf-8 -*-
"""PAYAI REPORTS — a person's reports, the calls the chat page makes, and the question log.
Written by the orchestrator.

`pb.payai.report` — one row per report a person made. It belongs to ONE person (`user_id`) in
ONE company; a record rule gives each person only their own rows; nobody else's, whatever their
role. Rows are written by the server only (no create/write access for anybody); the browser
talks to five calls:

    rpc_ask(question, report_id=None)   make a report, or change the one on screen
    rpc_open(report_id)                 show it again (the figures are the ones computed then)
    rpc_refresh(report_id)              compute the same plan again, now
    rpc_file(report_id, fmt)            ask for a PDF / Excel / Word / slides file (background)
    rpc_behind(report_id, ref)          "what is behind this number / this table"

Nothing the browser sends is trusted: a report id is looked up among the caller's own rows; the
plan and the document are read from the row, never from the call; `ref` names a figure or a
table of the stored document, and its source is read from there.

`pb.payai.report.log` — who asked what, when, which companies it covered and which files were
made. Written by the server; read by PayAI administrators only.
"""
import json
import logging

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .report_access import ReportAccessRefused
from ..reports.plan import PlanError
from ..reports.rules_planner import wanted_format

_logger = logging.getLogger(__name__)

PAYAI_USER = 'pb_payroll_ai_insights.group_payai_user'
KEEP_REPORTS = 30            # per person; older ones are removed when a new one is made
FILE_KINDS = ('pdf', 'xlsx', 'docx', 'pptx')


class PayaiReport(models.Model):
    _name = 'pb.payai.report'
    _description = 'PayAI report'
    _order = 'write_date desc, id desc'

    name = fields.Char(required=True)
    user_id = fields.Many2one('res.users', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', required=True, index=True)
    company_ids_json = fields.Text(help='The companies ticked when the figures were computed.')
    question = fields.Text()
    plan_json = fields.Text()
    doc_json = fields.Text()
    notes_json = fields.Text()
    made_by = fields.Selection([('ai', 'AI plan'), ('rules', 'Plan without AI')])
    words = fields.Selection([('written', 'Written'), ('skipped', 'Skipped'), ('refused', 'Refused')])

    # ------------------------------------------------------------- helpers
    @api.model
    def _gate(self):
        user = self.env.user
        if self.env.su or user._is_public() or not user.has_group(PAYAI_USER):
            raise AccessError(self.env._("Reports are part of PayAI. Ask your administrator for the PayAI role."))

    def _mine(self, report_id):
        """The caller's own report with this id, or a plain refusal. Never tells whose it is."""
        try:
            report_id = int(report_id)
        except (TypeError, ValueError):
            report_id = 0
        report = self.sudo().search([('id', '=', report_id), ('user_id', '=', self.env.uid)], limit=1)
        if not report:
            raise UserError(self.env._("I could not find that report. Please make it again."))
        return report

    def _same_companies(self):
        """Were these figures computed for the companies the person has ticked now?"""
        try:
            then = sorted(json.loads(self.company_ids_json or '[]'))
        except ValueError:
            then = []
        return then == sorted(self.env.companies.ids)

    def _payload(self, extra=None):
        self.ensure_one()
        kit = self.env['biz.report.kit']
        doc = json.loads(self.doc_json)
        html = kit.render_html(doc)
        payload = {
            'report_id': self.id, 'title': self.name,
            'html': html['html'], 'css': html['css'],
            'notes': json.loads(self.notes_json or '[]'),
            'formats': [f for f in kit.formats_available() if f in FILE_KINDS],
            'kind': (doc.get('meta') or {}).get('kind') or 'report',
            'as_at': (doc.get('meta') or {}).get('as_at') or '',
            'stale': not self._same_companies(),
            'suggestions': self._suggestions(json.loads(self.plan_json or '{}')),
        }
        payload.update(extra or {})
        return payload

    def _suggestions(self, plan):
        """Up to four next steps, as ready-to-send sentences (no figures in them)."""
        _ = self.env._
        out = []
        dims = {d for item in plan.get('items', []) for d in (item.get('group_by') or [])}
        if 'month' not in dims:
            out.append(_("Show it month by month"))
        if 'department' not in dims:
            out.append(_("Split it by department"))
        if plan.get('kind') != 'one_page':
            out.append(_("Make it a one-page summary"))
        if plan.get('kind') != 'deck':
            out.append(_("Turn it into slides"))
        out.append(_("Compare with the same period last year"))
        return out[:4]

    def _log(self, kind, report=None, **values):
        try:
            self.env['pb.payai.report.log'].sudo().create(dict(
                values, kind=kind, user_id=self.env.uid, company_id=self.env.company.id,
                company_ids_json=json.dumps(self.env.companies.ids),
                report_ref=report.id if report else False))
        except Exception:                                   # noqa: BLE001 — a log line never stops a report
            _logger.warning("PayAI reports: could not write the log line", exc_info=True)

    # ------------------------------------------------------- make / change
    def _compute(self, plan, question, how, report=None, words=True):
        engine = self.env['pb.payai.report.engine']
        built = engine.build(plan)                           # raises PlanError / ReportAccessRefused
        doc, state = built['doc'], 'skipped'
        if words:
            doc, state = self.env['pb.payai.report.planner'].add_words(doc)
        values = {
            'name': (doc.get('meta') or {}).get('title') or self.env._('Report'),
            'question': (question or '')[:2000],
            'plan_json': json.dumps(plan, default=str),
            'doc_json': json.dumps(doc, default=str),
            'notes_json': json.dumps(built.get('notes') or []),
            'company_ids_json': json.dumps(self.env.companies.ids),
            'made_by': how if how in ('ai', 'rules') else False, 'words': state,
        }
        if report:
            report.write(values)
        else:
            report = self.sudo().create(dict(values, user_id=self.env.uid, company_id=self.env.company.id))
            old = self.sudo().search([('user_id', '=', self.env.uid)], offset=KEEP_REPORTS)
            old.unlink()
        self._log('made', report, question=values['question'],
                  measures=', '.join((built.get('log') or {}).get('measures') or []),
                  made_by=values['made_by'], words=state)
        return report

    @api.model
    def rpc_ask(self, question, report_id=None):
        """Make a report from a question, or change the one on screen.

        Returns the page (`ok: True`, html, css, notes, formats, suggestions, `file` when the
        question named a file kind) or `ok: False` with plain `messages`."""
        self._gate()
        if not isinstance(question, str) or not question.strip():
            return {'ok': False, 'messages': [self.env._("Please type what the report should show.")]}
        report = self._mine(report_id) if report_id else self.browse()
        engine = self.env['pb.payai.report.engine']
        try:
            catalogue = engine.catalogue_for_asker()
            current = json.loads(report.plan_json) if report and report._same_companies() else None
            plan, how, messages = self.env['pb.payai.report.planner'].plan_for(
                question, catalogue, fields.Date.context_today(self), current=current)
            if plan is None:
                return {'ok': False, 'messages': messages, 'report_id': report.id or False}
            report = self._compute(plan, question, how, report=report or None)
        except (PlanError, ReportAccessRefused, UserError, AccessError) as exc:
            messages = [str(m) for m in getattr(exc, 'messages', None) or [exc.args[0] if exc.args else '']]
            if isinstance(exc, AccessError) and not isinstance(exc, ReportAccessRefused):
                messages = [self.env._("Your role is not allowed to see this. A Payroll Manager can.")]
            return {'ok': False, 'messages': [m for m in messages if m] or [
                self.env._("I could not make that report. Please try other words.")],
                'report_id': report.id or False}
        extra = {'ok': True}
        fmt = wanted_format(question)
        if fmt and fmt in report._payload()['formats']:
            extra['file'] = report._file(fmt)
        return report._payload(extra)

    @api.model
    def rpc_open(self, report_id):
        self._gate()
        return self._mine(report_id)._payload({'ok': True})

    @api.model
    def rpc_refresh(self, report_id):
        self._gate()
        report = self._mine(report_id)
        try:
            report = self._compute(json.loads(report.plan_json), report.question, report.made_by, report=report)
        except (PlanError, ReportAccessRefused, UserError, AccessError) as exc:
            return {'ok': False, 'report_id': report.id, 'messages': [
                str(exc.args[0]) if isinstance(exc, (ReportAccessRefused, UserError))
                and not isinstance(exc, AccessError) and exc.args
                else self.env._("I could not update the figures. Please ask again.")]}
        return report._payload({'ok': True})

    @api.model
    def rpc_mine(self, limit=20):
        self._gate()
        rows = self.sudo().search([('user_id', '=', self.env.uid)], limit=min(int(limit or 20), 50))
        return [{'report_id': r.id, 'title': r.name, 'when': fields.Datetime.to_string(r.write_date)}
                for r in rows]

    # ----------------------------------------------------------------- files
    def _file(self, fmt):
        """Queue a file of this report; `{job_id}` for `biz.report.job.rpc_status`."""
        self.ensure_one()
        if not self._same_companies():
            raise UserError(self.env._(
                "The companies selected at the top of the screen have changed. "
                "Press Update figures first, then ask for the file."))
        job = self.env['biz.report.job'].enqueue(json.loads(self.doc_json), fmt, self.name)
        job_id = job.id if hasattr(job, 'id') else int(job)
        self._log('file', self, fmt=fmt)
        return {'job_id': job_id, 'fmt': fmt}

    @api.model
    def rpc_file(self, report_id, fmt):
        self._gate()
        if fmt not in FILE_KINDS:
            return {'ok': False, 'messages': [self.env._("I cannot make that kind of file.")]}
        report = self._mine(report_id)
        try:
            return dict(report._file(fmt), ok=True)
        except UserError as exc:
            return {'ok': False, 'messages': [str(exc.args[0])]}

    # ------------------------------------------------- what is behind a number
    @api.model
    def rpc_behind(self, report_id, ref):
        """`ref` = 'fig:<id>' or 'ds:<id>' of the STORED document. Rows come back only when the
        engine's own checks allow them, recomputed now with the caller's access."""
        self._gate()
        report = self._mine(report_id)
        doc = json.loads(report.doc_json)
        kind, _sep, key = (ref or '').partition(':')
        holder = doc.get('figures' if kind == 'fig' else 'datasets' if kind == 'ds' else '', {})
        source = (holder.get(key) or {}).get('source') if isinstance(holder, dict) else None
        if not isinstance(source, dict):
            return {'ok': False, 'messages': [self.env._("There is nothing more to show for this.")]}
        try:
            rows = self.env['pb.payai.report.engine'].drill(source)
        except (PlanError, ReportAccessRefused, UserError, AccessError) as exc:
            plain = isinstance(exc, (ReportAccessRefused, UserError)) and not isinstance(exc, AccessError)
            return {'ok': False, 'messages': [
                str(exc.args[0]) if plain and exc.args
                else self.env._("Your role is not allowed to see the detail behind this.")]}
        more = False
        if isinstance(rows, dict):
            rows, more = rows.get('rows') or [], bool(rows.get('more'))
        self._log('behind', report, measures=str(source.get('measure') or ''))
        return {'ok': True, 'rows': rows, 'more': more,
                'about': {'measure': source.get('measure'), 'period': source.get('period'),
                          'group_by': source.get('group_by'), 'count': source.get('rows')}}


class PayaiReportLog(models.Model):
    _name = 'pb.payai.report.log'
    _description = 'PayAI report log'
    _order = 'id desc'

    kind = fields.Selection([('made', 'Report made'), ('file', 'File made'), ('behind', 'Detail opened')],
                            required=True, index=True)
    user_id = fields.Many2one('res.users', required=True, index=True, ondelete='cascade', string='Person')
    company_id = fields.Many2one('res.company', required=True, index=True)
    company_ids_json = fields.Char(string='Companies covered')
    report_ref = fields.Integer(string='Report number')
    question = fields.Text()
    measures = fields.Char(string='What it showed')
    made_by = fields.Char(string='Planned by')
    words = fields.Char(string='Commentary')
    fmt = fields.Char(string='File kind')
