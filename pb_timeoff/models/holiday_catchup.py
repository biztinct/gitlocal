# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P4 — what a holiday write does to leave, said BEFORE it happens,
and the catch-up review (the screen twin of a data sync).

What stock does on every holiday row create / write / unlink (FACTS F25,
``hr_holidays/models/resource.py`` ``_reevaluate_leaves``): every leave
request of that COMPANY over those dates that is not refused or cancelled is
put back to "waiting" (that write runs the balance check, ``hr.leave.write``
→ ``_check_validity``), its days counted again and its state put back. A
request whose days changed gets a NOTE on the request (an internal note, not
a message to the person). Found while building P4 (ledger G28): when ANY of
those requests is over its balance, the first write's check raises OUTSIDE
stock's own try — so stock refuses the whole holiday change with "<person>
does not have a valid allocation for the leave type <kind> to cover that
request."; nothing changes and nobody is told (stock's "refuse the request"
branch is not reached). Nothing here changes stock; it counts first
(``_recount``) so every writer can say it in plain words, and the catch-up
does not even try a holiday that such a request blocks.

The catch-up (``catchup_preview`` / ``catchup_apply``): calendars of one
country of work in one company should hold the same holidays. A payroll copy
made before a holiday was added does not (F27). The preview lists, per
calendar, the holidays another calendar of the same country has and this one
lacks — from 1 January of this year on — with the leave they would re-count.
Applying is a Time Off administrator's press, one calendar at a time, each
holiday in its own savepoint; dates whose leave sits in a closed pay period,
or whose re-count would refuse a request, need a second, separate
confirmation. Never automatic.
"""

import logging
from collections import OrderedDict
from datetime import date, timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import formatLang

_logger = logging.getLogger(__name__)

#: At most this many requests are checked against their balance per read
#: (a check reads the allocations of the kind; the number is a warning, not
#: an accounting).
_REFUSE_CHECK_CAP = 300


class _Undo(Exception):
    """Leaves a check's savepoint the way it came in (TIMEOFF2 P7)."""


def _days(d1, d2):
    d = d1
    while d <= d2:
        yield d
        d += timedelta(days=1)


