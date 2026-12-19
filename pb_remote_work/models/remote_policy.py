# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""`pb.remote.policy` — the remote-work rules for one company and country.

Every number the rules use is a field here: nothing about remote work is
written in code. An administrator fills the record (P4 draws the screen); a
database with no active record shows nobody anything.

ONE ACTIVE RECORD PER COMPANY AND COUNTRY. The person is covered by the record
of their company and their own country of work (`hr.employee.payroll_country`).
A person with no country of work is covered by nothing (owner decision): the
company's country is never used in its place.

NOT IN USE UNTIL HR SAYS SO (PORTAL3 P4). A new rules record starts "Not in
use yet" (`in_use` False) and covers nobody. "Start using these rules"
(`_rw_start_problems` first) switches it on; switching it off again covers
nobody but keeps every request readable (the record is never archived or
deleted by the screen).
"""

import pytz

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.base.models.res_partner import _tz_get

#: The largest time difference anywhere on earth, in hours (UTC-12 to UTC+14).
MAX_TZ_SPAN = 26.0


class PbRemotePolicy(models.Model):
    _name = 'pb.remote.policy'
    _description = 'Remote work rules'
    _order = 'company_id, country_id, id'

    name = fields.Char(string='Name', required=True, default='Remote work rules')
    active = fields.Boolean(default=True)
    in_use = fields.Boolean(
        string='In use', default=False, copy=False,
        help='Only rules in use cover anybody. New rules start not in use.')
    in_use_since = fields.Datetime(string='In use since', readonly=True, copy=False)
    #: PORTAL3 P4 review — goes up by one with every save of the rules screen
    #: (the arrangements list included), in ONE guarded UPDATE
    #: (`pb.remote.hr._rh_claim`): a screen that loaded an older number is
    #: told someone else changed the rules, even within the same second.
    edit_version = fields.Integer(string='Edit number', default=0, readonly=True, copy=False)
    company_id = fields.Many2one(
        'res.company', string='Company', required=True, index=True,
        default=lambda self: self.env.company)
    country_id = fields.Many2one(
        'res.country', string='Country', required=True,
        help='The people whose country of work is this country follow these rules.')

    # ----------------------------------------------------------- home
    home_city = fields.Char(
        string='Home city', required=True,
        help='Working from home inside this city is normal and needs no request.')
    home_city_aliases = fields.Char(
        string='Other names for this city',
        help='Other ways people write the home city, separated by commas. For example: '
             'NYC, New York. Capitals, accents, dots, spaces, dashes and a first word '
             'such as "City" are ignored when names are compared.')
    home_tz = fields.Selection(
        _tz_get, string='Home time zone', required=True, default='Asia/Ho_Chi_Minh',
        help='The time difference of a place abroad is measured from this time zone.')

    # ----------------------------------------------------------- limits
    days_per_year = fields.Integer(
        string='Working days a year', default=20, required=True,
        help='Counted per calendar year. It starts again on 1 January. Nothing carries forward.')
    requests_per_year = fields.Integer(string='Requests a year', default=2, required=True)
    days_per_request = fields.Integer(
        string='Working days in one request', default=10, required=True)
    max_time_difference = fields.Float(
        string='Largest time difference (hours)', default=5.0, required=True,
        help='A place abroad more hours away than this cannot be asked for. Exactly this many is allowed.')
    allow_abroad = fields.Boolean(string='Working abroad can be asked for', default=True)
    equipment_rule = fields.Boolean(
        string='Ask about company equipment taken abroad', default=True)

    # ----------------------------------------------------------- people
    country_head_id = fields.Many2one(
        'hr.employee', string='Country head',
        help='Approves after the manager. When the manager is the country head, one approval is enough.')
    ceo_id = fields.Many2one(
        'hr.employee', string='CEO',
        help='Approves alone for the leadership team and for the people who report to the CEO.')
    ceo_standin_user_id = fields.Many2one(
        'res.users', string='Approves for the CEO',
        help='Approves in place of the CEO while the CEO has no login.')
    leadership_ids = fields.Many2many(
        'hr.employee', 'pb_remote_policy_leader_rel', 'policy_id', 'employee_id',
        string='Leadership team')
    hr_user_ids = fields.Many2many(
        'res.users', 'pb_remote_policy_hr_rel', 'policy_id', 'user_id',
        string='HR people to tell',
        help='They are told about every request. They never approve.')

    # ----------------------------------------------------------- office days
    office_days_on = fields.Boolean(string='Office days')
    office_location_id = fields.Many2one(
        'hr.work.location', string='Work location for office days', ondelete='restrict')
    office_first_date = fields.Date(string='First office day')
    office_every_weeks = fields.Integer(string='Every how many weeks', default=1)
    office_excluded_job_ids = fields.Many2many(
        'hr.job', 'pb_remote_policy_office_job_rel', 'policy_id', 'job_id',
        string='Job titles left out')
    office_exception_ids = fields.One2many(
        'pb.remote.policy.exception', 'policy_id',
        string='People with an existing remote arrangement')

    # ------------------------------------------------------------ checks
    @api.constrains('days_per_year', 'requests_per_year', 'days_per_request',
                    'max_time_difference')
    def _check_numbers(self):
        for rec in self:
            if not 1 <= rec.days_per_year <= 366:
                raise ValidationError(self.env._(
                    "Working days a year must be between 1 and 366."))
            if not 1 <= rec.requests_per_year <= 366:
                raise ValidationError(self.env._(
                    "Requests a year must be between 1 and 366."))
            if not 1 <= rec.days_per_request <= rec.days_per_year:
                raise ValidationError(self.env._(
                    "Working days in one request must be at least 1 and not more than the working days a year."))
            if not 0 <= rec.max_time_difference <= MAX_TZ_SPAN:
                raise ValidationError(self.env._(
                    "The largest time difference must be between 0 and 26 hours."))

    @api.constrains('home_city', 'home_tz')
    def _check_home(self):
        for rec in self:
            if not (rec.home_city or '').strip():
                raise ValidationError(self.env._("Write the home city."))
            if rec.home_tz not in pytz.all_timezones_set:
                raise ValidationError(self.env._("Choose a real time zone for the home city."))

    @api.constrains('office_days_on', 'office_first_date', 'office_every_weeks')
    def _check_office(self):
        for rec in self:
            if not rec.office_days_on:
                continue
            if not rec.office_first_date:
                raise ValidationError(self.env._("Choose the first office day."))
            if not 1 <= rec.office_every_weeks <= 52:
                raise ValidationError(self.env._(
                    "Office days repeat every 1 to 52 weeks."))

    # PORTAL3 P4 review — the same company check as the arrangement rows:
    # rules of a company the user works in now, on create, write (old and,
    # when moved, new company) and unlink. `sudo()` passes.
    def _rw_check_company(self, companies):
        if self.env.su:
            return
        allowed = self.env.companies & self.env.user.company_ids
        if any(c not in allowed for c in companies):
            raise AccessError(self.env._("Those rules are not in a company you work in."))

    @api.model_create_multi
    def create(self, vals_list):
        Company = self.env['res.company']
        for vals in vals_list:
            self._rw_check_company(Company.browse(vals.get('company_id') or self.env.company.id))
        return super().create(vals_list)

    def write(self, vals):
        # PORTAL3 P4 review: the people, approvers, HR logins, job titles and
        # arrangements of these rules all belong to one company and one
        # country, so neither moves once the rules exist: make new rules.
        for key in ('company_id', 'country_id'):
            if key in vals and any(rec[key].id != (vals[key] or False) for rec in self.sudo()):
                raise UserError(self.env._(
                    "The company and the country of remote work rules cannot change. "
                    "To cover another company or country, add new rules for it."))
        companies = self.sudo().company_id
        if vals.get('company_id'):
            companies |= self.env['res.company'].browse(vals['company_id'])
        self._rw_check_company(companies)
        return super().write(vals)

    def unlink(self):
        self._rw_check_company(self.sudo().company_id)
        return super().unlink()

    @api.constrains('active', 'company_id', 'country_id')
    def _check_one_active(self):
        for rec in self.filtered('active'):
            twin = self.with_context(active_test=True).search_count([
                ('id', '!=', rec.id), ('company_id', '=', rec.company_id.id),
                ('country_id', '=', rec.country_id.id)])
            if twin:
                raise ValidationError(self.env._(
                    "This company already has remote work rules for this country. Change those instead."))

    # ----------------------------------------------------------- lookups
    @api.model
    def _rw_country_code(self, employee):
        """The person's own country of work, or ''. No fallback to the
        company's country (owner decision): a person without a country of
        work is covered by no rules and sees no remote work."""
        employee = employee.sudo()
        return getattr(employee, 'payroll_country', False) or ''

    @api.model
    def _rw_for_employee(self, employee):
        """The active rules covering ``employee`` (sudo), or an empty record."""
        Policy = self.sudo()
        if not employee:
            return Policy.browse()
        employee = employee.sudo()[:1]
        code = self._rw_country_code(employee)
        if not code or not employee.company_id:
            return Policy.browse()
        return Policy.search([
            ('active', '=', True), ('in_use', '=', True),
            ('company_id', '=', employee.company_id.id),
            ('country_id.code', '=', code)], limit=1)


    # ------------------------------------------------------ start using
    def _rw_start_problems(self):
        """What stops these rules being used, in plain words:
        ``[{'kind': 'block'|'warn', 'area': ..., 'text': ...}]``. Blockers
        stop "Start using these rules"; warnings do not. A CEO without a
        login is fine while someone approves for the CEO."""
        self.ensure_one()
        _ = self.env._
        rec = self.sudo()
        Rules = self.env['pb.remote.rules']
        out = []

        def put(kind, area, text):
            out.append({'kind': kind, 'area': area, 'text': text})

        if not (rec.home_city or '').strip():
            put('block', 'who', _("Write the home city."))
        if not rec.country_head_id:
            put('block', 'approve', _("Choose the country head."))
        elif not Rules.live_user(rec.country_head_id):
            put('block', 'approve', _(
                "The country head has no login. Give them one, or choose someone who has."))
        if not rec.ceo_id:
            put('block', 'approve', _("Choose the CEO."))
        elif not Rules.live_user(rec.ceo_id):
            standin = rec.ceo_standin_user_id
            if not (standin and standin.active):
                put('block', 'approve', _(
                    "The CEO has no login. Choose someone to approve for the CEO."))
        if rec.office_days_on and not rec.office_first_date:
            put('block', 'office', _("Choose the first office day."))
        if not rec.hr_user_ids.filtered('active'):
            put('warn', 'approve', _("Nobody in HR will be told about requests."))
        if not rec._rw_staff_count():
            put('warn', 'who', _(
                "Nobody in this company has %s as their country of work yet, so nobody will see remote work.",
                rec.country_id.name or ''))
        return out

    def _rw_staff_count(self):
        """How many active people these rules would cover."""
        self.ensure_one()
        Emp = self.env['hr.employee'].sudo()
        if 'payroll_country' not in Emp._fields or not self.country_id.code:
            return 0
        return Emp.search_count([('active', '=', True), ('company_id', '=', self.company_id.id),
                                 ('payroll_country', '=', self.country_id.code)])


class PbRemotePolicyException(models.Model):
    _name = 'pb.remote.policy.exception'
    _description = 'Remote work rules: a person with an existing arrangement'
    _order = 'policy_id, id'

    policy_id = fields.Many2one('pb.remote.policy', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='policy_id.company_id', store=True)
    employee_id = fields.Many2one('hr.employee', string='Person', required=True)
    note = fields.Char(string='Note')
    date_to = fields.Date(string='Until')

    _employee_once = models.Constraint(
        'UNIQUE(policy_id, employee_id)',
        'This person is already on the list.')

    # PORTAL3 P4 review — a row belongs to rules of a company the user works
    # in now, and names a person of that company. Checked on create, on write
    # (old rules and, when moved, the new ones) and on unlink, whatever the
    # access lines say. `sudo()` (the screen's own code, after its own
    # company check) passes.
    def _rw_check_rows(self, policies, employees=None):
        if self.env.su:
            return
        _ = self.env._
        allowed = self.env.companies & self.env.user.company_ids
        policies = policies.sudo()
        if any(pol.company_id not in allowed for pol in policies):
            raise AccessError(_("Those rules are not in a company you work in."))
        for emp in (employees or self.env['hr.employee']).sudo():
            if any(emp.company_id and emp.company_id != pol.company_id for pol in policies):
                raise AccessError(_("Choose people from the company of these rules only."))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._rw_check_rows(
                self.env['pb.remote.policy'].browse(vals.get('policy_id') or []),
                self.env['hr.employee'].browse(vals.get('employee_id') or []))
        return super().create(vals_list)

    def write(self, vals):
        new_pol = self.env['pb.remote.policy'].browse(vals['policy_id'] or []) \
            if 'policy_id' in vals else self.env['pb.remote.policy']
        new_emp = self.env['hr.employee'].browse(vals['employee_id'] or []) \
            if 'employee_id' in vals else self.employee_id
        self._rw_check_rows(self.sudo().policy_id | new_pol, new_emp)
        return super().write(vals)

    def unlink(self):
        self._rw_check_rows(self.sudo().policy_id)
        return super().unlink()
