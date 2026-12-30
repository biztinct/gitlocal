# -*- coding: utf-8 -*-
import calendar
import logging
from datetime import date, timedelta

from odoo.tools import format_date
from odoo import api, fields, models
from odoo.addons.pb_hr_payroll_formula.models import pay_period

_logger = logging.getLogger(__name__)

SOURCES = [
    {'id': 'excel', 'label': 'Excel / CSV file'},
    {'id': 'api_data_store', 'label': 'API data store'},
    {'id': 'manual', 'label': 'Manual entry'},
]


def _period_presets():
    """Quick period chips for step 1 — mirrors hr.payroll.import.batch
    _onchange_payroll_period so the dates match the native form."""
    today = date.today()
    last_day = calendar.monthrange(today.year, today.month)[1]
    first_cur = today.replace(day=1)
    last_prev = first_cur - timedelta(days=1)
    def iso(d):
        return d.isoformat()

    def chip(cid, label, a, b):
        # RUNSRC B3 — every preset carries its own Mon-Fri count, computed by
        # the ONE definition in pay_period. Nothing here re-counts working days.
        std = pay_period.default_standard_work_days(a, b)
        return {'id': cid, 'label': label, 'date_from': iso(a), 'date_to': iso(b),
                'std_days': std or ''}

    return [
        chip('current', 'This month', first_cur, today.replace(day=last_day)),
        chip('previous', 'Last month', last_prev.replace(day=1), last_prev),
        chip('mid_cycle', 'Mid cycle', first_cur, today.replace(day=15)),
        chip('end_cycle', 'End cycle', first_cur, today.replace(day=last_day)),
        {'id': 'custom', 'label': 'Custom', 'date_from': '', 'date_to': '',
         'std_days': ''},
    ]


def _err(e):
    return str(getattr(e, 'name', None) or e) or 'Unexpected error'


