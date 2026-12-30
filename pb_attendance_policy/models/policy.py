import json
import math
from datetime import datetime, time, timedelta

import pytz
from markupsafe import Markup, escape
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.base.models.res_partner import _tz_get
from odoo.addons.pb_attendance_flow.models.hr_attendance import PB_ATT_CORRECTION_CTX, _CORR_TOKEN
from odoo.addons.pb_clock.models import clock_code
from odoo.addons.pb_hr_workforce.models.attendance_weekentry import OT_COLORS
from ..engine import calculate
from ..work_rules_engine import interval_hours

_SWEEP_SIZE = 200  # routine checks per rolling 15 minutes, shared across cron retries
_STATE_TOKEN = object()
_CALC_TOKEN = object()
_CALC_FIELDS = {'pb_calculation_json', 'pb_calculation_status', 'pb_normal_hours', 'pb_overtime_hours', 'pb_deduction_hours', 'pb_worked_hours', 'pb_calculation_checked_at'}


def manager(env):
    if not env.su and not env.user.has_group('hr_attendance.group_hr_attendance_manager'):
        raise AccessError(_('Attendance managers configure calculation policies.'))


class Policy(models.Model):
    _name = 'pb.attendance.policy'
    _description = 'Attendance calculation policy'
    _inherit = ['mail.thread']
    _check_company_auto = True

    name = fields.Char(required=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company)
    tz = fields.Selection(_tz_get, required=True, default='UTC', tracking=True)
    state = fields.Selection([('draft', 'Draft / review'), ('active', 'Active'), ('retired', 'Retired')], default='draft', required=True, tracking=True)
    capture_before = fields.Float(default=2., required=True, string='Capture before shift (hours)')
    capture_after = fields.Float(default=2., required=True, string='Capture after shift (hours)')
    night_premium = fields.Boolean(string='Calculate overlapping night-premium hours', default=False)
    night_start = fields.Float(string='Night starts (local hour)', default=22.)
    night_end = fields.Float(string='Night ends (local hour)', default=6.)
    band_ids = fields.One2many('pb.attendance.policy.band', 'policy_id', string='Additional lateness deductions', copy=True)
    shift_ids = fields.One2many('pb.attendance.policy.shift', 'policy_id', string='Shift calculation rules', copy=True)
    note = fields.Text(string='Source and assumptions')
    # Exact first/last is explicit; no alternate modes are silently inferred.
    pairing = fields.Selection([('first_last', 'First check-in / last check-out within assigned shift')], default='first_last', required=True)
    deduction_basis = fields.Selection([('worked', 'Additional deduction from hours already worked')], default='worked', required=True)
    allocation = fields.Selection([('start', 'Allocate the whole shift to its start date')], default='start', required=True)

    @api.constrains('capture_before', 'capture_after', 'night_start', 'night_end')
    def _bounds(self):
        for r in self:
            if not (0 <= r.capture_before <= 6 and 0 <= r.capture_after <= 6):
                raise ValidationError(_('Capture windows must be between zero and six hours.'))
            if not (0 <= r.night_start < 24 and 0 <= r.night_end < 24) or r.night_start == r.night_end:
                raise ValidationError(_('Enter distinct night start/end hours between zero and 24.'))

    def write(self, vals):
        manager(self.env)
        if any(r.state != 'draft' for r in self) and set(vals) - {'state'}:
            raise UserError(_('Duplicate an active policy to change its rules. Existing calculations keep their original policy.'))
        if 'state' in vals and self.env.context.get('_policy_state_action') is not _STATE_TOKEN:
            raise UserError(_('Use the Activate or Retire button.'))
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        manager(self.env)
        if any(v.get('state', 'draft') != 'draft' for v in vals_list):
            raise UserError(_('Create a draft policy first.'))
        return super().create(vals_list)

    def action_activate(self):
        manager(self.env)
        for p in self:
            if p.state != 'draft' or not p.shift_ids:
                raise UserError(_('A draft policy with shift rules is required.'))
            for category in ('worker', 'manager'):
                bands = p.band_ids.filtered(lambda b: b.category == category).sorted('minimum')
                cursor = 0.
                if not bands or any(not b.confirmed for b in bands):
                    raise UserError(_('Confirm every lateness band for both employee groups first.'))
                for b in bands:
                    if cursor is None or b.minimum != cursor:
                        raise UserError(_('Lateness bands must cover zero minutes upward without gaps or overlaps.'))
                    cursor = None if b.open_ended else b.maximum
                if cursor is not None:
                    raise UserError(_('The final lateness band must have no upper limit.'))
            p.with_context(_policy_state_action=_STATE_TOKEN).write({'state': 'active'})

    def action_retire(self):
        manager(self.env)
        self.with_context(_policy_state_action=_STATE_TOKEN).write({'state': 'retired'})

    def copy(self, default=None):
        name = self.name
        while name.endswith(' (revision)'):
            name = name.removesuffix(' (revision)')
        return super().copy(dict(default or {}, state='draft', name=name + ' (revision)'))

    def unlink(self):
        if any(p.state != 'draft' for p in self):
            raise UserError(_('Retain active and retired policies for audit.'))
        return super().unlink()


class PolicyChild(models.AbstractModel):
    _name = 'pb.attendance.policy.child'
    _description = 'Editable draft policy rule'

    @api.model_create_multi
    def create(self, vals_list):
        manager(self.env)
        records = super().create(vals_list)
        records._editable()
        return records

    def _editable(self):
        manager(self.env)
        if any(r.policy_id.state != 'draft' for r in self):
            raise UserError(_('Rules of an active or retired policy cannot be changed. Duplicate the policy.'))

    def write(self, vals):
        self._editable()
        result = super().write(vals)
        self._editable()
        return result

    def unlink(self):
        self._editable()
        return super().unlink()


class Band(models.Model):
    _name = 'pb.attendance.policy.band'
    _inherit = 'pb.attendance.policy.child'
    _description = 'Lateness deduction band'
    _order = 'category, minimum'
    policy_id = fields.Many2one('pb.attendance.policy', required=True, ondelete='cascade')
    company_id = fields.Many2one(related='policy_id.company_id', store=True)
    category = fields.Selection([('worker', 'Worker'), ('manager', 'Manager / supervisor')], required=True)
    minimum = fields.Float(string='From minutes (inclusive)', required=True)
    maximum = fields.Float(string='To minutes (exclusive)')
    open_ended = fields.Boolean(string='No upper limit')
    hours = fields.Float(string='Additional hours deducted')
    pay_late_minutes = fields.Boolean(string='Pay the missed minutes', default=False,
        help='Retain actual punches and lateness, but credit the missed start time for this band.')
    confirmed = fields.Boolean(string='Confirmed', default=False)
    note = fields.Char()

    @api.constrains('minimum', 'maximum', 'open_ended', 'hours')
    def _check_band(self):
        for b in self:
            if b.minimum < 0 or b.hours < 0 or b.hours > 24 or (not b.open_ended and b.maximum <= b.minimum):
                raise ValidationError(_('Enter a positive interval and a deduction between zero and 24 hours.'))


