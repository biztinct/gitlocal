# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""PORTAL3 P4 — office days on My Schedule.

`pb.ess.workforce.get_my_schedule` gives each day an ``office`` entry
(``{'kind', 'label'}``) when it is one of the person's office days: read in
one pass for the two weeks shown (`pb.remote.rules.office_days`). It is only
a word on the day: no shift is made, and attendance, lateness and pay never
see it. A failure here loses the mark, never the schedule."""

import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class PbEssWorkforceOfficeDays(models.AbstractModel):
    _inherit = 'pb.ess.workforce'

    @api.model
    def get_my_schedule(self, week_start=False):
        data = super().get_my_schedule(week_start)
        try:
            with self.env.cr.savepoint(flush=False):
                self._rw_office_marks(data)
        except Exception:   # noqa: BLE001 — never break the schedule
            _logger.warning('pb_remote_work: office days could not be read', exc_info=True)
        return data

    @api.model
    def _rw_office_marks(self, data):
        days = [d for w in (data or {}).get('weeks') or [] for d in w.get('days') or []]
        if not days:
            return
        emp = self._require_own_employee()
        first = fields.Date.to_date(days[0]['date'])
        last = fields.Date.to_date(days[-1]['date'])
        marks = self.env['pb.remote.rules'].office_days(emp, first, last).get(emp.id, {})
        for d in days:
            info = marks.get(fields.Date.to_date(d['date']))
            if info:
                d['office'] = info
