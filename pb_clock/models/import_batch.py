# -*- coding: utf-8 -*-
"""TIMESHEETS S5 — a punch file's part of "Undo the last import".

A punch file adds rows to the punch LEDGER (each carries `import_batch_id`);
pairing then turns them into clock records and notes on the same import
everything it did BECAUSE of that file (`pb.clock.pairing`, run in the
import's transaction or later by the job):

  * the clock records it created or changed (pb_attendance_flow's lines);
  * FIX ROUND 1 (A1): the clock records it DELETED — a stray evening tap
    joined to the next morning's machine punches, a machine record no punch
    supports any more — kept whole, so the undo puts them back under their
    own id;
  * FIX ROUND 1 (A1): the state of every OTHER punch it moved (a punch from an
    earlier file regrouped into the stray tap's day): `pb.clock.import.punch`,
    first value wins.

Undoing the file:

  * the clock records are taken back by pb_attendance_flow (removed / put
    back / brought back, or left alone and counted when someone changed them
    since);
  * then the file's punches are deleted — except a punch a clock record that
    STAYS still uses (a record that was left alone), which is kept and
    counted;
  * then the other punches the pairing moved get their own state back exactly
    (no new pairing run: pairing could rewrite a record somebody fixed by
    hand). A punch that now belongs to a record that was left alone stays
    with it.

FIX ROUND 2 (F1): pairing works one punch source at a time (see
`pb.clock.pairing._arrivals`), so an import's notes never hold another
file's days. Two checks stand guard all the same — never a silent loss:
  * the plan refuses when a record it would remove still holds a punch of
    another file or machine that this import does not put back;
  * after applying, a punch of these people left counted ("paired" /
    "middle") on a record that is gone refuses the whole undo (the caller's
    savepoint takes every change back). Both name the person and the day.
"""

import logging

from odoo import _, fields, models

from odoo.addons.pb_attendance_flow.models.attendance_import_batch import UndoRefused

_logger = logging.getLogger(__name__)

#: the punch fields pairing moves, and an undo puts back
PUNCH_KEYS = ('state', 'attendance_id', 'work_day', 'note')


class PbClockImportPunch(models.Model):
    """What a punch looked like before an import's pairing moved it."""
    _name = 'pb.clock.import.punch'
    _description = 'Punch before an import moved it'
    _order = 'id'

    batch_id = fields.Many2one('pb.attendance.import.batch', required=True,
                               ondelete='cascade', index=True, readonly=True)
    punch_id = fields.Many2one('pb.clock.punch', required=True, ondelete='cascade',
                               index=True, readonly=True)
    state = fields.Char(readonly=True)
    attendance_ref = fields.Integer(readonly=True)
    work_day = fields.Date(readonly=True)
    note = fields.Char(readonly=True)

    def _remember(self, batch_ids, punch):
        """Keep the punch's values before the first change an import's pairing
        makes (a later change by the same import keeps the first value)."""
        for bid in batch_ids:
            if self.sudo().search_count([('batch_id', '=', bid),
                                         ('punch_id', '=', punch.id)], limit=1):
                continue
            self.sudo().create({
                'batch_id': bid, 'punch_id': punch.id, 'state': punch.state,
                'attendance_ref': punch.attendance_id.id or 0,
                'work_day': punch.work_day or False, 'note': punch.note or False,
            })