class ShiftRule(models.Model):
    _name = 'pb.attendance.policy.shift'
    _inherit = 'pb.attendance.policy.child'
    _description = 'Shift normal-hours and breaks'
    _check_company_auto = True
    policy_id = fields.Many2one('pb.attendance.policy', required=True, ondelete='cascade')
    company_id = fields.Many2one(related='policy_id.company_id', store=True)
    template_id = fields.Many2one('hr.shift.template', required=True, check_company=True)
    normal_end_offset = fields.Float(string='Normal window ends after (elapsed hours)', required=True, default=9.)
    break_start_offset = fields.Float(string='Unpaid break starts after (elapsed hours)', required=True, default=4.)
    break_hours = fields.Float(string='Unpaid break hours', required=True, default=1.)
    second_break_start_offset = fields.Float(string='Second break starts after (elapsed hours)', default=0.)
    second_break_hours = fields.Float(string='Second unpaid break hours', default=0.)
    normal_hours = fields.Float(string='Planned normal hours', compute='_normal')
    note = fields.Char(string='Source / inference')
    _unique = models.Constraint('UNIQUE(policy_id,template_id)', 'Each shift needs one calculation rule per policy.')

    def _break_offsets(self):
        self.ensure_one()
        return [(self.break_start_offset, self.break_hours)] + ([(self.second_break_start_offset, self.second_break_hours)] if self.second_break_hours else [])

    @api.depends('normal_end_offset', 'break_start_offset', 'break_hours', 'second_break_start_offset', 'second_break_hours')
    def _normal(self):
        for r in self:
            r.normal_hours = r.normal_end_offset - sum(max(0, min(hours, r.normal_end_offset-offset)) for offset, hours in r._break_offsets())

    @api.constrains('normal_end_offset', 'break_start_offset', 'break_hours', 'second_break_start_offset', 'second_break_hours', 'template_id')
    def _check_rule(self):
        for r in self:
            t = r.template_id
            span = (t.end_hour-t.start_hour) + (24 if t.is_overnight else 0)
            if not all(math.isfinite(v) for v in (r.normal_end_offset, r.break_start_offset, r.break_hours, r.second_break_start_offset, r.second_break_hours)):
                raise ValidationError(_('Break and shift hours must be finite numbers.'))
            intervals = [(offset, offset+hours) for offset, hours in r._break_offsets() if hours]
            if r.second_break_hours < 0 or any(a < 0 or b > span for a,b in intervals) or (len(intervals) == 2 and max(intervals[0][0], intervals[1][0]) < min(intervals[0][1], intervals[1][1])):
                raise ValidationError(_('Unpaid breaks must fit inside the shift and must not overlap.'))
            if not 0 < r.normal_end_offset <= span or r.break_start_offset < 0 or r.break_hours < 0 or r.break_start_offset+r.break_hours > span:
                raise ValidationError(_('Normal hours and the unpaid break must fit inside the shift.'))


class Employee(models.Model):
    _inherit = 'hr.employee'
    pb_attendance_category = fields.Selection([('worker', 'Worker'), ('manager', 'Manager / supervisor')], string='Attendance deduction group', groups='hr.group_hr_user')
    pb_attendance_policy_id = fields.Many2one('pb.attendance.policy', string='Attendance calculation policy', check_company=True, groups='hr.group_hr_user')



