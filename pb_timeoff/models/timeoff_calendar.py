# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P3 — the "Leave calendar" tab (Month, By person, By department)
and the Month view the Calendar area opens.

Reads only. Doctrine as everywhere on this page: the officer reads pass
``_require_officer`` as the REAL user, then read sudo inside
``env.companies``. The one exception is ``get_calendar_month_public`` (the
Calendar › Leave calendar door), which searches leave AS THE REAL USER — stock
leave visibility decides who sees what, exactly as the old Calendar lens did.

One rule for every day shown (so the calendar never contradicts the count):
a request is drawn on a day only when that day is a working day on the
person's OWN working-hours calendar and no holiday sits on it there — the days
stock counts (FACTS F20). A weekend or a holiday inside a request shows as
what it is. Holidays are read from each person's own calendar (rows without a
person, on that calendar or on every calendar of the person's company), never
from a list of countries: what the calendar shows as a holiday is what leave
counting skips. Nothing here writes a holiday (P4 owns that).
"""

import math
from collections import Counter, defaultdict
from datetime import datetime, time, timedelta

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import AccessError
from odoo.tools.misc import format_date

from .pb_timeoff import _HEATMAP_SCAN, _LIVE_STATES

#: The Calendar door's Month view: at most this many requests (the Calendar
#: lens's own cap); every request is sent, so its name search works.
_MONTH_CAP = 1000
#: TIME OFF's Month view reads like the other views (one scan, capped like
#: the heatmap) but sends only the first names of each day and the day's
#: total; "+N more" asks for that one day (``get_calendar_day``).
_MONTH_SCAN = _HEATMAP_SCAN
_MONTH_SHOWN = 3
#: By person: one leave scan per month, capped like the heatmap.
_PEOPLE_SCAN = _HEATMAP_SCAN
#: By person: rows per page.
_PEOPLE_PAGE = 50
#: The "too many out" mark: at least this many people, or a quarter.
_LIMIT_MIN = 3
_LIMIT_SHARE = 0.25
#: TIMEOFF2 P5 (ruling A20): the mark is judged per DEPARTMENT — a
#: department of at least this many people in scope …
_DEPT_MIN_PEOPLE = 4
#: … is marked on a day when at least max(this, a quarter of it) are off.
_DEPT_MIN_OFF = 2
#: The colour of a request whose kind the reader may not see.
_PLAIN_COLOR = '#94A0B4'


class PbTimeoffCalendar(models.AbstractModel):
    _inherit = 'pb.timeoff'

    # ================================================================ helpers
    def _cal_su(self):
        """sudo, reading ONLY the fields asked for: an employee or a request
        carries hundreds of fields, and these views touch thousands of rows
        (R14) — the default prefetch of every field cost seconds."""
        return self.sudo().with_context(prefetch_fields=False)

    def _cal_state(self, state):
        return 'approved' if state == 'validate' else 'waiting'

    def _cal_days(self, first, last):
        return [first + timedelta(days=i) for i in range((last - first).days + 1)]

    def _cal_emp_calendars(self, emp_ids):
        """``{employee id: (calendar id or 0, company id)}`` from the
        person's CURRENT working hours, in one query (no per-person read)."""
        if not emp_ids:
            return {}
        self.env['hr.employee'].flush_model(['company_id', 'current_version_id'])
        self.env['hr.version'].flush_model(['resource_calendar_id'])
        self.env.cr.execute("""
            SELECT e.id, COALESCE(v.resource_calendar_id, 0), e.company_id
              FROM hr_employee e
         LEFT JOIN hr_version v ON v.id = e.current_version_id
             WHERE e.id = ANY(%s)
        """, [list(emp_ids)])
        return {eid: (cal, co) for eid, cal, co in self.env.cr.fetchall()}

    def _cal_working(self, cal_ids, first, last):
        """``{calendar id: set of dates with working time}``; a calendar with
        flexible hours, or no calendar at all (id 0), works every day (stock
        counts calendar days for those people)."""
        out = {}
        Cal = self.env['resource.calendar'].sudo()
        every = set(self._cal_days(first, last))
        for cid in set(cal_ids):
            cal = Cal.browse(cid).exists() if cid else Cal
            if not cal or cal.flexible_hours:
                out[cid] = every
                continue
            tz = pytz.timezone(cal.tz or 'UTC')
            start = tz.localize(datetime.combine(first, time.min))
            end = tz.localize(datetime.combine(last, time.max))
            days = set()
            for a, _b, meta in cal._attendance_intervals_batch(start, end)[False]:
                if any(x._is_work_period() for x in meta.sudo()):
                    days.add(a.date())
            out[cid] = days
        return out

    def _cal_holidays(self, pairs, first, last):
        """``{(calendar id, company id): {date: [{name, kind, kind_label}]}}``.
        ONE read of the rows without a person over the month: a row on that
        calendar, or a row on every calendar (no calendar) of that company —
        the rows stock's own counting skips (F20)."""
        pairs = {p for p in pairs if p[1]}
        out = {p: defaultdict(list) for p in pairs}
        if not pairs:
            return out
        cal_ids = sorted({c for c, _co in pairs if c})
        co_ids = sorted({co for _c, co in pairs})
        lo = datetime.combine(first - timedelta(days=1), time.min)
        hi = datetime.combine(last + timedelta(days=2), time.min)
        Rows = self.env['resource.calendar.leaves'].sudo()
        rows = Rows.search([
            ('resource_id', '=', False), ('time_type', '=', 'leave'),
            ('company_id', 'in', co_ids),
            ('calendar_id', 'in', [False] + cal_ids),
            ('date_from', '<', hi), ('date_to', '>', lo),
        ], order='date_from, id')
        if not rows:
            return out
        has_kind = 'pb_holiday_kind' in Rows._fields
        labels = dict(Rows._fields['pb_holiday_kind']._description_selection(self.env)) \
            if has_kind else {}
        tzs = {c.id: pytz.timezone(c.tz or 'UTC')
               for c in self.env['resource.calendar'].sudo().browse(cal_ids)}
        for (cid, co) in pairs:
            tz = tzs.get(cid) or pytz.utc
            seen = set()
            for row in rows:
                if row.company_id.id != co or (row.calendar_id and row.calendar_id.id != cid):
                    continue
                a = pytz.utc.localize(row.date_from).astimezone(tz).date()
                # a row ending exactly at midnight does not cover that day
                b = (pytz.utc.localize(row.date_to).astimezone(tz) - timedelta(seconds=1)).date()
                kind = (row.pb_holiday_kind if has_kind else '') or 'public'
                d = max(a, first)
                while d <= min(b, last):
                    key = (d, row.name or '')
                    if key not in seen:
                        seen.add(key)
                        out[(cid, co)][d].append({
                            'name': row.name or _('Holiday'), 'kind': kind,
                            'kind_label': labels.get(kind, '') or _('Holiday'),
                        })
                    d += timedelta(days=1)
        return out

    def _cal_shown_days(self, row, place, working, holidays, first, last):
        """The days of the month this request is drawn on: working days of
        the person's calendar with no holiday there (the days it counts)."""
        df, dt = row['df'], row['dt']
        if not (df and dt):
            return []
        days = working.get(place[0], set())
        hol = holidays.get(place, {})
        out = []
        d = max(df, first)
        while d <= min(dt, last):
            if d in days and not hol.get(d):
                out.append(d)
            d += timedelta(days=1)
        return out

    def _cal_range(self, a, b, memo=None):
        """``_range`` once per pair of dates (formatting a date is slow and
        a month repeats the same few hundred pairs)."""
        if memo is None:
            return self._range(a, b)
        key = (a, b)
        if key not in memo:
            memo[key] = self._range(a, b)
        return memo[key]

    def _cal_leave_row(self, row, show_kind=True, memo=None):
        df, dt = row['df'], row['dt']
        return {
            'id': row['id'],
            'employee_id': row['emp'],
            'name': row['name'],
            'kind': row['kind'] if show_kind else _('Time off'),
            'color': row['color'] if show_kind else _PLAIN_COLOR,
            'state': self._cal_state(row['state']),
            'from': df.isoformat() if df else '',
            'to': dt.isoformat() if dt else '',
            'range': self._cal_range(df, dt, memo) if df else '',
        }

    def _cal_head(self, first):
        today = fields.Date.context_today(self)
        return {
            'month': first.strftime('%Y-%m'),
            'month_label': format_date(self.env, first, date_format='MMMM y'),
            'today': today.isoformat(),
        }

    def _cal_scope_people(self, scope):
        """The ids of the people of the shared line (active, these
        companies), by name — one query, no record read (R14)."""
        Emp = self.env['hr.employee']
        query = Emp._search(self._emp_base_domain() + self._scope_emp_domain(scope), order='name, id')
        self.env.cr.execute(query.select('"hr_employee"."id"'))
        return [r[0] for r in self.env.cr.fetchall()]

    def _cal_officer_domain(self, first, last, extra, states):
        return [
            ('state', 'in', list(states)),
            ('employee_id.company_id', 'in', self._co_ids()),
            ('employee_id.active', '=', True),
            ('request_date_from', '<=', last),
            ('request_date_to', '>=', first),
        ] + list(extra or [])

    def _cal_leaves(self, domain, cap, Leave=None):
        """``([row], truncated)``: the requests of ``domain`` as plain rows
        ``{id, emp, co, name, kind, color, state, df, dt}`` — ONE query for
        the requests, one for the names, one for the kinds. ``Leave`` decides
        the access: sudo for the officer views, the REAL user for the
        Calendar door (its record rules apply to the query)."""
        Leave = self.env['hr.leave'] if Leave is None else Leave
        Leave.flush_model(['employee_id', 'holiday_status_id', 'state', 'request_date_from',
                           'request_date_to', 'date_from', 'date_to'])
        query = Leave._search(domain, order='request_date_from, id', limit=cap + 1)
        self.env.cr.execute(query.select(
            '"hr_leave"."id"', '"hr_leave"."employee_id"', '"hr_leave"."holiday_status_id"',
            '"hr_leave"."state"', '"hr_leave"."request_date_from"', '"hr_leave"."request_date_to"',
            '"hr_leave"."date_from"', '"hr_leave"."date_to"'))
        raw = self.env.cr.fetchall()
        truncated = len(raw) > cap
        raw = raw[:cap]
        emp_ids = list({r[1] for r in raw if r[1]})
        people = {}
        if emp_ids:
            self.env['hr.employee'].flush_model(['name', 'company_id'])
            self.env.cr.execute("SELECT id, name, company_id FROM hr_employee WHERE id = ANY(%s)",
                                [emp_ids])
            people = {i: (n, co) for i, n, co in self.env.cr.fetchall()}
        kinds = {}
        for lt in self.env['hr.leave.type'].sudo().browse(list({r[2] for r in raw if r[2]})):
            kinds[lt.id] = (lt.name or '', self._type_chip(lt)['color'])
        rows = []
        for lid, eid, kid, state, rdf, rdt, dfrom, dto in raw:
            df = rdf or (dfrom.date() if dfrom else None)
            dt = rdt or (dto.date() if dto else df)
            name, co = people.get(eid, ('', 0))
            kname, color = kinds.get(kid, ('', _PLAIN_COLOR))
            rows.append({'id': lid, 'emp': eid, 'co': co, 'name': name or '', 'kind': kname,
                         'color': color, 'state': state, 'df': df, 'dt': dt})
        return rows, truncated

    def _cal_country_of_places(self, emp_ids):
        """``{(calendar, company): country code}`` — the country of work most
        people on that calendar have (a holiday's country on "All")."""
        if not emp_ids:
            return {}
        self.env['hr.employee'].flush_model(['pb_leave_country_id', 'company_id', 'current_version_id'])
        self.env.cr.execute("""
            SELECT COALESCE(v.resource_calendar_id, 0), e.company_id, c.code, count(*)
              FROM hr_employee e
         LEFT JOIN hr_version v ON v.id = e.current_version_id
         LEFT JOIN res_country c ON c.id = e.pb_leave_country_id
             WHERE e.id = ANY(%s)
          GROUP BY 1, 2, 3
        """, [list(emp_ids)])
        best = {}
        for cal, co, code, n in self.env.cr.fetchall():
            key = (cal, co)
            if code and (key not in best or n > best[key][1]):
                best[key] = (code, n)
        return {k: v[0] for k, v in best.items()}

    # ================================================================ Month
    @api.model
    def get_calendar_month(self, scope=None, month=False):
        """The Month view inside TIME OFF: approved and waiting requests of
        the people on the shared line, and the holidays on their calendars."""
        self._require_officer()
        su = self._cal_su()
        first, last = su._month_bounds(month)
        people = su._cal_scope_people(scope)
        leaves, truncated = su._cal_leaves(
            su._cal_officer_domain(first, last, su._scope_leave_domain(scope), _LIVE_STATES), _MONTH_SCAN)
        out = su._cal_month(first, last, leaves, people, truncated, show_kind=lambda row: True,
                            top=_MONTH_SHOWN)
        out['multi_country'] = len(set(su._cal_country_of_places(people).values())) > 1 \
            and not su._scope_norm(scope)['country']
        return out

    def _cal_month(self, first, last, leaves, place_emp_ids, truncated, show_kind, top=None):
        """The Month payload: per day the ids of the requests drawn on it
        (``top``: only the first ``top`` of them, and ``count`` = all) and
        the holidays of the people's calendars (one per name and date); the
        requests themselves once, in ``leaves`` (only the ones referenced).
        A day lists its requests by first day, then name: a request that
        runs over several days keeps its place, like a bar."""
        places = self._cal_emp_calendars(set(place_emp_ids) | {r['emp'] for r in leaves})
        working = self._cal_working({p[0] for p in places.values()}, first, last)
        holidays = self._cal_holidays(set(places.values()), first, last)
        country = self._cal_country_of_places(list(place_emp_ids))
        per_day = defaultdict(list)
        rows = {}
        kinds = {}
        memo = {}
        for lv in leaves:
            place = places.get(lv['emp'], (0, lv['co']))
            shown = self._cal_shown_days(lv, place, working, holidays, first, last)
            if not shown:
                continue
            row = self._cal_leave_row(lv, show_kind=show_kind(lv), memo=memo)
            rows[lv['id']] = row
            kinds.setdefault(row['kind'], row['color'])
            for d in shown:
                per_day[d].append(lv['id'])
        hol_day = defaultdict(dict)
        mine = set(place_emp_ids)
        wanted = {p for e, p in places.items() if e in mine} or set(places.values())
        for place in wanted:
            for d, items in holidays.get(place, {}).items():
                for h in items:
                    key = h['name']
                    if key not in hol_day[d]:
                        hol_day[d][key] = dict(h, country_code=country.get(place, ''))
        days = []
        used = set()
        for d in self._cal_days(first, last):
            ids = sorted(per_day.get(d, []), key=lambda i: (
                rows[i]['from'], rows[i]['name'].lower(), i))
            shown = ids[:top] if top else ids
            used.update(shown)
            days.append({
                'date': d.isoformat(), 'day': d.day, 'weekday': d.weekday(),
                'weekend': d.weekday() >= 5,
                'leave_ids': shown,
                'count': len(ids),
                'holidays': sorted(hol_day[d].values(), key=lambda h: (h['country_code'], h['name'])),
            })
        out = self._cal_head(first)
        out.update({
            'days': days,
            'leaves': {str(k): v for k, v in rows.items() if k in used},
            'count': len(rows),
            'truncated': truncated,
            'kinds_used': [{'name': k, 'color': c} for k, c in sorted(kinds.items())],
        })
        return out

    @api.model
    def get_calendar_day(self, scope=None, day=False):
        """"+N more" on the Month view: every request drawn on that one day
        (same rule and order as the month), for the people on the line."""
        self._require_officer()
        su = self._cal_su()
        try:
            d = fields.Date.to_date(day)
        except (TypeError, ValueError):
            d = None
        if not d:
            return {'date': '', 'leaves': [], 'truncated': False}
        leaves, truncated = su._cal_leaves(
            su._cal_officer_domain(d, d, su._scope_leave_domain(scope), _LIVE_STATES), _PEOPLE_SCAN)
        month = su._cal_month(d, d, leaves, [], truncated, show_kind=lambda row: True)
        today = month['days'][0] if month['days'] else {'leave_ids': []}
        return {'date': d.isoformat(),
                'leaves': [month['leaves'][str(i)] for i in today['leave_ids']],
                'truncated': truncated}

    # ================================================================ By person
    @api.model
    def get_calendar_people(self, scope=None, month=False, offset=0, limit=_PEOPLE_PAGE,
                            only_off=False):
        """The wall chart: one row per person (paged), one cell per day.

        ``counts`` (people off per day), ``total`` and ``people_off`` are over
        the WHOLE filtered set, not the page. ``limit_per_day`` = the larger of
        3 and a quarter of the filtered people: at or above it a day is marked
        "too many out". ``only_off``: only the people with a day of leave in
        this month."""
        self._require_officer()
        su = self._cal_su()
        first, last = su._month_bounds(month)
        try:
            offset = max(0, int(offset or 0))
            limit = max(1, min(200, int(limit or _PEOPLE_PAGE)))
        except (TypeError, ValueError):
            offset, limit = 0, _PEOPLE_PAGE
        people = su._cal_scope_people(scope)
        leaves, truncated = su._cal_leaves(
            su._cal_officer_domain(first, last, su._scope_leave_domain(scope), _LIVE_STATES), _PEOPLE_SCAN)
        places = su._cal_emp_calendars({r['emp'] for r in leaves})
        working = su._cal_working({p[0] for p in places.values()}, first, last)
        holidays = su._cal_holidays(set(places.values()), first, last)
        # who is off on which day, over the whole filtered set
        off = defaultdict(dict)        # emp id -> {date: leave}
        for lv in leaves:
            place = places.get(lv['emp'], (0, lv['co']))
            for d in su._cal_shown_days(lv, place, working, holidays, first, last):
                # approved wins over waiting on the same day
                cur = off[lv['emp']].get(d)
                if cur is None or (cur['state'] != 'validate' and lv['state'] == 'validate'):
                    off[lv['emp']][d] = lv
        counts = Counter()
        for _eid, days in off.items():
            for d in days:
                counts[d] += 1
        too_many = su._cal_too_many(people, off)
        everyone = len(people)
        pool = [i for i in people if i in off] if only_off else people
        total = len(pool)
        # a fresh recordset: reads (names, departments) fetch the page only,
        # never the whole filtered set
        page = su.env['hr.employee'].browse(pool[offset:offset + limit])
        # the page's calendars (people with no leave this month too)
        page_places = su._cal_emp_calendars(page.ids)
        missing = {p for p in page_places.values() if p not in holidays}
        if missing:
            holidays.update(su._cal_holidays(missing, first, last))
        new_cals = {p[0] for p in page_places.values()} - set(working)
        if new_cals:
            working.update(su._cal_working(new_cals, first, last))
        country = su._cal_country_of_places(page.ids)
        all_days = su._cal_days(first, last)
        rows = []
        kinds = {}
        memo = {}
        for emp in page:
            place = page_places.get(emp.id, (0, emp.company_id.id))
            work = working.get(place[0], set())
            hol = holidays.get(place, {})
            cells = {}
            mine = off.get(emp.id, {})
            for d in all_days:
                key = d.isoformat()
                if d not in work:
                    cells[key] = {'off': True}
                elif hol.get(d):
                    h = hol[d][0]
                    cells[key] = {'holiday': {'name': h['name'], 'kind_label': h['kind_label']}}
                elif d in mine:
                    row = su._cal_leave_row(mine[d], memo=memo)
                    kinds.setdefault(row['kind'], row['color'])
                    cells[key] = {'leave': row}
            card = su._emp_card(emp)
            card['country_code'] = emp.pb_leave_country_id.code or ''
            rows.append({'employee': card, 'cells': cells})
        out = su._cal_head(first)
        out.update({
            'days': [{'date': d.isoformat(), 'day': d.day, 'weekday': d.weekday(),
                      'letter': format_date(su.env, d, date_format='EEEEE'),
                      'weekend': d.weekday() >= 5} for d in all_days],
            'rows': rows,
            'counts': {d.isoformat(): n for d, n in counts.items()},
            'limit_per_day': max(_LIMIT_MIN, int(math.ceil(everyone * _LIMIT_SHARE))),
            'too_many': too_many,
            'people': everyone,
            'people_off': len(off),
            'total': total,
            'offset': offset,
            'limit': limit,
            'only_off': bool(only_off),
            'truncated': truncated,
            'multi_country': len(set(country.values())) > 1,
            'kinds_used': [{'name': k, 'color': c} for k, c in sorted(kinds.items())],
        })
        return out

    def _cal_too_many(self, people, off):
        """Ruling A20: ``{iso day: [{department, off, people}]}`` — a day is
        marked when, in a department of the filtered people with at least 4
        of them, the people off that day are at least max(2, a quarter of
        that department). People with no department are never marked. One
        query for the departments (R14)."""
        if not people or not off:
            return {}
        self.env['hr.employee'].flush_model(['current_version_id'])
        self.env['hr.version'].flush_model(['department_id'])
        # the department lives on the person's current version (Odoo 19)
        self.env.cr.execute("""SELECT e.id, v.department_id FROM hr_employee e
                                 LEFT JOIN hr_version v ON v.id = e.current_version_id
                                 WHERE e.id = ANY(%s)""", [list(people)])
        dept_of = {eid: did for eid, did in self.env.cr.fetchall() if did}
        size = Counter(dept_of.values())
        big = {did for did, n in size.items() if n >= _DEPT_MIN_PEOPLE}
        if not big:
            return {}
        per_day = defaultdict(Counter)
        for eid, days in off.items():
            did = dept_of.get(eid)
            if did in big:
                for d in days:
                    per_day[d][did] += 1
        marked = {}
        names = {}
        for d, by_dept in per_day.items():
            hits = []
            for did, n in by_dept.items():
                if n >= max(_DEPT_MIN_OFF, _LIMIT_SHARE * size[did]):
                    hits.append((did, n))
            if not hits:
                continue
            for did, _n in hits:
                names.setdefault(did, None)
            marked[d] = hits
        if not marked:
            return {}
        for dept in self.env['hr.department'].sudo().browse(list(names)):
            names[dept.id] = dept.name or ''
        return {d.isoformat(): sorted(({'department': names.get(did) or '', 'off': n, 'people': size[did]}
                                       for did, n in hits), key=lambda h: (-h['off'], h['department']))
                for d, hits in marked.items()}

    # ================================================================ By department
    @api.model
    def get_calendar_heatmap(self, scope=None, month=False):
        """By department: the old Overview heatmap, unchanged, narrowed by
        the shared line (``get_overview`` already did this)."""
        self._require_officer()
        su = self._cal_su()
        first, last = su._month_bounds(month)
        out = su._cal_head(first)
        out['heatmap'] = su._heatmap(first, last, extra=su._scope_leave_domain(scope))
        return out

    # ================================================================ the Calendar door
    @api.model
    def get_calendar_month_public(self, month=False):
        """Calendar › Leave calendar (the Calendar area's door to the same
        Month view). AS THE REAL USER: internal users only, no officer gate,
        no sudo on the leave search — stock leave visibility decides who is
        seen. Approved leave only. The kind's name only for leave officers,
        the person themselves and their leave manager; "Time off" otherwise
        (the Calendar lens's own rule, pb_hiring shared_calendar.py)."""
        user = self.env.user
        if not user._is_internal():
            raise AccessError(_('Calendar is available to signed-in employees.'))
        first, last = self._month_bounds(month)
        Leave = self.env['hr.leave']
        su = self._cal_su()
        leaves, truncated = [], False
        if Leave.has_access('read'):
            # the REAL user's query: their record rules decide who is seen
            leaves, truncated = su._cal_leaves([
                ('state', '=', 'validate'),
                ('company_id', 'in', self.env.companies.ids),
                ('request_date_from', '<=', last),
                ('request_date_to', '>=', first),
            ], _MONTH_CAP, Leave=Leave)
        officer = user.has_group('hr_holidays.group_hr_holidays_user')
        # the kind is named for the person themselves and their leave manager
        close = set()
        if not officer and leaves:
            close = set(su.env['hr.employee'].search([
                ('id', 'in', list({r['emp'] for r in leaves})),
                '|', ('user_id', '=', user.id), ('leave_manager_id', '=', user.id)]).ids)

        def show_kind(row):
            return bool(officer or row['emp'] in close)
        own = su.env['hr.employee'].search(
            [('user_id', '=', user.id), ('company_id', 'in', self.env.companies.ids)], limit=1)
        out = su._cal_month(first, last, leaves, own.ids, truncated, show_kind=show_kind)
        out['multi_country'] = False
        out['can_open'] = 'pb.shared.calendar' in self.env
        return out
