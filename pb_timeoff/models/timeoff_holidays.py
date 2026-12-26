# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P4 — TIME OFF › Holiday calendar, the Overview's "Next holidays"
card and the "Working-hours calendars" list.

Reads behind ``_require_officer`` (the real user), then sudo inside
``env.companies`` — the page's doctrine. A country's holidays are the rows on
that country's working-hours calendars in these companies (design B, FACTS
F32), the same holiday on several calendars shown once (name + days). The
one write here is a calendar's country (Time Off administrators); it moves
no holiday (the rows' country follows through the ORM's flush, never through
``write()`` on a row — ledger G3).
"""

from datetime import date, timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import format_date

from .timeoff_tabs import _NO_COUNTRY

#: The "Next holidays" card on Overview.
_NEXT_N = 5
#: Country of Work codes when the payroll's own list is not installed.
_FALLBACK_CODES = ('VN', 'ID', 'IN', 'SG', 'MY')


class PbTimeoffHolidays(models.AbstractModel):
    _inherit = 'pb.timeoff'

    # ================================================================ helpers
    def _hol_people_countries(self):
        """``[res.country]`` of the people in these companies (the shared
        line's countries), by name."""
        Emp = self.env['hr.employee'].sudo()
        out = []
        for country, _n in Emp._read_group(self._emp_base_domain(), ['pb_leave_country_id'], ['__count']):
            if country:
                out.append(country)
        return sorted(out, key=lambda c: (c.name or '').lower())

    def _hol_country_rows(self, country, first, last, today):
        """Every holiday of ``country`` between two days in these companies:
        one entry per name + days (a holiday on several calendars or in
        several companies shown once), with its kind."""
        H = self.env['pb.holidays'].sudo()
        merged = {}
        for company in self.env['res.company'].sudo().browse(self._co_ids()):
            if not H._country_calendars(company, country):
                continue
            column = H._column(company, first, last, today, country=country, strict=True)
            for row in column.get('rows') or []:
                key = ((row.get('name') or '').strip().lower(), row['date'], row['date_to'])
                merged.setdefault(key, row)
        return sorted(merged.values(), key=lambda r: (r['date'], r.get('name') or ''))

    def _hol_main_calendar(self, country):
        """The calendar of that country with the most people on it (its days
        off decide "long weekend")."""
        H = self.env['pb.holidays'].sudo()
        cals = self.env['resource.calendar'].sudo()
        for company in self.env['res.company'].sudo().browse(self._co_ids()):
            cals |= H._country_calendars(company, country)
        if not cals:
            return cals
        people = H._calendar_people(cals.ids)
        return max(cals, key=lambda c: (people.get(c.id, 0), -c.id))

    def _hol_kind_labels(self):
        Rows = self.env['resource.calendar.leaves']
        if 'pb_holiday_kind' not in Rows._fields:
            return {}
        return dict(Rows._fields['pb_holiday_kind']._description_selection(self.env))

    def _hol_entry(self, row, today, labels, working):
        d1 = fields.Date.to_date(row['date'])
        d2 = fields.Date.to_date(row['date_to']) or d1
        kind = row.get('kind') or 'public'
        days_away = (d1 - today).days
        on_work = any((d1 + timedelta(days=i)) in working for i in range((d2 - d1).days + 1))
        long_weekend = bool(working) and on_work and (
            (d1 - timedelta(days=1)) not in working or (d2 + timedelta(days=1)) not in working)
        return {
            'name': row.get('name') or _('Holiday'),
            'date': row['date'], 'date_to': row['date_to'],
            'days': (d2 - d1).days + 1,
            'kind': kind, 'kind_label': labels.get(kind) or _('Public holiday'),
            'day': d1.day,
            'month': format_date(self.env, d1, date_format='MMM'),
            'weekday': format_date(self.env, d1, date_format='EEEE'),
            'label': self._range(d1, d2) if hasattr(self, '_range') else row.get('label'),
            'days_away': days_away,
            'past': d2 < today,
            'today': d1 <= today <= d2,
            'long_weekend': long_weekend,
        }

    def _hol_country_choices(self):
        """The countries a calendar may be set to: the Country of Work list,
        the companies' own countries and every country already set."""
        Emp = self.env['hr.employee']
        codes = set(_FALLBACK_CODES)
        if 'payroll_country' in Emp._fields:
            codes |= {k for k, _v in Emp._fields['payroll_country']._description_selection(self.env)}
        Country = self.env['res.country'].sudo()
        out = Country.search([('code', 'in', sorted(codes))])
        companies = self.env['res.company'].sudo().browse(self._co_ids())
        out |= companies.mapped('country_id')
        out |= self.env['resource.calendar'].sudo().search(
            [('company_id', 'in', companies.ids)]).mapped('pb_country_id')
        return sorted(out, key=lambda c: (c.name or '').lower())

    # ================================================================ the tab
    @api.model
    def public_holiday_year(self, scope=None, year=False):
        # Holiday dates already visible on the public board. Never return
        # employee counts, exceptions, working assignments or write targets.
        if not self.env.user.has_group('base.group_user'):
            raise AccessError(_('Sign in to see the holiday calendar.'))
        H = self.env['pb.holidays']
        companies = H._companies()
        su = self.sudo().with_context(allowed_company_ids=companies.ids)
        today = H._today()
        year = int(year or today.year)
        if abs(year - today.year) > 5:
            year = today.year
        first, last = date(year, 1, 1), date(year, 12, 31)
        countries = {c.code: c for co in companies for c in H._company_countries(co) if c}
        country = countries.get(su._scope_norm(scope)['country'])
        labels = su._hol_kind_labels()
        data = {'year': year, 'today': today.isoformat(), 'mode': 'year' if country else 'compare',
                'kinds': [{'key': k, 'label': v} for k, v in labels.items()],
                'compare': su._hol_compare(countries.values(), first, last, today, labels)}
        if country:
            view = su._hol_year(country, first, last, today, labels)
            data['view'] = {k: v for k, v in view.items() if k not in ('people', 'calendars')}
        return data

    @api.model
    def get_holiday_calendar(self, scope=None, year=False):
        """The Holiday calendar tab. A country on the shared line → that
        country's year (twelve months, the list, two counters); "All" (or no
        country) → Compare countries (one row per date, one column per
        country that has people). Plus the catch-up line and what the reader
        may do."""
        self._require_officer()
        su = self.sudo()
        H = self.env['pb.holidays']
        today = H._today()
        try:
            year = int(year) if year else today.year
        except (TypeError, ValueError):
            year = today.year
        if not today.year - 5 <= year <= today.year + 5:
            year = today.year
        first, last = date(year, 1, 1), date(year, 12, 31)
        code = su._scope_norm(scope)['country']
        people_countries = su._hol_people_countries()
        if isinstance(scope, dict) and scope.get('include_calendars'):
            countries = {c.code: c for c in people_countries}
            for company in self.env.companies:
                for c in H._company_countries(company):
                    if c:
                        countries[c.code] = c
            people_countries = sorted(countries.values(), key=lambda c: c.name)
        labels = su._hol_kind_labels()
        out = {
            'year': year, 'today': today.isoformat(),
            'years': list(range(today.year - 2, today.year + 3)),
            'kinds': [{'key': k, 'label': v} for k, v in labels.items()],
            'can_edit': H._can_edit(),
            'can_admin': H._is_admin(),
            'countries': [{'code': c.code, 'name': c.name} for c in people_countries],
            'mode': 'year',
        }
        country = H._pb_country(code) if code and code != _NO_COUNTRY else None
        if not country:
            out['mode'] = 'compare'
            out['compare'] = su._hol_compare(people_countries, first, last, today, labels)
            out['catchup'] = su._hol_catchup_all(people_countries)
            return out
        out['view'] = su._hol_year(country, first, last, today, labels)
        # the "Compare countries" switch of a country's view needs no second read
        out['compare'] = su._hol_compare(people_countries, first, last, today, labels)
        out['catchup'] = su._hol_catchup(country)
        out['targets'] = su._hol_targets(country)
        return out

    def _hol_year(self, country, first, last, today, labels):
        rows = self._hol_country_rows(country, first, last, today)
        main = self._hol_main_calendar(country)
        working = set()
        if main:
            working = self._cal_working([main.id], first - timedelta(days=7),
                                        last + timedelta(days=7)).get(main.id, set())
        entries = [self._hol_entry(r, today, labels, working) for r in rows]
        days = {}
        for e in entries:
            d1 = fields.Date.to_date(e['date'])
            for i in range(e['days']):
                d = d1 + timedelta(days=i)
                if first <= d <= last:
                    days.setdefault(d.isoformat(), {'name': e['name'], 'kind': e['kind'],
                                                    'kind_label': e['kind_label']})
        nonworking = []
        if working:
            d = first
            while d <= last:
                if d not in working:
                    nonworking.append(d.isoformat())
                d += timedelta(days=1)
        H = self.env['pb.holidays']
        cal_ids = []
        for company in self.env['res.company'].sudo().browse(self._co_ids()):
            cal_ids += H._country_calendars(company, country).ids
        Emp = self.env['hr.employee'].sudo()
        people = Emp.search_count(self._emp_base_domain() + [('pb_leave_country_id', '=', country.id)])
        return {
            'code': country.code, 'name': country.name,
            'people': people,
            'calendars': len(cal_ids),
            'holidays': entries,
            'days': days,
            'nonworking': nonworking,
            'days_off': len(days),
            'to_come': len([d for d in days if d >= today.isoformat()]),
        }

    def _hol_compare(self, countries, first, last, today, labels):
        by_date = {}
        for country in countries:
            for row in self._hol_country_rows(country, first, last, today):
                d1 = fields.Date.to_date(row['date'])
                d2 = fields.Date.to_date(row['date_to']) or d1
                kind = row.get('kind') or 'public'
                cell = {'name': row.get('name') or _('Holiday'), 'kind': kind,
                        'kind_label': labels.get(kind) or _('Public holiday')}
                for i in range((d2 - d1).days + 1):
                    d = d1 + timedelta(days=i)
                    if not first <= d <= last:
                        continue
                    line = by_date.setdefault(d, {
                        'date': d.isoformat(),
                        'label': format_date(self.env, d, date_format='EEE d MMM'),
                        'past': d < today, 'cells': {}})
                    line['cells'].setdefault(country.code, cell)
        return {
            'columns': [{'code': c.code, 'name': c.name} for c in countries],
            'rows': [by_date[d] for d in sorted(by_date)],
        }

    def _hol_targets(self, country):
        """Where "Add a day" / "Import calendar" / "Paste a list" write for
        that country: each company here with a calendar of that country."""
        H = self.env['pb.holidays']
        out = []
        for company in self.env['res.company'].sudo().browse(self._co_ids()):
            cals = H._country_calendars(company, country)
            if cals:
                out.append({'company_id': company.id, 'company': company.name or '',
                            'calendars': len(cals)})
        return out

    def _hol_catchup(self, country):
        try:
            res = self.env['pb.holidays'].catchup_preview(country.code, with_counts=False)
        except AccessError:
            return {}
        return {'sentence': res.get('sentence') or '', 'people': res.get('people') or 0,
                'holidays': res.get('holidays') or 0, 'code': country.code,
                'name': country.name}

    def _hol_catchup_all(self, countries):
        out = []
        for country in countries:
            line = self._hol_catchup(country)
            if line.get('sentence'):
                out.append(line)
        return {'lines': out}

    # ================================================================ next holidays
    @api.model
    def get_next_holidays(self, scope=None):
        """Overview's side card: the next five holidays for the country on the
        shared line — or, for "All", across the countries that have people,
        each with its country code."""
        self._require_officer()
        su = self.sudo()
        H = self.env['pb.holidays']
        today = H._today()
        last = date(today.year + 1, 12, 31)
        code = su._scope_norm(scope)['country']
        labels = su._hol_kind_labels()
        country = H._pb_country(code) if code and code != _NO_COUNTRY else None
        countries = [country] if country else su._hol_people_countries()
        items = []
        for c in countries:
            for row in su._hol_country_rows(c, today, last, today):
                if fields.Date.to_date(row['date_to']) < today:
                    continue
                e = su._hol_entry(row, today, labels, set())
                e['code'] = c.code
                e['country'] = c.name
                items.append(e)
        items.sort(key=lambda e: (e['date'], e['code'], e['name']))
        return {'all': not country, 'items': items[:_NEXT_N]}

    # ================================================================ calendars
    @api.model
    def get_work_calendars(self):
        """"Working-hours calendars": each calendar of these companies with
        the people on it, how many of them work in another country, its
        holidays from this year, and its country of work."""
        self._require_officer()
        su = self.sudo()
        H = self.env['pb.holidays']
        today = H._today()
        companies = self.env['res.company'].sudo().browse(su._co_ids())
        cals = self.env['resource.calendar'].sudo().search(
            [('company_id', 'in', companies.ids)], order='company_id, id')
        people = H.sudo()._calendar_people(cals.ids)
        other = {}
        if cals:
            self.env.cr.execute("""
                SELECT v.resource_calendar_id, count(*)
                  FROM hr_employee e
                  JOIN hr_version v ON v.id = e.current_version_id
                  JOIN resource_calendar rc ON rc.id = v.resource_calendar_id
                 WHERE e.active AND rc.id = ANY(%s) AND rc.pb_country_id IS NOT NULL
                   AND e.pb_leave_country_id IS NOT NULL AND e.pb_leave_country_id <> rc.pb_country_id
              GROUP BY 1
            """, [cals.ids])
            other = dict(self.env.cr.fetchall())
        holidays = {}
        if cals:
            for cal, n in self.env['resource.calendar.leaves'].sudo()._read_group(
                    [('resource_id', '=', False), ('calendar_id', 'in', cals.ids),
                     ('time_type', '=', 'leave'), ('date_to', '>=', date(today.year, 1, 1))],
                    ['calendar_id'], ['__count']):
                holidays[cal.id] = n
        rows = [{
            'id': c.id, 'name': c.name or '', 'tz': c.tz or '',
            'company': c.company_id.name or '', 'company_id': c.company_id.id,
            'default': c == c.company_id.resource_calendar_id,
            'people': people.get(c.id, 0), 'other_country': other.get(c.id, 0),
            'holidays': holidays.get(c.id, 0),
            'country_id': c.pb_country_id.id or False,
            'country': c.pb_country_id.name or '', 'code': c.pb_country_id.code or '',
        } for c in cals]
        return {
            'rows': rows,
            'many_companies': len(companies) > 1,
            'can_edit': H._is_admin(),
            'choices': [{'id': c.id, 'code': c.code, 'name': c.name}
                        for c in su._hol_country_choices()],
        }

    @api.model
    def set_calendar_country(self, calendar_id, country_id):
        """Correct a calendar's country of work. Time Off administrators
        only. Moves no holiday and no person: it decides which country's
        holidays this calendar takes from now on (and the catch-up line)."""
        self._require_officer()
        H = self.env['pb.holidays']
        if not H._is_admin():
            raise AccessError(_("Only Time Off administrators can change a calendar's country."))
        su = self.sudo()
        cal = self.env['resource.calendar'].sudo().browse(int(calendar_id or 0)).exists()
        if not cal or cal.company_id.id not in su._co_ids():
            raise UserError(_("That calendar is not one of these companies'."))
        allowed = {c.id: c for c in su._hol_country_choices()}
        try:
            cid = int(country_id or 0)
        except (TypeError, ValueError):
            cid = 0
        if cid not in allowed:
            raise UserError(_("Pick a country from the list."))
        if cal.pb_country_id.id != cid:
            cal.write({'pb_country_id': cid})
        return su.get_work_calendars()
