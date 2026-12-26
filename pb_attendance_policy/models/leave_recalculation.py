"""ATTREVIEW V3-D — part-day leave decided after a day was calculated.

Approved leave over the start of a shift moves the time lateness counts from,
and leave between the start and the first clock-in is never late time. So
approving, refusing, cancelling or changing it must bring the day back to the
calculation. Nothing is calculated here. The day joins the queue every other
late change uses, with its checks for closed days, corrections and decided
overtime:

* days the routine check still looks at (35 days): marked as not checked, the
  way new work and late punches go first, and the check is asked to run;
* older days: the durable queue of the work rules in force on that day.

Whole-day leave never changes a calculation, so it is left alone. So is a closed
day: it keeps its result, and the clock pay figures say that its leave changed.
Whatever goes wrong here must never stop a leave decision.
"""
import logging
from datetime import timedelta

from odoo import api, fields, models

from .policy import _CALC_TOKEN

_logger = logging.getLogger(__name__)

#: One day less than the routine check itself, which may only run tomorrow.
_ROUTINE_DAYS = 34


class LeaveRecalculation(models.Model):
    _inherit = 'hr.leave'

    def _pb_part_day_keys(self):
        """What the calculation reads from the approved part-day leaves here."""
        return {(leave.employee_id.id, leave.request_date_from, leave.request_date_to,
                 leave.request_date_from_period if leave.request_unit_half else leave.request_hour_from,
                 leave.request_date_to_period if leave.request_unit_half else leave.request_hour_to)
                for leave in self.sudo()
                if leave.state == 'validate' and leave.request_date_from and leave.request_date_to
                and (leave.request_unit_hours or leave.request_unit_half and (
                    leave.request_date_from_period == 'pm' or leave.request_date_to_period == 'am'))}

    @api.model
    def _pb_recalculate_days(self, keys):
        Roster = self.env['hr.shift.planning'].sudo()
        rows = Roster.browse()
        for employee_id, first, last, *part in keys:
            # hours off after midnight belong to the night shift of the day before
            since = first if isinstance(part[0], str) else first - timedelta(days=1)
            rows |= Roster.search([
                ('employee_id', '=', employee_id), ('date', '>=', since), ('date', '<=', last),
                ('state', '=', 'published'), ('pb_policy_id.state', '=', 'active'),
                ('end_datetime', '<', fields.Datetime.now())]).filtered(lambda r, day=first: r._pb_last_day() >= day)
        rows = rows.filtered(lambda r: not r._pb_day_closed())
        if not rows:
            return
        since = fields.Date.today() - timedelta(days=_ROUTINE_DAYS)
        recent = rows.filtered(lambda r: r.date >= since)
        if recent:
            recent.with_context(_attendance_calc=_CALC_TOKEN).write({'pb_calculation_checked_at': False})
            self.env.ref('pb_attendance_policy.cron_calculate').sudo()._trigger()
        Queue = self.env['pb.work.recalculation'].sudo()
        queued = False
        for row in rows - recent:
            rule = self.env['pb.work.rules'].sudo()._for_day(row.company_id, row.date)
            if not rule:
                continue
            item = Queue.search([('rule_id', '=', rule.id), ('roster_id', '=', row.id)])
            if item:
                item.write({'state': 'queued', 'note': False, 'range_day': False, 'range_key': False})
            else:
                Queue.create({'rule_id': rule.id, 'roster_id': row.id, 'company_id': row.company_id.id})
            queued = True
        if queued:
            self.env.ref('pb_attendance_policy.cron_work_recalculation').sudo()._trigger()

    @api.model
    def _pb_follow_leave(self, keys):
        """Ask for the update; a failure is logged and the leave goes through."""
        if not keys:
            return
        # The leave's own pending changes are written first, outside the
        # savepoint, so an error of its own is never taken for one of ours.
        self.env.flush_all()
        try:
            with self.env.cr.savepoint():
                self._pb_recalculate_days(keys)
        except Exception:  # noqa: BLE001 - never block a leave decision
            _logger.exception('Attendance of these leave days was not queued for an update: %s', sorted(k[:3] for k in keys))

    @api.model_create_multi
    def create(self, vals_list):
        leaves = super().create(vals_list)
        self._pb_follow_leave(leaves._pb_part_day_keys())
        return leaves

    def write(self, vals):
        before = self._pb_part_day_keys()
        result = super().write(vals)
        self._pb_follow_leave(before ^ self._pb_part_day_keys())
        return result

    def unlink(self):
        before = self._pb_part_day_keys()
        result = super().unlink()
        self._pb_follow_leave(before)
        return result
