# -*- coding: utf-8 -*-
"""PAYAI REPORTS — a person's reports, the calls the chat page makes, and the question log.
Written by the orchestrator.

`pb.payai.report` — one row per report a person made. It belongs to ONE person (`user_id`) in
ONE company. NOBODY has direct access to the rows (no read, write, create or delete for any
role): a row holds computed pay figures, and what a person may see can change after the row was
written. The browser talks to five calls, and every one of them checks the person's access NOW:

    A row carries an ACCESS MARK: the companies the figures cover, the person's roles and the
    employees inside their reach, taken when the figures were computed. A call shows or exports
    stored figures only while none of that has been taken away since (`_allowed`). Otherwise
    the figures stay hidden until "Update figures" computes them again with today's access, and
    the files already made from them are removed. Files are guarded the same way at download
    (`report_job_guard.py`).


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

from odoo.addons.pb_payroll_ai_insights.models.payroll_ai_conversation import REPORT_TURN

from .report_access import ReportAccessRefused
from ..reports.plan import PlanError
from ..reports.insights import chart_document, is_chart_insight_request, is_insight_request
from ..reports.rules_planner import find_measures, fold, is_report_request, wanted_format

_logger = logging.getLogger(__name__)

PAYAI_USER = 'pb_payroll_ai_insights.group_payai_user'
KEEP_REPORTS = 30            # per person; older ones are removed when a new one is made
FILE_KINDS = ('pdf', 'xlsx', 'docx', 'pptx')


def _json(text, default):
    """Stored JSON, or `default` when it is missing, damaged or of another shape."""
    try:
        value = json.loads(text) if text else default
    except (TypeError, ValueError):
        return default
    return value if isinstance(value, type(default)) else default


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
    access_mark = fields.Text(help='What the person could see when the figures were computed: '
                                   'companies, roles and the employees inside their reach.')
    insights_json = fields.Text(help='What the report means, as last explained to its owner. Cleared '
                                     'whenever the figures are made again.')
    files_made = fields.Integer(help='Counts file requests. Writing it makes a file request and an update '
                                     'of the figures that run at the same moment collide, so one is retried.')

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

    # ------------------------------------------------- is it still theirs to see
    # These run on the model in the PERSON's environment (never sudo): `report` is the row.
    @api.model
    def _then(self, report):
        return sorted(c for c in _json(report.company_ids_json, []) if isinstance(c, int))

    @api.model
    def _access_mark(self, company_ids):
        """What the person can see over these companies now: `{'c': companies, 'g': roles,
        'p': employees in reach}`, or None when the companies are not theirs. A fault raises."""
        user = self.env.user
        if self.env.su or not company_ids or set(company_ids) - set(user.company_ids.ids):
            return None
        kernel = self.env['pb.payai.report.access'].with_context(
            allowed_company_ids=list(company_ids), active_test=False)
        people = kernel.rk_search('hr.employee', [], order='id').ids      # a fault here is "cannot tell"
        return {'c': sorted(company_ids), 'g': sorted(user.all_group_ids.ids), 'p': people}

    @api.model
    def _covers(self, now, then):
        """Nothing the person could see then has been taken away. Gaining access (a new joiner,
        one more role) does not make old figures wrong to show; losing any of it does."""
        if not now or not isinstance(then, dict) or now['c'] != then.get('c'):
            return False
        return (set(then.get('g') or ()) <= set(now['g'])) and (set(then.get('p') or ()) <= set(now['p']))

    @api.model
    def _access_state(self, report):
        """'yes' | 'no' (access has changed: certain) | 'unknown' (the check itself failed)."""
        user = self.env.user
        if self.env.su or report.user_id != user or not user.has_group(PAYAI_USER):
            return 'no'
        try:
            with self.env.cr.savepoint():
                mark = self._access_mark(self._then(report))
        except Exception:                                   # noqa: BLE001
            _logger.warning("PayAI reports: the access check could not run", exc_info=True)
            return 'unknown'
        return 'yes' if self._covers(mark, _json(report.access_mark, {})) else 'no'

    @api.model
    def _allowed(self, report):
        """May the person see the stored figures of this row NOW? Anything but a clear yes is no."""
        return self._access_state(report) == 'yes'

    @api.model
    def _same_companies(self, report):
        """Allowed, and computed for the companies the person has ticked now."""
        return self._allowed(report) and self._then(report) == sorted(self.env.companies.ids)

    @api.model
    def _drop_files(self, reports):
        jobs = self.env['biz.report.job'].sudo().search([('payai_report_id', 'in', reports.ids)])
        jobs.mapped('attachment_id').unlink()
        jobs.unlink()

    @api.model
    def _hidden(self, report, message, extra=None):
        payload = {'report_id': report.id, 'title': report.name, 'html': '', 'css': '', 'notes': [message],
                   'formats': [], 'kind': 'report', 'as_at': '', 'stale': True, 'hidden': True,
                   'suggestions': []}
        payload.update(extra or {})
        return payload

    @api.model
    def _payload(self, report, extra=None):
        state = self._access_state(report)
        if state != 'yes':
            if state == 'no':                               # files go only when the change is certain
                self._drop_files(report)
            return self._hidden(report, self.env._(
                "What you can see has changed since these figures were made. "
                "Press Update figures to make them again."), extra)
        kit = self.env['biz.report.kit']
        doc = _json(report.doc_json, {})
        try:
            html = kit.render_html(doc)
        except Exception:                                   # noqa: BLE001 — a damaged row never shows a raw error
            _logger.warning("PayAI reports: stored report %s could not be shown", report.id, exc_info=True)
            return self._hidden(report, self.env._("This report could not be opened. Please make it again."), extra)
        payload = {
            'report_id': report.id, 'title': report.name,
            'html': html['html'], 'css': html['css'],
            'notes': _json(report.notes_json, []),
            'insights': [i for i in _json(report.insights_json, []) if isinstance(i, dict)],
            'formats': [f for f in kit.formats_available() if f in FILE_KINDS],
            'kind': (doc.get('meta') or {}).get('kind') or 'report',
            'as_at': (doc.get('meta') or {}).get('as_at') or '',
            'stale': not self._same_companies(report), 'hidden': False,
            'suggestions': self._suggestions(_json(report.plan_json, {})),
        }
        payload.update(extra or {})
        return payload

    def _suggestions(self, plan):
        """Up to four next steps, as ready-to-send sentences (no figures in them)."""
        _ = self.env._
        out = []
        items = [i for i in (plan.get('items') or []) if isinstance(i, dict)] if isinstance(plan, dict) else []
        dims = {d for item in items for d in (item.get('group_by') or []) if isinstance(d, str)}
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
            'company_ids_json': json.dumps(sorted(self.env.companies.ids)),
            'access_mark': json.dumps(self._access_mark(sorted(self.env.companies.ids))),
            'made_by': how if how in ('ai', 'rules') else False, 'words': state,
            'insights_json': False,                          # they were about the figures being replaced
        }
        if report:
            self._drop_files(report)                         # files of the figures being replaced
            report.sudo().write(values)
        else:
            report = self.sudo().create(dict(values, user_id=self.env.uid, company_id=self.env.company.id))
            old = self.sudo().search([('user_id', '=', self.env.uid)], offset=KEEP_REPORTS)
            self._drop_files(old)
            old.unlink()
        self._log('made', report, question=values['question'],
                  measures=', '.join((built.get('log') or {}).get('measures') or []),
                  made_by=values['made_by'], words=state)
        return report

    @api.model
    def rpc_ask(self, question, report_id=None, session_id=None):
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
            if is_insight_request(question) and not wanted_format(question) \
                    and not find_measures(fold(question), catalogue):
                # "give me insights on this": about the report on screen, not a change to it
                if not report:
                    return {'ok': False, 'report_id': False, 'messages': [
                        self.env._("Please make or open a report first. Then ask me to explain it.")]}
                return self._explain(report, question, session_id)
            current = (_json(report.plan_json, {}) or None) if report and self._same_companies(report) else None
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
        if fmt and fmt in FILE_KINDS and fmt in self.env['biz.report.kit'].formats_available():
            try:
                extra['file'] = self._file(report, fmt)
            except UserError:
                pass                                        # the page still shows; the file can be asked again
        payload = self._payload(report, extra)
        payload['session_id'] = self._keep_turn(session_id, question, report, payload)
        return payload

    @api.model
    def rpc_explain(self, report_id, question=None, session_id=None):
        """Say what the report on screen means: findings, unusual values, things to check."""
        self._gate()
        return self._explain(self._mine(report_id), question if isinstance(question, str) else '', session_id)

    @api.model
    def rpc_wants_insight(self, message):
        """Does this chat line ask what a chart or a report MEANS? The chat asks before it sends."""
        user = self.env.user
        if self.env.su or user._is_public() or not user.has_group(PAYAI_USER):
            return False
        return isinstance(message, str) and is_chart_insight_request(message[:2000]) \
            and not is_report_request(message[:2000]) and not wanted_format(message[:2000])

    @api.model
    def rpc_explain_chart(self, message_id, question=None):
        """Say what the chart of one chat answer means: findings, unusual values, what to check.

        Only for a chart in the caller's OWN chat: the figures are the ones that answer already
        showed them. `{ok: True, insights, message_id}` or `{ok: False, messages}`."""
        self._gate()
        _ = self.env._
        refused = {'ok': False, 'messages': [_("I could not find that chart. Please ask for it again.")]}
        try:
            message = self.env['payroll.ai.message'].browse(int(message_id)).exists()
        except (TypeError, ValueError, OverflowError):
            return refused
        if not message or message.role != 'assistant' or not message.chart_config:
            return refused
        message.conversation_id._check_owner()               # somebody else's chat: AccessError
        # the companies the person was working in when the chart was made: its figures are
        # theirs. All must still be the person's, and all must have switched this on.
        mine = self.env.user.company_ids.ids
        made_in = _json(message.chart_companies_json, [])
        if not made_in or not all(type(c) is int for c in made_in):
            # made before this was recorded: nobody can say whose figures these are
            return {'ok': False, 'message_id': message.id, 'messages': [
                _("This chart is too old to explain. Please ask for the chart again.")]}
        if not set(made_in) <= set(mine):
            return refused
        doc = chart_document(_json(message.chart_config, {}), self.env.lang or 'en_US')
        if doc is None:
            return {'ok': False, 'message_id': message.id, 'messages': [
                _("I cannot explain this chart. It has too many points, or figures I cannot read.")]}
        question = question if isinstance(question, str) else ''
        items, how = self.env['pb.payai.report.planner'].explain(doc, question, companies=made_in, chart=True)
        if how != 'written':
            return {'ok': False, 'message_id': message.id, 'messages': [{
                'off': _("Explaining reports with AI is switched off for a company in this report. "
                         "An administrator can switch it on in Settings, under AI providers."),
                'no_ai': _("PayAI needs an AI connection to explain a report. Please ask your administrator."),
                'empty': _("There are no figures in this chart to explain."),
            }.get(how) or _("I could not explain this chart this time. Please try again.")]}
        message.sudo().write({'explained_json': json.dumps(items)})
        self._log('explained', question=(question or _("Explain this chart"))[:2000])
        return {'ok': True, 'message_id': message.id, 'insights': items}

    def _explain(self, report, question, session_id=None):
        """The page again with `insights`, or `ok: False` with plain `messages`.

        The stored figures are read only after the same check as opening the report: what the
        person can see now still covers what they could see when the figures were made."""
        _ = self.env._
        state = self._access_state(report)
        if state != 'yes':
            return self._payload(report, {'ok': True})       # the "what you can see has changed" page
        if self._then(report) != sorted(self.env.companies.ids):
            return {'ok': False, 'report_id': report.id, 'messages': [
                _("These figures were made for other companies. Press Update figures, then ask again.")]}
        try:
            items, how = self.env['pb.payai.report.planner'].explain(
                _json(report.doc_json, {}), question, companies=self._then(report))
        except RecursionError:                               # a damaged row
            items, how = [], 'refused'

        if how != 'written':
            return {'ok': False, 'report_id': report.id, 'messages': [{
                'off': _("Explaining reports with AI is switched off for a company in this report. "
                         "An administrator can switch it on in Settings, under AI providers."),
                'no_ai': _("PayAI needs an AI connection to explain a report. Please ask your administrator."),
                'empty': _("There are no figures in this report to explain."),
            }.get(how) or _("I could not explain this report this time. Please try again.")]}
        report.sudo().write({'insights_json': json.dumps(items)})
        self._log('explained', report, question=(question or '')[:2000])
        payload = self._payload(report, {'ok': True, 'explained': True})
        payload['session_id'] = self._keep_turn(
            session_id, question.strip() or _("Explain this report"), report, payload,
            text=_("I have explained your report: %s", payload.get('title') or ''))
        return payload

    def _keep_turn(self, session_id, question, report, payload, text=None):
        """Leave the question and "your report is ready" in the asker's own
        chat, so both are still there after a reload. Returns the chat's id.

        Only into the asker's OWN conversation (an id that is not theirs falls
        back to their active one). The rows carry the report's id and nothing
        of its figures; opening it again goes through the same access checks
        as the first time. Marked so they are never part of what is handed to
        the outside AI as chat history. A refusal here must not cost the person
        the report they just made."""
        try:
            with self.env.cr.savepoint():
                session = self.env['payroll.ai.conversation']._session_or_own(session_id)
                if self._cleared_meanwhile(session):
                    return session.id
                if payload.get('hidden'):
                    text = "\n".join(payload.get('notes') or [])
                elif not text:
                    text = self.env._("Your report is ready: %s", payload.get('title') or '')
                session.add_message('user', question.strip()[:2000], intent=REPORT_TURN)
                session.add_message('assistant', text, intent=REPORT_TURN,
                                    card={'kind': 'report', 'report_id': report.id})
                return session.id
        except (AccessError, UserError, ValueError, TypeError):
            # A clash with another request (two first questions at once) is
            # NOT caught: the platform retries the whole call, and the turn is
            # kept on the second try.
            _logger.warning("PayAI reports: the chat turn was not kept.", exc_info=True)
            return False

    def _cleared_meanwhile(self, session):
        """Did the person press "New chat" while this report was being made?

        This call still sees the chat as it was when it started. A second,
        fresh look at the database sees it as it is now: messages then and
        none now means it was cleared, and the turn is not written back into
        a chat the person has just emptied."""
        if not session.message_ids:
            return False
        with self.env.registry.cursor() as fresh:
            fresh.execute("SELECT 1 FROM payroll_ai_message WHERE conversation_id = %s LIMIT 1",
                          (session.id,))
            return not fresh.fetchone()

    @api.model
    def rpc_is_report(self, message):
        """Does this chat message ask for a report? The chat page asks before it sends."""
        user = self.env.user
        if self.env.su or user._is_public() or not user.has_group(PAYAI_USER):
            return False
        return isinstance(message, str) and is_report_request(message[:2000])

    @api.model
    def rpc_open(self, report_id):
        self._gate()
        return self._payload(self._mine(report_id), {'ok': True})

    @api.model
    def rpc_refresh(self, report_id):
        self._gate()
        report = self._mine(report_id)
        plan = _json(report.plan_json, {})
        if not plan:
            return {'ok': False, 'report_id': report.id,
                    'messages': [self.env._("This report could not be opened. Please make it again.")]}
        try:
            report = self._compute(plan, report.question, report.made_by, report=report)
        except (PlanError, ReportAccessRefused, UserError, AccessError) as exc:
            return {'ok': False, 'report_id': report.id, 'messages': [
                str(exc.args[0]) if isinstance(exc, (ReportAccessRefused, UserError))
                and not isinstance(exc, AccessError) and exc.args
                else self.env._("I could not update the figures. Please ask again.")]}
        return self._payload(report, {'ok': True})

    @api.model
    def rpc_mine(self, limit=20):
        self._gate()
        try:
            limit = max(1, min(int(limit or 20), 50))
        except (TypeError, ValueError):
            limit = 20
        rows = self.sudo().search([('user_id', '=', self.env.uid)], limit=limit)
        return [{'report_id': r.id, 'title': r.name, 'when': fields.Datetime.to_string(r.write_date)}
                for r in rows]

    # ----------------------------------------------------------------- files
    @api.model
    def _file(self, report, fmt):
        """Queue a file of this report; `{job_id}` for `biz.report.job.rpc_status`."""
        if not self._same_companies(report):
            raise UserError(self.env._(
                "The companies selected at the top of the screen, or what you can see, have changed. "
                "Press Update figures first, then ask for the file."))
        doc = _json(report.doc_json, {})
        if not doc:
            raise UserError(self.env._("This report could not be opened. Please make it again."))
        job = self.env['biz.report.job'].enqueue(doc, fmt, report.name)
        job_id = job.id if hasattr(job, 'id') else int(job)
        self.env['biz.report.job'].sudo().browse(job_id).write({'payai_report_id': report.id})
        report.sudo().write({'files_made': report.files_made + 1})
        self._log('file', report, fmt=fmt)
        return {'job_id': job_id, 'fmt': fmt}

    @api.model
    def rpc_file(self, report_id, fmt):
        self._gate()
        if fmt not in FILE_KINDS:
            return {'ok': False, 'messages': [self.env._("I cannot make that kind of file.")]}
        report = self._mine(report_id)
        try:
            return dict(self._file(report, fmt), ok=True)
        except UserError as exc:
            return {'ok': False, 'messages': [str(exc.args[0])]}

    # ------------------------------------------------- what is behind a number
    @api.model
    def rpc_behind(self, report_id, ref):
        """`ref` = 'fig:<id>' or 'ds:<id>' of the STORED document. Rows come back only when the
        engine's own checks allow them, recomputed now with the caller's access."""
        self._gate()
        report = self._mine(report_id)
        if not self._allowed(report):
            return {'ok': False, 'messages': [self.env._(
                "What you can see has changed since these figures were made. "
                "Press Update figures to make them again.")]}
        doc = _json(report.doc_json, {})
        kind, _sep, key = (ref if isinstance(ref, str) else '').partition(':')
        holder = doc.get('figures' if kind == 'fig' else 'datasets' if kind == 'ds' else '', {})
        entry = holder.get(key) if isinstance(holder, dict) else None
        source = entry.get('source') if isinstance(entry, dict) else None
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
        rows, columns = self._plain_rows(rows, source)
        self._log('behind', report, measures=str(source.get('measure') or ''))
        return {'ok': True, 'rows': rows, 'more': more,
                'about': {'measure': source.get('measure'), 'period': source.get('period'),
                          'group_by': source.get('group_by'), 'count': source.get('rows'),
                          'columns': columns}}

    @api.model
    def _plain_day(self, text):
        """'2026-11-30' -> '30 November 2026'; '2026-11' -> 'November 2026' (the person's language)."""
        from datetime import date
        from odoo.tools import format_date
        try:
            parts = [int(p) for p in text.split('-')]
            if len(parts) == 3:
                return format_date(self.env, date(*parts), date_format='d MMMM y')
            if len(parts) == 2:
                return format_date(self.env, date(parts[0], parts[1], 1), date_format='MMMM y')
        except (ValueError, TypeError):
            pass
        return text

    @api.model
    def _plain_rows(self, rows, source):
        """Detail rows as the person reads them: the value written out with its separators and
        currency, column titles in their language, no technical columns."""
        from odoo.addons.biz_report_kit.kit.formats import format_value
        from ..reports.catalogue import MEASURES
        _ = self.env._
        titles = {
            'employee': _('Employee'), 'department': _('Department'), 'company': _('Company'),
            'country': _('Country'), 'scheme': _('Pay scheme'), 'job': _('Job title'), 'month': _('Month'),
            'employment_type': _('Employment type'), 'gender': _('Gender'), 'leave_type': _('Leave type'),
            'deduction_type': _('Deduction type'), 'stage': _('Stage'), 'date': _('Date'),
            'count': _('Records'),
        }
        definition = MEASURES.get(source.get('measure')) or {}
        titles['value'] = _(definition.get('label') or 'Value')
        lang = self.env.lang or 'en_US'
        out, seen = [], []
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict):
                continue
            fmt = definition.get('format') or 'number'
            spec = {'format': fmt, 'decimals': row.get('decimals', 0 if fmt == 'integer' else 2)}
            if row.get('currency'):
                spec['currency'] = row['currency']
            plain = {}
            for key, value in row.items():
                if key not in titles or isinstance(value, (dict, list)):
                    continue                               # decimals, currency, ids: not for reading
                if key in ('date', 'month') and isinstance(value, str) and value:
                    value = self._plain_day(value)
                if key == 'value':
                    try:
                        value = format_value(value, spec, lang)
                    except Exception:                       # noqa: BLE001
                        value = str(value)
                plain[key] = value if isinstance(value, str) else str(value)
                if key not in seen:
                    seen.append(key)
            out.append(plain)
        order = [k for k in seen if k not in ('value', 'count')] + [k for k in ('value', 'count') if k in seen]
        return out, [[key, str(titles[key])] for key in order]


class PayaiReportLog(models.Model):
    _name = 'pb.payai.report.log'
    _description = 'PayAI report log'
    _order = 'id desc'

    kind = fields.Selection([('made', 'Report made'), ('file', 'File made'), ('behind', 'Detail opened'),
                             ('explained', 'Report explained')],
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
