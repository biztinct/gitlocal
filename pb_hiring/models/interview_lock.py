# -*- coding: utf-8 -*-
"""RFIT F1 A — THE ONE LOCK (REC-019, ruling RF-D1).

A candidate is not moved FORWARD while one of their interviews on that role is
still "Arranged" after its end time. Somebody has to say how it went first:
Attended, the candidate did not come, or the interviewer did not come.

  * FORWARD means into an open/done stage that is later than the current one,
    or back into the pipeline from a closed stage. A move INTO a closed stage
    (reject, on hold, drop-out) and a backward move are never locked: a
    rejection is not "the next stage" and stays one click.
  * THE CHOKE POINT IS `hr.applicant.write()`. There is no single move method
    (the board, the statusbar, the first look, the next-round button, the
    automations, the offer drafting all write `stage_id`), so the check sits
    on the write — this file is imported LAST so its `write` runs first, and
    a refused batch writes nothing for anybody (atomic).
  * WHAT THE SYSTEM DOES ON ITS OWN IS NOT LOCKED: a signed offer moves its
    person to Post-offer, a confirmed joining to Joined, "did not join" to
    Offer drop, the other finalists to their outcome, and the upgrade retires
    the stock stages. Those run inside `lock_skipped()`.

WHY A CONTEXT VARIABLE AND NOT A CONTEXT KEY. The handover named a context key
(`pb_lock_skip`). A browser can send any context key with any call (RC42), so
a key would let anybody skip the lock from the network tab. A Python context
variable can only be set by server code, in this thread, for the duration of
the `with` block — exactly the five server paths above and nothing else.
"""

import contextvars
import logging
from contextlib import contextmanager

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import format_datetime

from .hiring_common import P_INTERVIEW_LOCK, as_id, flag

_logger = logging.getLogger(__name__)

_SKIP = contextvars.ContextVar('pb_hiring_interview_lock_skip', default=False)


@contextmanager
def lock_skipped():
    """The system's own moves (a signed offer, a joining) pass the lock."""
    token = _SKIP.set(True)
    try:
        yield
    finally:
        _SKIP.reset(token)


def lock_on(env):
    """Is the lock in force for this write?"""
    if _SKIP.get() or env.context.get('install_mode'):
        return False
    return flag(env, P_INTERVIEW_LOCK)


# =========================================================================
#  The stage: is this move forward?
# =========================================================================
class HiringStageLock(models.Model):
    _inherit = 'hr.recruitment.stage'

    def _pb_is_forward(self, was):
        """RF-D1's "forward": into an open/done stage later than `was`, or
        back into the pipeline from a closed stage. Stages without a key are
        never forward (a legacy stage is nobody's process)."""
        self.ensure_one()
        to = self.sudo()
        was = was.sudo() if was else was
        if not to.pb_key or not was or not was.pb_key:
            return False
        if to.pb_family not in ('open', 'done'):
            return False
        if was.pb_family == 'closed':
            return True
        return (to.sequence or 0) > (was.sequence or 0)

    @api.model
    def _retire_stock_stages(self):
        with lock_skipped():
            return super()._retire_stock_stages()


