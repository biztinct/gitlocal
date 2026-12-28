# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""ATTREVIEW V6 — "late" on a day with approved part-day leave, for a shift
under attendance rules: the figure of the day's result, or the same rules read
live while there is no result yet. See pb_attendance_flow/models/leave_late.py.
"""

from datetime import timedelta

import pytz

from odoo import api, models

from odoo.addons.pb_attendance_flow.models.leave_late import HoursMemo


class DayReads:
    """What the leave rule asks per day, read once for many shifts. It travels
    in the context as ``pb_day_reads``; the readers below look at it only when
    it is this very class, so a caller cannot send one."""

    def __init__(self, shifts):
        env = shifts.sudo().env
        emps, companies = shifts.employee_id.sudo(), shifts.company_id
        days = shifts.mapped('date')
        first, last = min(days), max(max(s._pb_last_day() for s in shifts), max(days))
        self.leaves = env['hr.leave'].with_context(pb_hours_memo=HoursMemo()).search([
            ('employee_id', 'in', emps.ids), ('state', '=', 'validate'),
            ('request_date_from', '<=', last), ('request_date_to', '>=', first)]).grouped('employee_id')
        self.holidays = env['pb.clock.payroll']._holidays(emps, first, last)
        self.rules = env['pb.work.rules'].search([
            ('company_id', 'in', companies.ids), ('state', '=', 'active'),
            ('date_from', '<=', last)], order='date_from desc,id desc')
        self.arrangements = env['pb.work.arrangement'].search([
            ('employee_id', 'in', emps.ids), ('date_from', '<=', last),
            '|', ('date_to', '=', False), ('date_to', '>=', first)]).grouped('employee_id')
        self.frozen = set(env['pb.timesheet.freeze'].frozen_map([(s.employee_id.id, s.date) for s in shifts])) \
            if 'pb.timesheet.freeze' in env else set()
        self.locked = env['pb.wf.lock']._locked_pairs(companies.ids, days) if 'pb.wf.lock' in env else set()

    @staticmethod
    def of(records):
        reads = records.env.context.get('pb_day_reads')
        return reads if type(reads) is DayReads else None


class WorkRulesOnce(models.Model):
    _inherit = 'pb.work.rules'

    @api.model
    def _for_day(self, company, day):
        reads = DayReads.of(self)
        if not reads:
            return super()._for_day(company, day)
        return reads.rules.filtered(lambda r: r.company_id == company and r.date_from <= day)[:1]


class WorkArrangementOnce(models.Model):
    _inherit = 'pb.work.arrangement'

    @api.model
    def _on_day(self, employee, day):
        reads = DayReads.of(self)
        if not reads:
            return super()._on_day(employee, day)
        return reads.arrangements.get(employee, reads.rules.env[self._name]).filtered(
            lambda a: a.company_id == employee.company_id and a.date_from <= day
            and (not a.date_to or a.date_to >= day))


class ShiftPlanning(models.Model):
    _inherit = 'hr.shift.planning'

    def _pb_leaves_between(self, last):
        reads = DayReads.of(self)
        if not reads:
            return super()._pb_leaves_between(last)
        return reads.leaves.get(self.employee_id, reads.rules.env['hr.leave']).filtered(
            lambda lv: lv.request_date_from <= last and lv.request_date_to >= self.date)

    def _pb_holidays_between(self, last):
        reads = DayReads.of(self)
        if not reads:
            return super()._pb_holidays_between(last)
        return {d for d in reads.holidays.get(self.employee_id.id, ()) if self.date <= d <= last}

    def _pb_day_closed(self):
        reads = DayReads.of(self)
        if not reads:
            return super()._pb_day_closed()
        return (self.employee_id.id, self.date) in reads.frozen or (self.company_id.id, self.date) in reads.locked

    def _pb_saved_late_minutes(self):
        """The late minutes of the day's result, or None when there is no
        result or it no longer fits the leave as it is approved now. A closed
        day keeps its result, also when leave was decided afterwards."""
        self.ensure_one()
        attendance = self.pb_attendance_id
        if not attendance.pb_policy_proof or attendance.pb_policy_proof != self.pb_calculation_json:
            return None
        saved = attendance._pb_policy_values() or {}
        if saved.get('error') or not saved.get('first') or saved.get('late_minutes') is None:
            return None
        if self._pb_leave_now(saved['first']) != self._pb_leave_saved(saved) and not self._pb_day_closed():
            return None
        return saved['late_minutes']


class PbAttendanceExceptionPolicyLate(models.AbstractModel):
    _inherit = 'pb.attendance.exception.engine'

    @api.model
    def _leave_late_read(self, shifts):
        shifts = super()._leave_late_read(shifts)
        ruled = shifts.filtered('pb_policy_id')
        return shifts.with_context(pb_day_reads=DayReads(ruled)) if ruled else shifts

    @api.model
    def _leave_late_minutes(self, shift, spans, moment, arrived):
        if not shift.pb_policy_id:
            return super()._leave_late_minutes(shift, spans, moment, arrived)
        saved = shift._pb_saved_late_minutes()
        if saved is not None:
            return saved
        moment = pytz.UTC.localize(moment.replace(microsecond=0)).astimezone(pytz.timezone(shift.pb_policy_id.tz))
        read = shift._pb_leave_read(moment.isoformat())
        if not read or not read['windows']:
            # Leave over the whole shift is a clash with clock records, never
            # late time; nobody who is away the whole shift is awaited.
            if not arrived and any(low <= shift.start_datetime and high >= shift.end_datetime for low, high in spans):
                return 0.0
            return None
        due = max(read['start'], read['leave_end'])
        if moment <= due:
            return 0.0
        away = read['away']
        if not arrived and away and away[-1][1] == moment:
            return 0.0      # the leave is running now
        return max(0.0, (moment - due - sum((b - a for a, b in away), timedelta())).total_seconds() / 60)
