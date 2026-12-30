# -*- coding: utf-8 -*-

import logging
import json
import re
from datetime import date, datetime, timedelta, time
from decimal import Decimal
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from ..formula_engine.column_manager import ColumnManager
# COLROLES — the employee-code marker tuple and the header-candidate lists used to
# exist in three and five copies respectively inside this file, drifting apart by a
# word or two each time somebody added a spelling. `column_role_classifier` is now
# the definition; the names below are the same strings in the same order.
from .bank_account_util import (
    acc_numbers_match,
    sanitize_acc_number,
    sanitize_bank_text,
)
from . import input_provenance
from . import pay_period
from . import value_kind_classifier
from .column_role_classifier import (
    EMPLOYEE_CODE_MARKERS,
    EMPLOYEE_CODE_HEADER_CANDIDATES,
    EMPLOYEE_NAME_HEADER_CANDIDATES,
    EXTERNAL_CODE_HEADER_CANDIDATES,
    EXTERNAL_NAME_HEADER_CANDIDATES,
    find_primary_key_header,
)

_logger = logging.getLogger(__name__)

# JOURNEY J2 — the primary-key value of the phantom row `_load_multisheet_data`
# uses to shape a workbook that has headings and no data. It never survives the
# call (see `shape_only`); it exists so the merge has something to key on.
_SHAPE_PROBE = '\x00pb-shape-probe'

# RECORDS R1 — the two refusals a one-time file can hand back, in the words the
# person reading the exception list needs: what happened, why, and what it cost
# them (the row was not paid). Module constants so the wizard, the tests and the
# screen all quote the SAME sentence.
ONE_TIME_NO_EMPLOYEE = (
    "Not in Payobook yet — a one-time file saves nothing, so this row was not paid")
ONE_TIME_NO_CONTRACT = (
    "No contract to pay against — a one-time file creates none")


def json_serializer(obj):
    """Custom JSON serializer for objects not serializable by default json code"""
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


# ---------------------------------------------------------------------------
# MAPFIX D5 — the ONE predicate for "what happens to a many2one column".
#
# `_coerce_mapped_value` resolves a many2one by NAME and creates the record when
# it finds nothing — but only when the comodel actually has a `name` field. When
# its identity lives somewhere else (`res.partner.bank`, whose `_rec_name` is the
# account number) it deliberately refuses and stores nothing: minting a bank
# account out of a spreadsheet cell nobody has checked is the one outcome an
# import must not produce.
#
# That behaviour is correct and stays. What was missing is that a person wiring
# the column could not see it BEFORE the import ran. The studio's right-hand card
# now says which of the two will happen — and it says so by calling these
# functions, not by re-typing the rule. Two copies of a predicate are two answers
# the day one of them is edited.
# ---------------------------------------------------------------------------
def m2o_resolution_key(comodel):
    """Which field of `comodel` an imported cell is matched against, or None when
    there is nothing to match by at all."""
    if 'name' in comodel._fields:
        return 'name'
    rec_name = comodel._rec_name
    return rec_name if rec_name and rec_name in comodel._fields else None


def m2o_creates_missing(comodel):
    """True when an unseen value CREATES a record of `comodel`; False when the
    value must already exist (or cannot be resolved at all)."""
    return m2o_resolution_key(comodel) == 'name'