class Roster(models.Model):
    _inherit = 'hr.shift.planning'
    pb_policy_id = fields.Many2one('pb.attendance.policy', string='Calculation policy', check_company=True)
    pb_day_kind = fields.Selection([('weekday', 'Normal working day'), ('weekend', 'Rest-day overtime'), ('holiday', 'Public-holiday overtime')], default='weekday', required=True)
    pb_category = fields.Selection([('worker', 'Worker'), ('manager', 'Manager / supervisor')], string='Group for this shift', help='Blank uses the employee setting. Fixed when attendance is generated, preserving history when an employee changes role.')
    pb_inferred = fields.Boolean(string='Suggested from punch history')
    pb_evidence = fields.Text(string='Pattern evidence / assumptions')
    pb_calculation_json = fields.Text(readonly=True, copy=False)
    pb_calculation_status = fields.Char(readonly=True, copy=False)
    pb_calculation_checked_at = fields.Datetime(string='Last calculation check', readonly=True, copy=False, index=True)
    pb_calculation_summary = fields.Html(compute='_calculation_summary', string='Calculation detail')
    pb_normal_hours = fields.Float(string='Payable normal hours', readonly=True, copy=False)
    pb_overtime_hours = fields.Float(string='Payable overtime hours', readonly=True, copy=False)
    pb_deduction_hours = fields.Float(string='Additional deduction hours', readonly=True, copy=False)
    pb_worked_hours = fields.Float(string='Worked hours after break', readonly=True, copy=False)
    pb_attendance_id = fields.Many2one('hr.attendance', readonly=True, copy=False, ondelete='restrict')
    pb_corrected_in = fields.Datetime(readonly=True, copy=False)
    pb_corrected_out = fields.Datetime(readonly=True, copy=False)

    @api.depends('pb_calculation_json')
    def _calculation_summary(self):
        for r in self:
            data = json.loads(r.pb_calculation_json or '{}')
            if not data:
                r.pb_calculation_summary = '<p>Preview this shift to see the calculation.</p>'
                continue
            if data.get('error'):
                r.pb_calculation_summary = Markup('<p>%s</p>') % escape(data['error'])
                continue
            rows = [('First check-in', data.get('first', '')), ('Last check-out', data.get('last', '')),
                    ('Late by (minutes)', round(data.get('late_minutes', 0), 2)),
                    ('Unpaid break (hours)', round(data.get('break_hours', 0), 4)),
                    ('Worked after break (hours)', round(data.get('worked_hours', 0), 4)),
                    ('Additional deduction (hours)', round(data.get('penalty_hours', 0), 4)),
                    ('Payable normal (hours)', round(data.get('normal_hours', 0), 4)),
                    ('Payable overtime (hours)', round(data.get('overtime_hours', 0), 4)),
                    ('Night premium overlap (hours)', round(data.get('night_hours', 0), 4))]
            if data.get('leave_start'):
                rows.insert(2, ('Approved time off until', datetime.fromisoformat(data['leave_start']).strftime('%H:%M')))
            if data.get('leave_times'):
                spans = ', '.join('–'.join(datetime.fromisoformat(v).strftime('%H:%M') for v in span)
                                  for span in data['leave_times'])
                rows.insert(2, ('Approved time off, not counted as late', spans))
            r.pb_calculation_summary = Markup('<table class="table table-sm">%s</table>') % Markup('').join(
                Markup('<tr><th>%s</th><td>%s</td></tr>') % (escape(k), escape(v)) for k, v in rows)

    @api.constrains('employee_id', 'company_id', 'pb_policy_id', 'shift_template_id', 'date', 'start_datetime', 'end_datetime')
    def _policy_scope(self):
        for r in self.filtered('pb_policy_id'):
            if r.company_id != r.employee_id.company_id or r.pb_policy_id.company_id != r.company_id or r.shift_template_id.company_id != r.company_id:
                raise ValidationError(_('Employee, shift and policy must belong to the same company.'))
            start = pytz.utc.localize(r.start_datetime).astimezone(pytz.timezone(r.pb_policy_id.tz))
            if start.date() != r.date or r.end_datetime <= r.start_datetime or r.end_datetime-r.start_datetime > timedelta(hours=24):
                raise ValidationError(_('Use the local shift start date and a positive shift duration of at most 24 hours.'))

    @api.constrains('employee_id', 'date', 'state')
    def _check_employment_start(self):
        for shift in self:
            if shift.state not in ('draft', 'published'):
                continue
            joined = shift.employee_id.sudo().date_of_joining
            if joined and shift.date and shift.date < joined:
                raise ValidationError(_('This shift is before the employee joined. Check the shift date or the joining date.'))

    @api.onchange('employee_id')
    def _onchange_policy_employee(self):
        self.pb_policy_id = self.employee_id.pb_attendance_policy_id

    @api.model_create_multi
    def create(self, vals_list):
        for v in vals_list:
            if set(v) & (_CALC_FIELDS | {'pb_attendance_id', 'pb_corrected_in', 'pb_corrected_out'}):
                raise AccessError(_('Calculated fields are filled by the calculation workflow.'))
            if 'pb_policy_id' not in v and v.get('employee_id'):
                p = self.env['hr.employee'].browse(v['employee_id']).pb_attendance_policy_id
                if p:
                    v['pb_policy_id'] = p.id
        return super().create(vals_list)

    def write(self, vals):
        if (set(vals) & (_CALC_FIELDS | {'pb_attendance_id', 'pb_corrected_in', 'pb_corrected_out'})) and self.env.context.get('_attendance_calc') is not _CALC_TOKEN:
            raise AccessError(_('Use Preview or Recalculate to update calculated hours.'))
        if set(vals) & {'employee_id', 'date', 'start_datetime', 'end_datetime', 'shift_template_id', 'pb_policy_id', 'pb_day_kind', 'pb_category', 'state'} and self.env.context.get('_attendance_calc') is not _CALC_TOKEN:
            for r in self.filtered('pb_attendance_id'):
                reason = self.env['pb.clock.pairing']._guards(r.employee_id, {r.date}).get(r.date)
                if reason:
                    raise UserError(reason)
                if set(vals) & {'employee_id', 'date', 'state'}:
                    raise UserError(_('This roster has generated attendance. Use an attendance correction; do not move its source shift.'))
        return super().write(vals)

    def unlink(self):
        if self.filtered('pb_attendance_id'):
            raise UserError(_('A roster with generated attendance must be retained for audit.'))
        return super().unlink()

    def _pb_clock_codes(self, code):
        """The numbers a clock may have sent for this person, or None.

        WFSETUP P10b (owner ruling R8): the identity convention of the clock
        matcher itself (`pb.clock.pairing._code_index`) — exact number first,
        then leading zeros ignored when exactly one person holds that
        zero-free number. A number whose zero-free form two people share, or
        whose exact spelling is somebody else's, is ambiguous (None): the
        calculation refuses rather than take another person's punches. Every
        spelling that resolves to this person is searched, so a clock that
        drops zeros ("12" for badge "012") and one that adds them are both read.
        """
        if not code.isdigit():
            return {code}
        candidates = sorted(clock_code.variants(code))
        detail = {}
        index = self.env['pb.clock.pairing']._code_index(self.company_id, candidates, detail)
        if detail.get('shared') or index.get(code) != self.employee_id:
            return None
        return {v for v in candidates if index.get(v) == self.employee_id}

    def _policy_breaks(self, rule, start):
        return [(start+timedelta(hours=o), start+timedelta(hours=o+h)) for o, h in rule._break_offsets()]

    # ------------------------------------------------- part-day leave (V3-D)
    def _pb_leave_clock(self, leave, period=None):
        """(from, to) of a leave on the clock of this shift.

        The leave form holds clock times (or a half day of the work calendar).
        They are read in the attendance rules' zone, the zone pay reads every
        clock time in (`attendance_zone`): the zone saved on the person may
        only be where a browser signed in, and the leave record stored its
        moments with that one. The leave form cannot hold 24:00, so 23:59
        means the next midnight, and 00:01 the midnight before."""
        zone = pytz.timezone(self.pb_policy_id.tz)
        if period:
            first = last = self.date
            low, high = leave._get_hour_from_to(first, last, period)
        else:
            first, last = leave.request_date_from, leave.request_date_to
            low, high = leave.request_hour_from, leave.request_hour_to
            if not low or not high:
                # the leave record's own reading of an empty time
                start, stop = leave._get_hour_from_to(first, last)
                low, high = low or start, high or stop

        def at(day, hour):
            minutes = round(hour * 60)
            if minutes >= 24 * 60 - 1:
                day, minutes = day + timedelta(days=1), 0
            elif minutes <= 1:
                minutes = 0
            return zone.localize(datetime.combine(day, time(minutes // 60, minutes % 60)))
        return at(first, low), at(last, high)

    def _pb_whole_day_leave(self, leave):
        """Does this request cover the whole of this shift? Hours are read on
        the shift's clock; every other kind as `_pb_leave_covers` does."""
        self.ensure_one()
        if not leave.request_unit_hours or not self.pb_policy_id:
            return self._pb_leave_covers(leave, self)
        low, high = self._pb_leave_clock(leave)
        return low <= pytz.utc.localize(self.start_datetime) and high >= pytz.utc.localize(self.end_datetime)

    def _pb_last_day(self):
        """The date this shift ends on, by the clock of its rules. A shift that
        ends at midnight ends on the day it started."""
        self.ensure_one()
        if not self.pb_policy_id or not self.end_datetime:
            return self.date
        end = pytz.utc.localize(self.end_datetime - timedelta(minutes=1)).astimezone(pytz.timezone(self.pb_policy_id.tz))
        return max(self.date, end.date())

    def _pb_leave_on_shift(self, leave):
        """Can this request touch this shift, by its dates? The hours after
        midnight of a night shift are asked for on the next date."""
        return (leave.request_date_from <= self.date <= leave.request_date_to
                or bool(leave.request_unit_hours) and self.date < leave.request_date_from <= self._pb_last_day())

    def _pb_part_day_leaves(self):
        """Approved leave over PART of this shift. Leave over the whole day is a
        clash with clock records and never changes the calculation; waiting
        leave changes nothing until it is approved. Leave is not counted on a
        public holiday, in pay or here: a worked holiday stays as it is, also
        when its overtime is decided and it cannot be calculated again."""
        self.ensure_one()
        last = self._pb_last_day()
        leaves = self._pb_leaves_between(last)
        leaves = leaves.filtered(lambda leave: self._pb_leave_on_shift(leave) and not self._pb_whole_day_leave(leave))
        if leaves:
            holidays = self._pb_holidays_between(last)
            if self.date in holidays:
                return leaves.browse()
            leaves = leaves.filtered(lambda leave: max(self.date, leave.request_date_from) not in holidays)
        return leaves

    def _pb_leaves_between(self, last):
        """The person's approved leave from this shift's date to ``last``."""
        return self.env['hr.leave'].sudo().search([
            ('employee_id', '=', self.employee_id.id), ('state', '=', 'validate'),
            ('request_date_from', '<=', last), ('request_date_to', '>=', self.date)])

    def _pb_holidays_between(self, last):
        return self.env['pb.clock.payroll'].sudo()._holidays(
            self.employee_id.sudo(), self.date, last).get(self.employee_id.id, ())

    def _pb_leave_span(self, leave):
        """(from, to) of a part-day leave on this day, on the shift's clock."""
        if leave.request_unit_hours:
            return self._pb_leave_clock(leave)
        morning = self.date == leave.request_date_to and leave.request_date_to_period == 'am'
        return self._pb_leave_clock(leave, 'morning' if morning else 'afternoon')

    def _pb_worked_normal(self):
        """(start, end of the normal hours, breaks) of this shift."""
        zone = pytz.timezone(self.pb_policy_id.tz)
        start = pytz.utc.localize(self.start_datetime).astimezone(zone)
        end = pytz.utc.localize(self.end_datetime).astimezone(zone)
        rule = self.pb_policy_id.shift_ids.filtered(lambda r: r.template_id == self.shift_template_id)[:1]
        if not rule:
            return start, end, []
        # An automatic match stretches the end to the last clock-out, so the
        # end of the normal hours is the one that counts.
        return start, min(end, start+timedelta(hours=rule.normal_end_offset)), self._policy_breaks(rule, start)

    def _pb_leave_problem(self, leave):
        """Why part-day leave on these worked shifts of one day cannot be paid
        without a person looking at it, as a blocker code; None when it can.

        * `leave_hours`: the leave module counted no hours, or fewer than the
          leave lasts without the breaks in it (2 minutes are allowed), so part
          of it is outside the work calendar;
        * `leave_outside`: the leave does not touch any of the shifts."""
        shifts = [(row._pb_leave_span(leave), row._pb_worked_normal()) for row in self]
        if leave.request_unit_hours:
            counted = leave.number_of_hours or 0.0
            due = min((interval_hours(low, high, breaks) for (low, high), (_start, _end, breaks) in shifts), default=0.0)
            if counted <= 0 or counted < due - 2 / 60 - 1e-6:
                return 'leave_hours'
        if not any(low < end and high > start for (low, high), (start, end, _breaks) in shifts):
            return 'leave_outside'
        return None

    def _pb_leave_windows(self, leaves, start, boundary, end, breaks):
        """[(from, to)] of the part-day leaves that overlap this shift.

        A half day is first the morning or the afternoon of the work calendar:
        one that does not overlap the shift is not leave from this shift. On a
        day shift with one clear break it is then cut where the approved
        afternoon is cut, at the end of that break."""
        windows = []
        for leave in leaves:
            low, high = self._pb_leave_span(leave)
            if not leave.request_unit_hours:
                morning = self.date == leave.request_date_to and leave.request_date_to_period == 'am'
                if low >= end or high <= start:
                    continue
                middle = self._afternoon_start(start, boundary, breaks)
                if morning:
                    low, high = min(low, start), middle or high
                elif middle:
                    low, high = middle, end
            if low < end and high > max(low, start):
                windows.append((low, high))
        return windows

    @staticmethod
    def _pb_leave_away(windows, breaks, due, first):
        """[[from, to]] of the approved leave between the moment the person was
        due and the first clock-in, as it is saved in the result. Approved leave
        is never late time. A break that follows straight on goes with the
        leave, as in `_pb_leave_end`; every other break counts as before."""
        spans = []
        for low, high in sorted(windows):
            while any(a <= high < b for a, b in breaks):
                high = max(b for a, b in breaks if a <= high < b)
            low, high = max(low, due), min(high, first)
            if spans and low <= spans[-1][1]:
                low = spans[-1][1]
                if low < high:
                    spans[-1][1] = high
            elif low < high:
                spans.append([low, high])
        return [[low.isoformat(), high.isoformat()] for low, high in spans]

    @staticmethod
    def _pb_leave_saved(proof):
        """What a saved result says about approved leave. A result from before
        leave after the start of the shift was read holds no `leave_times`."""
        return proof.get('leave_start') or None, proof.get('leave_times') or None

    def _pb_leave_start_now(self):
        """The `leave_start` a calculation would save today, or None."""
        return self._pb_leave_now()[0]

    def _pb_leave_now(self, first=None):
        """What `_pb_leave_saved` would give for a calculation made today with
        this first clock-in (the text kept in the result)."""
        read = self._pb_leave_read(first)
        if not read:
            return None, None
        away = [[low.isoformat(), high.isoformat()] for low, high in read['away']]
        return read['leave_end'].isoformat() if read['leave_end'] > read['start'] else None, away or None

    def _pb_leave_read(self, first=None):
        """The approved part-day leave as the calculation reads it: the start
        of the shift, when the leave over it ends, the leave between that and
        ``first``, and every leave window. None when the rules have no single
        line for this shift."""
        self.ensure_one()
        rule = self.pb_policy_id.shift_ids.filtered(lambda r: r.template_id == self.shift_template_id)
        if len(rule) != 1:
            return None
        zone = pytz.timezone(self.pb_policy_id.tz)
        start = pytz.utc.localize(self.start_datetime).astimezone(zone)
        end = pytz.utc.localize(self.end_datetime).astimezone(zone)
        boundary = start+timedelta(hours=rule.normal_end_offset)
        breaks = self._policy_breaks(rule, start)
        windows = self._pb_leave_windows(self._pb_part_day_leaves(), start, boundary, end, breaks)
        if self._approved_afternoon():
            start = self._afternoon_start(start, boundary, breaks) or start
        leave_end = self._pb_leave_end(start, end, windows, breaks)
        away = self._pb_leave_away(windows, breaks, max(start, leave_end), datetime.fromisoformat(first)) if first else []
        return {'start': start, 'leave_end': leave_end, 'windows': windows,
                'away': [tuple(map(datetime.fromisoformat, span)) for span in away]}

    def _pb_day_used(self, proof):
        """The part of a day that work has used up: paid hours, hours taken
        off, and working hours missed by coming in late. Leave may only pay
        what is left, so it never gives back a late deduction or late time."""
        self.ensure_one()
        rule = self.env['pb.attendance.policy.shift'].sudo().browse(proof.get('shift_rule_id') or 0).exists()
        if not rule or rule.normal_hours <= 0:
            return 1.0
        start = pytz.utc.localize(self.start_datetime).astimezone(pytz.timezone(self.pb_policy_id.tz))
        due = max([start] + [datetime.fromisoformat(proof[k]) for k in ('afternoon_start', 'leave_start') if proof.get(k)])
        first = min(datetime.fromisoformat(proof['first']), start+timedelta(hours=rule.normal_end_offset))
        away = [tuple(map(datetime.fromisoformat, span)) for span in proof.get('leave_times') or ()]
        late = max(0., interval_hours(due, first, self._policy_breaks(rule, start) + away) - float(proof.get('grace_hours') or 0.0))
        # a rest-day or holiday shift is paid as overtime
        paid = proof.get('normal_hours') if (proof.get('day_kind') or 'weekday') == 'weekday' else proof.get('overtime_hours')
        return (float(paid or 0.0) + float(proof.get('penalty_hours') or 0.0) + late) / rule.normal_hours

    @staticmethod
    def _pb_leave_end(start, end, windows, breaks):
        """When the leave over the start of the shift is over; `start` itself
        when no leave sits there. A break that follows straight on is not
        working time either: leave until 11:30 before a break until 12:30
        means the person is due at 12:30."""
        due = start
        while True:
            later = max([high for low, high in windows if low <= due < high], default=due)
            if later > start:
                later = max([high for low, high in breaks if low <= later < high], default=later)
            if later <= due:
                return min(due, end)
            due = later

    @staticmethod
    def _pb_counted_from(start, leave_end, first):
        """The start the calculation uses. Coming in before the leave is over is
        not late, and that time is worked time: count from the clock-in, never
        from before the shift."""
        return min(leave_end, max(start, first))

    def _pb_day_closed(self):
        try:
            self._assert_unfrozen()
        except UserError:
            return True
        return False

    def _pb_leave_changed(self):
        """A day whose times come from an applied correction is not calculated
        again by the routine check. Leave decided afterwards must still reach
        it: the corrected times are kept, only the leave is read again."""
        if not (self.pb_corrected_in and self.pb_corrected_out and self.pb_attendance_id) or self._pb_day_closed():
            return False
        if self.env['hr.attendance.correction'].sudo().search_count([
                ('employee_id', '=', self.employee_id.id), ('date', '=', self.date),
                ('state', 'not in', ['approved', 'refused'])], limit=1):
            return False
        saved = self.pb_attendance_id._pb_policy_values()
        return self._pb_leave_now(saved.get('first')) != self._pb_leave_saved(saved)

    def _policy_calculate(self):
        self.ensure_one()
        policy = self.pb_policy_id
        rule = policy.shift_ids.filtered(lambda r: r.template_id == self.shift_template_id)
        if not policy or len(rule) != 1:
            return {'error': 'Choose a policy containing this shift template.'}
        category = self.pb_category or self.employee_id.pb_attendance_category
        if not category:
            return {'error': 'Set the employee attendance deduction group.'}
        zone = pytz.timezone(policy.tz)
        start = pytz.utc.localize(self.start_datetime).astimezone(zone)
        end = pytz.utc.localize(self.end_datetime).astimezone(zone)
        before, after = self._work_capture()
        low, high = start-timedelta(hours=before), end+timedelta(hours=after)
        # Reject overlapping capture windows: never assign one punch to two shifts.
        others = self.search([('employee_id', '=', self.employee_id.id), ('id', '!=', self.id),
            ('state', '!=', 'cancelled'), ('start_datetime', '<', (high+timedelta(hours=6)).astimezone(pytz.utc).replace(tzinfo=None)),
            ('end_datetime', '>', (low-timedelta(hours=6)).astimezone(pytz.utc).replace(tzinfo=None))])
        others = others.filtered(lambda o:
            pytz.utc.localize(o.start_datetime)-timedelta(hours=o._work_capture()[0] if o.pb_policy_id else 0) < high
            and pytz.utc.localize(o.end_datetime)+timedelta(hours=o._work_capture()[1] if o.pb_policy_id else 0) > low)
        if others:
            return {'error': 'Another shift overlaps this capture window. Review the roster or shorten capture windows.'}
        code = (self.employee_id.pb_clock_code or self.employee_id.barcode or '').strip()
        if not code:
            return {'error': 'Employee has no clock number or badge ID.'}
        codes = self._pb_clock_codes(code)
        if codes is None:
            return {'error': 'Clock number is ambiguous. Set a unique clock number.'}
        events = self.env['pb.clock.connector.event'].search([
            ('company_id', '=', self.company_id.id), ('user_code', 'in', list(codes)),
            ('state', 'in', ['ready', 'posted', 'duplicate']),
            ('punch_local', '>=', low.replace(tzinfo=None)), ('punch_local', '<=', high.replace(tzinfo=None)),
            ('connector_id.tz', '=', policy.tz)])
        points = []
        for e in events:
            try:
                points.append(zone.localize(e.punch_local, is_dst=None))
            except (pytz.AmbiguousTimeError, pytz.NonExistentTimeError):
                return {'error': 'A punch falls in an ambiguous clock-change interval. Review its time zone.'}
        ledger = self.env['pb.clock.punch'].search([('employee_id', '=', self.employee_id.id),
            ('punch_utc', '>=', low.astimezone(pytz.utc).replace(tzinfo=None)),
            ('punch_utc', '<=', high.astimezone(pytz.utc).replace(tzinfo=None)),
            ('state', 'in', ['matched', 'paired', 'middle', 'held', 'ignored_duplicate_tap'])])
        points.extend(pytz.utc.localize(p.punch_utc).astimezone(zone) for p in ledger)
        if any(p.attendance_id and p.attendance_id != self.pb_attendance_id for p in ledger):
            return {'error': 'A punch is already linked to other attendance. Review both shifts.'}
        if self.pb_corrected_in and self.pb_corrected_out:
            points = [pytz.utc.localize(dt).astimezone(zone) for dt in (self.pb_corrected_in, self.pb_corrected_out)]
            if points[0] < low or points[-1] > high:
                return {'error': 'Approved correction is outside this shift capture window. Review the roster.'}
        if high.astimezone(pytz.utc).replace(tzinfo=None) > fields.Datetime.now():
            return {'error': 'This shift capture window has not finished yet.'}
        breaks = self._policy_breaks(rule, start)
        bands = [{'category': b.category, 'minimum': b.minimum,
                  'maximum': None if b.open_ended else b.maximum, 'hours': b.hours, 'confirmed': b.confirmed, 'pay_late_minutes': b.pay_late_minutes} for b in policy.band_ids]
        night_intervals = []
        if policy.night_premium:
            for offset in (-1, 0, 1, 2):
                midnight = datetime.combine(start.date()+timedelta(days=offset), time.min)
                a = midnight + timedelta(hours=policy.night_start)
                b = midnight + timedelta(hours=policy.night_end, days=1 if policy.night_end < policy.night_start else 0)
                night_intervals.append((zone.localize(a, is_dst=None), zone.localize(b, is_dst=None)))
        boundary = start+timedelta(hours=rule.normal_end_offset)
        # Approved leave over the start of the shift: lateness counts from the
        # end of the leave. Leave later on, before the first clock-in, is taken
        # out of the late time. `_pb_policy_valid` hands in the saved times for
        # a closed day, sealed so no caller can choose them.
        sealed = self.env.context.get('_pb_saved_leave_start')
        if isinstance(sealed, tuple) and sealed[0] is _CALC_TOKEN:
            windows, leave_end = [], datetime.fromisoformat(sealed[1]) if sealed[1] else None
            away = sealed[2] or []
        else:
            leaves = self._pb_part_day_leaves()
            windows, leave_end = self._pb_leave_windows(leaves, start, boundary, end, breaks), None
            away = None
        afternoon = self._approved_afternoon()
        if afternoon:
            resume = self._afternoon_start(start, boundary, breaks)
            if not resume or self.pb_day_kind != 'weekday':
                return {'error': 'Check the approved afternoon and the day shift break.'}
            if points and min(points) < resume-timedelta(hours=before):
                return {'error': 'Check the morning punch against the approved afternoon.'}
            start = resume
        # With an approved afternoon as well, the later of the two starts wins.
        leave_end = leave_end or self._pb_leave_end(start, end, windows, breaks)
        counted = self._pb_counted_from(start, leave_end, min(points)) if points and leave_end > start else start
        if away is None:
            away = self._pb_leave_away(windows, breaks, max(start, leave_end), min(points)) if points else []
        if counted >= boundary:
            result = {'error': _('Approved time off covers all the normal hours of this shift. Check the clock times.')}
        else:
            result = calculate(points, counted, boundary, end, breaks, bands, category, self.pb_day_kind, night_intervals,
                               [tuple(map(datetime.fromisoformat, span)) for span in away])
        if leave_end > start:
            result['leave_start'] = leave_end.isoformat()
        if away:
            result['leave_times'] = away
        if afternoon:
            result['afternoon_start'] = start.isoformat()
        result.update(policy_id=policy.id, shift_rule_id=rule.id, roster_id=self.id, employee_id=self.employee_id.id,
                      work_date=str(self.date), source_event_ids=events.ids, pairing='first_last', category=category,
                      policy_state=policy.state, source_punch_ids=ledger.ids, corrected=bool(self.pb_corrected_in))
        return result

    def action_preview_calculation(self):
        manager(self.env)
        for r in self:
            result = r._policy_calculate()
            if r.pb_attendance_id:
                raise UserError(_('Use Recalculate for a shift already sent to timesheets.'))
            r.with_context(_attendance_calc=_CALC_TOKEN).write({'pb_calculation_json': json.dumps(result, indent=2, ensure_ascii=False),
                     'pb_calculation_status': result.get('error') or 'Preview calculated; not yet sent to payroll',
                     'pb_normal_hours': result.get('normal_hours', 0.),
                     'pb_overtime_hours': result.get('overtime_hours', 0.),
                     'pb_deduction_hours': result.get('penalty_hours', 0.),
                     'pb_worked_hours': result.get('worked_hours', 0.)})
        return True

    def action_recalculate(self):
        manager(self.env)
        for r in self:
            r._process_calculation()
        return True

    def _process_calculation(self):
        self.ensure_one()
        if self.state != 'published' or self.pb_policy_id.state != 'active':
            raise UserError(_('Publish the roster and activate its confirmed policy before sending hours to timesheets.'))
        Pair = self.env['pb.clock.pairing']
        guard = Pair._guards(self.employee_id, {self.date}).get(self.date)
        sanctioned = self.env.context.get(PB_ATT_CORRECTION_CTX) is _CORR_TOKEN
        if sanctioned:
            self._assert_unfrozen()
        if guard and not sanctioned and not self._pb_leave_changed():
            return False
        result = self._policy_calculate()
        if result.get('error'):
            # Existing calculated hours must not survive a changed/erroring
            # source unnoticed: approval/payroll verifies the live proof too.
            self.with_context(_attendance_calc=_CALC_TOKEN).write({'pb_calculation_status': result['error']})
            return False
        ci = datetime.fromisoformat(result['first']).astimezone(pytz.utc).replace(tzinfo=None)
        co = datetime.fromisoformat(result['last']).astimezone(pytz.utc).replace(tzinfo=None)
        Att = self.env['hr.attendance']
        overlap = Att.search([('employee_id', '=', self.employee_id.id), ('id', '!=', self.pb_attendance_id.id or 0),
            ('check_in', '<', co), '|', ('check_out', '=', False), ('check_out', '>', ci)], limit=1)
        if overlap:
            raise UserError(_('Existing attendance overlaps this shift. Review it before calculating.'))
        Req = self.env['hr.overtime.request']
        existing = Req.search([('employee_id', '=', self.employee_id.id), ('date', '=', self.date), ('state', '!=', 'refused')])
        if any(o.pb_policy_roster_id != self or o.state != 'draft' for o in existing):
            raise UserError(_('Overtime for this day has already been entered or submitted. Review it before recalculating.'))
        raw = json.dumps(result, sort_keys=True, ensure_ascii=False)
        values = {'check_in': ci, 'check_out': co, 'pb_policy_proof': raw}
        if self.pb_attendance_id:
            row = self.pb_attendance_id
            if any(row[k] != v for k, v in values.items()):
                row.with_context(_attendance_calc=_CALC_TOKEN).write(values)
        else:
            row = Att.with_context(_attendance_calc=_CALC_TOKEN).create(dict(values,
                employee_id=self.employee_id.id, pb_entry_source='device', pb_policy_roster_id=self.id))
        kind = 'weekday' if self.pb_day_kind == 'weekday' else self.pb_day_kind
        existing.filtered(lambda o: o.overtime_type not in (kind, 'night')).unlink()
        existing = existing.exists()
        hours = result['overtime_hours']
        own = existing.filtered(lambda r: r.overtime_type == kind)
        if len(own) > 1:
            raise UserError(_('Multiple generated overtime rows exist. Review this day.'))
        if hours:
            vals = {'planned_hours': hours, 'actual_hours': hours,
                    'reason': result.get('overtime_change_reason') or 'Calculated from assigned shift and retained first/last punches; approval required.'}
            if own:
                own.with_context(_attendance_calc=_CALC_TOKEN).write(vals)
            else:
                Req.with_context(_attendance_calc=_CALC_TOKEN).create(dict(vals, employee_id=self.employee_id.id,
                    company_id=self.company_id.id, date=self.date, overtime_type=kind, pb_policy_roster_id=self.id))
        elif own:
            own.unlink()
        night = existing.exists().filtered(lambda r: r.overtime_type == 'night')
        night_hours = result['night_hours']
        if len(night) > 1:
            raise UserError(_('Multiple night premium entries exist. Review this day.'))
        if night_hours:
            nv = {'planned_hours': night_hours, 'actual_hours': night_hours,
                  'reason': 'Night premium overlapping calculated worked hours; approval required.'}
            if night:
                night.with_context(_attendance_calc=_CALC_TOKEN).write(nv)
            else:
                Req.with_context(_attendance_calc=_CALC_TOKEN).create(dict(nv, employee_id=self.employee_id.id,
                    company_id=self.company_id.id, date=self.date, overtime_type='night', pb_policy_roster_id=self.id))
        elif night:
            night.unlink()
        # Refresh stored draft rates on recalculation, including old rows
        # created without a nationality. Approved requests are guarded above.
        existing.exists()._compute_overtime_config()
        self.with_context(_attendance_calc=_CALC_TOKEN).write({
            'pb_category': result['category'],
            'pb_attendance_id': row.id, 'pb_calculation_json': raw,
            'pb_calculation_status': result.get('overtime_review') or 'In timesheets; attendance and overtime approval required',
            'pb_normal_hours': result['normal_hours'], 'pb_overtime_hours': hours,
            'pb_deduction_hours': result['penalty_hours'], 'pb_worked_hours': result['worked_hours']})
        Punch = self.env['pb.clock.punch']
        current = Punch.browse(result['source_punch_ids'])
        previous = Punch.search([('attendance_id', '=', row.id), ('state', 'in', ['paired', 'middle'])])
        for p in previous - current:
            Pair._apply(p, {'attendance_id': False, 'work_day': False, 'state': 'matched', 'note': False})
        for p in current:
            Pair._apply(p, {'attendance_id': row.id, 'work_day': self.date,
                'state': 'paired' if p.punch_utc in (ci, co) else 'middle', 'note': False})
        return True

    def _assert_unfrozen(self):
        self.ensure_one()
        if 'pb.wf.lock' in self.env and self.env['pb.wf.lock'].sudo()._locked_dates(self.company_id, [self.date]):
            raise UserError(_('Reopen the closed day before applying this correction.'))
        if 'pb.timesheet.freeze' in self.env and self.env['pb.timesheet.freeze'].sudo().frozen_map([(self.employee_id.id, self.date)]):
            raise UserError(_('Return or reopen the weekly timesheet before applying this correction.'))

    @api.model
    def _policy_batch(self, domain, now, limit):
        """Prioritise new work and late punches over a rolling safety sweep.

        Only rank ids already visible under the job user's roster rules. The
        broad time/code matches are hints, never the source of calculated
        hours. The normal calculator still resolves clock identity, capture
        windows, approvals, frozen days and corrections.
        """
        scope = self.search(domain, order='id')
        if not scope:
            return self.browse(), 0
        self.env['pb.clock.punch'].flush_model(['employee_id', 'punch_utc', 'write_date'])
        self.env['pb.clock.connector.event'].flush_model(
            ['company_id', 'user_code', 'punch_local', 'write_date'])
        self.env['hr.employee'].flush_model(['pb_clock_code', 'barcode'])
        self.flush_model(['pb_calculation_checked_at', 'write_date', 'employee_id',
                          'company_id', 'start_datetime', 'end_datetime'])
        # A retry after a cron time slice must not renew the entire sweep.
        # Count recent completions across invocations, not just this batch.
        # The one-second tolerance covers ORM write stamps with subseconds.
        self.env.cr.execute("""
            WITH scope AS MATERIALIZED (
                SELECT s.id, s.date, s.employee_id, s.company_id, s.start_datetime,
                       s.end_datetime, s.pb_calculation_checked_at AS checked,
                       s.write_date, ltrim(trim(coalesce(nullif(trim(e.pb_clock_code), ''),
                                                        e.barcode)), '0') AS code
                  FROM hr_shift_planning s
                  JOIN hr_employee e ON e.id = s.employee_id
                 WHERE s.id = ANY(%s)
            ), due AS MATERIALIZED (
                SELECT *, checked + interval '1 second' AS cutoff
                  FROM scope WHERE checked IS NULL OR checked <= %s
            ), changed AS (
                SELECT id FROM due WHERE checked IS NULL OR write_date >= cutoff
                UNION
                SELECT d.id FROM due d JOIN pb_clock_punch p
                    ON p.employee_id = d.employee_id AND p.write_date >= d.cutoff
                   AND p.write_date >= (SELECT min(cutoff) FROM due)
                   AND p.punch_utc BETWEEN d.start_datetime - interval '1 day'
                                       AND d.end_datetime + interval '1 day'
                UNION
                SELECT d.id FROM due d JOIN pb_clock_connector_event ev
                    ON ev.company_id = d.company_id AND ev.write_date >= d.cutoff
                   AND ev.write_date >= (SELECT min(cutoff) FROM due)
                   AND ltrim(trim(ev.user_code), '0') = d.code
                   AND ev.punch_local BETWEEN d.start_datetime - interval '1 day'
                                          AND d.end_datetime + interval '1 day'
            ), ranked AS (
                SELECT d.id, d.checked, d.date, c.id IS NOT NULL AS urgent,
                       row_number() OVER (PARTITION BY c.id IS NULL
                                          ORDER BY d.checked NULLS FIRST, d.date, d.id) AS position
                  FROM due d LEFT JOIN changed c ON c.id = d.id
            )
            SELECT id, count(*) OVER () FROM ranked
             WHERE urgent OR position <= %s - (SELECT count(*) FROM scope WHERE checked > %s)
             ORDER BY urgent DESC, checked NULLS FIRST, date, id LIMIT %s
        """, (scope.ids, now - timedelta(minutes=15), _SWEEP_SIZE, now - timedelta(minutes=15), limit))
        batch = self.env.cr.fetchall()
        return self.browse([r[0] for r in batch]), batch[0][1] if batch else 0

    @api.model
    def _cron_policy_calculate(self, limit=100):
        now = fields.Datetime.now()
        domain = [('state', '=', 'published'), ('pb_policy_id.state', '=', 'active'),
                  ('end_datetime', '<', now),
                  ('date', '>=', fields.Date.today()-timedelta(days=35))]
        rows, remaining = self._policy_batch(domain, now, limit)
        cron = self.env['ir.cron']
        cron._commit_progress(remaining=remaining)
        for row in rows:
            # Each progress commit clears the cache. Read only the current
            # shift instead of prefetching the whole batch on every pass.
            row = row.with_prefetch([row.id])
            try:
                with self.env.cr.savepoint():
                    row._process_calculation()
            except Exception as exc:
                row.with_context(_attendance_calc=_CALC_TOKEN).write({'pb_calculation_status': str(exc)[:500]})
            row.with_context(_attendance_calc=_CALC_TOKEN).write({'pb_calculation_checked_at': fields.Datetime.now()})
            if not cron._commit_progress(1):
                break


class Attendance(models.Model):
    _inherit = 'hr.attendance'
    pb_policy_roster_id = fields.Many2one('hr.shift.planning', readonly=True, copy=False, index=True, ondelete='restrict')
    pb_policy_proof = fields.Text(readonly=True, copy=False)
    pb_policy_work_day = fields.Date(related='pb_policy_roster_id.date', store=True, index=True)

    @api.model
    def _pb_date_domain(self, low, high, first_day, last_day):
        return ['|', '&', ('pb_policy_roster_id', '=', False), '&', ('check_in', '>=', low), ('check_in', '<=', high),
                '&', ('pb_policy_work_day', '>=', first_day), ('pb_policy_work_day', '<=', last_day)]

    @api.model_create_multi
    def create(self, vals_list):
        if any(v.get('pb_policy_roster_id') or v.get('pb_policy_proof') for v in vals_list) and self.env.context.get('_attendance_calc') is not _CALC_TOKEN:
            raise AccessError(_('Calculated attendance is created by the policy workflow.'))
        return super().create(vals_list)

    def write(self, vals):
        if self.filtered('pb_policy_roster_id') and self.env.context.get(PB_ATT_CORRECTION_CTX) is _CORR_TOKEN and self.env.context.get('_attendance_calc') is not _CALC_TOKEN:
            for a in self:
                if not a.pb_policy_roster_id:
                    super(Attendance, a).write(vals)
                    continue
                r = a.pb_policy_roster_id
                r._assert_unfrozen()
                r.with_context(_attendance_calc=_CALC_TOKEN).write({'pb_corrected_in': vals.get('check_in', a.check_in), 'pb_corrected_out': vals.get('check_out', a.check_out)})
                if not r._process_calculation():
                    raise UserError(r.pb_calculation_status or _('Review this shift calculation.'))
                super(Attendance, a).write({'pb_entry_source': 'correction'})
            return True
        if (self.filtered('pb_policy_roster_id') or set(vals) & {'pb_policy_roster_id', 'pb_policy_proof'}) and self.env.context.get('_attendance_calc') is not _CALC_TOKEN:
            if set(vals) & {'check_in', 'check_out', 'employee_id', 'pb_entry_source', 'pb_policy_roster_id', 'pb_policy_proof'}:
                raise UserError(_('Calculated attendance is protected. Review the source roster and recalculate before approval.'))
        return super().write(vals)

    def unlink(self):
        if self.filtered('pb_policy_roster_id'):
            if self.env.context.get(PB_ATT_CORRECTION_CTX) is not _CORR_TOKEN:
                raise UserError(_('Use an approved attendance correction to remove calculated attendance.'))
            for a in self.filtered('pb_policy_roster_id'):
                r = a.pb_policy_roster_id
                r._assert_unfrozen()
                ots = self.env['hr.overtime.request'].search([('pb_policy_roster_id', '=', r.id)])
                if any(o.state not in ('draft', 'refused') for o in ots):
                    raise UserError(_('Return generated overtime to draft before removing this attendance.'))
                ots.unlink()
                r.with_context(_attendance_calc=_CALC_TOKEN).write({'pb_attendance_id': False, 'state': 'cancelled',
                    'pb_calculation_status': 'Removed by approved attendance correction; retained source punches and calculation history.'})
        return super().unlink()

    def _pb_local_day(self, _cache=None):
        self.ensure_one()
        return self.pb_policy_roster_id.date if self.pb_policy_roster_id else super()._pb_local_day(_cache)

    def _pb_policy_values(self):
        self.ensure_one()
        return json.loads(self.pb_policy_proof or '{}') if self.pb_policy_roster_id else None

    def _pb_policy_valid(self, day=None):
        self.ensure_one()
        r = self.pb_policy_roster_id
        if not r:
            return False
        if day and day != r.date:
            return False
        if r.employee_id != self.employee_id or r.state != 'published' or r.pb_policy_id.state not in ('active', 'retired'):
            return False
        live = r._policy_calculate()
        saved = self._pb_policy_values()
        # Leave decided after the week or day was closed leaves the closed
        # result and its stamp as they were. The clock pay figures stop on that
        # day instead (`leave_closed`) until it is reopened and updated.
        before = r._pb_leave_saved(saved)
        if r._pb_leave_saved(live) != before and r._pb_day_closed():
            live = r.with_context(_pb_saved_leave_start=(_CALC_TOKEN, *before))._policy_calculate()
        for d in (live, saved):
            d.pop('source_event_ids', None)
            d.pop('source_punch_ids', None)
            d.pop('policy_state', None)
        return not live.get('error') and live == saved


class Overtime(models.Model):
    _inherit = 'hr.overtime.request'
    pb_policy_roster_id = fields.Many2one('hr.shift.planning', readonly=True, copy=False, ondelete='restrict')

    @api.depends('overtime_type', 'company_id')
    def _compute_overtime_config(self):
        super()._compute_overtime_config()
        for req in self:
            if (req.pb_policy_roster_id and not req.employee_id.sudo().country_id
                    and req.company_id.country_id):
                req.overtime_config_id = self.env['hr.overtime.config']._pb_pick(
                    req.overtime_type, req.company_id.country_id, req.company_id)

    @api.model_create_multi
    def create(self, vals_list):
        if any(v.get('pb_policy_roster_id') for v in vals_list) and self.env.context.get('_attendance_calc') is not _CALC_TOKEN:
            raise AccessError(_('Policy overtime is created by the calculation workflow.'))
        return super().create(vals_list)

    def write(self, vals):
        if (self.filtered('pb_policy_roster_id') or 'pb_policy_roster_id' in vals) and self.env.context.get('_attendance_calc') is not _CALC_TOKEN:
            if set(vals) & {'employee_id', 'date', 'planned_hours', 'actual_hours', 'overtime_type', 'pb_policy_roster_id'}:
                raise UserError(_('Recalculate the source shift to change generated overtime hours.'))
        return super().write(vals)


class WeekEntry(models.TransientModel):
    _inherit = 'hr.attendance.weekentry'

    @api.model
    def _att_hours(self, a):
        values = a._pb_policy_values()
        return values['normal_hours'] if values else super()._att_hours(a)

    @api.model
    def get_week_entries(self, week_start_str=False, department_id=False, search=False):
        data = super().get_week_entries(week_start_str, department_id, search)
        rows = {row['id']: row for row in data['rows']}
        # The generic grid offers weekday OT on Mon-Fri by default. A reviewed
        # roster can make Saturday a working day (or Tuesday a rest day).
        # Always display its generated OT; do not offer an edit the sealed
        # policy workflow would reject. Legacy/manual cells stay unchanged.
        requests = self.env['hr.overtime.request'].sudo().search([
            ('employee_id', 'in', list(rows)), ('pb_policy_roster_id', '!=', False),
            ('date', '>=', data['week_start']), ('date', '<=', data['week_end'])])
        keys = {m['key'] for m in data['measures']}
        for req in requests:
            kind = req.overtime_type
            if kind not in keys:
                name = req.overtime_config_id.name or dict(req._fields['overtime_type'].selection)[kind]
                data['measures'].append({'key': kind, 'label': req.rate_display or name,
                    'name': name, 'rate': req.rate_display or '', 'color': OT_COLORS[kind],
                    'min': 0, 'max': 24, 'step': .5})
                data['ot_legend'].append({'type': kind, 'color': OT_COLORS[kind],
                    'name': name, 'rate': req.rate_display or ''})
                keys.add(kind)
            cell = rows[req.employee_id.id]['cells'][req.date.isoformat()]['measures']
            cell[kind] = {'value': round(req.actual_hours or req.approved_hours or 0., 2),
                'editable': False, 'state': req.state, 'bonus': round(req.bonus_hours or 0., 2),
                'approved': round(req.approved_hours or 0., 2), 'request_id': req.id,
                'lock_reason': _('Calculated from the roster. Use an attendance correction or recalculate the shift.')}
        return data


class Packet(models.Model):
    _inherit = 'pb.timesheet.packet'

    def _scan_week(self):
        result = super()._scan_week()
        ids = [i for cell in result['days'] for i in cell.get('attendance_ids', [])]
        for att in self.env['hr.attendance'].browse(ids).filtered('pb_policy_roster_id'):
            result['stamp_rows'].append(['policy', att.id, att.pb_policy_proof, att._pb_policy_valid()])
        return result

    def _approval_validate(self):
        for packet in self:
            scan = packet._scan_week()
            ids = [i for cell in scan['days'] for i in cell.get('attendance_ids', [])]
            for att in self.env['hr.attendance'].browse(ids).filtered('pb_policy_roster_id'):
                if not att._pb_policy_valid():
                    raise UserError(_('A shift calculation changed or needs review. Recalculate it before approval.'))
        return super()._approval_validate()


class Pairing(models.AbstractModel):
    _inherit = 'pb.clock.pairing'

    @api.model
    def _pair_employee(self, emp, t_from, summary):
        if emp.pb_attendance_policy_id.state == 'active':
            # Policy calculations read retained source events and assigned
            # rosters. Legacy span pairing must not rewrite their attendance.
            return
        return super()._pair_employee(emp, t_from, summary)
