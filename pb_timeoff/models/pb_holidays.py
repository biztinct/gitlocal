# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""`pb.holidays` — the public-holiday calendar, for everybody.

WHAT WAS TRUE BEFORE. A public holiday is a `resource.calendar.leaves` row
with no resource on it, buried three clicks inside the working-hours record of
one company's calendar. Nobody outside the HR team ever saw one, and on this
database there was exactly ONE row, on the company nobody works in — so a
Vietnamese employee asking "is the 30th of April a day off?" had nowhere at all
to look.

WHAT IS TRUE NOW. One screen with every company's year side by side, and the
same list on the employee's own page. **Everybody may read it**, which is the
whole requirement: the business runs in several countries and somebody in
Hanoi planning a call with Singapore needs Singapore's calendar, not just
their own.

TWO RULES THIS FILE OBEYS.

1. **The read is sudo over PUBLIC rows only.** `resource_id` empty is the
   whole of the filter and it is written into every search here, never left to
   a caller: a row WITH a resource is one person's own time off and reading it
   is not what this screen is for.
2. **Writing is an officer's.** `_require_officer` is `pb.timeoff`'s own gate,
   reused rather than restated so the two surfaces can never disagree about
   who the HR team is.
"""

import logging
from datetime import date, datetime, time

import pytz
from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.misc import format_date

_logger = logging.getLogger(__name__)

#: How many company columns the board draws. A business with more than this
#: many operating companies wants a filter, not a wider screen — and an
#: unbounded loop over companies is the kind of thing that is fine on a demo
#: and slow on a group.
_MAX_COMPANIES = 8

#: How far either side of this year the year strip reaches.
_YEAR_SPAN = 2


class PbHolidays(models.AbstractModel):
    _name = 'pb.holidays'
    _description = 'Public holidays'

    # ------------------------------------------------------------- plumbing
    @api.model
    def _safe(self, fn, default=None):
        """One try/except per independent probe (ledger: never a shared one),
        logged at WARNING with the traceback — a swallowed failure logged at
        DEBUG is invisible on a live server (R92)."""
        try:
            return fn()
        except Exception:                                   # noqa: BLE001
            _logger.warning('pb_timeoff: a holidays probe failed',
                            exc_info=True)
            return default

    @api.model
    def _today(self):
        """The SERVER's today, never `context_today` (R36/R154). A calendar
        everybody reads must say the same date to everybody reading it."""
        return fields.Date.today()

    @api.model
    def _tz(self, calendar, company):
        name = (calendar.tz if calendar else None) \
            or (company.partner_id.tz if company else None) or 'UTC'
        try:
            return pytz.timezone(name)
        except Exception:                                   # noqa: BLE001
            return pytz.UTC

    @api.model
    def _local_date(self, dt_utc, tzinfo):
        if not dt_utc:
            return None
        return pytz.UTC.localize(dt_utc).astimezone(tzinfo).date()

    @api.model
    def _bounds(self, day_from, day_to, tzinfo):
        """A whole day, in the calendar's own timezone, stored as UTC."""
        start = tzinfo.localize(datetime.combine(day_from, time.min))
        end = tzinfo.localize(datetime.combine(day_to, time.max))
        return (start.astimezone(pytz.UTC).replace(tzinfo=None),
                end.astimezone(pytz.UTC).replace(tzinfo=None))

    @api.model
    def _companies(self):
        """Every company, the reader's own first.

        NOT `env.companies`. The requirement is the one thing that makes this
        screen worth building: all countries visible to all. Scoping it to the
        session's allowed companies would give a Vietnamese employee exactly
        the calendar they already knew about.
        """
        Company = self.env['res.company'].sudo()
        mine = self.env.company
        rest = Company.search([('id', '!=', mine.id)], order='id')
        return (mine + rest)[:_MAX_COMPANIES]

    @api.model
    def _can_edit(self):
        try:
            self.env['pb.timeoff']._require_officer()
            return True
        except Exception:                                   # noqa: BLE001
            return False

    # ---------------------------------------------------- countries (P4)
    # TIMEOFF2 P4 (design B, FACTS F32): a holiday belongs to a country of
    # work by sitting on that country's working-hours calendars. Readers and
    # writers below go by (company, country); a company with one country looks
    # exactly as it did when everything went by company.
    @api.model
    def _pb_country(self, value):
        """A ``res.country`` from a record, an id or a code; empty if none."""
        Country = self.env['res.country'].sudo()
        if not value:
            return Country
        if isinstance(value, models.BaseModel):
            return value.sudo()[:1]
        if isinstance(value, int):
            return Country.browse(value).exists()
        code = str(value).strip().upper()[:8]
        return Country.search([('code', '=', code)], limit=1) if code else Country

    @api.model
    def _company_calendars(self, company):
        """The company's working-hours calendars (active), its default first."""
        Cal = self.env['resource.calendar'].sudo()
        cals = Cal.search([('company_id', '=', company.id)], order='id')
        default = company.sudo().resource_calendar_id
        if default:
            cals = default | (cals - default)
        return cals

    @api.model
    def _country_calendars(self, company, country):
        """The company's calendars of that country of work."""
        if not country:
            return self.env['resource.calendar'].sudo()
        return self._company_calendars(company).filtered(
            lambda c: c.pb_country_id == country)

    @api.model
    def _calendar_people(self, cal_ids):
        """``{calendar id: active people on it}`` in one query (G23)."""
        if not cal_ids:
            return {}
        self.env['hr.employee'].flush_model(['active', 'current_version_id'])
        self.env['hr.version'].flush_model(['resource_calendar_id'])
        self.env.cr.execute("""
            SELECT v.resource_calendar_id, count(*)
              FROM hr_employee e
              JOIN hr_version v ON v.id = e.current_version_id
             WHERE e.active AND v.resource_calendar_id = ANY(%s)
          GROUP BY 1
        """, [list(cal_ids)])
        return dict(self.env.cr.fetchall())

    @api.model
    def _company_countries(self, company):
        """The columns a company gets: its own country first, then every other
        country of a calendar of it that has people or holidays."""
        own = company.sudo().country_id
        out = [own] if own else []
        cals = self._company_calendars(company)
        others = {}
        for cal in cals:
            c = cal.pb_country_id
            if c and c != own:
                others[c.id] = c
        out += sorted(others.values(), key=lambda c: (c.name or '').lower())
        return out or [self.env['res.country']]

    @api.model
    def _write_calendars(self, company, calendar=None, country=None):
        """``(calendars, country)`` a holiday is written to: one row per
        calendar of that company whose country is ``country`` (default: the
        company's country). With no calendar of that country: the calendar
        given (the old behaviour) when the country was defaulted, a plain
        refusal when it was asked for."""
        asked = bool(country)
        country = self._pb_country(country) if country else company.sudo().country_id
        cals = self._country_calendars(company, country)
        if not cals:
            if asked:
                raise UserError(_(
                    "%(company)s has no working hours set to %(country)s, so a "
                    "holiday for %(country)s has nowhere to go. Set a calendar's "
                    "country under Working-hours calendars first.",
                    company=company.name, country=country.name))
            cals = calendar or company.sudo().resource_calendar_id
        return cals, country

    @api.model
    def _row_days(self, row, tz_cache=None):
        """A holiday row's first and last LOCAL day, in its own calendar's
        time zone (each country copy has its own)."""
        cal = row.calendar_id
        key = cal.id or 0
        if tz_cache is not None and key in tz_cache:
            tzinfo = tz_cache[key]
        else:
            tzinfo = self._tz(cal or row.company_id.sudo().resource_calendar_id, row.company_id)
            if tz_cache is not None:
                tz_cache[key] = tzinfo
        day_from = self._local_date(row.date_from, tzinfo)
        day_to = self._local_date(row.date_to, tzinfo) or day_from
        return day_from, day_to

    # ---------------------------------------------------------------- read
    @api.model
    def year(self, year=False):
        """Every company's public holidays for one year — one column per
        company and country of work (TIMEOFF2 P4; one column per company when
        it works in one country, exactly as before)."""
        today = self._today()
        try:
            year = int(year) if year else today.year
        except (TypeError, ValueError):
            year = today.year
        first = date(year, 1, 1)
        last = date(year, 12, 31)

        columns = []
        next_overall = None
        for company in self._companies():
            countries = self._safe(lambda c=company: self._company_countries(c),
                                   default=None) or [None]
            for country in countries:
                column = self._safe(
                    lambda c=company, k=country: self._column(c, first, last, today, country=k),
                    default=None)
                if not column:
                    continue
                if len(countries) > 1 and column.get('country'):
                    column['name'] = '%s · %s' % (company.name, column['country'])
                columns.append(column)
                nxt = column.get('next')
                if nxt and (next_overall is None
                            or nxt['date'] < next_overall['date']):
                    next_overall = dict(nxt, company=column['name'])

        return {
            'year': year,
            'today': today.isoformat(),
            'years': [today.year + n
                      for n in range(-_YEAR_SPAN, _YEAR_SPAN + 1)],
            'companies': columns,
            'can_edit': self._can_edit(),
            'admin': self._is_admin(), 'allowed': self.env.companies.ids,
            'choices': [{'code': c.code, 'name': c.name} for c in
                        self.env['pb.timeoff'].sudo()._hol_country_choices()],
            'next': next_overall,
            # THE YEAR BEING LOOKED AT RUNS OUT BEFORE THE QUESTION DOES.
            # Vietnam has nothing between the 2nd of September and New Year,
            # so for four months of every year the honest answer to "what is
            # next" is in the FOLLOWING year — and a headline that stops at
            # 31 December sends somebody to click through the year strip to
            # find out. Only sent when the year being viewed has nothing
            # left, and the sentence says which year it is talking about.
            'next_ahead': self._safe(self._next_anywhere, default=None)
            if not next_overall else None,
        }

    @api.model
    def _next_anywhere(self):
        """The next public holiday on ANY company's calendar, from today."""
        today = self._today()
        best = None
        for company in self._companies():
            countries = self._safe(lambda c=company: self._company_countries(c),
                                   default=None) or [None]
            for country in countries:
                column = self._safe(
                    lambda c=company, k=country: self._column(
                        c, today, date(today.year + 1, 12, 31), today, country=k),
                    default=None)
                nxt = (column or {}).get('next')
                if nxt and (best is None or nxt['date'] < best['date']):
                    name = column['name']
                    if len(countries) > 1 and column.get('country'):
                        name = '%s · %s' % (company.name, column['country'])
                    best = dict(nxt, company=name)
        return best

    @api.model
    def _column(self, company, first, last, today, country=None, calendar=None,
                strict=False):
        """One column: the holidays of ``company`` in ``country`` (default: the
        company's country) between two days — every calendar of that country,
        the same holiday on several of them shown once (name + days). With
        ``calendar``: that one calendar only (a person's own). No calendar of
        that country: the company's default calendar, as before P4 — or, with
        ``strict``, nothing."""
        company = company.sudo()
        if calendar:
            cals = calendar.sudo()
            country = cals.pb_country_id or company.country_id
        else:
            country = self._pb_country(country) if country else company.country_id
            cals = self._country_calendars(company, country)
            if not cals and not strict:
                cals = company.resource_calendar_id
        main = cals[:1]
        tzinfo = self._tz(main, company)
        if not cals:
            rows = self.env['resource.calendar.leaves']
        else:
            # a day either side: every copy keeps its own time zone, so the
            # UTC times of one local day differ from calendar to calendar
            lo = datetime.combine(first - relativedelta(days=1), time.min)
            hi = datetime.combine(last + relativedelta(days=2), time.min)
            rows = self.env['resource.calendar.leaves'].sudo().search([
                ('resource_id', '=', False),
                ('company_id', '=', company.id),
                ('time_type', '=', 'leave'),
                '|', ('calendar_id', '=', False), ('calendar_id', 'in', cals.ids),
                ('date_from', '<', hi),
                ('date_to', '>', lo),
            ], order='date_from, id')

        out = []
        nxt = None
        seen = set()
        tz_cache = {}
        for row in rows:
            day_from, day_to = self._row_days(row, tz_cache)
            if not day_from or day_to < first or day_from > last:
                continue
            key = ((row.name or '').strip().lower(), day_from, day_to)
            if key in seen:
                continue
            seen.add(key)
            days = (day_to - day_from).days + 1
            entry = {
                'id': row.id,
                'date': day_from.isoformat(),
                'date_to': day_to.isoformat(),
                'name': row.name or _('Public holiday'),
                # TIMEOFF2 P5 (ruling A25): in the reader's language
                # (English is unchanged: "Mon", "Jan")
                'weekday': format_date(self.env, day_from, date_format='EEE'),
                'month': format_date(self.env, day_from, date_format='MMM'),
                # "1 Jan 2027", never "2027-01-01". `format_date` with no
                # pattern answers the LOCALE's format, and for an en_US
                # reader that is 01/01/2027 — the first of January to half
                # the world and the 1st of January to the other half (R108).
                # Built by hand so it is the same on every screen.
                'label': '%s %s %s' % (day_from.day,
                                       format_date(self.env, day_from, date_format='MMM'),
                                       day_from.year),
                'day': day_from.day,
                'days': days,
                'is_past': day_to < today,
                'is_today': day_from <= today <= day_to,
            }
            out.append(entry)
            if nxt is None and day_to >= today:
                nxt = {'date': entry['date'], 'name': entry['name'],
                       'label': entry['label'],
                       'days_away': (day_from - today).days}

        return {
            'id': company.id,
            # TIMEOFF2 P4: a company can have one column per country of work
            'key': '%s-%s' % (company.id, (country.code or '') if country else ''),
            'company_id': company.id,
            'company': company.name,
            'name': company.name,
            'country': country.name if country else '',
            'country_code': (country.code or '') if country else '',
            # A company with no working-hours record cannot be given a holiday
            # at all, and saying so on the empty column is the difference
            # between a screen that teaches and a button that fails.
            'has_calendar': bool(cals),
            'calendar': main.name if main else '',
            'calendars': len(cals),
            'rows': out,
            'count': len(out),
            'next': nxt,
        }

    # --------------------------------------------------------------- write
    @api.model
    def _company_for_write(self, company_id):
        self.env['pb.timeoff']._require_officer()
        company = self.env['res.company'].sudo().browse(
            int(company_id or 0)).exists()
        if not company:
            raise UserError(_("Pick a company first."))
        calendar = company.resource_calendar_id
        if not calendar:
            raise UserError(_(
                "%s has no working hours set up yet, so there is nowhere to "
                "put a holiday. Set its working hours first and the calendar "
                "will appear here.", company.name))
        return company, calendar

    @api.model
    def _parse_day(self, raw):
        value = None
        try:
            value = fields.Date.to_date(raw) if raw else None
        except (ValueError, TypeError):
            value = None
        if not value:
            raise UserError(_(
                "\"%(given)s\" is not a date this reads. Write it as "
                "%(shape)s — for example %(example)s.",
                given=raw or '', shape='YYYY-MM-DD', example='2026-04-30'))
        return value

    @api.model
    def _create_row(self, company, calendar, name, day_from, day_to,
                    country=None, kind=None, calendars=None, extra=None):
        """The write itself. TIMEOFF2 P4: ONE row per calendar of that
        company whose country of work is ``country`` (default: the company's
        country — a company with one calendar gets exactly the row it always
        got), each placed in its own calendar's time zone. ``calendars``
        names the calendars instead (the catch-up adds to one). ``kind`` goes
        in with the create, so the row is not written a second time (every
        holiday write re-counts leave, G3); so does ``extra`` (e.g. the import
        batch it came from).

        Returns the rows made — empty (falsy) when that day is already on
        every target calendar under that name, which is a SKIP and not a
        failure, so pasting a year in twice cannot double it."""
        if calendars is None:
            calendars, _country = self._write_calendars(company, calendar, country)
        Leaves = self.env['resource.calendar.leaves'].sudo()
        made = Leaves
        for cal in calendars:
            row = self._create_one_row(company, cal, name, day_from, day_to, kind, extra)
            if row:
                made |= row
        if made:
            self._register_demo(made, _('Public holidays'))
        return made

    @api.model
    def _create_one_row(self, company, calendar, name, day_from, day_to, kind=None,
                        extra=None):
        tzinfo = self._tz(calendar, company)
        from_utc, to_utc = self._bounds(day_from, day_to, tzinfo)
        # the duplicate check is per calendar (P4): the same holiday on a
        # second calendar of the country is the point, not a duplicate
        clash = self.env['resource.calendar.leaves'].sudo().search_count([
            ('resource_id', '=', False),
            ('company_id', '=', company.id),
            ('calendar_id', '=', calendar.id),
            ('name', '=', name),
            ('date_from', '<=', to_utc), ('date_to', '>=', from_utc),
        ])
        if clash:
            return False
        # THE STOCK CREATE CONVERTS THE TIMES A SECOND TIME, and only when the
        # person writing the holiday is in a different timezone from the
        # calendar. `hr_holidays`' `_prepare_public_holidays_values` reads a
        # public-holiday CREATE as "these datetimes are in the ACTING USER's
        # timezone" and shifts them into the calendar's — right for somebody
        # typing into the native form, wrong for a caller that has already
        # done the conversion properly. Live symptoms, both found on the real
        # screen: a three-day holiday entered from Brussels onto a Vietnamese
        # calendar was stored ten hours out and drawn as FOUR days; and Labour
        # Day was refused as overlapping Reunification Day, because the
        # shifted 1 May reached back into the corrected 30 April.
        #
        # `write` does no such conversion. So the row is created A CENTURY OUT
        # — where nothing can overlap it and the shift is harmless — and then
        # written to the values that were actually worked out. Two different
        # days give two different placeholders, so the stock overlap rule
        # still catches a real clash, on the REAL dates, with its own words.
        Leaves = self.env['resource.calendar.leaves'].sudo()
        far = relativedelta(years=100)
        vals = {
            'name': name,
            'calendar_id': calendar.id,
            'date_from': from_utc + far,
            'date_to': to_utc + far,
            'time_type': 'leave',
        }
        if kind and 'pb_holiday_kind' in Leaves._fields:
            vals['pb_holiday_kind'] = kind
        for key, value in (extra or {}).items():
            if key in Leaves._fields:
                vals[key] = value
        try:
            row = Leaves.create(vals)
            row.write({'date_from': from_utc, 'date_to': to_utc})
        except ValidationError as err:
            raise UserError(_(
                "%(name)s cannot go on %(company)s's calendar: %(why)s",
                name=name, company=company.name,
                why=(err.args and err.args[0]) or '')) from err
        return row

    @api.model
    def edit_day(self, company_id, row_id, name, date_from, date_to=False, country=False, kind='public'):
        company, _cal = self._company_for_write(company_id)
        row = self.env['resource.calendar.leaves'].sudo().browse(int(row_id)).exists()
        if not row or row.resource_id or row.time_type != 'leave' or row.company_id != company or not row.calendar_id or (
                row.calendar_id.pb_country_id != self._pb_country(country)):
            raise UserError(_('Refresh this calendar before editing.'))
        first = self._parse_day(date_from)
        last = self._parse_day(date_to) if date_to else first
        if last < first or not name.strip():
            raise UserError(_('Check the holiday name and dates.'))
        for sibling in self._siblings(row):
            start, end = self._bounds(first, last, self._tz(sibling.calendar_id, company))
            sibling.write({'date_from': start, 'date_to': end, 'name': name.strip(),
                           'pb_holiday_kind': kind})
        return True

    @api.model
    def add(self, company_id, name, date_from, date_to=False, country=False, kind='public'):
        """One holiday, on every working-hours calendar of one company and
        country of work (default: the company's country)."""
        company, calendar = self._company_for_write(company_id)
        name = (name or '').strip()
        if not name:
            raise UserError(_("Give the day a name people will recognise."))
        day_from = self._parse_day(date_from)
        day_to = self._parse_day(date_to) if date_to else day_from
        if day_to < day_from:
            raise UserError(_("The last day cannot be before the first day."))
        rows = self._create_row(company, calendar, name, day_from, day_to,
                                country=country or None, kind=kind)
        if not rows:
            raise UserError(_(
                "%(name)s is already on %(company)s's calendar for those "
                "days.", name=name, company=company.name))
        return {'ok': True, 'id': rows[0].id, 'ids': rows.ids}

    @api.model
    def add_many(self, company_id, lines_text, country=False):
        """A whole year pasted in, one holiday per line.

        A LINE THAT IS WRONG IS NAMED AND NOTHING IS WRITTEN. Half a year on
        the calendar and half a year in an error message is the worst of both:
        the reader cannot tell which half landed, and pasting it again would
        double the half that did.
        """
        company, calendar = self._company_for_write(company_id)
        parsed = []
        for number, raw in enumerate((lines_text or '').splitlines(), start=1):
            line = raw.strip()
            if not line:
                continue
            bits = [b.strip() for b in line.split('|')]
            if len(bits) < 2 or not bits[0] or not bits[1]:
                raise UserError(_(
                    "Line %(n)s does not read as a holiday: \"%(line)s\". "
                    "Each line is a name, a vertical bar and a date — "
                    "Tết | 2026-02-17 — with a second date after another bar "
                    "when it runs over several days.",
                    n=number, line=line[:80]))
            try:
                day_from = self._parse_day(bits[1])
                day_to = self._parse_day(bits[2]) if len(bits) > 2 \
                    and bits[2] else day_from
            except UserError as err:
                raise UserError(_(
                    "Line %(n)s: %(why)s",
                    n=number, why=(err.args and err.args[0]) or '')) from err
            if day_to < day_from:
                raise UserError(_(
                    "Line %(n)s ends before it starts.", n=number))
            parsed.append((bits[0], day_from, day_to))
        if not parsed:
            raise UserError(_("There is nothing in the box to add."))

        added, already = 0, []
        targets, _country = self._write_calendars(company, calendar, country or None)
        for number, (name, day_from, day_to) in enumerate(parsed, start=1):
            try:
                made = self._create_row(company, calendar, name, day_from,
                                        day_to, calendars=targets)
            except UserError as err:
                # A refusal from the calendar itself — two holidays on one day
                # — has to say WHICH LINE, like every other refusal here, or
                # the reader has to find it in a year of them.
                raise UserError(_(
                    "Line %(n)s: %(why)s",
                    n=number, why=(err.args and err.args[0]) or '')) from err
            if made:
                added += 1
            else:
                already.append(name)
        return {'ok': True, 'added': added, 'already': already}

    @api.model
    def remove(self, row_id):
        """Take one holiday off again — a row added by mistake with no way
        back is a dead end."""
        self.env['pb.timeoff']._require_officer()
        row = self.env['resource.calendar.leaves'].sudo().browse(
            int(row_id or 0)).exists()
        if not row or row.resource_id or row.time_type != 'leave' or row.company_id.id not in self.env.companies.ids:
            # A row with a resource is one person's own time off. This screen
            # has never shown one and must never delete one.
            raise UserError(_("That day is not on the public calendar."))
        # TIMEOFF2 P4: the same holiday comes off every calendar of that
        # country of the company — the screen shows it once, so it goes once.
        rows = self._siblings(row)
        # Off the demo register too, when it was on it. `pb_demo_seed` copes
        # with a row that points at nothing (it shows as "no longer there" and
        # Remove skips it), so this is tidiness rather than a fix — but a
        # register that lists days the calendar no longer has is a register
        # somebody has to second-guess.
        self._forget_demo(rows)
        rows.unlink()
        return {'ok': True, 'removed': len(rows)}

    @api.model
    def _siblings(self, row):
        """The same holiday (name and local days) on every calendar of the
        row's country in the row's company; just the row when it sits on no
        calendar or its calendar has no country."""
        cal = row.calendar_id
        if not cal or not cal.pb_country_id:
            return row
        cals = self._country_calendars(row.company_id, cal.pb_country_id) | cal
        days = self._row_days(row)
        lo = row.date_from - relativedelta(days=2)
        hi = row.date_to + relativedelta(days=2)
        cands = self.env['resource.calendar.leaves'].sudo().search([
            ('resource_id', '=', False), ('company_id', '=', row.company_id.id),
            ('calendar_id', 'in', cals.ids), ('name', '=', row.name),
            ('time_type', '=', row.time_type),
            ('date_from', '<', hi), ('date_to', '>', lo)])
        tz_cache = {}
        return cands.filtered(lambda r: self._row_days(r, tz_cache) == days) | row

    @api.model
    def _forget_demo(self, records):
        Row = self.env.get('pb.demo.record')
        if Row is None or not records:
            return
        try:
            Row.sudo().search([('model_name', '=', records._name),
                               ('res_id', 'in', records.ids)]).unlink()
        except Exception:                                   # noqa: BLE001
            _logger.warning('pb_timeoff: a demo holiday stayed on the '
                            'register', exc_info=True)

    # ---------------------------------------------------------------- demo
    @api.model
    def _register_demo(self, records, label):
        """Demo rows go on the register the owner's Remove button reads
        (ledger rule 9). The guard keeps `pb_demo_seed` optional on a tenant
        that has not got it."""
        if not (records and (records[0].name or '').upper().startswith('DEMO')):
            return
        seed = self.env.get('pb.demo.seed')
        if seed is None:
            return
        try:
            seed.register(records, label)
        except Exception:                                   # noqa: BLE001
            _logger.warning('pb_timeoff: a demo holiday was not registered',
                            exc_info=True)

    # ------------------------------------------------------- the own page
    @api.model
    def my_year(self, year=False):
        """The same answer, for `/my/holidays`. One reader, one set of facts —
        the page a person walks in a browser is the one the tests walk."""
        data = self.year(year)
        data['can_edit'] = False
        # TIMEOFF2 P4: the reader's OWN calendar first — the holidays their
        # leave is counted against — in place of their company × country
        # column (the other countries stay, everybody may read them).
        own = self._safe(lambda: self._own_column(data['year']), default=None)
        if own:
            cols = [c for c in data['companies']
                    if not (c.get('company_id') == own['company_id']
                            and c.get('country_code') == own['country_code'])]
            same = [c for c in data['companies'] if c.get('company_id') == own['company_id']]
            if len(same) > 1 and own.get('country'):
                own['name'] = '%s · %s' % (own['company'], own['country'])
            data['companies'] = [own] + cols
            # the headline is the reader's OWN next holiday (their country),
            # not the next one anywhere
            if own.get('next'):
                data['next'] = dict(own['next'], company=own['name'])
                data['next_ahead'] = None
            else:
                ahead = self._safe(self.next_one, default=False)
                data['next'] = None
                data['next_ahead'] = dict(ahead, company=own['name']) if ahead else None
        return data

    @api.model
    def _own_calendar(self):
        """``(company, calendar)`` of the signed-in person: their employee's
        working hours; with no employee, their company's default calendar."""
        user = self.env.user.sudo()
        emp = user.employee_id if 'employee_id' in user._fields else None
        if emp and emp.company_id:
            cal = emp.resource_calendar_id or emp.company_id.resource_calendar_id
            return emp.company_id.sudo(), cal.sudo()
        # nobody's working hours to go by: the company's own country column
        return self.env.company.sudo(), self.env['resource.calendar']

    @api.model
    def _own_column(self, year):
        company, cal = self._own_calendar()
        if not cal:
            return None
        today = self._today()
        col = self._column(company, date(year, 1, 1), date(year, 12, 31), today, calendar=cal)
        col['mine'] = True
        return col

    @api.model
    def next_one(self):
        """The next public holiday on the reader's OWN calendar (TIMEOFF2 P4:
        their working hours, so the holidays of their country of work), for
        the home card. `False` when the year has none left, which the card
        says."""
        today = self._today()
        company, cal = self._own_calendar()
        column = self._safe(
            lambda: self._column(company, today, date(today.year + 1, 12, 31), today,
                                 calendar=cal or None),
            default=None)
        nxt = (column or {}).get('next')
        if not nxt:
            return False
        return nxt


def counted(number, one, many):
    """"1 day" and "2 days", never "1 day(s)" (R46/R219)."""
    return '%s %s' % (number, one if number == 1 else many)
