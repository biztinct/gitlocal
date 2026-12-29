# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""PORTAL3 P2 — the employee's Leave calendar (`/my/leave-calendar`).

Who is away among the people with the SAME country of work (and the same
company) as the signed-in employee.

PRIVACY (owner decision, health-related; a leak here is a blocker): a
colleague sees NAME AND DATES ONLY, and only for APPROVED leave
(``hr.leave.state == 'validate'``). The kind of leave, its colour, reason,
note, documents and every request that is waiting, refused or cancelled never
leave this file: the leave query below does not even SELECT the kind. One
neutral look for everybody. Do not add a column to that query without
re-reading this paragraph.

THE GATE IS THE ROUTE. ``page`` takes the employee the controller resolved
from the SESSION (never an id from the request) and re-checks that the
employee belongs to the signed-in user. Everything is read under sudo after
that, and only the few fields the page draws are returned.

ONE RULE FOR DAYS: a request is drawn on a day only when that day is a working
day on the person's OWN working hours and no holiday sits on it there — the
helpers of ``timeoff_calendar.py`` (``_cal_*``), reused as they are. The HR
and manager calendars and their officer gates are not touched.

FAST AT 5,000 PEOPLE: one read for the people, one for the requests, one for
the working hours, a handful for the holidays. Nothing is read per person.
"""

import logging
import re
from datetime import date, datetime, timedelta

import pytz
from werkzeug.urls import url_encode

from odoo import api, fields, models
from odoo.tools.misc import format_date
from odoo.tools.translate import LazyTranslate

_logger = logging.getLogger(__name__)
_lt = LazyTranslate(__name__)

LEAVE_CALENDAR_TILE = '/my/leave-calendar'

try:
    from odoo.addons.pb_me_portal.models import pb_me_home
    # Under "Time", right after Business trips (+7; +8 is the hidden Leave
    # door; +9 is Work from home, built by another worker).
    pb_me_home.TILES.setdefault(LEAVE_CALENDAR_TILE, {
        'group': 'time',
        'icon': 'calendar',
        'tone': 'teal',
        'seq': pb_me_home.GROUPS.index('time') * 100 + 10,
        'title': _lt('Leave calendar'),
        'text': _lt('See who is away'),
    })
except Exception:                           # noqa: BLE001 — a tile is not fatal
    _logger.warning('pb_timeoff: the leave calendar tile could not be placed',
                    exc_info=True)

#: How far from this month the page may go.
MONTHS_BACK = 12
MONTHS_AHEAD = 12
#: People named inside one day of the big grid, then "+N more".
GRID_SHOWN = 3
#: People named under one day of the phone list, then "+N more".
LIST_SHOWN = 5
#: People named in the opened day. More than this: use the search.
DAY_CAP = 300
#: People named in the "Away today" strip, then "+N more".
TODAY_SHOWN = 12
#: How far ahead "back on <date>" looks.
LOOKAHEAD_DAYS = 60
#: A safety cap on the requests read for one month.
LEAVE_CAP = 50000

_MONTH_RE = re.compile(r'^(\d{4})-(0[1-9]|1[0-2])$')


def _add_months(first, n):
    idx = first.year * 12 + (first.month - 1) + n
    return date(idx // 12, idx % 12 + 1, 1)


def _initials(name):
    parts = [p for p in (name or '').split() if p]
    if not parts:
        return '?'
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


class PbLeaveCalendarMine(models.AbstractModel):
    _name = 'pb.leave.calendar.mine'
    _description = 'Employee portal: who is away in my country'

    # ================================================================ today
    @api.model
    def _lcm_today(self, emp):
        """Today on the EMPLOYEE's own clock (a person in Sydney reads the
        Sydney date while the server is on UTC)."""
        tz = pytz.timezone(emp.tz or 'UTC') if emp.tz in pytz.all_timezones_set \
            else pytz.utc
        return pytz.utc.localize(datetime.utcnow()).astimezone(tz).date()

    @api.model
    def _lcm_month(self, raw, today):
        """The first day of the month asked for: ``YYYY-MM`` within 12 months
        of this one; anything else falls back to this month."""
        this = today.replace(day=1)
        m = _MONTH_RE.match((raw or '').strip())
        if not m:
            return this
        first = date(int(m.group(1)), int(m.group(2)), 1)
        if first < _add_months(this, -MONTHS_BACK) or first > _add_months(this, MONTHS_AHEAD):
            return this
        return first

    @api.model
    def _lcm_country(self, emp):
        """``(code, name)`` of the employee's country of work, or ``('', '')``.
        The field lives in the payroll base module, which this module does not
        depend on, so it is read softly: no module, no value, "not set"."""
        if 'payroll_country' not in emp._fields:
            return '', ''
        code = (emp.payroll_country or '').strip()
        if not code:
            return '', ''
        country = self.env['res.country'].sudo().search([('code', '=', code.upper())], limit=1)
        return code, country.name or code

    # ============================================================= the reads
    @api.model
    def _lcm_people(self, emp, code):
        """The active people of the employee's company with this country of
        work, by name: ``{id: name}`` (insertion order = name order)."""
        rows = self.env['hr.employee'].sudo().search_fetch(
            [('active', '=', True), ('company_id', '=', emp.company_id.id),
             ('payroll_country', '=', code)],
            ['name'], order='name, id')
        return {r.id: r.name or '' for r in rows}

    @api.model
    def _lcm_requests(self, people_ids, first, last):
        """The APPROVED requests of these people touching ``first..last``, as
        ``[(id, employee id, from, to, part)]`` where ``part`` is '' (whole
        days), 'half' or 'hours' (one day, less than a whole day).

        THE ONLY LEAVE QUERY OF THE PAGE. It selects dates, the length in days
        and two yes/no marks and nothing else: not the kind, not the reason,
        not the note."""
        if not people_ids:
            return []
        Leave = self.env['hr.leave'].sudo()
        Leave.flush_model(['employee_id', 'state', 'request_date_from', 'request_date_to',
                           'date_from', 'date_to', 'request_unit_half', 'request_unit_hours', 'number_of_days'])
        query = Leave._search([
            ('state', '=', 'validate'),
            ('employee_id', 'in', list(people_ids)),
            ('request_date_from', '<=', last),
            ('request_date_to', '>=', first),
        ], order='request_date_from, id', limit=LEAVE_CAP)
        self.env.cr.execute(query.select(
            '"hr_leave"."id"', '"hr_leave"."employee_id"',
            '"hr_leave"."request_date_from"', '"hr_leave"."request_date_to"',
            '"hr_leave"."date_from"', '"hr_leave"."date_to"',
            '"hr_leave"."request_unit_half"', '"hr_leave"."request_unit_hours"',
            '"hr_leave"."number_of_days"'))
        out = []
        for lid, eid, rdf, rdt, dfrom, dto, half, hours, days in self.env.cr.fetchall():
            df = rdf or (dfrom.date() if dfrom else None)
            dt = rdt or (dto.date() if dto else df)
            if not (df and dt):
                continue
            part = ''
            if df == dt and days is not None and 0 < days < 1:
                part = 'hours' if hours else 'half'
            out.append((lid, eid, df, dt, part))
        return out

    @api.model
    def _lcm_load(self, people_ids, first, last, extra_ids=()):
        """Who is away on each day of ``first..last``.

        Returns ``{'by_day': {date: {employee id: entry}}, 'away': {employee
        id: set of days}, 'places': {employee id: (calendar, company)},
        'working': {calendar: set}, 'holidays': {pair: {date: [..]}}}``;
        an entry is ``{'df', 'dt', 'part'}`` (``part`` is '' for a whole day,
        'half' or 'hours')."""
        T = self.env['pb.timeoff'].sudo().with_context(prefetch_fields=False)
        rows = self._lcm_requests(people_ids, first, last)
        emp_ids = sorted({r[1] for r in rows} | set(extra_ids))
        places = T._cal_emp_calendars(emp_ids)
        working = T._cal_working({c for c, _co in places.values()}, first, last)
        holidays = T._cal_holidays(set(places.values()), first, last)
        by_day, away = {}, {}
        for _lid, eid, df, dt, part in rows:
            place = places.get(eid)
            if not place:
                continue
            for d in T._cal_shown_days({'df': df, 'dt': dt}, place, working, holidays, first, last):
                day = by_day.setdefault(d, {})
                if eid in day:
                    # two part-day requests on one day (morning and afternoon)
                    day[eid]['part'] = ''
                    day[eid]['df'] = min(day[eid]['df'], df)
                    day[eid]['dt'] = max(day[eid]['dt'], dt)
                else:
                    day[eid] = {'df': df, 'dt': dt, 'part': part}
                away.setdefault(eid, set()).add(d)
        return {'by_day': by_day, 'away': away, 'places': places,
                'working': working, 'holidays': holidays}

    # ========================================================== little pieces
    @api.model
    def _lcm_person(self, eid, names, me_id, entry, home, photo_ok, T, memo):
        _ = self.env._
        name = names.get(eid, '')
        part = entry['part']
        return {
            'part_label': (_('Half day') if part == 'half'
                           else _('Part of a day') if part == 'hours' else ''),
            'id': eid,
            'name': name,
            'initials': _initials(name),
            'photo': home._photo_url(self.env['hr.employee'].sudo().browse(eid), 'avatar_128')
            if photo_ok else '',
            'you': eid == me_id,
            'range': T._cal_range(entry['df'], entry['dt'], memo),
            'part': part,
        }

    @api.model
    def _lcm_back_on(self, eid, today, data):
        """The first day after today's time off on which the person works:
        working day on their own hours, no holiday, not away."""
        place = data['places'].get(eid)
        away = data['away'].get(eid, set())
        if not place:
            return None
        working = data['working'].get(place[0], set())
        hol = data['holidays'].get(place, {})
        d = today
        for _i in range(LOOKAHEAD_DAYS):
            if d not in away and d in working and not hol.get(d):
                return d if d != today else None
            d += timedelta(days=1)
        return None

    @api.model
    def _lcm_url(self, month, day='', q='', anchor=''):
        params = [('month', month)]
        if day:
            params.append(('day', day))
        if q:
            params.append(('q', q))
        return '/my/leave-calendar?%s%s' % (url_encode(params), anchor)

    @api.model
    def _lcm_today_note(self, emp, today, data, holiday_place):
        """The true sentence when nobody is away today: a day off for the
        viewer (weekend, holiday) is not "everyone is in"."""
        _ = self.env._
        place = data['places'].get(emp.id)
        if place:
            hol = data['holidays'].get(place, {}).get(today) if place == holiday_place else None
            if hol:
                return _('Today is a holiday: %(name)s.', name=hol[0]['name'])
            working = data['working'].get(place[0], set())
            if len(working) >= LOOKAHEAD_DAYS + 1:        # no fixed hours: Mon-Fri
                off = today.weekday() >= 5
            else:
                off = today not in working
            if off:
                return _('Today is not a working day.')
        return _('Everyone is in today')

    # =============================================================== the page
    @api.model
    def page(self, employee, month=None, day=None, q=None):
        """Everything the page draws, as plain facts. ``None`` when there is
        no employee or the employee is not the signed-in user's own."""
        if not isinstance(employee, models.BaseModel) or employee._name != 'hr.employee':
            return None
        emp = employee.sudo()[:1]
        if not emp or emp.user_id.id != self.env.uid:
            return None
        _ = self.env._
        today = self._lcm_today(emp)
        first = self._lcm_month(month, today)
        last = _add_months(first, 1) - timedelta(days=1)
        this = today.replace(day=1)
        out = {
            'today': today.isoformat(),
            'month': first.strftime('%Y-%m'),
            'month_label': _('%(month_name)s %(year)s',
                             month_name=format_date(self.env, first, date_format='LLLL'),
                             month_num=first.month, year=first.year),
            'prev': (_add_months(first, -1).strftime('%Y-%m')
                     if first > _add_months(this, -MONTHS_BACK) else ''),
            'next': (_add_months(first, 1).strftime('%Y-%m')
                     if first < _add_months(this, MONTHS_AHEAD) else ''),
            'is_this_month': first == this,
            'q': (q or '').strip()[:60],
            'country_code': '', 'country_name': '', 'no_country': False,
        }
        code, cname = self._lcm_country(emp)
        out['country_code'], out['country_name'] = code, cname
        out['month_url'] = self._lcm_url(out['month'], '', out['q'])
        out['prev_url'] = self._lcm_url(out['prev'], '', out['q']) if out['prev'] else ''
        out['next_url'] = self._lcm_url(out['next'], '', out['q']) if out['next'] else ''
        out['today_url'] = self._lcm_url(this.strftime('%Y-%m'), today.isoformat(), out['q'],
                                         '#pblc-day')
        out['clear_url'] = self._lcm_url(out['month'])
        if not code:
            out['no_country'] = True
            return out
        out['sub'] = _('People who work in %(country)s. You see names and dates of approved time off only.',
                       country=cname)
        T = self.env['pb.timeoff'].sudo().with_context(prefetch_fields=False)
        home = self.env['pb.me.home']
        names = self._lcm_people(emp, code)
        out['people_count'] = len(names)
        # The one photo rule (`_pbme_photo_allowed`): the viewer may see an
        # ACTIVE colleague of their own company. Everybody here is exactly
        # that by construction, so the rule is asked once, for the viewer.
        photo_ok = bool(home._pbme_photo_allowed(emp))
        order = {eid: i for i, eid in enumerate(names)}          # name order
        needle = out['q'].casefold()
        memo = {}

        def keep(eid):
            return not needle or needle in (names.get(eid) or '').casefold()

        def people_of(entries, cap=None):
            ids = sorted((e for e in entries if e in order and keep(e)), key=order.get)
            total = len(ids)
            if cap is not None:
                ids = ids[:cap]
            return [self._lcm_person(e, names, emp.id, entries[e], home, photo_ok, T, memo)
                    for e in ids], total

        # ---- the month
        month_data = self._lcm_load(list(names), first, last, extra_ids=[emp.id])
        by_day = month_data['by_day']
        my_place = month_data['places'].get(emp.id)
        my_work = month_data['working'].get(my_place[0], set()) if my_place else set()
        every_day = len(my_work) >= (last - first).days + 1
        # Leave calculations use the team's calendars. Only a verified match
        # may supply holiday names for the viewer's month, day and today note.
        holidays = self.env['pb.holidays']
        match = holidays._safe(holidays._own_calendar)
        holiday_place = None
        if match:
            company, calendar = match
            if company and calendar:
                holiday_place = (calendar.id, company.id)
        my_hol = (month_data['holidays'].get(my_place, {})
                  if my_place and my_place == holiday_place else {})

        # ---- today and the days after (for "Away today")
        ahead_last = today + timedelta(days=LOOKAHEAD_DAYS)
        ahead = self._lcm_load(list(names), today, ahead_last, extra_ids=[emp.id])
        today_entries = ahead['by_day'].get(today, {})
        strip, strip_total = people_of(today_entries, TODAY_SHOWN)
        for p in strip:
            back = self._lcm_back_on(p['id'], today, ahead)
            # a half day or part of a day today: the person is back today
            p['back_label'] = (_('Back on %(date)s',
                                 date=format_date(self.env, back, date_format='EEE d MMM'))
                               if back and not p['part'] else '')
        out['away_today'] = strip
        out['today_note'] = self._lcm_today_note(emp, today, ahead, holiday_place)
        out['away_today_total'] = strip_total
        more = max(strip_total - len(strip), 0)
        out['away_today_more'] = _('+%(n)s more', n=more) if more else ''

        # ---- the grid
        sel = None
        try:
            sel = date.fromisoformat(day) if day else None
        except (TypeError, ValueError):
            sel = None
        if sel is None or not (first <= sel <= last):
            if first <= today <= last:
                sel = today
            else:
                # the first day somebody is away, else the 1st: the opened
                # day's list always exists (the skip link goes to it)
                sel = min(by_day) if by_day else first
        out['selected'] = sel.isoformat() if sel else ''

        def day_cell(d):
            entries = by_day.get(d, {})
            shown, total = people_of(entries, GRID_SHOWN)
            hol = my_hol.get(d) or []
            off = (d.weekday() >= 5) if every_day else (d not in my_work)
            return {
                'date': d.isoformat(), 'num': d.day, 'in_month': first <= d <= last,
                'today': d == today, 'selected': d == sel,
                'weekend': off and not hol, 'holiday': hol[0]['name'] if hol else '',
                'total': total, 'shown': shown,
                'more': _('+%(n)s more', n=total - len(shown)) if total > len(shown) else '',
                'url': self._lcm_url(out['month'], d.isoformat(), out['q'], '#pblc-day'),
                'weekday_label': format_date(self.env, d, date_format='EEEE d MMMM'),
            }

        grid_start = first - timedelta(days=first.weekday())
        grid_end = last + timedelta(days=6 - last.weekday())
        weeks, d = [], grid_start
        while d <= grid_end:
            week = []
            for _i in range(7):
                week.append(day_cell(d) if first <= d <= last else {
                    'date': d.isoformat(), 'num': d.day, 'in_month': False})
                d += timedelta(days=1)
            weeks.append(week)
        out['weeks'] = weeks
        vietnamese = (self.env.lang or '').startswith('vi')
        out['weekdays'] = (
            ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'] if vietnamese
            else [format_date(self.env, grid_start + timedelta(days=i), date_format='EEE')
                  for i in range(7)])
        out['short_weekdays'] = [wd if vietnamese else wd[:1] for wd in out['weekdays']]

        # ---- the phone list: day by day, only days with somebody away
        days = []
        d = first
        while d <= last:
            entries = by_day.get(d, {})
            plist, total = people_of(entries, LIST_SHOWN)
            hol = my_hol.get(d) or []
            if total or hol:
                days.append({
                    'date': d.isoformat(),
                    'label': format_date(self.env, d, date_format='EEE d MMM'),
                    'today': d == today, 'holiday': hol[0]['name'] if hol else '',
                    'total': total, 'shown': plist,
                    'more': _('+%(n)s more', n=total - len(plist)) if total > len(plist) else '',
                    'url': self._lcm_url(out['month'], d.isoformat(), out['q'], '#pblc-day'),
                })
            d += timedelta(days=1)
        out['days'] = days

        # ---- the opened day: everybody away that day
        out['day'] = None
        if sel:
            plist, total = people_of(by_day.get(sel, {}), DAY_CAP)
            hol = my_hol.get(sel) or []
            out['day'] = {
                'date': sel.isoformat(),
                'label': format_date(self.env, sel, date_format='EEEE d MMMM'),
                'holiday': hol[0]['name'] if hol else '',
                'people': plist, 'total': total,
                'count_label': _('%(n)s away', n=total),
                'capped': total > len(plist),
            }
        out['has_any'] = bool(by_day)
        out['visible_any'] = any(c.get('total') for w in weeks for c in w)
        return out
