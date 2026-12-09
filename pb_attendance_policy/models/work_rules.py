"""Company-scoped, effective-dated rules. All public writers are also UI APIs."""
from copy import deepcopy
from datetime import datetime, timedelta, time
import hashlib
import json
import re

import pytz
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from ..work_rules_engine import apply_rules, validate_group, matching_shift, probation_fraction, number


def defaults():
    return {'groups': [{'key': 'standard', 'name': 'Standard', 'basis': 'shift', 'threshold': 8,
                       'method': 'exact', 'minimum': 0, 'minimum_mode': 'all', 'grace': 0,
                       'block': 30, 'required_normal': 0, 'allow_late': True, 'bands': []}],
            'shift_choice': 'roster', 'match_minutes': 120, 'tie_minutes': 15,
            'holiday_base_when_worked': False, 'absence': 'unpaid',
            'allowance_late': 'unchanged', 'allowance_absence': 'unchanged',
            'allowance_days': 26,
            'probation_worker_days': 6, 'probation_office': 'month_end'}


def gate(env, edit=False):
    group = 'hr_attendance.group_hr_attendance_manager' if edit else 'hr_attendance.group_hr_attendance_officer'
    if not env.su and not (env.user.has_group(group) or env.user.has_group('base.group_system')):
        raise AccessError(_('Attendance manager access is required to change these settings.') if edit
                          else _('Attendance access is required.'))