class PbAttendanceImportBatch(models.Model):
    _inherit = 'pb.attendance.import.batch'

    def _clock_punches(self):
        self.ensure_one()
        return self.env['pb.clock.punch'].sudo().search(
            [('import_batch_id', '=', self.id)])

    def _extra_days(self):
        days = super()._extra_days()
        for batch in self:
            if batch.mode != 'punches':
                continue
            punches = batch._clock_punches()
            days += list({p.work_day or p.punch_local.date() for p in punches})
        return days

    def _extra_touched(self):
        out = super()._extra_touched()
        if self.mode == 'punches':
            for p in self._clock_punches():
                out.append((p.company_id.id, p.employee_id.id or False,
                            p.work_day or p.punch_local.date()))
            before = self.env['pb.clock.import.punch'].sudo().search(
                [('batch_id', '=', self.id)])
            for b in before:
                p = b.punch_id
                for day in {b.work_day, p.work_day} - {False, None}:
                    out.append((p.company_id.id, p.employee_id.id or False, day))
        return out

    def _undo_extra_plan(self, plan):
        extra = super()._undo_extra_plan(plan)
        if self.mode != 'punches':
            return extra
        punches = self._clock_punches()
        handled = set(plan['remove'].ids) | {a.id for _l, a in plan['restore']} \
            | {line.old_id for line in plan.get('revive') or []}
        keep = punches.filtered(
            lambda p: p.attendance_id and p.attendance_id.id not in handled)
        drop = punches - keep
        before = self.env['pb.clock.import.punch'].sudo().search(
            [('batch_id', '=', self.id), ('punch_id', 'not in', punches.ids)])
        extra.update(drop=drop, keep=keep, before=before)
        # FIX ROUND 2 (F1): a record this undo removes must not hold a punch
        # of another file or machine that this import does not put back
        # somewhere — that punch would be left "paired" with no record
        Punch = self.env['pb.clock.punch'].sudo()
        moved = set(before.punch_id.ids)
        if plan['remove'] and not plan.get('blocked'):
            foreign = Punch.search([('attendance_id', 'in', plan['remove'].ids),
                                    ('id', 'not in', punches.ids)], order='punch_utc, id')
            foreign = foreign.filtered(lambda p: p.id not in moved)
            if foreign:
                plan['blocked'] = self._shared_day_sentence(foreign[0])
        # ... and the same rule checked again once the undo is applied
        people = (punches.employee_id | before.punch_id.employee_id
                  | self.sudo().line_ids.employee_id)
        extra.update(people=people, loose_before=set(self._loose_punches(people).ids))
        return extra

    def _loose_punches(self, people):
        """Punches counted on a clock record ("paired" / "middle") that has
        gone: the loss an undo must never cause."""
        if not people:
            return self.env['pb.clock.punch']
        return self.env['pb.clock.punch'].sudo().search([
            ('employee_id', 'in', people.ids), ('state', 'in', ('paired', 'middle')),
            ('attendance_id', '=', False)], order='punch_utc, id')

    def _shared_day_sentence(self, punch):
        """FIX ROUND 2 (F1): the refusal naming the person and the day."""
        flow = self.env['pb.attendance.flow']
        day = punch.work_day or punch.punch_local.date()
        return _("This import cannot be undone: the clock record of %(name)s on "
                 "%(day)s also uses punches from another file or clock machine.",
                 name=punch.employee_id.name or _("a person"), day=flow._day_label(day))

    def _extra_has_work(self, plan):
        return super()._extra_has_work(plan) or bool(plan['extra'].get('drop'))

    def _extra_plan_counts(self, plan):
        counts = super()._extra_plan_counts(plan)
        counts.update(punch_drop=len(plan['extra'].get('drop') or []),
                      punch_keep=len(plan['extra'].get('keep') or []))
        return counts

    def _extra_count_lines(self, counts, done=False):
        out = super()._extra_count_lines(counts, done)
        drop = counts.get('punch_drop') or 0
        keep = counts.get('punch_keep') or 0
        if drop:
            n = drop
            if done:
                out.append(_("Removed 1 punch.") if n == 1
                           else _("Removed %s punches.", self._num(n)))
            else:
                out.append(_("Removes 1 punch.") if n == 1
                           else _("Removes %s punches.", self._num(n)))
        if keep:
            n = keep
            out.append(_("Keeps 1 punch: a clock record that stays uses it.") if n == 1
                       else _("Keeps %s punches: clock records that stay use them.",
                              self._num(n)))
        return out

    def _undo_extra_apply(self, plan):
        res = super()._undo_extra_apply(plan)
        extra = plan['extra']
        drop = extra.get('drop')
        if drop:
            drop.sudo().unlink()
        kept = set(plan.get('kept_ids') or ())
        Att = self.env['hr.attendance'].sudo()
        for b in extra.get('before') or []:
            p = b.punch_id
            if not p.exists():
                continue
            if p.attendance_id and p.attendance_id.id in kept:
                # it now belongs to a record that was left alone: stays there
                continue
            att = Att.browse(b.attendance_ref).exists() if b.attendance_ref else Att
            vals = {'state': b.state or p.state, 'attendance_id': att.id or False,
                    'work_day': b.work_day or False, 'note': b.note or False}
            diff = {k: v for k, v in vals.items()
                    if ((p[k].id if k == 'attendance_id' else p[k]) or False) != (v or False)}
            if diff:
                p.sudo().write(diff)
        # FIX ROUND 2 (F1): never a silent loss — a punch of another file or
        # machine left counted on a record that is gone refuses the whole undo
        # (the caller's savepoint takes every change back), naming the day
        if 'people' in extra:
            self.env.flush_all()
            loose = self._loose_punches(extra['people']).filtered(
                lambda p: p.id not in extra.get('loose_before', ()))
            if loose:
                raise UndoRefused(self._shared_day_sentence(loose[0]))
        return res
