# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 2 — what was decided about a day with no clock times.

``pb.attendance.day.mark`` is ONE small record per decision taken on an
exception row of kind "No clock-in or clock-out":

* ``leave``   — Convert to leave. The leave itself is an ordinary
  ``hr.leave`` made by ``pb.timeoff.apply_on_behalf`` (the leave module's own
  door, normal approval). The mark only remembers who made it from the row
  and when, so the maker can take it back for ten minutes with the leave
  module's own withdraw.
* ``day_off`` — Mark as day off. The day's published shift is cancelled with
  the roster's own verb (``action_cancel``) and the reason is stored on the
  shift (tracked, so it shows in the shift's history). The mark keeps the
  shift's state and times from before, so Undo restores it exactly.
* ``absent``  — Mark as absent. There was no "absent" record before this: a
  shift with no punch already IS an absence for pay
  (``pb_attendance_policy`` ``clock_payroll``), so nothing about pay changes.
  The mark is the recorded acceptance — who, when, why — that the exception
  feed (``attendance_exception.py``) and the Close board (``pb_close``) read,
  so the day stops being asked about. ``pb.close.review`` was NOT reused: a
  waived "missing punch" there also covers days somebody worked without a
  punch (a broken reader), so it cannot say "absent".

Every write goes through this file's sealed helpers (the C18.24 sentinel
pattern used by the fix bookkeeping): a JSON-RPC client can send any context
key, never this object.
"""

from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

#: how long the person who made a decision may take it back
MARK_UNDO_MINUTES = 10

MARK_KINDS = [
    ('leave', 'Converted to leave'),
    ('day_off', 'Marked as day off'),
    ('absent', 'Marked as absent'),
]

#: the short lists picked on the row (stored code; labels in `_reason_labels`).
#: No "Public holiday" (fix round B1): a paid public holiday is never a day
#: off — cancelling its shift would take the holiday pay away.
DAY_OFF_REASONS = ('roster_wrong', 'swapped', 'other')
ABSENT_REASONS = ('no_show', 'unpaid_agreed', 'other')

_MARK_CTX = 'pb_att_day_mark_seal'
_MARK_TOKEN = object()


class PbAttendanceDayMark(models.Model):
    _name = 'pb.attendance.day.mark'
    _description = 'Day with no clock times: what was decided'
    _order = 'id desc'
    _rec_name = 'date'

    company_id = fields.Many2one(
        'res.company', string='Company', required=True, index=True,
        ondelete='cascade')
    employee_id = fields.Many2one(
        'hr.employee', string='Employee', required=True, index=True,
        ondelete='cascade')
    date = fields.Date(string='Day', required=True, index=True)
    kind = fields.Selection(MARK_KINDS, string='Decision', required=True, index=True)
    reason_code = fields.Selection([
        ('roster_wrong', 'Roster was wrong'),
        ('swapped', 'Swapped shift'),
        ('no_show', 'No show'),
        ('unpaid_agreed', 'Unpaid day agreed'),
        ('other', 'Other'),
    ], string='Reason')
    note = fields.Char(string='Note')
    shift_id = fields.Many2one(
        'hr.shift.planning', string='Shift', ondelete='set null', index=True)
    shift_prev_state = fields.Char(string='Shift state before')
    shift_prev_start = fields.Datetime(string='Shift start before')
    shift_prev_end = fields.Datetime(string='Shift end before')
    leave_id = fields.Many2one(
        'hr.leave', string='Leave request', ondelete='set null', index=True)
    leave_state_at_save = fields.Char(string='Leave status when made')
    leave_part = fields.Char(string='Part of the day')
    marked_by_id = fields.Many2one(
        'res.users', string='Done by', required=True, index=True,
        ondelete='restrict')
    marked_at = fields.Datetime(string='Done on', required=True)
    #: how it was allowed (fix round A1 / A2): 'roster' (the roster's own
    #: right), 'officer' (HR / payroll; for a day off, the audited elevated
    #: write), 'manager' (a line manager's leave for a direct report)
    via = fields.Selection([
        ('roster', 'Roster right'),
        ('officer', 'HR or payroll'),
        ('manager', 'Line manager'),
    ], string='Allowed as')
    undone = fields.Boolean(string='Undone', index=True)
    undone_at = fields.Datetime(string='Undone on')

    # ------------------------------------------------------------ the seal
    def _mark_seal_ok(self):
        return self.env.context.get(_MARK_CTX) is _MARK_TOKEN

    @api.model
    def _sealed(self):
        """This model, allowed to write (sudo: the facade gated the caller;
        ``create_uid`` stays the real user, sudo keeps the uid)."""
        return self.sudo().with_context(**{_MARK_CTX: _MARK_TOKEN})

    @api.model_create_multi
    def create(self, vals_list):
        if not self._mark_seal_ok():
            raise AccessError(_(
                "These records are kept by the system and cannot be added by hand."))
        return super().create(vals_list)

    def write(self, vals):
        if not self._mark_seal_ok():
            raise AccessError(_(
                "These records are kept by the system and cannot be changed."))
        return super().write(vals)

    def unlink(self):
        if not (self.env.su and self._mark_seal_ok()):
            raise AccessError(_(
                "These records are kept by the system and cannot be deleted."))
        return super().unlink()

    # ------------------------------------------------------------ words
    @api.model
    def _reason_labels(self):
        """The reasons in the reader's own language."""
        return {
            'roster_wrong': _("Roster was wrong"),
            'swapped': _("Swapped shift"),
            'no_show': _("No show"),
            'unpaid_agreed': _("Unpaid day agreed"),
            'other': _("Other"),
        }

    def _reason_text(self):
        """'No show' or 'Other: went home sick' — the plain reason."""
        self.ensure_one()
        label = self._reason_labels().get(self.reason_code or '', '')
        note = (self.note or '').strip()
        if label and note:
            return _("%(reason)s: %(note)s", reason=label, note=note)
        return label or note

    # ------------------------------------------------------------ readers
    @api.model
    def _absent_map(self, employee_ids, date_from, date_to):
        """{(employee_id, iso): reason text} of the live "absent" marks — the
        days HR accepted as absent. Read by the exception feed, the Close
        board, pay readiness and the hours read-model (sudo: every caller
        gates its reader first)."""
        ids = [int(e) for e in (employee_ids or []) if e]
        if not ids or not date_from or not date_to:
            return {}
        recs = self.sudo().search([
            ('employee_id', 'in', ids), ('kind', '=', 'absent'),
            ('undone', '=', False),
            ('date', '>=', date_from), ('date', '<=', date_to)])
        return {(r.employee_id.id, r.date.isoformat()): r._reason_text()
                for r in recs}

    # ------------------------------------------------------------ undo
    def _check_undo(self):
        self.ensure_one()
        rec = self.sudo()
        if rec.marked_by_id != self.env.user or self.env.su:
            raise AccessError(_("Only the person who did this can undo it."))
        if rec.undone:
            raise UserError(_("This was already undone."))
        if fields.Datetime.now() - rec.marked_at > timedelta(minutes=MARK_UNDO_MINUTES):
            raise UserError(_(
                "More than %(n)s minutes have passed, so this can no longer be "
                "undone here.", n=MARK_UNDO_MINUTES))
        if 'pb.wf.lock' in self.env:
            cid = rec.company_id.id
            if rec.date in self.env['pb.wf.lock'].sudo()._locked_dates(cid, [rec.date]):
                raise UserError(_(
                    "This day is already sent to payroll, so this can no longer "
                    "be undone. Reopen it in Close & send to payroll first."))

    def _undo(self):
        """Take the decision back. Returns the kind undone."""
        self.ensure_one()
        self._check_undo()
        rec = self.sudo()
        reason = _("Undone from Timesheets by %s.", self.env.user.name)
        if rec.kind == 'leave':
            self._undo_leave(reason)
        elif rec.kind == 'day_off':
            self._undo_day_off()
        self._sealed().browse(self.id).write({
            'undone': True, 'undone_at': fields.Datetime.now()})
        return rec.kind

    def _undo_leave(self, reason):
        """The leave module's own withdraw: a request still waiting on its
        approval route is withdrawn through the route (which cancels the
        leave, ``_approval_withdraw``); one waiting the stock way is taken out
        of the flow by ``_pb_cancel_pending``. A leave the route approved since
        is somebody's decision, not the maker's to take back."""
        rec = self.sudo()
        leave = rec.leave_id.exists()
        if not leave:
            raise UserError(_(
                "The leave request is gone, so there is nothing to undo."))
        if leave.state == 'validate1' or self._leave_decided(leave):
            # fix round B6: once any approver has acted, the request is theirs
            # too; it is withdrawn in Time off, not taken back from here
            raise UserError(_("Already being approved. Open Time off to withdraw it."))
        if leave.state == 'confirm':
            request = False
            if hasattr(leave, '_leave_engine_managed') and leave._leave_engine_managed():
                request = leave._leave_open_request()
            if request:
                # as the real user: the route lets only its sender withdraw
                self.env['biz.approval.engine'].cancel(request.id, reason)
                leave.invalidate_recordset()
            if leave.state in ('confirm', 'validate1'):
                leave._pb_cancel_pending(reason)
            return
        if leave.state == 'validate' and rec.leave_state_at_save == 'validate':
            # approved at once by the kind's own rule (nobody had to decide):
            # cancelled the way the leave module cancels a withdrawn request
            leave.sudo()._force_cancel(reason, 'mail.mt_note',
                                       notify_responsibles=False)
            return
        if leave.state == 'validate':
            raise UserError(_(
                "This leave was approved, so it can no longer be undone here. "
                "Cancel it in Time off."))
        raise UserError(_("This leave request is already closed."))

    def _leave_decided(self, leave):
        """Has any approver acted on this leave's approval request?"""
        if 'approval_request_id' not in leave._fields:
            return False
        request = leave.sudo().approval_request_id
        return bool(request and request.decision_ids.filtered(
            lambda d: d.action in ('approve', 'return', 'reject', 'reassign')))

    def _undo_day_off(self):
        """Put the shift back as it was, with the roster's own verbs, as the
        real user (the roster's own rights decide) — or, for a day off an HR
        or payroll officer marked through this row's elevated write (owner
        A1), the same elevated write, still only by that officer."""
        rec = self.sudo()
        shift = rec.shift_id.exists()
        if not shift:
            raise UserError(_("The shift is gone, so there is nothing to undo."))
        if shift.state != 'cancelled' or shift.start_datetime != rec.shift_prev_start \
                or shift.end_datetime != rec.shift_prev_end:
            raise UserError(_(
                "This shift was changed after it was marked, so it can no longer "
                "be undone here. Change it on the roster."))
        real = shift.with_env(self.env)
        if not real._filtered_access('write'):
            if rec.via == 'officer' and self.env['pb.attendance.flow']._is_officer():
                real = shift.sudo()
            else:
                raise AccessError(_("You cannot change the roster for this person."))
        real.write({'pb_off_reason': False, 'pb_off_note': False})
        real.action_reset_draft()
        if rec.shift_prev_state == 'published':
            real.action_publish()
        if real.state != (rec.shift_prev_state or 'published'):
            raise UserError(_("The shift could not be put back. Change it on the roster."))