class WorkRules(models.Model):
    _name = 'pb.work.rules'
    _description = 'Dated work and overtime rules'
    _inherit = ['mail.thread']
    _order = 'date_from desc, id desc'
    name = fields.Char(required=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company, index=True)
    date_from = fields.Date(required=True, default=fields.Date.context_today, tracking=True)
    state = fields.Selection([('draft', 'Draft'), ('active', 'Active')], default='draft', required=True, tracking=True)
    values = fields.Json(default=lambda s: defaults(), required=True)

    def _scope(self, edit=False):
        gate(self.env, edit)
        if any(r.company_id != self.env.company for r in self):
            raise AccessError(_('Switch to this company before changing its rules.'))

    @api.constrains('values')
    def _validate(self):
        for r in self:
            v = r.values or {}
            if set(v) - set(defaults()):
                raise ValidationError(_('Some settings are not recognised. Reload the page.'))
            groups = v.get('groups') or []
            if not groups or len(groups) > 30:
                raise ValidationError(_('Add between one and 30 staff groups.'))
            keys = set()
            try:
                for g in groups:
                    validate_group(g)
                    if not re.fullmatch('[a-z][a-z0-9_]{0,39}', g['key']) or g['key'] in keys:
                        raise ValueError('Staff group codes must be different and contain only letters, numbers and underscores.')
                    keys.add(g['key'])
                for k, allowed in [('shift_choice', ('roster', 'auto')), ('absence', ('unpaid', 'review')),
                                   ('allowance_late', ('unchanged', 'day', 'month')),
                                   ('allowance_absence', ('unchanged', 'day', 'month')),
                                   ('probation_office', ('month_end', 'anniversary'))]:
                    if v.get(k) not in allowed:
                        raise ValueError('Choose a value for %s.' % k.replace('_', ' '))
                for k, lo, hi in [('match_minutes', 1, 360), ('tie_minutes', 1, 120), ('probation_worker_days', 1, 180), ('allowance_days', 1, 31)]:
                    val = v.get(k)
                    if isinstance(val, bool) or not isinstance(val, (float, int)) or not lo <= val <= hi:
                        raise ValueError('Enter a valid number for %s.' % k.replace('_', ' '))
            except (ValueError, TypeError, KeyError) as e:
                raise ValidationError(str(e)) from e

    @api.model_create_multi
    def create(self, vals_list):
        gate(self.env, True)
        for vals in vals_list:
            if vals.get('state', 'draft') != 'draft' or vals.get('company_id', self.env.company.id) != self.env.company.id:
                raise AccessError(_('Create a draft for the current company first.'))
        return super().create(vals_list)

    def write(self, vals):
        self._scope(True)
        if any(r.state == 'active' for r in self):
            raise UserError(_('Save a new version to change active rules. Earlier versions remain in the history.'))
        if 'company_id' in vals and vals['company_id'] != self.env.company.id:
            raise AccessError(_('The company cannot be changed.'))
        if 'state' in vals:
            raise UserError(_('Use Activate to put the rules into use.'))
        return super().write(vals)

    def unlink(self):
        self._scope(True)
        if any(r.state == 'active' for r in self):
            raise UserError(_('Keep active versions for the calculation history.'))
        return super().unlink()

    def action_activate(self):
        self._scope(True)
        self._validate()
        for r in self:
            super(WorkRules, r).write({'state': 'active'})
        return True

    @api.model
    def _for_day(self, company, day):
        return self.sudo().search([('company_id', '=', company.id), ('state', '=', 'active'),
                                  ('date_from', '<=', day)], order='date_from desc,id desc', limit=1)

    @api.model
    def load_settings(self):
        gate(self.env)
        rows = self.search([('company_id', '=', self.env.company.id)], limit=25)
        latest = rows[:1]
        return {'company': self.env.company.name, 'company_id': self.env.company.id,
                'can_edit': self.env.su or self.env.user.has_group('hr_attendance.group_hr_attendance_manager') or self.env.user.has_group('base.group_system'),
                'id': latest.id or False, 'revision': self._revision(),
                'name': latest.name if latest else _('Work and overtime rules'),
                'date_from': str(latest.date_from or fields.Date.context_today(self)),
                'state': latest.state or 'draft', 'values': latest.values or defaults(),
                'history': [{'id': r.id, 'name': r.name, 'date_from': str(r.date_from), 'state': r.state} for r in rows]}

    @api.model
    def _revision(self):
        rows = self.search([('company_id', '=', self.env.company.id)])
        return hashlib.sha256(repr([(r.id, str(r.write_date)) for r in rows]).encode()).hexdigest()

    @api.model
    def save_settings(self, company_id, revision, payload, activate=False):
        gate(self.env, True)
        if company_id != self.env.company.id:
            raise AccessError(_('The company changed. Reload before saving.'))
        self.env.cr.execute('SELECT id FROM res_company WHERE id=%s FOR UPDATE', [company_id])
        self.invalidate_model()
        if revision != self._revision():
            raise UserError(_('Someone else changed these rules. Reload before saving.'))
        row = self.create({'name': str(payload.get('name') or '').strip(), 'date_from': payload.get('date_from'),
                           'values': payload.get('values'), 'company_id': company_id})
        if activate:
            row.action_activate()
        return self.load_settings()

    @api.model
    def preview(self, values, sample):
        gate(self.env)
        from ..engine import calculate
        zone = pytz.utc
        base = zone.localize(datetime(2026, 1, 5))
        def at(value):
            return base + timedelta(minutes=number(value, 'Example time', 0, 2880))
        start, normal_end, end = at(sample['start']), at(sample['normal_end']), at(sample['end'])
        first, last = at(sample['first']), at(sample['last'])
        breaks = [(at(a), at(b)) for a, b in sample.get('breaks', [])]
        bands = [{'category': 'sample', 'minimum': 0, 'maximum': None, 'confirmed': True, 'hours': 0}]
        raw = calculate([first, last], start, normal_end, end, breaks, bands, 'sample')
        return [apply_rules(raw, g, start, normal_end, breaks, sample.get('arrangement'), sample.get('week_used', 0))
                for g in values.get('groups', [])]