class PbHolidaysCatchup(models.AbstractModel):
    _inherit = 'pb.holidays'

    # ================================================================ who
    @api.model
    def _is_admin(self):
        """Time Off administrators (and system administrators)."""
        user = self.env.user
        return user.has_group('hr_holidays.group_hr_holidays_manager') \
            or user.has_group('base.group_system')

    # ================================================================ the counter
    @api.model
    def _touched_leaves(self, company, ranges):
        """Every request stock re-counts when a holiday over ``ranges`` (local
        first/last days) is written in ``company``: not refused or cancelled,
        overlapping one of the ranges (F25)."""
        Leave = self.env['hr.leave'].sudo().with_context(active_test=False)
        if not ranges:
            return Leave
        dom = []
        for d1, d2 in ranges:
            if dom:
                dom = ['|'] + dom
            dom += ['&', ('request_date_from', '<=', d2), ('request_date_to', '>=', d1)]
        return Leave.search([('employee_company_id', '=', company.id),
                             ('state', 'not in', ('refuse', 'cancel'))] + dom,
                            order='request_date_from, id')

    @api.model
    def _closed_pay(self, leaves):
        """Of ``leaves``, the ones overlapping a pay period with a done
        payslip for that person (their stored days must not move, F30)."""
        if not leaves or 'hr.payslip' not in self.env:
            return leaves.browse()
        lo = min(leaves.mapped('request_date_from'))
        hi = max(leaves.mapped('request_date_to'))
        slips = self.env['hr.payslip'].sudo().search([
            ('employee_id', 'in', leaves.employee_id.ids), ('state', '=', 'done'),
            ('date_from', '<=', hi), ('date_to', '>=', lo)])
        by_emp = {}
        for s in slips:
            by_emp.setdefault(s.employee_id.id, []).append((s.date_from, s.date_to))
        return leaves.filtered(lambda lv: any(
            a <= lv.request_date_to and b >= lv.request_date_from
            for a, b in by_emp.get(lv.employee_id.id, ())))

    @api.model
    def _place_holiday(self, holiday, leaves):
        """Inside a savepoint that is always rolled back: put ``holiday``
        (``(calendars, ranges)``) on those calendars by SQL — no ORM write, so
        stock re-counts nothing — and mark the days of ``leaves`` on those
        calendars to be counted again, exactly as stock's re-count does
        (``_reevaluate_leaves``: ``add_to_compute`` on ``number_of_days``)
        before it runs its balance check. TIMEOFF2 P7."""
        cals, ranges = holiday
        cr = self.env.cr
        for cal in cals:
            tzinfo = self._tz(cal, cal.company_id)
            for d1, d2 in ranges:
                lo, hi = self._bounds(d1, d2, tzinfo)
                cr.execute("""
                    INSERT INTO resource_calendar_leaves
                        (name, calendar_id, company_id, date_from, date_to, time_type,
                         create_uid, write_uid, create_date, write_date)
                    VALUES ('P7 check', %s, %s, %s, %s, 'leave', %s, %s,
                            now() at time zone 'utc', now() at time zone 'utc')
                """, [cal.id, cal.company_id.id, lo, hi, self.env.uid, self.env.uid])
        self.env.invalidate_all()
        Leave = self.env['hr.leave']
        on = leaves.filtered(lambda lv: lv.resource_calendar_id in cals)
        if on:
            for fname in ('number_of_days', 'number_of_hours', 'duration_display'):
                if fname in Leave._fields:
                    self.env.add_to_compute(Leave._fields[fname], on)

    @api.model
    def _holiday_sig(self, holiday):
        if not holiday:
            return None
        cals, ranges = holiday
        return (tuple(sorted(cals.ids)), tuple(sorted((a.isoformat(), b.isoformat()) for a, b in ranges)))

    @api.model
    def _would_refuse(self, leaves, memo=None, holiday=None):
        """``(blocked, over)``: does stock's balance check refuse ``leaves``
        TOGETHER — exactly the check its re-count runs first (one write over
        all of them, G28), so ``blocked`` means stock refuses the holiday
        change — and, only then, which requests are over their balance one by
        one (to name them). Read-only.

        TIMEOFF2 P7: with ``holiday`` (``(calendars, ranges)``) the check runs
        the way stock runs it — with that holiday in place and the days of the
        requests on those calendars counted again (``_place_holiday``, rolled
        back). Without it (P4), on the days as they stand, which marked a
        request blocked although the holiday's own day back made it fit."""
        memo = {} if memo is None else memo
        todo = leaves[:_REFUSE_CHECK_CAP]
        key = ('all', self._holiday_sig(holiday), tuple(sorted(todo.ids)))
        if key not in memo:
            memo[key] = self._balance_verdict(todo, holiday)
        blocked, over_ids = memo[key]
        return blocked, leaves.browse(over_ids)

    @api.model
    def _balance_verdict(self, todo, holiday=None):
        """``(blocked, ids over their balance)`` for ``todo``, every check in
        one savepoint that is always rolled back."""
        blocked, over = False, []
        if not todo:
            return blocked, over
        try:
            with self.env.cr.savepoint(flush=bool(holiday)):
                if holiday:
                    self._place_holiday(holiday, todo)
                try:
                    todo._check_validity()
                except (ValidationError, UserError):
                    blocked = True
                if blocked:
                    for lv in todo:
                        try:
                            with self.env.cr.savepoint(flush=False):
                                lv._check_validity()
                        except (ValidationError, UserError):
                            over.append(lv.id)
                        except Exception:                   # noqa: BLE001
                            continue
                raise _Undo()
        except _Undo:
            pass
        except Exception:                                   # noqa: BLE001 — a warning, never a crash
            _logger.warning('pb_timeoff: a balance check failed', exc_info=True)
            return False, []
        return blocked, over

    @api.model
    def _recount(self, company, cals, ranges, memo=None, check_balance=True):
        """What a holiday over ``ranges`` on ``cals`` of ``company`` does to
        leave: the requests whose days are counted again (people on those
        calendars), how many sit in a closed pay period, and the requests
        already over their balance (anyone in the company over those dates)
        — any one of those makes stock refuse the change (G28)."""
        touched = self._touched_leaves(company, ranges)
        changed = touched.filtered(
            lambda lv: lv.resource_calendar_id in cals
            and not lv.holiday_status_id.include_public_holidays_in_duration)
        closed = self._closed_pay(changed)
        # stock's balance check costs seconds on a big company (measured: 159
        # requests, 7-11 s), so the writers' live line leaves it out — stock
        # then refuses the write itself with its own sentence naming the
        # person (G28); the catch-up review always asks it
        blocked, over = self._would_refuse(touched, memo, holiday=(cals, ranges)) \
            if check_balance else (False, touched.browse())
        info = {
            'leaves': len(changed),
            'people': len(changed.employee_id),
            'closed_pay': len(closed),
            # requests over their balance; at least 1 when the check refuses
            # them only together
            'refuse': max(len(over), 1) if blocked else 0,
            'refuse_names': sorted({lv.employee_id.name or '' for lv in over})[:5],
            'touched': len(touched),
        }
        info['lines'] = self._recount_lines(info)
        return info

    @api.model
    def _recount_lines(self, info):
        """The plain sentences every writer shows before it writes."""
        n = info['leaves']
        if not n:
            lines = [_("No leave request falls on these dates, so no leave changes.")]
        elif n == 1:
            lines = [_("1 leave request over these dates will be re-counted; it gets a note "
                       "saying what changed.")]
        else:
            lines = [_("%s leave requests over these dates will be re-counted; each gets a "
                       "note saying what changed.", n)]
        if info['closed_pay'] == 1:
            lines.append(_("1 of them is in a pay period that is already closed."))
        elif info['closed_pay']:
            lines.append(_("%s of them are in a pay period that is already closed.",
                           info['closed_pay']))
        names = ', '.join(info['refuse_names'])
        if info['refuse'] == 1:
            lines.append(_("1 request over these dates is already over its balance (%s): the system "
                           "will not accept this change until that request or its balance is fixed.",
                           names))
        elif info['refuse']:
            lines.append(_("%(n)s requests over these dates are already over their balance "
                           "(%(names)s): the system will not accept this change until they or their "
                           "balances are fixed.", n=info['refuse'], names=names))
        return lines

    @api.model
    def _parse_ranges(self, lines_text):
        """(first, last) days of every line that reads, for the counter (a
        line that does not read is the writer's to refuse, not this one's)."""
        out = []
        for raw in (lines_text or '').splitlines()[:500]:
            bits = [b.strip() for b in raw.split('|')]
            if len(bits) < 2:
                continue
            try:
                d1 = fields.Date.to_date(bits[1])
                d2 = fields.Date.to_date(bits[2]) if len(bits) > 2 and bits[2] else d1
            except (ValueError, TypeError):
                continue
            if d1 and d2 and d2 >= d1:
                out.append((d1, d2))
        return out

    @api.model
    def recount_preview(self, company_id, country=False, date_from=False, date_to=False,
                        lines_text=False, batch_id=False, row_id=False):
        """Count first, then say it: what adding (or, with ``row_id``,
        removing) these holidays will do to existing leave. Read-only; the
        writers' own rights."""
        company, calendar = self._company_for_write(company_id)
        if row_id:
            row = self.env['resource.calendar.leaves'].sudo().browse(int(row_id)).exists()
            if not row or row.resource_id or row.company_id != company:
                raise UserError(_("That day is not on the public calendar."))
            rows = self._siblings(row)
            cals = rows.calendar_id
            ranges = [self._row_days(row)]
        else:
            if batch_id:
                batch = self.env['pb.holiday.batch'].browse(int(batch_id)).exists()
                if not batch or batch.company_id != company:
                    raise UserError(_("That calendar version is not this company's."))
                country = batch.country_id or country
                ranges = []
                for r in batch.rows_json or []:
                    if r.get('decision') == 'include':
                        try:
                            ranges.append((self._parse_day(r['date']),
                                           self._parse_day(r.get('date_to') or r['date'])))
                        except (UserError, KeyError):
                            continue
            elif lines_text:
                ranges = self._parse_ranges(lines_text)
            else:
                if not date_from:
                    return {'leaves': 0, 'lines': [], 'calendars': 0}
                d1 = self._parse_day(date_from)
                d2 = self._parse_day(date_to) if date_to else d1
                ranges = [(d1, max(d1, d2))]
            cals, _country = self._write_calendars(company, calendar, country or None)
        info = self._recount(company, cals, ranges, check_balance=False) if ranges else \
            {'leaves': 0, 'people': 0, 'closed_pay': 0, 'refuse': 0, 'refuse_names': [],
             'touched': 0, 'lines': []}
        info['calendars'] = len(cals)
        if len(cals) > 1:
            info['lines'] = [_("It goes on %s working-hours calendars of this country.", len(cals))] \
                + info['lines']
        return info

    # ================================================================ catch-up
    @api.model
    def _cal_entries(self, company, cal, first):
        """``({key: entry}, covered days)`` of one calendar's own holidays
        from ``first`` on (rows on no calendar belong to every calendar, so
        they are never missing anywhere)."""
        rows = self.env['resource.calendar.leaves'].sudo().search([
            ('resource_id', '=', False), ('company_id', '=', company.id),
            ('calendar_id', '=', cal.id), ('time_type', '=', 'leave'),
            ('date_to', '>=', first - timedelta(days=1))], order='date_from, id')
        entries, covered = OrderedDict(), set()
        tz_cache = {}
        for row in rows:
            d1, d2 = self._row_days(row, tz_cache)
            if not d1 or d2 < first:
                continue
            name = (row.name or '').strip()
            key = '%s|%s|%s' % (d1.isoformat(), d2.isoformat(), name)
            covered.update(_days(d1, d2))
            entries.setdefault(key, {
                'key': key, 'name': name, 'date': d1.isoformat(), 'date_to': d2.isoformat(),
                'kind': (row.pb_holiday_kind if 'pb_holiday_kind' in row._fields else '') or 'public',
            })
        return entries, covered

    @api.model
    def _catchup_scan(self, country, calendar_id=False, with_counts=False):
        today = self._today()
        first = date(today.year, 1, 1)
        found = []
        memo = {}
        for company in self.env.companies.sudo():
            cals = self._country_calendars(company, country)
            if len(cals) < 2:
                continue
            people = self._calendar_people(cals.ids)
            per_cal = {cal.id: self._cal_entries(company, cal, first) for cal in cals}
            union = OrderedDict()
            for cal in cals:
                for key, entry in per_cal[cal.id][0].items():
                    union.setdefault(key, entry)
            union = OrderedDict(sorted(union.items(), key=lambda kv: (kv[1]['date'], kv[0])))
            for cal in cals:
                if calendar_id and cal.id != calendar_id:
                    continue
                have, covered = per_cal[cal.id]
                missing = []
                for key, entry in union.items():
                    if key in have:
                        continue
                    d1 = fields.Date.to_date(entry['date'])
                    d2 = fields.Date.to_date(entry['date_to'])
                    item = dict(entry, clash=any(d in covered for d in _days(d1, d2)),
                                label=self._range_label(d1, d2))
                    if with_counts and not item['clash']:
                        info = self._recount(company, cal, [(d1, d2)], memo)
                        item.update(leaves=info['leaves'], closed_pay=info['closed_pay'],
                                    refuse=info['refuse'], refuse_names=info['refuse_names'],
                                    lines=info['lines'], blocked=bool(info['refuse']),
                                    needs_second=bool(info['closed_pay']))
                    missing.append(item)
                if not missing:
                    continue
                found.append({
                    'id': cal.id, 'name': cal.name or '', 'tz': cal.tz or '',
                    'company_id': company.id, 'company': company.name or '',
                    'people': people.get(cal.id, 0), 'missing': missing,
                })
        # calendars people work on first; one nobody works on last
        found.sort(key=lambda c: (-c['people'], c['company'], c['id']))
        return found

    @api.model
    def _range_label(self, d1, d2):
        from odoo.tools.misc import format_date
        a = format_date(self.env, d1, date_format='EEE d MMM y')
        if d2 == d1:
            return a
        return '%s – %s' % (a, format_date(self.env, d2, date_format='EEE d MMM y'))

    @api.model
    def catchup_preview(self, country_code, calendar_id=False, with_counts=True):
        """Per calendar of that country of work, in the reader's companies:
        the holidays a sibling calendar has and this one lacks (from 1
        January this year), the people on it, and — with ``with_counts`` —
        for each missing holiday the requests it would re-count, how many sit
        in a closed pay period and which the re-count would refuse. Read-only."""
        self.env['pb.timeoff']._require_officer()
        country = self._pb_country(country_code)
        out = {'country': country.code or '', 'country_name': country.name or '',
               'calendars': [], 'people': 0, 'holidays': 0, 'sentence': '',
               'can_apply': self._is_admin(),
               'from': date(self._today().year, 1, 1).isoformat()}
        if not country:
            return out
        try:
            cal_id = int(calendar_id or 0)
        except (TypeError, ValueError):
            cal_id = 0
        found = self._catchup_scan(country, cal_id, with_counts)
        open_keys = set()
        people = 0
        for cal in found:
            keys = {m['key'] for m in cal['missing'] if not m['clash']}
            # a calendar nobody works on misses nothing anyone would notice
            if keys and cal['people']:
                people += cal['people']
                open_keys |= keys
        out.update(calendars=found, people=people, holidays=len(open_keys))
        if open_keys:
            out['sentence'] = self._catchup_sentence(people, len(open_keys), country.name)
        return out

    @api.model
    def _catchup_sentence(self, people, holidays, country_name):
        what = _("1 holiday") if holidays == 1 else _("%s holidays", holidays)
        if people == 1:
            return _("1 person working in %(country)s is missing %(what)s.",
                     country=country_name, what=what)
        # 4,520 — never 4520 (numbers with their separators, plain-words rule)
        return _("%(n)s people working in %(country)s are missing %(what)s.",
                 n=formatLang(self.env, people, digits=0), country=country_name, what=what)

    @api.model
    def catchup_apply(self, country_code, calendar_id, keys, confirmed=None):
        """Add the ticked missing holidays to ONE calendar. Time Off
        administrators only. A holiday whose leave sits in a closed pay
        period is added only when it is ALSO in ``confirmed`` (the second,
        separate confirmation); one blocked by a request already over its
        balance is not tried (stock would refuse it, G28).
        Each holiday in its own savepoint. Returns what was added, what was
        not and why, and per request its days before → after and its state
        before → after."""
        self.env['pb.timeoff']._require_officer()
        if not self._is_admin():
            raise AccessError(_("Only Time Off administrators can add holidays to a calendar "
                                "from this review."))
        country = self._pb_country(country_code)
        cal = self.env['resource.calendar'].sudo().browse(int(calendar_id or 0)).exists()
        if not country or not cal or cal.pb_country_id != country \
                or cal.company_id.id not in self.env.companies.ids:
            raise UserError(_("That calendar is not one of %s's calendars here.",
                              country.name or _('this country')))
        company = cal.company_id
        keys = [str(k) for k in (keys or []) if k]
        if not keys:
            raise UserError(_("Tick at least one holiday to add."))
        confirmed = {str(k) for k in (confirmed or [])}
        scan = self._catchup_scan(country, cal.id, with_counts=True)
        by_key = {m['key']: m for m in (scan[0]['missing'] if scan else [])}
        chosen, skipped = [], []
        for key in keys:
            item = by_key.get(key)
            if not item:
                skipped.append({'key': key, 'name': key.split('|', 2)[-1],
                                'why': _("It is already on this calendar.")})
            elif item['clash']:
                skipped.append({'key': key, 'name': item['name'],
                                'why': _("Another holiday is on that day on this calendar.")})
            elif item.get('blocked'):
                skipped.append({'key': key, 'name': item['name'],
                                'why': _("A request over these dates is already over its balance (%s). "
                                         "Fix that request or its balance first.",
                                         ', '.join(item.get('refuse_names') or []))})
            elif item.get('needs_second') and key not in confirmed:
                skipped.append({'key': key, 'name': item['name'],
                                'why': _("Needs the second confirmation (leave in a closed pay "
                                         "period).")})
            else:
                chosen.append(item)
        ranges = [(fields.Date.to_date(m['date']), fields.Date.to_date(m['date_to'])) for m in chosen]
        touched = self._touched_leaves(company, ranges)
        before = {lv.id: (lv.number_of_days, lv.state) for lv in touched}
        added = []
        for item in chosen:
            d1 = fields.Date.to_date(item['date'])
            d2 = fields.Date.to_date(item['date_to'])
            try:
                with self.env.cr.savepoint():
                    rows = self._create_row(company, cal, item['name'], d1, d2,
                                            kind=item.get('kind') or None, calendars=cal)
                if rows:
                    added.append({'key': item['key'], 'name': item['name'], 'label': item['label'],
                                  'ids': rows.ids})
                else:
                    skipped.append({'key': item['key'], 'name': item['name'],
                                    'why': _("It is already on this calendar.")})
            except (UserError, ValidationError) as exc:
                skipped.append({'key': item['key'], 'name': item['name'],
                                'why': (exc.args and exc.args[0]) or str(exc)})
        touched.invalidate_recordset(['number_of_days', 'state'])
        state_labels = dict(self.env['hr.leave']._fields['state']._description_selection(self.env))
        changes = []
        for lv in touched.exists():
            days0, state0 = before.get(lv.id, (lv.number_of_days, lv.state))
            if round(days0, 4) == round(lv.number_of_days, 4) and state0 == lv.state:
                continue
            changes.append({
                'id': lv.id, 'employee': lv.employee_id.name or '',
                'kind': lv.holiday_status_id.name or '',
                'dates': self._range_label(lv.request_date_from, lv.request_date_to),
                'before': days0, 'after': lv.number_of_days,
                'state_before': state_labels.get(state0, state0),
                'state_after': state_labels.get(lv.state, lv.state),
                'refused': lv.state == 'refuse' and state0 != 'refuse',
            })
        _logger.info('pb_timeoff P4 catch-up: %s added %s holidays to calendar %s (%s); %s skipped; '
                     '%s requests changed', self.env.user.login, len(added), cal.id, country.code,
                     len(skipped), len(changes))
        return {'added': added, 'skipped': skipped, 'changes': changes,
                'calendar': cal.name or '', 'country': country.name or ''}
