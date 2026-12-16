# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""`pb.remote.rules` — every remote-work rule, in ONE place.

The page's live summary, the send and every approval step call `evaluate`
with the same answers, so the preview can never promise what the server then
refuses (rule 5: the page is only a help; the server decides).

THE RULES (owner decisions, all numbers from the rules record):
  * the place is mandatory: in the home country outside the home city, or
    abroad (only when the rules allow it);
  * working days are the person's OWN working hours, without weekends and
    public holidays (pb_timeoff's calendar helpers — the days leave counts);
  * at most `days_per_request` working days in one request;
  * at most `days_per_year` working days a calendar year: a request across
    New Year uses each year's days for its own days;
  * at most `requests_per_year` requests a year, counted in the year a request
    starts;
  * waiting and approved requests hold days; refused, withdrawn, cancelled
    and sent-back ones give them back;
  * no overlap with another live request, no request without a working day,
    no start before today in the person's own time zone;
  * abroad: the largest time difference from the home time zone over EVERY
    day of the request (so a change of clocks inside it counts) must not be
    more than the limit — exactly the limit is allowed. A country whose zones
    have different times must be given its zone.
"""

import re
import unicodedata
from collections import OrderedDict
from datetime import date, datetime, time, timedelta

import pytz

from odoo import api, fields, models

#: The states that hold days and count as a request.
HOLD_STATES = ('submitted', 'approved')
#: Problems that mean "not allowed" (the page offers annual leave instead).
BLOCK_KINDS = ('limit', 'not_eligible')

# Generic first words of a city name, compared after folding: "TP." /
# "Thành phố" (Vietnamese), "City of" / "City", "Kota" (Indonesian). Only
# whole first words are dropped, so a name merely STARTING with these
# letters is kept. No single city is named here.
CITY_LEAD_WORDS = (('thanh', 'pho'), ('city', 'of'), ('tp',), ('city',), ('kota',))
_CITY_SPLIT = re.compile(r"[^0-9a-z]+")


def city_key(text):
    """A city name folded for comparing: no accents (đ/Đ → d), no case, no
    dots, spaces, dashes or other marks, and no generic first word."""
    text = (text or '').replace('đ', 'd').replace('Đ', 'D')
    text = unicodedata.normalize('NFKD', text)
    text = ''.join(ch for ch in text if not unicodedata.combining(ch)).casefold()
    words = [w for w in _CITY_SPLIT.split(text) if w]
    for lead in CITY_LEAD_WORDS:
        if len(words) > len(lead) and tuple(words[:len(lead)]) == lead:
            words = words[len(lead):]
            break
    return ''.join(words)
#: The longest stretch of calendar days one request may cover. A request has
#: at most a few weeks of working days; this keeps a typo from reading a year.
MAX_SPAN_DAYS = 92
#: Lengths the page accepts (the inputs carry the same `maxlength`).
CITY_MAX = 80
PHONE_MAX = 40
TEXT_MAX = 500
OTHER_MAX = 200
#: Float noise when comparing hours.
EPS = 1e-6
#: UTC hours sampled on every day when measuring a time difference: a change
#: of clocks is seen on the day it happens.
_SAMPLE_HOURS = (0, 6, 12, 18)


def _to_date(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return fields.Date.to_date(str(value).strip())
    except (TypeError, ValueError):
        return None


def _days(first, last):
    return [first + timedelta(days=i) for i in range((last - first).days + 1)]


class PbRemoteRules(models.AbstractModel):
    _name = 'pb.remote.rules'
    _description = 'Remote work rules (the checks)'

    # ============================================================ time zones
    @api.model
    def _rw_instants(self, first, last):
        """UTC instants sampled over the days ``first``..``last``."""
        out = []
        for day in _days(first, last):
            for hour in _SAMPLE_HOURS:
                out.append(pytz.utc.localize(datetime.combine(day, time(hour))))
        return out

    @api.model
    def _rw_offset(self, tzname, instant):
        return instant.astimezone(pytz.timezone(tzname)).utcoffset().total_seconds() / 3600.0

    @api.model
    def time_difference(self, home_tz, place_tz, first, last):
        """The LARGEST difference in hours between two zones over the days
        ``first``..``last`` (both included)."""
        if not (home_tz and place_tz and first and last):
            return None
        return max(abs(self._rw_offset(place_tz, t) - self._rw_offset(home_tz, t))
                   for t in self._rw_instants(first, last))

    @api.model
    def zone_choices(self, country, first=None, last=None):
        """``[]`` when the country's zones all keep the same time over the
        period (nothing to ask), else the zones to choose from."""
        code = (country.code or '').upper() if country else ''
        zones = list(pytz.country_timezones.get(code, []) if code else [])
        if len(zones) < 2:
            return []
        if not (first and last and last >= first):
            first = fields.Date.context_today(self)
            last = first + timedelta(days=364)
        step = max(1, (last - first).days // 60)
        instants = [pytz.utc.localize(datetime.combine(first + timedelta(days=i), time(12)))
                    for i in range(0, (last - first).days + 1, step)]
        shapes = {tuple(round(self._rw_offset(z, t), 2) for t in instants) for z in zones}
        return zones if len(shapes) > 1 else []

    @api.model
    def hours_label(self, hours):
        """"5 hours", "5 hours 30 minutes", "45 minutes", "No time difference"."""
        _ = self.env._
        if hours is None:
            return ''
        minutes = int(round(float(hours) * 60))
        h, m = divmod(minutes, 60)
        if not minutes:
            return _("No time difference")
        if h and m:
            return _("%(h)s h %(m)s min", h=h, m=m)
        if h:
            return _("1 hour") if h == 1 else _("%s hours", h)
        return _("%s minutes", m)

    # ========================================================== working days
    @api.model
    def working_days(self, employee, first, last):
        """The person's working days from ``first`` to ``last``: days with
        working time on their own working hours, without weekends and public
        holidays. No working hours (or flexible hours): Monday to Friday."""
        if not (employee and first and last) or last < first:
            return []
        T = self.env['pb.timeoff'].sudo()
        employee = employee.sudo()
        cal_id, company_id = T._cal_emp_calendars([employee.id]).get(
            employee.id, (0, employee.company_id.id))
        working = set(T._cal_working([cal_id], first, last).get(cal_id, set()))
        calendar = self.env['resource.calendar'].sudo().browse(cal_id).exists() if cal_id else None
        if not calendar or calendar.flexible_hours:
            working = {d for d in working if d.weekday() < 5}
        holidays = T._cal_holidays({(cal_id, company_id)}, first, last).get(
            (cal_id, company_id), {})
        return sorted(d for d in working if first <= d <= last and not holidays.get(d))

    @api.model
    def is_home_city(self, policy, city):
        """Is ``city`` the rules' home city, by its name or one of its
        other names (folded, see ``city_key``)?"""
        key = city_key(city)
        if not key or not policy:
            return False
        names = [policy.home_city or ''] + (policy.home_city_aliases or '').split(',')
        return key in {city_key(n) for n in names if city_key(n)}

    @api.model
    def split_by_year(self, days):
        out = OrderedDict()
        for day in days:
            out[str(day.year)] = out.get(str(day.year), 0) + 1
        return dict(out)

    # ============================================================ the quota
    @api.model
    def _rw_live(self, employee, exclude_ids=()):
        return self.env['pb.remote.work'].sudo().search([
            ('employee_id', '=', employee.id), ('state', 'in', HOLD_STATES),
            ('id', 'not in', list(exclude_ids or ()))], order='date_from, id')

    @api.model
    def held(self, employee, year, exclude_ids=()):
        """``(working days, requests)`` held in ``year`` by waiting and
        approved requests."""
        days = reqs = 0
        for rec in self._rw_live(employee, exclude_ids):
            days += int((rec.day_split or {}).get(str(year), 0) or 0)
            if rec.date_from and rec.date_from.year == year:
                reqs += 1
        return days, reqs

    @api.model
    def person_today(self, employee, policy):
        tzname = employee.sudo().tz or (policy.home_tz if policy else None) or 'UTC'
        try:
            zone = pytz.timezone(tzname)
        except pytz.UnknownTimeZoneError:
            zone = pytz.utc
        return datetime.now(zone).date()

    # ============================================================== equipment
    @api.model
    def own_equipment(self, employee):
        """The person's own open equipment hand-overs (sudo), or empty."""
        Assignment = self.env.get('pb.asset.assignment')
        if Assignment is None or not employee:
            return []
        return Assignment.sudo().search([('employee_id', '=', employee.id),
                                         ('state', '=', 'open')], order='id')

    @api.model
    def equipment_label(self, assignment):
        asset = assignment.asset_id
        code = asset.code if 'code' in asset._fields else ''
        return ('%s (%s)' % (asset.name, code)) if code and asset.name else (asset.name or code or '')

    # ================================================================ route
    @api.model
    def route(self, employee, policy):
        """Who approves, as facts and names (the engine's route reads the
        facts; the page shows the names).

        * CEO route: a member of the leadership team, a person whose manager
          is the CEO, the country head and the CEO themselves (nobody
          approves their own request, so the country head falls to the CEO).
        * Otherwise: the manager, then the country head; one approval when
          the manager IS the country head.
        * HR is told about every request and never approves.
        """
        _ = self.env._
        emp = employee.sudo()
        pol = policy.sudo()
        head, ceo = pol.country_head_id, pol.ceo_id
        me_user = emp.user_id
        ceo_route = bool(
            emp in pol.leadership_ids
            or (ceo and emp.parent_id == ceo)
            or (head and emp == head)
            or (ceo and emp == ceo))
        manager_is_head = bool(not ceo_route and head and emp.parent_id == head)
        needs_manager = not ceo_route and not manager_is_head
        steps = []
        if needs_manager:
            steps.append({'key': 'mgr', 'role': _('Your manager'),
                          'name': emp.parent_id.name or ''})
        if not ceo_route:
            steps.append({'key': 'head', 'role': _('Country head'),
                          'name': head.name or ''})
        else:
            ceo_users = self.ceo_users(emp, pol)
            steps.append({'key': 'ceo', 'role': _('CEO'),
                          'name': ceo_users[:1].name if ceo_users else ''})
        return {
            'ceo_route': ceo_route,
            'manager_is_head': manager_is_head,
            'needs_manager': needs_manager,
            'steps': steps,
            'self_user': me_user,
        }

    @api.model
    def live_user(self, employee):
        """The login that can act for ``employee``: none when the employee
        is archived or the login is switched off (they count as no login)."""
        emp = employee.sudo()[:1]
        user = emp.user_id
        if not emp or not emp.active or not user or not user.active:
            return self.env['res.users']
        return user

    @api.model
    def head_users(self, employee, policy):
        user = self.live_user(policy.sudo().country_head_id)
        return user - employee.sudo().user_id if user else self.env['res.users']

    @api.model
    def ceo_users(self, employee, policy):
        """The CEO's login wins over the stand-in; a CEO with no working
        login (none, switched off, or archived) falls to the stand-in. Nobody
        approves their own request (a CEO asking, or a stand-in asking while
        standing in)."""
        pol = policy.sudo()
        me = employee.sudo().user_id
        ceo_user = self.live_user(pol.ceo_id)
        if ceo_user:
            return ceo_user - me if me else ceo_user
        standin = pol.ceo_standin_user_id
        if standin and standin.active and (not me or standin != me):
            return standin
        return self.env['res.users']

    @api.model
    def hr_users(self, employee, policy):
        me = employee.sudo().user_id
        return policy.sudo().hr_user_ids.filtered(lambda u: u.active and u != me)

    # ============================================================= evaluate
    @api.model
    def evaluate(self, employee, policy, vals, exclude_ids=(), today=None, at_approval=False):
        """Check one request's answers against the rules.

        ``vals``: place_kind, country_id, city, tz, date_from, date_to,
        purpose, contact_phone, contact_address, asset_ids, other_item,
        cost_ack. Nothing else is read (the employee and the rules are the
        caller's, never the request's). Returns a dict the page draws and the
        send stores; ``ok`` is False with ``problems`` in plain words.

        ``at_approval``: the check an approver's decision runs again. A
        request sent in time stays approvable after its first day has passed
        while it waited, so ONLY the "first day in the past" rule is skipped;
        every other rule still runs (and the send and resend keep it).
        """
        _ = self.env._
        emp = employee.sudo()
        pol = policy.sudo()
        problems = []

        def no(kind, code, text):
            problems.append({'kind': kind, 'code': code, 'text': text})

        out = {
            'policy': pol, 'abroad': False, 'country': self.env['res.country'],
            'city': '', 'tz': '', 'tz_choices': [], 'time_diff': None,
            'time_diff_label': '', 'days': [], 'working_days': 0, 'split': {},
            'left': [], 'requests_left': None, 'assets': [], 'other_item': '',
            'date_from': None, 'date_to': None,
        }
        if not pol:
            no('not_eligible', 'no_rules', _("Remote work rules do not cover you."))
            return self._rw_done(out, problems)
        home_country = pol.country_id
        kind = vals.get('place_kind') or ''
        Country = self.env['res.country'].sudo()

        # ------------------------------------------------------- the place
        if kind == 'abroad':
            out['abroad'] = True
            try:
                country = Country.browse(int(vals.get('country_id') or 0)).exists()
            except (TypeError, ValueError):
                country = Country.browse()
            if not pol.allow_abroad:
                no('not_eligible', 'abroad_off', _(
                    "Working outside %s is not allowed under your company's rules.",
                    home_country.name))
            elif not country:
                no('input', 'country', _("Choose the country you will work from."))
            elif country == home_country:
                no('input', 'country_home', _(
                    "That is your home country. Choose “In %s” instead.", home_country.name))
            out['country'] = country
        elif kind == 'country':
            out['country'] = home_country
        else:
            no('input', 'place', _("Choose where you will work."))
        city = (vals.get('city') or '').strip()[:CITY_MAX]
        out['city'] = city
        if kind in ('country', 'abroad') and not city:
            no('input', 'city', _("Write the city you will work from."))
        elif kind == 'country' and self.is_home_city(pol, city):
            no('note', 'home_city', _(
                "Working from home in %s is normal. You do not need to ask.", pol.home_city))

        # ------------------------------------------------------- the dates
        d1, d2 = _to_date(vals.get('date_from')), _to_date(vals.get('date_to'))
        out['date_from'], out['date_to'] = d1, d2
        dates_ok = False
        if not (d1 and d2):
            no('input', 'dates', _("Choose the first and the last day."))
        elif d2 < d1:
            no('input', 'dates_order', _("The last day cannot be before the first day."))
        elif not at_approval and d1 < (today or self.person_today(emp, pol)):
            no('input', 'past', _("The first day cannot be in the past."))
        elif (d2 - d1).days + 1 > MAX_SPAN_DAYS:
            no('limit', 'per_request', _(
                "One request can have at most %s working days. Choose a shorter period.",
                pol.days_per_request))
        else:
            dates_ok = True

        if dates_ok:
            days = self.working_days(emp, d1, d2)
            split = self.split_by_year(days)
            out.update(days=days, working_days=len(days), split=split)
            if not days:
                no('input', 'no_working_days', _(
                    "These dates have no working days. Choose other dates."))
            elif len(days) > pol.days_per_request:
                no('limit', 'per_request', _(
                    "This request has %(n)s working days. One request can have at most %(max)s.",
                    n=len(days), max=pol.days_per_request))
            years = sorted({int(y) for y in split} | {d1.year})
            for year in years:
                used, reqs = self.held(emp, year, exclude_ids)
                need = int(split.get(str(year), 0))
                left = max(0, pol.days_per_year - used)
                out['left'].append({'year': year, 'used': used, 'need': need,
                                    'left_after': left - need, 'limit': pol.days_per_year})
                if need and used + need > pol.days_per_year:
                    no('limit', 'per_year', _(
                        "You have %(left)s working days left in %(year)s. This request needs %(n)s.",
                        left=left, year=year, n=need))
                if year == d1.year:
                    out['requests_left'] = pol.requests_per_year - reqs - 1
                    if reqs >= pol.requests_per_year:
                        no('limit', 'requests', _(
                            "You have already used your %(max)s requests for %(year)s.",
                            max=pol.requests_per_year, year=year))
            overlap = self._rw_live(emp, exclude_ids).filtered(
                lambda r: r.date_from <= d2 and r.date_to >= d1)
            if overlap:
                no('input', 'overlap', _("You already have a request for some of these days."))

        # ------------------------------------------- abroad: time and contact
        country = out['country']
        if out['abroad'] and country and country != home_country and pol.allow_abroad:
            first, last = (d1, d2) if dates_ok else (None, None)
            choices = self.zone_choices(country, first, last)
            out['tz_choices'] = choices
            zones = list(pytz.country_timezones.get((country.code or '').upper(), []))
            tzname = (vals.get('tz') or '').strip()
            if choices:
                if tzname not in choices:
                    tzname = ''
                    no('input', 'tz', _("Choose the time zone of the place you will work from."))
            elif zones:
                tzname = zones[0]
            else:
                no('input', 'tz_unknown', _(
                    "The time in %s is not known here. Ask HR before you send this.", country.name))
            out['tz'] = tzname
            if tzname and dates_ok:
                diff = self.time_difference(pol.home_tz, tzname, d1, d2)
                out['time_diff'] = diff
                out['time_diff_label'] = self.hours_label(diff)
                if diff is not None and diff > pol.max_time_difference + EPS:
                    no('not_eligible', 'time_diff', _(
                        "%(place)s is %(diff)s away from %(city)s. The most allowed is %(max)s.",
                        place=city or country.name, diff=self.hours_label(diff),
                        city=pol.home_city, max=self.hours_label(pol.max_time_difference)))
            if not (vals.get('contact_phone') or '').strip():
                no('input', 'phone', _("Write a phone number where you can be reached."))
            if not (vals.get('contact_address') or '').strip():
                no('input', 'address', _("Write the address where you will stay."))
            if pol.equipment_rule:
                mine = self.own_equipment(emp)
                asked = set()
                for raw in vals.get('asset_ids') or []:
                    try:
                        asked.add(int(raw))
                    except (TypeError, ValueError):
                        asked.add(-1)
                own_ids = set(mine.ids) if mine else set()
                if asked - own_ids:
                    no('input', 'equipment', _("Choose only equipment that is yours."))
                out['assets'] = [a for a in (mine or []) if a.id in asked]
                out['other_item'] = (vals.get('other_item') or '').strip()[:OTHER_MAX]

        # ------------------------------------------------------- the rest
        if not (vals.get('purpose') or '').strip():
            no('input', 'purpose', _("Say in a few words why you need this."))
        if not vals.get('cost_ack'):
            no('input', 'cost_ack', _("Tick to confirm that you pay your own costs."))
        return self._rw_done(out, problems)

    @api.model
    def _rw_done(self, out, problems):
        blocks = [p for p in problems if p['kind'] in BLOCK_KINDS]
        notes = [p for p in problems if p['kind'] == 'note']
        first = (blocks or notes or problems or [None])[0]
        out.update(problems=problems, ok=not problems,
                   blocked=bool(blocks), offer_leave=bool(blocks),
                   reason=first['text'] if first else '')
        return out
