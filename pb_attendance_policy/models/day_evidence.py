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
        """No missing-time warning on a covered day. Never hide conflicting punches."""
        rows = self.filtered(lambda r: r.pb_policy_id and not r.pb_attendance_id
                             and not r.pb_corrected_in and not r.pb_corrected_out)
        if not rows:
            return {}
        candidates = {}
        if 'hr.leave' in self.env:
            lo, hi = min(rows.mapped('date')), max(rows.mapped('date'))
            leaves = self.env['hr.leave'].sudo().search([
                ('employee_id', 'in', rows.employee_id.ids), ('state', '=', 'validate'),
                ('request_unit_half', '=', False), ('request_unit_hours', '=', False),
                ('request_date_from', '<=', hi), ('request_date_to', '>=', lo)])
            for leave in leaves:
                day = max(lo, leave.request_date_from)
                while day <= min(hi, leave.request_date_to):
                    candidates[leave.employee_id.id, day] = 'leave'
                    day += timedelta(days=1)
        for row in rows:
            joined = row.employee_id.date_of_joining
            if joined and row.date < joined:
                candidates[row.employee_id.id, row.date] = 'before'
        if not candidates:
            return {}
        subset = rows.filtered(lambda r: (r.employee_id.id, r.date) in candidates)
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
            excused[r.id] = candidates[employee, day]
        return excused
