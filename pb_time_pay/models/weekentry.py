# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""Public-holiday overtime reads the real public holidays (ledger S5-3).

`hr.attendance.weekentry._holidays` reads `hr.holidays.public.line`, a model
from a version-16 module that does not exist here; it swallowed the error and
answered an empty set, so the weekly grid never offered public-holiday overtime
on a public holiday and always offered weekday overtime instead. Public
holidays on this version are COMPANY CLOSURES (`resource.calendar.leaves` with
no resource, written by the Holidays screen). This answers those, for the
companies the person using the grid is working in.

The original method is left in place underneath: if a later version ships the
old list again, its days are kept as well.

TIMEOFF2 P6 (owner ruling O9): each ROW of the grid now reads its own
person's public holidays — the holidays of their own country of work
(`pb.time.pay._person_holiday_days`) — through `_holidays_by_employee`, so a
Vietnamese holiday is no longer a public-holiday overtime day for a colleague
working in Indonesia. `_holidays` (one set for everybody) is kept unchanged for
any other caller.

What was entered before is protected: public-holiday overtime already on file
for a day that is no longer that person's holiday stays on screen, locked, with
its rate; weekday and rest-day overtime cannot be added on top of it for the
same day (that would pay the same hours twice).
"""

import logging

from odoo import _, api, fields, models
from odoo.tools.misc import format_date

from odoo.addons.pb_hr_workforce.models.attendance_weekentry import (
    OT_COLORS)

_logger = logging.getLogger(__name__)

#: The day kinds of overtime that a public holiday replaces (night overtime is
#: on top of a day kind, never instead of one).
_DAY_KINDS = ('weekday', 'weekend')


class AttendanceWeekEntryTimePay(models.TransientModel):
    _inherit = 'hr.attendance.weekentry'

    @api.model
    def _holidays(self, week_start, week_end):
        days = set(super()._holidays(week_start, week_end) or ())
        companies = self.env.companies or self.env.company
        try:
            found = self.env['pb.time.pay']._closure_days(
                companies, week_start, week_end)
        except Exception:                                   # noqa: BLE001
            return days
        for company_days in found.values():
            days |= set(company_days)
        return days

    @api.model
    def _holidays_by_employee(self, emps, week_start, week_end):
        """Each person's OWN public holidays (TIMEOFF2 P6), plus whatever the
        old list underneath answers (normally nothing). Without Time Off's
        helper: the company-wide set for everybody, as before."""
        own = self.env['pb.time.pay']._person_holiday_days(
            emps, week_start, week_end)
        if own is None:
            return super()._holidays_by_employee(emps, week_start, week_end)
        # the list underneath (`hr.holidays.public.line`), NOT this class's
        # company-wide `_holidays`
        base = set(super()._holidays(week_start, week_end) or ())
        return {e.id: base | own.get(e.id, set()) for e in emps}

    # ------------------------------------------------------------ P6 marks
    @api.model
    def get_week_entries(self, week_start_str=False, department_id=False,
                         search=False):
        data = super().get_week_entries(week_start_str, department_id, search)
        data.setdefault('holiday_note', '')
        try:
            self._pb_p6_marks(data)
        except Exception:                                   # noqa: BLE001
            # never take the grid down for a line of text; the save-side guard
            # (`_save_ot`) still refuses a double entry
            _logger.warning('pb_time_pay: holiday marks of the week grid failed',
                            exc_info=True)
        return data

    @api.model
    def _pb_p6_marks(self, data):
        """Keep what was entered under the old rule visible and locked, and
        say in one line who no longer has a holiday this week."""
        rows = data.get('rows') or []
        if not rows or not data.get('week_start') or not data.get('week_end'):
            return
        week_start = fields.Date.to_date(data['week_start'])
        week_end = fields.Date.to_date(data['week_end'])
        emps = self.env['hr.employee'].sudo().browse([r['id'] for r in rows])
        moved = self.env['pb.time.pay']._moved_holidays(emps, week_start, week_end)
        if not moved:
            return
        reqs = self.env['hr.overtime.request'].sudo().search([
            ('employee_id', 'in', list(moved)),
            ('date', '>=', week_start), ('date', '<=', week_end),
            ('overtime_type', '=', 'holiday'), ('state', '!=', 'refused')])
        held = {(r.employee_id.id, r.date): r for r in reqs
                if r.date in moved.get(r.employee_id.id, ())}
        if held and not any(m['key'] == 'holiday' for m in data['measures']):
            sample = next(iter(held.values()))
            name = sample.overtime_config_id.name or _("Public holiday")
            data['measures'].append({
                'key': 'holiday', 'label': sample.rate_display or name,
                'name': name, 'rate': sample.rate_display or '',
                'color': OT_COLORS['holiday'], 'min': 0, 'max': 24, 'step': 0.5})
            data.setdefault('ot_legend', []).append({
                'type': 'holiday', 'color': OT_COLORS['holiday'],
                'name': name, 'rate': sample.rate_display or ''})
        by_id = {r['id']: r for r in rows}
        for (emp_id, day), req in held.items():
            row = by_id.get(emp_id)
            cell = row and row['cells'].get(day.isoformat())
            if not cell:
                continue
            measures = cell.setdefault('measures', {})
            measures['holiday'] = {
                'value': round(req.actual_hours or req.approved_hours or 0.0, 2),
                'editable': False,
                'state': req.state,
                'bonus': round(req.bonus_hours or 0.0, 2),
                'approved': round(req.approved_hours or 0.0, 2),
                'request_id': req.id,
                'lock_reason': _(
                    "Entered when this day was a public holiday for everyone. "
                    "It keeps its rate; change it on the overtime request."),
            }
            for kind in _DAY_KINDS:
                m = measures.get(kind)
                if m and not m.get('request_id'):
                    m['editable'] = False
                    m['lock_reason'] = _(
                        "Public-holiday overtime is already on file for this "
                        "person on this day.")
        # the one calm line: days of this week that are a public holiday for
        # some of the people on the page and not for others. A day that is
        # nobody's holiday any more (the old reader also took the day before
        # a holiday written in a time zone ahead of the company's) is not
        # worth a sentence.
        own = self.env['pb.time.pay']._person_holiday_days(
            emps, week_start, week_end) or {}
        somebody = set().union(*own.values()) if own else set()
        days = sorted({d for ds in moved.values() for d in ds} & somebody)
        count = sum(1 for ds in moved.values() if ds & set(days))
        if not days:
            return
        labels = ', '.join(format_date(self.env, d, date_format='EEE d MMM')
                           for d in days)
        if count == 1:
            data['holiday_note'] = _(
                "Public holidays follow each person's country of work. "
                "Not a holiday for 1 person here: %(days)s.", days=labels)
        else:
            data['holiday_note'] = _(
                "Public holidays follow each person's country of work. "
                "Not a holiday for %(count)s people here: %(days)s.",
                count=count, days=labels)

    def _save_ot(self, emp, d, ot_type, hours, cfgs, holidays):
        """Refuse weekday / rest-day overtime on a day whose public-holiday
        overtime is already on file from before P6 (paying the same hours
        twice). Clearing a draft (0 hours) stays allowed."""
        if ot_type in _DAY_KINDS and hours:
            moved = self.env['pb.time.pay']._moved_holidays(emp, d, d)
            if d in moved.get(emp.id, ()) and self.env[
                    'hr.overtime.request'].sudo().search_count([
                        ('employee_id', '=', emp.id), ('date', '=', d),
                        ('overtime_type', '=', 'holiday'),
                        ('state', '!=', 'refused')]):
                return False, 'locked', None
        return super()._save_ot(emp, d, ot_type, hours, cfgs, holidays)
