# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS S2 fix round — a line manager files leave for a direct report.

Owner decision (19 Dec 2026, A2): line managers may "Convert to leave" a
missed day of their DIRECT REPORTS on the Timesheets Exceptions row, and the
request then follows the company's normal leave approval exactly as if it had
been filed on the leave screens.

`apply_on_behalf` is for officers only (`_require_officer`), and core
``hr.leave`` lets a manager write a report's leave only when they are its
"time off responsible" and only for some approval kinds. So this is the
narrowest path that does what was decided:

* PRIVATE (no RPC): the only caller is the Exceptions row
  (`pb.attendance.flow._leave_one`), which first proves the day is a still-open
  "No clock-in or clock-out" exception of somebody in the caller's people;
* the person is the caller's DIRECT REPORT on the employee record
  (``parent_id.user_id``), in a company the caller is working in, never the
  caller themself (`_pb_report_gate`);
* the same kinds the person's own leave page offers, the same request builder,
  the same overlap check, and stock's own balance and overlap constraints on
  create;
* the create runs under ``sudo()`` after that gate, the way the employee's own
  page creates (``pb.ess.workforce.apply_leave``): ``sudo`` keeps the uid, so
  ``create_uid`` and the approval route's sender are the MANAGER, and the
  request's description says who filed it;
* a day that has already gone is allowed and marked as entered late, and HR is
  told, as on the manager's Attendance review (ATTREVIEW D2).

Nothing is approved here: the route decides, as for any request.
"""

import logging

from odoo import _, api, models
from odoo.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)


class PbTimeoffReport(models.AbstractModel):
    _inherit = 'pb.timeoff'

    @api.model
    def _pb_report_gate(self, employee):
        """``employee`` (sudo) when the caller is their line manager, in a
        company the caller is working in, and not the caller; else the access
        refusal."""
        user = self.env.user
        emp = employee.sudo().exists() if employee else employee
        refuse = AccessError(_("You cannot request leave for this person."))
        if not emp or not emp.active:
            raise refuse
        if emp.user_id and emp.user_id == user:
            raise refuse
        if not emp.parent_id or emp.parent_id.user_id != user:
            raise refuse
        if emp.company_id.id not in self._co_ids() or emp.company_id not in user.company_ids:
            raise refuse
        return emp

    @api.model
    def _pb_file_for_report(self, employee, leave_type, date_from, date_to,
                            period_from=None, period_to=None, hour_from=None,
                            hour_to=None):
        """Create the request for a direct report (see the module note).
        Returns the leave (sudo). Raises the leave module's own refusal."""
        emp = self._pb_report_gate(employee)
        su = self.sudo()
        lt = leave_type.sudo().exists() if leave_type else leave_type
        kinds = {row['id'] for row in su._pb_apply_kinds_for(emp)['kinds']}
        if not lt or lt.id not in kinds:
            raise UserError(_("This person cannot take this kind of leave."))
        df, dt = su._pb_dates(date_from, date_to)
        vals = su._pb_request_vals(emp, lt, df, dt, period_from, period_to,
                                   hour_from, hour_to)
        vals['name'] = _("Filed by %s", self.env.user.name)
        clash = su._pb_clash(emp, df, dt)
        if clash:
            raise UserError(clash['label'])
        Leave = self.env['hr.leave'].sudo()
        # asked as a person, never as an officer: sudo would skip the rule.
        # `refuse=False`: allowed, but written down as late and HR is told.
        verdict = Leave._pb_backdate_verdict(dict(vals), as_officer=False, refuse=False)
        leave = Leave.create(vals)
        if hasattr(leave, 'action_confirm') and leave.state == 'draft':
            leave.action_confirm()
        if verdict == 'late':
            try:
                with self.env.cr.savepoint():
                    leave._pb_alert_hr()
            except Exception:                               # noqa: BLE001
                _logger.warning('pb_timeoff: leave %s filed by a manager is '
                                'backdated and HR was not told', leave.id,
                                exc_info=True)
        return leave
