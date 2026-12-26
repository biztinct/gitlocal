# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIERS T3b — a punch made from My Payobook says so.

The ``pb_entry_source`` rail (pb_hr_workforce's ``grid``, extended by
pb_attendance_flow with ``correction`` / ``import``) gains ``portal``: a row
created by the Clock page (`/my/work/clock`, ``pb.ess.workforce.clock_toggle``).

A ``'portal'`` row is NOT a device punch. ``_is_device_row`` (pb_attendance_flow)
reads a BLANK source as "raw device/kiosk punch", and only those are protected by
the delete guard; a portal row carries a source, so HR can remove a mistaken
portal punch the same way it removes a grid row — the employee's own tap is not
evidence from a device, it is a statement the employee can also ask to have fixed.
The week grid treats it like any other non-grid row (read-only in the grid, edited
on the attendance form).
"""

from datetime import timedelta

from odoo import api, fields, models
from odoo.addons.pb_time_hub.models.time_format import clock_label


class HrAttendance(models.Model):
    _inherit = 'hr.attendance'

    # The exact shape pb_attendance_flow uses (`hr_attendance.py:33-35`): a
    # plain optional Selection with no base default can only honour 'set null'.
    # The label is neutral on purpose (white-label tenants see it in the
    # backend): never a product name.
    pb_entry_source = fields.Selection(
        selection_add=[('portal', 'Self-service')],
        ondelete={'portal': 'set null'})

    pb_in_captured_at = fields.Datetime('Clock-in on phone', readonly=True, copy=False)
    pb_out_captured_at = fields.Datetime('Clock-out on phone', readonly=True, copy=False)
    pb_in_late_seconds = fields.Integer('Clock-in delay in seconds', readonly=True, copy=False)
    pb_out_late_seconds = fields.Integer('Clock-out delay in seconds', readonly=True, copy=False)
    pb_in_offline_uid = fields.Char('Saved clock-in reference', readonly=True, copy=False, index='btree_not_null')
    pb_out_offline_uid = fields.Char('Saved clock-out reference', readonly=True, copy=False, index='btree_not_null')
    pb_sent_late = fields.Boolean('Sent late', compute='_compute_pb_sent_late', store=True)
    pb_late_note = fields.Char('Sent late', compute='_compute_pb_late_note')

    @api.depends('pb_in_late_seconds', 'pb_out_late_seconds')
    def _compute_pb_sent_late(self):
        for row in self:
            row.pb_sent_late = abs(row.pb_in_late_seconds) > 120 or abs(row.pb_out_late_seconds) > 120

    def _late_details(self, side):
        captured = self[f'pb_{side}_captured_at']
        delay = self[f'pb_{side}_late_seconds']
        if not captured or abs(delay) <= 120:
            return ''

        def local(value):
            stamp = fields.Datetime.context_timestamp(self, value)
            return clock_label(stamp.hour * 60 + stamp.minute)

        received = captured + timedelta(seconds=delay)
        if delay < 0:
            return self.env._("The phone showed %(tap)s. We used the time we received it, %(received)s.",
                              tap=local(captured), received=local(received))
        return self.env._("Clocked at %(tap)s on the phone with no signal. Received at %(received)s.",
                          tap=local(captured), received=local(received))

    @api.depends_context('tz', 'uid', 'lang')
    @api.depends('pb_in_captured_at', 'pb_out_captured_at', 'pb_in_late_seconds', 'pb_out_late_seconds')
    def _compute_pb_late_note(self):
        for row in self:
            row.pb_late_note = ' '.join(filter(None, (row._late_details('in'), row._late_details('out'))))


class AttendanceFlow(models.AbstractModel):
    _inherit = 'pb.attendance.flow'

    @api.model
    def get_day_punches(self, employee_id, day_iso):
        rows = super().get_day_punches(employee_id, day_iso)
        # Only the records already authorized by the composer's access checks.
        records = self.env['hr.attendance'].sudo().browse([p['id'] for p in rows])
        for punch, record in zip(rows, records):
            if record.pb_sent_late:
                punch['late_note'] = record.pb_late_note
        return rows


class TimeReview(models.AbstractModel):
    _inherit = 'pb.time.review'

    def _sheet_row(self, row, d, cell, ctx, with_year):
        result = super()._sheet_row(row, d, cell, ctx, with_year)
        for event in result['events']:
            # Attendance keys are a<id>-in/out. Unmatched device taps start with t.
            if event['key'].startswith('a'):
                number, side = event['key'][1:].split('-')
                record = ctx['atts'][int(number)]
                if record.pb_sent_late:
                    event['late_note'] = record._late_details(side)
        return result
