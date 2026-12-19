# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P6 — whose public holiday is it? (owner ruling O9, 2026-12-09)

Overtime pay rates, the overtime week grid and the timesheet "holiday" flag
used to treat EVERY public holiday of a company as a holiday for everybody in
it, whatever their country of work. They now ask this file, which answers each
PERSON's own public holidays.

THE RULE (one helper, three callers: ``pb_time_pay``'s ``_week``, its week-grid
override and, through the grid, ``pb_time_hub``'s person week)
------------------------------------------------------------------------------
A public holiday is a ``resource.calendar.leaves`` row with no resource and
``time_type = 'leave'`` (exactly the rows the old company-wide reader took).
Such a row of the person's company is a holiday for them when it

  * sits on no calendar (it is the whole company's), or
  * sits on their own working-hours calendar, or
  * sits on another calendar of the SAME country of work as theirs
    (``resource.calendar.pb_country_id``, P4; a calendar or company without a
    country compares equal to another without one — today's behaviour).

The third clause is wider than stock leave counting (which reads the person's
calendar only). It is there on purpose: a holiday written before P4 sits on the
company calendar only, and a Vietnam person on the Vietnam time-zone copy must
not lose it for overtime until somebody runs the catch-up. So a company with
one country loses nothing; only a holiday of ANOTHER country stops counting.

The person's calendar is the working-hours calendar of their current version;
with none, their company's default calendar.

The day(s) a row covers are read in the row's own calendar's time zone (the
company calendar's for a row on no calendar) — the arithmetic the old reader
used (``pb.time.pay._closure_days``), which read every row in the company
calendar's zone. For a company whose people and holidays all sit on one
calendar the answer is therefore exactly the old one.

NOTHING HERE WRITES. Reads only; one holiday search for all the companies, one
SQL read for the people's calendars (G23), no per-person query (R14).
"""

import logging
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import format_date

_logger = logging.getLogger(__name__)

#: The longest period the "who is affected" read accepts.
_IMPACT_MAX_DAYS = 731
#: Overtime request states that are still open (their kind can still change).
_OT_OPEN = ('draft', 'submitted')


class PbHolidaysPeople(models.AbstractModel):
    _inherit = 'pb.holidays'

    # ------------------------------------------------------------ people
    @api.model
    def _pb_person_calendars(self, employees):
        """``{employee id: (company id, calendar id)}`` — the working-hours
        calendar of each person's current version, else their company's
        default calendar. One SQL read (G23: the employee's calendar field is
        not stored)."""
        ids = [i for i in employees.ids if isinstance(i, int)]
        if not ids:
            return {}
        self.env['hr.employee'].flush_model(['company_id', 'current_version_id'])
        self.env['hr.version'].flush_model(['resource_calendar_id'])
        self.env['res.company'].flush_model(['resource_calendar_id'])
        self.env.cr.execute("""
            SELECT e.id, e.company_id,
                   COALESCE(v.resource_calendar_id, c.resource_calendar_id)
              FROM hr_employee e
         LEFT JOIN hr_version v ON v.id = e.current_version_id
         LEFT JOIN res_company c ON c.id = e.company_id
             WHERE e.id = ANY(%s)
        """, [ids])
        return {eid: (co or False, cal or False)
                for eid, co, cal in self.env.cr.fetchall()}

    # -------------------------------------------------------------- rows
    @api.model
    def _pb_holiday_rows(self, company_ids, date_from, date_to):
        """The public-holiday rows of these companies touching the period —
        the same search the old company-wide reader made."""
        start = datetime.combine(date_from - timedelta(days=1), time.min)
        end = datetime.combine(date_to + timedelta(days=1), time.max)
        return self.env['resource.calendar.leaves'].sudo().search([
            ('resource_id', '=', False),
            ('company_id', 'in', list(company_ids)),
            ('time_type', '=', 'leave'),
            ('date_from', '<=', end),
            ('date_to', '>=', start),
        ], order='date_from, id')

    @api.model
    def _pb_row_local_days(self, row, date_from, date_to, tz_cache,
                           company_zone=False):
        """The local days a holiday row covers inside [date_from, date_to].

        ``company_zone=False``: in the row's own calendar's time zone (the
        company calendar's for a row on no calendar) — the new rule.
        ``company_zone=True``: in the company calendar's zone for every row —
        what the old company-wide reader did."""
        company = row.company_id.sudo()
        cal = False if company_zone else row.calendar_id
        key = (company.id, cal.id if cal else 0)
        tzinfo = tz_cache.get(key)
        if tzinfo is None:
            tzinfo = tz_cache[key] = self._tz(
                cal or company.resource_calendar_id, company)
        first = self._local_date(row.date_from, tzinfo)
        last = self._local_date(row.date_to, tzinfo) or first
        days = []
        day = first
        while day and day <= last:
            if date_from <= day <= date_to:
                days.append(day)
            day += timedelta(days=1)
        return days

    # -------------------------------------------------------- the helper
    @api.model
    def _pb_holiday_dates_for(self, employees, date_from, date_to):
        """``{employee id: {date: holiday name}}`` — each person's OWN public
        holidays in [date_from, date_to] (module docstring for the rule).
        Every employee given has a key (an empty dict when none)."""
        employees = employees.sudo()
        out = {e.id: {} for e in employees}
        if not employees or not date_from or not date_to or date_to < date_from:
            return out
        places = self._pb_person_calendars(employees)
        company_ids = {co for co, _cal in places.values() if co}
        if not company_ids:
            return out
        rows = self._pb_holiday_rows(company_ids, date_from, date_to)
        cal_ids = {cal for _co, cal in places.values() if cal} | set(rows.calendar_id.ids)
        cal_country = {c.id: c.pb_country_id.id for c in
                       self.env['resource.calendar'].sudo().browse(list(cal_ids))}
        co_country = {c.id: c.country_id.id for c in
                      self.env['res.company'].sudo().browse(list(company_ids))}
        tz_cache = {}
        spans = defaultdict(list)          # company id -> [(cal, country, name, days)]
        for row in rows:
            days = self._pb_row_local_days(row, date_from, date_to, tz_cache)
            if not days:
                continue
            co = row.company_id.id
            cal = row.calendar_id.id or False
            country = (cal_country.get(cal) if cal else False) or co_country.get(co) or False
            spans[co].append((cal, country, row.name or '', days))
        by_place = {}
        for emp_id, (co, cal) in places.items():
            key = (co, cal)
            if key not in by_place:
                mine = (cal_country.get(cal) if cal else False) or co_country.get(co) or False
                found = {}
                for r_cal, r_country, name, days in spans.get(co, ()):
                    if r_cal and r_cal != cal and r_country != mine:
                        continue
                    for day in days:
                        found.setdefault(day, name)
                by_place[key] = found
            out[emp_id] = dict(by_place[key])
        return out

    @api.model
    def _pb_company_holiday_dates(self, company_ids, date_from, date_to):
        """``{company id: {date: holiday name}}`` — the OLD company-wide rule
        (every public-holiday row of the company, whatever its calendar, read
        in the company calendar's zone). Kept only to say who is affected."""
        out = {co: {} for co in company_ids}
        if not company_ids or date_to < date_from:
            return out
        tz_cache = {}
        for row in self._pb_holiday_rows(company_ids, date_from, date_to):
            for day in self._pb_row_local_days(row, date_from, date_to, tz_cache,
                                               company_zone=True):
                out.setdefault(row.company_id.id, {}).setdefault(day, row.name or '')
        return out


class PbTimeoffOvertimeImpact(models.AbstractModel):
    """"Who is affected" when overtime follows each person's own holidays
    (handover P6 §3). Read-only; for people who can see pay."""
    _inherit = 'pb.timeoff'

    @api.model
    def _pb_sees_pay(self):
        user = self.env.user
        return user.has_group('base.group_system') \
            or user.has_group('om_hr_payroll.group_hr_payroll_manager')

    @api.model
    def overtime_holiday_impact(self, date_from=False, date_to=False):
        """Per company and country of work: the holiday dates that stop being
        a holiday for some people, how many people, and the overtime entered
        on those dates as public-holiday overtime — still open (its kind can
        change) or approved (it keeps its rate). Hours only, no money.

        Default period: this calendar year. At most two years."""
        if not self._pb_sees_pay():
            raise AccessError(_("Only people who can see pay can see who is affected."))
        today = fields.Date.context_today(self)
        d_from = fields.Date.to_date(date_from) if date_from else date(today.year, 1, 1)
        d_to = fields.Date.to_date(date_to) if date_to else date(today.year, 12, 31)
        if d_to < d_from:
            raise UserError(_("The end date is before the start date."))
        if (d_to - d_from).days > _IMPACT_MAX_DAYS:
            raise UserError(_("Choose at most two years at a time."))
        company_ids = list(self.env.companies.ids or [self.env.company.id])
        return self.sudo()._pb_ot_impact(company_ids, d_from, d_to)

    def _pb_ot_impact(self, company_ids, d_from, d_to):
        Holidays = self.env['pb.holidays'].sudo()
        Employee = self.env['hr.employee'].sudo()
        Employee.flush_model(['active', 'company_id', 'pb_leave_country_id'])
        self.env.cr.execute("""
            SELECT id, company_id, pb_leave_country_id
              FROM hr_employee
             WHERE active AND company_id = ANY(%s)
        """, [company_ids])
        people = self.env.cr.fetchall()
        old = Holidays._pb_company_holiday_dates(company_ids, d_from, d_to)
        own = Holidays._pb_holiday_dates_for(
            Employee.browse([p[0] for p in people]), d_from, d_to)
        companies = {c.id: c for c in self.env['res.company'].sudo().browse(company_ids)}
        lost = {}                         # (emp, date) -> (company, country)
        for emp_id, co, country in people:
            mine = own.get(emp_id) or {}
            country = country or (companies[co].country_id.id if co in companies else False)
            for day in old.get(co) or {}:
                if day not in mine:
                    lost[(emp_id, day)] = (co, country or False)
        # overtime entered as public-holiday overtime on those person-days
        ot = defaultdict(lambda: {'open_entries': 0, 'open_hours': 0.0,
                                  'approved_entries': 0, 'approved_hours': 0.0})
        if lost and 'hr.overtime.request' in self.env:
            days = sorted({d for _e, d in lost})
            for r in self.env['hr.overtime.request'].sudo().search_read([
                    ('employee_id', 'in', sorted({e for e, _d in lost})),
                    ('date', '>=', days[0]), ('date', '<=', days[-1]),
                    ('overtime_type', '=', 'holiday'),
                    ('state', '!=', 'refused')],
                    ['employee_id', 'date', 'state', 'actual_hours',
                     'planned_hours', 'approved_hours']):
                key = (r['employee_id'][0], r['date'])
                if key not in lost:
                    continue
                bucket = ot[(lost[key], r['date'])]
                if r['state'] in _OT_OPEN:
                    bucket['open_entries'] += 1
                    bucket['open_hours'] += r['actual_hours'] or r['planned_hours'] or 0.0
                elif r['state'] == 'approved':
                    bucket['approved_entries'] += 1
                    bucket['approved_hours'] += (r['approved_hours'] or r['actual_hours']
                                                 or r['planned_hours'] or 0.0)
        groups = defaultdict(lambda: defaultdict(set))   # (co, country) -> date -> {emp}
        for (emp_id, day), place in lost.items():
            groups[place][day].add(emp_id)
        Country = self.env['res.country'].sudo()
        rows, totals = [], {'people': 0, 'open_entries': 0, 'open_hours': 0.0,
                            'approved_entries': 0, 'approved_hours': 0.0}
        for (co, country), by_day in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1] or 0)):
            company = companies.get(co)
            ctry = Country.browse(country) if country else Country
            dates, everyone = [], set()
            line = {'open_entries': 0, 'open_hours': 0.0,
                    'approved_entries': 0, 'approved_hours': 0.0}
            for day in sorted(by_day):
                who = by_day[day]
                everyone |= who
                b = ot.get(((co, country), day)) or {}
                item = {
                    'date': fields.Date.to_string(day),
                    'label': format_date(self.env, day, date_format='EEE d MMM y'),
                    'name': (old.get(co) or {}).get(day, ''),
                    'people': len(who),
                    'open_entries': b.get('open_entries', 0),
                    'open_hours': round(b.get('open_hours', 0.0), 2),
                    'approved_entries': b.get('approved_entries', 0),
                    'approved_hours': round(b.get('approved_hours', 0.0), 2),
                }
                for k in line:
                    line[k] += item[k]
                dates.append(item)
            rows.append({
                'company_id': co,
                'company': company.name if company else '',
                'country_code': ctry.code or '',
                'country': ctry.name or _("No country set"),
                'people': len(everyone),
                'dates': dates,
                'open_entries': line['open_entries'],
                'open_hours': round(line['open_hours'], 2),
                'approved_entries': line['approved_entries'],
                'approved_hours': round(line['approved_hours'], 2),
            })
            totals['people'] += len(everyone)
            for k in ('open_entries', 'open_hours', 'approved_entries', 'approved_hours'):
                totals[k] += line[k]
        totals['open_hours'] = round(totals['open_hours'], 2)
        totals['approved_hours'] = round(totals['approved_hours'], 2)
        return {
            'date_from': fields.Date.to_string(d_from),
            'date_to': fields.Date.to_string(d_to),
            'rows': rows,
            'totals': totals,
        }