class PbImportWizard(models.AbstractModel):
    """Backend orchestration for the guided Import wizard.

    Drives the existing hr.payroll.import.batch lifecycle (load → match →
    validate → process) — no new lifecycle logic. Each step is wrapped so a
    failure surfaces as a readable message rather than aborting the UI.
    """
    _name = 'pb.import.wizard'
    _description = 'Payobook guided import wizard orchestration'

    # ---------------- Step 1: defaults ----------------
    @api.model
    def get_defaults(self):
        today = fields.Date.today()
        configs = []
        try:
            for c in self.env['hr.formula.config'].search([], limit=50):
                configs.append({'id': c.id, 'name': c.name})
        except Exception:
            pass
        connectors = []
        try:
            for c in self.env['hr.integration.connector'].search(
                    [('active', '=', True)], limit=20):
                connectors.append({'id': c.id, 'name': c.name, 'type': c.connector_type})
        except Exception:
            pass
        return {
            'today': today.isoformat(),
            'company': self.env.company.name,
            'name': self.env._('Import %s', format_date(self.env, today, date_format='dd MMM y')),
            'sources': [dict(item, label=self.env._(item['label'])) for item in SOURCES],
            'configs': configs,
            'connectors': connectors,
            'periods': [dict(item, label=self.env._(item['label'])) for item in _period_presets()],
        }

    # ---------------- summary ----------------
    @api.model
    def get_summary(self, batch_id):
        b = self.env['hr.payroll.import.batch'].browse(batch_id)
        if not b.exists():
            return {'error': 'Batch not found'}
        lines = []
        for l in b.import_line_ids[:300]:
            lines.append({
                'id': l.id,
                'code': l.employee_code or '',
                'name': l.employee_name or '—',
                'state': l.state,
                'is_new': bool(l.is_new_employee),
                'error': l.error_message or '',
            })
        return {
            'batch_id': b.id, 'name': b.name, 'state': b.state,
            'total_lines': b.total_lines, 'matched': b.matched_employees,
            'new': b.new_employees, 'errors': b.error_lines, 'processed': b.processed_lines,
            'lines': lines,
            'created_employees': len(b.created_employee_ids),
            'created_payslips': len(b.created_payslip_ids),
            'payslip_run_id': b.payslip_run_id.id or False,
            'payslip_run_name': b.payslip_run_id.name or '',
            # APPROVAL MATRIX P5 — committing a file now ASKS. A summary that
            # only counted what was created would read as "nothing happened" on
            # a file that is perfectly fine and simply waiting for somebody.
            **self._approval_summary(b),
            # PSCHEME P2b D — people of this file whose own pay scheme is
            # another one: listed, never changed (quiet at zero).
            'own_elsewhere': b.pb_own_scheme_elsewhere()
            if hasattr(b, 'pb_own_scheme_elsewhere') else {'count': 0},
            'error': None,
        }

    def _approval_summary(self, batch):
        summary = {'commit_label': self._commit_label(batch)}
        summary.update(self._approval_state(batch))
        return summary

    def _commit_label(self, batch):
        """Asked of the ENGINE, every read: a route exists whether or not
        anybody ticked a box, and the button has to say what the press costs."""
        Cockpit = self.env.get('pb.import.batch.cockpit')
        if Cockpit is not None and hasattr(Cockpit, '_commit_label'):
            try:
                return Cockpit._commit_label(batch)
            except Exception:   # noqa: BLE001 — a label must never raise
                pass
        return 'Commit import'

    def _approval_state(self, batch):
        request = getattr(batch, 'approval_request_id', False)
        if not request or request.state in ('applied', 'cancelled'):
            return {'pending': False, 'with_whom': '', 'request_id': 0}
        return {
            'pending': request.state in ('pending', 'blocked'),
            'with_whom': (batch._waiting_for()
                          if hasattr(batch, '_waiting_for') else ''),
            'request_id': request.id,
            'block_reason': request.block_reason or '',
        }

    # ---------------- Step 1 → 2: create + load + match ----------------
    @api.model
    def create_and_load(self, vals):
        Batch = self.env['hr.payroll.import.batch']
        source = vals.get('source_type') or 'excel'
        cvals = {
            'name': vals.get('name') or 'Import',
            'source_type': source,
        }
        if vals.get('formula_config_id'):
            cvals['formula_config_id'] = int(vals['formula_config_id'])
        if vals.get('connector_id'):
            cvals['connector_id'] = int(vals['connector_id'])
        if vals.get('date_from'):
            cvals['date_from'] = vals['date_from']
        if vals.get('date_to'):
            cvals['date_to'] = vals['date_to']
        # RUNSRC B3 — standard working days, as typed on step 1.
        #
        # EMPTY IS NOT ZERO. Blank means "nobody said, use the Mon-Fri count of
        # the period"; zero would mean this run pays a full month against no
        # working days at all, which divides by zero in every daily-rate
        # formula in the product. Anything non-positive or unreadable is
        # therefore treated as blank, never written.
        std_days = vals.get('std_days')
        if std_days not in (None, '', False):
            try:
                std_days = float(std_days)
            except (TypeError, ValueError):
                std_days = 0.0
            if std_days > 0:
                cvals['pb_std_work_days'] = std_days
        # the OWL wizard sends file_b64 / file_name; accept import_file too
        _file = vals.get('import_file') or vals.get('file_b64')
        if _file:
            cvals['import_file'] = _file
            cvals['import_filename'] = (
                vals.get('import_filename') or vals.get('file_name') or 'import.xlsx'
            )
        batch = Batch.create(cvals)

        err = None
        try:
            if source == 'api_data_store':
                batch.action_load_from_data_store()
            elif source == 'excel':
                batch.action_load_file()
            # manual: leave at draft for the user to add lines on the form
        except Exception as e:
            _logger.warning("Import wizard load failed: %s", e)
            err = _err(e)
        # auto-match after a successful load
        if not err and batch.state == 'loaded':
            try:
                batch.action_match_employees()
            except Exception as e:
                _logger.warning("Import wizard match failed: %s", e)
                err = _err(e)
        s = self.get_summary(batch.id)
        s['error'] = err
        return s

    # ---------------- Step 2 → 3: validate ----------------
    @api.model
    def do_validate(self, batch_id):
        b = self.env['hr.payroll.import.batch'].browse(batch_id)
        err = None
        try:
            b.action_validate()
        except Exception as e:
            _logger.warning("Import wizard validate failed: %s", e)
            err = _err(e)
        s = self.get_summary(batch_id)
        s['error'] = err
        return s

    # ---------------- Step 3 → 4: process (commit) ----------------
    @api.model
    def do_process(self, batch_id):
        b = self.env['hr.payroll.import.batch'].browse(batch_id)
        err = None
        try:
            # Returning a summary commits this request. Roll back the whole
            # attempt (including any rows already saved) before catching it.
            with self.env.cr.savepoint():
                b.action_process()
        except Exception as e:
            _logger.warning("Import wizard process failed: %s", e)
            err = _err(e)
        # An immediate approval can also return normally after its own
        # savepoint rolled back the apply. Keep that approval's audit trail.
        request = b.approval_request_id
        if not err and b.state != 'done' and request and request.state == 'approved' and request.block_reason:
            err = request.block_reason
        s = self.get_summary(batch_id)
        s['error'] = err
        return s

    # ---------------- inline line fixes ----------------
    @api.model
    def fix_line(self, line_id, op):
        line = self.env['hr.payroll.import.line'].browse(line_id)
        try:
            if op == 'retry' and hasattr(line, 'action_retry'):
                line.action_retry()
            elif op == 'skip' and hasattr(line, 'action_skip'):
                line.action_skip()
        except Exception as e:
            _logger.debug("fix_line failed: %s", e)
        return self.get_summary(line.batch_id.id)

    # ---------------- inline manual match (mirrors line match wizard action_confirm) ----------------
    @api.model
    def search_employees(self, term, limit=20):
        """Typeahead for the inline manual-match picker."""
        term = (term or '').strip()
        dom = []
        if term:
            dom = ['|', '|', ('name', 'ilike', term),
                   ('barcode', 'ilike', term), ('work_email', 'ilike', term)]
        out = []
        for e in self.env['hr.employee'].search(dom, limit=limit):
            out.append({'id': e.id, 'name': e.name,
                        'code': e.barcode or '', 'email': e.work_email or ''})
        return out

    @api.model
    def match_line(self, line_id, employee_id=False, create_new=False):
        """Resolve one line: attach an existing employee, or flag a new one
        to be created on commit. Replicates hr.payroll.import.line.match.wizard."""
        line = self.env['hr.payroll.import.line'].browse(line_id)
        try:
            if create_new:
                line.write({'is_new_employee': True, 'employee_id': False, 'state': 'matched'})
            elif employee_id:
                line.write({'employee_id': int(employee_id),
                            'is_new_employee': False, 'state': 'matched'})
        except Exception as e:
            _logger.debug("match_line failed: %s", e)
        return self.get_summary(line.batch_id.id)
