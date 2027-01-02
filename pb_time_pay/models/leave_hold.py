# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""ATTREVIEW V6 — time off approved after a week was closed.

Late or early minutes are decided, the week is sent in, and then time off is
approved for that day. The week was signed with those minutes, so the decided
row keeps reading as it was (`pb.time.pay._late_read`).

Time off approved while the week was still OPEN is another story: nobody has
answered since, so the row says "Changed" and holds the week, also after it is
sent in. The two look the same afterwards. So the mark is set here, at the
moment the time off becomes approved, and only on a row that

* is in a waiting or approved week, or on a locked day, at that moment;
* still read as it was decided just before.

It goes again when the week or the day is reopened. Whatever goes wrong here
must never stop a leave decision; the row is then simply shown as changed.
"""
import logging
from datetime import timedelta

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class HrLeave(models.Model):
    _inherit = 'hr.leave'

    @api.model
    def _pb_try_late(self, work, *args):
        """Run ``work``; a failure is logged and the leave goes through."""
        none = self.env['pb.time.late'].sudo()
        # The leave's own pending changes are written first, outside the
        # savepoint, so an error of its own is never taken for one of ours.
        self.env.flush_all()
        try:
            with self.env.cr.savepoint():
                return work(*args) or none
        except Exception:  # noqa: BLE001 - never block a leave decision
            _logger.exception('The decided minutes of these leave days were not looked at')
            return none

    @api.model
    def _pb_late_as_decided(self, spans):
        """The decided rows of closed days in ``spans`` [(employee id, first
        day, last day)] that read as they were decided, before this approval.
        The evening before the first day counts: a night shift ends on it."""
        spans = [(e, fields.Date.to_date(a) - timedelta(days=1), fields.Date.to_date(b))
                 for e, a, b in spans if e and a and b]
        Late = self.env['pb.time.late'].sudo()
        if not spans:
            return Late
        rows = Late.search([('employee_id', 'in', [s[0] for s in spans]),
                            ('date', '>=', min(s[1] for s in spans)),
                            ('date', '<=', max(s[2] for s in spans))]).filtered(
            lambda row: any(e == row.employee_id.id and a <= row.date <= b for e, a, b in spans))
        if rows:
            Late._pb_let_go([('id', 'in', rows.ids)])
        return self.env['pb.time.pay']._reads_as_decided(rows._pb_closed())

    def _pb_mark_late(self, rows):
        """Mark those of ``rows`` this approved time off is on."""
        leaves = self.sudo().filtered(lambda lv: lv.state == 'validate')
        hours = leaves.filtered('request_unit_hours')
        # hours off after midnight belong to the night shift of the day before
        nights = self.env['hr.shift.planning'].sudo().search([
            ('employee_id', 'in', hours.employee_id.ids),
            ('date', 'in', [lv.request_date_from - timedelta(days=1) for lv in hours])]) if hours else ()

        def on(row, leave):
            return leave.employee_id == row.employee_id and (
                leave.request_date_from <= row.date <= leave.request_date_to
                or leave in hours and any(
                    s.employee_id == row.employee_id and s.date == row.date
                    and row.date == leave.request_date_from - timedelta(days=1)
                    and s.end_datetime and s.end_datetime > leave.date_from for s in nights))
        rows.filtered(lambda row: any(on(row, lv) for lv in leaves)).write({'held_since_frozen': True})

    @api.model_create_multi
    def create(self, vals_list):
        spans = [] if self.env.context.get('pb_leave_split') else [
            (vals.get('employee_id'), vals.get('request_date_from') or vals.get('date_from'),
             vals.get('request_date_to') or vals.get('date_to'))
            for vals in vals_list if vals.get('state') == 'validate']
        rows = self._pb_try_late(self._pb_late_as_decided, spans) if spans else None
        leaves = super().create(vals_list)
        if rows:
            self._pb_try_late(leaves._pb_mark_late, rows)
        return leaves

    def write(self, vals):
        leaves = self.sudo().filtered(lambda lv: lv.state != 'validate') \
            if vals.get('state') == 'validate' else self.browse()
        rows = self._pb_try_late(self._pb_late_as_decided, [
            (lv.employee_id.id, lv.request_date_from, lv.request_date_to) for lv in leaves]) if leaves else None
        result = super().write(vals)
        if rows:
            self._pb_try_late(leaves._pb_mark_late, rows)
        return result

    def _split_leaves(self, *args, **kwargs):
        # The parts of a leave that was approved already are not a new approval.
        return super(HrLeave, self.with_context(pb_leave_split=True))._split_leaves(*args, **kwargs)


class PbTimesheetPacket(models.Model):
    _inherit = 'pb.timesheet.packet'

    def _pb_let_late_go(self):
        for packet in self.sudo():
            if packet.employee_id and packet.week_start:
                self.env['pb.time.late']._pb_let_go([
                    ('employee_id', '=', packet.employee_id.id), ('date', '>=', packet.week_start),
                    ('date', '<=', packet.week_start + timedelta(days=6))])

    def write(self, vals):
        if 'state' not in vals:
            return super().write(vals)
        # before: the week may be open and is sent in now; after: sent back
        self._pb_let_late_go()
        result = super().write(vals)
        self._pb_let_late_go()
        return result

    def unlink(self):
        spans = [(p.employee_id.id, p.week_start) for p in self.sudo()]
        result = super().unlink()
        for employee_id, monday in spans:
            self.env['pb.time.late']._pb_let_go([
                ('employee_id', '=', employee_id), ('date', '>=', monday),
                ('date', '<=', monday + timedelta(days=6))])
        return result


class PbWfLock(models.Model):
    _inherit = 'pb.wf.lock'

    @api.model_create_multi
    def create(self, vals_list):
        days = [vals['date'] for vals in vals_list if vals.get('date')]
        self.env['pb.time.late']._pb_let_go([('date', 'in', days)])
        return super().create(vals_list)

    def write(self, vals):
        if not {'state', 'date', 'company_id'} & set(vals):
            return super().write(vals)
        days = self.mapped('date')
        self.env['pb.time.late']._pb_let_go([('date', 'in', days)])
        result = super().write(vals)
        self.env['pb.time.late']._pb_let_go([('date', 'in', days)])
        return result

    def unlink(self):
        days = self.mapped('date')
        result = super().unlink()
        self.env['pb.time.late']._pb_let_go([('date', 'in', days)])
        return result
