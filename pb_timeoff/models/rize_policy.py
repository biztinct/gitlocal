# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""Versioned absence policy over native allocations and requests.

Policy postings are an audit trail, not another leave balance. There is no
scheduled or automatic data migration: Rize editions are seeded explicitly,
then employees and leave types are assigned after reviewed cutover.
"""
import calendar
import json
import math
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

MANAGER = 'hr_holidays.group_hr_holidays_manager'
# LEAVEFIX ruling A15 (owner, 2026-12-01): an HR manager may change leave
# policies exactly like a Time Off administrator, and nothing else.
HR_MANAGER = 'hr.group_hr_manager'
CATEGORIES = [
    ('annual', 'Annual / privilege'), ('wellness', 'Sick / wellness'),
    ('hospitalization', 'Hospitalization'), ('maternity', 'Maternity'),
    ('paternity', 'Paternity'), ('miscarriage', 'Miscarriage'),
    ('adoption', 'Adoption'), ('childcare', 'Childcare'),
    ('bereavement', 'Bereavement'), ('marriage', 'Marriage'),
    ('menstrual', 'Menstrual'), ('child_marriage', "Child's marriage"),
    ('family_death', 'Family death'), ('household_death', 'Household death'),
    ('baptism', 'Child baptism / khitan'), ('surrogacy', 'Surrogacy'),
    ('unpaid', 'Unpaid absence'),
]
TREATMENTS = [('unconfigured', 'Needs pay review'), ('paid', 'Paid'),
              ('unpaid', 'Unpaid'), ('partial', 'Partially paid')]
FUNDING = [('unconfigured', 'Needs funding review'), ('employer', 'Employer'),
           ('external', 'External benefit'), ('mixed', 'Employer and external'),
           ('none', 'No pay')]


def _number(value):
    """10.0 -> '10', 7.5 -> '7.5': a policy number as people read it."""
    return ('%.2f' % value).rstrip('0').rstrip('.')


def _manager(env):
    if not env.is_superuser() and not env.user.has_group(MANAGER):
        raise AccessError(_('Only a Time Off administrator can change policy or post entitlements.'))


def _policy_editor(env):
    """Who may create, edit, publish, date or delete a leave policy and its lines.

    Only the policy and line CRUD paths use this gate. Postings, exit
    assessments, operations and exceptions stay behind `_manager`.
    """
    if not env.is_superuser() and not env.user.has_group(MANAGER) and not env.user.has_group(HR_MANAGER):
        raise AccessError(_('Only an HR manager or a leave administrator can change leave policies.'))


def _classification(treatment, fraction, funding, employer_fraction, policy_id=False, rule_id=False):
    result = {'treatment': treatment, 'fraction': 0.0, 'employer_fraction': 0.0,
              'funding': funding, 'policy_id': policy_id, 'rule_id': rule_id, 'error': False}
    if treatment == 'unconfigured' or funding == 'unconfigured':
        result['error'] = _('Leave payment or funding is not configured.')
        return result
    if treatment == 'unpaid':
        fraction = 0.0
    elif treatment == 'paid':
        fraction = 1.0
    if not math.isfinite(fraction) or not 0 <= fraction <= 1:
        result['error'] = _('Leave paid fraction must be between zero and one.')
        return result
    if funding == 'employer':
        employer_fraction = fraction
    elif funding in ('external', 'none'):
        employer_fraction = 0.0
    if not math.isfinite(employer_fraction) or not 0 <= employer_fraction <= fraction:
        result['error'] = _('Employer continuation cannot exceed the leave paid fraction.')
        return result
    if (treatment == 'unpaid') != (funding == 'none'):
        result['error'] = _('Unpaid leave must use No pay funding; paid leave needs a funding source.')
        return result
    result.update(fraction=employer_fraction, employer_fraction=employer_fraction,
                  entitlement_fraction=fraction)
    return result


class LeavePolicyEdition(models.Model):
    _name = 'pb.leave.policy.edition'
    _description = 'Effective absence policy edition'
    _order = 'effective_from desc, id desc'

    name = fields.Char(required=True)
    code = fields.Char(required=True, default='ABSENCE', index=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company, index=True)
    country_id = fields.Many2one('res.country', required=True)
    effective_from = fields.Date(required=True)
    effective_to = fields.Date()
    source_effective_date = fields.Date(help='Date stated by the source policy, separate from system activation.')
    source_reference = fields.Char(required=True)
    state = fields.Selection([('draft', 'Draft'), ('published', 'Published')], default='draft', required=True)
    rule_ids = fields.One2many('pb.leave.policy.rule', 'edition_id', copy=True)
    full_time_only = fields.Boolean(default=True)
    annual_days = fields.Float(string='Annual grant (days)', default=20)
    carry_basis = fields.Selection([
        ('fixed', 'Fixed limit'), ('service', 'Per calendar year of service')],
        string='Carry limit', default='fixed', required=True,
        help='Service increases at each January opening after the joining year.')
    opening_cap = fields.Float(string='Opening balance limit (days)',
        help='Maximum grant plus carry. The full annual grant is reserved first. Enter 0 for no limit.')
    month_cutoff = fields.Integer(string='Mid-month cutoff', default=15,
        help='A joiner starting on or before this day earns the whole month. A later start earns half.')
    exit_proration = fields.Selection([('review', 'Review partial months'), ('half_month', 'Half-month cutoff')],
        string='Leaving month', default='review', required=True,
        help='With the cutoff, service through the cutoff earns half a month. Later exits earn the full month. '
             'Only the portion worked in the joining year counts.')
    carry_example = fields.Char(compute='_compute_carry_example', string='Maximum carry (days)')
    carry_cap = fields.Float(string='Carry allowance (days)', default=8,
        help='The fixed limit or the number of days allowed per calendar year of service.')
    exit_divisor = fields.Float(default=30)
    exit_cashout_cap = fields.Float(default=60)
    joiner_proration = fields.Selection([
        ('review', 'HR review required'), ('daily', 'Calendar-day proportion'),
        ('monthly', 'Whole calendar months only'), ('half_month', 'Half-month cutoff')], default='review', required=True, string='Joining month')
    workflow_mode = fields.Selection([
        ('email_form', 'Manager email and completed leave form'),
        ('portal', 'Policy-owner-approved portal equivalent')], default='email_form', required=True)
    workflow_authority_ref = fields.Char()
    # The ORM fills a new column with this default on every existing row
    # (`_init_column`, raw SQL), so published rows keep today's 10 without a
    # write. 0 means a long annual request never asks for notice evidence.
    notice_from_days = fields.Float(string='Notice needed from (days)', default=10,
        help='An annual leave request of this many days or more needs the advance notice on record. 0 = never.')
    interpretation_notes = fields.Text()
    overtime_policy_enabled = fields.Boolean(string='Enforce policy overtime controls')
    overtime_monthly_limit = fields.Float(default=40)
    overtime_annual_limit = fields.Float(default=200)
    overtime_extended_limit_authority = fields.Char(string='Annual-limit exception authority',
        help='Required evidence of eligible industry treatment before using the 300-hour annual limit.')

    def _carry_limit(self, service_years):
        self.ensure_one()
        limit = self.carry_cap * (max(0, service_years) if self.carry_basis == 'service' else 1)
        return min(limit, max(0, self.opening_cap - self.annual_days)) if self.opening_cap else limit

    @api.depends('carry_basis', 'carry_cap', 'annual_days', 'opening_cap')
    def _compute_carry_example(self):
        for policy in self:
            policy.carry_example = _('Years 1–4: %(one)g · %(two)g · %(three)g · %(four)g',
                one=policy._carry_limit(1), two=policy._carry_limit(2),
                three=policy._carry_limit(3), four=policy._carry_limit(4))

    def _carry_start(self, employee, employment_start=None):
        if self.carry_basis == 'service' and not employment_start:
            for field_name in ('date_of_joining', 'first_contract_date'):
                if field_name in employee._fields and employee.sudo()[field_name]:
                    employment_start = employee.sudo()[field_name]
                    break
            if not employment_start:
                raise ValidationError(_('Add the employee’s joining date to calculate the service limit.'))
        return fields.Date.to_date(employment_start)

    def _half_months(self, start, end, is_exit=False):
        # Coordinates are months since 1 January, measured in half months.
        begin = start.month - 1 + (0.5 if start.day > self.month_cutoff else 0)
        finish = end.month - (0.5 if is_exit and end.day <= self.month_cutoff else 0)
        return finish - begin

    def _joiner_days(self, employment_start, year):
        """Days earned by a joiner, or None if HR must review the amount."""
        start, end = date(year, 1, 1), date(year, 12, 31)
        if employment_start <= start:
            return self.annual_days
        if self.joiner_proration == 'daily':
            return self.annual_days * (((end - employment_start).days + 1) / ((end - start).days + 1))
        if self.joiner_proration == 'half_month':
            return self.annual_days * (self._half_months(employment_start, end) / 12)
        if self.joiner_proration == 'monthly' and employment_start.day == 1:
            return self.annual_days * ((13 - employment_start.month) / 12)
        return None

    round_exit_days = fields.Boolean(string='Round earned leave to two decimals at exit')

    def _exit_days(self, months):
        from odoo.tools.float_utils import float_round
        days = months / 12 * self.annual_days
        return float_round(days, precision_digits=2) if self.round_exit_days else days

    def _exit_months(self, start, end):
        """Months earned by a leaver, or None if HR must review a part month."""
        if self.exit_proration == 'half_month':
            return self._half_months(start, end, is_exit=True)
        if start.day == 1 and end.day == calendar.monthrange(end.year, end.month)[1]:
            return end.month - start.month + 1
        return None

    @api.constrains('overtime_policy_enabled', 'overtime_monthly_limit', 'overtime_annual_limit',
                    'overtime_extended_limit_authority')
    def _check_overtime_policy(self):
        for row in self.filtered('overtime_policy_enabled'):
            if (not math.isfinite(row.overtime_monthly_limit) or not 0 < row.overtime_monthly_limit <= 40
                    or row.overtime_annual_limit not in (200, 300)):
                raise ValidationError(_('Policy overtime requires a monthly limit up to 40 and an annual limit of 200 or 300 hours.'))
            if row.overtime_annual_limit == 300 and not row.overtime_extended_limit_authority:
                raise ValidationError(_('Record verified industry authority before enabling the 300-hour annual limit.'))
    published_by = fields.Many2one('res.users', readonly=True, copy=False)
    published_at = fields.Datetime(readonly=True, copy=False)

    _version_unique = models.Constraint('unique(code, company_id, country_id, effective_from)',
                                       'A policy edition already starts on this date.')

    @api.constrains('effective_from', 'effective_to', 'annual_days', 'carry_cap', 'exit_divisor', 'exit_cashout_cap', 'state',
                    'opening_cap', 'month_cutoff', 'joiner_proration', 'exit_proration', 'notice_from_days')
    def _check_policy(self):
        for row in self:
            if row.effective_to and row.effective_to < row.effective_from:
                raise ValidationError(_('Policy end must not precede its start.'))
            if not math.isfinite(row.notice_from_days) or row.notice_from_days < 0:
                raise ValidationError(_('Notice days must be zero or more.'))
            if any(not math.isfinite(v) or v < 0 for v in
                   (row.annual_days, row.carry_cap, row.exit_cashout_cap)) or not math.isfinite(row.exit_divisor) or row.exit_divisor <= 0:
                raise ValidationError(_('Entitlements and caps must be non-negative; the exit divisor must be positive.'))
            if not math.isfinite(row.opening_cap) or row.opening_cap < 0 or (row.opening_cap and row.opening_cap < row.annual_days):
                raise ValidationError(_('The opening balance limit must cover the annual grant. Use 0 for no limit.'))
            if 'half_month' in (row.joiner_proration, row.exit_proration) and not 1 <= row.month_cutoff <= 27:
                raise ValidationError(_('Choose a cutoff from 1 to 27 so every month has two parts.'))
            if row.state == 'published':
                others = self.search([
                    ('id', '!=', row.id), ('code', '=', row.code), ('company_id', '=', row.company_id.id),
                    ('country_id', '=', row.country_id.id), ('state', '=', 'published'),
                    ('effective_from', '<=', row.effective_to or date.max),
                    '|', ('effective_to', '=', False), ('effective_to', '>=', row.effective_from)])
                if others:
                    raise ValidationError(_('Published policy editions must not overlap.'))

    def write(self, vals):
        _policy_editor(self.env)
        if self.filtered(lambda p: p.state == 'published'):
            # Closing an edition prospectively permits its successor without rewriting rules.
            if set(vals) != {'effective_to'} or not vals['effective_to']:
                raise UserError(_('Published policy rules are frozen. Create a new edition.'))
            if fields.Date.to_date(vals['effective_to']) < fields.Date.today():
                raise UserError(_('A published edition cannot be closed retrospectively.'))
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        _policy_editor(self.env)
        if any(v.get('state', 'draft') != 'draft' for v in vals_list):
            raise UserError(_('Create a draft edition, then publish it.'))
        return super().create(vals_list)

    def unlink(self):
        _policy_editor(self.env)
        if self.filtered(lambda p: p.state == 'published'):
            raise UserError(_('Published policy editions cannot be deleted.'))
        return super().unlink()

    def copy(self, default=None):
        self.ensure_one()
        values = {'state': 'draft', 'effective_from': max(fields.Date.today(), self.effective_from) + timedelta(days=1),
                  'effective_to': False, 'name': self.name + _(' (revision)')}
        values.update(default or {})
        return super().copy(values)

    def action_new_edition(self):
        """A visible route to the existing immutable-edition workflow."""
        self.ensure_one()
        _policy_editor(self.env)
        draft = self.copy()
        return {'type': 'ir.actions.act_window', 'name': _('New policy edition'),
                'res_model': self._name, 'res_id': draft.id,
                'views': [(False, 'form')], 'target': 'current'}

    def action_publish(self):
        _policy_editor(self.env)
        for row in self:
            self.env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',
                                ['pb.leave.edition:%s:%s:%s' % (row.company_id.id, row.country_id.id, row.code)])
            if row.state == 'published':
                continue
            if not row.rule_ids:
                raise UserError(_('Add policy rules before publishing.'))
            if row.workflow_mode == 'portal' and not row.workflow_authority_ref:
                raise UserError(_('Record the policy owner approval for replacing email and form steps.'))
            row.write({'state': 'published', 'published_by': self.env.uid,
                       'published_at': fields.Datetime.now()})
            row._pb_relink_waiting()
        return True

    def _pb_relink_waiting(self):
        """LEAVEUNIFY: leave still waiting for approval whose first day falls
        in this version follows this version's rules (the first day of leave
        decides which rules apply). Approved leave is never touched."""
        self.ensure_one()
        waiting = self.env['hr.leave'].sudo().search([
            ('state', 'in', ('confirm', 'validate1')),
            ('employee_id.company_id', '=', self.company_id.id),
            ('pb_policy_rule_id.edition_id.code', '=', self.code),
            ('pb_policy_rule_id.edition_id.country_id', '=', self.country_id.id),
            ('request_date_from', '>=', self.effective_from),
        ] + ([('request_date_from', '<=', self.effective_to)] if self.effective_to else []))
        waiting._pb_follow_policy_version()

    def _rule_for(self, category):
        self.ensure_one()
        return self.rule_ids.filtered(lambda r: r.category == category)[:1]

    @api.model
    def _seed_rize_policy(self, company_id, country_code, effective_from, leave_type_ids_by_category=None):
        """Explicit Rize migration hook, never loaded through global XML data.

        Existing leave types can be bound explicitly. No historical requests,
        employee assignments, balances or allocations are changed by this hook.
        """
        _manager(self.env)
        if self.env.cr.dbname != 'rize':
            raise UserError(_('Rize policy seeding is restricted to the rize database.'))
        country_code = str(country_code).upper()
        if country_code not in ('VN', 'IN', 'SG', 'ID'):
            raise ValidationError(_('Unsupported Rize country.'))
        start = fields.Date.to_date(effective_from)
        if not start or start < fields.Date.today():
            raise UserError(_('Rize activation must be today or a future date. Historical balances require separate reconciliation.'))
        company = self.env['res.company'].browse(company_id).exists()
        company.check_access('write')
        country = self.env['res.country'].search([('code', '=', country_code)], limit=1)
        existing = self.search([('code', '=', 'RIZE_TIMEOFF'), ('company_id', '=', company.id),
                                ('country_id', '=', country.id), ('effective_from', '=', start)], limit=1)
        if existing:
            existing._bind_policy_types(leave_type_ids_by_category or {})
            return existing
        edition = self.create({
            'name': 'Rize %s · Policy 1.0 · activation %s' % (country_code, start),
            'code': 'RIZE_TIMEOFF', 'company_id': company.id, 'country_id': country.id,
            'effective_from': start, 'source_effective_date': '2025-01-01',
            'source_reference': 'RIZE/Rize _ Time Off Policy.pdf · v1.0 · detailed clauses prevail',
            'carry_cap': 6 if country_code == 'ID' else 8,
            'overtime_policy_enabled': country_code == 'VN',
            'interpretation_notes': 'Literal supplied policy. No automatic statutory substitution. '
                'HR review: maternity/PL interaction, Indonesian bereavement overlap, new-joiner proration scope, '
                'partial-month exit proration, and benefit payment/funding. Indonesia Act reference includes Law4/2024.'})
        definitions = [
            ('annual', 20, 'working', 'year', 'paid', 'employer', '', 10),
            ('wellness', {'VN': 10, 'IN': 12, 'SG': 14, 'ID': 0}[country_code], 'working', 'year', 'paid', 'employer', '', 0),
            ('maternity', {'VN': 6, 'IN': 182, 'SG': 112, 'ID': 3}[country_code],
             'months' if country_code in ('VN', 'ID') else 'calendar', 'event', 'unconfigured', 'unconfigured', '', 0),
            ('paternity', 14, 'calendar', 'event', 'unconfigured', 'unconfigured', '', 0),
            ('miscarriage', 42 if country_code == 'IN' else 45, 'calendar', 'event',
             'paid' if country_code in ('IN', 'ID') else 'unconfigured',
             'employer' if country_code in ('IN', 'ID') else 'unconfigured',
             '', 0),
            ('bereavement', 3, 'working', 'event', 'unconfigured', 'unconfigured',
             'Indonesia general and specific bereavement clauses conflict.' if country_code == 'ID' else '', 0),
            ('marriage', 3, 'working', 'year', 'unconfigured', 'unconfigured', '', 0),
            ('unpaid', 0, 'working', 'event', 'unpaid', 'none', '', 0),
        ]
        if country_code == 'SG':
            definitions += [('hospitalization', 60, 'working', 'year', 'paid', 'employer',
                             'HR must settle the outpatient/hospitalization shared cap.', 0),
                            ('childcare', 6, 'working', 'year', 'unconfigured', 'unconfigured', '', 0)]
        if country_code in ('SG', 'IN'):
            definitions += [('adoption', 84, 'calendar', 'event', 'unconfigured', 'unconfigured', '', 0)]
        if country_code == 'IN':
            definitions += [('surrogacy', 84, 'calendar', 'event', 'unconfigured', 'unconfigured', '', 0)]
        if country_code == 'ID':
            definitions += [(c, n, 'working', 'event', 'unconfigured', 'unconfigured', note, 0) for c, n, note in [
                ('menstrual', 2, 'The policy does not state the recurrence period.'),
                ('child_marriage', 2, ''), ('family_death', 2, 'General bereavement overlaps this event.'),
                ('household_death', 1, 'General bereavement overlaps this event.'), ('baptism', 2, '')]]
        labels = dict(CATEGORIES)
        for category, quantity, counting, period, pay, funding, review, maximum in definitions:
            self.env['pb.leave.policy.rule'].create({
                'edition_id': edition.id, 'name': labels[category], 'category': category,
                'quantity': quantity, 'counting': counting, 'limit_period': period,
                'pay_treatment': pay, 'paid_fraction': 0 if pay == 'unpaid' else 1,
                'pay_funding': funding, 'review_reason': review, 'max_request_days': maximum,
                'medical_after_days': 3 if category in ('wellness', 'hospitalization') else 0,
                'event_evidence_required': category not in ('annual', 'wellness', 'unpaid', 'hospitalization'),
                'source_pages': '5–8' if category == 'annual' else '8–12',
            })
        edition._bind_policy_types(leave_type_ids_by_category or {})
        edition.action_publish()
        return edition

    def _bind_policy_types(self, mappings):
        _manager(self.env)
        self.ensure_one()
        for category, leave_type_id in mappings.items():
            rule = self._rule_for(category)
            if not rule:
                raise ValidationError(_('No Rize rule exists for category %s.', category))
            leave_type = self.env['hr.leave.type'].browse(leave_type_id).exists()
            if len(leave_type) != 1 or (leave_type.company_id and leave_type.company_id != self.company_id):
                raise ValidationError(_('The mapped leave type belongs to another company.'))
            if leave_type.pb_policy_country_id and leave_type.pb_policy_country_id != self.country_id:
                raise ValidationError(_('The mapped leave type belongs to another employment country.'))
            leave_type.write({'pb_policy_category': category, 'pb_pay_treatment': rule.pay_treatment,
                              'pb_paid_fraction': rule.paid_fraction, 'pb_pay_funding': rule.pay_funding,
                              'pb_policy_country_id': self.country_id.id})

    def post_annual_credit(self, employee_id, leave_type_id, year, employment_start,
                           reviewed_days=None, review_reference=None):
        """Grant native annual allocation once, never backfill an incomplete year."""
        _manager(self.env)
        self.ensure_one()
        employee, leave_type = self._posting_subject(employee_id, leave_type_id)
        year = int(year)
        start, end = date(year, 1, 1), date(year, 12, 31)
        employment_start = fields.Date.to_date(employment_start)
        if not employment_start or employment_start > end:
            raise UserError(_('A verified employment episode start within or before the year is required.'))
        credit_start = max(start, employment_start)
        if credit_start < self.effective_from:
            raise UserError(_('This year predates policy activation. Import reviewed opening balances instead.'))
        if self.effective_to and credit_start > self.effective_to:
            raise UserError(_('Select the policy edition effective on the annual credit date.'))
        days = self._joiner_days(employment_start, year)
        if days is None:
            if reviewed_days is None or not review_reference:
                raise UserError(_('New-joiner proration needs HR-reviewed days and an evidence reference.'))
            days = float(reviewed_days)
        if not math.isfinite(days) or not 0 < days <= self.annual_days:
            raise ValidationError(_('Reviewed annual credit must be positive and within the annual entitlement.'))
        # An existing native allocation must be reconciled, never credited twice.
        key = '%s:%s:%s:annual' % (employee.id, leave_type.id, year)
        existing = self._lock_posting(key)
        if existing:
            return existing
        overlapping = self.env['hr.leave.allocation'].search([
            ('employee_id', '=', employee.id), ('holiday_status_id', '=', leave_type.id),
            ('state', '!=', 'refuse'), ('date_from', '<=', end),
            '|', ('date_to', '=', False), ('date_to', '>=', credit_start)])
        if overlapping.filtered(lambda a: not a.pb_policy_posting_id or a.pb_policy_posting_id.kind != 'carry'):
            raise UserError(_('Existing annual allocations overlap this year. Reconcile them before granting another credit.'))
        return self._create_posting(employee, leave_type, year, 'annual', key, days, credit_start, end,
                                    review_reference=review_reference or 'Policy annual entitlement')

    def _posting_subject(self, employee_id, leave_type_id):
        if self.state != 'published':
            raise UserError(_('Publish the edition first.'))
        employee = self.env['hr.employee'].browse(employee_id).exists()
        leave_type = self.env['hr.leave.type'].browse(leave_type_id).exists()
        employee.check_access('write')
        leave_type.check_access('write')
        self.env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',
                            ['pb.leave.balance:%s:%s' % (employee.id, leave_type.id)])
        self.env.cr.execute('SELECT id FROM hr_leave_allocation WHERE employee_id=%s AND holiday_status_id=%s ORDER BY id FOR UPDATE',
                            [employee.id, leave_type.id])
        if employee.company_id != self.company_id or (leave_type.company_id and leave_type.company_id != self.company_id):
            raise ValidationError(_('Policy, employee and leave type must belong to the same company.'))
        if leave_type.pb_policy_country_id and leave_type.pb_policy_country_id != self.country_id:
            raise ValidationError(_('The native leave type belongs to another employment country.'))
        assigned = employee.sudo().pb_leave_policy_id
        if not assigned or assigned.code != self.code or assigned.country_id != self.country_id:
            raise ValidationError(_('Assign the employee to this policy family and employment country first.'))
        if self.full_time_only and not employee.sudo().pb_policy_full_time_confirmed:
            raise UserError(_('Verify full-time eligibility before posting an entitlement.'))
        if leave_type.pb_policy_category != 'annual' or not leave_type.requires_allocation or leave_type.request_unit == 'hour':
            raise ValidationError(_('Use an annual leave type with native allocations counted in days.'))
        return employee, leave_type

    def _lock_posting(self, key):
        self.env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', ['pb.leave.policy:' + key])
        return self.env['pb.leave.policy.posting'].search([('posting_key', '=', key)], limit=1)

    def _create_posting(self, employee, leave_type, year, kind, key, days, start, end,
                        source_days=0, lapsed_days=0, review_reference=None, source_allocations=None, service_start=None):
        posting = self.env['pb.leave.policy.posting'].create({
            'edition_id': self.id, 'employee_id': employee.id, 'leave_type_id': leave_type.id,
            'year': year, 'kind': kind, 'posting_key': key, 'days': days,
            'source_days': source_days, 'lapsed_days': lapsed_days, 'service_start': service_start,
            'review_reference': review_reference,
            'source_allocation_ids': [(6, 0, (source_allocations or self.env['hr.leave.allocation']).ids)]})
        if days > 0:
            allocation = self.env['hr.leave.allocation'].create({
                'name': '%s · %s · %s' % (self.name, kind, year),
                'employee_id': employee.id, 'holiday_status_id': leave_type.id,
                'allocation_type': 'regular', 'number_of_days': days,
                'date_from': start, 'date_to': end, 'pb_policy_posting_id': posting.id})
            if allocation.state != 'validate':
                allocation.action_approve()
            posting.allocation_id = allocation
        return posting

    def post_opening_balance(self, employee_id, leave_type_id, cutover_date, available_days,
                             carried_days, taken_year_to_date, review_reference, employment_start=None):
        """Explicit reviewed cutover; native allocations remain the only balance."""
        _manager(self.env)
        self.ensure_one()
        employee, leave_type = self._posting_subject(employee_id, leave_type_id)
        cutover = fields.Date.to_date(cutover_date)
        values = [float(v) for v in (available_days, carried_days, taken_year_to_date)]
        if (not review_reference or not cutover or cutover < self.effective_from
                or (self.effective_to and cutover > self.effective_to)):
            raise UserError(_('Opening balances require a reviewed reference and an active cutover date.'))
        service_start = self._carry_start(employee, employment_start)
        if service_start and service_start > cutover:
            raise ValidationError(_('Service must start on or before the balance date.'))
        limit = self._carry_limit(cutover.year - service_start.year if service_start else 0)
        if self.opening_cap and values[0] > self.opening_cap:
            raise ValidationError(_('Available days exceed the opening balance limit.'))
        if any(not math.isfinite(v) or v < 0 for v in values) or values[1] > limit:
            raise ValidationError(_('Opening quantities must be non-negative and carried leave within the policy cap.'))
        key = '%s:%s:%s:opening' % (employee.id, leave_type.id, cutover.year)
        existing = self._lock_posting(key)
        if existing:
            return existing
        if self.env['hr.leave.allocation'].search_count([
                ('employee_id', '=', employee.id), ('holiday_status_id', '=', leave_type.id),
                ('state', '!=', 'refuse'), ('date_from', '<=', date(cutover.year, 12, 31)),
                '|', ('date_to', '=', False), ('date_to', '>=', cutover)]):
            raise UserError(_('Existing allocations overlap cutover. Reconcile their validity before importing an opening balance.'))
        posting = self._create_posting(employee, leave_type, cutover.year, 'opening', key, values[0],
                                       cutover, date(cutover.year, 12, 31), review_reference=review_reference,
                                       service_start=service_start)
        # Internal initialization only, never a mutable second balance.
        super(LeavePolicyPosting, posting).write({'opening_carried_days': values[1],
                                                  'opening_taken_days': values[2], 'cutover_date': cutover})
        return posting

    def _has_reviewed_zero_close(self, employee, leave_type, prior):
        """An explicit reviewed zero through December is distinct from a missing grant."""
        return bool(self.env['pb.leave.policy.posting'].search_count([
            ('employee_id', '=', employee.id), ('leave_type_id', '=', leave_type.id),
            ('year', '=', prior.year), ('days', '=', 0), ('allocation_id', '=', False),
            '|', '&', ('kind', '=', 'opening'), ('cutover_date', '!=', False),
                 '&', ('kind', '=', 'annual'), ('posting_key', '=like', '%:through-dec31'),
            ('review_reference', '!=', False), ('edition_id.code', '=', self.code),
            ('edition_id.country_id', '=', self.country_id.id)]))

    def _closing_usage(self, employee, leave_type, prior):
        # Core's ignore_future compares a timestamp with midnight. Use the
        # requested local date so a shift starting on 31 December counts too.
        future = self.env['hr.leave'].sudo().search([
            ('employee_id', '=', employee.id), ('holiday_status_id', '=', leave_type.id),
            ('request_date_from', '>', prior),
            ('state', 'in', ['confirm', 'validate1', 'validate'])])
        usage = employee.sudo().with_context(ignored_leave_ids=future.ids)._get_consumed_leaves(
            leave_type.sudo(), target_date=prior, ignore_future=False)[0]
        return usage.get(employee, {}).get(leave_type, {})

    def post_rollover(self, employee_id, leave_type_id, year, review_reference, employment_start=None):
        """Expire the managed prior cycle and replace its unused balance once.

        No arbitrary legacy allocations are changed. The audit posting records
        forfeiture; native dated allocations remain the sole balance engine.
        """
        _manager(self.env)
        self.ensure_one()
        employee, leave_type = self._posting_subject(employee_id, leave_type_id)
        start, prior = date(int(year), 1, 1), date(int(year) - 1, 12, 31)
        if (not review_reference or start < self.effective_from
                or (self.effective_to and start > self.effective_to)):
            raise UserError(_('Rollover requires a reviewed reference and an active policy date.'))
        key = '%s:%s:%s:carry' % (employee.id, leave_type.id, year)
        existing = self._lock_posting(key)
        if existing:
            # A reviewed correction supersedes the original immutable record.
            return existing.search([('employee_id', '=', employee.id), ('leave_type_id', '=', leave_type.id),
                                    ('year', '=', int(year)), ('kind', '=', 'carry')], order='id desc', limit=1)
        if self.env['pb.leave.policy.posting'].search_count([
                ('employee_id', '=', employee.id), ('leave_type_id', '=', leave_type.id),
                ('year', '=', int(year)), ('kind', '=', 'opening')]):
            raise UserError(_('This year already has a reviewed opening balance that includes carry.'))
        pending = self.env['hr.leave'].search_count([
            ('employee_id', '=', employee.id), ('holiday_status_id', '=', leave_type.id),
            ('state', 'in', ('confirm', 'validate1')), ('request_date_from', '<=', prior)])
        if pending:
            raise UserError(_('Resolve prior-year pending leave before rollover.'))
        allocations = self.env['hr.leave.allocation'].search([
            ('employee_id', '=', employee.id), ('holiday_status_id', '=', leave_type.id),
            ('state', '=', 'validate'), ('date_from', '<=', prior),
            '|', ('date_to', '=', False), ('date_to', '>=', prior)])
        reviewed = self._reviewed_close(employee, leave_type, int(year))
        if reviewed and allocations:
            raise UserError(_('Reconcile the imported closing balance with the existing grants first.'))
        if ((not allocations and not reviewed and not self._has_reviewed_zero_close(employee, leave_type, prior))
                or any(not a.pb_policy_posting_id or a.date_to != prior
                       or a.allocation_type != 'regular' for a in allocations)):
            raise UserError(_('Rollover requires reconciled policy-managed allocations ending on 31 December. Import opening balances for legacy records.'))
        if self.env['hr.leave'].search_count([
            ('employee_id', '=', employee.id), ('holiday_status_id', '=', leave_type.id),
            ('state', 'in', ('confirm', 'validate1', 'validate')),
            ('request_date_from', '<=', prior), ('request_date_to', '>=', start)]):
            raise UserError(_('Split and reconcile cross-year requests before rollover.'))
        values = self._closing_usage(employee, leave_type, prior)
        remaining = sum(max(0, values.get(a, {}).get('remaining_leaves', 0)) for a in allocations)
        service_start = self._carry_start(employee, employment_start)
        if service_start and service_start > start:
            raise ValidationError(_('Service must start on or before the January opening.'))
        limit = self._carry_limit(start.year - service_start.year if service_start else 0)
        if reviewed:
            reviewed._check_source(self, service_start)
            remaining = reviewed.closing
        carried = min(limit, remaining)
        plan = self.env['pb.leave.policy.year.opening']._planning(self.company_id, int(year))
        expiry = fields.Date.to_date(plan['expires']) if plan['enabled'] else date(int(year), 12, 31)
        return self._create_posting(employee, leave_type, int(year), 'carry', key, carried, start,
                                    expiry, source_days=remaining,
                                    lapsed_days=remaining - carried, review_reference=review_reference,
                                    source_allocations=allocations, service_start=service_start)

    def assess_exit(self, employee_id, leave_type_id, exit_date, employment_start, gross_salary,
                    reviewed_months=None, review_reference=None):
        """Read-only earned/bookable settlement assessment; no payment or debit."""
        _manager(self.env)
        self.ensure_one()
        employee, leave_type = self._posting_subject(employee_id, leave_type_id)
        end = fields.Date.to_date(exit_date)
        employment_start = fields.Date.to_date(employment_start)
        if not end or not employment_start:
            raise UserError(_('Verified employment start and exit dates are required.'))
        start = max(employment_start, date(end.year, 1, 1))
        if end < self.effective_from or (self.effective_to and end > self.effective_to) or end < start:
            raise UserError(_('Exit assessment dates are outside this policy or employment episode.'))
        if self.env['pb.leave.policy.settlement'].search_count([
                ('employee_id', '=', employee.id), ('leave_type_id', '=', leave_type.id),
                ('closed_on', '>=', start), ('closed_on', '<=', end)]):
            raise UserError(_('This employment episode already has a terminal leave settlement. Use its immutable assessment or a reviewed reversal.'))
        salary = float(gross_salary)
        if not math.isfinite(salary) or salary < 0:
            raise ValidationError(_('Gross monthly salary must be finite and non-negative.'))
        months = self._exit_months(start, end)
        if months is None:
            if reviewed_months is not None and review_reference:
                months = float(reviewed_months)
            else:
                raise UserError(_('Partial-month exit proration needs HR-reviewed months and a reference.'))
        if not math.isfinite(months) or not 0 <= months <= 12:
            raise ValidationError(_('Reviewed service months must be between zero and twelve.'))
        allocations = self.env['hr.leave.allocation'].search([
            ('employee_id', '=', employee.id), ('holiday_status_id', '=', leave_type.id),
            ('state', '=', 'validate'), ('date_from', '<=', end),
            '|', ('date_to', '=', False), ('date_to', '>=', date(end.year, 1, 1))])
        if not allocations or any(not a.pb_policy_posting_id for a in allocations):
            raise UserError(_('Legacy balances must be reconciled before exit assessment.'))
        opening = self.env['pb.leave.policy.posting'].search([
            ('employee_id', '=', employee.id), ('leave_type_id', '=', leave_type.id),
            ('year', '=', end.year), ('kind', '=', 'opening')], limit=1)
        carry = (opening.opening_carried_days if opening else 0) + sum(a.number_of_days for a in allocations
                    if a.pb_policy_posting_id.kind == 'carry' and a.pb_policy_posting_id.year == end.year)
        leaves = self.env['hr.leave'].search([
            ('employee_id', '=', employee.id), ('holiday_status_id', '=', leave_type.id),
            ('state', 'in', ('confirm', 'validate1', 'validate')), ('request_date_from', '<=', end),
            ('request_date_to', '>=', date(end.year, 1, 1))])
        if any(l.state != 'validate' or l.request_date_from < date(end.year, 1, 1) or l.request_date_to > end for l in leaves):
            raise UserError(_('Resolve pending or boundary-spanning leave before settlement.'))
        if opening:
            if leaves.filtered(lambda l: l.request_date_from < opening.cutover_date <= l.request_date_to):
                raise UserError(_('Reconcile leave spanning the opening-balance cutover before settlement.'))
            leaves = leaves.filtered(lambda l: l.request_date_from >= opening.cutover_date)
        taken = sum(leaves.mapped('number_of_days')) + (opening.opening_taken_days if opening else 0)
        earned = self._exit_days(months)
        unused, excess = max(0, earned + carry - taken), max(0, taken - earned - carry)
        cashout = min(self.exit_cashout_cap, unused)
        balance_data = employee._get_consumed_leaves(leave_type, target_date=end, ignore_future=True)[0]
        native = balance_data.get(employee, {}).get(leave_type, {})
        bookable = sum(v.get('remaining_leaves', 0) for a, v in native.items()
                       if a and a.date_from <= end and (not a.date_to or a.date_to >= end))
        if cashout > max(0, bookable) + 0.00001:
            raise UserError(_('Earned cash-out exceeds the native available balance. Reconcile opening balances and prior settlements first.'))
        return {'policy_id': self.id, 'employee_id': employee.id, 'as_of': str(end),
                'bookable_days': bookable, 'earned_days': earned, 'carried_days': carry,
                'taken_days': taken, 'cashout_days': cashout,
                'cashout_amount': salary / self.exit_divisor * cashout,
                'excess_days': excess, 'recovery_amount': salary / self.exit_divisor * excess,
                'gross_salary': salary, 'divisor': self.exit_divisor,
                'review_reference': review_reference or False,
                'assessment_only': True, 'requires_settlement_approval_and_native_balance_debit': True}

    def _settlement_posting(self, period_input):
        return self.env['pb.leave.policy.settlement'].search([
            ('period_input_reference', '=', '%s,%s' % (period_input._name, period_input.id))], limit=1)

    def _consume_exit_settlement(self, employee, leave_type, exit_case, days, period_input):
        return self.post_exit_settlement(employee.id, leave_type.id, exit_case, days, period_input)

    def post_exit_settlement(self, employee_id, leave_type_id, exit_case, days, period_input):
        """Close the settled employment episode atomically with payroll completion.

        Grant quantities remain intact. The audit preserves their original end
        dates; closing them prevents bookings after exit. Native balance reads
        account for terminal cash-out and forfeiture from the closing date.
        """
        _manager(self.env)
        self.ensure_one()
        employee, leave_type = self._posting_subject(employee_id, leave_type_id)
        if (exit_case._name != 'pb.resignation' or exit_case.state != 'approved'
                or exit_case.employee_id != employee or exit_case.company_id != self.company_id
                or not exit_case.approved_lwd):
            raise UserError(_('An approved exit for this employee and company is required.'))
        if (period_input._name != 'hr.payroll.period.input' or period_input.state != 'approved'
                or period_input.employee_id != employee or period_input.company_id != self.company_id
                or not period_input.reserved_payslip_id
                or period_input.settlement_kind not in ('cashout_days', 'cashout_amount', 'recovery_amount')):
            raise UserError(_('Reserve an approved policy settlement input for payroll before closing leave.'))
        if period_input.exit_reference != exit_case or period_input.leave_type_reference != leave_type:
            raise UserError(_('The settlement input must reference this approved exit and annual leave type.'))
        reference = '%s,%s' % (exit_case._name, exit_case.id)
        previous = self.env['pb.leave.policy.settlement'].search([
            ('employee_id', '=', employee.id), ('leave_type_id', '=', leave_type.id),
            ('exit_reference', '=', reference)], limit=1)
        if previous:
            if previous.period_input_reference == '%s,%s' % (period_input._name, period_input.id):
                return previous
            raise UserError(_('The annual leave balance for this exit was already settled by another input.'))
        end = exit_case.approved_lwd
        assessment = self.assess_exit(employee.id, leave_type.id, end,
            period_input.settlement_employment_start, float(period_input.settlement_gross_salary),
            period_input.settlement_months if period_input.settlement_review_months else None,
            period_input.evidence_reference)
        expected_days = assessment['cashout_days']
        if not math.isfinite(float(days)) or abs(float(days) - expected_days) > 0.000001:
            raise UserError(_('The cash-out days changed; review and approve the settlement again.'))
        if period_input.policy_assessment_json != json.dumps(assessment, sort_keys=True, default=str):
            raise UserError(_('The approved policy assessment changed before settlement posting.'))
        allocations = self.env['hr.leave.allocation'].search([
            ('employee_id', '=', employee.id), ('holiday_status_id', '=', leave_type.id),
            ('state', '!=', 'refuse'), '|', ('date_to', '=', False), ('date_to', '>=', end)])
        if any(a.state != 'validate' or not a.pb_policy_posting_id or a.date_from > end for a in allocations):
            raise UserError(_('Reconcile pending, future or unmanaged allocations before terminal leave settlement.'))
        if self.env['hr.leave'].search_count([
                ('employee_id', '=', employee.id), ('holiday_status_id', '=', leave_type.id),
                ('state', 'in', ('confirm', 'validate1', 'validate')), ('request_date_to', '>', end)]):
            raise UserError(_('Cancel or reconcile leave after the approved exit before settling the balance.'))
        balances = employee._get_consumed_leaves(leave_type, target_date=end, ignore_future=True)[0]
        native = balances.get(employee, {}).get(leave_type, {})
        audit = [{'allocation_id': a.id, 'original_days': a.number_of_days,
                  'original_date_from': str(a.date_from), 'original_date_to': str(a.date_to) if a.date_to else False,
                  'available_days': native.get(a, {}).get('remaining_leaves', 0)} for a in allocations]
        for allocation in allocations:
            if allocation.date_to != end:
                # This private, audited operation is the sole permitted validity
                # closure of a managed grant. Original quantities are unchanged.
                super(LeavePolicyAllocation, allocation).write({'date_to': end})
        posting = self.env['pb.leave.policy.settlement']._create_from_payroll({
            'edition_id': self.id, 'employee_id': employee.id, 'leave_type_id': leave_type.id,
            'exit_reference': reference, 'period_input_reference': '%s,%s' % (period_input._name, period_input.id),
            'closed_on': end, 'cashout_days': expected_days,
            'lapsed_days': max(0, assessment['bookable_days'] - expected_days),
            'allocation_ids': [(6, 0, allocations.ids)], 'allocation_audit_json': json.dumps(audit, sort_keys=True),
            'assessment_json': period_input.policy_assessment_json,
            'posted_by': self.env.uid, 'posted_at': fields.Datetime.now()})
        allocations.invalidate_recordset()
        return posting


class LeavePolicyRule(models.Model):
    _name = 'pb.leave.policy.rule'
    _description = 'Absence policy rule'
    _order = 'edition_id, id'

    name = fields.Char(required=True)
    edition_id = fields.Many2one('pb.leave.policy.edition', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='edition_id.company_id', store=True)
    category = fields.Selection(CATEGORIES, required=True)
    quantity = fields.Float(help='Zero means no numerical cap, not zero entitlement.')
    counting = fields.Selection([('working', 'Scheduled working days'), ('calendar', 'Calendar days'),
                                 ('months', 'Calendar months')], default='working', required=True)
    limit_period = fields.Selection([('year', 'Per calendar year'), ('event', 'Per event')], default='event', required=True)
    max_request_days = fields.Float()
    medical_after_days = fields.Float()
    event_evidence_required = fields.Boolean()
    review_reason = fields.Text(help='An unresolved interpretation blocks approval until an authorized exception is recorded.')
    source_pages = fields.Char()
    pay_treatment = fields.Selection(TREATMENTS, default='unconfigured', required=True)
    paid_fraction = fields.Float(default=1)
    pay_funding = fields.Selection(FUNDING, default='unconfigured', required=True)
    employer_paid_fraction = fields.Float(default=0, help='Explicit employer continuation for mixed funding, from 0 to 1.')

    _one_category = models.Constraint('unique(edition_id, category)', 'Only one rule per category and edition is allowed.')

    @api.constrains('quantity', 'paid_fraction', 'employer_paid_fraction', 'max_request_days', 'medical_after_days', 'pay_treatment', 'pay_funding')
    def _check_rule(self):
        for row in self:
            numbers = (row.quantity, row.max_request_days, row.medical_after_days, row.paid_fraction, row.employer_paid_fraction)
            if any(not math.isfinite(v) or v < 0 for v in numbers) or row.paid_fraction > 1 or row.employer_paid_fraction > 1:
                raise ValidationError(_('Rule quantities must be non-negative and pay fractions between zero and one.'))
            if row.pay_treatment != 'unconfigured' and row.pay_funding != 'unconfigured':
                result = row._pay_classification()
                if result['error']:
                    raise ValidationError(result['error'])

    def _pay_classification(self):
        self.ensure_one()
        return _classification(self.pay_treatment, self.paid_fraction, self.pay_funding,
                               self.employer_paid_fraction, self.edition_id.id, self.id)

    def _pb_unit_words(self):
        self.ensure_one()
        return {'working': _('working days'), 'calendar': _('calendar days'),
                'months': _('months')}[self.counting]

    def _pb_days_from(self, amount, start):
        """`amount` of this line's unit as calendar days from `start`.

        Working and calendar lines are already in days. A months line counts
        whole calendar months from the request's first day (`relativedelta`,
        so 31 Jan + 1 month = 28/29 Feb). A part month returns None: HR decides.
        """
        self.ensure_one()
        if self.counting != 'months':
            return amount
        if not float(amount).is_integer():
            return None
        return ((start + relativedelta(months=int(amount))) - start).days

    def _pb_maternity_cap(self, start, surviving_children, children_in_birth):
        """Most calendar days of maternity from `start`, as (cap, hr_decides).

        cap None = no cap (amount 0, as the field help says). hr_decides True =
        the length is a part month, so HR must decide.
        The line's amount and unit set the length. Two country modifiers are
        law, not settings, and stay in code:
        - Vietnam: one more month for each extra child in the same birth.
        - India: 12 weeks (84 days) at most from the third child, i.e. two or
          more surviving children before this birth.
        """
        self.ensure_one()
        code = self.edition_id.country_id.code
        extra_children = max(children_in_birth - 1, 0) if code == 'VN' else 0
        if not self.quantity:
            cap = None
        elif self.counting == 'months':
            # One relativedelta over the whole span: adding the extra months
            # separately can land on a different day after a month end.
            cap = self._pb_days_from(self.quantity + extra_children, start)
            if cap is None:
                return None, True
        else:
            cap = self.quantity
            if extra_children:
                cap += ((start + relativedelta(months=extra_children)) - start).days
        if code == 'IN' and surviving_children >= 2:
            cap = 84 if cap is None else min(cap, 84)
        return cap, False

    @api.model_create_multi
    def create(self, vals_list):
        _policy_editor(self.env)
        editions = self.env['pb.leave.policy.edition'].browse([v['edition_id'] for v in vals_list])
        if editions.filtered(lambda p: p.state == 'published'):
            raise UserError(_('Published policy rules are frozen.'))
        return super().create(vals_list)

    def write(self, vals):
        _policy_editor(self.env)
        if self.edition_id.filtered(lambda p: p.state == 'published'):
            raise UserError(_('Published policy rules are frozen. Create a new edition.'))
        if vals.get('edition_id') and self.env['pb.leave.policy.edition'].browse(vals['edition_id']).state == 'published':
            raise UserError(_('Cannot move a rule into a published edition.'))
        return super().write(vals)

    def unlink(self):
        _policy_editor(self.env)
        if self.edition_id.filtered(lambda p: p.state == 'published'):
            raise UserError(_('Published policy rules cannot be deleted.'))
        return super().unlink()


class LeavePolicyPosting(models.Model):
    _name = 'pb.leave.policy.posting'
    _description = 'Native leave allocation policy audit'
    _order = 'year desc, id desc'

    edition_id = fields.Many2one('pb.leave.policy.edition', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='edition_id.company_id', store=True)
    employee_id = fields.Many2one('hr.employee', required=True, ondelete='restrict', index=True)
    leave_type_id = fields.Many2one('hr.leave.type', required=True, ondelete='restrict')
    year = fields.Integer(required=True)
    kind = fields.Selection([('annual', 'Annual credit'), ('carry', 'Carry and excess lapse'), ('opening', 'Reviewed opening balance')], required=True)
    posting_key = fields.Char(required=True, index=True)
    days = fields.Float(readonly=True)
    service_start = fields.Date(string='Service start used', readonly=True)
    cutover_date = fields.Date(readonly=True)
    opening_carried_days = fields.Float(readonly=True)
    opening_taken_days = fields.Float(readonly=True)
    source_days = fields.Float(readonly=True)
    lapsed_days = fields.Float(readonly=True)
    allocation_id = fields.Many2one('hr.leave.allocation', readonly=True, ondelete='restrict')
    allocation_state = fields.Selection(related='allocation_id.state')
    source_allocation_ids = fields.Many2many('hr.leave.allocation', readonly=True)
    review_reference = fields.Char(readonly=True)
    _once_only = models.Constraint('unique(posting_key)', 'This policy allocation has already been posted.')

    @api.constrains('edition_id', 'employee_id', 'leave_type_id', 'days', 'source_days', 'lapsed_days')
    def _check_posting(self):
        for posting in self:
            if posting.employee_id.company_id != posting.company_id or (posting.leave_type_id.company_id and posting.leave_type_id.company_id != posting.company_id):
                raise ValidationError(_('Entitlement audit records cannot cross companies.'))
            if any(not math.isfinite(v) or v < 0 for v in (posting.days, posting.source_days, posting.lapsed_days)):
                raise ValidationError(_('Entitlement audit quantities must be finite and non-negative.'))

    @api.model_create_multi
    def create(self, vals_list):
        _manager(self.env)
        return super().create(vals_list)

    def unlink(self):
        raise UserError(_('Policy postings are permanent allocation audit records.'))

    def write(self, vals):
        _manager(self.env)
        if set(vals) != {'allocation_id'} or any(r.allocation_id for r in self):
            raise UserError(_('Policy postings are immutable.'))
        return super().write(vals)


class LeavePolicyAllocation(models.Model):
    _inherit = 'hr.leave.allocation'
    pb_policy_posting_id = fields.Many2one('pb.leave.policy.posting', readonly=True, copy=False, ondelete='restrict')
    _policy_posting_once = models.Constraint('unique(pb_policy_posting_id)', 'A policy posting can produce only one native allocation.')

    @api.constrains('pb_policy_posting_id', 'employee_id', 'holiday_status_id', 'number_of_days')
    def _check_policy_posting(self):
        for allocation in self.filtered('pb_policy_posting_id'):
            posting = allocation.pb_policy_posting_id
            if allocation.employee_id != posting.employee_id or allocation.holiday_status_id != posting.leave_type_id or abs(allocation.number_of_days - posting.days) > 0.00001:
                raise ValidationError(_('The native allocation must match its reviewed policy posting.'))

    def write(self, vals):
        frozen = {'employee_id', 'holiday_status_id', 'date_from', 'date_to', 'number_of_days',
                  'number_of_days_display', 'number_of_hours_display', 'allocation_type', 'pb_policy_posting_id'}
        for employee_id, type_id in sorted({(a.employee_id.id, a.holiday_status_id.id)
                                           for a in self if a.pb_policy_posting_id}):
            self.env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',
                                ['pb.leave.balance:%s:%s' % (employee_id, type_id)])
        if vals.get('state') and self.env['pb.leave.policy.settlement'].sudo().search_count([
                ('allocation_ids', 'in', self.ids)]):
            raise UserError(_('Settled grant history is immutable; use a reviewed reversal process.'))
        if frozen.intersection(vals) and self.filtered('pb_policy_posting_id'):
            raise UserError(_('Policy-managed allocation quantities and validity are frozen; use a reviewed correction.'))
        return super().write(vals)


class LeavePolicySettlement(models.Model):
    _name = 'pb.leave.policy.settlement'
    _description = 'Terminal annual leave settlement audit'
    _order = 'closed_on desc, id desc'

    edition_id = fields.Many2one('pb.leave.policy.edition', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='edition_id.company_id', store=True)
    employee_id = fields.Many2one('hr.employee', required=True, ondelete='restrict', index=True)
    leave_type_id = fields.Many2one('hr.leave.type', required=True, ondelete='restrict')
    exit_reference = fields.Char(required=True, readonly=True)
    period_input_reference = fields.Char(required=True, readonly=True)
    closed_on = fields.Date(required=True, index=True)
    cashout_days = fields.Float(required=True)
    lapsed_days = fields.Float(required=True)
    allocation_ids = fields.Many2many('hr.leave.allocation', string='Closed native allocations')
    allocation_audit_json = fields.Text(required=True)
    assessment_json = fields.Text(required=True)
    posted_by = fields.Many2one('res.users', required=True)
    posted_at = fields.Datetime(required=True)

    _exit_once = models.Constraint('unique(employee_id, leave_type_id, exit_reference)',
                                   'This exit and annual leave type has already been settled.')
    _input_once = models.Constraint('unique(period_input_reference)',
                                    'This payroll input already closed a leave settlement.')

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(_('Terminal leave postings are created only by the payroll settlement operation.'))

    @api.model
    def _create_from_payroll(self, vals):
        _manager(self.env)
        return super().create(vals)

    def write(self, vals):
        raise AccessError(_('Terminal leave settlement evidence is immutable.'))

    def unlink(self):
        raise AccessError(_('Terminal leave settlement evidence cannot be deleted.'))


class LeavePolicyEmployee(models.Model):
    _inherit = 'hr.employee'
    pb_leave_policy_id = fields.Many2one('pb.leave.policy.edition', string='Absence policy family',
                                        domain="[('state', '=', 'published'), ('company_id', '=', company_id)]",
                                        groups='hr.group_hr_user')
    pb_policy_full_time_confirmed = fields.Boolean(string='Full-time policy eligibility verified',
                                                   groups='hr.group_hr_user')
    pb_policy_eligibility_review_ref = fields.Char(string='Full-time eligibility review evidence',
                                                   groups='hr.group_hr_user')

    @api.constrains('pb_leave_policy_id', 'company_id')
    def _check_leave_policy_company(self):
        for employee in self:
            if employee.pb_leave_policy_id and employee.pb_leave_policy_id.company_id != employee.company_id:
                raise ValidationError(_('Employee absence policy belongs to another company.'))

    def write(self, vals):
        if {'pb_leave_policy_id', 'pb_policy_full_time_confirmed', 'pb_policy_eligibility_review_ref'}.intersection(vals):
            _manager(self.env)
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        if any({'pb_leave_policy_id', 'pb_policy_full_time_confirmed', 'pb_policy_eligibility_review_ref'}.intersection(vals) for vals in vals_list):
            _manager(self.env)
        return super().create(vals_list)

    def _pb_policy_for_date(self, on_date):
        self.ensure_one()
        assigned = self.sudo().pb_leave_policy_id
        if not assigned or not on_date:
            return self.env['pb.leave.policy.edition']
        return self.env['pb.leave.policy.edition'].search([
            ('code', '=', assigned.code), ('company_id', '=', self.company_id.id),
            ('country_id', '=', assigned.country_id.id), ('state', '=', 'published'),
            ('effective_from', '<=', on_date), '|', ('effective_to', '=', False),
            ('effective_to', '>=', on_date)], limit=1)

    def _get_consumed_leaves(self, leave_types, target_date=False, ignore_future=False):
        result = super()._get_consumed_leaves(leave_types, target_date=target_date, ignore_future=ignore_future)
        employees = self or self._get_contextual_employee()
        on_date = fields.Date.to_date(target_date) if target_date else fields.Date.today()
        # Narrow elevation provides numeric own-balance effects without exposing
        # the salary or exit evidence stored on the HR-only settlement record.
        postings = self.env['pb.leave.policy.settlement'].sudo().search([
            ('employee_id', 'in', employees.ids), ('leave_type_id', 'in', leave_types.ids),
            ('closed_on', '<=', on_date)])
        for posting in postings:
            employee = self.env['hr.employee'].browse(posting.employee_id.id)
            leave_type = self.env['hr.leave.type'].browse(posting.leave_type_id.id)
            native = result[0].get(employee, {}).get(leave_type, {})
            for allocation in self.env['hr.leave.allocation'].browse(posting.allocation_ids.ids):
                if allocation in native:
                    native[allocation]['remaining_leaves'] = 0.0
                    native[allocation]['virtual_remaining_leaves'] = 0.0
                    native[allocation]['policy_terminal_settlement_id'] = posting.id
        return result

    def _pb_policy_payroll_metrics(self, date_to):
        """Policy limits and native balance facts, preserving missing as missing.

        Entitlement is the annual policy limit, not a joiner credit or exit-earned
        amount. An uncapped category has no numerical entitlement. Balances are
        available only from an unambiguous native allocated leave type.
        """
        self.ensure_one()
        on_date = fields.Date.to_date(date_to)
        keys = ('annual_entitlement', 'sick_entitlement', 'annual_balance', 'sick_balance')
        result = dict.fromkeys(keys)
        result.update(policy_id=False, as_of=str(on_date) if on_date else False,
                      allocation_ids=[], errors={})
        policy = self._pb_policy_for_date(on_date)
        if not policy or (policy.full_time_only and not self.sudo().pb_policy_full_time_confirmed):
            reason = _('No applicable published policy with verified employee eligibility.')
            result['errors'] = dict.fromkeys(keys, reason)
            return result
        result['policy_id'] = policy.id
        for category, prefix in (('annual', 'annual'), ('wellness', 'sick')):
            rule = policy._rule_for(category)
            entitlement_key, balance_key = prefix + '_entitlement', prefix + '_balance'
            if not rule or rule.review_reason:
                reason = rule.review_reason if rule else _('No published rule for this category.')
                result['errors'].update({entitlement_key: reason, balance_key: reason})
                continue
            quantity = policy.annual_days if category == 'annual' else rule.quantity
            if quantity > 0:
                result[entitlement_key] = quantity
            else:
                result['errors'][entitlement_key] = _('This policy has no numerical annual cap for this category.')
            allocations = self.env['hr.leave.allocation'].search([
                ('employee_id', '=', self.id), ('holiday_status_id.pb_policy_category', '=', category),
                ('state', '=', 'validate'), ('date_from', '<=', on_date),
                '|', ('date_to', '=', False), ('date_to', '>=', on_date)])
            leave_types = allocations.holiday_status_id
            if not allocations:
                settled = self.env['pb.leave.policy.settlement'].sudo().search_count([
                    ('employee_id', '=', self.id), ('leave_type_id.pb_policy_category', '=', category),
                    ('closed_on', '<=', on_date)])
                if settled:
                    result[balance_key] = 0.0
                    continue
            if len(leave_types) != 1 or leave_types.request_unit == 'hour':
                result['errors'][balance_key] = _('A single reconciled native day-based allocated leave type is required.')
                continue
            consumed = self._get_consumed_leaves(leave_types, target_date=on_date, ignore_future=True)[0]
            native = consumed.get(self, {}).get(leave_types, {})
            if any(allocation not in native for allocation in allocations):
                result['errors'][balance_key] = _('Native allocation balance is unavailable; review the allocation state.')
                continue
            result[balance_key] = sum(native[a].get('remaining_leaves', 0) for a in allocations)
            result['allocation_ids'].extend(allocations.ids)
        return result


class LeavePolicyType(models.Model):
    _inherit = 'hr.leave.type'
    pb_policy_category = fields.Selection(CATEGORIES, string='Policy category')
    pb_policy_country_id = fields.Many2one('res.country', string='Policy employment country',
        help='Absence policy country, independent of nationality and the legal company address.')
    pb_policy_code = fields.Char(string='Policy type reference', index=True, copy=False)
    _policy_code_unique = models.Constraint('unique(pb_policy_code)', 'A policy type reference already exists.')
    pb_pay_treatment = fields.Selection(TREATMENTS, default='unconfigured', required=True, string='Payroll treatment')
    pb_paid_fraction = fields.Float(default=1, string='Paid entitlement fraction')
    pb_pay_funding = fields.Selection(FUNDING, default='unconfigured', required=True, string='Pay funding')
    pb_employer_paid_fraction = fields.Float(default=0, string='Employer fraction (mixed funding)')

    @api.constrains('pb_pay_treatment', 'pb_paid_fraction', 'pb_pay_funding', 'pb_employer_paid_fraction')
    def _check_explicit_pay(self):
        for row in self:
            if not all(math.isfinite(v) and 0 <= v <= 1 for v in (row.pb_paid_fraction, row.pb_employer_paid_fraction)):
                raise ValidationError(_('Leave paid fractions must be between zero and one.'))
            if row.pb_pay_treatment != 'unconfigured' and row.pb_pay_funding != 'unconfigured':
                info = _classification(row.pb_pay_treatment, row.pb_paid_fraction, row.pb_pay_funding, row.pb_employer_paid_fraction)
                if info['error']:
                    raise ValidationError(info['error'])


# Identity, never a boolean supplied through a request context. Only the
# officer operation may trim the dates while retaining the approved facts.
_APPROVED_TRIM = object()


class LeavePolicyRequest(models.Model):
    _inherit = 'hr.leave'

    pb_policy_rule_id = fields.Many2one('pb.leave.policy.rule', readonly=True, copy=False, ondelete='restrict')
    pb_policy_event_date = fields.Date(string='Birth / adoption / event date')
    pb_policy_event_key = fields.Char(string='Event reference', help='Stable HR event identifier shared by all blocks of the same event.')
    pb_policy_expected_delivery = fields.Date(string='Expected delivery date')
    pb_policy_child_birth_date = fields.Date(string='Child date of birth')
    pb_policy_child_country_id = fields.Many2one('res.country', string='Child citizenship')
    pb_policy_surviving_children = fields.Integer(string='Surviving children before this birth',
        help='HR verifies the count before this birth: zero or one gives 26 weeks in India; two or more gives 12 weeks.')
    pb_policy_children_in_birth = fields.Integer(default=1, string='Children in this birth')
    pb_policy_employment_start = fields.Date(string='Verified employment episode start')
    pb_policy_eligibility_verified = fields.Boolean(groups=MANAGER, string='Event eligibility verified by HR')
    pb_policy_evidence_ref = fields.Char(string='Manager email and leave form evidence')
    pb_policy_medical_ref = fields.Char(string='Restricted medical evidence reference', groups=MANAGER)
    pb_policy_exception_ref = fields.Char(string='HR Head / CEO exception reference', groups=MANAGER)
    pb_policy_exception_authority = fields.Selection([('hr_head', 'HR Head'), ('ceo', 'CEO')], groups=MANAGER)
    pb_policy_exception_by = fields.Many2one('res.users', readonly=True, copy=False, groups=MANAGER)
    pb_policy_exception_at = fields.Datetime(readonly=True, copy=False, groups=MANAGER)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('pb_policy_rule_id'):
                raise UserError(_('Policy rules are selected from the employee assignment, not entered manually.'))
            if vals.get('pb_policy_exception_by') or vals.get('pb_policy_exception_at'):
                raise AccessError(_('Use the policy exception action to record approval evidence.'))
            employee = self.env['hr.employee'].browse(vals.get('employee_id') or self.env.user.employee_id.id)
            leave_type = self.env['hr.leave.type'].browse(vals.get('holiday_status_id'))
            start = fields.Date.to_date(vals.get('request_date_from') or vals.get('date_from'))
            if employee and leave_type and start:
                edition = employee._pb_policy_for_date(start)
                rule = edition._rule_for(leave_type.pb_policy_category) if edition else False
                if rule:
                    vals['pb_policy_rule_id'] = rule.id
        leaves = super().create(vals_list)
        leaves.filtered(lambda leave: leave.state in ('validate1', 'validate'))._pb_validate_policy()
        return leaves

    def write(self, vals):
        if 'pb_policy_rule_id' in vals or 'pb_policy_exception_by' in vals or 'pb_policy_exception_at' in vals:
            raise AccessError(_('Policy references and exception audit fields cannot be changed directly.'))
        trimming = (self.env.context.get('_pb_trim') is _APPROVED_TRIM
                    and set(vals) <= {'request_date_from', 'request_date_to',
                                     'request_date_from_period', 'request_date_to_period',
                                     'request_hour_from', 'request_hour_to'})
        if 'state' in vals or trimming:
            for employee_id, type_id in sorted({(l.employee_id.id, l.holiday_status_id.id) for l in self if l.pb_policy_rule_id}):
                self.env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',
                                    ['pb.leave.balance:%s:%s' % (employee_id, type_id)])
            for leave in self.filtered('pb_policy_rule_id'):
                if self.env['pb.leave.policy.settlement'].sudo().search_count([
                        ('employee_id', '=', leave.employee_id.id), ('leave_type_id', '=', leave.holiday_status_id.id),
                        ('closed_on', '>=', leave.request_date_from)]):
                    raise UserError(_('Leave used by a completed terminal settlement cannot be changed without a reviewed reversal.'))
        if trimming:
            # Preserve the original edition, evidence and exception. Settlement
            # checks above and normal validity/attendance hooks still run.
            return super().write(vals)
        substantive = {'request_date_from', 'request_date_to', 'date_from', 'date_to', 'holiday_status_id', 'employee_id',
                       'pb_policy_event_date', 'pb_policy_event_key', 'pb_policy_child_birth_date',
                       'pb_policy_surviving_children', 'pb_policy_children_in_birth', 'pb_policy_expected_delivery',
                       'pb_policy_child_country_id', 'pb_policy_employment_start', 'pb_policy_eligibility_verified',
                       'pb_policy_medical_ref', 'pb_policy_evidence_ref', 'pb_policy_exception_ref',
                       'pb_policy_exception_authority'}
        if set(vals) & substantive and self.filtered(lambda l: l.state == 'validate' and l.pb_policy_rule_id):
            raise UserError(_('Return the approved policy leave to approval before changing its facts. Payroll will require review.'))
        if vals.get('state') in ('validate1', 'validate'):
            if set(vals) & substantive:
                raise UserError(_('Save the request facts before submitting the approval transition.'))
            self._pb_validate_policy()
        result = super().write(vals)
        if set(vals) & substantive:
            for leave in self:
                edition = leave.employee_id._pb_policy_for_date(leave.request_date_from)
                rule = edition._rule_for(leave.holiday_status_id.pb_policy_category) if edition else False
                super(LeavePolicyRequest, leave).write({'pb_policy_rule_id': rule.id if rule else False,
                                                       'pb_policy_exception_by': False, 'pb_policy_exception_at': False})
        return result

    def action_record_policy_exception(self):
        _manager(self.env)
        for leave in self:
            if not leave.pb_policy_exception_ref or not leave.pb_policy_exception_authority:
                raise UserError(_('Record the HR Head / CEO authority and evidence reference first.'))
            super(LeavePolicyRequest, leave).write({'pb_policy_exception_by': self.env.uid,
                                                   'pb_policy_exception_at': fields.Datetime.now()})
        return True

    def _pb_payroll_classification(self):
        self.ensure_one()
        rule = self.pb_policy_rule_id
        if rule:
            result = rule._pay_classification()
            if rule.review_reason and not self.sudo().pb_policy_exception_by:
                result['error'] = rule.review_reason
            return result
        leave_type = self.holiday_status_id
        return _classification(leave_type.pb_pay_treatment, leave_type.pb_paid_fraction,
                               leave_type.pb_pay_funding, leave_type.pb_employer_paid_fraction)

    def _pb_follow_policy_version(self):
        """Point leave that is still waiting at the rule of the policy version
        in force on its first day (LEAVEUNIFY). Approved leave keeps the rule
        it was approved under."""
        for leave in self.filtered(lambda l: l.state in ('confirm', 'validate1')):
            edition = leave.employee_id._pb_policy_for_date(leave.request_date_from)
            rule = edition._rule_for(leave.holiday_status_id.pb_policy_category) if edition else False
            if rule and rule != leave.pb_policy_rule_id:
                super(LeavePolicyRequest, leave).write({'pb_policy_rule_id': rule.id})
        return True

    @api.model
    def _pb_online_cutoff(self, company):
        value = self.env['ir.config_parameter'].sudo().get_param(
            'pb_timeoff.online_before.%s' % company.id)
        return fields.Date.to_date(value) if value else False

    def _pb_online_earlier(self, preview=False):
        """Only substitute evidence, never replace the historical rule or approve a request."""
        self.ensure_one()
        leave = self.sudo()
        company = leave.employee_id.company_id
        edition = leave.pb_policy_rule_id.edition_id
        cutoff = leave._pb_online_cutoff(company)
        if not (cutoff and leave.request_date_from and leave.request_date_from < cutoff
                and edition.company_id == company and edition.workflow_mode == 'email_form'
                and leave.state in ('confirm', 'validate1')):
            return False
        successor = leave.employee_id._pb_policy_for_date(cutoff)
        if not (successor and successor.code == edition.code and successor.country_id == edition.country_id
                and successor.workflow_mode == 'portal' and successor.workflow_authority_ref):
            return False
        if preview:
            return (leave.holiday_status_id.leave_validation_type != 'no_validation'
                    and leave._leave_engine_managed())
        request = leave.approval_request_id
        if not (request and request.company_id == company and request.state == 'approved'
                and request.source_revision and request.source_revision == leave._approval_context()['source_revision']
                and set(request.subject_uids or []) == set(leave.employee_id.user_id.ids)):
            return False
        steps = request.step_ids.filtered(lambda s: s.included and s.kind in ('approve', 'joint', 'any'))
        decisions = request.decision_ids.filtered(lambda d: d.action == 'approve'
            and d.source_revision == request.source_revision and d.seat_id.status == 'approved'
            and d.seat_id.step_id == d.step_id and d.seat_id.acting_user_id == d.user_id
            and d.user_id != leave.employee_id.user_id and d.user_id != request.submitter_uid)
        return bool(steps and all(s.status == 'done' and s in decisions.step_id for s in steps))

    def _pb_has_medical_evidence(self):
        """Approvers assess the document. Only check its presence on this request."""
        self.ensure_one()
        if (self.sudo().pb_policy_medical_ref or '').strip():
            return True
        # Check at approval and retry, including uploads made after submission.
        # Never read the file or copy its name into the request or audit trail.
        return bool(self.id and self.env['ir.attachment'].sudo().search_count([
            ('res_model', '=', 'hr.leave'), ('res_id', '=', self.id),
            ('res_field', '=', False), ('type', '=', 'binary'), ('file_size', '>', 0),
        ], limit=1))

    def _pb_validate_policy(self, preview=False):
        for leave in self:
            rule = leave.pb_policy_rule_id
            if not rule:
                edition = leave.employee_id._pb_policy_for_date(leave.request_date_from)
                if edition:
                    raise UserError(_('This leave type has no applicable policy rule. Ask HR to map its category.'))
                continue
            edition, facts = rule.edition_id, leave.sudo()
            if (leave.holiday_status_id.pb_policy_country_id
                    and leave.holiday_status_id.pb_policy_country_id != edition.country_id):
                raise UserError(_('Choose the leave type for the employee employment country.'))
            self.env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',
                                ['pb.leave.balance:%s:%s' % (leave.employee_id.id, leave.holiday_status_id.id)])
            if self.env['pb.leave.policy.settlement'].sudo().search_count([
                    ('employee_id', '=', leave.employee_id.id), ('leave_type_id', '=', leave.holiday_status_id.id),
                    ('closed_on', '>=', date(leave.request_date_from.year, 1, 1))]):
                raise UserError(_('This annual leave employment episode is closed by payroll settlement. HR must review a new employment episode before approving leave.'))
            # Serialize category caps and event/block limits across concurrent approvals.
            self.env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',
                                ['pb.leave.approval:%s:%s' % (leave.employee_id.id, rule.category)])
            exception = bool(facts.pb_policy_exception_by and facts.pb_policy_exception_ref)
            if edition.full_time_only and not leave.employee_id.sudo().pb_policy_full_time_confirmed:
                raise UserError(_('HR must verify full-time policy eligibility.'))
            online = edition.workflow_mode == 'portal' or leave._pb_online_earlier(preview=preview)
            if not online and not leave.pb_policy_evidence_ref:
                raise UserError(_('This leave policy asks for the manager\'s email and the signed leave form. '
                                  'HR adds them to the request, then it can be recorded.'))
            if rule.review_reason and not exception:
                raise UserError(_('HR interpretation is required: %s', rule.review_reason))
            calendar_days = (leave.request_date_to - leave.request_date_from).days + 1
            # A line counted in months is measured in calendar days, and its
            # numbers become days from the request's first day (LEAVEFIX B4).
            units = calendar_days if rule.counting in ('calendar', 'months') else leave.number_of_days
            if rule.max_request_days and not exception:
                most = rule._pb_days_from(rule.max_request_days, leave.request_date_from)
                if most is None:
                    raise UserError(_('This leave is limited in part months. HR must decide the days and record an authorised exception.'))
                if units > most:
                    raise UserError(_('One request of this kind of leave may be at most %(n)s %(unit)s; record an authorised exception.',
                                      n=_number(rule.max_request_days), unit=rule._pb_unit_words()))
            needs_document = (
                (rule.medical_after_days and calendar_days > rule.medical_after_days)
                or (rule.category == 'wellness' and edition.country_id.code == 'ID')
                or rule.category in ('miscarriage', 'maternity')
            )
            if needs_document and not leave._pb_has_medical_evidence():
                raise UserError(_('Attach a document to this request or ask HR to enter its reference.'))
            event_date = leave.pb_policy_event_date or (leave.pb_policy_expected_delivery if rule.category == 'maternity' else False)
            if rule.event_evidence_required and (not facts.pb_policy_eligibility_verified or not leave.pb_policy_event_key or not event_date):
                raise UserError(_('HR must verify event eligibility and record its reference and date.'))
            related = self.search([
                ('id', '!=', leave.id), ('employee_id', '=', leave.employee_id.id),
                ('pb_policy_rule_id.category', '=', rule.category), ('state', 'in', ('validate1', 'validate'))])
            if rule.limit_period == 'year':
                if leave.request_date_from.year != leave.request_date_to.year:
                    raise UserError(_('Split annual-limit leave at the year boundary so each year is assessed correctly.'))
                related = related.filtered(lambda l: l.request_date_from.year == leave.request_date_from.year)
            else:
                related = related.filtered(lambda l: l.pb_policy_event_key == leave.pb_policy_event_key)
            total = units + sum((l.request_date_to - l.request_date_from).days + 1
                                if rule.counting in ('calendar', 'months') else l.number_of_days for l in related)
            if rule.category not in ('annual', 'maternity') and rule.quantity and not exception:
                entitled = rule._pb_days_from(rule.quantity, leave.request_date_from)
                if entitled is None:
                    raise UserError(_('This leave is limited in part months. HR must decide the days and record an authorised exception.'))
                if total > entitled:
                    raise UserError(_('The request exceeds the policy entitlement for this year or event.'))
            # LEAVEFIX B2: the policy's own threshold; 0 = never asks.
            # LEAVEUNIFY (owner, 13 Dec 2026): when people ask online, the
            # request itself, sent in ahead and approved on screen, is the
            # notice on record. Only the email-and-form way asks for more.
            if (rule.category == 'annual' and edition.notice_from_days
                    and not online
                    and leave.number_of_days >= edition.notice_from_days and not leave.pb_policy_evidence_ref):
                raise UserError(_('Advance manager notice is required for annual leave of %s days or more.',
                                  _number(edition.notice_from_days)))
            if rule.category == 'paternity':
                if leave.employee_id.sudo().sex != 'male' and not exception:
                    raise UserError(_('The supplied paternity policy specifies eligible male employees. HR must review an exception.'))
                if leave.request_date_from < leave.pb_policy_event_date or leave.request_date_to >= leave.pb_policy_event_date + relativedelta(years=1):
                    raise UserError(_('Paternity leave must be taken within one year after birth or adoption.'))
                if len(related) >= 2 and not exception:
                    raise UserError(_('Paternity leave permits at most two blocks per event.'))
                all_events = self.search([('employee_id', '=', leave.employee_id.id),
                                         ('pb_policy_rule_id.category', '=', 'paternity'),
                                         ('state', 'in', ('validate1', 'validate'))]).mapped('pb_policy_event_key')
                if len(set(filter(None, all_events + [leave.pb_policy_event_key]))) > 2 and not exception:
                    raise UserError(_('The supplied policy limits paternity to two births/adoptions.'))
            if rule.category == 'adoption':
                birth = leave.pb_policy_child_birth_date
                if (leave.employee_id.sudo().sex != 'female' or not birth or not birth <= leave.pb_policy_event_date < birth + relativedelta(years=1)) and not exception:
                    raise UserError(_('Adoption policy requires an eligible woman employee adopting a child below one year.'))
            if rule.category == 'childcare':
                birth, joined = leave.pb_policy_child_birth_date, leave.pb_policy_employment_start
                if (not birth or not birth <= leave.request_date_from < birth + relativedelta(years=7)
                        or leave.pb_policy_child_country_id.code != 'SG' or not joined
                        or leave.request_date_from < joined + relativedelta(months=3)):
                    raise UserError(_('Childcare requires a Singapore-citizen child under seven and three continuous months of service.'))
            if rule.category == 'marriage' and related and not exception:
                raise UserError(_('Marriage leave may be taken once per calendar year.'))
            if rule.category == 'maternity':
                self._pb_validate_maternity(leave, related, exception)

    def _pb_validate_maternity(self, leave, related, exception):
        rule = leave.pb_policy_rule_id
        code = rule.edition_id.country_id.code
        if not leave.pb_policy_expected_delivery:
            raise UserError(_('Enter the expected delivery date.'))
        if code == 'IN' and leave.pb_policy_surviving_children < 0:
            raise UserError(_('Record the verified surviving-child count for the India entitlement.'))
        if code == 'VN' and leave.pb_policy_children_in_birth < 1:
            raise UserError(_('Record the number of children in this birth.'))
        # LEAVEFIX B3: the length follows the line's amount and unit; only the
        # two country modifiers that are law stay in code (see _pb_maternity_cap).
        max_days, hr_decides = rule._pb_maternity_cap(
            leave.request_date_from, leave.pb_policy_surviving_children, leave.pb_policy_children_in_birth)
        if hr_decides and not exception:
            raise UserError(_('This maternity length is a part month. HR must decide the days and record an authorised exception.'))
        total = (leave.request_date_to - leave.request_date_from).days + 1
        total += sum((l.request_date_to - l.request_date_from).days + 1 for l in related)
        if max_days is not None and total > max_days and not exception:
            raise UserError(_('Additional maternity / PL use needs HR interpretation of the conflicting detailed clauses.'))
        lead_days = {'IN': 56, 'SG': 28}.get(code)
        earliest = leave.pb_policy_expected_delivery - (timedelta(days=lead_days) if lead_days else relativedelta(months=2 if code == 'VN' else 1))
        if code == 'ID':
            # 1.5 calendar months is not a universal 45-day conversion.
            if not exception:
                raise UserError(_('Indonesia 1.5-month pre/post-birth split requires a documented HR date interpretation.'))
        elif leave.request_date_from < earliest and not exception:
            raise UserError(_('The maternity request begins earlier than the country policy permits.'))


class LeavePolicyOperation(models.TransientModel):
    _name = 'pb.leave.policy.operation'
    _description = 'Post policy entitlement or assess exit'

    edition_id = fields.Many2one('pb.leave.policy.edition', required=True,
                                 domain="[('state', '=', 'published')]")
    employee_id = fields.Many2one('hr.employee', required=True)
    leave_type_id = fields.Many2one('hr.leave.type', required=True,
                                    domain="[('pb_policy_category', '=', 'annual')]")
    operation = fields.Selection([('annual', 'Annual credit'), ('carry', 'Year-end rollover'),
                                   ('opening', 'Reviewed opening balance'), ('exit', 'Exit assessment')],
                                  default='annual', required=True)
    on_date = fields.Date(required=True, default=fields.Date.context_today)
    employment_start = fields.Date()
    review_reference = fields.Char()
    reviewed_quantity = fields.Boolean(string='Use HR-reviewed proration')
    reviewed_days = fields.Float()
    reviewed_months = fields.Float()
    available_days = fields.Float(string='Reviewed available balance at cutover')
    carried_days = fields.Float(string='Reviewed carried portion')
    taken_year_to_date = fields.Float(string='Approved leave used before cutover')
    gross_salary = fields.Float(string='Verified gross monthly salary')
    result = fields.Text(readonly=True)

    def action_execute(self):
        _manager(self.env)
        self.ensure_one()
        policy = self.edition_id
        if self.operation == 'annual':
            posting = policy.post_annual_credit(self.employee_id.id, self.leave_type_id.id,
                self.on_date.year, self.employment_start,
                self.reviewed_days if self.reviewed_quantity else None, self.review_reference)
        elif self.operation == 'carry':
            if (self.on_date.month, self.on_date.day) != (1, 1):
                raise UserError(_('Rollover date must be 1 January.'))
            posting = policy.post_rollover(self.employee_id.id, self.leave_type_id.id,
                                           self.on_date.year, self.review_reference, self.employment_start)
        elif self.operation == 'opening':
            posting = policy.post_opening_balance(self.employee_id.id, self.leave_type_id.id, self.on_date,
                self.available_days, self.carried_days, self.taken_year_to_date, self.review_reference, self.employment_start)
        else:
            import json
            result = policy.assess_exit(self.employee_id.id, self.leave_type_id.id, self.on_date,
                self.employment_start, self.gross_salary,
                self.reviewed_months if self.reviewed_quantity else None, self.review_reference)
            self.result = json.dumps(result, indent=2)
            return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id,
                    'view_mode': 'form', 'target': 'new'}
        return {'type': 'ir.actions.act_window', 'res_model': posting._name, 'res_id': posting.id,
                'view_mode': 'form', 'target': 'current'}