# =========================================================================
#  The candidate: the open interviews, the sentence, the write
# =========================================================================
class HiringApplicantLock(models.Model):
    _inherit = 'hr.applicant'

    def _pb_open_interviews(self):
        """This candidate's interviews still "Arranged" after their end time,
        oldest first. A candidate with no role behind them has none that
        count (RF-D1: applicants with no requisition are never locked)."""
        self.ensure_one()
        Interview = self.env['pb.hiring.interview'].sudo()
        app = self.sudo()
        if not app.pb_requisition_id:
            return Interview
        return Interview.search([
            ('applicant_id', '=', app.id), ('state', '=', 'scheduled'),
            ('stop', '<', fields.Datetime.now())], order='stop, id')

    def _pb_lock_reason(self, to_stage):
        """'' or the one sentence that says why this move waits."""
        self.ensure_one()
        if not to_stage or not lock_on(self.env):
            return ''
        app = self.sudo()
        if not to_stage._pb_is_forward(app.stage_id):
            return ''
        ivs = app._pb_open_interviews()
        if not ivs:
            return ''
        iv = ivs[0]
        return _("%(name)s's %(round)s on %(when)s has no result yet. Say how "
                 "it went, then move them.",
                 name=app.partner_name or app.email_from or _('The candidate'),
                 round=iv._pb_lock_round().lower(), when=iv._pb_lock_when())

    def _pb_lock_rows(self, to_stage):
        """The dialog's rows: every past "Arranged" interview of every locked
        candidate in `self`, one row each."""
        rows = []
        for app in self.sudo():
            if not app._pb_lock_reason(to_stage):
                continue
            for iv in app._pb_open_interviews():
                rows.append({
                    'applicant_id': app.id,
                    'name': app.partner_name or app.email_from or '',
                    'interview_id': iv.id,
                    'round': iv._pb_lock_round(),
                    'when': iv._pb_lock_when(),
                })
        return rows

    def write(self, vals):
        if 'stage_id' in vals and vals.get('stage_id') and lock_on(self.env):
            to = self.env['hr.recruitment.stage'].sudo().browse(
                as_id(vals['stage_id'])).exists()
            if to:
                lines = [rec._pb_lock_reason(to) for rec in self
                         if rec.sudo().stage_id != to]
                lines = [line for line in lines if line]
                if lines:
                    raise UserError('\n'.join(lines))
        return super().write(vals)


# =========================================================================
#  The interview: the words the dialog and the sentence use
# =========================================================================
class HiringInterviewLock(models.Model):
    _inherit = 'pb.hiring.interview'

    def _pb_lock_round(self):
        """"Round 2", or the agreed step's name when it has one — what the
        board calls it."""
        self.ensure_one()
        rec = self.sudo()
        n = rec.round_no or 1
        step = rec.step_id.name if rec.step_id else ''
        if step and not step.lower().startswith('round'):
            return _('Round %(n)s (%(step)s)', n=n, step=step)
        return _('Round %s', n)

    def _pb_lock_when(self):
        """When it was, in the reader's own timezone and language."""
        self.ensure_one()
        tz = self.env.user.tz or self.sudo().company_id.partner_id.tz or 'UTC'
        try:
            return format_datetime(self.env, self.start, tz=tz,
                                   dt_format='EEE d MMM, HH:mm')
        except Exception:               # noqa: BLE001 — a date is a courtesy
            return fields.Datetime.to_string(self.start)[:16]

    @api.model
    def schedule(self, values):
        """Booking the next round while the last one has no result would
        half-succeed (the stage move is a leg that swallows its error), so it
        is refused before anything is made."""
        values = values or {}
        app = self.env['hr.applicant'].sudo().browse(
            as_id(values.get('applicant_id'))).exists()
        step = self.env['pb.hiring.step'].sudo().browse(
            as_id(values.get('step_id'))).exists() if values.get('step_id') \
            else self.env['pb.hiring.step']
        stage = step.stage_id if step else self.env['hr.recruitment.stage']
        if app and stage and app.stage_id != stage:
            reason = app._pb_lock_reason(stage)
            if reason:
                raise UserError(reason)
        return super().schedule(values)


# =========================================================================
#  The system's own moves pass the lock
# =========================================================================
class HiringOfferLockBypass(models.Model):
    _inherit = 'pb.hiring.offer'

    def _move_to_post_offer(self):
        with lock_skipped():
            return super()._move_to_post_offer()

    def _mark_applicant_hired(self):
        with lock_skipped():
            return super()._mark_applicant_hired()

    def _drop_candidate(self, reason_xmlid, words):
        with lock_skipped():
            return super()._drop_candidate(reason_xmlid, words)

    def _pb_close_other_finalists(self, force=False):
        with lock_skipped():
            return super()._pb_close_other_finalists(force=force)
