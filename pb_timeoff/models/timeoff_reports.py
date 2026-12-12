# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P5 — the "Reports" tab: one screen that answers "how much leave
has been taken, how much is left, who is about to lose days, who has not had
a break" without a spreadsheet.

Reads only (plus "Remind", which is the carry watch's own warning and log).
Officer gate as the REAL user, then sudo inside ``env.companies``; aggregate
reads and one SQL read of the year's leave (R14, F51).

* Counted kinds = kinds that need an allocation and are not one-off EVENT
  kinds. An event kind is told by its leave-policy category (maternity,
  paternity, bereavement, marriage …); kinds without a policy category are
  all counted.
* "Days that will expire by <cut-off>" counts real rules only (ruling A3):
  an allocation that ends by the configured cut-off
  (``carry_watch._cutoff_for``), an accrual plan's own carry-over date, and
  — for a leave policy's annual days ending on the cut-off — what is left
  above the policy's carry-over limit. A kind that only has the carry-over
  WARNING (``pb_carry_cap_days``) is listed apart, "above the carry-over
  warning", and never counted as lost.
* Money (owner ruling O3): the value of annual leave not yet taken is worked
  out and SENT only to people who can see pay (payroll managers,
  administrators). Per country of work, in the contract's currency, never
  added across currencies (F40). A day = monthly wage ÷ the pay structure's
  working days a month (22 where none is set).
"""

import base64
from collections import defaultdict
from datetime import date, timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import format_date, formatLang

from .pb_timeoff import _COLOR_HEX
from .timeoff_records import _xlsx_book
from .timeoff_tabs import _r

#: Leave-policy categories that are one-off events, not a yearly balance.
EVENT_CATEGORIES = frozenset({
    'maternity', 'paternity', 'miscarriage', 'adoption', 'bereavement', 'marriage',
    'child_marriage', 'family_death', 'household_death', 'baptism', 'surrogacy',
})
#: The year's leave read in one go, at most this many requests ("partial").
_LEAVE_CAP = 20000
#: People listed in "Days to use before the cut-off" and "No break lately".
_LIST_CAP = 50
#: "No break lately": no approved day off for this many days …
_BREAK_DAYS = 75
#: … and at least this many days of the main kind left.
_BREAK_LEFT = 4
#: When no pay structure says otherwise.
_DEFAULT_DIVISOR = 22.0


class PbTimeoffReports(models.AbstractModel):
    _inherit = 'pb.timeoff'

    # ================================================================ helpers
    def _rep_counted(self, kinds):
        return kinds.filtered(lambda t: t.requires_allocation and (
            getattr(t, 'pb_policy_category', False) or '') not in EVENT_CATEGORIES)

    def _rep_kinds(self):
        co_ids = self._co_ids()
        return self.env['hr.leave.type'].with_context(active_test=False).search(
            ['|', ('company_id', '=', False), ('company_id', 'in', co_ids)], order='sequence, id')

    def _rep_people(self, scope):
        """``[(id, department id, country code, start date)]`` of the people
        on the shared line — one query (R14)."""
        ids = self._cal_scope_people(scope)
        if not ids:
            return []
        self.env['hr.employee'].flush_model()
        self.env['hr.version'].flush_model(['department_id'])
        # the department lives on the person's current version (Odoo 19)
        cols = ['e.id', 'v.department_id', 'c.code']
        Emp = self.env['hr.employee']
        start = []
        if 'date_of_joining' in Emp._fields and Emp._fields['date_of_joining'].store:
            start.append('e.date_of_joining')
        if 'first_contract_date' in Emp._fields and Emp._fields['first_contract_date'].store:
            start.append('e.first_contract_date')
        start.append('e.create_date::date')
        self.env.cr.execute("""
            SELECT %s, COALESCE(%s)
              FROM hr_employee e
         LEFT JOIN hr_version v ON v.id = e.current_version_id
         LEFT JOIN res_country c ON c.id = e.pb_leave_country_id
             WHERE e.id = ANY(%%s)
        """ % (', '.join(cols), ', '.join(start)), [ids])
        rows = {r[0]: r for r in self.env.cr.fetchall()}
        return [rows[i] for i in ids if i in rows]

    def _rep_leaves(self, emp_ids, first, last, states=('validate',)):
        """``([(id, emp, kind, state, df, dt, days)], truncated)`` — one SQL
        read built from the ORM's own query (gotcha G22)."""
        if not emp_ids:
            return [], False
        Leave = self.env['hr.leave']
        Leave.flush_model(['employee_id', 'holiday_status_id', 'state', 'request_date_from',
                           'request_date_to', 'number_of_days'])
        query = Leave._search([('employee_id', 'in', list(emp_ids)), ('state', 'in', list(states)),
                               ('request_date_from', '<=', last), ('request_date_to', '>=', first)],
                              order='request_date_from, id', limit=_LEAVE_CAP + 1)
        self.env.cr.execute(query.select(
            '"hr_leave"."id"', '"hr_leave"."employee_id"', '"hr_leave"."holiday_status_id"',
            '"hr_leave"."state"', '"hr_leave"."request_date_from"', '"hr_leave"."request_date_to"',
            '"hr_leave"."number_of_days"'))
        raw = self.env.cr.fetchall()
        return raw[:_LEAVE_CAP], len(raw) > _LEAVE_CAP

    def _rep_main_kinds(self, people):
        """``{country code: kind}`` — the kind each country's "annual" line
        is about: its leave-policy annual kind, else its first counted kind
        (the main kind of Balances)."""
        out = {}
        for code in {p[2] or '' for p in people}:
            key = code or 'NONE'
            dom = self._emp_base_domain() + self._scope_emp_domain({'country': key})
            kinds = self._rep_counted(self._country_kinds(key, dom))
            annual = kinds.filtered(lambda t: getattr(t, 'pb_policy_category', False) == 'annual')
            out[code] = annual[:1] or kinds[:1]
        return out

    # ================================================================ at risk (A3)
    def _rep_at_risk(self, emp_ids, kinds, today, balances=None):
        """People with days that REALLY run out by the cut-off, and,
        separately, people above a carry-over WARNING (no real loss).
        Returns ``(cutoff, lose, warn)``: ``lose`` = ``[{emp, kind, left,
        lose, date, carry}]`` (days), ``warn`` = ``[{emp, kind, left, cap}]``."""
        Watch = self.env['pb.timeoff.carry.watch']
        cutoff = Watch._cutoff_for(today)
        if not emp_ids or not kinds:
            return cutoff, [], []
        horizon = max(1, (cutoff - today).days)
        expiring = {k: v for k, v in self._pb_expiring(emp_ids, kinds, today, horizon).items()
                    if fields.Date.to_date(v['date']) <= cutoff}
        if balances is None:
            balances = self._pb_balance_numbers(emp_ids, kinds.ids, today=today)
        Emp = self.env['hr.employee']
        lose = []
        by_kind = {k.id: k for k in kinds}
        policy_pairs = [key for key, exp in expiring.items()
                        if getattr(by_kind[key[1]], 'pb_policy_category', False) == 'annual'
                        and fields.Date.to_date(exp['date']) == cutoff]
        carries = {}
        if policy_pairs:
            for emp in Emp.browse(list({k[0] for k in policy_pairs})):
                policy = emp._pb_policy_for_date(cutoff + timedelta(days=1)) \
                    if hasattr(emp, '_pb_policy_for_date') else False
                if not policy:
                    continue
                try:
                    start = policy._carry_start(emp)
                    carries[emp.id] = policy._carry_limit(cutoff.year + 1 - start.year if start else 0)
                except Exception:  # noqa: BLE001 — no joining date: the carry is not knowable
                    continue
        for (eid, kid), exp in expiring.items():
            days = exp['days']
            carry = None
            if (eid, kid) in policy_pairs and eid in carries:
                carry = carries[eid]
                days = max(0.0, days - carry)
            if days <= 0.004:
                continue
            left = (balances.get((eid, kid)) or {}).get('balance', 0.0)
            lose.append({'emp': eid, 'kind': kid, 'left': _r(left, 2), 'lose': _r(days, 2),
                         'date': fields.Date.to_date(exp['date']), 'carry': carry})
        real = {(x['emp'], x['kind']) for x in lose}
        warn = []
        caps = {k.id: k.pb_carry_cap_days for k in kinds if (k.pb_carry_cap_days or 0) > 0}
        if caps:
            for (eid, kid), n in balances.items():
                cap = caps.get(kid)
                if cap and (eid, kid) not in real and n.get('balance', 0.0) >= cap:
                    warn.append({'emp': eid, 'kind': kid, 'left': _r(n['balance'], 2), 'cap': cap})
        lose.sort(key=lambda x: (-x['lose'], x['emp']))
        warn.sort(key=lambda x: (-x['left'], x['emp']))
        return cutoff, lose, warn

    @api.model
    def get_expiring_total(self, scope=None):
        """Overview's fourth quiet number: days that will expire by the
        cut-off (the same figure as Reports)."""
        self._require_officer()
        su = self.sudo()
        today = fields.Date.context_today(self)
        ids = su._cal_scope_people(scope)
        kinds = su._rep_counted(su._rep_kinds())
        cutoff, lose, _warn = su._rep_at_risk(ids, kinds, today)
        return {'days': _r(sum(x['lose'] for x in lose), 2), 'people': len({x['emp'] for x in lose}),
                'cutoff': fields.Date.to_string(cutoff), 'cutoff_label': su._fmt(cutoff, True)}

    # ================================================================ the tab
    @api.model
    def get_reports(self, scope=None, year=False):
        self._require_officer()
        user = self.env.user
        money = user.has_group('base.group_system') or user.has_group('om_hr_payroll.group_hr_payroll_manager')
        return self.sudo()._reports(scope, year, money)

    def _reports(self, scope, year, money=False):
        today = fields.Date.context_today(self)
        y, current = self._year_arg(year, today)
        first, last = self._leave_year_bounds(y)
        is_current = y == current
        head = {'year': y, 'current_year': current, 'min_year': current - 3, 'is_current': is_current,
                'year_label': self._year_label(y), 'can_see_money': bool(money)}
        people = self._rep_people(scope)
        if not people:
            return dict(head, empty=True)
        emp_ids = [p[0] for p in people]
        kinds = self._rep_kinds()
        counted = self._rep_counted(kinds)
        counted_ids = set(counted.ids)
        kind_by = {k.id: k for k in kinds}
        dept_of = {p[0]: p[1] or 0 for p in people}

        # ---- the year's approved leave, one read
        leaves, truncated = self._rep_leaves(emp_ids, first, last)
        taken = booked = 0.0
        dept = defaultdict(lambda: {'taken': 0.0, 'booked': 0.0, 'left': 0.0})
        by_kind = defaultdict(float)
        for _lid, eid, kid, _st, df, dt, days in leaves:
            days = days or 0.0
            if not df or df < first or df > last:
                continue
            by_kind[kid] += days
            if kid not in counted_ids:
                continue
            d = dept[dept_of.get(eid, 0)]
            if df <= today:
                taken += days
                d['taken'] += days
            else:
                booked += days
                d['booked'] += days

        # ---- what is left now (counted kinds)
        balances = self._pb_balance_numbers(emp_ids, counted.ids, today=today) if counted else {}
        left = 0.0
        for (eid, _kid), n in balances.items():
            v = max(0.0, n.get('balance', 0.0))
            left += v
            dept[dept_of.get(eid, 0)]['left'] += v

        # ---- days that will expire by the cut-off (real rules only)
        cutoff, lose, warn = self._rep_at_risk(emp_ids, counted, today, balances=balances)
        lose_days = sum(x['lose'] for x in lose)

        used_base = taken + booked + left
        figures = {
            'taken': _r(taken, 1), 'booked': _r(booked, 1), 'left': _r(left, 1),
            'used_pct': int(round((taken + booked) / used_base * 100)) if used_base > 0 else 0,
            'expire': _r(lose_days, 1), 'cutoff_label': self._fmt(cutoff, True),
            'cutoff': fields.Date.to_string(cutoff),
        }

        # ---- by department
        names = {d.id: d.display_name for d in self.env['hr.department'].browse(
            [k for k in dept if k])}
        dept_rows = []
        for did, v in dept.items():
            tot = v['taken'] + v['booked'] + v['left']
            if tot <= 0.004:
                continue
            dept_rows.append({'id': did, 'name': names.get(did) or _('No department'),
                              'taken': _r(v['taken'], 1), 'booked': _r(v['booked'], 1),
                              'left': _r(v['left'], 1), 'total': _r(tot, 1),
                              'pct': int(round((v['taken'] + v['booked']) / tot * 100))})
        dept_rows.sort(key=lambda r: (r['id'] == 0, (r['name'] or '').lower()))

        # ---- month by month (each leave split over the days it counts, L14)
        months = self._rep_months(leaves, emp_ids, first, last, today)
        months['truncated'] = truncated

        # ---- by kind
        kind_rows = [{'id': kid, 'name': kind_by[kid].name if kid in kind_by else '',
                      'color': _COLOR_HEX.get(int(kind_by[kid].color or 0), _COLOR_HEX[0])
                      if kid in kind_by else _COLOR_HEX[0], 'days': _r(v, 1)}
                     for kid, v in by_kind.items() if v > 0.004]
        kind_rows.sort(key=lambda r: (-r['days'], r['name']))

        out = dict(head, empty=False, people=len(emp_ids), figures=figures, departments=dept_rows,
                   months=months, kinds=kind_rows)
        out['at_risk'] = self._rep_list_risk(lose, warn, kind_by, cutoff)
        out['no_break'] = self._rep_no_break(people, today)
        if money:
            out['money'] = self._rep_money(people, today)
        return out

    def _rep_months(self, leaves, emp_ids, first, last, today):
        """Twelve columns for the leave year: each approved request's days
        spread over the days it counts (working days of the person's own
        calendar, no holiday there — the calendar tab's rule), so a leave
        across two months is split; days after today are "booked"."""
        cols = []
        d = first
        while d <= last and len(cols) < 12:
            cols.append((d.year, d.month))
            d = (d.replace(day=1) + timedelta(days=32)).replace(day=1)
        idx = {ym: i for i, ym in enumerate(cols)}
        past = [0.0] * len(cols)
        future = [0.0] * len(cols)
        if leaves:
            lo, hi = first - timedelta(days=31), last + timedelta(days=31)
            places = self._cal_emp_calendars({r[1] for r in leaves})
            working = self._cal_working({p[0] for p in places.values()}, lo, hi)
            holidays = self._cal_holidays(set(places.values()), lo, hi)
            for _lid, eid, _kid, _st, df, dt, days in leaves:
                if not df:
                    continue
                dt = dt or df
                place = places.get(eid, (0, 0))
                work = working.get(place[0], set())
                hol = holidays.get(place, {})
                counted_days = []
                day = max(df, lo)
                while day <= min(dt, hi):
                    if day in work and not hol.get(day):
                        counted_days.append(day)
                    day += timedelta(days=1)
                days = days or 0.0
                if not counted_days:
                    counted_days = [df]
                share = days / len(counted_days)
                for day in counted_days:
                    i = idx.get((day.year, day.month))
                    if i is None or day < first or day > last:
                        continue
                    if day > today:
                        future[i] += share
                    else:
                        past[i] += share
        out = []
        for i, (yy, mm) in enumerate(cols):
            month = date(yy, mm, 1)
            out.append({'key': '%04d-%02d' % (yy, mm),
                        'label': format_date(self.env, month, date_format='MMM'),
                        'long': format_date(self.env, month, date_format='MMMM y'),
                        'taken': _r(past[i], 1), 'booked': _r(future[i], 1),
                        'total': _r(past[i] + future[i], 1)})
        return {'columns': out, 'max': max([c['total'] for c in out] + [0])}

    def _rep_list_risk(self, lose, warn, kind_by, cutoff):
        Emp = self.env['hr.employee']
        Log = self.env['pb.timeoff.carry.log']
        shown_lose = lose[:_LIST_CAP]
        shown_warn = warn[:_LIST_CAP]
        ids = list({x['emp'] for x in shown_lose + shown_warn})
        cards = {e.id: self._emp_card(e) for e in Emp.browse(ids)}
        logs = {}
        if ids:
            for row in Log.search([('employee_id', 'in', ids), ('cutoff_year', '=', cutoff.year)]):
                logs[(row.employee_id.id, row.leave_type_id.id)] = row.warned_on

        def reminded(eid, kid):
            when = logs.get((eid, kid))
            if not when:
                return False
            return _('Reminded on %s', self._fmt(fields.Datetime.context_timestamp(self, when).date(), True))

        def kname(kid):
            return kind_by[kid].name if kid in kind_by else ''
        rows = []
        for x in shown_lose:
            when = self._fmt(x['date'], True)
            if x['carry'] is not None:
                line = _('%(left)s days of %(kind)s left. Only %(carry)s carry over, so %(lose)s will be '
                         'lost on %(date)s.', left=self._num(x['left']), kind=kname(x['kind']),
                         carry=self._num(x['carry']), lose=self._num(x['lose']), date=when)
            else:
                line = _('%(left)s days of %(kind)s left. %(lose)s will run out on %(date)s if not used.',
                         left=self._num(x['left']), kind=kname(x['kind']), lose=self._num(x['lose']),
                         date=when)
            rows.append({'employee': cards.get(x['emp']) or {}, 'kind_id': x['kind'], 'line': line,
                         'lose': x['lose'], 'reminded': reminded(x['emp'], x['kind'])})
        warn_rows = []
        for x in shown_warn:
            line = _('%(left)s days of %(kind)s left, above the carry-over warning of %(cap)s days.',
                     left=self._num(x['left']), kind=kname(x['kind']), cap=self._num(x['cap']))
            warn_rows.append({'employee': cards.get(x['emp']) or {}, 'kind_id': x['kind'], 'line': line,
                              'reminded': reminded(x['emp'], x['kind'])})
        return {'people': len({x['emp'] for x in lose}), 'rows': rows, 'more': max(0, len(lose) - _LIST_CAP),
                'warn': warn_rows, 'warn_people': len({x['emp'] for x in warn}),
                'warn_more': max(0, len(warn) - _LIST_CAP), 'cutoff_label': self._fmt(cutoff, True)}

    def _rep_no_break(self, people, today):
        """Active people with no approved day off in the last 75 days,
        nothing booked or waiting, and at least 4 days of their main kind
        left. Joiners with less than 75 days of service are left out."""
        since = today - timedelta(days=_BREAK_DAYS)
        pool = [p for p in people if not p[3] or p[3] <= since]
        if not pool:
            return {'rows': [], 'people': 0, 'more': 0}
        ids = [p[0] for p in pool]
        Leave = self.env['hr.leave']
        Leave.flush_model(['employee_id', 'state', 'request_date_from', 'request_date_to'])
        self.env.cr.execute("""
            SELECT employee_id,
                   MAX(LEAST(request_date_to, %s)) FILTER (WHERE state = 'validate' AND request_date_from <= %s),
                   BOOL_OR((state = 'validate' AND request_date_from > %s) OR state IN ('confirm', 'validate1'))
              FROM hr_leave
             WHERE employee_id = ANY(%s) AND state IN ('validate', 'confirm', 'validate1')
          GROUP BY employee_id
        """, [today, today, today, ids])
        last_off, planned = {}, set()
        for eid, last, plan in self.env.cr.fetchall():
            if last:
                last_off[eid] = last
            if plan:
                planned.add(eid)
        mains = self._rep_main_kinds(pool)
        main_ids = {k.id for k in mains.values() if k}
        balances = self._pb_balance_numbers(ids, list(main_ids), today=today) if main_ids else {}
        cand = []
        for eid, _dept, code, _start in pool:
            if eid in planned:
                continue
            last = last_off.get(eid)
            if last and last >= since:
                continue
            kind = mains.get(code or '')
            if not kind:
                continue
            left = (balances.get((eid, kind.id)) or {}).get('balance', 0.0)
            if left < _BREAK_LEFT:
                continue
            cand.append((last or date.min, eid, kind, left, last))
        cand.sort(key=lambda x: (x[0], x[1]))
        shown = cand[:_LIST_CAP]
        cards = {e.id: self._emp_card(e) for e in self.env['hr.employee'].browse([c[1] for c in shown])}
        rows = []
        for _k, eid, kind, left, last in shown:
            if last:
                first_part = _('No day off since %s.', self._fmt(last, True))
            else:
                first_part = _('No day off on record.')
            line = _('%(first)s Nothing booked. %(left)s days of %(kind)s left.', first=first_part,
                     left=self._num(left), kind=kind.name)
            rows.append({'employee': cards.get(eid) or {}, 'line': line, 'kind_id': kind.id})
        return {'rows': rows, 'people': len(cand), 'more': max(0, len(cand) - _LIST_CAP)}

    def _rep_money(self, people, today):
        """Value of annual leave not yet taken, per country of work and
        contract currency (never added across currencies)."""
        if 'hr.contract' not in self.env:
            return {'rows': [], 'available': False}
        mains = self._rep_main_kinds(people)
        by_country = defaultdict(list)
        for p in people:
            by_country[p[2] or ''].append(p[0])
        all_ids = [p[0] for p in people]
        Contract = self.env['hr.contract'].sudo()
        dom = [('employee_id', 'in', all_ids), ('state', '=', 'open')]
        contracts = Contract.search(dom, order='date_start desc, id desc')
        running = {}
        for c in contracts:
            running.setdefault(c.employee_id.id, c)
        main_ids = {k.id for k in mains.values() if k}
        balances = self._pb_balance_numbers(all_ids, list(main_ids), today=today) if main_ids else {}
        countries = {c.code: c for c in self.env['res.country'].search(
            [('code', 'in', [c for c in by_country if c])])}
        rows = []
        for code, ids in sorted(by_country.items()):
            kind = mains.get(code)
            if not kind:
                continue
            groups = defaultdict(lambda: {'value': 0.0, 'days': 0.0, 'people': 0, 'divisors': set()})
            missing = 0
            for eid in ids:
                left = max(0.0, (balances.get((eid, kind.id)) or {}).get('balance', 0.0))
                c = running.get(eid)
                if not c:
                    missing += 1
                    continue
                if left <= 0:
                    continue
                cur = c.currency_id
                divisor = _DEFAULT_DIVISOR
                struct = c.struct_id if 'struct_id' in c._fields else False
                if struct and 'working_days_per_month' in struct._fields and struct.working_days_per_month:
                    divisor = struct.working_days_per_month
                g = groups[cur.id]
                g['cur'] = cur
                g['value'] += left * (c.wage or 0.0) / divisor
                g['days'] += left
                g['people'] += 1
                g['divisors'].add(round(divisor, 2))
            country = countries.get(code)
            for _cid, g in sorted(groups.items(), key=lambda kv: kv[1]['cur'].name or ''):
                divs = sorted(g['divisors'])
                rows.append({
                    'code': code or '–', 'name': country.name if country else _('No country set'),
                    'kind': kind.name, 'currency': g['cur'].name or '',
                    'value': round(g['value'], 2),
                    'value_label': formatLang(self.env, g['value'], currency_obj=g['cur'], digits=0),
                    'days': _r(g['days'], 1), 'people': g['people'],
                    'divisor': self._num(divs[0]) if len(divs) == 1 else '',
                })
            if missing:
                rows.append({'code': code or '–', 'name': country.name if country else _('No country set'),
                             'kind': kind.name, 'missing': missing})
        values = [r for r in rows if 'value' in r]
        divs = {r['divisor'] for r in values}
        if len(divs) == 1 and '' not in divs:
            note = _('A day is valued at monthly pay ÷ %s.', divs.pop())
        else:
            note = _('A day is valued at monthly pay ÷ the pay structure\'s working days a month (22 where '
                     'none is set).')
        return {'rows': rows, 'available': True, 'divisor_note': note}

    # ================================================================ remind
    @api.model
    def remind_carry(self, employee_id, type_id):
        """"Remind" on the cut-off list: the carry watch's own warning to the
        person and their manager, logged once per cut-off year."""
        self._require_officer()
        su = self.sudo()
        try:
            emp = su.env['hr.employee'].browse(int(employee_id)).exists()
            lt = su.env['hr.leave.type'].browse(int(type_id)).exists()
        except (TypeError, ValueError):
            emp, lt = su.env['hr.employee'], su.env['hr.leave.type']
        if not emp or not lt:
            raise UserError(_('This person or kind of leave could not be found.'))
        if emp.company_id.id not in su._co_ids():
            raise AccessError(_('This person works for a company you are not working in.'))
        today = fields.Date.context_today(self)
        Watch = su.env['pb.timeoff.carry.watch']
        cutoff = Watch._cutoff_for(today)
        Log = su.env['pb.timeoff.carry.log']
        done = Log.search([('employee_id', '=', emp.id), ('leave_type_id', '=', lt.id),
                           ('cutoff_year', '=', cutoff.year)], limit=1)
        if done:
            raise UserError(_('%(name)s was already reminded on %(date)s.', name=emp.name,
                              date=su._fmt(fields.Datetime.context_timestamp(self, done.warned_on).date(), True)))
        n = su._pb_balance_numbers([emp.id], [lt.id], today=today).get((emp.id, lt.id)) or {}
        left = n.get('balance', 0.0)
        if left <= 0:
            raise UserError(_('%s has no days of this kind left, so there is nothing to remind about.', emp.name))
        if not Watch._warn(emp, lt, left, lt.pb_carry_cap_days or 0.0, cutoff, emp.company_id):
            raise UserError(_('The reminder could not be sent. Try again later.'))
        return {'ok': True, 'reminded': _('Reminded on %s', su._fmt(today, True)),
                'message': _('Reminder sent to %s.', emp.name)}

    # ================================================================ download
    @api.model
    def download_reports(self, scope=None, year=False):
        """One workbook, one sheet per card (the money sheet only for people
        who can see pay)."""
        data = self.get_reports(scope=scope, year=year)
        if data.get('empty'):
            return {'ok': False, 'msg': _('Nobody matches, so there is nothing to download.')}
        f = data['figures']
        sheets = [(_('Figures'), [{'key': 'what', 'label': _('Figure')}, {'key': 'v', 'label': _('Days')}], [
            {'what': _('Days taken in %s', data['year_label']), 'v': f['taken']},
            {'what': _('Days booked, still to come'), 'v': f['booked']},
            {'what': _('Days left to take'), 'v': f['left']},
            {'what': _('Share of this year\'s leave used or booked (%)'), 'v': f['used_pct']},
            {'what': _('Days that will expire by %s', f['cutoff_label']), 'v': f['expire']},
        ], ['what', 'v'])]
        sheets.append((_('By department'), [
            {'key': 'name', 'label': _('Department')}, {'key': 'taken', 'label': _('Taken')},
            {'key': 'booked', 'label': _('Booked')}, {'key': 'left', 'label': _('Left')},
            {'key': 'pct', 'label': _('% used')}], data['departments'],
            ['name', 'taken', 'booked', 'left', 'pct']))
        sheets.append((_('Month by month'), [
            {'key': 'long', 'label': _('Month')}, {'key': 'taken', 'label': _('Taken')},
            {'key': 'booked', 'label': _('Booked')}, {'key': 'total', 'label': _('Total')}],
            data['months']['columns'], ['long', 'taken', 'booked', 'total']))
        sheets.append((_('By kind of leave'), [
            {'key': 'name', 'label': _('Kind of leave')}, {'key': 'days', 'label': _('Days')}],
            data['kinds'], ['name', 'days']))
        if data.get('money'):
            money_rows = [{'country': r['name'], 'kind': r['kind'], 'currency': r.get('currency', ''),
                           'value': r.get('value'), 'days': r.get('days'), 'people': r.get('people'),
                           'missing': r.get('missing')} for r in data['money']['rows']]
            sheets.append((_('Value not yet taken'), [
                {'key': 'country', 'label': _('Country of work')}, {'key': 'kind', 'label': _('Kind of leave')},
                {'key': 'currency', 'label': _('Currency')}, {'key': 'value', 'label': _('Value')},
                {'key': 'days', 'label': _('Days')}, {'key': 'people', 'label': _('People')},
                {'key': 'missing', 'label': _('People without a contract')}], money_rows,
                ['country', 'kind', 'currency', 'value', 'days', 'people', 'missing']))
        risk = data['at_risk']
        sheets.append((_('Days to use'), [
            {'key': 'name', 'label': _('Employee')}, {'key': 'line', 'label': _('What')}],
            [{'name': r['employee'].get('name', ''), 'line': r['line']} for r in risk['rows'] + risk['warn']],
            ['name', 'line']))
        sheets.append((_('No break lately'), [
            {'key': 'name', 'label': _('Employee')}, {'key': 'line', 'label': _('What')}],
            [{'name': r['employee'].get('name', ''), 'line': r['line']} for r in data['no_break']['rows']],
            ['name', 'line']))
        try:
            blob = _xlsx_book(sheets)
        except ImportError:
            return {'ok': False, 'msg': _('Spreadsheets cannot be written here yet.')}
        from odoo.addons.pb_filter_kit.models.filter_mixin import XLSX_MIME
        day = fields.Date.to_string(fields.Date.context_today(self))
        code = (self._scope_norm(scope)['country'] or 'all').lower()
        return {'ok': True, 'file_b64': base64.b64encode(blob).decode('ascii'),
                'filename': 'leave-reports-%s-%s-%s.xlsx' % (code, data['year'], day),
                'mimetype': XLSX_MIME, 'sheets': len(sheets)}
