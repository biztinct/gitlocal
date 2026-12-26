"""Company-scoped, effective-dated rules. All public writers are also UI APIs."""
from copy import deepcopy
from datetime import datetime, timedelta, time
import hashlib
import json
import re

import pytz
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from ..work_rules_engine import apply_rules, validate_group, matching_shift, probation_fraction, number, extra_breaks, validate_extra_time


def defaults():
    return {'groups': [{'key': 'standard', 'name': 'Standard', 'basis': 'shift', 'threshold': 8,
                       'method': 'exact', 'minimum': 0, 'minimum_mode': 'all', 'grace': 0,
                       'block': 30, 'required_normal': 0, 'allow_late': True, 'bands': []}],
            'shift_choice': 'roster', 'exit_repeat_minutes': 0, 'review_shift_change': False, 'match_minutes': 120, 'tie_minutes': 15, 'match_templates': [],
            'holiday_base_when_worked': False, 'absence': 'unpaid',
            'allowance_late': 'unchanged', 'allowance_absence': 'unchanged',
            'allowance_days': 26, 'capture_after_hours': 0, 'overtime_breaks': []}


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
    attendance_update_started = fields.Datetime(readonly=True, copy=False)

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
                validate_extra_time(v)
                for g in groups:
                    validate_group(g)
                    band_templates = g.get('band_templates') or []
                    if not isinstance(band_templates, list) or any(type(i) is not int for i in band_templates):
                        raise ValueError('Choose finish-time shifts from the list.')
                    band_templates = list(set(band_templates + [i for b in g.get('bands', []) for i in (b.get('templates') or [])]))
                    domain = [('id', 'in', band_templates), ('company_id', '=', r.company_id.id)]
                    if g.get('method') == 'bands':
                        domain.append(('active', '=', True))
                    available = self.env['hr.shift.template'].sudo().with_context(active_test=False).search(domain)
                    if set(available.ids) != set(band_templates):
                        raise ValueError('Choose active shifts in this company for finish-time rules.')
                    if not re.fullmatch('[a-z][a-z0-9_]{0,39}', g['key']) or g['key'] in keys:
                        raise ValueError('Staff group codes must be different and contain only letters, numbers and underscores.')
                    keys.add(g['key'])
                if not isinstance(v.get('holiday_base_when_worked'), bool):
                    raise ValueError('Choose whether holiday base pay is kept.')
                for k, allowed in [('shift_choice', ('roster', 'auto')), ('absence', ('unpaid', 'review')),
                                   ('allowance_late', ('unchanged', 'day', 'month')),
                                   ('allowance_absence', ('unchanged', 'day', 'month'))]:
                    if v.get(k) not in allowed:
                        raise ValueError('Choose a value for %s.' % k.replace('_', ' '))
                for k, lo, hi in [('match_minutes', 1, 360), ('tie_minutes', 1, 120), ('allowance_days', 1, 31)]:
                    val = v.get(k)
                    if isinstance(val, bool) or not isinstance(val, (float, int)) or not lo <= val <= hi:
                        raise ValueError('Enter a valid number for %s.' % k.replace('_', ' '))
                if type(v.get('review_shift_change', False)) is not bool:
                    raise ValueError('Choose whether changes of shift need review.')
                repeat = v.get('exit_repeat_minutes', 0)
                if type(repeat) not in (int, float) or not 0 <= repeat <= 10 or int(repeat) != repeat:
                    raise ValueError('Enter a whole number from 0 to 10 for repeated clock-outs.')
                tids = v.get('match_templates') or []
                if not isinstance(tids, list) or any(type(i) is not int for i in tids):
                    raise ValueError('Choose shifts from the list.')
                templates = self.env['hr.shift.template'].sudo().search([('id', 'in', tids), ('company_id', '=', r.company_id.id), ('active', '=', True)])
                if set(templates.ids) != set(tids) or (v['shift_choice'] == 'auto' and not tids):
                    raise ValueError('Choose active shifts in this company for automatic matching.')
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
            if r.state == 'active':
                continue
            super(WorkRules, r).write({'state': 'active', 'attendance_update_started': fields.Datetime.now()})
            r._queue_attendance()
        return True

    def _queue_attendance(self):
        """Snapshot affected completed roster dates, without the rolling 35-day limit."""
        self.ensure_one()
        self.env.flush_all()
        self.env.cr.execute("""
            INSERT INTO pb_work_recalculation
                (rule_id, roster_id, company_id, state, create_uid, write_uid, create_date, write_date)
            SELECT %s, r.id, r.company_id, 'queued', %s, %s, NOW(), NOW()
            FROM hr_shift_planning r
            WHERE r.company_id = %s AND r.date >= %s AND r.end_datetime < %s
              AND r.state != 'cancelled'
              AND NOT EXISTS (SELECT 1 FROM pb_work_rules v
                  WHERE v.company_id = r.company_id AND v.state = 'active'
                    AND v.date_from <= r.date
                    AND (v.date_from, v.id) > (%s, %s))
            ORDER BY r.date, r.start_datetime, r.id
            ON CONFLICT (rule_id, roster_id) DO NOTHING
        """, (self.id, self.env.uid, self.env.uid, self.company_id.id, self.date_from,
              fields.Datetime.now(), self.date_from, self.id))
        self.env.ref('pb_attendance_policy.cron_work_recalculation').sudo()._trigger()

    def _last_range(self):
        return self.env['pb.work.recalculation'].sudo().search([
            ('rule_id', '=', self.id), ('range_key', '!=', False)],
            order='range_key desc', limit=1)

    def _range_progress(self):
        latest = self._last_range()
        if not latest:
            return False
        counts = dict(self.env['pb.work.recalculation'].sudo()._read_group(
            [('rule_id', '=', self.id), ('range_key', '=', latest.range_key)],
            ['state'], ['__count']))
        return dict(first=str(latest.range_first), last=str(latest.range_last),
                    total=sum(counts.values()), waiting=counts.get('queued', 0),
                    updated=counts.get('done', 0),
                    review=counts.get('review', 0) + counts.get('skipped', 0))

    def recalculate_dates(self, first, last, signature=False):
        """Preview a single effective version. Recheck the same shifts on confirmation."""
        self.ensure_one()
        self._scope(True)
        try:
            first, last = fields.Date.to_date(first), fields.Date.to_date(last)
        except (TypeError, ValueError):
            first = last = False
        if not first or not last or not 0 <= (last - first).days <= 62:
            raise UserError(_('Choose a start and end date, up to 63 days apart including both dates.'))
        if last >= fields.Date.context_today(self):
            raise UserError(_('Choose dates before today.'))
        if signature:
            self.env.cr.execute('SELECT id FROM pb_work_rules WHERE id=%s FOR UPDATE', (self.id,))
        if (self.state != 'active' or self._for_day(self.company_id, first) != self
                or self._for_day(self.company_id, last) != self):
            raise UserError(_('Choose dates covered by this active version of the rules.'))
        Queue = self.env['pb.work.recalculation'].sudo()
        if Queue.search_count([('company_id', '=', self.company_id.id), ('state', '=', 'queued')], limit=1):
            raise UserError(_('Attendance is already updating. Wait for it to finish.'))
        shifts = self.env['hr.shift.planning'].sudo().search([
            ('company_id', '=', self.company_id.id), ('date', '>=', first), ('date', '<=', last),
            ('state', '=', 'published'), ('end_datetime', '<', fields.Datetime.now())],
            order='date, start_datetime, id')
        shifts.fetch(['date', 'employee_id', 'shift_template_id'])
        facts = [(r.id, r.date, r.employee_id.id, r.shift_template_id.id) for r in shifts]
        key = hashlib.sha256(repr((self.company_id.id, self.id, first, last, facts,
                                   self._last_range().range_key)).encode()).hexdigest()
        if not signature:
            return dict(first=str(first), last=str(last), total=len(shifts), signature=key)
        if not shifts or signature != key:
            raise UserError(_('The list changed. Preview these dates again.'))
        # Snapshot roster IDs, reusing the standard worker and all its protection checks.
        # An existing rule/roster pair has one queue item even on a second run.
        self.env.cr.execute("""
            INSERT INTO pb_work_recalculation
                (rule_id, roster_id, company_id, state, range_key, range_first, range_last,
                 range_day, create_uid, write_uid, create_date, write_date)
            SELECT %s, r.id, r.company_id, 'queued', %s, %s, %s, r.date, %s, %s, NOW(), NOW()
            FROM hr_shift_planning r WHERE r.id = ANY(%s) AND r.company_id = %s
              AND r.date BETWEEN %s AND %s AND r.state = 'published'
            ORDER BY r.date, r.start_datetime, r.id
            ON CONFLICT (rule_id, roster_id) DO UPDATE SET
                state='queued', note=NULL, range_key=excluded.range_key,
                range_first=excluded.range_first, range_last=excluded.range_last,
                range_day=excluded.range_day, write_uid=excluded.write_uid, write_date=NOW()
        """, (self.id, datetime.utcnow().isoformat(timespec='microseconds'), first, last,
              self.env.uid, self.env.uid, shifts.ids, self.company_id.id, first, last))
        if self.env.cr.rowcount != len(shifts):
            raise UserError(_('The list changed. Preview these dates again.'))
        Queue.invalidate_model()
        self.env.ref('pb_attendance_policy.cron_work_recalculation').sudo()._trigger()
        return self.attendance_progress()

    def attendance_progress(self):
        self.ensure_one()
        self._scope()
        Queue = self.env['pb.work.recalculation'].sudo()
        domain = [('rule_id', '=', self.id)]
        counts = {state: Queue.search_count(domain + [('state', '=', state)])
                  for state in ('queued', 'done', 'review', 'skipped')}
        issues = Queue.search(domain + [('state', '=', 'review')], order='id', limit=20)
        return dict(counts, period=self._range_progress(), started=bool(self.attendance_update_started), total=sum(counts.values()), rows=[{
            'id': r.id, 'employee': r.roster_id.employee_id.name,
            'date': str(r.roster_id.date), 'reason': r.note,
        } for r in issues])

    def retry_attendance(self):
        self.ensure_one()
        self._scope(True)
        rows = self.env['pb.work.recalculation'].sudo().search([
            ('rule_id', '=', self.id), ('state', '=', 'review')])
        # Revisit automatically selected overnight shifts and generated holiday
        # requests as well. Earlier matches may have consumed the next arrival.
        # The queue still checks freezes, approval and newer rules for each day.
        if self.values.get('shift_choice') == 'auto':
            templates = self.env['hr.shift.template'].sudo().browse(self.values.get('match_templates', [])).exists()
            nights = templates.filtered(lambda t: t.end_hour < t.start_hour)
            rows |= self.env['pb.work.recalculation'].sudo().search([
                ('rule_id', '=', self.id), ('state', '=', 'done'),
                ('roster_id.state', '=', 'published'), ('roster_id.pb_corrected_in', '=', False),
                ('roster_id.pb_work_shift_confirmed', '=', False),
                ('roster_id.pb_work_auto_matched', '=', True), '|',
                ('roster_id.pb_day_kind', '=', 'holiday'), ('roster_id.shift_template_id', 'in', nights.ids)])
        period = self._range_progress()
        if period and period['waiting']:
            raise UserError(_('Attendance is already updating. Wait for it to finish.'))
        rows.write({'state': 'queued', 'note': False, 'range_day': False, 'range_key': False})
        self.env.ref('pb_attendance_policy.cron_work_recalculation').sudo()._trigger()
        return self.attendance_progress()

    @api.model
    def _for_day(self, company, day):
        return self.sudo().search([('company_id', '=', company.id), ('state', '=', 'active'),
                                  ('date_from', '<=', day)], order='date_from desc,id desc', limit=1)

    @api.model
    def load_settings(self, record_id=False):
        gate(self.env)
        rows = self.search([('company_id', '=', self.env.company.id)], limit=25)
        latest = self.search([('company_id', '=', self.env.company.id), ('id', '=', record_id)], limit=1) if record_id else rows[:1]
        return {'company': self.env.company.name, 'company_id': self.env.company.id,
                'can_edit': self.env.su or self.env.user.has_group('hr_attendance.group_hr_attendance_manager') or self.env.user.has_group('base.group_system'),
                'recalculation': latest.attendance_progress() if latest else False,
                'id': latest.id or False, 'revision': self._revision(),
                'name': latest.name if latest else _('Work and overtime rules'),
                'date_from': str(latest.date_from or fields.Date.context_today(self)),
                'state': latest.state or 'draft', 'values': dict(defaults(), **(latest.values or {})),
                'templates': [self._template_example(t) for t in self.env['hr.shift.template'].sudo().search([('company_id', '=', self.env.company.id), ('active', '=', True)], order='name')],
                'history': [{'id': r.id, 'name': r.name, 'date_from': str(r.date_from), 'state': r.state} for r in rows]}

    def _template_example(self, template):
        rule = self.env['pb.attendance.policy.shift'].search([
            ('template_id', '=', template.id), ('company_id', '=', self.env.company.id),
            ('policy_id.state', '=', 'active')], order='id desc', limit=1)
        start = round(template.start_hour*60)
        span = round((template.end_hour-template.start_hour) % 24 * 60)
        return {'id': template.id, 'name': template.name, 'start': start, 'end': start+span,
                'normal_end': start+round(rule.normal_end_offset*60) if rule else start+span,
                'breaks': [[start+round(o*60), start+round((o+h)*60)] for o,h in rule._break_offsets()] if rule else [],
                'has_rules': bool(rule)}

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
        return self.load_settings(row.id)

    @api.model
    def preview(self, values, sample):
        gate(self.env)
        if not isinstance(values.get('groups'), list) or not 1 <= len(values['groups']) <= 30:
            raise UserError(_('Add between one and 30 staff groups.'))
        if len(sample.get('breaks', [])) > 8:
            raise UserError(_('Use at most eight breaks in an example.'))
        from ..engine import calculate
        zone = pytz.utc
        base = zone.localize(datetime(2026, 1, 5))
        def at(value):
            return base + timedelta(minutes=number(value, 'Example time', 0, 2880))
        start, normal_end, end = at(sample['start']), at(sample['normal_end']), at(sample['end'])
        first, last = at(sample['first']), at(sample['last'])
        try:
            validate_extra_time(values)
        except (ValueError, TypeError) as e:
            raise UserError(str(e)) from e
        breaks = [(at(a), at(b)) for a, b in sample.get('breaks', [])] + extra_breaks(start, values.get('overtime_breaks', []))
        bands = [{'category': 'sample', 'minimum': 0, 'maximum': None, 'confirmed': True, 'hours': 0}]
        raw = calculate([first, last], start, normal_end, end, breaks, bands, 'sample')
        raw['template_id'] = sample.get('template_id')
        try:
            week = number(sample.get('week_used', 0), 'Earlier weekly hours', 0, 168)
            return [apply_rules(raw, g, start, normal_end, breaks, sample.get('arrangement'), week)
                    for g in values.get('groups', [])]
        except (ValueError, TypeError, KeyError) as e:
            raise UserError(str(e)) from e


