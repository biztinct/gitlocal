"""Read-only, batched evidence shared by time reports and team review."""
from collections import defaultdict
from datetime import datetime, time, timedelta

import pytz

from odoo import models
from odoo.addons.pb_clock.models import clock_code


class ClockLine(models.Model):
    _inherit = 'pb.clock.connector.event'

    #: A period of a whole company is asked for by its days (ATTREVIEW V6).
    _pb_company_day_idx = models.Index('(company_id, punch_local)')


class DayEvidence(models.Model):
    _inherit = 'hr.shift.planning'

    @staticmethod
    def _pb_own_codes(person):
        """Every spelling of the number a clock may send for this person."""
        code = (person.pb_clock_code or person.barcode or '').strip()
        if not code:
            return set()
        return clock_code.variants(code) if code.isdigit() else {code}

    def _pb_code_owners(self, company):
        """({employee id: sorted clock numbers that are theirs}, unsure ids)
        for everybody in the company, archived or not.

        Whose number it is depends on the company's staff alone, not on who is
        asked about, so one answer serves every team and period. The `unsure`
        are the exceptions, whose records do depend on who else is in the
        list: a person reached through a number that belongs to somebody else's
        spellings, or a number saved with a space around it. Read those with
        `_pb_day_punches()` for the whole list, never through `owners`."""
        people = self.env['hr.employee'].sudo().with_context(active_test=False).search([('company_id', '=', company.id)])
        own = {person.id: self._pb_own_codes(person) for person in people}
        index = self.env['pb.clock.pairing'].sudo()._code_index(company, set().union(*own.values()))
        owners = {number: sorted(c for c in codes if c in index and index[c].id == number) for number, codes in own.items()}
        unsure = {person.id for code, person in index.items() if code not in own.get(person.id, ())}
        spaced = set()
        for person in people:
            for value in (person.pb_clock_code, person.barcode, person.identification_id):
                if value and value != value.strip():
                    unsure.add(person.id)
                    spaced.add(clock_code.norm(value))
        if spaced:
            unsure.update(number for number, codes in own.items() if any(clock_code.norm(c) in spaced for c in codes))
        return owners, unsure

    def _pb_day_punches(self, groups=None, owners=None):
        """{(employee id, zone, day): {clock times}}. `groups` may be passed by
        a caller that has already read its rows, as {(company id, zone):
        (days, employee ids)}; it must describe exactly these rows. `owners`:
        the clock numbers of these people (`_pb_code_owners`), when known."""
        points = defaultdict(set)
        if groups is None:
            groups = {}
            zones = {p.id: p.tz for p in self.pb_policy_id}
            for row in self:
                company, zone = row.company_id.id, zones.get(row.pb_policy_id.id)
                if company and zone:
                    days, ids = groups.setdefault((company, zone), (set(), set()))
                    days.add(row.date)
                    ids.add(row.employee_id.id)
        for company in self.env['res.company'].browse(dict.fromkeys(c for c, _zone in groups)):
            for zone, (days, ids) in [(z, g) for (c, z), g in groups.items() if c == company.id]:
                people = self.env['hr.employee'].browse(ids)
                tz = pytz.timezone(zone)
                start = datetime.combine(min(days), time.min) - timedelta(days=1)
                stop = datetime.combine(max(days), time.min) + timedelta(days=2)
                if owners is None:
                    codes = set().union(*map(self._pb_own_codes, people))
                    index = self.env['pb.clock.pairing'].sudo()._code_index(company, codes)
                    owner = {code: person.id for code, person in index.items()}
                else:
                    owner = {code: number for number in ids for code in owners.get(number, ())}
                if owner:
                    # Plain values in one query: a month holds two or more
                    # records per person per day.
                    Event = self.env['pb.clock.connector.event'].sudo()
                    query = Event._search([
                        ('company_id', '=', company.id), ('connector_id.tz', '=', zone),
                        ('user_code', 'in', list(owner)), ('state', 'in', ['ready', 'posted', 'duplicate']),
                        ('punch_local', '>=', start), ('punch_local', '<', stop)])
                    for code, stamp in self.env.execute_query(query.select(*(
                            Event._field_to_sql(query.table, name, query) for name in ('user_code', 'punch_local')))):
                        emp = owner[code]
                        if emp in ids:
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
