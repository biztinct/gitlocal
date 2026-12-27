# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""ATTREVIEW V6 — how late is a person on a day with approved leave for PART
of it? One answer for every screen that shows "late".

The rule is the attendance calculation's own: approved leave is never late
time. With leave over the start of the shift the person is due when the leave
ends (a break that follows straight on goes with it); leave between that moment
and the clock-in is taken out.

`_leave_late` answers ONLY for shifts with such leave. A shift that is not in
the answer has none, and the caller keeps its own arithmetic: those days show
exactly what they always did. Each screen also keeps its own minutes allowed.

Here the times come from the leave record and the person's working hours.
`pb_attendance_policy` answers for shifts under attendance rules: the figure of
the day's result when there is one, else the same rules read live.
"""

from datetime import datetime, time, timedelta

import pytz

from odoo import api, models


def leave_end(start, windows, breaks):
    """When the leave over ``start`` is over; ``start`` when there is none."""
    due = start
    while True:
        later = max([high for low, high in windows if low <= due < high], default=due)
        if later > start:
            later = max([high for low, high in breaks if low <= later < high], default=later)
        if later <= due:
            return due
        due = later


def away_between(windows, breaks, due, moment):
    """[(from, to)] of the leave between ``due`` and ``moment``, never twice."""
    spans = []
    for low, high in sorted(windows):
        high = max([b for a, b in breaks if a <= high < b], default=high)
        low, high = max([low, due] + [s[1] for s in spans]), min(high, moment)
        if low < high:
            spans.append((low, high))
    return spans


class HoursMemo(dict):
    """Working hours already read, in the context as ``pb_hours_memo``."""


class ResourceCalendarAttendance(models.Model):
    _inherit = 'resource.calendar.attendance'

    @api.model
    def _read_group(self, domain, groupby=(), aggregates=(), having=(),
                    offset=0, limit=None, order=None):
        """The hours of a half day are asked per day and always read the whole
        calendar. A batch hands in a memo so each calendar is read once; nobody
        else is affected, and a caller cannot send one."""
        args = (domain, groupby, aggregates, having, offset, limit, order)
        memo = self.env.context.get('pb_hours_memo')
        if type(memo) is not HoursMemo:
            return super()._read_group(*args)
        key = repr(args)
        if key not in memo:
            memo[key] = super()._read_group(*args)
        return memo[key]


class PbAttendanceExceptionLeaveLate(models.AbstractModel):
    _inherit = 'pb.attendance.exception.engine'

    @api.model
    def _leave_late(self, shifts, arrivals, now=None):
        """{shift id: late minutes}, only for shifts with approved leave over
        part of them.

        ``arrivals``: {shift id: first clock-in, naive UTC}. Without one, the
        minutes "late so far" at ``now``: none while the leave is running or
        before the person is due. Without ``now`` too, no answer."""
        shifts = shifts.sudo().filtered(lambda s: s.employee_id and s.start_datetime and s.end_datetime)
        if not shifts:
            return {}
        days = shifts.mapped('date')
        # hours off after midnight of a night shift are on the next date
        parts = self._leave_parts(shifts.employee_id.ids, min(days), max(days) + timedelta(days=1))
        spans = {shift.id: self._leave_on(parts, shift.employee_id, shift.date,
                                          shift.start_datetime, shift.end_datetime)
                 for shift in shifts} if parts else {}
        shifts = shifts.filtered(lambda s: spans.get(s.id) and (arrivals.get(s.id) or now))
        out = {}
        for shift in self._leave_late_read(shifts):
            arrived = arrivals.get(shift.id)
            minutes = self._leave_late_minutes(shift, spans[shift.id], arrived or now, bool(arrived))
            if minutes is not None:
                out[shift.id] = minutes
        return out

    @api.model
    def _leave_late_read(self, shifts):
        """The shifts, with everything `_leave_late_minutes` needs read once
        for all of them. Working hours need nothing more."""
        return shifts

    @api.model
    def _leave_late_hours(self, day, rows):
        """The same for people with working hours and no shift, clocked in.
        ``rows``: {employee: (start, end, first clock-in)}, naive UTC. Answers
        {employee id: minutes}, only for people with approved part-day leave
        that touches their hours."""
        if not rows:
            return {}
        parts = self._leave_parts([e.id for e in rows], day, day + timedelta(days=1))
        out = {}
        for employee, (start, end, moment) in rows.items() if parts else ():
            spans = self._leave_on(parts, employee, day, start, end)
            if spans:
                out[employee.id] = self._late_without_leave(
                    start, end, spans, self._hours_breaks(employee, day), moment, True)
        return out

    @api.model
    def _leave_on(self, parts, employee, day, start, end):
        """The part-day leave (naive UTC) that touches ``start``-``end``."""
        return sorted({(low, high) for d in (day, day + timedelta(days=1))
                       for low, high in parts.get((employee.id, d.isoformat()), ())
                       if low < end and high > start})

    @api.model
    def _leave_late_minutes(self, shift, spans, moment, arrived):
        return self._late_without_leave(shift.start_datetime, shift.end_datetime, spans,
                                        self._hours_breaks(shift.employee_id, shift.date), moment, arrived)

    @api.model
    def _late_without_leave(self, start, end, spans, breaks, moment, arrived):
        moment = moment.replace(microsecond=0)
        due = leave_end(start, spans, breaks)
        if due >= end or moment <= due:
            return 0.0
        away = away_between(spans, breaks, due, moment)
        if not arrived and away and away[-1][1] == moment:
            return 0.0      # the leave is running now
        return max(0.0, (moment - due - sum((b - a for a, b in away), timedelta())).total_seconds() / 60)

    @api.model
    def _hours_breaks(self, employee, day):
        """[(from, to)] naive UTC: the gaps between this day's working hours."""
        employee = employee.sudo()
        rows = employee.resource_calendar_id.attendance_ids.filtered(
            lambda a: a.dayofweek == str(day.weekday()) and not getattr(a, 'display_type', False)
            and a.day_period != 'lunch').sorted('hour_from')
        tz = self.env['hr.attendance']._pb_local_tz(employee, {})

        def at(hour):
            local = tz.localize(datetime.combine(day, time.min) + timedelta(hours=hour))
            return local.astimezone(pytz.UTC).replace(tzinfo=None)
        return [(at(a.hour_to), at(b.hour_from)) for a, b in zip(rows, rows[1:]) if a.hour_to < b.hour_from]
