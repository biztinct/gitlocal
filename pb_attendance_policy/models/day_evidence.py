"""Read-only, batched evidence shared by time reports and team review."""
from collections import defaultdict
from datetime import datetime, time, timedelta

import pytz

from odoo import models
from odoo.addons.pb_clock.models import clock_code


class DayEvidence(models.Model):
    _inherit = 'hr.shift.planning'

    def _pb_day_punches(self):
        points = defaultdict(set)
        for company in self.company_id:
            shifts = self.filtered(lambda r: r.company_id == company and r.pb_policy_id)
            for zone in set(shifts.pb_policy_id.mapped('tz')):
                rows = shifts.filtered(lambda r: r.pb_policy_id.tz == zone)
                people = rows.employee_id
                tz = pytz.timezone(zone)
                start = datetime.combine(min(rows.mapped('date')), time.min) - timedelta(days=1)
                stop = datetime.combine(max(rows.mapped('date')), time.min) + timedelta(days=2)
                codes = set()
                for person in people:
                    code = (person.pb_clock_code or person.barcode or '').strip()
                    if code:
                        codes.update(clock_code.variants(code) if code.isdigit() else [code])
                index = self.env['pb.clock.pairing'].sudo()._code_index(company, codes)
                ids = set(people.ids)
                if index:
                    events = self.env['pb.clock.connector.event'].sudo().search_read([
                        ('company_id', '=', company.id), ('connector_id.tz', '=', zone),
                        ('user_code', 'in', list(index)), ('state', 'in', ['ready', 'posted', 'duplicate']),
                        ('punch_local', '>=', start), ('punch_local', '<', stop)],
                        ['user_code', 'punch_local'])
                    for event in events:
                        emp = index[event['user_code']].id
                        if emp in ids:
                            stamp = event['punch_local']
                            points[emp, zone, stamp.date()].add(stamp)
                ledger = self.env['pb.clock.punch'].sudo().search([
                    ('company_id', '=', company.id), ('employee_id', 'in', people.ids),
                    ('punch_utc', '>=', tz.localize(start).astimezone(pytz.utc).replace(tzinfo=None)),
                    ('punch_utc', '<', tz.localize(stop).astimezone(pytz.utc).replace(tzinfo=None)),
                    ('state', 'in', ['matched', 'paired', 'middle', 'held', 'ignored_duplicate_tap'])])
                ledger.fetch(['employee_id', 'punch_utc'])
                for tap in ledger:
                    stamp = pytz.utc.localize(tap.punch_utc).astimezone(tz).replace(tzinfo=None)
                    points[tap.employee_id.id, zone, stamp.date()].add(stamp)
        return points

    def _pb_excused_dates(self, points=None):
        """No missing-time warning on a covered day. Never hide conflicting punches.

        Approved leave covers a day when the REQUEST covers the whole day,
        whatever unit its kind is counted in (ATTREVIEW-V2 P2): a whole-day
        kind always; a half-day kind when that day is not cut to a morning or
        an afternoon; an hour kind only when its times cover the whole
        planned shift. A half day or a few hours never excuse the day."""
        rows = self.filtered(lambda r: r.pb_policy_id and not r.pb_attendance_id
                             and not r.pb_corrected_in and not r.pb_corrected_out)
        if not rows:
            return {}
        candidates = {}
        if 'hr.leave' in self.env:
            lo, hi = min(rows.mapped('date')), max(rows.mapped('date'))
            leaves = self.env['hr.leave'].sudo().search([
                ('employee_id', 'in', rows.employee_id.ids), ('state', '=', 'validate'),
                ('request_date_from', '<=', hi), ('request_date_to', '>=', lo)])
            by_day = defaultdict(list)
            for leave in leaves:
                day = max(lo, leave.request_date_from)
                while day <= min(hi, leave.request_date_to):
                    by_day[leave.employee_id.id, day].append(leave)
                    day += timedelta(days=1)
            for row in rows:
                if self._pb_leave_covers(by_day.get((row.employee_id.id, row.date), ()), row):
                    candidates[row.id] = 'leave'
        for row in rows:
            joined = row.employee_id.date_of_joining
            if joined and row.date < joined:
                candidates[row.id] = 'before'
        if not candidates:
            return {}
        subset = rows.filtered(lambda r: r.id in candidates)
        if points is None:
            points = subset._pb_day_punches()
        excused = {}
        for r in subset:
            employee, day, zone = r.employee_id.id, r.date, r.pb_policy_id.tz
            if points.get((employee, zone, day)):
                continue
            stop = pytz.utc.localize(r.end_datetime).astimezone(pytz.timezone(zone)).replace(tzinfo=None)
            if stop.date() > day and any(p <= stop + timedelta(hours=r.pb_policy_id.capture_after)
                                         for p in points.get((employee, zone, stop.date()), ())):
                continue
            excused[r.id] = candidates[r.id]
        return excused

    @staticmethod
    def _pb_leave_covers(leaves, row):
        """Do these requests cover the whole of the row's day? One of them
        does, or a morning and an afternoon together. Hours may miss a shift
        edge by one minute: a request cannot say 00:00 or 24:00."""
        day, slack, halves = row.date, timedelta(minutes=1), set()
        for leave in leaves:
            if leave.request_unit_hours:
                if (leave.date_from and leave.date_to and row.start_datetime and row.end_datetime
                        and leave.date_from - slack <= row.start_datetime
                        and leave.date_to + slack >= row.end_datetime):
                    return True
            elif leave.request_unit_half and day == leave.request_date_from and leave.request_date_from_period == 'pm':
                halves.add('pm')
            elif leave.request_unit_half and day == leave.request_date_to and leave.request_date_to_period == 'am':
                halves.add('am')
            else:
                return True
        return len(halves) == 2