class WorkArrangement(models.Model):
    _name = 'pb.work.arrangement'
    _description = 'Employee working arrangement'
    _inherit = ['mail.thread']
    _order = 'employee_id, date_from desc'
    _check_company_auto = True
    employee_id = fields.Many2one('hr.employee', required=True, check_company=True, index=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company)
    kind = fields.Selection([('group', 'Overtime group'), ('afternoon', 'Approved afternoon'), ('short_day', 'Shorter paid day'),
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
            if not (r.reason or '').strip():
                raise ValidationError(_('Add a short reason for the employee change.'))
            if r.company_id != r.employee_id.company_id or (r.date_to and r.date_to < r.date_from):
                raise ValidationError(_('Check the company and the start and end dates.'))
            if not (0 < r.required_work_hours <= r.paid_normal_hours <= 24 and 0 <= r.early_limit_hours <= 6
                    and 0 < r.probation_days <= 180 and 0 < r.full_day_hours <= 24):
                raise ValidationError(_('Check the working hours and probation days.'))
            if r.kind == 'group' and not re.fullmatch('[a-z][a-z0-9_]{0,39}', r.group_key or ''):
                raise ValidationError(_('Choose an overtime staff group.'))
            if r.kind == 'afternoon' and not r.date_to:
                raise ValidationError(_('Choose the last approved afternoon. For one day, use the same date twice.'))
            if r.kind in ('afternoon', 'ot_change'):
                if r.kind == 'ot_change' and (r.date_from != r.date_to or not 0 <= r.overtime_hours <= 24):
                    raise ValidationError(_('An overtime change covers one day, with zero to 24 hours.'))
                shifts = self.env['hr.shift.planning'].sudo().search([('employee_id', '=', r.employee_id.id), ('date', '>=', r.date_from), ('date', '<=', r.date_to)])
                for shift in shifts:
                    shift._assert_unfrozen()
                requests = self.env['hr.overtime.request'].sudo().search([('employee_id', '=', r.employee_id.id), ('date', '>=', r.date_from), ('date', '<=', r.date_to), ('state', 'in', ['submitted', 'approved'])])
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
        arrangements = rows.read(keys)
        for data in arrangements:
            if data['kind'] == 'probation':
                data['progress'] = self.browse(data['id'])._probation_progress()
        return {'total': self.env['hr.employee'].sudo().search_count(domain),
                'people': [{'id': p.id, 'name': p.name, 'code': p.barcode or '', 'department': p.department_id.name or '',
                            'manager': p.parent_id.name or ''} for p in people], 'arrangements': arrangements}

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

    def _probation_progress(self, first=None, last=None):
        self.ensure_one()
        first = fields.Date.to_date(first) if first else self.date_from
        last = fields.Date.to_date(last) if last else fields.Date.context_today(self)
        rows = self.env['hr.shift.planning'].sudo().search([('employee_id', '=', self.employee_id.id),
            ('state', '=', 'published'), ('date', '>=', self.date_from), ('date', '<=', min(last, self.date_to or last))], order='date,start_datetime,id')
        used, paid, finished, missing = 0., 0., False, 0
        for row in rows:
            proof = row.pb_attendance_id._pb_policy_values() if row.pb_attendance_id else {}
            if not proof:
                missing += 1
                continue
            if proof.get('day_kind') != 'weekday':
                continue
            actual = proof.get('actual_normal_hours', proof.get('normal_hours', 0))
            fraction = probation_fraction(actual, self.full_day_hours)
            remaining = max(0., self.probation_days-used)
            part = min(fraction, remaining)
            if first <= row.date <= last and fraction:
                paid += proof.get('normal_hours', 0)/self.full_day_hours * part/fraction
            used += part
            if not finished and used >= self.probation_days-1e-8:
                finished = str(row.date)
        return {'worked_days': round(used, 6), 'paid_days': round(paid, 6), 'complete_on': finished, 'unreviewed_days': missing}


class WorkRoster(models.Model):
    _inherit = 'hr.shift.planning'

    pb_work_auto_matched = fields.Boolean(readonly=True, copy=False)
    pb_work_shift_confirmed = fields.Boolean(readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        if any(set(v) & {'pb_work_auto_matched', 'pb_work_shift_confirmed'} for v in vals_list):
            raise AccessError(_('Automatic shift matches are set by attendance calculation.'))
        return super().create(vals_list)

    def write(self, vals):
        from .policy import _CALC_TOKEN
        if set(vals) & {'pb_work_auto_matched', 'pb_work_shift_confirmed'} and self.env.context.get('_attendance_calc') is not _CALC_TOKEN:
            raise AccessError(_('Automatic shift matches are set by attendance calculation.'))
        return super().write(vals)

    def _approved_afternoon(self):
        return bool(self.env['pb.work.arrangement']._on_day(self.employee_id, self.date).filtered(
            lambda a: a.kind == 'afternoon'))

    @staticmethod
    def _afternoon_start(start, boundary, breaks):
        pauses = [b for a, b in breaks if start < a < b < boundary]
        return pauses[0] if len(pauses) == 1 and start.hour < 12 and boundary.date() == start.date() else None

    def _pb_planned_after_leave(self, rules, rule, leaves, start, expected, end, inside, cluster):
        """The planned shift as a match candidate for somebody who comes in
        after approved leave, over its start or later on, or None. Any other
        shift, and any day without such leave, is matched by the punches alone."""
        if len(inside) < 2 or cluster[inside[0]] == cluster[inside[-1]] or inside[-1]-start > timedelta(hours=24):
            return None
        breaks = self._policy_breaks(rule, start)
        windows = self._pb_leave_windows(leaves, start, start+timedelta(hours=rule.normal_end_offset), end, breaks)
        leave_end = self._pb_leave_end(expected, end, windows, breaks)
        tolerance = timedelta(minutes=rules.values['match_minutes'])
        away = self._pb_leave_away(windows, breaks, max(expected, leave_end), inside[0])
        # the arrival without the leave taken before it
        arrived = inside[0]-sum((datetime.fromisoformat(b)-datetime.fromisoformat(a) for a, b in away), timedelta())
        if (leave_end <= expected and not away) or not expected-tolerance <= arrived <= leave_end+tolerance:
            return None
        score = min(abs((arrived-at).total_seconds())/60 for at in (expected, leave_end))
        finish = abs((inside[-1]-end).total_seconds())/60
        return (score, finish, rule.template_id.id, start, max(end, inside[-1]), inside[0], inside[-1])

    def _work_match(self, rules):
        """A conservative match for an existing published work date.

        Never invent a clock-out. Different plausible start times require a
        person to decide; variants of the same start use the nearest finish.
        The original punches and approval locks remain authoritative.
        """
        self.ensure_one()
        policy = self.pb_policy_id
        code = (self.employee_id.pb_clock_code or self.employee_id.barcode or '').strip()
        codes = self._pb_clock_codes(code) if code else None
        if not codes:
            return {'error': _('Set a unique clock number before matching shifts.')}
        zone = pytz.timezone(policy.tz)
        midnight = zone.localize(datetime.combine(self.date, time.min))
        lo, hi = midnight-timedelta(hours=6), midnight+timedelta(hours=48)
        events = self.env['pb.clock.connector.event'].search([('company_id', '=', self.company_id.id), ('user_code', 'in', list(codes)),
            ('connector_id.tz', '=', policy.tz), ('state', 'in', ['ready', 'posted', 'duplicate']),
            ('punch_local', '>=', lo.replace(tzinfo=None)), ('punch_local', '<', hi.replace(tzinfo=None))])
        ledger = self.env['pb.clock.punch'].search([('employee_id', '=', self.employee_id.id),
            ('punch_utc', '>=', lo.astimezone(pytz.utc).replace(tzinfo=None)), ('punch_utc', '<', hi.astimezone(pytz.utc).replace(tzinfo=None)),
            ('state', 'in', ['matched', 'paired', 'middle', 'held', 'ignored_duplicate_tap'])])
        try:
            points = {zone.localize(e.punch_local, is_dst=None) for e in events}
        except (pytz.AmbiguousTimeError, pytz.NonExistentTimeError):
            return {'error': _('A clock-change time needs HR review.')}
        points.update(pytz.utc.localize(p.punch_utc).astimezone(zone) for p in ledger)
        # No attendance row or synthetic clock-out on a paid day off. A single
        # punch, even outside the usual shift, still needs investigation.
        if (self.state == 'published' and policy.state == 'active' and self.pb_day_kind == 'holiday' and not self.pb_attendance_id
                and not any(p.date() == self.date for p in points)
                and self.date in self.env['pb.clock.payroll']._holidays(
                    self.employee_id, self.date, self.date).get(self.employee_id.id, {})):
            return {'holiday_off': True}
        # A verified overnight finish belongs to the preceding work date.
        preceding = self.search([('employee_id', '=', self.employee_id.id),
            ('date', '=', self.date-timedelta(days=1)), ('state', 'in', ['published', 'completed']),
            ('pb_attendance_id.check_out', '>=', midnight.astimezone(pytz.utc).replace(tzinfo=None))])
        for previous in preceding:
            finish = pytz.utc.localize(previous.pb_attendance_id.check_out).astimezone(zone)
            points = {p for p in points if p > finish}
        # Use the clock ledger's double-tap window for matching only. Keep
        # the actual first and last timestamps for pay, including seconds.
        # Anchor each cluster on its first tap to avoid chaining short gaps.
        tap = timedelta(minutes=max(0, self.company_id.pb_clock_double_tap_min or 0))
        anchor = None
        cluster = {}
        for point in sorted(points):
            if anchor is None or point - anchor >= tap:
                anchor = point
            cluster[point] = anchor
        tomorrow = self.date + timedelta(days=1)
        following = self.search([('employee_id', '=', self.employee_id.id),
            ('date', '=', tomorrow), ('state', 'in', ['published', 'completed'])])
        arrivals = [pytz.utc.localize(r.pb_attendance_id.check_in).astimezone(zone)
                    for r in following if r.pb_attendance_id.check_in]
        # A saved arrival belongs to the next work date even when both
        # capture windows extend across midnight.
        if arrivals:
            points = {p for p in points if p < min(arrivals)}
        afternoon = self._approved_afternoon()
        repeat = timedelta(minutes=rules.values.get('exit_repeat_minutes', 0))
        leaves, planned = self._pb_part_day_leaves(), None
        candidates = []
        for rule in policy.shift_ids.filtered(lambda r: r.template_id.id in rules.values.get('match_templates', [])):
            template = rule.template_id
            start = midnight+timedelta(hours=template.start_hour)
            duration = (template.end_hour-template.start_hour) % 24
            end = start+timedelta(hours=duration)
            # Exclude the following day's arrival window. It must not become
            # today's clock-out when today's final punch is missing.
            limit = min(end+timedelta(hours=rules.values.get('capture_after_hours') or policy.capture_after),
                        start+timedelta(hours=24-policy.capture_before))
            expected = start
            if afternoon:
                expected = self._afternoon_start(start, start+timedelta(hours=rule.normal_end_offset),
                                                 self._policy_breaks(rule, start))
                if not expected:
                    continue
            inside = sorted(p for p in points if expected-timedelta(hours=policy.capture_before) <= p < limit)
            # When an overnight shift ends close to tomorrow's start,
            # keep the earlier exit only if it independently fits the night
            # finish and tomorrow has a separate arrival and departure.
            if end.date() == tomorrow and following and not arrivals and len(inside) >= 2:
                for nxt in following:
                    opening = pytz.utc.localize(nxt.start_datetime).astimezone(zone)
                    if opening <= end:
                        continue
                    near = [p for p in inside if abs(p-opening) <= timedelta(minutes=rules.values['match_minutes'])]
                    if near and any(p >= opening+timedelta(hours=3) and p.date() == tomorrow for p in points):
                        earlier = [p for p in inside if p < near[0]]
                        if len(earlier) >= 2 and abs(earlier[-1]-end) <= timedelta(minutes=60):
                            inside = earlier
                        else:
                            inside = []
                        break
            if leaves and template == self.shift_template_id:
                planned = self._pb_planned_after_leave(rules, rule, leaves, start, expected, end, inside, cluster)
            if (len(inside) < 2 or cluster[inside[0]] == cluster[inside[-1]]
                    or abs((inside[0]-expected).total_seconds())/60 > rules.values['match_minutes']):
                continue
            if inside[-1]-start > timedelta(hours=24):
                continue
            score = abs((inside[0]-expected).total_seconds())/60
            finish = abs((inside[-1]-end).total_seconds())/60
            candidates.append((score, finish, template.id, start, max(end, inside[-1]), inside[0], inside[-1]))
        if not candidates and planned and not any(midnight <= p < planned[5] for p in points):
            candidates = [planned]
        if not candidates:
            return {'error': _('No clear shift match. Check the punches and choose the shift in Review roster.')}
        # Compare starts against the same first punch. A day shift's last
        # punch cannot also open a night shift ending on tomorrow's arrival.
        first = min(c[5] for c in candidates)
        if any(midnight <= p < first for p in points):
            return {'error': _('An earlier punch needs review. Check the previous night and the start of this shift.')}
        first_matches = [c for c in candidates if c[5] == first]
        boundaries = {cluster[first]} | {cluster[m[6]] for m in first_matches}
        last = max(m[6] for m in first_matches)
        # Group only final taps on a plausible shift, never two isolated
        # punches or a chain of taps. Retain every raw record and last exit.
        if repeat and last-first >= timedelta(hours=1):
            boundaries.update(cluster[p] for p in points if last-repeat <= cluster[p] <= p <= last)
        if any(cluster[c[5]] not in boundaries and c[6] > last for c in candidates):
            return {'error': _('More than one shift could fit. Choose the shift in Review roster.')}
        candidates = first_matches
        starts = sorted({c[3] for c in candidates})
        best_by_start = [min((c for c in candidates if c[3] == start), key=lambda c: (c[1], c[2])) for start in starts]
        best_by_start.sort(key=lambda c: (c[0], c[1], c[2]))
        if len(best_by_start) > 1 and best_by_start[1][0]-best_by_start[0][0] < rules.values['tie_minutes']:
            return {'error': _('More than one shift could fit. Choose the shift in Review roster.')}
        best = best_by_start[0]
        # The planned shift wins only when it fits this arrival and this finish
        # at least as well as the shift the punches alone point to.
        if planned and planned[5] == best[5] and planned[0] <= best[0] and planned[1] <= best[1]:
            best = planned
        return {'shift_template_id': best[2], 'start_datetime': best[3].astimezone(pytz.utc).replace(tzinfo=None),
                'end_datetime': best[4].astimezone(pytz.utc).replace(tzinfo=None)}

    def _process_calculation(self):
        rules = self.env['pb.work.rules']._for_day(self.company_id, self.date)
        if rules and rules.values.get('shift_choice') == 'auto' and not self.pb_corrected_in and not self.pb_work_shift_confirmed:
            from .policy import _CALC_TOKEN
            self._assert_unfrozen()
            reqs = self.env['hr.overtime.request'].search([('employee_id', '=', self.employee_id.id), ('date', '=', self.date), ('state', 'in', ['approved', 'submitted'])])
            if not reqs and self.state == 'published':
                match = self._work_match(rules)
                if match.get('holiday_off'):
                    self.with_context(_attendance_calc=_CALC_TOKEN).write({
                        'pb_calculation_status': 'Paid holiday without punches'})
                    return True
                if match.get('error'):
                    self.with_context(_attendance_calc=_CALC_TOKEN).write({'pb_calculation_status': match['error']})
                    return False
                if rules.values.get('review_shift_change') and match['shift_template_id'] != self.shift_template_id.id:
                    suggested = self.env['hr.shift.template'].browse(match['shift_template_id'])
                    self.with_context(_attendance_calc=_CALC_TOKEN).write({
                        'pb_calculation_status': _('Different shift. Planned %s. Check the suggested shift %s.',
                                                   self.shift_template_id.name, suggested.name)})
                    return False
                values = dict(match, pb_work_auto_matched=True)
                if any((self[k].id if self._fields[k].type == 'many2one' else self[k]) != v for k, v in values.items()):
                    # Do not leave a guessed overnight window on the roster
                    # when validation fails. It would also block the next day.
                    with self.env.cr.savepoint() as sp:
                        self.with_context(_attendance_calc=_CALC_TOKEN).write(values)
                        if super()._process_calculation():
                            return True
                        status = self.pb_calculation_status
                        sp.rollback()
                    self.with_context(_attendance_calc=_CALC_TOKEN).write({'pb_calculation_status': status})
                    return False
        return super()._process_calculation()

    def _policy_breaks(self, rule, start):
        breaks = super()._policy_breaks(rule, start)
        rules = self.env['pb.work.rules']._for_day(self.company_id, self.date)
        return breaks + extra_breaks(start, (rules.values or {}).get('overtime_breaks', []))

    def _work_capture(self):
        self.ensure_one()
        return (self.pb_policy_id.capture_before, 0. if self.pb_work_auto_matched else self.pb_policy_id.capture_after)

    @api.model
    def work_review(self, first, last, offset=0, search=''):
        gate(self.env)
        first, last = fields.Date.to_date(first), fields.Date.to_date(last)
        if not first or not last or last < first or (last-first).days > 62:
            raise UserError(_('Choose a period of up to 63 days.'))
        domain = [('company_id', '=', self.env.company.id), ('date', '>=', first), ('date', '<=', last), ('state', '=', 'published')]
        if search:
            domain += ['|', ('employee_id.name', 'ilike', str(search)[:100]), ('employee_id.barcode', 'ilike', str(search)[:100])]
        rows = self.search(domain, order='date,employee_id,id', limit=50, offset=max(0, int(offset)))
        return {'total': self.search_count(domain), 'rows': [{'id': r.id, 'employee': r.employee_id.name, 'date': str(r.date),
            'shift': r.shift_template_id.name, 'template_id': r.shift_template_id.id,
            'normal': r.pb_normal_hours, 'overtime': r.pb_overtime_hours,
            'status': r.pb_calculation_status or _('Not calculated'), 'confirmed': r.pb_work_shift_confirmed} for r in rows]}

    def work_recalculate(self, template_id=False):
        gate(self.env, True)
        self.ensure_one()
        if self.company_id != self.env.company:
            raise AccessError(_('Switch to this company first.'))
        self._assert_unfrozen()
        if template_id:
            from .policy import _CALC_TOKEN
            rule = self.pb_policy_id.shift_ids.filtered(lambda s: s.template_id.id == int(template_id))
            if len(rule) != 1:
                raise UserError(_('Choose a shift covered by this employee’s attendance rules.'))
            t = rule.template_id
            zone = pytz.timezone(self.pb_policy_id.tz)
            start = zone.localize(datetime.combine(self.date, time.min))+timedelta(hours=t.start_hour)
            end = start+timedelta(hours=(t.end_hour-t.start_hour) % 24)
            requests = self.env['hr.overtime.request'].search([('employee_id', '=', self.employee_id.id), ('date', '=', self.date), ('state', 'in', ['submitted', 'approved'])])
            if requests:
                raise UserError(_('Return this day’s overtime to draft before changing the shift.'))
            self.with_context(_attendance_calc=_CALC_TOKEN).write({'shift_template_id': t.id,
                'start_datetime': start.astimezone(pytz.utc).replace(tzinfo=None), 'end_datetime': end.astimezone(pytz.utc).replace(tzinfo=None),
                'pb_work_shift_confirmed': True, 'pb_work_auto_matched': False})
        self.action_recalculate()
        return {'status': self.pb_calculation_status, 'normal': self.pb_normal_hours, 'overtime': self.pb_overtime_hours}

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
            if group.get('basis', 'shift') != 'shift':
                return dict(result, error='A shorter paid day needs overtime after the shift. Choose that option for this staff group.')
            arrangement.update(required_work_hours=short.required_work_hours, paid_normal_hours=short.paid_normal_hours)
        if early:
            arrangement['early_limit_hours'] = early.early_limit_hours
        start = pytz.utc.localize(self.start_datetime).astimezone(pytz.timezone(self.pb_policy_id.tz))
        rule = self.pb_policy_id.shift_ids.filtered(lambda r: r.template_id == self.shift_template_id)
        breaks = self._policy_breaks(rule, start)
        week_used = 0.
        if group.get('basis') == 'weekly':
            previous = self.search([('employee_id', '=', self.employee_id.id), ('state', '=', 'published'),
                ('date', '>=', self.date-timedelta(days=self.date.weekday())), ('start_datetime', '<', self.start_datetime)])
            if any(not r.pb_attendance_id for r in previous):
                return dict(result, error='Calculate earlier shifts in this week before weekly overtime.')
            week_used = sum(r.pb_worked_hours for r in previous)
        result['template_id'] = self.shift_template_id.id
        effective = datetime.fromisoformat(result['afternoon_start']) if result.get('afternoon_start') else start
        if effective != start and (short or early):
            return dict(result, error='Check the shorter day or early work setting for this afternoon.')
        if result.get('leave_start'):
            effective = self._pb_counted_from(effective, datetime.fromisoformat(result['leave_start']),
                                              datetime.fromisoformat(result['first']))
        result = apply_rules(result, group, effective, start+timedelta(hours=rule.normal_end_offset), breaks, arrangement, week_used)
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