class WorkArrangement(models.Model):
    _name = 'pb.work.arrangement'
    _description = 'Employee working arrangement'
    _inherit = ['mail.thread']
    _order = 'employee_id, date_from desc'
    _check_company_auto = True
    employee_id = fields.Many2one('hr.employee', required=True, check_company=True, index=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company)
    kind = fields.Selection([('group', 'Overtime group'), ('short_day', 'Shorter paid day'),
                             ('early_work', 'Early work'), ('probation', 'Probation'),
                             ('ot_change', 'Overtime change for one day')], required=True, tracking=True)
    date_from = fields.Date(required=True, tracking=True)
    date_to = fields.Date(tracking=True)
    group_key = fields.Char(string='Staff group code', tracking=True)
    required_work_hours = fields.Float(string='Work these hours', default=7, tracking=True)
    paid_normal_hours = fields.Float(string='Receive these normal hours', default=8, tracking=True)
    early_limit_hours = fields.Float(string='Maximum early hours', tracking=True)
    probation_days = fields.Float(string='Working days to complete', default=6, tracking=True)
    full_day_hours = fields.Float(string='Hours in a full day', default=8, tracking=True)
    overtime_hours = fields.Float(string='Overtime hours to request', tracking=True)
    reason = fields.Char(required=True, tracking=True)

    @api.constrains('date_from', 'date_to', 'kind', 'employee_id', 'company_id', 'required_work_hours', 'paid_normal_hours', 'early_limit_hours', 'probation_days', 'full_day_hours', 'group_key', 'overtime_hours')
    def _check_values(self):
        for r in self:
            if r.company_id != r.employee_id.company_id or (r.date_to and r.date_to < r.date_from):
                raise ValidationError(_('Check the company and the start and end dates.'))
            if not (0 < r.required_work_hours <= r.paid_normal_hours <= 24 and 0 <= r.early_limit_hours <= 6
                    and 0 < r.probation_days <= 180 and 0 < r.full_day_hours <= 24):
                raise ValidationError(_('Check the working hours and probation days.'))
            if r.kind == 'group' and not re.fullmatch('[a-z][a-z0-9_]{0,39}', r.group_key or ''):
                raise ValidationError(_('Choose an overtime staff group.'))
            if r.kind == 'ot_change':
                if r.date_from != r.date_to or not 0 <= r.overtime_hours <= 24:
                    raise ValidationError(_('An overtime change covers one day, with zero to 24 hours.'))
                shifts = self.env['hr.shift.planning'].sudo().search([('employee_id', '=', r.employee_id.id), ('date', '=', r.date_from)])
                for shift in shifts:
                    shift._assert_unfrozen()
                requests = self.env['hr.overtime.request'].sudo().search([('employee_id', '=', r.employee_id.id), ('date', '=', r.date_from), ('state', 'in', ['submitted', 'approved'])])
                if requests:
                    raise ValidationError(_('Return the overtime for this day to draft before changing its hours.'))
            others = self.search_count([('id', '!=', r.id), ('employee_id', '=', r.employee_id.id), ('kind', '=', r.kind),
                ('date_from', '<=', r.date_to or '9999-12-31'), '|', ('date_to', '=', False), ('date_to', '>=', r.date_from)])
            if others:
                raise ValidationError(_('These dates overlap another arrangement of the same kind. Update its end date first.'))

    @api.model_create_multi
    def create(self, vals_list):
        gate(self.env, True)
        rows = super().create(vals_list)
        if any(r.company_id != self.env.company for r in rows):
            raise AccessError(_('Choose employees in the current company.'))
        return rows

    def write(self, values):
        gate(self.env, True)
        if any(r.company_id != self.env.company for r in self):
            raise AccessError(_('Switch to this company first.'))
        result = super().write(values)
        if any(r.company_id != self.env.company for r in self):
            raise AccessError(_('The company cannot be changed.'))
        return result

    def unlink(self):
        raise UserError(_('Set an end date instead of deleting an employee arrangement.'))

    @api.model
    def _on_day(self, employee, day):
        return self.sudo().search([('employee_id', '=', employee.id), ('company_id', '=', employee.company_id.id),
            ('date_from', '<=', day), '|', ('date_to', '=', False), ('date_to', '>=', day)])

    @api.model
    def employee_settings(self, search='', offset=0):
        gate(self.env)
        domain = [('company_id', '=', self.env.company.id), ('active', '=', True)]
        if search:
            domain += ['|', ('name', 'ilike', str(search)[:100]), ('barcode', 'ilike', str(search)[:100])]
        people = self.env['hr.employee'].sudo().search(domain, order='name,id', offset=max(0, int(offset)), limit=50)
        rows = self.search([('company_id', '=', self.env.company.id), ('employee_id', 'in', people.ids)])
        keys = ['id', 'employee_id', 'kind', 'date_from', 'date_to', 'group_key', 'required_work_hours',
                'paid_normal_hours', 'early_limit_hours', 'probation_days', 'full_day_hours', 'overtime_hours', 'reason']
        return {'total': self.env['hr.employee'].sudo().search_count(domain),
                'people': [{'id': p.id, 'name': p.name, 'code': p.barcode or '', 'department': p.department_id.name or '',
                            'manager': p.parent_id.name or ''} for p in people], 'arrangements': rows.read(keys)}

    @api.model
    def save_employee(self, company_id, values, record_id=False):
        gate(self.env, True)
        if company_id != self.env.company.id:
            raise AccessError(_('The company changed. Reload before saving.'))
        allowed = {'employee_id', 'kind', 'date_from', 'date_to', 'group_key', 'required_work_hours',
                   'paid_normal_hours', 'early_limit_hours', 'probation_days', 'full_day_hours', 'overtime_hours', 'reason'}
        if set(values)-allowed:
            raise UserError(_('Reload the employee settings before saving.'))
        if record_id:
            row = self.browse(int(record_id)).exists()
            if not row or row.company_id != self.env.company:
                raise AccessError(_('This arrangement is not available in this company.'))
            row.write(values)
        else:
            row = self.create(dict(values, company_id=company_id))
        return row.id