class HrPayrollImportBatch(models.Model):
    """
    Batch processing model for payroll import from Excel/connectors.
    This is a NEW staging model - does NOT use existing zoho staging tables.
    """
    _name = 'hr.payroll.import.batch'
    _description = 'Payroll Import Batch'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    name = fields.Char(
        string='Batch Name',
        required=True,
        tracking=True,
        default=lambda self: _('New Import Batch')
    )

    # Source Configuration
    # JOURNEY J3 S5 — `('connector', 'Integration Connector')` is GONE.
    #
    # It was a source a user could choose and the system could not load. There has
    # never been an `action_load_from_connector` in this codebase: every door routes
    # a connector batch to `action_load_from_data_store`, which refuses anything
    # that is not `api_data_store` (see its guard below). So the value produced a
    # batch that reached `draft` and stopped, with a refusal whose text blamed the
    # user's choice for a loader that was never written.
    #
    # `api_data_store` is what "pull from the connected system" has always MEANT
    # here — the connector writes `hr.api.data.store` rows and the batch reads
    # those. One value for one behaviour. The migration converts any surviving row
    # (expected 0 on all four databases) rather than leaving an unselectable value
    # rendering as a blank radio button.
    source_type = fields.Selection([
        ('excel', 'Excel/CSV File'),
        ('api_data_store', 'API Data Store'),
        ('manual', 'Manual Entry'),
    ], string='Source Type', required=True, default='excel', tracking=True)

    connector_id = fields.Many2one(
        'hr.integration.connector',
        string='Connector',
        domain="[('connector_type', 'in', ['excel', 'zoho', 'sap', 'workday', 'oracle'])]"
    )

    formula_config_id = fields.Many2one(
        'hr.formula.config',
        string='Formula Configuration',
        required=True,
        tracking=True,
        help="Formula configuration to use for salary calculations"
    )

    # File Import Fields
    import_file = fields.Binary(string='Import File', attachment=True)
    import_filename = fields.Char(string='Filename')
    file_header_row = fields.Integer(
        string='Header Row',
        default=1,
        help="Row number containing column headers (1-based)"
    )
    file_data_start_row = fields.Integer(
        string='Data Start Row',
        default=2,
        help="Row number where data starts (1-based)"
    )
    file_sheet_name = fields.Char(
        string='Sheet Name',
        default='Sheet1',
        help="Name of the Excel sheet to import (leave empty for first sheet)"
    )

    # Period Information
    payroll_period = fields.Selection([
        ('current', 'Current Month'),
        ('previous', 'Previous Month'),
        ('mid_cycle', 'Mid Cycle'),
        ('end_cycle', 'End Cycle'),
        ('custom', 'Custom Period'),
    ], string='Payroll Period', default='current', required=True)

    date_from = fields.Date(string='Period Start')
    date_to = fields.Date(string='Period End')

    # RUNSRC B2 — what this load was told a full month is worth. Stored and
    # defaulted from the Mon-Fri count of the period, never computed, so a
    # holiday adjustment survives anything later touching the dates. Carried
    # onto the pay run this load creates, so the two can never disagree.
    pb_std_work_days = fields.Float(
        string='Standard working days',
        digits=(16, 2),
        help="How many working days a full month is paid against. Starts as "
             "the Monday-to-Friday count of this period; lower it for a month "
             "with public holidays.",
    )

    # Country and Company
    country_code = fields.Selection(
        related='formula_config_id.country_code',
        string='Country',
        store=True
    )
    cycle_type = fields.Selection(
        related='formula_config_id.cycle_type',
        string='Cycle Type',
        readonly=True
    )
    use_proration = fields.Boolean(
        related='formula_config_id.use_proration',
        string='Use Proration',
        readonly=True
    )
    use_auto_retro = fields.Boolean(
        related='formula_config_id.use_auto_retro',
        string='Use Auto Retro',
        readonly=True
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True
    )

    active = fields.Boolean(
        string='Active',
        default=True,
        help="If unchecked, this record will be archived and hidden from the default view."
    )

    # Import Lines (Staging Data)
    import_line_ids = fields.One2many(
        'hr.payroll.import.line',
        'batch_id',
        string='Import Lines'
    )

    # Statistics
    total_lines = fields.Integer(
        string='Total Lines',
        compute='_compute_statistics',
        store=True
    )
    matched_employees = fields.Integer(
        string='Matched Employees',
        compute='_compute_statistics',
        store=True
    )
    new_employees = fields.Integer(
        string='New Employees',
        compute='_compute_statistics',
        store=True
    )
    error_lines = fields.Integer(
        string='Error Lines',
        compute='_compute_statistics',
        store=True
    )
    processed_lines = fields.Integer(
        string='Processed Lines',
        compute='_compute_statistics',
        store=True
    )
    proration_line_count = fields.Integer(
        string='Proration Lines',
        compute='_compute_proration_line_count'
    )
    retro_adjustment_count = fields.Integer(
        string='Retro Adjustments',
        compute='_compute_retro_adjustment_count'
    )
    carryover_count = fields.Integer(
        string='Carryovers',
        compute='_compute_carryover_count'
    )

    # State
    state = fields.Selection([
        ('draft', 'Draft'),
        ('loaded', 'Data Loaded'),
        ('matched', 'Employees Matched'),
        ('validated', 'Validated'),
        ('processing', 'Processing'),
        ('done', 'Completed'),
        ('error', 'Error'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', tracking=True)

    # Options
    auto_create_employees = fields.Boolean(
        string='Auto-Create Employees',
        default=True,
        help="Automatically create employees for unmatched records"
    )
    auto_create_contracts = fields.Boolean(
        string='Auto-Create Contracts',
        default=True,
        help="Automatically create contracts for new employees"
    )
    match_by_code = fields.Boolean(
        string='Match by Employee Code',
        default=True,
        help="First try to match employees by their code/ID"
    )
    match_by_email = fields.Boolean(
        string='Match by Email',
        default=True,
        help="If code match fails, try matching by email"
    )
    # RECORDS R1 — the file feeds ONE pay run and is then forgotten. Default
    # False everywhere: a batch created by the Import door, an API feed or an
    # older test behaves exactly as it always has.
    one_time = fields.Boolean(
        string="Use these values once",
        default=False,
        help="The file feeds this pay run only. Nothing is saved to employee, "
             "contract or bank records, and no new employees or contracts are "
             "created."
    )

    # Payslip Settings
    create_payslips = fields.Boolean(
        string='Create Payslips',
        default=True,
        help="Create payslips for matched/created employees"
    )
    payslip_state = fields.Selection([
        ('draft', 'Draft'),
        ('verify', 'Waiting'),
        ('done', 'Done'),
    ], string='Payslip State', default='draft',
       help="State to set for created payslips")
    payroll_journal_id = fields.Many2one(
        'account.journal',
        string='Payroll Journal',
        domain="[('type', '=', 'general'), ('company_id', 'in', allowed_company_ids)]",
        help="Journal to use when creating payslips. If empty, falls back to the configuration's journal or the first general journal."
    )

    # Processing Log
    processing_log = fields.Text(
        string='Processing Log',
        readonly=True
    )

    # Results
    created_employee_ids = fields.Many2many(
        'hr.employee',
        'payroll_import_batch_created_employees_rel',
        'batch_id', 'employee_id',
        string='Created Employees',
        readonly=True
    )
    created_contract_ids = fields.Many2many(
        'hr.contract',
        'payroll_import_batch_created_contracts_rel',
        'batch_id', 'contract_id',
        string='Created Contracts',
        readonly=True
    )
    created_payslip_ids = fields.Many2many(
        'hr.payslip',
        'payroll_import_batch_created_payslips_rel',
        'batch_id', 'payslip_id',
        string='Created Payslips',
        readonly=True
    )
    payslip_run_id = fields.Many2one(
        'hr.payslip.run',
        string='Payslip Run',
        readonly=True,
        help="Batch-generated payslip run containing the created payslips."
    )

    @api.onchange('formula_config_id')
    def _onchange_formula_config_id(self):
        """Default payroll journal from configuration."""
        if self.formula_config_id and self.formula_config_id.payroll_journal_id:
            self.payroll_journal_id = self.formula_config_id.payroll_journal_id

    @api.onchange('company_id')
    def _onchange_company_id(self):
        """Default payroll journal from the first available general journal."""
        if self.company_id and not self.payroll_journal_id and not self.formula_config_id:
            self.payroll_journal_id = self._get_first_general_journal(self.company_id)

    @api.depends('import_line_ids', 'import_line_ids.state', 'import_line_ids.employee_id')
    def _compute_statistics(self):
        for batch in self:
            lines = batch.import_line_ids
            batch.total_lines = len(lines)
            batch.matched_employees = len(lines.filtered(lambda l: l.employee_id and not l.is_new_employee))
            batch.new_employees = len(lines.filtered(lambda l: l.is_new_employee))
            batch.error_lines = len(lines.filtered(lambda l: l.state == 'error'))
            batch.processed_lines = len(lines.filtered(lambda l: l.state == 'processed'))

    def _compute_proration_line_count(self):
        for batch in self:
            batch.proration_line_count = self.env['hr.payroll.proration.line'].search_count([
                ('import_batch_id', '=', batch.id)
            ])

    def _compute_retro_adjustment_count(self):
        for batch in self:
            batch.retro_adjustment_count = self.env['hr.payroll.retro.adjustment'].search_count([
                ('applied_in_batch_id', '=', batch.id)
            ])

    def _compute_carryover_count(self):
        for batch in self:
            batch.carryover_count = self.env['hr.payroll.cycle.carryover'].search_count([
                ('import_batch_id', '=', batch.id)
            ])

    def action_view_carryovers(self):
        """Open the list of carryover records created for this batch."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Carryovers - %s') % self.name,
            'res_model': 'hr.payroll.cycle.carryover',
            'view_mode': 'list,form',
            'domain': [('import_batch_id', '=', self.id)],
            'context': {'default_import_batch_id': self.id},
        }

    @api.onchange('payroll_period')
    def _onchange_payroll_period(self):
        """Set date_from and date_to based on selected period"""
        import calendar
        from datetime import timedelta

        today = date.today()
        if self.payroll_period == 'current':
            self.date_from = today.replace(day=1)
            last_day = calendar.monthrange(today.year, today.month)[1]
            self.date_to = today.replace(day=last_day)
        elif self.payroll_period == 'previous':
            first_of_current = today.replace(day=1)
            last_of_previous = first_of_current - timedelta(days=1)
            self.date_to = last_of_previous
            self.date_from = last_of_previous.replace(day=1)
        elif self.payroll_period == 'mid_cycle':
            self.date_from = today.replace(day=1)
            self.date_to = today.replace(day=15)
        elif self.payroll_period == 'end_cycle':
            last_day = calendar.monthrange(today.year, today.month)[1]
            self.date_from = today.replace(day=1)
            self.date_to = today.replace(day=last_day)
        self._onchange_pb_std_work_days()

    @api.onchange('date_from', 'date_to')
    def _onchange_pb_std_work_days(self):
        """Offer the Mon-Fri count, but never overwrite what somebody typed.

        RUNSRC B2. Silently replacing a holiday adjustment because a date was
        nudged is exactly the bug this feature exists to prevent, so this only
        ever fills a blank.
        """
        for batch in self:
            if batch.pb_std_work_days and batch.pb_std_work_days > 0:
                continue
            default = pay_period.default_standard_work_days(
                batch.date_from, batch.date_to)
            if default:
                batch.pb_std_work_days = default

    def _pb_standard_work_days(self):
        """The standard working days this load should be resolved against.

        The RUN wins, because the run is what is being paid and it is where a
        payroll officer adjusts the number; then what the load itself was told;
        then the Mon-Fri count of the period. Zero and negative mean "nobody
        said" at every one of those three levels.
        """
        self.ensure_one()
        run = self.payslip_run_id
        if run and run.pb_std_work_days and run.pb_std_work_days > 0:
            return run.pb_std_work_days
        if self.pb_std_work_days and self.pb_std_work_days > 0:
            return self.pb_std_work_days
        return pay_period.default_standard_work_days(
            self.date_from, self.date_to)

    @api.model_create_multi
    def create(self, vals_list):
        """Generate sequence name on create"""
        for vals in vals_list:
            if not vals.get('pb_std_work_days'):
                default = pay_period.default_standard_work_days(
                    vals.get('date_from'), vals.get('date_to'))
                if default:
                    vals['pb_std_work_days'] = default
            if vals.get('name', _('New Import Batch')) == _('New Import Batch'):
                vals['name'] = self.env['ir.sequence'].next_by_code('hr.payroll.import.batch') or _('New Import Batch')
            if not vals.get('payroll_journal_id'):
                # First try formula config's journal
                config_id = vals.get('formula_config_id')
                if config_id:
                    config = self.env['hr.formula.config'].browse(config_id)
                    if config.payroll_journal_id:
                        vals['payroll_journal_id'] = config.payroll_journal_id.id
                # Fall back to first general journal only if still not set
                if not vals.get('payroll_journal_id'):
                    # Match the company the ORM will apply when the form
                    # supplies a default and the upload omits company_id.
                    company_id = (vals.get('company_id') or self.env.context.get('default_company_id')
                                  or self.env.company.id)
                    journal = self._get_first_general_journal(
                        self.env['res.company'].browse(company_id), for_batch_create=True)
                    if journal:
                        vals['payroll_journal_id'] = journal.id
        return super().create(vals_list)

    # ------------------------------------------------------------------
    # JOURNEY J2 — ONE parser, two consumers.
    #
    # The branch below used to live inline in `action_load_file`, which meant
    # the only way to find out what keys a file would produce was to load it —
    # to create a batch, write import lines and put a row in front of the
    # matcher. That is why the Excel mapping board could only ever show "the
    # keys of one line of one load": reading a workbook's HEADINGS and loading
    # its DATA were the same act.
    #
    # They are now two callers of one function. `action_load_file` runs it and
    # keeps the rows; `peek_source_columns` runs it and keeps only the keys.
    # The guarantee this buys is the entire point of the on-ramp: **if the
    # board offers you a column, the loader will produce that key for the same
    # file** — not because two pieces of code agree, but because there is one.
    # ------------------------------------------------------------------
    def _parse_source_file(self, file_content, filename, connector=None,
                           single_sheet_fallback=False):
        """Parse a pay file exactly as an import would.

        Returns the loader's own `{'headers': [...], 'rows': [...]}` plus a
        `multisheet` flag saying which branch ran — additive, and ignored by
        every existing caller.

        `single_sheet_fallback` is for the READERS of a file rather than the
        loaders of it. The multi-sheet branch runs whenever the SCHEME has a
        sheet-qualified rule, which says nothing about the workbook in front of
        it: a plain one-sheet file then dies on the merge's primary-key
        requirement, and a board that only wanted to show the column headings
        shows nothing at all. With the flag set, that refusal falls back to the
        ordinary single-sheet parse instead of reaching the user. `False`
        everywhere an import actually loads data — there, a workbook the merge
        cannot key must still fail loudly.
        """
        self.ensure_one()
        connector = connector if connector is not None else self._get_excel_connector()
        use_multisheet = bool(
            filename and
            filename.lower().endswith(('.xlsx', '.xls')) and
            self.formula_config_id.rule_ids.filtered(lambda r: r.source_sheet_name)
        )
        if use_multisheet:
            try:
                headers, rows = self._load_multisheet_data(file_content, connector)
            except UserError:
                if not single_sheet_fallback:
                    raise
                _logger.info(
                    "Multi-sheet parse of %s failed; reading it as a single sheet",
                    filename, exc_info=True)
            else:
                return {'headers': headers, 'rows': rows, 'multisheet': True}
        data = connector.load_file(
            file_content,
            filename,
            header_row=self.file_header_row,
            data_start_row=self.file_data_start_row,
            sheet_name=self.file_sheet_name,
        )
        data['multisheet'] = False
        return data

    def _raw_data_from_row(self, headers, row):
        """Shape one parsed row into the dict an import line stores.

        The second half of the parity guarantee: the keys of THIS dict are the
        keys the resolver looks a component up by, so they are the keys the
        mapping board is entitled to show.
        """
        if isinstance(row, dict):
            return dict(row)
        raw_data = {}
        for col_idx, header in enumerate(headers):
            if col_idx < len(row):
                raw_data[header] = row[col_idx]
                col_letter = ColumnManager.index_to_letter(col_idx)
                if col_letter not in raw_data:
                    raw_data[col_letter] = row[col_idx]
        return raw_data

    @api.model
    def peek_source_columns(self, config, file_content, filename):
        """Read a pay file's COLUMN HEADINGS. Never its data.

        Creates nothing: the probe is an in-memory `new()` record carrying the
        same field defaults a real batch would be created with, so the parse it
        runs is the parse `action_load_file` runs — no batch row, no import
        line, no employee touched, no pay value written anywhere.

        Returns `[{key, sheet, header, letter, sample, preferred}]` in the
        loader's own key order. `sample` is the FIRST row's value for that
        column, stringified and clipped — one value, so the board can say
        "e.g. 12,500,000" beside a heading and the reader knows they have the
        right column. `preferred` marks the one spelling of a column that the
        board puts a card on; the other spellings (a bare column letter, the
        un-prefixed twin of a sheet-qualified key) stay in the list because the
        loader really does produce them, and stay reachable through the search
        box's "use this as a spreadsheet column".
        """
        Batch = self.env['hr.payroll.import.batch']
        vals = {'import_filename': filename or ''}
        if config:
            vals['formula_config_id'] = config.id
        # `new()` does not run default_get; take the defaults explicitly so the
        # probe reads the file with the same header/data rows a created batch
        # would (parity is worth four lines).
        for fname, value in Batch.default_get(
                ['file_header_row', 'file_data_start_row', 'file_sheet_name']).items():
            if value:
                vals[fname] = value
        probe = Batch.new(vals)
        data = probe._parse_source_file(file_content, filename,
                                        single_sheet_fallback=True)
        headers = list(data.get('headers') or [])
        rows = data.get('rows') or []
        if rows:
            raw = probe._raw_data_from_row(headers, rows[0])
        elif data.get('multisheet'):
            # the multisheet merge already returns the full key shape
            raw = {h: None for h in headers}
        else:
            raw = probe._raw_data_from_row(headers, [None] * len(headers))

        header_set = set(headers)
        letters = {ColumnManager.index_to_letter(i) for i in range(len(headers))}
        multisheet = bool(data.get('multisheet'))
        cols, best = [], {}
        for key in raw.keys():
            k = str(key)
            if not k.strip():
                continue
            sheet, rest = '', k
            if '|' in k:
                sheet, rest = k.split('|', 1)
            sheet, rest = sheet.strip(), rest.strip()
            if rest in header_set and rest not in letters:
                header, letter = rest, ''
            elif rest in letters or re.fullmatch(r'[A-Z]{1,3}', rest or ''):
                header, letter = '', rest
            else:
                header, letter = rest, ''
            if header and letter == '':
                try:
                    letter = ColumnManager.index_to_letter(headers.index(header))
                except ValueError:
                    letter = ''
            cols.append({
                'key': k, 'sheet': sheet, 'header': header, 'letter': letter,
                'sample': self._sample_text(raw.get(key)),
                'preferred': False,
            })
            # ONE card per real column: the sheet-qualified spelling when the
            # scheme is multisheet (that is the candidate the resolver tries
            # first), the bare heading otherwise. A card per alias would put
            # "Employee Code", "SEVL|Employee Code", "A" and "SEVL|A" on the
            # board four times and teach the reader to stop reading it.
            if header and (bool(sheet) == multisheet):
                best.setdefault(header, len(cols) - 1)
        for idx in best.values():
            cols[idx]['preferred'] = True
        return cols

    @api.model
    def _sample_text(self, value, limit=42):
        """One cell, as a person would read it. Never a repr, never a float tail."""
        if value is None or value is False:
            return ''
        if isinstance(value, bool):
            return ''
        if isinstance(value, float) and float(value).is_integer():
            value = int(value)
        if isinstance(value, (datetime, date)):
            text = value.strftime('%Y-%m-%d')
        elif isinstance(value, (int, Decimal)):
            text = '{:,}'.format(value)
        else:
            text = str(value)
        text = ' '.join(text.split())
        return (text[:limit - 1] + '…') if len(text) > limit else text

    @api.model
    def action_open_guided_import(self, config=None, connector=None, source_type=None):
        """THE door into loading pay data — one flow, however you arrived.

        JOURNEY J2. There were five ways into "import" and four of them dropped
        the user on a bare `hr.payroll.import.batch` form: upload, guess which
        of eleven fields matter, press Load, press Match, press Validate,
        press Process. The guided flow (upload → review matches → fix → commit)
        already existed and only ONE door reached it.

        So every door now returns this. The form is still there and still
        works — nothing was deleted, and a database without `pb_import_wizard`
        installed falls back to it — but nobody is sent there by a button any
        more. `config`/`connector` are carried into the flow as defaults, so a
        door that was pre-scoped stays pre-scoped.
        """
        ctx = dict(self.env.context)
        if config:
            ctx['default_formula_config_id'] = config.id
        if connector:
            ctx['default_connector_id'] = connector.id
        if source_type:
            ctx['default_source_type'] = source_type
        guided = self.env.ref('pb_import_wizard.action_pb_import_wizard',
                              raise_if_not_found=False)
        if guided:
            action = guided.sudo().read()[0]
            action['context'] = ctx
            action['target'] = 'current'
            return action
        # No guided flow on this database — the native form, as before.
        return {
            'type': 'ir.actions.act_window',
            'name': _('Load Pay Data'),
            'res_model': 'hr.payroll.import.batch',
            'view_mode': 'form',
            'target': 'current',
            'context': ctx,
        }

    def action_load_file(self):
        """Load data from Excel/CSV file into import lines"""
        self.ensure_one()

        if not self.import_file:
            raise UserError(_("Please upload a file first."))

        if not self.formula_config_id:
            raise UserError(_("Please select a Formula Configuration first."))

        if self.formula_config_id.cycle_type == 'mid_cycle':
            self._check_mid_cycle_overlap()

        # Get connector instance for file parsing
        connector = self._get_excel_connector()

        # Parse file — J2: through the shared parser, which is also what the
        # mapping board's header reader runs.
        try:
            import base64
            file_content = base64.b64decode(self.import_file)
            data = self._parse_source_file(file_content, self.import_filename,
                                           connector=connector)
        except Exception as e:
            raise UserError(_("Failed to parse file: %s") % str(e))

        if not data.get('rows'):
            raise UserError(_("No data found in file."))

        # Clear existing lines
        self.import_line_ids.unlink()

        # Create import lines
        headers = data.get('headers', [])
        rows = data.get('rows', [])

        self._log("Loaded %d rows with headers: %s" % (len(rows), headers))

        line_vals_list = []
        for idx, row in enumerate(rows, start=1):
            # Build raw data JSON — J2: the shared shaper, so the keys the
            # board offered are the keys this line carries.
            raw_data = self._raw_data_from_row(headers, row)

            # Extract key fields for matching
            employee_code, employee_name, employee_email = \
                self._identity_from_file_row(raw_data)

            line_vals_list.append({
                'batch_id': self.id,
                'sequence': idx,
                # Serialize with custom handler to support datetime/date from Excel
                'raw_data_json': json.dumps(raw_data, default=json_serializer),
                'employee_code': employee_code,
                'employee_name': employee_name,
                'employee_email': employee_email,
                'state': 'draft',
            })

        # Bulk create lines
        self.env['hr.payroll.import.line'].create(line_vals_list)

        self.state = 'loaded'
        self._log("Created %d import lines" % len(line_vals_list))

        # Refresh the form to reflect new state and stats
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    # ==================================================================
    # SOURCING S3 — who a row is about.
    #
    # Extracted VERBATIM from the two loaders so the top-up can identify an
    # employee by exactly the same rules the primary load used, rather than
    # growing a second copy that drifts (MF31). The two are deliberately NOT
    # unified: a spreadsheet row is identified with the help of the field
    # mappings, a feed record falls back to its external id, and that difference
    # is real rather than accidental.
    # ==================================================================
    def _merge_topup_rows(self, rows, kind):
        """Fold a SECOND source into a run that already has lines. Never unlinks.

        `rows` is `[(raw_data, code, name, email), …]` already identified by the
        caller with the extractor that matches where the rows came from.

        The primary blob is never touched. That is the point: a top-up cannot
        regress a run that already worked, and the value a binding chooses NOT to
        use survives in its own blob for the `ignored` report.

        An employee present in only ONE source still gets a line, flagged — never
        silently absent, and never a row of zeros pretending to be data.
        Re-running a top-up REPLACES its blob rather than accumulating, so the
        merge is keyed rather than appended and running it twice is running it once.
        """
        self.ensure_one()
        Line = self.env['hr.payroll.import.line']
        existing = self.import_line_ids
        by_code, by_email, by_name = {}, {}, {}
        for line in existing:
            if line.employee_code:
                by_code.setdefault(self._normalize_code(line.employee_code), line)
            if line.employee_email:
                by_email.setdefault((line.employee_email or '').strip().lower(), line)
            if line.employee_name:
                by_name.setdefault(self._normalize_header_key(line.employee_name), line)

        matched, created = 0, 0
        seq = max(existing.mapped('sequence') or [0])
        new_vals = []
        for raw_data, code, name, email in rows:
            line = (by_code.get(self._normalize_code(code or ''))
                    or by_email.get((email or '').strip().lower())
                    or by_name.get(self._normalize_header_key(name or '')))
            blob = json.dumps(raw_data, default=json_serializer)
            if line:
                line.write({'raw_data_topup_json': blob, 'source_origin': 'both'})
                matched += 1
            else:
                seq += 1
                new_vals.append({
                    'batch_id': self.id, 'sequence': seq,
                    # No primary data for this person: they exist in the added
                    # source only, and the blob says so rather than implying zeros.
                    'raw_data_json': json.dumps({}),
                    'raw_data_topup_json': blob,
                    'source_origin': 'topup',
                    'employee_code': code, 'employee_name': name,
                    'employee_email': email, 'state': 'draft',
                })
                created += 1
        if new_vals:
            Line.create(new_vals)
        self._log("Added a second source (%s): %d employees matched an existing row, "
                  "%d were only in the added source." % (kind, matched, created))
        return {'matched': matched, 'created': created, 'kind': kind}

    def action_top_up_from_data_store(self):
        """Also pull this run's values from the connected system.

        `source_type` is NOT changed — it stays the run's base source. This is the
        explicit "also pull from…" step, and it merges rather than replacing.
        """
        self.ensure_one()
        if not self.connector_id:
            raise UserError(_("Choose a connected system for this run first."))
        if not self.import_line_ids:
            raise UserError(_("Load this run's main source before adding a second one."))
        # Same selection the primary data-store loader uses — a top-up must read
        # the feed the same way a primary load of that feed would, or the two
        # sources disagree about what the feed even contains.
        DataStore = self.env['hr.api.data.store']
        store_records = DataStore.search([
            ('connector_id', '=', self.connector_id.id),
            ('state', '=', 'extracted'),
            self._store_data_type_leaf(),
        ], order='employee_external_id, data_type')
        if not store_records:
            raise UserError(_(
                "There is no pulled data on %s to add. Pull data on the "
                "connected system first.") % (self.connector_id.name or ''))
        grouped = {}
        for rec in store_records:
            ext_id = rec.employee_external_id or ('_unknown_%s' % rec.id)
            grouped.setdefault(ext_id, {}).update(rec.get_mappable_data())
        # RD60 — one person, one row here too. The top-up's own comment says it
        # must read the feed exactly as a primary load would, and a primary load
        # now folds the two spellings of an external id together.
        grouped = {primary: {k: v for member in members
                             for k, v in grouped[member].items()}
                   for primary, members in self._store_groups_by_person(grouped)}
        rows = []
        for ext_id, data in grouped.items():
            code, name, email = self._identity_from_store_row(data, ext_id)
            rows.append((data, code, name, email))
        self._merge_topup_rows(rows, 'feed')
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def _identity_from_file_row(self, raw_data):
        """Employee code / name / email as the FILE loader has always read them."""
        employee_code = self._normalize_code(self._extract_field(raw_data, [
            'employee_code', 'employee code', 'emp_code', 'emp code', 'emp. code', 'empcode',
            'employee_id', 'employee id', 'emp_id', 'emp id', 'empid', 'employee no', 'employee number',
            'staff id', 'staff code', 'code', 'id', 'msnv', 'ma nv', 'manv', 'ma so nhan vien'
        ]))
        mapped_employee_code = self._get_employee_identifier_value(raw_data)
        if mapped_employee_code not in (None, ''):
            employee_code = self._normalize_code(mapped_employee_code)

        employee_name = self._extract_field(raw_data, list(EMPLOYEE_NAME_HEADER_CANDIDATES))
        mapped_employee_name = self._get_mapped_value_for_field(raw_data, 'hr.employee', 'name')
        if mapped_employee_name not in (None, ''):
            employee_name = mapped_employee_name

        employee_email = self._extract_field(raw_data, ['email', 'work_email', 'emp_email', 'employee_email'])
        mapped_employee_email = (
            self._get_mapped_value_for_field(raw_data, 'hr.employee', 'work_email')
            or self._get_mapped_value_for_field(raw_data, 'hr.employee', 'private_email')
        )
        if mapped_employee_email not in (None, ''):
            employee_email = mapped_employee_email
        return employee_code, employee_name, employee_email

    def _store_data_type_leaf(self):
        """Which staged data types an import reads — every feed, not two of them.

        Both loaders (the primary one and the top-up) used the literal
        `['salary', 'employee']`, which was the whole of what a connector could
        deliver back when the only feeds were an employee list and a salary
        form. It is not remotely that now.

        On ABM the attendance summary carries worked and expected hours, the
        overtime feed carries the six OT bands and the leave feed carries days
        taken — **ten of the twenty-five confirmed mappings on that scheme**,
        every one landing on a data type this filter excluded. They were
        pulled, staged, transformed, counted on the feed cards, and then left
        out of the import without a word.

        Widening adds COLUMNS to a person's row, not rows to the batch: the
        loaders group by `employee_external_id`, which every feed carries.

        One method rather than two literals because the top-up path's own
        comment already says it must read the feed exactly as a primary load
        would — a promise two copies of a list cannot keep.
        """
        return ('data_type', '!=', False)

    def _store_groups_by_person(self, merged_by_ext):
        """Fold ``{ext_id: data}`` so that ONE PERSON IS ONE ROW.

        RD60 — the store keys a row by `employee_external_id`, and a connected
        system does not necessarily spell that the same way in every feed. Zoho
        does not: the employee form answers with `EmployeeID` (`11094`) and the
        salary form with `Employee_ID.ID` (`811648000007178001`), so the same
        152 people were staged under 304 external ids. Grouping by that id alone
        produced 304 import lines — an employee row and a salary row for every
        person, neither one complete, each looking like somebody who is missing
        half their data.

        The employee CODE is what the two spellings agree on, and it is already
        how every other loader identifies a person, so it is the fold key here.
        A row that carries no code at all keeps its own external id: two people
        we cannot name must never be merged into one on the strength of both
        being anonymous.

        Returns ``[(primary_ext_id, [ext_id, …]), …]`` in first-seen order.
        """
        order, members = [], {}
        for ext_id, data in merged_by_ext.items():
            code = self._normalize_code(self._extract_field(
                data, list(EXTERNAL_CODE_HEADER_CANDIDATES)) or '')
            key = code or ('\x00ext:%s' % ext_id)
            if key not in members:
                members[key] = []
                order.append(key)
            members[key].append(ext_id)
        return [(members[k][0], members[k]) for k in order]

    def _identity_from_store_row(self, raw_data, ext_id=None):
        """Employee code / name / email as the DATA STORE loader has always read them."""
        employee_code = self._normalize_code(
            self._extract_field(raw_data, list(EXTERNAL_CODE_HEADER_CANDIDATES)) or ext_id)
        employee_name = self._extract_field(raw_data, list(EXTERNAL_NAME_HEADER_CANDIDATES))
        employee_email = self._extract_field(raw_data, [
            'email', 'work_email', 'emp_email', 'employee_email',
            'Email', 'EmailID',
        ])
        return employee_code, employee_name, employee_email

    def action_load_from_data_store(self):
        """Load data from API Data Store into import lines.

        This bridges the API Data Store with the existing payroll pipeline.
        It reads from extracted_data + computed_data (merged) and creates
        import lines, then marks the data store records as consumed.
        """
        self.ensure_one()

        if self.source_type != 'api_data_store':
            raise UserError(_("Source type must be 'API Data Store' to use this action."))

        if not self.connector_id:
            raise UserError(_("Please select a Connector first."))

        if not self.formula_config_id:
            raise UserError(_("Please select a Formula Configuration first."))

        DataStore = self.env['hr.api.data.store']

        # Find extracted (not yet consumed) salary records for this connector
        domain = [
            ('connector_id', '=', self.connector_id.id),
            ('state', '=', 'extracted'),
            self._store_data_type_leaf(),
        ]

        # Filter by period if specified
        if self.date_from and self.date_to:
            domain += [
                '|',
                ('period_from', '=', False),
                ('period_from', '>=', self.date_from),
                '|',
                ('period_to', '=', False),
                ('period_to', '<=', self.date_to),
            ]

        store_records = DataStore.search(domain, order='employee_external_id, data_type')

        if not store_records:
            raise UserError(_(
                "No extracted data found in the API Data Store for connector '%s'. "
                "Please pull data first using the 'Pull Data' button on the connector."
            ) % self.connector_id.name)

        # Group records by employee
        employee_data = {}
        for rec in store_records:
            ext_id = rec.employee_external_id or f"_unknown_{rec.id}"
            if ext_id not in employee_data:
                employee_data[ext_id] = {
                    'store_records': DataStore,
                    'merged_data': {},
                }
            employee_data[ext_id]['store_records'] |= rec
            # Merge mappable data (extracted + computed)
            employee_data[ext_id]['merged_data'].update(rec.get_mappable_data())

        # RD60 — and now fold the spellings of one person together. Re-merged
        # in record order (`sorted('id')`) rather than by updating the two
        # part-rows into each other, so on a key both feeds carry it is the
        # LATER pull that wins — the same "newest statement of a fact" rule the
        # employment-status read uses.
        folded = {}
        for primary, members in self._store_groups_by_person(
                {e: d['merged_data'] for e, d in employee_data.items()}):
            recs = DataStore
            for member in members:
                recs |= employee_data[member]['store_records']
            merged = {}
            for rec in recs.sorted('id'):
                merged.update(rec.get_mappable_data())
            folded[primary] = {'store_records': recs, 'merged_data': merged}
        if len(folded) != len(employee_data):
            self._log("Folded %d staged identities into %d people" % (
                len(employee_data), len(folded)))
        employee_data = folded

        # Clear existing lines
        self.import_line_ids.unlink()

        line_vals_list = []
        for idx, (ext_id, emp_data) in enumerate(employee_data.items(), start=1):
            raw_data = emp_data['merged_data']

            # Extract key fields for matching
            employee_code, employee_name, employee_email = \
                self._identity_from_store_row(raw_data, ext_id)

            line_vals_list.append({
                'batch_id': self.id,
                'sequence': idx,
                'raw_data_json': json.dumps(raw_data, default=json_serializer),
                'employee_code': employee_code,
                'employee_name': employee_name,
                'employee_email': employee_email,
                'state': 'draft',
            })

        # Bulk create lines
        self.env['hr.payroll.import.line'].create(line_vals_list)

        # Mark data store records as consumed
        store_records.action_mark_consumed(self)

        self.state = 'loaded'
        self._log("Loaded %d employees from API Data Store (%s)" % (
            len(line_vals_list), self.connector_id.name
        ))

        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def _load_multisheet_data(self, file_content, connector):
        """Load and merge data across all sheets using primary key matching."""
        workbook_data = connector.load_workbook_multisheet(file_content, include_formulas=False)

        sheet_summaries = []
        for sheet_name in workbook_data['sheet_names']:
            sheet_data = connector.load_sheet_with_detection(sheet_name)
            headers = [h.get('value') for h in sheet_data.get('headers', []) if h.get('value')]
            primary_key = self._find_primary_key_header(headers)
            match_count = self._count_header_matches(headers)
            sheet_summaries.append({
                'sheet_name': sheet_name,
                'headers': headers,
                'headers_meta': sheet_data.get('headers', []),
                'data_rows': sheet_data.get('data_rows', []),
                'column_rows': sheet_data.get('column_rows', []),
                'primary_key': primary_key,
                'match_count': match_count,
                'row_count': sheet_data.get('total_rows', 0),
                'col_count': sheet_data.get('total_columns', 0),
            })

        candidates = [s for s in sheet_summaries if s['primary_key']]
        if not candidates:
            raise UserError(_("No primary key column found in any worksheet."))

        candidates.sort(key=lambda s: (s['match_count'], s['col_count'], s['row_count']), reverse=True)
        main_sheet = candidates[0]
        main_pk = main_sheet['primary_key']

        self._log(
            "Multi-sheet import: main sheet '%s' using primary key '%s' (matched %d headers)"
            % (main_sheet['sheet_name'], main_pk, main_sheet['match_count'])
        )

        merged_rows = {}
        # JOURNEY J2 — a workbook with headings and no rows (exactly what
        # "download a template built from this scheme" hands you) still has a
        # SHAPE, and the mapping board needs it. Shape it by running ONE
        # phantom row through the identical merge below, then drop the row
        # before returning: `rows` stays empty, so `action_load_file` still
        # refuses the file with "No data found" and nothing about loading
        # changes. Only `headers` — which the loader uses for a log line and
        # for dict-rows never — gains the truth it always should have had.
        main_rows = main_sheet['data_rows']
        shape_only = False
        if not main_rows and main_sheet['headers']:
            main_rows = [{h: (_SHAPE_PROBE if h == main_pk else None)
                          for h in main_sheet['headers']}]
            shape_only = True
        for row_index, row in enumerate(main_rows):
            physical_rows = main_sheet['column_rows']
            physical = physical_rows[row_index] if row_index < len(physical_rows) else {}
            pk_value = row.get(main_pk)
            pk_key = self._normalize_code(pk_value)
            if not pk_key:
                continue
            base_row = row.copy()
            for header, value in row.items():
                base_row[f"{main_sheet['sheet_name']}|{header}"] = value
            for header_info in main_sheet.get('headers_meta', []):
                col_letter = header_info.get('column_letter')
                header_value = header_info.get('value')
                if not col_letter or not header_value:
                    continue
                value = physical.get(col_letter, row.get(header_value))
                base_row[f"{main_sheet['sheet_name']}|{col_letter}"] = value
                base_row[col_letter] = value
            merged_rows[pk_key] = base_row

        for sheet in sheet_summaries:
            if sheet['sheet_name'] == main_sheet['sheet_name']:
                continue

            pk_header = sheet['primary_key'] or main_pk
            if not pk_header:
                continue

            aux_map = {}
            for row_index, row in enumerate(sheet['data_rows']):
                pk_value = row.get(pk_header)
                pk_key = self._normalize_code(pk_value)
                if not pk_key:
                    continue
                physical_rows = sheet['column_rows']
                physical = physical_rows[row_index] if row_index < len(physical_rows) else {}
                aux_map[pk_key] = (row, physical)

            for pk_key, base_row in merged_rows.items():
                matched = aux_map.get(pk_key)
                if matched:
                    aux_row, physical = matched
                    for header in sheet['headers']:
                        if header == pk_header:
                            continue
                        value = aux_row.get(header)
                        base_row[f"{sheet['sheet_name']}|{header}"] = value
                        if header not in base_row:
                            base_row[header] = value
                    for header_info in sheet.get('headers_meta', []):
                        col_letter = header_info.get('column_letter')
                        header_value = header_info.get('value')
                        if not col_letter or not header_value or header_value == pk_header:
                            continue
                        value = physical.get(col_letter, aux_row.get(header_value))
                        base_row[f"{sheet['sheet_name']}|{col_letter}"] = value
                else:
                    for header in sheet['headers']:
                        if header == pk_header:
                            continue
                        base_row.setdefault(f"{sheet['sheet_name']}|{header}", None)
                        base_row.setdefault(header, None)
                    for header_info in sheet.get('headers_meta', []):
                        col_letter = header_info.get('column_letter')
                        header_value = header_info.get('value')
                        if not col_letter or not header_value or header_value == pk_header:
                            continue
                        base_row.setdefault(f"{sheet['sheet_name']}|{col_letter}", None)

        header_set = set()
        for row in merged_rows.values():
            header_set.update(row.keys())
        headers = sorted(header_set)

        return headers, ([] if shape_only else list(merged_rows.values()))

    def action_match_employees(self):
        """Match import lines to existing employees"""
        self.ensure_one()

        if self.state not in ['loaded', 'matched']:
            raise UserError(_("Please load data first."))

        matched_count = 0
        new_count = 0

        for line in self.import_line_ids:
            employee = self._find_employee(line)

            if employee:
                line.employee_id = employee.id
                line.is_new_employee = False
                line.state = 'matched'
                matched_count += 1
            else:
                line.is_new_employee = True
                line.state = 'unmatched'
                new_count += 1

        self.state = 'matched'
        self._log("Matched %d employees, %d new employees to create" % (matched_count, new_count))

        # Refresh the form to reflect new state and stats
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def action_view_error_lines(self):
        """Open import lines filtered to errors for this batch."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Error Lines'),
            'res_model': 'hr.payroll.import.line',
            'view_mode': 'list,form',
            'domain': [('batch_id', '=', self.id), ('state', '=', 'error')],
            'context': {'default_batch_id': self.id},
        }

    def action_view_proration_lines(self):
        self.ensure_one()
        action = self.env.ref('pb_hr_payroll_formula.action_payroll_proration_line').read()[0]
        action['domain'] = [('import_batch_id', '=', self.id)]
        action['context'] = {'default_import_batch_id': self.id}
        return action

    def action_view_retro_adjustments(self):
        self.ensure_one()
        action = self.env.ref('pb_hr_payroll_formula.action_payroll_retro_adjustment').read()[0]
        action['domain'] = [('applied_in_batch_id', '=', self.id)]
        action['context'] = {'default_applied_in_batch_id': self.id}
        return action

    def _match_ok(self, employee, source_ref):
        """Refuse a candidate that the SAME source system says is someone else.

        Every rung below the source key reads a mappable field, and on ABM they
        all read the ID card number — which two employees can share. Within one
        run that is enough to hand row `3:0729` the employee created moments
        earlier for row `3:0442`, and pay two people as one.

        So a candidate carrying a source reference from this same connection
        that is not this row's is rejected outright. A candidate with no
        reference (imported before this existed, or created by hand) is still
        accepted — that is how those records acquire one.
        """
        if not (employee and source_ref) or 'pb_source_ref' not in employee._fields:
            return True
        held = employee.pb_source_ref
        if not held or held == source_ref:
            return True
        if held.split(':', 1)[0] == source_ref.split(':', 1)[0]:
            _logger.info(
                "Rejecting employee %s for %s: the same connection already "
                "knows that record as %s.", employee.id, source_ref, held)
            return False
        return True

    def _pick(self, employees, source_ref):
        """The first candidate this source system does not contradict."""
        for employee in employees:
            if self._match_ok(employee, source_ref):
                return employee
        return False

    def _stamp_source_ref(self, employee, line):
        """Record who this person is in the source system, if not already."""
        if not (employee and line) or 'pb_source_ref' not in employee._fields:
            return
        source_ref = self._source_ref(line.employee_code)
        if source_ref and employee.pb_source_ref != source_ref:
            if employee.pb_source_ref:
                # Already claimed by a different row of the same system. Do not
                # overwrite: that would move the key onto whoever was imported
                # last and leave the first person unfindable.
                _logger.warning(
                    "Employee %s already carries source reference %s; row %s "
                    "claims %s. Leaving the existing one.",
                    employee.id, employee.pb_source_ref, line.id, source_ref)
                return
            employee.pb_source_ref = source_ref

    def _source_ref(self, code):
        """`<connection id>:<their code>` — this person, in that system.

        Empty for an import that has no connected system (a plain spreadsheet),
        where there is no source to be authoritative about.
        """
        code = self._normalize_code(code) if code else False
        if not (code and self.connector_id):
            return False
        return '%s:%s' % (self.connector_id.id, code)

    def _find_employee(self, line):
        """
        Find employee by code first, then by email.
        Returns employee record or False.
        """
        Employee = self.env['hr.employee']
        raw_data = line.get_raw_data() if line else {}
        employee_name = line.employee_name or self._extract_field(raw_data, list(EMPLOYEE_NAME_HEADER_CANDIDATES))
        mapped_employee_name = self._get_mapped_value_for_field(raw_data, 'hr.employee', 'name')
        if mapped_employee_name not in (None, ''):
            employee_name = mapped_employee_name

        employee_email = line.employee_email or self._extract_field(raw_data, ['email', 'work_email', 'emp_email', 'employee_email'])
        mapped_employee_email = (
            self._get_mapped_value_for_field(raw_data, 'hr.employee', 'work_email')
            or self._get_mapped_value_for_field(raw_data, 'hr.employee', 'private_email')
        )
        if mapped_employee_email not in (None, ''):
            employee_email = mapped_employee_email

        employee_code = line.employee_code or self._extract_field(raw_data, list(EMPLOYEE_CODE_HEADER_CANDIDATES))
        mapped_employee_code = self._get_employee_identifier_value(raw_data)
        if mapped_employee_code not in (None, ''):
            employee_code = mapped_employee_code
        employee_code = self._normalize_code(employee_code) if employee_code else False
        # THE SOURCE SYSTEM'S OWN CODE, kept beside the mapped one.
        #
        # `employee_code` above prefers whatever a declared mapping points at,
        # and on ABM that mapping points at the ID CARD number — so employees
        # were created and searched under a 12-digit CCCD while the feed's own
        # stable key (Zoho's EmployeeID, `11708`) was never used for either.
        # Both are tried, so a person is found by whichever key they were
        # stored under, this month or last.
        source_code = self._normalize_code(line.employee_code) \
            if line and line.employee_code else False
        codes = [c for c in dict.fromkeys([employee_code, source_code]) if c]
        id_no = self._extract_field(raw_data, [
            'id_no', 'id no', 'idno', 'id_number', 'id number', 'identification_id', 'identity'
        ])
        id_no = self._normalize_code(id_no) if id_no else False
        phone = self._extract_field(raw_data, [
            'work_phone', 'work phone', 'phone', 'phone_number', 'phone number',
            'mobile', 'mobile_phone', 'mobile phone', 'cell', 'cellphone', 'contact', 'contact_number'
        ])
        phone = self._normalize_phone(phone)

        base_domain = []
        if self.company_id:
            base_domain.append(('company_id', '=', self.company_id.id))

        # THE SOURCE SYSTEM'S KEY, BEFORE ANYTHING ELSE.
        #
        # Every rung below reads a field a user can point a mapping at, and on
        # ABM they all point at the ID card number — which two employees can
        # share and which says nothing about who Zoho thinks this row is. This
        # one cannot be mapped and cannot be overwritten by an update, so it is
        # asked first and it is what makes a second run recognise the same
        # person instead of creating another.
        source_ref = self._source_ref(line.employee_code if line else False)
        if source_ref and 'pb_source_ref' in Employee._fields:
            employee = Employee.search(
                [('pb_source_ref', '=', source_ref)] + base_domain, limit=1)
            if employee:
                return employee

        # A declared identity mapping names the destination as well as the
        # value. Match that field first. An unrelated person's government ID
        # can equal this employee's code (including stale IDs after a master
        # correction); an OR across every identity field must not override an
        # exact match on the configured employee-ID destination.
        if self.match_by_code:
            for field_name, value in self._mapped_employee_identifier_values(raw_data):
                employee = self._pick(Employee.search(
                    [(field_name, '=', self._normalize_code(value))] + base_domain,
                    limit=5), source_ref)
                if employee:
                    return employee

        # Try matching by employee code first
        if self.match_by_code and codes:
            code_domain = [
                '|',
                '|',
                ('identification_id', 'in', codes),
                ('barcode', 'in', codes),
                ('employee_id', 'in', codes),
            ]
            employee = self._pick(
                Employee.search(code_domain + base_domain, limit=5), source_ref)
            if employee:
                return employee

        if id_no:
            employee = self._pick(Employee.search(
                [('identification_id', '=', id_no)] + base_domain, limit=5),
                source_ref)
            if employee:
                return employee

        # Try matching by email
        if self.match_by_email and employee_email:
            employee = self._pick(Employee.search([
                ('work_email', '=ilike', employee_email)
            ] + base_domain, limit=5), source_ref)
            if employee:
                return employee

            # Also check private email
            employee = self._pick(Employee.search([
                ('private_email', '=ilike', employee_email)
            ] + base_domain, limit=5), source_ref)
            if employee:
                return employee

        if phone:
            phone_domain = []
            if 'work_phone' in Employee._fields:
                phone_domain.append(('work_phone', 'ilike', phone))
            if 'mobile_phone' in Employee._fields:
                phone_domain.append(('mobile_phone', 'ilike', phone))
            if 'phone' in Employee._fields:
                phone_domain.append(('phone', 'ilike', phone))
            if phone_domain:
                # Prefix form, FLAT. The previous version nested each new OR
                # inside a list (`['|', domain, clause]`), which is not a
                # domain: with the three phone fields this build actually has,
                # element 1 came out as a list and the ORM died on it with
                # "'tuple' object has no attribute 'lower'".
                #
                # It only fires when code, id and email have all missed — i.e.
                # exactly when an employee is about to be created — so the
                # first real import of a workforce hit it on line one and
                # every line after. `['|'] * (n - 1) + leaves` is the canonical
                # n-ary OR and stays flat however many phone fields exist.
                domain = ['|'] * (len(phone_domain) - 1) + phone_domain
                employee = self._pick(
                    Employee.search(domain + base_domain, limit=5), source_ref)
                if employee:
                    return employee

        if employee_name:
            candidates = Employee.search(
                [('name', '=ilike', employee_name)] + base_domain, limit=2)
            if len(candidates) == 1:
                # A NAME IS NOT AN IDENTIFIER.
                #
                # This rung used to match on name alone, and on a real
                # workforce that merges people: ABM's June import collapsed
                # three different employees (codes 0258, 11368 and 0016, three
                # different email addresses) into one record because all three
                # are called NGA NGUYEN — and then paid them as one person.
                # Seven more pairs went the same way.
                #
                # The rung still earns its place for the case it was written
                # for: an employee already in the system with no code at all,
                # meeting a source that has one, where matching by name is how
                # the code gets attached. So it now fires only when the
                # candidate has NO code of its own. A candidate carrying a
                # DIFFERENT code is a different person, whatever they are
                # called, and the correct answer is to create the new one.
                candidate = candidates[0]
                held = {self._normalize_code(value) for value in (
                    candidate.barcode,
                    candidate.employee_id if 'employee_id' in candidate._fields else False,
                    candidate.identification_id,
                ) if value}
                if not self._match_ok(candidate, source_ref):
                    return False
                if not held:
                    return candidate
                if codes and held & set(codes):
                    return candidate
                _logger.info(
                    "Not matching %s to %s by name: that record already holds "
                    "code(s) %s and this row carries %s.",
                    employee_name, candidate.id, sorted(held), codes or '(none)')

        return False

    def action_validate(self):
        """Validate import lines before processing"""
        self.ensure_one()

        if self.state not in ['matched', 'validated']:
            raise UserError(_("Please match employees first."))

        if self.formula_config_id.cycle_type == 'mid_cycle':
            self._check_mid_cycle_overlap()

        errors = []

        for line in self.import_line_ids:
            line_errors = line.validate_line()
            if line_errors:
                errors.extend(line_errors)
                line.state = 'error'
            else:
                if line.state != 'error':
                    line.state = 'validated'

        if errors:
            self._log("Validation errors:\n" + "\n".join(errors))

        self.state = 'validated'

        # Refresh the form to show updated states
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def action_process(self):
        """Process all validated lines - create employees, contracts, and payslips"""
        self.ensure_one()

        if self.state not in ['validated', 'matched']:
            raise UserError(_("Please validate data first."))

        if self.formula_config_id.cycle_type == 'mid_cycle':
            self._check_mid_cycle_overlap()

        self.state = 'processing'

        if self.formula_config_id.use_proration:
            self.env['hr.payroll.proration.line'].search([
                ('import_batch_id', '=', self.id)
            ]).unlink()
        if self.formula_config_id.use_auto_retro:
            self.env['hr.payroll.retro.adjustment'].search([
                ('applied_in_batch_id', '=', self.id)
            ]).unlink()
        self = self.with_context(retro_adjustment_cache={})

        created_employees = self.env['hr.employee']
        created_contracts = self.env['hr.contract']
        created_payslips = self.env['hr.payslip']
        # RECORDS R1 — read once: the whole batch is one mode, and a flag read
        # per line inside the loop would invite a mid-run change of meaning.
        one_time = bool(self.one_time)

        try:
            for line in self.import_line_ids.filtered(lambda l: l.state in ['validated', 'matched', 'unmatched']):
                # ONE BAD ROW IS ONE BAD ROW. The `except` below has always
                # caught a row's failure and carried on — but a failure that
                # reached POSTGRES (a missing required column, a constraint)
                # aborts the transaction itself, so every statement after it
                # fails too, whatever it was. The catch then dutifully recorded
                # 26 more "current transaction is aborted" rows and hid the one
                # real cause. A savepoint per row is what makes the catch mean
                # what it has always said it meant.
                undo = (created_employees, created_contracts, created_payslips)
                try:
                    with self.env.cr.savepoint():
                        # Step 1: Ensure employee exists.
                        #
                        # The lookup is UNCONDITIONAL on having no `employee_id`.
                        # It used to be gated on `line.is_new_employee`, which is
                        # only set by `action_match_employees` — so a line that
                        # reached processing without that step having run was
                        # neither matched nor created, and failed with "No employee
                        # found and auto-create is disabled" while auto-create was
                        # in fact on. Looking again costs one indexed search and is
                        # the only thing standing between a re-run and a second
                        # copy of every employee.
                        employee = line.employee_id
                        if not employee:
                            employee = self._find_employee(line)
                            if employee:
                                line.employee_id = employee.id
                                line.is_new_employee = False
                            elif one_time:
                                # RECORDS R1 — one-time means NOTHING is saved,
                                # newcomers included (owner ruling). The row is
                                # listed as an exception in the person's own words,
                                # never quietly created.
                                HrPayrollImportBatch._one_time_branch_entered += 1
                                line.state = 'error'
                                # Through the seam, so a white-label tenant
                                # reads its own product name (2026-10-31).
                                line.error_message = self.env._(ONE_TIME_NO_EMPLOYEE)
                                continue
                            elif self.auto_create_employees:
                                employee = self._create_employee(line)
                                created_employees |= employee
                                line.employee_id = employee.id
                                line.is_new_employee = False

                        if not employee:
                            line.state = 'error'
                            line.error_message = "No employee found and auto-create is disabled"
                            continue

                        raw_data = line.get_raw_data()
                        if one_time:
                            # RECORDS R1 — steps 1b/2/3 are the writeback, and a
                            # one-time file skips every one of them: no source
                            # stamp, no employee fields, no bank account, no
                            # contract update, no contract components, and no
                            # record created. Step 4 still reads the FILE for every
                            # component the file feeds (`_declared_source_walk`
                            # returns the line blob before any record rung), so the
                            # payslip is the same as an updating run's; components
                            # the file does not carry fall to the record as it
                            # stands today, which is precisely "use it once".
                            HrPayrollImportBatch._one_time_branch_entered += 1
                            contract = self._get_latest_contract(employee)
                            if not contract:
                                line.state = 'error'
                                line.error_message = ONE_TIME_NO_CONTRACT
                                continue
                        else:
                            # Backfill the source key on an employee who was matched
                            # rather than created — including everyone who predates
                            # this field — so the NEXT run finds them by it directly
                            # instead of falling back down the mappable rungs.
                            self._stamp_source_ref(employee, line)
                            self._update_employee_from_raw_data(employee, raw_data, line=line)

                            # Step 1b: Bank destinations (COLROLES P3). Deliberately its own
                            # try/except: an unparseable bank cell is a detail of one row, and
                            # failing the whole line over it would throw away the payslip too.
                            try:
                                self._sync_employee_bank_account(employee, raw_data, line=line)
                            except Exception as bank_error:      # noqa: BLE001 — see above
                                _logger.exception(
                                    "Bank sync failed for line %s (employee %s): %s",
                                    line.id, employee.id, bank_error)

                            # Step 2: Ensure contract exists
                            contract = self._get_latest_contract(employee)
                            if not contract and self.auto_create_contracts:
                                contract = self._create_contract(employee, line)
                                created_contracts |= contract
                            else:
                                self._update_contract_from_raw_data(
                                    contract, raw_data, line=line)

                            # Step 3: Sync contract components from import data
                            contract = self._sync_contract_components(line, contract)

                        # Step 4: Create payslip with formula-based lines
                        if self.create_payslips:
                            payslip = self._create_payslip(employee, contract, line)
                            if payslip:
                                created_payslips |= payslip
                                line.payslip_id = payslip.id
                                if self.formula_config_id.use_auto_retro:
                                    self._link_retro_adjustments(payslip)

                        line.state = 'processed'

                except Exception as e:
                    # The savepoint rolled this row back, so anything it had
                    # added is gone from the database — but not from these
                    # recordsets, and not from the cache.
                    created_employees, created_contracts, created_payslips = undo
                    self.env.invalidate_all()
                    line.state = 'error'
                    line.error_message = str(e)
                    _logger.exception("Error processing line %s: %s", line.id, str(e))

            # Store created records
            self.created_employee_ids = [(6, 0, created_employees.ids)]
            self.created_contract_ids = [(6, 0, created_contracts.ids)]
            self.created_payslip_ids = [(6, 0, created_payslips.ids)]

            # Create or link a payslip run to group created payslips
            if self.create_payslips and created_payslips:
                if not self.payslip_run_id:
                    run_vals = {
                        'name': "%s - Payslips" % self.name,
                        'date_start': self.date_from,
                        'date_end': self.date_to,
                    }
                    # RUNSRC B2 — the run inherits what the load was told, so
                    # the number a payroll officer sees on the run is the one
                    # the payslips were actually computed against.
                    if self.pb_std_work_days and self.pb_std_work_days > 0:
                        run_vals['pb_std_work_days'] = self.pb_std_work_days
                    Run = self.env['hr.payslip.run']
                    # The accounting extension defaults both models by searching
                    # journals. Use the same company-checked ID on both creates.
                    if 'journal_id' in Run._fields:
                        run_vals['journal_id'] = self._get_payroll_journal().id
                    run = Run.create(run_vals)
                    self.payslip_run_id = run.id
                else:
                    run = self.payslip_run_id
                    if (self.pb_std_work_days and self.pb_std_work_days > 0
                            and not run.pb_std_work_days):
                        run.pb_std_work_days = self.pb_std_work_days
                # Link slips to run
                created_payslips.write({'payslip_run_id': run.id})

                if self.formula_config_id.cycle_type == 'mid_cycle':
                    self._create_mid_cycle_carryovers(created_payslips, payslip_run=run)

            self.state = 'done'
            self._log("Processing complete. Created: %d employees, %d contracts, %d payslips%s" % (
                len(created_employees), len(created_contracts), len(created_payslips),
                " — one-time — no record was updated" if one_time else ""
            ))

        except Exception as e:
            self.state = 'error'
            self._log("Processing error: %s" % str(e))
            raise UserError(_("Processing failed: %s") % str(e))

        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def _create_employee(self, line):
        """Create a new employee from import line data"""
        raw_data = line.get_raw_data()
        mappings = self._get_model_mappings('hr.employee')
        mapped_fields = set(mappings.mapped('target_field_id.name'))

        # A DECLARED MAPPING SAYS WHERE TO LOOK, NOT "REFUSE IF ABSENT".
        #
        # These three blocks read `if <field> in mapped_fields: use the mapped
        # value` with NO fallback, so a mapping that exists but resolves to
        # nothing on this row was treated as an instruction to give up. That is
        # exactly what happens when a feed meets mappings authored against a
        # spreadsheet: ABM's scheme declares `hr.employee.name`, `work_email`
        # and `employee_id` against Excel column headers that a Zoho payload
        # does not contain, so all 152 lines failed with "Cannot create
        # employee: Name is required" — while the line itself was carrying
        # "THANH HUYNH" and "thanh.huynh@abmauri.vn" the whole time.
        #
        # The identifier is the one that matters most: an employee created
        # without `identification_id` cannot be found by `_find_employee` next
        # month, so the next run creates a SECOND copy of that person. A
        # mapping that happens not to resolve must never be able to cause that.
        #
        # Precedence is unchanged where the mapping DOES resolve: it still wins.
        mapped_name = self._get_mapped_value_for_field(raw_data, 'hr.employee', 'name')
        name = mapped_name or line.employee_name or self._extract_field(
            raw_data,
            ['name', 'full_name', 'employee_name']
        )

        if not name:
            raise ValidationError(_("Cannot create employee: Name is required"))

        mapped_email = (
            self._get_mapped_value_for_field(raw_data, 'hr.employee', 'work_email')
            or self._get_mapped_value_for_field(raw_data, 'hr.employee', 'private_email')
        )
        work_email = mapped_email or line.employee_email
        vals = {
            'name': name,
            'work_email': work_email,
            'company_id': self.company_id.id,
        }

        mapped_identifier = self._get_employee_identifier_value(raw_data)
        employee_code = mapped_identifier or line.employee_code
        if employee_code:
            employee_code = self._normalize_code(employee_code)
            vals['identification_id'] = employee_code
            if 'employee_id' in self.env['hr.employee']._fields:
                vals['employee_id'] = employee_code

        # THE SOURCE SYSTEM'S KEY, ALWAYS, wherever the mapped one came from.
        #
        # A declared mapping decides what goes in `employee_id` — on ABM that
        # is the ID card number — and if the feed's own stable key is not also
        # written down, NOTHING on this record can find the person again next
        # month. Two people who share an ID card field that is blank, or a
        # name, then merge. `barcode` is the stored field `_find_employee`
        # already searches, so the source key goes there and the round trip
        # closes: created under Zoho's `11708`, found next month under
        # Zoho's `11708`.
        source_code = self._normalize_code(line.employee_code) \
            if line.employee_code else False
        if source_code and not vals.get('barcode'):
            vals['barcode'] = source_code
        source_ref = self._source_ref(line.employee_code)
        if source_ref and 'pb_source_ref' in self.env['hr.employee']._fields:
            vals['pb_source_ref'] = source_ref

        if 'private_email' in mapped_fields and mapped_email:
            vals['private_email'] = mapped_email

        self._drop_taken_barcode(vals)
        # The scheme identifies employment country; nationality does not.
        if self.formula_config_id.country_code:
            vals['payroll_country'] = self.formula_config_id.country_code
        employee = self.env['hr.employee'].create(vals)
        self._update_employee_from_raw_data(employee, raw_data, line=line)
        self._log("Created employee: %s [%s]" % (employee.name, employee.identification_id))
        self._pb_person_scheme_for_new(employee)

        return employee

    # ------------------------------------------------------------------
    # PSCHEME P2b D — the person a file creates is paid by the file's scheme
    # ------------------------------------------------------------------
    def _pb_person_scheme_for_new(self, employee):
        """A person this file creates gets the file's pay scheme as their OWN,
        from the first day of the file's period (`source='import'`), through
        the scheme map's one writer. A soft probe: this module never depends
        on the scheme map (dependency rail). A file of a mid-month advance
        gives them the end-of-month scheme it is paired with (when there is
        exactly one) plus that advance; a final settlement file gives nothing.
        Never fails the row: the person is still created, and the log says
        why there is no pay scheme."""
        self.ensure_one()
        config = self.formula_config_id
        if not config or 'pb.scheme.board' not in self.env \
                or 'pb.person.scheme' not in self.env:
            return 0
        Config = self.env['hr.formula.config'].sudo()
        main, advance = config.sudo(), Config
        if config.cycle_type == 'mid_cycle':
            pairs = self.env['hr.payroll.cycle.component.mapping'].sudo().search([
                ('mid_cycle_config_id', '=', config.id), ('active', '=', True)]) \
                if 'hr.payroll.cycle.component.mapping' in self.env else []
            ends = {p.end_cycle_config_id for p in pairs if p.end_cycle_config_id
                    and p.end_cycle_config_id.state == 'active'}
            if len(ends) != 1:
                return 0
            main, advance = list(ends)[0].sudo(), config.sudo()
        elif config.cycle_type not in ('regular', 'end_cycle'):
            return 0
        day = self.date_from or fields.Date.context_today(self)
        from .schememap_approval import SCHEMEMAP_WRITE
        board = self.env['pb.scheme.board'].sudo().with_context(**{SCHEMEMAP_WRITE: True})
        try:
            with self.env.cr.savepoint():
                return board._person_set_write(employee.sudo(), main, advance or False,
                                               day, source='import')
        except Exception as error:      # noqa: BLE001 — the person still stands
            _logger.info("Pay data file %s: no own pay scheme for %s: %s",
                         self.id, employee.id, error)
            self._log("No pay scheme of their own for %s: %s" % (employee.name, error))
            return 0

    def pb_own_scheme_elsewhere(self, limit=50):
        """`{'count', 'names', 'line'}` — the people of this file (matched, not
        created by it) who have a pay scheme of their OWN other than the
        file's. They are not changed (owner ruling R1: the scheme belongs to
        the person); the review says so, quiet at zero. Soft probe."""
        self.ensure_one()
        out = {'count': 0, 'names': [], 'line': ''}
        config = self.formula_config_id
        if not config or 'pb.scheme.board' not in self.env:
            return out
        people = self.import_line_ids.mapped('employee_id') - self.created_employee_ids
        if not people:
            return out
        day = self.date_from or fields.Date.context_today(self)
        board = self.env['pb.scheme.board'].sudo()
        names = []
        for employee in people.sudo():
            main, advance = board._person_scheme_now(employee, day)
            if not main and not advance:
                continue
            if config in (main | advance):
                continue
            names.append(employee.name or '')
        names.sort(key=lambda n: n.lower())
        out['count'] = len(names)
        out['names'] = names[:int(limit or 50)]
        if names:
            out['line'] = _("%(n)s people in this file have another pay scheme of "
                            "their own: %(names)s. They are not changed.",
                            n=len(names), names=', '.join(names[:int(limit or 50)])) \
                if len(names) > 1 else \
                _("1 person in this file has another pay scheme of their own: %s. "
                  "They are not changed.", names[0])
        return out

    def _create_contract(self, employee, line):
        """Create a new contract for employee"""
        raw_data = line.get_raw_data()

        # Get basic salary from raw data
        basic_salary = self._extract_number(raw_data, ['basic', 'basic_salary', 'wage', 'salary', 'base_salary'])
        joining_date = self._parse_date_value(self._extract_field(
            raw_data,
            ['joining_date', 'joining date', 'date_of_joining', 'join_date', 'join date']
        ))

        # Find structure from formula config
        structure = self.formula_config_id.structure_id

        # WHEN THE PERSON STARTED, not when payroll happened to be run.
        #
        # This read `self.date_from or joining_date`, and `date_from` is always
        # set on a period import — so `joining_date` could never be reached and
        # EVERY employee created by a June import got a contract starting
        # 1 June, including someone who joined in 2019. Seniority, severance
        # and any proration that asks "did this contract cover the whole
        # period" were all being told the same wrong thing, quietly, about the
        # entire workforce at once.
        #
        # A joining date AFTER the period being run is the one case where the
        # feed's own date cannot be used: the contract has to cover the payslip
        # it is being created for, and a contract that does not overlap its own
        # period would not be found by `_get_latest_contract` next month either
        # — so the next run would create a SECOND contract for the same person.
        # That employee keeps the period start and the fact is logged.
        period_start = self.date_from or date.today().replace(day=1)
        period_end = self.date_to
        date_start = joining_date or period_start
        if period_end and date_start > period_end:
            _logger.info(
                "Contract for %s: joining date %s is after the period being "
                "run (%s–%s), so the contract starts at the period instead.",
                employee.name, date_start, period_start, period_end)
            date_start = period_start
        name_suffix = fields.Date.to_string(date_start) if date_start else _("Contract")
        vals = {
            'name': _("%s - %s") % (employee.name, name_suffix),
            'employee_id': employee.id,
            'company_id': self.company_id.id,
            'wage': basic_salary or 0,
            'state': 'open',
            'date_start': date_start,
        }

        if structure:
            vals['struct_id'] = structure.id

        if date_start:
            future_contracts = employee.contract_ids.filtered(
                lambda c: c.date_start and c.date_start > date_start
            ).sorted(key=lambda c: c.date_start)
            if future_contracts:
                vals['date_end'] = future_contracts[0].date_start - timedelta(days=1)

        contract = self.env['hr.contract'].create(vals)
        self._update_contract_from_raw_data(contract, raw_data, line=line)
        self._log("Created contract for %s: wage=%s" % (employee.name, basic_salary))

        return contract

    def _parse_date_value(self, value):
        """Parse a date from Excel or string values."""
        if not value:
            return None
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        # A SPREADSHEET DATE IS OFTEN A NUMBER. Excel stores one as days since
        # its own epoch, and a cell formatted as a date arrives here as a float
        # whenever the sheet was written by a tool that did not keep the
        # formatting. Refusing it silently cost the joining date of everybody
        # in the file. The window is deliberately narrow — 1970..2170 — so an
        # ordinary quantity in a date column is still refused rather than read
        # as the year 1900.
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            serial = int(value)
            if 25569 <= serial <= 98000:
                return date(1899, 12, 30) + timedelta(days=serial)
            return None
        if isinstance(value, str):
            text = value.strip()
            if not text:
                return None
            # Month NAMES were missing entirely, so "01 Nov 2023" — what the
            # India file carries, and what any export from a reporting tool
            # tends to produce — parsed as nothing at all and was dropped.
            for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y",
                        "%m-%d-%Y", "%Y/%m/%d", "%d.%m.%Y", "%Y%m%d",
                        "%d %b %Y", "%d-%b-%Y", "%d/%b/%Y",
                        "%d %B %Y", "%d-%B-%Y",
                        "%b %d, %Y", "%B %d, %Y", "%b %d %Y", "%B %d %Y"):
                try:
                    return datetime.strptime(text, fmt).date()
                except ValueError:
                    continue
            for parser in (getattr(fields.Date, 'to_date', None), getattr(fields.Date, 'from_string', None)):
                if parser:
                    try:
                        return parser(text)
                    except Exception:
                        continue
        return None

    def _get_mapped_value_for_field(self, raw_data, model_name, field_name):
        mapping = self.env['hr.payslip.import.mapping'].sudo().search([
            ('salary_structure_id', '=', self.formula_config_id.id),
            ('destination_type', '=', 'field'),
            ('target_model_id.model', '=', model_name),
            ('target_field_id.name', '=', field_name),
        ], limit=1)
        if not mapping or not mapping.component_id:
            return None
        value, has_value = self._get_rule_raw_value(
            raw_data,
            mapping.component_id,
            allow_column_letter=False,
        )
        return value if has_value else None

    def _get_employee_identifier_value(self, raw_data):
        values = self._mapped_employee_identifier_values(raw_data)
        return values[0][1] if values else None

    def _mapped_employee_identifier_values(self, raw_data):
        values = []
        for field_name in ('employee_id', 'identification_id', 'barcode'):
            value = self._get_mapped_value_for_field(raw_data, 'hr.employee', field_name)
            if value not in (None, ''):
                values.append((field_name, value))
        return values

    def _m2o_required_defaults(self, target, vals):
        """The required links a record made from ONE column still needs.

        Only what can be inferred honestly from the batch: the company, and
        the company's own address wherever an address is demanded. A required
        field of any other shape is left to the model's own default — guessing
        a value for it is how a spreadsheet column ends up somewhere nobody
        asked for it, and a create that then fails is refused politely by the
        caller rather than taking the transaction with it.
        """
        company = self.company_id or self.env.company
        defaults = {}
        for name, field in target._fields.items():
            if name in vals or not field.store or not field.required:
                continue
            if field.type != 'many2one' or field.default is not None:
                continue
            if field.comodel_name == 'res.company':
                defaults[name] = company.id
            elif field.comodel_name == 'res.partner' and company.partner_id:
                defaults[name] = company.partner_id.id
        return defaults

    def _coerce_mapped_value(self, record, field, value):
        if value in (None, ''):
            return None

        # SC-5 — CALLERS HAND THIS TWO DIFFERENT THINGS AND ONE OF THEM LIES.
        #
        # `_sync_employee_contract_mirror_fields` passes `record._fields[name]`
        # (the real Python field); `_get_mapping_updates` passes
        # `mapping.target_field_id`, an `ir.model.fields` ROW. Most branches
        # survive that because `ttype`/`relation` mirror `type`/`comodel_name` —
        # but `ir.model.fields.selection` is a Char that is empty for every
        # field declared in Python, so the selection branch computed an EMPTY
        # allow-list and refused every value it was ever given. That is why all
        # 164 abm contracts held a blank employment status while the mapping
        # board showed the wire as healthy: the destination was never even
        # asked what it accepts. Resolve to the Python field once, here, so
        # neither caller has to know.
        if getattr(field, '_name', None) == 'ir.model.fields':
            resolved = record._fields.get(field.name) if record is not None else None
            if resolved is not None:
                field = resolved

        field_type = getattr(field, 'ttype', None) or getattr(field, 'type', None)
        if field_type == 'many2one':
            name_value = str(value).strip()
            if not name_value:
                return None
            relation = getattr(field, 'relation', None) or getattr(field, 'comodel_name', None)
            if not relation:
                return None
            target = self.env[relation]
            # MAPFIX B1 — the studio can now wire a column onto ANY many2one, not
            # just the four this path was written for, and `name` is not universal
            # (res.partner.bank has none; `display_name` is its account number).
            # Searching a field that does not exist raises, and CREATING one would
            # be worse: a record with a column of a spreadsheet in a field nobody
            # asked about. So: resolve by whatever the comodel calls its name, and
            # when there is nothing to resolve BY, refuse loudly and store nothing.
            # MAPFIX D5 — the predicate is `m2o_resolution_key`, and the studio's
            # card calls the SAME function, so the promise on screen and the
            # behaviour here cannot drift apart.
            key = m2o_resolution_key(target)
            if not key:
                _logger.warning(
                    "Mapped field %s.%s points at %s, which has no name field to "
                    "match %r against — the column was not stored.",
                    record._name, field.name, relation, name_value)
                return None
            existing = target.search([(key, '=ilike', name_value)], limit=1)
            if not existing:
                if not m2o_creates_missing(target):
                    _logger.warning(
                        "No %s matches %r for %s.%s, and %s records are not created "
                        "from an import — the column was not stored.",
                        relation, name_value, record._name, field.name, relation)
                    return None
                vals = {'name': name_value}
                if 'company_id' in target._fields and self.company_id:
                    vals['company_id'] = self.company_id.id
                # A NAME IS NOT ALWAYS ENOUGH TO EXIST. `hr.work.location`
                # requires a work address and declares no default for it, and
                # Odoo 19 enforces that in the database — so "Bangalore" in a
                # Location column did not fail politely, it raised a DB error.
                # A DB error is not a per-row problem: it aborts the whole
                # transaction, so every row after it dies too, with a message
                # about transactions that names neither the column nor the
                # file (`rize`, 27 rows, 27 deaths, one real cause).
                vals.update(self._m2o_required_defaults(target, vals))
                try:
                    with self.env.cr.savepoint():
                        existing = target.create(vals)
                except Exception as exc:    # noqa: BLE001
                    # The savepoint has rolled back; the cache has not.
                    self.env.invalidate_all()
                    _logger.warning(
                        "Could not create the %s named %r for %s.%s: %s — the "
                        "column was not stored.",
                        relation, name_value, record._name, field.name, exc)
                    return None
            return existing.id

        if field_type == 'boolean':
            if isinstance(value, bool):
                return value
            text = str(value).strip().lower()
            return text in ('1', 'true', 'yes', 'y', 't')

        if field_type in ('integer', 'float', 'monetary'):
            try:
                number = float(value)
                return int(number) if field_type == 'integer' else number
            except (TypeError, ValueError):
                return None

        if field_type == 'date':
            return self._parse_date_value(value)

        if field_type == 'datetime':
            parsed = self._parse_date_value(value)
            if isinstance(parsed, date) and not isinstance(parsed, datetime):
                return datetime.combine(parsed, datetime.min.time())
            return parsed if isinstance(parsed, datetime) else None

        if field_type == 'selection':
            # IMPORT-GENDER — ASK THE FIELD, DO NOT CALL ITS SELECTION BY HAND.
            #
            # `field.selection` takes three shapes: a list, a method NAME (a
            # str), or a callable that expects a MODEL. This branch used to call
            # it with `record.env`, which only ever worked by luck. On Odoo 19
            # every `hr.employee` field that lives on the version (`sex`,
            # `marital`, …) is a related field, and a related selection is
            # `lambda model: …` — handed an Environment it raised "'Environment'
            # object has no attribute 'env'" and failed the WHOLE row, payslip
            # included, for any file with a Gender or Marital Status value
            # (latent since SC-5 resolved this to the Python field, 2026-08-31).
            # A method-name selection (`hr.version.marital` itself) was a str,
            # so it was walked one character at a time and refused everything.
            # `_description_selection` handles all three shapes; it is what
            # `_mapped_record_value` already uses for the read-back.
            if hasattr(field, '_description_selection'):
                selection = field._description_selection(record.env)
            else:
                selection = field.selection if isinstance(field.selection, (list, tuple)) else []
            allowed = []
            for entry in (selection or []):
                if isinstance(entry, (list, tuple)):
                    if entry:
                        allowed.append(entry[0])
                else:
                    allowed.append(entry)
            if not allowed and selection:
                _logger.warning(
                    "Selection for %s.%s has unexpected format: %s",
                    record._name,
                    field.name,
                    selection,
                )
            text = str(value)
            if text in allowed:
                return text
            # SC-5 — an exact match against the stored VALUES is too strict for a
            # source we do not control. Zoho sends "Active"; the value is 'active'.
            # Falling through to None wrote nothing AND said nothing, which is how
            # 164 contracts kept a blank status while the mapping looked correct.
            # Match the label too, and ignore case and surrounding space on both.
            probe = text.strip().lower()
            if not probe:
                return None
            labels = {}
            for entry in (selection or []):
                if isinstance(entry, (list, tuple)) and len(entry) >= 2:
                    labels[str(entry[1]).strip().lower()] = entry[0]
            for key in allowed:
                if str(key).strip().lower() == probe:
                    return key
            if probe in labels:
                return labels[probe]
            # IMPORT-GENDER — the labels above are in the importing user's
            # language. A pay data file is written in the CLIENT's words, which
            # need not be the same language: a Vietnamese file may say "Nữ"
            # while the person importing it works in English. Accept the label
            # in any language this database has switched on — still an exact
            # (case/space-insensitive) label, never a guess.
            if hasattr(field, '_description_selection') and record is not None:
                current = record.env.lang or 'en_US'
                for code, _name in self.env['res.lang'].get_installed():
                    if code == current:
                        continue
                    try:
                        other = field._description_selection(
                            record.with_context(lang=code).env)
                    except Exception:      # noqa: BLE001 — a label is a nicety
                        continue
                    for entry in other or []:
                        if isinstance(entry, (list, tuple)) and len(entry) >= 2 \
                                and str(entry[1]).strip().lower() == probe:
                            return entry[0]
            return None

        return str(value)

    def _get_model_mappings(self, model_name):
        # COLROLES P3 — `destination_type` is stated rather than implied. A bank row
        # has no target model, so it could not match this domain anyway; saying so
        # explicitly is what makes every consumer of this method (there are five)
        # safe to read without re-deriving that fact. `_coerce_mapped_value`'s
        # many2one path CREATES the record it cannot find, so a bank row reaching it
        # would silently mint a res.partner named after an account number.
        return self.env['hr.payslip.import.mapping'].sudo().search([
            ('salary_structure_id', '=', self.formula_config_id.id),
            ('destination_type', '=', 'field'),
            ('target_model_id.model', '=', model_name),
        ])

    def _get_bank_mappings(self):
        """The config's bank destinations, keyed by `bank_role`.

        Several columns may claim the same role in a badly-built structure; the first
        by id wins and the rest are ignored rather than fought over — there is no
        sensible way to merge two account numbers, and refusing the whole import over
        it would punish the wrong person.
        """
        mappings = self.env['hr.payslip.import.mapping'].sudo().search([
            ('salary_structure_id', '=', self.formula_config_id.id),
            ('destination_type', '=', 'bank_account'),
        ], order='id asc')
        by_role = {}
        for mapping in mappings:
            if mapping.bank_role and mapping.component_id and mapping.bank_role not in by_role:
                by_role[mapping.bank_role] = mapping
        return by_role

    def _get_component_mapping_index(self):
        """`{component_id: mapping}` — every record destination this config declares.

        JOURNEY J10. One search for the whole config, because the alternative is
        one per contract component per line. Lowest id wins where a badly-built
        structure names two: the same tie-break `_get_bank_mappings` uses, for
        the same reason — there is no sensible way to merge two destinations and
        refusing the import over it would punish the wrong person.
        """
        rows = self.env['hr.payslip.import.mapping'].sudo().search(
            [('salary_structure_id', '=', self.formula_config_id.id)],
            order='id asc')
        out = {}
        for mapping in rows:
            if mapping.component_id and mapping.component_id.id not in out:
                out[mapping.component_id.id] = mapping
        return out

    def _contract_component_amounts(self, contract):
        """`{normalised code: amount}` for the contract's advantage lines.

        JOURNEY J10 — lifted out of `_transform_data_to_formula_inputs` so the
        rank-5 rung has one implementation, read by the resolver and by the
        writeback's no-op test. TEXT-typed components are skipped here exactly
        as they always were: letting one in would feed a permanent 0.0 into any
        formula naming it, which is worse than the formula plainly having no
        such input (J8).
        """
        amounts = {}
        if not contract:
            return amounts
        for advantage in contract.advantages_ids:
            template = advantage.advantage_template_id
            if template and 'value_type' in template._fields \
                    and template.value_type == 'text':
                continue
            code = advantage.advantage_template_code or (
                template.code if template else False)
            if not code:
                continue
            normalized_code = self._normalize_header_key(code)
            if normalized_code:
                amounts[normalized_code] = advantage.amount
        return amounts

    def _contract_component_values(self, contract, config=None):
        """Stored amounts and the current scheme's typed text components.

        Text is read from ``text_value``, never the unused amount column. Keep
        the amount-only helper for numeric consumers and exclude text lines
        whose code belongs to an amount component in this scheme.
        """
        values = self._contract_component_amounts(contract)
        config = config or self.formula_config_id
        if not contract or not config:
            return values
        text_codes = {self._normalize_header_key(r.code)
                      for r in config.rule_ids if r.is_text_component and r.code}
        for advantage in contract.advantages_ids:
            template = advantage.advantage_template_id
            if not template or template.value_type != 'text':
                continue
            code = self._normalize_header_key(
                advantage.advantage_template_code or template.code or '')
            value = advantage.text_value
            if code in text_codes and value is not False \
                    and not self._blob_is_empty(value):
                values[code] = value
        return values

    def _get_mappings_by_field(self, model_name, mappings=None):
        mappings = mappings or self._get_model_mappings(model_name)
        return {mapping.target_field_id.name: mapping for mapping in mappings}

    def _get_mirrored_employee_contract_fields(self):
        return {'job_id', 'department_id', 'resource_calendar_id', 'company_id'}

    def _check_mid_cycle_overlap(self):
        if not self.date_from or not self.date_to:
            return
        overlapping = self.search([
            ('id', '!=', self.id),
            ('state', '!=', 'cancelled'),
            ('formula_config_id.cycle_type', '=', 'mid_cycle'),
            ('company_id', '=', self.company_id.id),
            ('date_from', '<=', self.date_to),
            ('date_to', '>=', self.date_from),
        ])
        if overlapping:
            names = ', '.join(overlapping.mapped('name'))
            raise UserError(_(
                "A mid-cycle payroll run already exists for the selected dates: %s. "
                "Please change the date range."
            ) % names)

    def _get_cycle_component_mappings_for_mid(self):
        return self.env['hr.payroll.cycle.component.mapping'].search([
            ('mid_cycle_config_id', '=', self.formula_config_id.id),
            ('active', '=', True),
        ])

    def _get_cycle_component_mappings_for_end(self):
        return self.env['hr.payroll.cycle.component.mapping'].search([
            ('end_cycle_config_id', '=', self.formula_config_id.id),
            ('active', '=', True),
        ])

    def _coerce_numeric_string(self, value):
        cleaned = value.strip().replace(' ', '')
        if not cleaned:
            return None
        is_percent = False
        if cleaned.endswith('%'):
            cleaned = cleaned[:-1]
            is_percent = True
        try:
            if ',' in cleaned and '.' in cleaned:
                if cleaned.rfind(',') > cleaned.rfind('.'):
                    cleaned = cleaned.replace('.', '').replace(',', '.')
                else:
                    cleaned = cleaned.replace(',', '')
            elif ',' in cleaned:
                parts = cleaned.split(',')
                if all(len(p) == 3 for p in parts[1:]):
                    cleaned = ''.join(parts)
                else:
                    cleaned = cleaned.replace(',', '.')
            elif '.' in cleaned:
                parts = cleaned.split('.')
                if len(parts) > 2 and all(len(p) == 3 for p in parts[1:]):
                    cleaned = ''.join(parts)
            number = float(cleaned)
            if is_percent:
                number = number / 100
            return number
        except (ValueError, TypeError):
            return None

    def _normalize_computed_value(self, rule, value):
        if value is None:
            return 0.0
        if isinstance(value, bool):
            return float(value)
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            stripped = value.strip()
            if stripped == '':
                return 0.0
            if self._is_employee_code_rule(rule):
                return 0.0
            numeric_value = self._coerce_numeric_string(stripped)
            if numeric_value is not None:
                return numeric_value
        return 0.0

    def _sync_employee_contract_mirror_fields(self, employee, contract, raw_data,
                                              employee_mappings=None, contract_mappings=None,
                                              line=None):
        if not employee and not contract:
            return set()

        if not employee and contract:
            employee = contract.employee_id

        if not contract and employee:
            contract = employee.contract_id or False

        employee_mappings = employee_mappings or self._get_model_mappings('hr.employee')
        contract_mappings = contract_mappings or self._get_model_mappings('hr.contract')
        employee_map = self._get_mappings_by_field('hr.employee', mappings=employee_mappings)
        contract_map = self._get_mappings_by_field('hr.contract', mappings=contract_mappings)

        handled_fields = set()
        employee_updates = {}
        contract_updates = {}
        for field_name in self._get_mirrored_employee_contract_fields():
            mapping = employee_map.get(field_name) or contract_map.get(field_name)
            if not mapping or not mapping.component_id:
                continue
            value, has_value = self._writeback_raw_value(
                raw_data,
                mapping.component_id,
                mapping=mapping,
                line=line,
                contract=contract,
                employee=employee,
                allow_column_letter=False,
            )
            if not has_value:
                continue
            handled_fields.add(field_name)
            if employee and field_name in employee._fields:
                employee_field = employee._fields[field_name]
                coerced = self._coerce_mapped_value(employee, employee_field, value)
                if coerced is not None:
                    employee_updates[field_name] = coerced
            if contract and field_name in contract._fields:
                contract_field = contract._fields[field_name]
                coerced = self._coerce_mapped_value(contract, contract_field, value)
                if coerced is not None:
                    contract_updates[field_name] = coerced

        if employee_updates and employee:
            employee.write(employee_updates)
        if contract_updates and contract:
            contract.write(contract_updates)

        return handled_fields

    def _create_mid_cycle_carryovers(self, payslips, payslip_run=None):
        mappings = self._get_cycle_component_mappings_for_mid()
        if not mappings:
            _logger.info(
                "Carryover: no mappings found for batch %s (config %s).",
                self.id, self.formula_config_id.display_name
            )
            return
        carryover_model = self.env['hr.payroll.cycle.carryover']
        carryover_model.search([('import_batch_id', '=', self.id)]).unlink()

        payslips = payslips.filtered(lambda p: p.state in ('done', 'paid', 'level1', 'level2'))
        if not payslips:
            _logger.info(
                "Carryover: no completed payslips for batch %s (config %s).",
                self.id, self.formula_config_id.display_name
            )
            return

        vals_list = []
        _logger.info(
            "Carryover: start batch %s config %s mappings=%s payslips=%s period=%s..%s",
            self.id,
            self.formula_config_id.display_name,
            len(mappings),
            len(payslips),
            self.date_from,
            self.date_to,
        )
        for idx, payslip in enumerate(payslips):
            employee = payslip.employee_id
            if not employee:
                continue
            try:
                computed_values = json.loads(payslip.formula_computed_values or '{}')
            except json.JSONDecodeError:
                computed_values = {}
            if idx < 5:
                _logger.info(
                    "Carryover: payslip %s employee %s computed_keys=%s",
                    payslip.id,
                    employee.id,
                    list(computed_values.keys())[:10],
                )

            for mapping in mappings:
                rule = mapping.mid_component_id
                value = computed_values.get(rule.code)
                if value is None and rule.column_letter:
                    value = computed_values.get(rule.column_letter)
                if idx < 5:
                    _logger.info(
                        "Carryover: mapping %s rule %s/%s value=%s",
                        mapping.id,
                        rule.code,
                        rule.column_letter,
                        value,
                    )
                amount = self._normalize_computed_value(rule, value)
                if not amount:
                    if idx < 5:
                        _logger.info(
                            "Carryover: skip rule %s for employee %s amount=%s",
                            rule.code,
                            employee.id,
                            amount,
                        )
                    continue
                vals_list.append({
                    'employee_id': employee.id,
                    'formula_config_id': self.formula_config_id.id,
                    'source_component_id': rule.id,
                    'amount': amount,
                    'date_from': self.date_from,
                    'date_to': self.date_to,
                    'payslip_run_id': payslip_run.id if payslip_run else False,
                    'import_batch_id': self.id,
                    'state': 'posted',
                })

        if vals_list:
            carryover_model.create(vals_list)
        _logger.info(
            "Carryover: created %s rows for batch %s.",
            len(vals_list),
            self.id,
        )

    def action_rebuild_cycle_carryover(self):
        self.ensure_one()
        if self.formula_config_id.cycle_type != 'mid_cycle':
            raise UserError(_("Carryover can only be rebuilt for mid-cycle batches."))
        payslips = self.created_payslip_ids
        payslip_run = self.payslip_run_id
        if not payslips and payslip_run:
            payslips = payslip_run.slip_ids
        if not payslips:
            raise UserError(_("No payslips found for this batch."))
        self._create_mid_cycle_carryovers(payslips, payslip_run=payslip_run)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'message': _('Carryover rebuilt for %s') % self.name,
                'type': 'success',
                'sticky': False,
            }
        }

    def _apply_mid_cycle_carryover(self, input_values, employee):
        if not employee:
            return
        if not self.date_from or not self.date_to:
            return
        mappings = self._get_cycle_component_mappings_for_end()
        if not mappings:
            return

        carryover_model = self.env['hr.payroll.cycle.carryover']
        for mapping in mappings:
            target_rule = mapping.end_component_id
            target_code = target_rule.code or target_rule.column_letter
            if not target_code:
                continue

            carryovers = carryover_model.search([
                ('employee_id', '=', employee.id),
                ('formula_config_id', '=', mapping.mid_cycle_config_id.id),
                ('source_component_id', '=', mapping.mid_component_id.id),
                ('state', '=', 'posted'),
                ('import_batch_id', '!=', False),
                ('import_batch_id.state', '=', 'done'),
                ('date_from', '<=', self.date_to),
                ('date_to', '>=', self.date_from),
            ])
            if not carryovers:
                continue
            total_amount = sum(carryovers.mapped('amount'))
            if total_amount == 0:
                continue
            existing = input_values.get(target_code, 0.0)
            try:
                input_values[target_code] = float(existing) + total_amount
            except (TypeError, ValueError):
                input_values[target_code] = total_amount

    def _get_proration_days(self, employee, start_date, end_date, basis):
        if not start_date or not end_date or start_date > end_date:
            return 0.0
        if basis == 'workdays' and employee:
            try:
                from_dt = datetime.combine(start_date, time.min)
                to_dt = datetime.combine(end_date + timedelta(days=1), time.min)
                data = employee._get_work_days_data(from_dt, to_dt, compute_leaves=True)
                return float(data.get('days') or 0.0)
            except Exception as exc:
                _logger.info("Proration fallback to calendar days: %s", exc)
        return float((end_date - start_date).days + 1)

    def _apply_proration(self, input_values, employee, contract, raw_input_codes=None):
        config = self.formula_config_id
        if not config.use_proration:
            return
        if not self.date_from or not self.date_to:
            return
        rules = config.proration_component_ids
        if not rules:
            return
        code_map = {rule.code: rule for rule in rules if rule.code}
        if not code_map:
            return
        raw_input_codes = raw_input_codes or set()

        change_model = self.env['hr.contract.advantage.change']
        changes = change_model.search([
            ('employee_id', '=', employee.id),
            ('effective_date', '>=', self.date_from),
            ('effective_date', '<=', self.date_to),
            ('advantage_template_code', 'in', list(code_map.keys())),
        ])
        if not changes:
            return

        basis = config.proration_basis or 'calendar'
        period_days = self._get_proration_days(employee, self.date_from, self.date_to, basis)
        if not period_days:
            return

        changes_by_code = {}
        for change in changes:
            changes_by_code.setdefault(change.advantage_template_code, []).append(change)

        vals_list = []
        for code, change_list in changes_by_code.items():
            rule = code_map.get(code)
            if not rule:
                continue
            if rule.code in raw_input_codes:
                if self._normalize_header_key(rule.code) == 'laborcontractsalary':
                    _logger.info(
                        "Proration skip: batch=%s emp=%s rule=%s source=raw_input",
                        self.name,
                        employee.id,
                        rule.code,
                    )
                continue
            if self._normalize_header_key(code) == 'laborcontractsalary':
                _logger.info(
                    "Proration input: batch=%s emp=%s code=%s changes=%s",
                    self.name,
                    employee.id,
                    code,
                    [(c.id, c.effective_date, c.old_amount, c.new_amount) for c in change_list],
                )
            sorted_changes = sorted(
                change_list,
                key=lambda c: c.effective_date or self.date_from
            )
            current_start = self.date_from
            current_amount = sorted_changes[0].old_amount or 0.0
            total_weighted = 0.0
            segments = []
            for change in sorted_changes:
                effective_date = change.effective_date or self.date_from
                if effective_date < self.date_from:
                    current_amount = change.new_amount or 0.0
                    current_start = self.date_from
                    continue
                if effective_date > self.date_to:
                    break
                segment_end = effective_date - timedelta(days=1)
                if current_start <= segment_end:
                    days = self._get_proration_days(employee, current_start, segment_end, basis)
                    total_weighted += current_amount * days
                    segments.append("%s..%s: %s" % (current_start, segment_end, current_amount))
                current_amount = change.new_amount or 0.0
                current_start = effective_date
            if current_start <= self.date_to:
                days = self._get_proration_days(employee, current_start, self.date_to, basis)
                total_weighted += current_amount * days
                segments.append("%s..%s: %s" % (current_start, self.date_to, current_amount))

            prorated = total_weighted / period_days if period_days else 0.0
            if config.proration_rounding is not None:
                prorated = round(prorated, int(config.proration_rounding))

            if self._normalize_header_key(rule.code) == 'laborcontractsalary':
                _logger.info(
                    "Proration apply: batch=%s emp=%s rule=%s before=%s after=%s",
                    self.name,
                    employee.id,
                    rule.code,
                    input_values.get(rule.code),
                    prorated,
                )
            input_values[rule.code] = prorated

            old_days = 0.0
            new_days = 0.0
            if len(sorted_changes) == 1:
                effective_date = sorted_changes[0].effective_date or self.date_from
                if effective_date > self.date_from:
                    old_days = self._get_proration_days(
                        employee, self.date_from, effective_date - timedelta(days=1), basis
                    )
                new_days = period_days - old_days

            vals_list.append({
                'formula_config_id': config.id,
                'import_batch_id': self.id,
                'employee_id': employee.id,
                'contract_id': contract.id if contract else False,
                'component_id': rule.id,
                'advantage_change_id': sorted_changes[-1].id,
                'effective_date': sorted_changes[0].effective_date or self.date_from,
                'date_from': self.date_from,
                'date_to': self.date_to,
                'proration_basis': basis,
                'period_days': period_days,
                'old_days': old_days,
                'new_days': new_days,
                'old_amount': sorted_changes[0].old_amount or 0.0,
                'new_amount': sorted_changes[-1].new_amount or 0.0,
                'prorated_amount': prorated,
                'segment_summary': "\n".join(segments),
                'state': 'posted',
            })

        if vals_list:
            self.env['hr.payroll.proration.line'].create(vals_list)

    def _apply_retro_adjustments(self, input_values, employee, contract):
        config = self.formula_config_id
        if not config.use_auto_retro:
            return
        if not config.retro_component_id or not config.retro_component_id.code:
            return
        if not self.date_from:
            return
        cache = self._context.get('retro_adjustment_cache')
        if cache is None:
            cache = {}
        if employee.id in cache:
            total_delta = cache[employee.id]
        else:
            total_delta = self._prepare_retro_adjustments(employee, contract)
            cache[employee.id] = total_delta
        if not total_delta:
            return
        target_code = config.retro_component_id.code
        input_values[target_code] = input_values.get(target_code, 0.0) + total_delta

    def _prepare_retro_adjustments(self, employee, contract):
        config = self.formula_config_id
        change_model = self.env['hr.contract.advantage.change']
        retro_model = self.env['hr.payroll.retro.adjustment']
        rule_map = {
            rule.code: rule
            for rule in config.rule_ids
            if rule.code
        }
        changes = change_model.search([
            ('employee_id', '=', employee.id),
            ('effective_date', '<', self.date_from),
            ('advantage_template_code', 'in', list(rule_map.keys())),
        ])
        if not changes:
            return 0.0

        payslips = self.env['hr.payslip'].search([
            ('employee_id', '=', employee.id),
            ('state', 'in', ['done', 'paid']),
            ('date_to', '<', self.date_from),
        ], order='date_from')
        if not payslips:
            return 0.0

        basis = config.proration_basis or 'calendar'
        total_delta = 0.0

        for change in changes:
            rule = rule_map.get(change.advantage_template_code)
            if not rule:
                continue
            old_amount = change.old_amount or 0.0
            new_amount = change.new_amount or 0.0
            delta_base = new_amount - old_amount
            if not delta_base:
                continue

            for payslip in payslips:
                if not payslip.date_from or not payslip.date_to:
                    continue
                if payslip.date_to < change.effective_date:
                    continue
                segment_start = max(change.effective_date, payslip.date_from)
                segment_end = payslip.date_to
                if segment_start > segment_end:
                    continue
                period_days = self._get_proration_days(
                    employee, payslip.date_from, payslip.date_to, basis
                )
                segment_days = self._get_proration_days(
                    employee, segment_start, segment_end, basis
                )
                if not period_days or not segment_days:
                    continue
                delta_amount = delta_base * (segment_days / period_days)
                if config.proration_rounding is not None:
                    delta_amount = round(delta_amount, int(config.proration_rounding))
                if not delta_amount:
                    continue

                existing = retro_model.search([
                    ('employee_id', '=', employee.id),
                    ('component_id', '=', rule.id),
                    ('original_payslip_id', '=', payslip.id),
                    ('advantage_change_id', '=', change.id),
                    ('state', '!=', 'cancelled'),
                ], limit=1)
                if existing:
                    continue

                retro_model.create({
                    'formula_config_id': config.id,
                    'applied_in_batch_id': self.id,
                    'employee_id': employee.id,
                    'contract_id': contract.id if contract else False,
                    'component_id': rule.id,
                    'advantage_change_id': change.id,
                    'change_effective_date': change.effective_date,
                    'period_from': payslip.date_from,
                    'period_to': payslip.date_to,
                    'old_amount': old_amount,
                    'new_amount': new_amount,
                    'delta_amount': delta_amount,
                    'original_payslip_id': payslip.id,
                    'state': 'posted',
                })
                total_delta += delta_amount

        return total_delta

    def _link_retro_adjustments(self, payslip):
        retro_lines = self.env['hr.payroll.retro.adjustment'].search([
            ('applied_in_batch_id', '=', self.id),
            ('employee_id', '=', payslip.employee_id.id),
            ('applied_in_payslip_id', '=', False),
        ])
        if retro_lines:
            retro_lines.write({'applied_in_payslip_id': payslip.id})

    # ==================================================================
    # JOURNEY J10 — ONE DEFINITION OF THE DECLARED-SOURCE ORDER.
    #
    # The owner asked for two things and they are the same thing: a card must
    # show the record destination as a source (request b), and the WRITEBACK
    # must obey the same priority as the payslip (request a). Both need an
    # answer to one question — "which of this component's declared sources
    # actually delivered a value, and which one wins" — and before this phase
    # there were two answers to it: the resolver's ranked walk, and three
    # writeback sites each re-reading the PRIMARY BLOB by name candidates.
    #
    # THE ORDERING CONSTRAINT THAT SHAPES ALL OF THIS. The writebacks run at
    # steps 1-3 of `action_process` and the resolver runs inside step 4, so a
    # writeback cannot reuse `input_values` — it does not exist yet. Moving the
    # resolve earlier would change the transaction shape and destroy each
    # step's deliberate try/except isolation. So the ORDER is extracted instead
    # of the RESULT: `_declared_source_walk` below is called by the resolver's
    # bound branch and by every writeback seam, and it is the only place in
    # this file that knows what beats what.
    #
    # RANK, unchanged and now merely NAMED (J-D5 still binds):
    #   feed > rule > excel > employee_field/contract_field/bank_account
    #        > contract_component > (the untouched tail: header ladder, default)
    # ==================================================================

    #: J10 — incremented every time the shared walk runs, whoever calls it.
    #: The instrument for "there is ONE implementation of the order": a test
    #: exercises a writeback, sees this move, and knows the writeback did not
    #: quietly grow a second copy. J9's `_multi_source_walk_entered` is the
    #: neutrality counter and is untouched — it still counts only the ranked
    #: walk over TWO OR MORE declared sources.
    _shared_resolution_entered = 0

    @api.model
    def _sourcing_reset_shared_counter(self):
        HrPayrollImportBatch._shared_resolution_entered = 0

    @api.model
    def _sourcing_shared_counter(self):
        return HrPayrollImportBatch._shared_resolution_entered

    #: RECORDS R1 neutrality instrument. Counts every line on which the
    #: one-time branch of `action_process` was taken. A batch that did not ask
    #: for one-time pay data must leave this at zero — "the new path never
    #: executed" is a stronger claim than "the numbers agreed" (S3/J9 rule).
    _one_time_branch_entered = 0

    @api.model
    def _records_reset_one_time_counter(self):
        HrPayrollImportBatch._one_time_branch_entered = 0

    @api.model
    def _records_one_time_counter(self):
        return HrPayrollImportBatch._one_time_branch_entered

    @api.model
    def _record_dest_spec(self, mapping):
        """Which rank-4 spelling this mapping row is, and what its key is.

        §2.3 — `destination_type` and the target model decide, and nothing else.
        The KEY is the technical name because that is what the `(kind, key)`
        fold compares; the human LABEL rides beside it for the sentence a
        reader sees. Returns `None` for a row that names nothing.
        """
        if not mapping:
            return None
        if mapping.destination_type == 'bank_account':
            if not mapping.bank_role:
                return None
            labels = dict(self.env['hr.payslip.import.mapping']
                          ._fields['bank_role'].selection)
            return {'kind': 'bank_account', 'key': mapping.bank_role,
                    'label': labels.get(mapping.bank_role) or mapping.bank_role}
        field = mapping.target_field_id
        model = mapping.target_model_id.model or ''
        if not field or not field.name:
            return None
        kind = ('contract_field' if model == 'hr.contract'
                else 'employee_field' if model == 'hr.employee' else None)
        if not kind:
            return None
        return {'kind': kind, 'key': field.name,
                'label': field.field_description or field.name}

    def _declared_source_plan(self, rule, mapping=None):
        """Every source this component declares, in rank order, record included.

        `rule.declared_sources()` is the storage-side definition (the ranked
        `source_ids` plus the trailing contract component); this splices the
        mapped record destination into rank 4, which is where the resolver's
        tail has always read it. The contract component stays last because
        `_SOURCE_RANK` says so, not because it happens to be appended.
        """
        plan = list(rule.declared_sources())
        spec = self._record_dest_spec(mapping) if mapping else None
        # SC-3 — the scheme's configured order; a record destination whose
        # lane is disabled is not spliced in at all.
        rank = rule._config_kind_rank()
        if spec and spec['kind'] not in rank:
            spec = None
        if spec:
            entry = dict(spec)
            # Insert before the first entry that ranks below it — i.e. before
            # the contract component, and after every binding kind.
            pos = len(plan)
            for i, other in enumerate(plan):
                if other['kind'] not in rank \
                        or rank.index(other['kind']) > rank.index(entry['kind']):
                    pos = i
                    break
            plan.insert(pos, entry)
        return plan

    def _mapped_record_value(self, mapping, contract=None, employee=None):
        """The value the mapped employee/contract field currently holds.

        Lifted verbatim out of `_transform_data_to_formula_inputs`'s
        `get_mapped_input_value` closure so the resolver and the writebacks read
        the record through ONE function. `None` means "nothing there"; `0` and
        `False` are values (MJ15) and are returned as such.
        """
        if not mapping or mapping.destination_type != 'field':
            return None
        model_name = mapping.target_model_id.model
        record = (employee if model_name == 'hr.employee'
                  else contract if model_name == 'hr.contract' else None)
        if not record:
            return None
        field = mapping.target_field_id
        if not field or field.name not in record._fields:
            return None
        value = getattr(record, field.name, None)
        if value in (None, ''):
            return None
        field_type = getattr(field, 'ttype', None) or getattr(field, 'type', None)
        if field_type == 'many2one':
            return value.display_name
        if field_type == 'selection':
            # `field` is an `ir.model.fields` ROW, and on that model `selection`
            # is a Char holding the definition as text ("[('a','A'), …]") — not
            # a list of pairs and not callable. `dict(<str>)` walks the string
            # one character at a time and dies with "dictionary update sequence
            # element #0 has length 1; 2 is required", which is what every one
            # of ABM's 152 lines failed with the moment a selection field
            # (employment status, residency status) was read back off a record.
            #
            # The labels live on the real field, so ask the model for them.
            model_field = record._fields.get(field.name)
            selection = []
            if model_field is not None:
                try:
                    selection = model_field._description_selection(record.env)
                except Exception:          # noqa: BLE001 — a label is a nicety
                    selection = []
            return dict(selection or []).get(value, value)
        if field_type == 'boolean':
            return bool(value)
        if field_type in ('integer', 'float', 'monetary'):
            return float(value)
        if field_type == 'date':
            return fields.Date.to_string(value)
        if field_type == 'datetime':
            return fields.Datetime.to_string(value)
        return value

    def _bank_record_value(self, mapping, employee=None):
        """What the employee's bank account already says for this role.

        There is no field to read back here — a bank destination is three or
        four columns assembling ONE `res.partner.bank` — so the read-back is
        assembled the same way round. It exists for ONE purpose: to answer "is
        this value already on the record" so the writeback can decline to
        rewrite it (§3.2). It is never used to SUPPLY a value the file did not
        carry; see `_sync_employee_bank_account`.
        """
        if not mapping or mapping.destination_type != 'bank_account' or not employee:
            return None
        role = mapping.bank_role
        try:
            accounts = employee.sudo().bank_account_ids \
                if 'bank_account_ids' in employee._fields \
                else employee.sudo().bank_account_id
        except Exception:       # noqa: BLE001 — a read-back must never fail a line
            return None
        account = accounts[:1]
        if not account:
            return None
        if role == 'acc_number':
            return account.acc_number or None
        if role == 'acc_holder_name':
            return account.acc_holder_name or None
        if role == 'bank_name':
            return account.bank_id.name or None
        if role == 'bank_bic':
            return account.bank_id.bic or None
        return None

    def _writeback_blobs(self, raw_data, line=None):
        """The two payloads a run can carry, keyed by ORIGIN.

        The same two `blob_for_kind` hands the resolver (S3), assembled outside
        it because the writebacks run three steps earlier. A run without a
        top-up gets an empty dict for the other side, which is exactly what the
        resolver sees for it.
        """
        topup = {}
        if line is not None:
            try:
                topup = line.get_topup_data() or {}
            except Exception:       # noqa: BLE001
                topup = {}
        primary_origin = 'feed' if self.source_type == 'api_data_store' else 'excel'
        topup_origin = 'excel' if primary_origin == 'feed' else 'feed'
        blobs = {primary_origin: raw_data or {}, topup_origin: topup}
        # SC-3 belt-and-braces: a disabled lane's payload is EMPTY here even if
        # a batch of that kind somehow exists (upstream refuses to create one).
        config = self.formula_config_id
        if config is not None:
            if not getattr(config, 'source_api_enabled', True):
                blobs['feed'] = {}
            if not getattr(config, 'source_excel_enabled', True):
                blobs['excel'] = {}
        return blobs

    @api.model
    def _blob_is_empty(self, value):
        """THE emptiness test, unchanged (MJ15, and a J9/J10 non-goal).

        `None` or a whitespace-only string is *nothing arrived*. **`0` and
        `False` are real values** — a connector reporting zero overtime has
        answered the question.
        """
        if value is None:
            return True
        return isinstance(value, str) and value.strip() == ''

    def _declared_source_walk(self, rule, blobs, mapping=None, contract=None,
                              employee=None, component_amounts=None,
                              candidates=(), column_candidates=(),
                              tiers=('blob', 'record', 'component')):
        """Every declared source of `rule` that DELIVERED, in RANK ORDER.

        **This is the single implementation of the declared-source order**, and
        it is called by the resolver's bound branch and by all three writeback
        seams. Two implementations of an order is how the boards started
        disagreeing in the first place, and it is the failure this programme
        exists to remove.

        Each hit is `{'pos', 'kind', 'key', 'value', 'tier'}`. `pos` is the
        position in the plan, or `None` for the S3 heuristic hit described
        below. The list is in plan order, so `hits[0]` is the winner and
        `hits[1:]` are the sources whose values were skipped — which is what
        the caller reports through `ignored_side` rather than dropping.

        LAZINESS IS A CONTRACT, not an optimisation. The blob tiers are dict
        lookups and are always walked (the caller needs the skipped ones to
        report them). The record and component tiers are read ONLY if nothing
        above them delivered, so a component whose feed answered never touches
        the employee record at all — case 6 asserts the read did not happen,
        not merely that the value differs.

        THE S3 HEURISTIC IS RETAINED VERBATIM for a component declaring exactly
        ONE binding kind: the other blob is searched by the bound key and then
        by the component's natural candidates. That is J9's neutrality rail and
        it is why a feed-bound component on a single-blob Excel run still finds
        its value where it always did.
        """
        HrPayrollImportBatch._shared_resolution_entered += 1
        plan = self._declared_source_plan(rule, mapping=mapping)
        binding_kinds = [d for d in plan
                         if d['kind'] in ('excel', 'feed', 'rule') and d['key']]
        hits = []
        covered = set()
        # SC-3 — which payload ORIGINS this scheme may read at all. The plan is
        # already lane-filtered (declared_sources drops a disabled lane's
        # rows), but the cross-blob heuristic below reaches into `blobs` by
        # origin and needs the same gate.
        rank = rule._config_kind_rank()
        allowed_origins = {o for o in ('feed', 'excel') if o in rank}

        def eval_blob(pos, spec):
            origin = 'feed' if spec['kind'] == 'rule' else spec['kind']
            if origin not in allowed_origins:
                return
            blob = blobs.get(origin) or {}
            if blob:
                covered.add(id(blob))
                value, key = self._lookup_in_blob(blob, [spec['key']])
                if not self._blob_is_empty(value):
                    hits.append({'pos': pos, 'kind': spec['kind'],
                                 'key': key, 'value': value, 'tier': 'blob'})

        def eval_heuristic():
            # S3's shape and J9's shape, both preserved exactly. With ONE
            # declared kind the other side is searched unconditionally, because
            # S3 reports it as `ignored` even when the binding won. With TWO OR
            # MORE it is searched only when nothing was found, because J9 wrote
            # it that way and a run carries at most two payloads — so with both
            # kinds declared it is unreachable anyway.
            if binding_kinds and (len(binding_kinds) == 1 or not hits):
                for origin, blob in blobs.items():
                    if origin not in allowed_origins:
                        continue
                    if not blob or id(blob) in covered:
                        continue
                    value, key = self._lookup_in_blob(
                        blob, [d['key'] for d in binding_kinds]
                        + list(candidates) + list(column_candidates))
                    if not self._blob_is_empty(value):
                        hits.append({'pos': None, 'kind': origin, 'key': key,
                                     'value': value, 'tier': 'blob'})
                        break

        def eval_record_or_component(pos, spec):
            kind = spec['kind']
            if kind in ('employee_field', 'contract_field'):
                if 'record' not in tiers:
                    return None
                value = self._mapped_record_value(
                    mapping, contract=contract, employee=employee)
                # `False` is how Odoo spells NULL on a Char, a Date and a
                # many2one, and only a BOOLEAN field means it as a value. MJ15
                # says `0` and `False` are real values and that stands for a
                # PAYLOAD, where the sender chose to send them; a NULL column
                # chose nothing. Without this every mapped component would
                # report "the record already holds it" for a field holding
                # nothing, and the tier below would never be reached.
                if value is False and not self._record_dest_is_boolean(mapping):
                    value = None
            elif kind == 'bank_account':
                if 'record' not in tiers:
                    return None
                value = self._bank_record_value(mapping, employee=employee)
            elif kind == 'contract_component':
                if 'component' not in tiers:
                    return None
                code = self._normalize_header_key(rule.code) if rule.code else ''
                stored = (component_amounts if component_amounts is not None
                          else self._contract_component_values(contract))
                value = stored.get(code)
            else:
                return None
            if self._blob_is_empty(value):
                return None
            return {'pos': pos, 'kind': kind, 'key': spec['key'],
                    'value': value,
                    'tier': ('component' if kind == 'contract_component'
                             else 'record')}

        # SC-3 — ONE ordered pass over the plan, in the SCHEME's order (the
        # default reproduces the old blob → record → component phases
        # exactly). Two contracts survive intact:
        #
        #   * REPORTING — every allowed blob rung is evaluated, so the caller
        #     can report losers as `ignored_side` rather than dropping them;
        #   * LAZINESS — a record/component rung is read ONLY while nothing
        #     ranked above it has delivered. In a records-first scheme that
        #     laziness INVERTS its old direction: a record that answers means
        #     the payloads below it are never even looked at, which is
        #     precisely "Payobook records are the source of truth".
        #
        # The cross-blob heuristic is part of the BLOB tier and fires at the
        # end of the plan's blob region — after the last blob rung, before any
        # lower-ranked record rung — never ahead of a record rung that
        # outranks the payloads.
        last_blob_pos = max(
            (pos for pos, spec in enumerate(plan)
             if spec['kind'] in ('excel', 'feed', 'rule') and spec['key']),
            default=-1)
        heuristic_done = False
        for pos, spec in enumerate(plan):
            if spec['kind'] in ('excel', 'feed', 'rule'):
                if 'blob' in tiers and spec['key']:
                    eval_blob(pos, spec)
            else:
                if hits:
                    return hits
                hit = eval_record_or_component(pos, spec)
                if hit:
                    hits.append(hit)
                    return hits
            if pos == last_blob_pos and 'blob' in tiers and not heuristic_done:
                heuristic_done = True
                eval_heuristic()
        if 'blob' in tiers and not heuristic_done:
            eval_heuristic()
        return hits

    @api.model
    def _record_dest_is_boolean(self, mapping):
        """Is the mapped field one where `False` is an answer rather than a NULL?"""
        if not mapping or mapping.destination_type != 'field':
            return False
        field = mapping.target_field_id
        ttype = getattr(field, 'ttype', None) or getattr(field, 'type', None)
        return ttype == 'boolean'

    def _resolve_declared_value(self, rule, blobs, mapping=None, contract=None,
                                employee=None, component_amounts=None,
                                candidates=(), column_candidates=()):
        """The winning value for this component and where it came from.

        The one-line reading of `_declared_source_walk` the writebacks want:
        `(value, spec)`, or `(None, None)` when nothing declared delivered.
        `spec['tier']` is what the caller checks against §3.2's first rail —
        a winner that came OFF the record must never be written back ONTO it.
        """
        hits = self._declared_source_walk(
            rule, blobs, mapping=mapping, contract=contract, employee=employee,
            component_amounts=component_amounts, candidates=candidates,
            column_candidates=column_candidates)
        if not hits:
            return None, None
        win = hits[0]
        return win['value'], win

    def _rd62_wire_raw_value(self, raw_data, rule, line=None):
        """The value THE LINE ON THE MAPPING BOARD points at. Last resort.

        RD62 — THE BOARD DREW A LINE THE WRITEBACK COULD NOT SEE.

        Two consumers read a scheme column, and until now only one of them read
        the operator's own wiring:

          * the PAYSLIP does. `_feed_values_for` applies the wires, their
            transforms and the empty-value guard, and every number on a
            feed-driven payslip comes through them.
          * the RECORD WRITEBACK did not. With nothing declared it looked the
            column up by its OWN spellings — `data_source_field`, name, code —
            and if the connected system happened to spell the key differently,
            it wrote nothing and said nothing.

        On the reference tenant that is exactly what happened to Employee Code:
        the board shows a confirmed wire from `EmployeeID`, the component is
        called "Employee Code", the two do not match as text, and so 152
        employee records kept an ID-card number in the employee-code box. A
        spreadsheet keyed on the payroll number then matched nobody and created
        eleven duplicate people. The owner's question was the right one: *if the
        mapping I draw is of no use, why am I drawing it?*

        SO IT IS A FALLBACK AND NOT A REORDER. It fires only where the writeback
        would otherwise have written NOTHING AT ALL, so no value any database
        holds today can change meaning — a wire cannot displace a declared
        source, a spreadsheet column, or a header that already answered. What it
        can do is fill a box that has been empty since the wire was drawn.

        Routed through `_feed_values_for` rather than a raw key read, because
        that is the one definition of "what did the feed say" in this codebase:
        the transform on the wire runs, and J3's empty-value guard applies, so
        the record is written with the same value the payslip computed from.
        """
        if not rule:
            return None, False
        config = self.formula_config_id
        if not config:
            return None, False
        # SC-3 — a wire is the CONNECTED SYSTEM speaking. This helper reads
        # the feed directly (it exists for components with nothing declared),
        # so the lane gate that normally travels inside `declared_sources()`
        # has to be applied by hand here.
        if not getattr(config, 'source_api_enabled', True):
            return None, False
        try:
            connector = config._resolve_feed_connector()
        except Exception:       # noqa: BLE001
            connector = config.connector_id
        if not connector:
            return None, False
        FieldMapping = self.env['hr.integration.field.mapping']
        # `active_state` — only a CONFIRMED wire may write to somebody's record.
        # A suggestion is Payobook's guess, and a guess that silently edits an
        # employee record is the thing this whole ladder exists to prevent.
        wire = FieldMapping.sudo().search([
            ('connector_id', '=', connector.id),
            ('target_rule_id', '=', rule.id),
            ('active_state', '=', 'active'),
            ('source_field', '!=', False),
        ], limit=1)
        if not wire:
            return None, False
        for blob in self._writeback_blobs(raw_data, line=line).values():
            if not blob:
                continue
            for hit in FieldMapping._feed_values_for(wire, blob):
                # AS DELIVERED, for a wire that states no transformation.
                #
                # `_feed_values_for` exists to feed the PAYSLIP, and on the way
                # past it may coerce to float: `source_data_type` defaults to
                # 'number', so a wire drawn without an explicit type on a
                # component nobody has classified turns `'11094'` into
                # `11094.0`. `_coerce_mapped_value` would then write the string
                # "11094.0" into the employee-code box — a new defect wearing
                # the fix's clothes, and one that would go on failing to match
                # the spreadsheet exactly as before.
                #
                # So a `direct` wire hands back what arrived, which is also what
                # the header path hands back, and the DESTINATION FIELD decides
                # its own type. A wire that really does transform (a rounding, a
                # python expression, a stated default for an empty source) keeps
                # its result — somebody asked for that.
                raw = blob.get(hit['key'])
                if wire.transformation_type in ('direct', False, None, '') \
                        and not self._blob_is_empty(raw):
                    return raw, True
                return hit['value'], True
        return None, False

    def _writeback_raw_value(self, raw_data, rule, mapping=None, line=None,
                             contract=None, employee=None,
                             component_amounts=None, allow_column_letter=False):
        """The value a WRITEBACK should copy onto a record, and whether there is one.

        Drop-in for `_get_rule_raw_value` at the three writeback seams, with the
        same `(value, has_value)` shape, and it answers request (a):

        * A component that declares NOTHING behaves exactly as it did before
          J10 — `_get_rule_raw_value` over the primary blob. That is the
          neutrality rail, and it is why the ~40 mapped-but-unbound components
          on the live databases write back byte-identically (case 15).
        * A component that declares a source reads THE SOURCE THE PAYSLIP WILL
          READ, through the shared walk, top-up blob included. That is the
          defect: three writeback sites could not see the other payload at all.
        * A winner that came off the record or off the contract component is a
          NO-OP (`has_value=False`). The record already holds it; writing it
          back would be a self-assign that dirties `write_date` and pollutes an
          audit trail for no reader's benefit.
        * Nothing declared and nothing delivered is still nothing. This phase
          must not start creating rows that were not created before.
        """
        if not rule:
            return None, False
        declared = [d for d in rule.declared_sources()
                    if d['kind'] in ('excel', 'feed', 'rule') and d['key']]
        if not declared:
            value, has_value = self._get_rule_raw_value(
                raw_data, rule, allow_column_letter=allow_column_letter)
            if has_value:
                return value, has_value
            return self._rd62_wire_raw_value(raw_data, rule, line=line)
        blobs = self._writeback_blobs(raw_data, line=line)
        candidates = self._rule_header_candidates(
            rule, allow_column_letter=allow_column_letter)
        value, spec = self._resolve_declared_value(
            rule, blobs, mapping=mapping, contract=contract, employee=employee,
            component_amounts=component_amounts, candidates=candidates)
        if spec is None or spec['tier'] != 'blob':
            return None, False
        return value, True

    def _get_mapping_updates(self, record, raw_data, mappings=None, line=None,
                             contract=None, employee=None):
        mappings = mappings or self._get_model_mappings(record._name)
        # Belt and braces (COLROLES P3, test 6): callers may pass a recordset they
        # assembled themselves, and a bank row here would look up a field that is not
        # there. One line, and the guarantee holds no matter who calls.
        mappings = mappings.filtered(lambda m: m.destination_type == 'field')
        # JOURNEY J10 — the record the rank-4 tier reads is the record this
        # method is about to write. That is the whole of §3.2's first rail: if
        # the winning source IS this field, the writeback declines, because the
        # record already holds the value and a self-assign only dirties
        # `write_date` and pollutes an audit trail.
        emp = employee if employee is not None else (
            record if record._name == 'hr.employee' else None)
        con = contract if contract is not None else (
            record if record._name == 'hr.contract' else None)
        updates = {}
        for mapping in mappings:
            field = mapping.target_field_id
            if not mapping.component_id:
                continue
            if field.name not in record._fields:
                continue
            value, has_value = self._writeback_raw_value(
                raw_data,
                mapping.component_id,
                mapping=mapping,
                line=line,
                contract=con,
                employee=emp,
                allow_column_letter=False,
            )
            if not has_value:
                continue
            coerced = self._coerce_mapped_value(record, field, value)
            if coerced is None:
                continue
            updates[field.name] = coerced
        return updates

    def _get_latest_contract(self, employee):
        if not employee:
            return False
        contracts = employee.contract_ids
        if self.date_from or self.date_to:
            date_from = self.date_from or date.min
            date_to = self.date_to or date.max
            contracts = contracts.filtered(
                lambda c: (not c.date_start or c.date_start <= date_to)
                and (not c.date_end or c.date_end >= date_from)
            )
        if not contracts and employee.contract_ids:
            # NOTHING OVERLAPS, BUT THIS PERSON ALREADY HAS A CONTRACT.
            #
            # Returning False here sends the caller to `_create_contract`, and
            # doing that once a month is how an employee ends up with twelve
            # contracts. The window filter above is a preference — "use the
            # contract that covers this period" — not a licence to mint another
            # one when none does. So the most recent existing contract is
            # reused and the reason is logged; a genuinely new contract is
            # still created for someone who has none, and the explicit
            # amendment path (`requires_new_contract`) is untouched.
            contracts = employee.contract_ids
            _logger.info(
                "Contract select: no contract of %s covers %s–%s; reusing the "
                "most recent rather than creating another.",
                employee.name, self.date_from, self.date_to)
        contracts = contracts.sorted(key=lambda c: c.date_start or date.min, reverse=True)
        if _logger.isEnabledFor(logging.INFO):
            _logger.info(
                "Contract select: batch=%s emp=%s candidates=%s chosen=%s",
                self.name,
                employee.id,
                [(c.id, c.date_start, c.date_end) for c in contracts],
                contracts[:1].id if contracts else False,
            )
        return contracts[:1] if contracts else False

    # ==================================================================
    # COLROLES P3 — bank destinations
    #
    # Three or four spreadsheet columns ("Số tài khoản", "Ngân hàng", "Chủ tài
    # khoản", a SWIFT code) describe ONE thing: where this person's salary is paid.
    # A field mapping cannot express that — there is no scalar to point at — so a
    # bank mapping names a `bank_role` and this code assembles the parts.
    #
    # Idempotence is structural rather than remembered: the account NUMBER is the
    # key, so a second import of the same file finds the record it created the first
    # time and writes the same values into it. Nothing here ever deletes or replaces
    # an account; the worst case for a re-run is a no-op.
    # ==================================================================
    def _sanitize_acc_number(self, raw, line=None):
        """`bank_account_util.sanitize_acc_number`, plus the line-level warning.

        Damage is reported and then dropped. Guessing at a mangled account number is
        the one mistake in this file that pays somebody else's salary into the wrong
        bank, so a damaged value is worth a loud log and no record at all."""
        acc_number, damaged = sanitize_acc_number(raw)
        if damaged:
            _logger.warning(
                "Bank sync: batch=%s line=%s account number damaged by the "
                "spreadsheet (%r) — enter it as text in the source file. "
                "No bank account was created for this row.",
                self.name, line.id if line else False, raw,
            )
        return acc_number

    def _get_employee_bank_partner(self, employee):
        """The partner a `res.partner.bank` hangs off. On this platform an employee's
        contact is `work_contact_id`, and an employee without one cannot own a bank
        account at all — so one is created, exactly as the native inverse on
        `work_email`/`mobile_phone` does when it is first written."""
        partner = employee.sudo().work_contact_id
        if partner:
            return partner
        partner = self.env['res.partner'].sudo().create({
            'name': employee.name or employee.employee_id or _("Employee"),
            'company_id': (employee.company_id or self.company_id).id,
            'type': 'private',
            'email': employee.work_email or False,
        })
        employee.sudo().work_contact_id = partner.id
        return partner

    def _resolve_bank(self, bank_name, bank_bic):
        """A `res.bank` for the given name/BIC, created if genuinely new.

        Name first (that is what a spreadsheet carries), BIC second, create last.
        `=ilike` rather than `=` because "vietcombank" and "Vietcombank" are one bank
        and a payroll database with both in it is a database nobody trusts."""
        Bank = self.env['res.bank'].sudo()
        if bank_name:
            existing = Bank.search([('name', '=ilike', bank_name)], limit=1)
            if existing:
                if bank_bic and not existing.bic:
                    existing.bic = bank_bic
                return existing
        if bank_bic:
            existing = Bank.search([('bic', '=ilike', bank_bic)], limit=1)
            if existing:
                return existing
        if not bank_name and not bank_bic:
            return self.env['res.bank']
        vals = {'name': bank_name or bank_bic}
        if bank_bic:
            vals['bic'] = bank_bic
        return Bank.create(vals)

    def _link_employee_bank_account(self, employee, bank_account):
        """Attach the account to the employee without ever displacing one.

        Odoo 19 keeps employee bank accounts in a many2many (`bank_account_ids`) with
        a computed primary, where earlier versions had a single `bank_account_id`.
        Both spellings are handled because this addon tree is also read by older
        deployments — and in both cases the rule is the same: ADD, never replace. If
        somebody has already chosen where this person is paid, an import does not get
        to overrule them."""
        employee = employee.sudo()
        if 'bank_account_ids' in employee._fields:
            if bank_account.id not in employee.bank_account_ids.ids:
                employee.bank_account_ids = [(4, bank_account.id)]
            return
        if 'bank_account_id' in employee._fields and not employee.bank_account_id:
            employee.bank_account_id = bank_account.id

    def _sync_employee_bank_account(self, employee, raw_data, line=None):
        """Create or update the employee's bank account from this row's bank columns.

        Returns the `res.partner.bank` touched, or an empty recordset when there was
        nothing to do. A row with a bank NAME but no account number is not a bank
        account — creating one would produce a record that cannot be paid into — so
        it is deliberately a no-op (test 5).
        """
        if not employee:
            return self.env['res.partner.bank']
        bank_mappings = self._get_bank_mappings()
        if not bank_mappings:
            return self.env['res.partner.bank']

        # JOURNEY J10 — each role's column resolves through the declared-source
        # order, so a bank column fed by the top-up payload is finally visible
        # here. §3.2's first rail applies per ROLE: when the winner is the bank
        # account itself, the part is dropped rather than written, because the
        # account already says it. It is deliberately NOT used to SUPPLY a part
        # the run did not carry — a row with a bank name and no account number
        # is still not a bank account, and this method still declines it.
        values = {}
        for role, mapping in bank_mappings.items():
            raw, has_value = self._writeback_raw_value(
                raw_data, mapping.component_id, mapping=mapping, line=line,
                employee=employee, allow_column_letter=False)
            if not has_value:
                continue
            values[role] = raw

        acc_number = self._sanitize_acc_number(values.get('acc_number'), line=line)
        if not acc_number:
            return self.env['res.partner.bank']

        bank_name = sanitize_bank_text(values.get('bank_name'))
        bank_bic = sanitize_bank_text(values.get('bank_bic'))
        holder = sanitize_bank_text(values.get('acc_holder_name'))

        partner = self._get_employee_bank_partner(employee)
        PartnerBank = self.env['res.partner.bank'].sudo()
        # Compare sanitized-to-sanitized: rows written before this code existed may
        # still carry the spaces and dashes a human typed (`acc_numbers_match`).
        existing = PartnerBank.search([('partner_id', '=', partner.id)])
        account = existing.filtered(
            lambda a: acc_numbers_match(a.acc_number, acc_number))[:1]

        bank = self._resolve_bank(bank_name, bank_bic)

        if account:
            updates = {}
            if bank and account.bank_id != bank:
                updates['bank_id'] = bank.id
            if holder and account.acc_holder_name != holder:
                updates['acc_holder_name'] = holder
            if updates:
                account.write(updates)
        else:
            vals = {'acc_number': acc_number, 'partner_id': partner.id}
            if bank:
                vals['bank_id'] = bank.id
            if holder:
                vals['acc_holder_name'] = holder
            if 'company_id' in PartnerBank._fields:
                vals['company_id'] = (employee.company_id or self.company_id).id
            account = PartnerBank.create(vals)

        self._link_employee_bank_account(employee, account)
        return account

    def _update_employee_from_raw_data(self, employee, raw_data, line=None):
        """Update employee fields from raw import data.

        JOURNEY J10 — `line` is now used rather than merely accepted: it is how
        this writeback reaches the TOP-UP payload. Before this phase all three
        writebacks read `raw_data` — the primary blob only — by name candidates,
        so on a run carrying two payloads they could not see the other one at
        all, and a component whose declared source lived there wrote nothing
        onto the record while the payslip read it perfectly. That is the owner's
        request (a), and `_writeback_raw_value` is where it is answered.
        """
        mappings = self._get_model_mappings(employee._name)
        mapped_fields = set(mappings.mapped('target_field_id.name'))
        contract_mappings = self._get_model_mappings('hr.contract')
        mirror_fields = self._get_mirrored_employee_contract_fields()
        mapped_fields |= mirror_fields.intersection(set(contract_mappings.mapped('target_field_id.name')))
        updates = self._get_mapping_updates(
            employee, raw_data, mappings=mappings, line=line, employee=employee)

        emp_code = self._extract_field(raw_data, list(EMPLOYEE_CODE_HEADER_CANDIDATES))
        if not emp_code and line and line.employee_code:
            emp_code = line.employee_code
        emp_code = self._normalize_code(emp_code) if emp_code is not None else emp_code

        id_no = self._extract_field(raw_data, [
            'id_no', 'id no', 'idno', 'id_number', 'id number', 'identification_id', 'identity'
        ])

        if emp_code and 'employee_id' in employee._fields and 'employee_id' not in mapped_fields:
            updates['employee_id'] = emp_code
        if id_no and 'identification_id' not in mapped_fields:
            updates['identification_id'] = id_no
        elif emp_code and not employee.identification_id and 'identification_id' not in mapped_fields:
            updates['identification_id'] = emp_code

        full_name = self._extract_field(raw_data, ['full_name', 'full name', 'employee_name', 'name'])
        if full_name and 'name' not in mapped_fields:
            updates['name'] = full_name

        email = self._extract_field(raw_data, ['email', 'work_email', 'emp_email', 'employee_email'])
        if email and 'work_email' not in mapped_fields:
            updates['work_email'] = email

        phone = self._extract_field(raw_data, [
            'work_phone', 'work phone', 'phone', 'phone_number', 'phone number',
            'mobile', 'mobile_phone', 'mobile phone', 'cell', 'cellphone', 'contact', 'contact_number'
        ])
        if phone:
            if 'work_phone' in employee._fields and not employee.work_phone and 'work_phone' not in mapped_fields:
                updates['work_phone'] = phone
            if 'mobile_phone' in employee._fields and not employee.mobile_phone and 'mobile_phone' not in mapped_fields:
                updates['mobile_phone'] = phone

        division = self._extract_field(raw_data, ['division'])
        if division and 'division' in employee._fields and 'division' not in mapped_fields:
            updates['division'] = division

        position = self._extract_field(raw_data, ['position'])
        if position and 'position_name' in employee._fields and 'position_name' not in mapped_fields:
            updates['position_name'] = position

        job_title = self._extract_field(raw_data, ['job_title', 'job title', 'jobtitle', 'designation'])
        if job_title:
            if 'job_title' in employee._fields and 'job_title' not in mapped_fields:
                updates['job_title'] = job_title
            elif 'job_title_text' in employee._fields and 'job_title_text' not in mapped_fields:
                updates['job_title_text'] = job_title

        joining_date = self._parse_date_value(self._extract_field(
            raw_data,
            ['joining_date', 'joining date', 'date_of_joining', 'join_date', 'join date']
        ))
        if joining_date and 'date_of_joining' in employee._fields and 'date_of_joining' not in mapped_fields:
            updates['date_of_joining'] = joining_date

        department_name = self._extract_field(raw_data, ['department', 'dept', 'department_name'])
        if department_name and 'department_id' not in mapped_fields:
            department = self.env['hr.department'].search([
                ('name', '=ilike', department_name),
                ('company_id', '=', self.company_id.id)
            ], limit=1)
            if department:
                updates['department_id'] = department.id

        job_name = position or job_title
        if job_name and 'job_id' not in mapped_fields:
            job = self.env['hr.job'].search([
                ('name', '=ilike', job_name),
                ('company_id', '=', self.company_id.id)
            ], limit=1)
            if job:
                updates['job_id'] = job.id

        if updates:
            self._drop_taken_barcode(updates, employee)
            employee.write(updates)

    def _drop_taken_barcode(self, vals, employee=None):
        """Never let a mapped value collide on `hr_employee_barcode_uniq`.

        `barcode` carries a UNIQUE constraint, and a declared mapping can point
        it at a column that is not unique at all — ABM's points it at the ID
        CARD number, which two of its employees share. Writing the second one
        raises `UniqueViolation`, and because that aborts the PostgreSQL
        transaction the whole import dies there: on the June run every line
        after the collision failed with "current transaction is aborted",
        turning one duplicated card number into a total loss.

        A barcode somebody else already holds is dropped and said out loud.
        Identity does not depend on it any more — `pb_source_ref` carries that
        — so losing a contested barcode costs nothing, while letting it through
        costs the run.
        """
        barcode = (vals or {}).get('barcode')
        if not barcode:
            return vals
        Employee = self.env['hr.employee']
        domain = [('barcode', '=', barcode)]
        if employee:
            domain.append(('id', '!=', employee.id))
        holder = Employee.sudo().with_context(active_test=False).search(
            domain, limit=1)
        if holder:
            _logger.warning(
                "Barcode %s is already held by employee %s; leaving it off %s "
                "rather than failing the run.", barcode, holder.id,
                employee.id if employee else vals.get('name') or 'a new employee')
            vals.pop('barcode', None)
        return vals

    def _update_contract_from_raw_data(self, contract, raw_data, line=None):
        """Update contract fields from raw import data.

        JOURNEY J10 — `line` is new and optional, and it is the ONLY structural
        change to this writeback: it is how the top-up payload is reached (see
        `_update_employee_from_raw_data`). A caller that does not pass it gets
        exactly today's single-blob behaviour.
        """
        if not contract:
            return
        mappings = self._get_model_mappings(contract._name)
        mapped_fields = set(mappings.mapped('target_field_id.name'))
        updates = self._get_mapping_updates(
            contract, raw_data, mappings=mappings, line=line, contract=contract,
            employee=contract.employee_id or None)
        employee_mappings = self._get_model_mappings('hr.employee')
        handled_mirrors = self._sync_employee_contract_mirror_fields(
            contract.employee_id,
            contract,
            raw_data,
            employee_mappings=employee_mappings,
            contract_mappings=mappings,
            line=line,
        )
        for field_name in handled_mirrors:
            updates.pop(field_name, None)
        joining_date = self._parse_date_value(self._extract_field(
            raw_data,
            ['joining_date', 'joining date', 'date_of_joining', 'join_date', 'join date']
        ))
        if joining_date and contract.date_start != joining_date and 'date_start' not in mapped_fields:
            updates['date_start'] = joining_date
        if updates:
            contract.write(updates)

    def _create_payslip(self, employee, contract, line):
        """
        Create payslip with formula-based lines.
        This directly creates hr.payslip.line records without going through salary rules.
        """
        raw_data = line.get_raw_data()

        # Transform raw data using field mappings
        input_sources = {}
        input_values = self._transform_data_to_formula_inputs(
            raw_data,
            contract=contract,
            employee=employee,
            provenance=input_sources,
            topup_data=line.get_topup_data() if line else None,
        )

        # Create payslip
        payslip_vals = {
            'name': _("%s - %s") % (employee.name, self.date_from.strftime('%B %Y') if self.date_from else 'Payslip'),
            'employee_id': employee.id,
            'company_id': self.company_id.id,
            'contract_id': contract.id if contract else False,
            'date_from': self.date_from,
            'date_to': self.date_to,
            'struct_id': self.formula_config_id.structure_id.id if self.formula_config_id.structure_id else False,
            'state': 'draft',
            # Store formula computation info
            'calculation_method': 'formula',
            'formula_config_id': self.formula_config_id.id,
            'formula_input_values': json.dumps(input_values),
            # SOURCING S1 — written in the same create as its sibling. Two writes
            # would leave a window where a payslip has values and no provenance,
            # which is the state S4 must be able to read as "predates the feature".
            'formula_input_sources': json.dumps(input_sources),
            # Third writer of this blob — see C18.117/C18.122; a counter added
            # to two of the three is a counter that reports zero on the path
            # nobody tested.
            'pb_sourced_inputs': self.env['hr.payslip'].pb_count_sourced(input_sources),
        }
        # WDGAP W2-F (F-1): an Extra run's payslip records which payslip had
        # already taken the advance it was not given (empty on every other run,
        # so the key is only written when there is something to say).
        kept_out = self._pb_advance_kept_out(employee)
        if kept_out:
            payslip_vals['pb_advance_taken_in_id'] = kept_out.id
        Slip = self.env['hr.payslip']
        if 'journal_id' in Slip._fields:
            payslip_vals['journal_id'] = self._get_payroll_journal().id
            # The accounting extension's create override gives a context
            # journal priority over explicit values. Drop any caller override.
            if 'journal_id' in Slip.env.context:
                Slip = Slip.with_context({k: v for k, v in Slip.env.context.items() if k != 'journal_id'})

        payslip = Slip.create(payslip_vals)

        # Compute payslip using formula engine and create lines directly
        self._compute_and_create_payslip_lines(payslip, input_values)

        # Update payslip state if needed
        if self.payslip_state == 'verify':
            payslip.action_payslip_verify()
        elif self.payslip_state == 'done':
            payslip.action_payslip_done()

        self._log("Created payslip for %s: %s" % (employee.name, payslip.name))

        return payslip

    def _get_payroll_journal(self):
        """
        Resolve the journal to use for payslip creation:
        1) Batch journal (if set)
        2) Configuration journal (if set)
        3) First general journal for the company
        4) Create a default general payroll journal if none exist
        """
        self.ensure_one()
        self.check_access('write')
        company = self.company_id
        if not company or company not in self.env.companies:
            raise UserError(_("Select the company for this pay import first."))
        Journal = self.env['account.journal']
        chosen = self.payroll_journal_id or self.formula_config_id.payroll_journal_id
        # Only the ID may cross this boundary. Keep normal record rules for
        # accounting users. Never create a journal with elevated rights.
        can_read = Journal.has_access('read')
        lookup = Journal if can_read else Journal.sudo()
        domain = [('company_id', '=', company.id)]
        if chosen:
            domain.append(('id', '=', chosen.id))
        else:
            domain.append(('type', '=', 'general'))
        journal = lookup.with_context(active_test=not bool(chosen)).search(
            domain, limit=1, order='sequence, id')
        if journal:
            return Journal.browse(journal.ids)
        if not chosen and can_read:
            journal = self._get_or_create_default_payroll_journal()
            if journal:
                self.payroll_journal_id = journal.id
                return journal
        raise UserError(_("Ask your payroll manager to choose a payroll journal for this company."))

    def _get_first_general_journal(self, company, *, for_batch_create=False):
        """Return the first general journal for a company, if any."""
        if not company:
            return None
        Journal = self.env['account.journal'].with_context(active_test=True)
        lookup = Journal
        # Payroll can load a file without access to Accounting. Only resolve
        # the default ID for an enabled company. Keep the normal record rules
        # for journal readers and the interactive company onchange.
        if for_batch_create and not Journal.has_access('read') and company in self.env.companies:
            self.check_access('create')
            lookup = Journal.sudo()
        journal = lookup.search([('type', '=', 'general'), ('company_id', '=', company.id)],
                                limit=1, order='sequence, id')
        return Journal.browse(journal.ids)

    def _get_or_create_default_payroll_journal(self):
        """Create a default general journal for payroll if none exist."""
        self.ensure_one()
        Journal = self.env['account.journal'].with_context(active_test=True)

        existing = Journal.search([('type', '=', 'general'), ('company_id', '=', self.company_id.id)], limit=1)
        if existing:
            return existing

        base_code = 'PAYR'
        code = base_code
        suffix = 1
        while Journal.search([('code', '=', code), ('company_id', '=', self.company_id.id)], limit=1):
            code = f"{base_code}{suffix}"
            suffix += 1

        try:
            journal = Journal.create({
                'name': _('Payroll Journal'),
                'code': code,
                'type': 'general',
                'company_id': self.company_id.id,
            })
        except Exception as e:
            _logger.warning("Failed to create default payroll journal: %s", e)
            return None

        return journal

    def _compute_and_create_payslip_lines(self, payslip, input_values):
        """
        Compute formulas and directly create hr.payslip.line records.
        Does NOT use hr.salary.rule computation.
        """
        config = self.formula_config_id
        rules = config.rule_ids.sorted(key=lambda r: r.sequence)

        employee_code_markers = EMPLOYEE_CODE_MARKERS

        def is_employee_code_rule(rule):
            tokens = [
                (rule.code or '').upper(),
                (rule.name or '').upper(),
                (rule.data_source_field or '').upper(),
            ]
            for token in tokens:
                if not token:
                    continue
                for marker in employee_code_markers:
                    if marker in token:
                        return True
            return False

        def coerce_numeric_string(value):
            cleaned = value.strip().replace(' ', '')
            if not cleaned:
                return None
            is_percent = False
            if cleaned.endswith('%'):
                cleaned = cleaned[:-1]
                is_percent = True
            try:
                if ',' in cleaned and '.' in cleaned:
                    if cleaned.rfind(',') > cleaned.rfind('.'):
                        cleaned = cleaned.replace('.', '').replace(',', '.')
                    else:
                        cleaned = cleaned.replace(',', '')
                elif ',' in cleaned:
                    parts = cleaned.split(',')
                    if all(len(p) == 3 for p in parts[1:]):
                        cleaned = ''.join(parts)
                    else:
                        cleaned = cleaned.replace(',', '.')
                elif '.' in cleaned:
                    parts = cleaned.split('.')
                    if len(parts) > 2 and all(len(p) == 3 for p in parts[1:]):
                        cleaned = ''.join(parts)
                number = float(cleaned)
                if is_percent:
                    number = number / 100
                return number
            except (ValueError, TypeError):
                return None

        def normalize_payslip_amount(rule, value):
            if value is None:
                return 0.0
            if isinstance(value, bool):
                return float(value)
            if isinstance(value, (int, float)):
                return float(value)
            if isinstance(value, str):
                stripped = value.strip()
                if stripped == '':
                    return 0.0
                if is_employee_code_rule(rule):
                    return 0.0
                numeric_value = coerce_numeric_string(stripped)
                if numeric_value is not None:
                    return numeric_value
            return 0.0

        # Evaluate all formulas using dependency order (handles forward references)
        computed_values, computation_log = payslip._evaluate_rules_with_dependencies(
            rules,
            input_values
        )

        # Store computed values in payslip
        payslip.formula_computed_values = json.dumps(computed_values)
        payslip.formula_computation_log = "\n".join(computation_log)
        if 'report_visible_string_payload' in payslip._fields:
            payload = payslip._build_report_visible_string_payload(rules, computed_values)
            payslip.report_visible_string_payload = json.dumps(payload)
        if 'payslip_identifier_payload' in payslip._fields:
            payload = self._build_payslip_identifier_payload(rules, computed_values)
            payslip.payslip_identifier_payload = json.dumps(payload)

        # Create payslip lines directly
        line_vals_list = []
        sequence = 1

        skipped_non_numeric = []
        for rule in rules:
            if not rule.appears_on_payslip:
                continue

            # VALUEKIND P2 — a payslip line carries a Float `total`, so only a
            # NUMBER can be one. This is the SECOND line creator (the other is
            # `hr_payslip_formula._create_payslip_lines_from_formulas`), and it
            # is the one the import and Recompute paths actually run — guarding
            # only the other one left ABM's EMPBANKACCOA on the payslip after a
            # full recompute. Line creation lives in two places for the same
            # reason coercion did (C18.117/122); both need the rail.
            if not value_kind_classifier.wants_number(
                    getattr(rule, 'value_kind', None)):
                skipped_non_numeric.append(rule.code)
                continue

            amount = normalize_payslip_amount(rule, computed_values.get(rule.code, 0))

            if self._normalize_header_key(rule.code) == 'laborcontractsalary':
                _logger.info(
                    "Payslip line: batch=%s slip=%s emp=%s rule=%s input=%s computed=%s amount=%s",
                    self.name,
                    payslip.id,
                    payslip.employee_id.id if payslip.employee_id else False,
                    rule.code,
                    input_values.get(rule.code),
                    computed_values.get(rule.code),
                    amount,
                )

            # Get or create salary rule category
            category = rule.category_id
            if not category:
                # Use a default category based on code pattern
                category = self._get_default_category(rule.code)

            # Find or create salary rule for proper linking
            salary_rule = self._get_or_create_salary_rule(rule)

            line_vals = {
                'slip_id': payslip.id,
                'name': rule.name,
                'code': rule.code,
                'category_id': category.id if category else False,
                'sequence': sequence,
                'quantity': 1,
                'rate': 100,
                'amount': amount,
                'total': amount,
                'salary_rule_id': salary_rule.id if salary_rule else False,
                'report_visible': rule.report_visible or False,
                'component_type': rule.component_type or False,
                # NETROLE — a component folded into a roll-up is carried on the
                # line so the run's totals can skip it without losing the line.
                'component_detail': bool(rule.net_role_detail),
                # VALUEKIND P4 — and its pay role, on BOTH creators (C18.122).
                'pay_role': rule.net_role or False,
            }

            line_vals_list.append(line_vals)
            sequence += 1

        if skipped_non_numeric:
            _logger.info(
                "VALUEKIND: payslip %s — %s component(s) marked 'appears on "
                "payslip' hold a non-numeric value and cannot be a payslip "
                "line: %s", payslip.id, len(skipped_non_numeric),
                ', '.join(sorted(set(skipped_non_numeric))))

        # Bulk create payslip lines
        if line_vals_list:
            self.env['hr.payslip.line'].create(line_vals_list)

    def _build_payslip_identifier_payload(self, rules, computed_values):
        """Build payload for dynamic payslip sections."""
        payload = []
        for rule in rules:
            if not rule.payslip_identifier:
                continue
            identifier = rule.payslip_identifier.identifier
            if not identifier:
                continue
            value = computed_values.get(rule.code)
            if value is None and rule.column_letter:
                value = computed_values.get(rule.column_letter)
            payload.append({
                'identifier': identifier,
                'name': rule.name or '',
                'code': rule.code or '',
                'sequence': rule.sequence,
                'value': self._normalize_payload_value(value),
            })
        return payload

    @staticmethod
    def _normalize_payload_value(value):
        if value is None or isinstance(value, (int, float, str, bool)):
            return value
        return str(value)

    def _get_default_category(self, code):
        """Get default salary rule category based on code pattern"""
        code_upper = code.upper()

        # Map common codes to categories
        category_mapping = {
            'BASIC': 'BASIC',
            'BASE': 'BASIC',
            'GROSS': 'GROSS',
            'NET': 'NET',
            'ALLOWANCE': 'ALW',
            'ALW': 'ALW',
            'HRA': 'ALW',
            'TRANSPORT': 'ALW',
            'DEDUCTION': 'DED',
            'DED': 'DED',
            'TAX': 'DED',
            'PIT': 'DED',
            'SI': 'DED',
            'HI': 'DED',
            'INSURANCE': 'DED',
        }

        for pattern, cat_code in category_mapping.items():
            if pattern in code_upper:
                category = self.env['hr.salary.rule.category'].search([
                    ('code', '=', cat_code)
                ], limit=1)
                if category:
                    return category

        # Fallback: ensure a generic category exists
        category = self.env['hr.salary.rule.category'].search([('code', '=', 'OTH')], limit=1)
        if not category:
            category = self.env['hr.salary.rule.category'].create({
                'name': 'Other',
                'code': 'OTH',
            })
        return category

    def _get_or_create_salary_rule(self, formula_rule):
        """Get existing salary rule or create one for the formula rule"""
        if formula_rule.salary_rule_id:
            return formula_rule.salary_rule_id

        # Try to find existing rule by code
        SalaryRule = self.env['hr.salary.rule']
        existing = SalaryRule.search([
            ('code', '=', formula_rule.code),
            ('company_id', '=', self.company_id.id),
        ], limit=1)

        if existing:
            # Link it
            formula_rule.salary_rule_id = existing.id
            # If missing accounts and config has defaults, fill them once
            updates = {}
            config = self.formula_config_id
            if config.debit_account_id and not existing.account_debit:
                updates['account_debit'] = config.debit_account_id.id
            if config.credit_account_id and not existing.account_credit:
                updates['account_credit'] = config.credit_account_id.id
            if updates:
                existing.write(updates)
            return existing

        # Create a minimal salary rule so salary_rule_id is never null on payslip lines
        config = self.formula_config_id
        category = formula_rule.category_id or self._get_default_category(formula_rule.code)
        rule_vals = {
            'name': formula_rule.name or formula_rule.code,
            'code': formula_rule.code,
            'sequence': formula_rule.sequence or 100,
            'category_id': category.id if category else False,
            'company_id': self.company_id.id,
            'condition_select': 'none',
            'amount_select': 'fix',
            'amount_fix': 0.0,
            'quantity': '1.0',
            'appears_on_payslip': True,
            'active': True,
        }
        if config.debit_account_id:
            rule_vals['account_debit'] = config.debit_account_id.id
        if config.credit_account_id:
            rule_vals['account_credit'] = config.credit_account_id.id
        new_rule = SalaryRule.create(rule_vals)
        # Link back to formula rule
        formula_rule.salary_rule_id = new_rule.id
        # Optionally link to structure for visibility
        if self.formula_config_id.structure_id:
            self.formula_config_id.structure_id.rule_ids = [(4, new_rule.id)]
        return new_rule

    #: SOURCING S3 — the neutrality instrument. Incremented every time the bound
    #: branch is ENTERED. A single-source run must leave it at zero, which is a
    #: strictly stronger claim than "the numbers came out the same": it proves the
    #: new code path was never reached, rather than that it happened to agree.
    _sourcing_bound_branch_entered = 0

    #: JOURNEY J9 — the SAME instrument, one arity further out. Incremented only
    #: when a component declares TWO OR MORE sources and the ranked walk actually
    #: runs. A component with exactly one declared source takes the single-source
    #: branch below, which is S3's code unchanged, so a run over any of the four
    #: live databases must leave this at zero. "The new path never executed" is a
    #: strictly stronger claim than "the numbers agreed".
    _multi_source_walk_entered = 0

    @api.model
    def _sourcing_reset_branch_counter(self):
        HrPayrollImportBatch._sourcing_bound_branch_entered = 0
        HrPayrollImportBatch._multi_source_walk_entered = 0

    @api.model
    def _sourcing_branch_counter(self):
        return HrPayrollImportBatch._sourcing_bound_branch_entered

    @api.model
    def _sourcing_multi_walk_counter(self):
        return HrPayrollImportBatch._multi_source_walk_entered

    def _transform_data_to_formula_inputs(self, raw_data, contract=None, employee=None,
                                          provenance=None, topup_data=None):
        """Transform raw Excel data to formula input values using field mappings

        SOURCING S1 — ``provenance`` is an optional caller-supplied dict. When given,
        it is filled with one `input_provenance.entry` per code in the returned
        `input_values`, recording WHERE that number came from and WHY that source
        won. It is an OUT-PARAMETER and the return value is unchanged, so every
        existing caller keeps today's signature, today's return and today's numbers.

        This function already knew all of it. `resolved_source` has been computed on
        every branch for as long as the branches have existed, and
        `lookup_raw_value_with_key` has always handed back the header that matched —
        both were logged for two hardcoded component names and then dropped. Nothing
        new is computed here; something that was already computed stops being thrown
        away.
        """
        input_values = {}
        # The codes that reach the end of the walk with nothing behind them,
        # collected as it runs. Only these are offered to the pay period, so it
        # can never take a number off a spreadsheet, a feed or a contract.
        period_unresolved = set()
        # `provenance is None` must stay distinguishable from an empty dict: the
        # former means "the caller does not want this", the latter "nothing resolved
        # yet". Writing into a local and copying out at the end would lose that.
        prov = provenance if provenance is not None else None
        config = self.formula_config_id
        employee = employee or (contract.employee_id if contract else None)
        employee_code_markers = EMPLOYEE_CODE_MARKERS
        # JOURNEY J10 — rank 5, and now with ONE implementation: the writeback's
        # "is this already on the contract" test asks the same function.
        contract_component_amounts = self._contract_component_values(contract)

        def lookup_raw_value(candidates):
            for key in candidates:
                if key in raw_data:
                    return raw_data.get(key)
            normalized_map = {self._normalize_header_key(k): k for k in raw_data.keys()}
            for key in candidates:
                normalized_key = self._normalize_header_key(key)
                if normalized_key in normalized_map:
                    return raw_data.get(normalized_map[normalized_key])
            normalized_candidates = [
                self._normalize_header_key(key) for key in candidates if key
            ]
            normalized_candidates = [key for key in normalized_candidates if len(key) >= 6]
            if not normalized_candidates:
                return None
            matches = []
            for header_key, original_key in normalized_map.items():
                for candidate in normalized_candidates:
                    if candidate and candidate in header_key:
                        matches.append(original_key)
            if len(set(matches)) == 1:
                return raw_data.get(matches[0])
            if matches:
                _logger.info(
                    "Input match ambiguous for candidates %s: %s",
                    candidates,
                    sorted(set(matches)),
                )
            return None

        def lookup_in_with_key(data, candidates):
            """The header-matching ladder, over whichever blob it is given.

            SOURCING S3 — this is `lookup_raw_value_with_key`'s body, parameterised
            by the dict instead of closing over `raw_data`, so the top-up blob is
            searched by exactly the same rules rather than by a second
            implementation that would drift. `lookup_raw_value_with_key` below is
            now a one-line call with `raw_data`, so the unbound path is unchanged.

            JOURNEY J10 — the body moved out to `_lookup_in_blob` so the
            writeback seams, which run three steps before this function exists,
            match a header exactly the way the payslip will. This closure is
            kept as the name the branches below read.
            """
            return self._lookup_in_blob(data, candidates)

        def lookup_raw_value_with_key(candidates):
            return lookup_in_with_key(raw_data, candidates)

        # SOURCING S3 — which blob is which. A run has at most two sources: the
        # primary (whatever `source_type` says) and an explicit top-up, which is by
        # definition the other kind. `rule` bindings read the FEED side, because a
        # transformation rule's output is delivered in the feed payload.
        topup = topup_data or {}
        # J3 S5 — one value means "the connected system fed this run".
        primary_origin = 'feed' if self.source_type == 'api_data_store' else 'excel'
        topup_origin = 'excel' if primary_origin == 'feed' else 'feed'

        # JOURNEY J10 — the same pair, expressed as a dict keyed by ORIGIN
        # rather than as a kind→blob function, because `_declared_source_walk`
        # takes it and the three writeback seams assemble the identical dict
        # through `_writeback_blobs` three steps earlier. The kind→origin map
        # ('rule' reads the feed side) lives in the walk, once.
        blobs = {primary_origin: raw_data, topup_origin: topup}

        def is_employee_code_rule(rule):
            tokens = [
                (rule.code or '').upper(),
                (rule.name or '').upper(),
                (rule.data_source_field or '').upper(),
            ]
            for token in tokens:
                if not token:
                    continue
                for marker in employee_code_markers:
                    if marker in token:
                        return True
            return False

        def coerce_numeric_string(value):
            cleaned = value.strip().replace(' ', '')
            if not cleaned:
                return None
            is_percent = False
            if cleaned.endswith('%'):
                cleaned = cleaned[:-1]
                is_percent = True
            try:
                if ',' in cleaned and '.' in cleaned:
                    if cleaned.rfind(',') > cleaned.rfind('.'):
                        cleaned = cleaned.replace('.', '').replace(',', '.')
                    else:
                        cleaned = cleaned.replace(',', '')
                elif ',' in cleaned:
                    parts = cleaned.split(',')
                    if all(len(p) == 3 for p in parts[1:]):
                        cleaned = ''.join(parts)
                    else:
                        cleaned = cleaned.replace(',', '.')
                elif '.' in cleaned:
                    parts = cleaned.split('.')
                    if len(parts) > 2 and all(len(p) == 3 for p in parts[1:]):
                        cleaned = ''.join(parts)
                number = float(cleaned)
                if is_percent:
                    number = number / 100
                return number
            except (ValueError, TypeError):
                return None

        def normalize_input_value(rule, value):
            if rule.is_text_component:
                return self._normalize_component_text(value)
            # VALUEKIND — the second of the two coercion sites (C18.117). This
            # one floats any string that merely LOOKS numeric, which is why
            # `EMPBANKACCOA` lost its leading zeros even though its connector
            # mapping was correctly typed `string`. A component whose value is
            # not a number is now kept exactly as it arrived.
            #
            # `is_employee_code_rule` stays as a belt-and-braces fallback for a
            # scheme whose components have never been classified (every
            # `value_kind` still at its `money` default) — it is the behaviour
            # that shipped, and removing it would regress those schemes.
            kind = getattr(rule, 'value_kind', None) or 'money'
            numeric = kind in value_kind_classifier.NUMERIC_KINDS

            if value is None:
                return rule.default_value if numeric else ''
            if isinstance(value, bool):
                # A bool on a NON-boolean text field is Odoo's "nothing" (an
                # unset Char reads as False), not the word "false" — rendering
                # it as one is how `LASTWORKIDAY` showed up as `false` in the
                # Atlas grid.
                if numeric:
                    return float(value)
                if kind == value_kind_classifier.KIND_BOOLEAN:
                    return value
                return '' if value is False else str(value)
            if isinstance(value, (int, float)):
                return value_kind_classifier.apply_kind(kind, float(value))
            if isinstance(value, str):
                stripped = value.strip()
                if stripped == '':
                    return rule.default_value if numeric else ''
                if not numeric:
                    return stripped
                if is_employee_code_rule(rule):
                    return stripped
                numeric_value = coerce_numeric_string(stripped)
                if numeric_value is not None:
                    return value_kind_classifier.apply_kind(kind, numeric_value)
                if rule.value_label_options():
                    # PDR P2 W2 — the ONE place an attached file's word
                    # becomes a number: "Y" / "No" / "All tax" → 1 / 0 / 2.
                    # An unknown word stops this row with a plain sentence;
                    # it never reaches a formula as a silent 0.
                    try:
                        return value_kind_classifier.apply_kind(kind, rule.value_from_text(stripped))
                    except ValueError as error:
                        raise UserError(str(error)) from None
                return stripped
            return value

        # SC-3 — the records lane, on or off for this scheme. Off means the
        # mapped employee/contract fields and the contract's amount lines are
        # not pay-run sources; an empty `mapping_by_rule` is the cheapest
        # complete gate for rank 4 (and it restores the column-letter
        # fallback, exactly as a scheme with no mappings behaves).
        records_lane_ok = bool(getattr(config, 'source_records_enabled', True)) \
            if config else True
        mapping_by_rule = {}
        if config and records_lane_ok:
            rule_ids = config.rule_ids.ids
            if rule_ids:
                # Field destinations only (COLROLES P3). `has_mapping` below suppresses
                # the column-letter fallback, so a bank-mapped rule counted here would
                # quietly lose its ability to resolve by column letter — a mapping that
                # writes nowhere near hr.employee must not change how the column reads.
                mappings = self.env['hr.payslip.import.mapping'].sudo().search([
                    ('salary_structure_id', '=', config.id),
                    ('destination_type', '=', 'field'),
                    ('component_id', 'in', rule_ids),
                ])
                mapping_by_rule = {m.component_id.id: m for m in mappings if m.component_id}

        def get_mapped_input_value(rule):
            """Rank 4 — what the mapped employee/contract field already holds.

            JOURNEY J10 — the body moved to `_mapped_record_value` so the
            writebacks read the record through the SAME function, and so the
            rung this represents could finally be given a name in
            `_SOURCE_RANK`. Nothing about when it is consulted changed: the
            tail below still reaches it only after the raw/bound branches have
            produced nothing, which is where it has always sat.
            """
            mapping = mapping_by_rule.get(rule.id)
            if not mapping:
                return None
            return self._mapped_record_value(
                mapping, contract=contract, employee=employee)

        # First, try using connector field mappings if available (F114/D114.2:
        # only confirmed 'active' mappings — never 'suggested' template guesses)
        # SOURCING S2 — the gate opens for the data-store path too.
        #
        # It was written for `source_type == 'connector'` — a value that no longer
        # exists (J3 S5). There was never an `action_load_from_connector` in this
        # codebase: every door routes a connector batch to
        # `action_load_from_data_store`, which refuses anything that is not
        # `api_data_store`. So the branch below was decorative until S2 widened the
        # gate, and the value it was gated on has now been removed rather than left
        # as a choice the system cannot honour. The connector is reachable via
        # `config.connector_id`, which is what makes the single gate sufficient.
        #
        # Safe by data as well as by argument: there is no `api_data_store` batch on
        # any of the four databases (all 6 live batches are `excel`), so this changes
        # nothing that exists today.
        #
        # PRECEDENCE, stated exactly, because it is the opposite of what the guard
        # further down looks like it says. This block runs BEFORE the input loop and
        # assigns unconditionally; the loop's `if rule.code not in input_values`
        # then SKIPS a code a mapping already filled. So **an explicit mapping beats
        # a name-matched header**, and the header fills the gaps — not the reverse.
        # That is the right way round (it is the owner's "per-component binding
        # decides"), but it was never observable before this gate opened, so it is
        # written down here rather than left to be re-derived.
        #
        # Because a mapping can now displace a value that genuinely arrived, the
        # displaced one is RECORDED (`ignored`) rather than dropped — the owner's
        # rule is that the unused side is reported, never silently discarded.
        #
        # ==================================================================
        # JOURNEY J3 S2 — THE EMPTY-FEED GUARD. Read this before touching it.
        #
        # WHAT THIS BLOCK DID: `raw_data.get(source_field)` then
        # `if source_value is not None`. Absence of the key already fell through
        # (`.get` returns None) — but a key PRESENT and EMPTY did not. A feed that
        # delivered `''` for a component, or a transform that produced `''` or
        # None out of something, still assigned `input_values[code]` — and
        # `normalize_input_value` turns an empty string into the component's
        # DEFAULT. So the slot was taken, and the loop's `if rule.code not in
        # input_values` skip below then locked out every rung underneath: the
        # explicit spreadsheet binding, the cross-blob top-up, the name ladder,
        # the mapped employee/contract field, the contract amount. The component
        # read its default and the provenance said `feed`, confidently.
        #
        # WHAT IT DOES NOW: `_feed_values_for` (on `hr.integration.field.mapping`)
        # returns only the wires that DELIVERED — key present, transform run, and
        # the result non-empty by the resolver's own test (`None` or a
        # whitespace-only string; `0` and `False` are values). A wire that
        # delivered nothing does not appear, so it does not assign, so the rungs
        # below it run exactly as they do on an Excel run.
        #
        # WHY THIS IS NOT A LADDER REORDER (J-D5): the order is untouched. When
        # the pre-pass HAS a value it still outranks every other rung, including
        # an explicit binding — the precedence stated in the paragraph above is
        # unchanged and its tests still pass. The only thing that changed is what
        # counts as *having a value*, and it changed to match the definition the
        # bound branch two hundred lines below has always used. Before this, the
        # owner's "keep the spreadsheet as a fallback" (J-D3) was not implementable:
        # the fallback could never fire, because an empty feed looked exactly like
        # a full one from here.
        # ==================================================================
        # `_resolve_feed_connector` rather than `config.connector_id` directly:
        # an unset binding used to make this whole branch vanish in silence, so
        # a scheme with confirmed wires and no binding read as a scheme with no
        # wires. The resolver falls back to the wires themselves and binds what
        # it finds. See `hr.formula.config._resolve_feed_connector`.
        # SC-3 — the api lane's gate: a scheme that has switched the connected
        # system off gets no pre-pass at all, however many wires exist.
        feed_connector = (config._resolve_feed_connector()
                          if self.source_type == 'api_data_store'
                          and getattr(config, 'source_api_enabled', True)
                          else None)
        if feed_connector:
            connector = feed_connector.sudo()
            FieldMapping = self.env['hr.integration.field.mapping']
            for hit in FieldMapping._feed_values_for(
                    connector._sync_mapping_ids(), raw_data):
                target = hit['rule']
                input_values[target.code] = normalize_input_value(
                    target, hit['value'])
                if prov is not None:
                    # Did a header for this same component also arrive? If so
                    # the mapping has just displaced it, and the displaced
                    # value is reported rather than dropped.
                    ignored = None
                    own_keys = [k for k in (target.name, target.code) if k]
                    if own_keys:
                        other_value, other_key = lookup_raw_value_with_key(own_keys)
                        if other_value is not None and other_key != hit['key']:
                            ignored = input_provenance.ignored_side(
                                'feed', other_key, other_value)
                    prov[target.code] = input_provenance.entry(
                        'feed', key=hit['key'],
                        via='connector_mapping', ignored=ignored)

        # ------------------------------------------------------------------
        # COLROLES P3 — people data stops pretending to be an input.
        #
        # An imported structure carries the employee's name, bank account and joining
        # date alongside the pay components, and until now every one of them was
        # loaded into `input_values` and handed to the formula engine, where it sat
        # unread. The exclusion below drops a column from the engine's inputs ONLY
        # when all three of these hold:
        #
        #   1. its role is not payroll — a person (or the classifier) has said it is
        #      identity/profile/contract/bank/reference data;
        #   2. no other column's formula names it — `formula_dependencies` is a
        #      comma-joined list (CR2) holding BOTH codes and COLUMN LETTERS, because
        #      an Excel formula may say `=C3` where a person would say `=DOJ`. Both
        #      spellings are checked; a coincidental letter match only ever keeps a
        #      column in, which is the safe direction;
        #   3. `appears_on_payslip` is False — a payslip LINE is created from
        #      `computed_values.get(code, 0)`, and only for rules that print.
        #
        # Neutrality proof (CR-A7): (2) says nothing computes from it and (3) says
        # nothing prints it, so its presence in `input_values` cannot change a single
        # number or line. A legacy all-payroll configuration fails (1) on every rule
        # and is therefore byte-identical. Text-component sync is untouched — it reads
        # raw_data through `_get_rule_raw_value`, never `input_values`.
        # ------------------------------------------------------------------
        referenced_codes = set()
        for rule in config.rule_ids:
            for dep in (rule.formula_dependencies or '').split(','):
                dep = dep.strip().upper()
                if dep:
                    referenced_codes.add(dep)

        def is_excluded_people_column(rule):
            if (rule.column_role or 'payroll') == 'payroll':
                return False
            if rule.appears_on_payslip:
                return False
            names = {(rule.code or '').strip().upper(),
                     (rule.column_letter or '').strip().upper(),
                     (rule.original_column_letter or '').strip().upper()}
            names.discard('')
            return not (names & referenced_codes)

        # Then, do direct mapping for input rules based on data_source_field
        raw_input_codes = set()
        excluded_people_codes = []
        for rule in config.rule_ids.filtered(lambda r: r.column_type == 'input'):
            if is_excluded_people_column(rule):
                excluded_people_codes.append(rule.code)
                continue
            if rule.code not in input_values:
                # Try to find value from raw data
                value = None
                candidates = []
                column_candidates = []
                has_mapping = rule.id in mapping_by_rule
                mapped_value = None
                resolved_source = None
                matched_key = None
                # SOURCING S3 — a binding only exists on an input, and only counts
                # when it names a key. A half-set binding resolves as unbound
                # rather than as "bound to nothing", so a partially-filled form can
                # never make a component stop resolving.
                #
                # JOURNEY J9 — and there may now be more than one of them.
                # `declared_sources()` is the SINGLE definition of precedence,
                # shared with every board; the contract-component entry it puts
                # last is handled by the untouched tail below, not here, because
                # the tail has read the contract's advantage lines since long
                # before this branch existed.
                declared = [d for d in rule.declared_sources()
                            if d['kind'] in ('excel', 'feed', 'rule') and d['key']]
                bound_kind = declared[0]['kind'] if declared else False
                bound_empty = False
                matched_group = None
                is_collaborate = self._normalize_header_key(rule.code or rule.name or '') == 'collaborate'
                explicit_header_found = False

                # First try data_source_field
                if rule.data_source_field:
                    candidates.append(rule.data_source_field)

                # Try sheet-prefixed fields for multisheet imports
                if rule.source_sheet_name:
                    if rule.name:
                        candidates.append(f"{rule.source_sheet_name}|{rule.name}")
                    if rule.code:
                        candidates.append(f"{rule.source_sheet_name}|{rule.code}")
                    if not has_mapping:
                        if rule.original_column_letter:
                            column_candidates.append(
                                f"{rule.source_sheet_name}|{rule.original_column_letter}"
                            )
                        if rule.column_letter:
                            column_candidates.append(
                                f"{rule.source_sheet_name}|{rule.column_letter}"
                            )

                # Then try by rule name
                if rule.name:
                    candidates.append(rule.name)

                # Then try by rule code
                if rule.code:
                    candidates.append(rule.code)

                # Then try by column letter
                if rule.column_letter and not has_mapping:
                    column_candidates.append(rule.column_letter)

                if candidates:
                    value, candidate_key = lookup_raw_value_with_key(candidates)
                    if candidate_key is not None:
                        explicit_header_found = True
                        # SOURCING S1 — capture unconditionally. The key was already
                        # returned on every path; it was merely discarded unless the
                        # component happened to be the one hardcoded below. Capturing
                        # it cannot affect `value`, which is the neutrality argument.
                        matched_key = candidate_key
                        matched_group = 'candidates'
                if value is None and column_candidates and not explicit_header_found:
                    rule_code_key = self._normalize_header_key(rule.code) if rule.code else ''
                    component_amount = contract_component_amounts.get(rule_code_key)
                    skip_column_fallback = (
                        rule.is_contract_component
                        and component_amount is not None
                        and (rule.is_text_component
                             or not self._float_equal(component_amount, 0.0))
                    )
                    if not skip_column_fallback:
                        value, column_key = lookup_raw_value_with_key(column_candidates)
                        if column_key is not None:
                            matched_key = column_key
                            matched_group = 'column_candidates'

                if isinstance(value, str) and value.strip() == '':
                    value = None

                # ----------------------------------------------------------
                # SOURCING S3 — the bound branch. ENTERED ONLY IF A BINDING EXISTS.
                #
                # It sits in FRONT of the ladder above rather than inside it, and
                # nothing reaches it unless a person (or the migration, and only
                # where it could prove the answer) declared where this component
                # reads from. That guard is the whole neutrality argument: no
                # component in any existing database has a binding, so on every run
                # that works today this block is skipped entirely — asserted by
                # `_sourcing_bound_branch_entered` staying at zero, which is a
                # stronger claim than the numbers merely agreeing.
                # ----------------------------------------------------------
                # ----------------------------------------------------------
                # JOURNEY J9 — THE RANKED WALK, AND ITS NEUTRALITY RAIL.
                #
                # Two or more declared sources are read in `declared_sources()`
                # order, taking the first that actually delivered a value by the
                # resolver's own emptiness test (`0` and `False` ARE values —
                # MJ15; a connector reporting zero overtime has answered the
                # question). Reaching the end with nothing falls through to the
                # untouched tail exactly as a single empty binding does.
                #
                # THE RAIL: this branch runs ONLY when a component declares two
                # or more sources. One source takes S3's code below, verbatim,
                # including its "search the other side by the bound key and then
                # by the natural candidates" heuristic and its fallback
                # provenance. That heuristic is what covers a kind the component
                # has NOT declared — and with two kinds declared there is no
                # undeclared blob left for it to cover, since a run carries at
                # most two payloads. Only a second EXPLICIT source changes
                # anything, so nothing about how any live database resolves
                # changes until the owner draws a second wire.
                # ----------------------------------------------------------
                # ----------------------------------------------------------
                # JOURNEY J10 — ONE WALK, AND IT IS THE ONE THE WRITEBACKS USE.
                #
                # J9 shipped this as two branches: a ranked walk for two or
                # more declared sources, and S3's code verbatim for one. Both
                # bodies moved into `_declared_source_walk`, which reproduces
                # each shape exactly (the "search the other side" heuristic is
                # unconditional for one declared kind, because S3 reports the
                # loser as `ignored` even when the binding wins; it is
                # `if not hits` for two or more, because J9 wrote it that way
                # and with both kinds declared it is unreachable anyway).
                #
                # Why move it at all: the three writebacks run three steps
                # before this function exists and had to answer the same
                # question by re-reading the primary blob by name. Two
                # implementations of one order is how the boards started
                # disagreeing, and it is what the owner's request (a) is
                # actually about.
                #
                # `tiers=('blob',)` — the record field and the contract
                # component are rank 4 and 5 and are read by the UNTOUCHED
                # TAIL below, which has read them since long before this
                # branch existed. The ORDER is one thing (`_SOURCE_RANK`); the
                # place each rung is evaluated is not being moved (J-D5).
                # ----------------------------------------------------------
                if bound_kind:
                    HrPayrollImportBatch._sourcing_bound_branch_entered += 1
                    if len(declared) > 1:
                        HrPayrollImportBatch._multi_source_walk_entered += 1
                    # SC-3 — the FULL walk, not blob-only. With the default
                    # order a record/component rung is unreachable before the
                    # tail anyway (the walk stops returning blob hits first,
                    # and the tail read ranks 4–5 exactly as before), so
                    # nothing changes for an untouched scheme. What this buys
                    # is a REORDERED scheme: records-first means the walk
                    # reads the record BEFORE the payloads, which no tail
                    # could ever express.
                    hits = self._declared_source_walk(
                        rule, blobs,
                        mapping=mapping_by_rule.get(rule.id),
                        contract=contract, employee=employee,
                        component_amounts=contract_component_amounts,
                        candidates=candidates,
                        column_candidates=column_candidates)
                    if hits:
                        win = hits[0]
                        input_values[rule.code] = normalize_input_value(
                            rule, win['value'])
                        if win['tier'] == 'blob':
                            raw_input_codes.add(rule.code)
                        if prov is not None:
                            if win['tier'] != 'blob':
                                # SC-3 — a record/component winner, named in
                                # the provenance vocabulary the Atlas already
                                # reads.
                                prov[rule.code] = input_provenance.entry(
                                    ('contract_component'
                                     if win['kind'] == 'contract_component'
                                     else 'employee_field'),
                                    key=win['key'] or rule.code,
                                    via=('contract'
                                         if win['kind'] == 'contract_component'
                                         else 'employee_mapping'))
                                continue
                            # The unused sides are REPORTED, never silently
                            # dropped — the owner's standing rule, and S2's
                            # `ignored_side` rather than a second helper.
                            ignored = None
                            if len(hits) > 1:
                                other = hits[1]
                                ignored = input_provenance.ignored_side(
                                    other['kind'], other['key'], other['value'])
                            first = win['pos'] == 0
                            prov[rule.code] = input_provenance.entry(
                                win['kind'], key=win['key'],
                                via='binding' if first else 'fallback',
                                fell_back=not first, ignored=ignored)
                        continue
                    # Nothing anywhere. Fall through to the untouched tail, so the
                    # value is exactly what an unbound component would get; only
                    # the explanation differs.
                    value = None
                    bound_empty = True

                if value is not None:
                    resolved_source = 'raw'
                    input_values[rule.code] = normalize_input_value(rule, value)
                    raw_input_codes.add(rule.code)
                else:
                    mapped_value = get_mapped_input_value(rule) if has_mapping else None
                    if mapped_value not in (None, ''):
                        resolved_source = 'mapped'
                        input_values[rule.code] = normalize_input_value(rule, mapped_value)
                    else:
                        rule_code = self._normalize_header_key(rule.code) if rule.code else ''
                        if records_lane_ok and rule_code \
                                and rule_code in contract_component_amounts:
                            resolved_source = 'contract_component'
                            input_values[rule.code] = contract_component_amounts[rule_code]
                        elif records_lane_ok and rule.is_contract_component:
                            resolved_source = 'contract_component_default'
                            input_values[rule.code] = '' if rule.is_text_component else 0.0
                        else:
                            resolved_source = 'default'
                            input_values[rule.code] = '' if rule.is_text_component else rule.default_value
                            # Nothing anywhere answered this one. The pay
                            # period gets its turn after the loop.
                            period_unresolved.add(rule.code)

                # SOURCING S1 — one entry, built from what the branches above already
                # decided. `via` is finer-grained than `resolved_source`: a header
                # match and a column-letter match are both 'raw', and telling them
                # apart is exactly the difference between "you configured this" and
                # "the spreadsheet happened to line up".
                if prov is not None:
                    if resolved_source == 'raw':
                        via = ('column_letter' if matched_group == 'column_candidates'
                               else 'header')
                    else:
                        via = {
                            'mapped': 'employee_mapping',
                            'contract_component': 'contract',
                            'contract_component_default': 'contract_default',
                            'default': 'default',
                        }.get(resolved_source, 'default')
                        # A bound component whose source carried nothing lands on
                        # exactly the value an unbound one would have — the only
                        # difference is that it can SAY the bound source was empty,
                        # which is what the "produced nothing last run" health hint
                        # in S5 reads.
                        if bound_empty and resolved_source == 'default':
                            via = 'binding_empty'
                    prov[rule.code] = input_provenance.entry(
                        # J3 — this was the literal `'excel'`, with a comment saying
                        # it was 'excel' for every batch "until S3 gives a run a
                        # second source". S3 did, and this line did not follow: a
                        # component resolved by the NAME LADDER on a data-store run
                        # reported `src='excel'` about a value that arrived in the
                        # feed. `primary_origin` is computed two hundred lines above
                        # and says which blob `raw_data` actually is; using it makes
                        # the chip name the source the number came from. Excel runs
                        # are unaffected — `primary_origin` is 'excel' for them by
                        # construction.
                        input_provenance.provenance_token(
                            resolved_source, origin=primary_origin),
                        key=matched_key if resolved_source == 'raw' else None,
                        via=via,
                    )

                if self._normalize_header_key(rule.code) == 'laborcontractsalary':
                    _logger.info(
                        "Input resolve: batch=%s emp=%s contract=%s rule=%s source=%s raw=%s mapped=%s contract_component=%s final=%s",
                        self.name,
                        employee.id if employee else False,
                        contract.id if contract else False,
                        rule.code,
                        resolved_source,
                        value,
                        mapped_value,
                        contract_component_amounts.get(self._normalize_header_key(rule.code or ''), None),
                        input_values.get(rule.code),
                    )
                if is_collaborate:
                    _logger.info(
                        "Input resolve COLLABORATE: batch=%s emp=%s contract=%s source=%s matched_group=%s matched_key=%s raw=%s mapped=%s contract_component=%s final=%s",
                        self.name,
                        employee.id if employee else False,
                        contract.id if contract else False,
                        resolved_source,
                        matched_group,
                        matched_key,
                        value,
                        mapped_value,
                        contract_component_amounts.get(self._normalize_header_key(rule.code or ''), None),
                        input_values.get(rule.code),
                    )

        if excluded_people_codes and _logger.isEnabledFor(logging.INFO):
            # Logged once per line rather than per column: the point is to be able to
            # answer "why is FULLNAME not in the trace?" without reading this file.
            _logger.info(
                "Input exclusion: batch=%s config=%s dropped %d people/reference "
                "columns (unreferenced and not on the payslip): %s",
                self.name, config.id, len(excluded_people_codes),
                ', '.join(c for c in excluded_people_codes if c),
            )

        # THE PAY PERIOD, LAST AMONG THE SOURCES — below every declared one and
        # above nothing but the default it replaces. `PAYMONTH` had no source
        # at all on either resolver, so a "pay this in month 12" rule compared
        # 12 against a default of 1 in every month of the year and paid nobody.
        # Done here rather than after the adjustments below, so a proration or
        # a carryover that reads the month reads the real one.
        # RUNSRC C1 — the WIRED components first, then the code match. A wire is
        # something a person drew on the mapping board; a code match is a
        # spelling coincidence, and where the two disagree the person wins
        # (`fill_wired_inputs` takes the code out of `period_unresolved`, so the
        # pass below cannot overwrite it).
        _std_days = self._pb_standard_work_days()
        for code, period_key in pay_period.fill_wired_inputs(
                input_values, period_unresolved, config.rule_ids.pay_run_wires(),
                self.date_from, self.date_to, _std_days):
            if prov is not None:
                prov[code] = input_provenance.entry(
                    'period', key=period_key, via=pay_period.PERIOD_VIA)
        for code in pay_period.fill_period_inputs(
                input_values, period_unresolved, self.date_from, self.date_to,
                _std_days):
            if prov is not None:
                prov[code] = input_provenance.entry(
                    'period', key=code, via=pay_period.PERIOD_VIA)

        # WFSETUP P10b — hours from the clocks. From the scheme's clock date a
        # clock-answered input takes the clock value whatever the file says
        # (the file's number is kept beside it in the provenance); any doubt
        # refuses this row by name. Before the date this returns at once and
        # nothing here changes (proposal §3.3).
        config._pb_clock_apply(employee, self.date_from, self.date_to,
                               input_values, prov)

        # Add constant values
        for rule in config.rule_ids.filtered(lambda r: r.column_type == 'constant'):
            input_values[rule.code] = rule.constant_value
            if prov is not None:
                prov[rule.code] = input_provenance.entry('constant', via='constant')

        # ------------------------------------------------------------------
        # SOURCING S1 — adjustments are recorded, not hidden.
        #
        # Proration, retro and mid-cycle carryover MUTATE `input_values` after every
        # component has been resolved. A chip reading "Spreadsheet · 'OT Hours'" for
        # a number proration later rewrote would be a lie of exactly the kind this
        # programme exists to remove — so each adjustment is diffed and the codes it
        # touched are stamped. The entry still says where the value came FROM; `adj`
        # says what happened to it afterwards. A code an adjustment CREATED had no
        # source at all, and says so.
        # ------------------------------------------------------------------
        def _run_adjustment(name, fn):
            if prov is None:
                fn()
                return
            before = dict(input_values)
            fn()
            for code, new_value in input_values.items():
                if code not in before:
                    # The adjustment INVENTED this code — it has no import source at
                    # all, and `via` names the adjustment that produced it.
                    prov[code] = input_provenance.entry(
                        'calculated', via=name, adj=[name])
                elif before[code] != new_value:
                    existing = prov.get(code) or input_provenance.entry('none')
                    prov[code] = input_provenance.entry(
                        existing['src'], key=existing.get('key'), via=existing['via'],
                        fell_back=existing.get('fell_back', False),
                        ignored=existing.get('ignored'),
                        adj=list(existing.get('adj') or []) + [name],
                    )

        if config.use_proration and employee:
            _run_adjustment('proration', lambda: self._apply_proration(
                input_values,
                employee,
                contract,
                raw_input_codes=raw_input_codes,
            ))

        if config.use_auto_retro and employee:
            _run_adjustment('retro', lambda: self._apply_retro_adjustments(
                input_values, employee, contract))

        if config.cycle_type == 'end_cycle':
            # WDGAP W2-F (F-1): an Extra run whose person's advance another
            # payslip of the month already took feeds 0 instead
            # (`advance_once.py`). Every other run never reaches the branch.
            kept_out = self._pb_advance_kept_out(employee)
            if kept_out:
                _run_adjustment('carryover', lambda: self._pb_feed_no_advance(
                    input_values, employee, kept_out))
            else:
                _run_adjustment('carryover', lambda: self._apply_mid_cycle_carryover(
                    input_values, employee))

        # GROUP P5 — people in two places, on THIS path too.
        #
        # A run built from an uploaded pay file resolves its values here and
        # never reaches the payslip's own input builder, so without this door a
        # split month would be honoured on one of the two ways a run can be
        # computed and silently ignored on the other. Same registry probe, same
        # "returns before touching anything when there is no stretch of days",
        # and it goes through `_run_adjustment` so the source chips say the
        # number was scaled rather than pretending it arrived that way.
        if employee and 'pb.work.segment' in self.env:
            _run_adjustment('segment', lambda: self.env['pb.work.segment']
                            .apply_to_batch_inputs(self, config, employee,
                                                   contract, input_values,
                                                   prov))

        return input_values

    def _get_excel_connector(self):
        """Get or create Excel connector instance"""
        from ..integrations.excel_connector import ExcelConnector
        return ExcelConnector(self.connector_id or self.env['hr.integration.connector'])

    def _extract_field(self, data, field_names):
        """Extract field value trying multiple possible field names"""
        def _norm(s):
            return ''.join(ch for ch in s.replace(' ', '').replace('_', '').lower() if ch.isalnum())

        for name in field_names:
            # Try exact match
            if name in data:
                return data[name]
            # Try case-insensitive with loose normalization (spaces/underscores/punctuation)
            target = _norm(name)
            for key in data.keys():
                if _norm(str(key)) == target:
                    return data[key]
        return None

    def _normalize_header_key(self, value):
        if value is None:
            return ''
        return ''.join(ch for ch in str(value).lower() if ch.isalnum())

    def _find_primary_key_header(self, headers):
        """Which heading says WHO the row is. One answer, shared with the
        wizard and the studio — see `column_role_classifier`."""
        return find_primary_key_header(headers)

    def _count_header_matches(self, headers):
        rules = self.formula_config_id.rule_ids
        lookup = set()
        for rule in rules:
            if rule.code:
                lookup.add(self._normalize_header_key(rule.code))
            if rule.name:
                lookup.add(self._normalize_header_key(rule.name))
            if rule.source_sheet_name:
                lookup.add(self._normalize_header_key(rule.source_sheet_name))
        count = 0
        for header in headers:
            if self._normalize_header_key(header) in lookup:
                count += 1
        return count

    def _extract_number(self, data, field_names):
        """Extract numeric field value"""
        value = self._extract_field(data, field_names)
        if value is None:
            return 0
        try:
            if isinstance(value, str):
                # Remove currency symbols and commas
                value = value.replace(',', '').replace('$', '').replace('₫', '').replace('Rp', '').strip()
            return float(value)
        except (ValueError, TypeError):
            return 0

    def _normalize_code(self, value):
        """Normalize employee code/id to a comparable string"""
        if value is None:
            return False
        try:
            # If numeric (int/float/Decimal), drop trailing .0
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                if float(value).is_integer():
                    return str(int(value))
                return str(value).strip()
            # Strings: strip spaces
            return str(value).strip()
        except Exception:
            return str(value)

    def _normalize_phone(self, value):
        """Normalize phone number for matching"""
        if not value:
            return False
        digits = ''.join(ch for ch in str(value) if ch.isdigit())
        return digits or False

    def _lookup_in_blob(self, data, candidates):
        """The header-matching ladder over one payload, returning `(value, key)`.

        SOURCING S3's `lookup_in_with_key`, lifted out of the resolver closure by
        J10 so the three writeback seams match a header EXACTLY the way the
        payslip will. Exact key, then normalised key, then the ≥6-character
        substring stage — which stays here rather than being simplified,
        because "the writeback found it and the payslip did not" is precisely
        the disagreement this programme exists to remove.
        """
        data = data or {}
        for key in candidates:
            if key in data:
                return data.get(key), key
        normalized_map = {self._normalize_header_key(k): k for k in data.keys()}
        for key in candidates:
            normalized_key = self._normalize_header_key(key)
            if normalized_key in normalized_map:
                matched = normalized_map[normalized_key]
                return data.get(matched), matched
        normalized_candidates = [
            self._normalize_header_key(key) for key in candidates if key
        ]
        normalized_candidates = [key for key in normalized_candidates if len(key) >= 6]
        if not normalized_candidates:
            return None, None
        matches = []
        for header_key, original_key in normalized_map.items():
            for candidate in normalized_candidates:
                if candidate and candidate in header_key:
                    matches.append(original_key)
        if len(set(matches)) == 1:
            matched = matches[0]
            return data.get(matched), matched
        if matches:
            _logger.info(
                "Input match ambiguous for candidates %s: %s",
                candidates,
                sorted(set(matches)),
            )
        return None, None

    def _lookup_raw_value(self, raw_data, candidates):
        for key in candidates:
            if key in raw_data:
                return raw_data.get(key)
        normalized_map = {self._normalize_header_key(k): k for k in raw_data.keys()}
        for key in candidates:
            normalized_key = self._normalize_header_key(key)
            if normalized_key in normalized_map:
                return raw_data.get(normalized_map[normalized_key])
        return None

    def _rule_header_candidates(self, rule, allow_column_letter=True):
        """The header names this component answers to, in the order tried.

        JOURNEY J10 — extracted from `_get_rule_raw_value` so the writeback's
        undeclared fallback and its declared "search the other side" heuristic
        can offer the SAME names the reader is used to, without a second copy of
        the list drifting away from this one.
        """
        if not rule:
            return []
        candidates = []

        if rule.data_source_field:
            candidates.append(rule.data_source_field)

        if rule.source_sheet_name:
            if rule.name:
                candidates.append(f"{rule.source_sheet_name}|{rule.name}")
            if rule.code:
                candidates.append(f"{rule.source_sheet_name}|{rule.code}")
            if allow_column_letter:
                if rule.original_column_letter:
                    candidates.append(f"{rule.source_sheet_name}|{rule.original_column_letter}")
                if rule.column_letter:
                    candidates.append(f"{rule.source_sheet_name}|{rule.column_letter}")

        if rule.name:
            candidates.append(rule.name)
        if rule.code:
            candidates.append(rule.code)
        if allow_column_letter and rule.column_letter:
            candidates.append(rule.column_letter)
        return candidates

    def _get_rule_raw_value(self, raw_data, rule, allow_column_letter=True):
        if not rule:
            return None, False
        candidates = self._rule_header_candidates(
            rule, allow_column_letter=allow_column_letter)

        value = self._lookup_raw_value(raw_data, candidates) if candidates else None
        if isinstance(value, str) and value.strip() == '':
            return None, False
        if value is None:
            return None, False
        return value, True

    def _is_employee_code_rule(self, rule):
        """Role first, marker heuristic second.

        The marker scan below is the original test and stays as the fallback, so a
        rule nobody has classified yet behaves exactly as it did. The role short-
        circuits it because a column an operator has explicitly filed as Identity is
        an identifier even when its header does not happen to contain the word
        "code" — and the upgrade migration only hands out `identity` on marker or
        field-mapping evidence, so no existing row changes hands here."""
        if getattr(rule, 'column_role', False) == 'identity':
            return True
        employee_code_markers = EMPLOYEE_CODE_MARKERS
        tokens = [
            (rule.code or '').upper(),
            (rule.name or '').upper(),
            (rule.data_source_field or '').upper(),
        ]
        for token in tokens:
            if not token:
                continue
            for marker in employee_code_markers:
                if marker in token:
                    return True
        return False

    def _coerce_numeric_string(self, value):
        cleaned = value.strip().replace(' ', '')
        if not cleaned:
            return None
        is_percent = False
        if cleaned.endswith('%'):
            cleaned = cleaned[:-1]
            is_percent = True
        try:
            if ',' in cleaned and '.' in cleaned:
                if cleaned.rfind(',') > cleaned.rfind('.'):
                    cleaned = cleaned.replace('.', '').replace(',', '.')
                else:
                    cleaned = cleaned.replace(',', '')
            elif ',' in cleaned:
                parts = cleaned.split(',')
                if all(len(p) == 3 for p in parts[1:]):
                    cleaned = ''.join(parts)
                else:
                    cleaned = cleaned.replace(',', '.')
            elif '.' in cleaned:
                parts = cleaned.split('.')
                if len(parts) > 2 and all(len(p) == 3 for p in parts[1:]):
                    cleaned = ''.join(parts)
            number = float(cleaned)
            if is_percent:
                number = number / 100
            return number
        except (ValueError, TypeError):
            return None

    def _normalize_rule_input_value(self, rule, value):
        if value is None:
            return rule.default_value
        if isinstance(value, bool):
            return float(value)
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            stripped = value.strip()
            if stripped == '':
                return rule.default_value
            if self._is_employee_code_rule(rule):
                return stripped
            numeric_value = self._coerce_numeric_string(stripped)
            if numeric_value is not None:
                return numeric_value
            if rule.value_label_options():
                # PDR P2 — the same word reading as the pay-run import
                # (`normalize_input_value`); an unknown word stays as typed.
                try:
                    return rule.value_from_text(stripped)
                except ValueError:
                    return stripped
            return stripped
        return value

    def _normalize_component_text(self, value):
        """Spreadsheet cell -> the string a text component stores. Whole floats are
        rendered without the trailing `.0` openpyxl gives them, because a job grade
        read as 3.0 should land on the contract as "3"."""
        if value is None:
            return ''
        if isinstance(value, bool):
            return 'Yes' if value else 'No'
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        if isinstance(value, (int, float)):
            return str(value)
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        return str(value).strip()

    def _float_equal(self, left, right, tolerance=0.0001):
        try:
            return abs(float(left or 0.0) - float(right or 0.0)) <= tolerance
        except (TypeError, ValueError):
            return False

    def _get_contract_component_rules(self):
        if not self.formula_config_id:
            return self.env['hr.formula.rule']
        return self.formula_config_id.rule_ids.filtered(lambda r: r.is_contract_component)

    def _get_or_create_advantage_template(self, rule, cache):
        if rule.code in cache:
            return cache[rule.code]
        # FILLIN P1 — ONE search-by-code for the catalogue: the body moved to
        # `hr.contract.advantage.template.template_for_rule` so the fill-in on
        # a new contract and this sync can never disagree on which row a code
        # files under (or on the never-flip-a-template rule).
        template = self.env['hr.contract.advantage.template'].template_for_rule(rule)
        cache[rule.code] = template
        return template

    def _get_contract_advantage_map(self, contract):
        lines = contract.advantages_ids if contract else self.env['hr.contract.advantage']
        advantage_map = {}
        for line in lines:
            code = line.advantage_template_code or (
                line.advantage_template_id.code if line.advantage_template_id else False
            )
            if code:
                advantage_map[code] = line
        return advantage_map

    def _log_contract_component_change(self, contract, template, old_amount, new_amount,
                                       source, notes=None, old_text=None, new_text=None):
        # FILLIN P1 — the row's shape lives on the model now; same rights,
        # same values, same effective date as before.
        self.env['hr.contract.advantage.change'].log(
            contract, template, old_amount, new_amount, source,
            notes=notes or '',
            effective_date=self.date_from or fields.Date.context_today(self),
            import_batch=self, old_text=old_text, new_text=new_text)

    def _create_new_contract_for_components(self, contract):
        if not contract:
            return contract
        effective_date = self.date_from or fields.Date.context_today(self)
        updates = {}
        if 'date_end' in contract._fields and (not contract.date_end or contract.date_end >= effective_date):
            updates['date_end'] = effective_date - timedelta(days=1)
        if updates:
            contract.write(updates)
        # FILLIN P1 — no usual answers on this copy: the sync that called us
        # writes every component of the scheme straight after, from the file
        # or from the contract being replaced. Filling first would only leave
        # "filled in, not checked" marks on values that were carried over.
        new_contract = contract.with_context(pb_skip_fill_in=True).copy({
            'date_start': effective_date,
            'date_end': False,
        })
        return new_contract

    def _sync_contract_components(self, line, contract):
        rules = self._get_contract_component_rules()
        if not contract or not rules:
            return contract

        raw_data = line.get_raw_data() if line else {}
        template_cache = {}
        desired_values = {}
        new_contract_needed = False
        line_map = self._get_contract_advantage_map(contract)
        # JOURNEY J10 — the same order the payslip will read, so the amount put
        # on the contract and the amount on the payslip cannot disagree. The
        # component's own record mapping and its existing advantage amount are
        # the two rungs BELOW the declared sources; a winner from either is a
        # no-op here, which is exactly what `found=False` already means to the
        # code below (keep whatever the contract says).
        mapping_index = self._get_component_mapping_index()
        component_amounts = self._contract_component_values(contract)

        for rule in rules:
            template = self._get_or_create_advantage_template(rule, template_cache)
            existing_line = line_map.get(template.code)
            is_text = 'value_type' in template._fields and template.value_type == 'text'
            value, found = self._writeback_raw_value(
                raw_data,
                rule,
                mapping=mapping_index.get(rule.id),
                line=line,
                contract=contract,
                employee=contract.employee_id or None,
                component_amounts=component_amounts,
                allow_column_letter=False,
            )
            if is_text:
                # Text components never touch `amount`; an absent cell keeps whatever
                # the contract already says rather than blanking it.
                if found:
                    new_value = self._normalize_component_text(value)
                else:
                    new_value = (existing_line.text_value or '') if existing_line else ''
                desired_values[template.code] = {
                    'template': template,
                    'value': new_value,
                    'found': found,
                    'rule': rule,
                    'is_text': True,
                }
                if found and rule.requires_new_contract:
                    old_text = (existing_line.text_value or '') if existing_line else ''
                    if old_text != new_value:
                        new_contract_needed = True
                continue
            if found:
                new_value = self._normalize_rule_input_value(rule, value)
            else:
                new_value = existing_line.amount if existing_line else 0.0

            if self._normalize_header_key(rule.code) == 'laborcontractsalary':
                _logger.info(
                    "Contract component sync: batch=%s emp=%s contract=%s rule=%s found=%s raw=%s existing=%s new=%s",
                    self.name,
                    contract.employee_id.id if contract.employee_id else False,
                    contract.id,
                    rule.code,
                    found,
                    value,
                    existing_line.amount if existing_line else None,
                    new_value,
                )

            desired_values[template.code] = {
                'template': template,
                'value': new_value,
                'found': found,
                'rule': rule,
                'is_text': False,
            }

            if found and rule.requires_new_contract:
                existing_line = line_map.get(template.code)
                old_value = existing_line.amount if existing_line else 0.0
                if not self._float_equal(old_value, new_value):
                    new_contract_needed = True

        if new_contract_needed:
            contract = self._create_new_contract_for_components(contract)
            line_map = self._get_contract_advantage_map(contract)

        for code, data in desired_values.items():
            template = data['template']
            new_value = data['value']
            found = data['found']
            rule = data['rule']
            line_obj = line_map.get(code)
            source = 'import' if found else 'import_default'

            if data.get('is_text'):
                if line_obj:
                    old_text = line_obj.text_value or ''
                    if old_text != new_value:
                        line_obj.write({'text_value': new_value or False})
                        self._log_contract_component_change(
                            contract, template, 0.0, 0.0, source,
                            old_text=old_text, new_text=new_value
                        )
                else:
                    line_obj = self.env['hr.contract.advantage'].create({
                        'contract_id': contract.id,
                        'advantage_template_id': template.id,
                        'text_value': new_value or False,
                    })
                    line_map[code] = line_obj
                    self._log_contract_component_change(
                        contract, template, 0.0, 0.0, source,
                        notes='Created contract component',
                        old_text='', new_text=new_value
                    )
            elif line_obj:
                old_value = line_obj.amount
                if not self._float_equal(old_value, new_value):
                    line_obj.write({'amount': new_value})
                    self._log_contract_component_change(
                        contract, template, old_value, new_value, source
                    )
                elif found and getattr(line_obj, 'pb_fill', False):
                    # FILLIN FI1 — the file states the very value Payobook
                    # filled in. The file is a human source, so the answer is
                    # now confirmed: the write hook clears the "filled in, not
                    # checked" mark. The amount does not move and no change
                    # row is written (nothing changed).
                    line_obj.write({'amount': new_value})
            else:
                line_obj = self.env['hr.contract.advantage'].create({
                    'contract_id': contract.id,
                    'advantage_template_id': template.id,
                    'amount': new_value,
                })
                line_map[code] = line_obj
                self._log_contract_component_change(
                    contract, template, 0.0, new_value, source,
                    notes='Created contract component'
                )

        # Ensure latest contract component values are visible for downstream computations.
        if hasattr(contract, 'invalidate_recordset'):
            contract.invalidate_recordset()
        else:
            contract.invalidate_cache(['advantages_ids'])

        return contract

    def _log(self, message):
        """Add message to processing log"""
        timestamp = fields.Datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        log_entry = "[%s] %s" % (timestamp, message)

        if self.processing_log:
            self.processing_log = self.processing_log + "\n" + log_entry
        else:
            self.processing_log = log_entry

        _logger.info("Import Batch %s: %s", self.name, message)

    def action_cancel(self):
        """Cancel the batch"""
        self.state = 'cancelled'
        self._log("Batch cancelled")

    def action_reset_to_draft(self):
        """Reset batch to draft state"""
        self.state = 'draft'
        self.import_line_ids.write({'state': 'draft', 'employee_id': False, 'payslip_id': False})
        self._log("Reset to draft")

    def action_view_created_employees(self):
        """View created employees"""
        return {
            'type': 'ir.actions.act_window',
            'name': _('Created Employees'),
            'res_model': 'hr.employee',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.created_employee_ids.ids)],
        }

    def action_view_created_payslips(self):
        """View created payslips"""
        return {
            'type': 'ir.actions.act_window',
            'name': _('Created Payslips'),
            'res_model': 'hr.payslip',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.created_payslip_ids.ids)],
        }

    def action_open_payslip_run(self):
        self.ensure_one()
        if not self.payslip_run_id:
            return False
        view = self.env.ref('om_hr_payroll.hr_payslip_run_form', raise_if_not_found=False)
        action = {
            'type': 'ir.actions.act_window',
            'name': _('Payslip Run'),
            'res_model': 'hr.payslip.run',
            'view_mode': 'form',
            'res_id': self.payslip_run_id.id,
            'target': 'current',
        }
        if view:
            action['views'] = [(view.id, 'form')]
        return action