class WorkRoster(models.Model):
    _inherit = 'hr.shift.planning'

    def _policy_calculate(self):
        result = super()._policy_calculate()
        rule_set = self.env['pb.work.rules']._for_day(self.company_id, self.date)
        if not rule_set or result.get('error'):
            return result
        rows = self.env['pb.work.arrangement']._on_day(self.employee_id, self.date)
        group_key = rows.filtered(lambda r: r.kind == 'group')[:1].group_key
        groups = rule_set.values['groups']
        group = next((g for g in groups if g['key'] == group_key), None)
        if not group and len(groups) == 1 and not group_key:
            group = groups[0]
        if not group:
            return dict(result, error='Choose this employee’s overtime group in Workforce settings.')
        arrangement = {}
        short = rows.filtered(lambda r: r.kind == 'short_day')[:1]
        early = rows.filtered(lambda r: r.kind == 'early_work')[:1]
        if short:
            arrangement.update(required_work_hours=short.required_work_hours, paid_normal_hours=short.paid_normal_hours)
        if early:
            arrangement['early_limit_hours'] = early.early_limit_hours
        start = pytz.utc.localize(self.start_datetime).astimezone(pytz.timezone(self.pb_policy_id.tz))
        rule = self.pb_policy_id.shift_ids.filtered(lambda r: r.template_id == self.shift_template_id)
        breaks = [(start+timedelta(hours=o), start+timedelta(hours=o+h)) for o, h in rule._break_offsets()]
        week_used = 0.
        if group.get('basis') == 'weekly':
            previous = self.search([('employee_id', '=', self.employee_id.id), ('state', '=', 'published'),
                ('date', '>=', self.date-timedelta(days=self.date.weekday())), ('start_datetime', '<', self.start_datetime)])
            if any(not r.pb_attendance_id for r in previous):
                return dict(result, error='Calculate earlier shifts in this week before weekly overtime.')
            week_used = sum(r.pb_worked_hours for r in previous)
        result = apply_rules(result, group, start, start+timedelta(hours=rule.normal_end_offset), breaks, arrangement, week_used)
        change = rows.filtered(lambda r: r.kind == 'ot_change')[:1]
        if change:
            result['calculated_overtime_hours'] = result['overtime_hours']
            result['overtime_hours'] = change.overtime_hours
            result['overtime_review'] = ''
            result['overtime_change_reason'] = change.reason
        probation = rows.filtered(lambda r: r.kind == 'probation')[:1]
        if probation:
            result['probation_day_fraction'] = probation_fraction(result['actual_normal_hours'], probation.full_day_hours)
        result['work_rules_id'] = rule_set.id
        result['work_arrangement_ids'] = rows.ids
        return result
