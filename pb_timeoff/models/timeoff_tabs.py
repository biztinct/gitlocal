# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P1 — the tabs of TIME OFF: the shared line, Balances by country of
work, the person panel and the balances download.

Doctrine (unchanged from ``pb_timeoff.py``): every reader passes
``_require_officer`` as the REAL user, then reads sudo, always inside
``env.companies``. Nothing here writes a leave or an allocation.

One balance truth (ledger R9): ``_pb_balance_numbers`` stays the authority for
"left". Every new number on these screens comes from ``_pb_ledger_numbers``,
which only SPLITS the old numbers (taken to date / booked / waiting) and never
invents a second formula.
"""

from collections import defaultdict
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import format_date

from .pb_timeoff import _COLOR_HEX, _QUEUE_STATES

#: Rows per Balances page (the mock-up's page size).
_TAB_PAGE = 40
#: "Has days that expire" looks this far ahead.
_EXPIRY_HORIZON = 90
#: Employees per stock `_get_consumed_leaves` call (carry_watch's chunk).
_CHUNK = 200
#: Most rows in one download (the filter kit's cap).
_DOWNLOAD_CAP = 10000
#: The scope's code for people whose country of work is unknown.
_NO_COUNTRY = 'NONE'
_CHIPS = ('low', 'waiting', 'expiring', 'above_warning', 'none')
_SORTS = ('name', 'least', 'most')


def _r(value, nd=4):
    return round(float(value or 0.0), nd)


class HrEmployeeLeaveCountry(models.Model):
    """The country an employee works in, for leave — stored so that a list of
    4,500 people can be filtered by it (ruling A2). Same order as
    ``pb.timeoff._emp_country``: absence policy country → payroll country →
    company country."""
    _inherit = 'hr.employee'

    pb_leave_country_id = fields.Many2one(
        'res.country', string='Country of work (leave)',
        compute='_compute_pb_leave_country_id', store=True, index=True,
        compute_sudo=True)

    def _pb_leave_country_depends(self):
        deps = ['pb_leave_policy_id.country_id', 'company_id.country_id']
        # `payroll_country` belongs to pb_hr_payroll_base, which pb_timeoff
        # does not depend on: depend on it only where it exists
        if 'payroll_country' in self._fields:
            deps.append('payroll_country')
        return deps

    @api.depends(lambda self: self._pb_leave_country_depends())
    def _compute_pb_leave_country_id(self):
        has_payroll = 'payroll_country' in self._fields
        codes = set()
        if has_payroll:
            codes = {e.payroll_country for e in self if e.payroll_country}
        by_code = {}
        if codes:
            for c in self.env['res.country'].sudo().search([('code', 'in', list(codes))]):
                by_code[c.code] = c
        Country = self.env['res.country']
        for emp in self:
            policy = emp.sudo().pb_leave_policy_id
            if policy.country_id:
                emp.pb_leave_country_id = policy.country_id
            elif has_payroll and emp.payroll_country and emp.payroll_country in by_code:
                emp.pb_leave_country_id = by_code[emp.payroll_country]
            else:
                emp.pb_leave_country_id = emp.company_id.country_id or Country

    def _pb_leave_country_source(self):
        """'policy' | 'payroll' | 'company' | '' — where the country came from
        (the person panel says so when it fell through to the company, L6)."""
        self.ensure_one()
        if self.sudo().pb_leave_policy_id.country_id:
            return 'policy'
        if 'payroll_country' in self._fields and self.payroll_country:
            return 'payroll'
        return 'company' if self.company_id.country_id else ''


class PbTimeoffTabs(models.AbstractModel):
    _inherit = 'pb.timeoff'

    # ================================================================ scope
    @api.model
    def _scope_norm(self, scope):
        s = scope if isinstance(scope, dict) else {}
        country = str(s.get('country') or '').strip().upper()[:8]
        try:
            dept = int(s.get('department_id') or 0)
        except (TypeError, ValueError):
            dept = 0
        q = str(s.get('q') or '').strip()[:80]
        # TIMEOFF2 P5 (ruling A10): only the people whose country of work is
        # taken from their company (no policy country, no payroll country)
        no_cow = bool(s.get('no_cow'))
        return {'country': country, 'department_id': dept, 'q': q, 'no_cow': no_cow}

    @api.model
    def _scope_emp_domain(self, scope, prefix=''):
        """The shared line as a domain on hr.employee (``prefix`` =
        'employee_id.' for a domain on hr.leave). Empty scope → []."""
        s = self._scope_norm(scope)
        dom = []
        if s['country'] == _NO_COUNTRY:
            dom.append((prefix + 'pb_leave_country_id', '=', False))
        elif s['country']:
            country = self.env['res.country'].sudo().search(
                [('code', '=', s['country'])], limit=1)
            dom.append((prefix + 'pb_leave_country_id', '=', country.id or 0))
        if s['department_id']:
            depts = self.env['hr.department'].sudo().with_context(active_test=False).search(
                [('id', 'child_of', s['department_id'])])
            dom.append((prefix + 'department_id', 'in', depts.ids or [0]))
        if s['q']:
            dom.append((prefix + 'name', 'ilike', s['q']))
        if s['no_cow']:
            dom += self._no_cow_domain(prefix)
        return dom

    @api.model
    def _no_cow_domain(self, prefix=''):
        """People whose country of work falls back to their company's
        (ruling A10): no absence-policy country and no payroll country."""
        Emp = self.env['hr.employee']
        dom = ['|', (prefix + 'pb_leave_policy_id', '=', False),
               (prefix + 'pb_leave_policy_id.country_id', '=', False)]
        if 'payroll_country' in Emp._fields:
            dom.append((prefix + 'payroll_country', '=', False))
        return dom

    @api.model
    def _scope_leave_domain(self, scope):
        return self._scope_emp_domain(scope, prefix='employee_id.') if scope else []

    def _emp_base_domain(self):
        return [('active', '=', True), ('company_id', 'in', self._co_ids())]

    @api.model
    def get_scope(self):
        """What the shared line offers: the countries of work that have people
        (with head-count and kinds of leave), the departments, a default
        country, and what this reader may do."""
        self._require_officer()
        su = self.sudo()
        Emp = su.env['hr.employee']
        base = su._emp_base_domain()
        countries = []
        # TIMEOFF2 P5 (ruling A10): per country, how many people have no
        # Country of Work of their own (their company's country is used)
        fallback = {}
        if 'payroll_country' in Emp._fields:
            fallback = {(c.code if c else _NO_COUNTRY): n for c, n in Emp._read_group(
                base + su._no_cow_domain(), ['pb_leave_country_id'], ['__count'])}
        for country, count in Emp._read_group(base, ['pb_leave_country_id'], ['__count']):
            code = country.code if country else _NO_COUNTRY
            dom = base + su._scope_emp_domain({'country': code})
            countries.append({
                'code': code,
                'name': country.name if country else _('No country set'),
                'people': count,
                'kinds': len(su._country_kinds(code, dom)),
                'from_company': fallback.get(code, 0),
            })
        countries.sort(key=lambda c: (c['code'] == _NO_COUNTRY, (c['name'] or '').lower()))
        departments = []
        for dept, count in Emp._read_group(base, ['department_id'], ['__count']):
            if dept:
                departments.append({'id': dept.id, 'name': dept.display_name, 'people': count})
        departments.sort(key=lambda d: (d['name'] or '').lower())
        real = [c for c in countries if c['code'] != _NO_COUNTRY]
        user = self.env.user
        return {
            'countries': countries,
            'departments': departments,
            'default_country': countries[0]['code'] if len(countries) == 1 else '',
            'single': len(countries) == 1,
            'many': len(real) > 1,
            'flags': {
                'can_change_balance': user.has_group('hr_holidays.group_hr_holidays_user'),
                'can_see_money': user.has_group('base.group_system')
                or user.has_group('om_hr_payroll.group_hr_payroll_manager'),
            },
        }

    @api.model
    def get_overview(self, month=False, scope=None, with_heatmap=True):
        """The Overview tab: the board WITHOUT the balance grid (now its own
        tab), narrowed by the shared line. ``get_board`` is untouched (R7).

        TIMEOFF2 P3: the heatmap moved to Leave calendar › By department
        (``get_calendar_heatmap``); the page asks with ``with_heatmap=False``
        and gets an empty one. Called as before, the answer is unchanged."""
        self._require_officer()
        su = self.sudo()
        first, last = su._month_bounds(month)
        extra = su._scope_leave_domain(scope)
        return {
            'month': first.strftime('%Y-%m'),
            'month_label': format_date(self.env, first, date_format='MMMM y'),
            'kpis': su._kpis(extra=extra),
            'heatmap': su._heatmap(first, last, extra=extra) if with_heatmap
            else {'days': [], 'rows': [], 'max': 0, 'truncated': False},
            'leave_types': su._apply_types(),
        }

    # ================================================================ kinds
    def _kinds_for_country(self, code):
        """Active kinds of these companies (or shared) that are for ``code`` or
        for every country, in sequence order."""
        co_ids = self._co_ids()
        types = self.env['hr.leave.type'].search(
            ['|', ('company_id', '=', False), ('company_id', 'in', co_ids)],
            order='sequence, id')
        ok = ('',) if code == _NO_COUNTRY else (code, '')
        return types.filtered(lambda t: self._type_country(t) in ok)

    def _country_kinds(self, code, emp_domain, today=None):
        """The columns of Balances for one country: kinds that need an
        allocation first (a country's own always; a shared one only when
        somebody of that country has days of it), then kinds that need none
        but were approved this year among those people."""
        today = today or fields.Date.context_today(self)
        LT = self.env['hr.leave.type']
        mine = self._kinds_for_country(code)
        if not mine:
            return LT
        Alloc = self.env['hr.leave.allocation']
        Leave = self.env['hr.leave']
        who = [('employee_id', 'any', emp_domain)]
        shared = mine.filtered(lambda t: t.requires_allocation and not self._type_country(t))
        used = set()
        if shared:
            used |= {lt.id for lt, _n in Alloc._read_group(
                who + [('state', '=', 'validate'), ('holiday_status_id', 'in', shared.ids)],
                ['holiday_status_id'], ['__count'])}
            rest = shared.filtered(lambda t: t.id not in used)
            if rest:
                used |= {lt.id for lt, _n in Leave._read_group(
                    who + [('state', 'in', ('confirm', 'validate1', 'validate')),
                           ('holiday_status_id', 'in', rest.ids)],
                    ['holiday_status_id'], ['__count'])}
        free = mine.filtered(lambda t: not t.requires_allocation)
        free_used = set()
        if free:
            free_used = {lt.id for lt, _n in Leave._read_group(
                who + [('state', '=', 'validate'), ('holiday_status_id', 'in', free.ids),
                       ('request_date_from', '>=', date(today.year, 1, 1)),
                       ('request_date_from', '<=', date(today.year, 12, 31))],
                ['holiday_status_id'], ['__count'])}
        alloc = mine.filtered(
            lambda t: t.requires_allocation and (self._type_country(t) or t.id in used))
        return alloc + free.filtered(lambda t: t.id in free_used)

    def _days_label(self, lt, code):
        """'N days a year' where knowable, else ''. 'not counted' is the
        client's for kinds without an allocation."""
        if not lt.requires_allocation:
            return ''
        per_year = lt['pb_ls_days_per_year'] if 'pb_ls_days_per_year' in lt._fields else 0
        if per_year:
            return _('%s days a year', self._num(per_year))
        if getattr(lt, 'pb_policy_category', False) == 'annual' and code and code != _NO_COUNTRY:
            editions = self.env['pb.leave.policy.edition'].search([
                ('company_id', 'in', self._co_ids()), ('state', '=', 'published'),
                ('country_id.code', '=', code)])
            values = set(editions.mapped('annual_days'))
            if len(values) == 1:
                return _('%s days a year', self._num(values.pop()))
        return ''

    @staticmethod
    def _num(n):
        n = round(float(n or 0.0), 1)
        return ('%d' % n) if n == int(n) else ('%.1f' % n)

    def _type_head(self, lt, code):
        return {
            'id': lt.id,
            'name': lt.name,
            'color': _COLOR_HEX.get(int(lt.color or 0), _COLOR_HEX[0]),
            'counted': bool(lt.requires_allocation),
            'unit': 'hour' if lt.request_unit == 'hour' else 'day',
            'days_label': self._days_label(lt, code),
        }

    # ================================================================ the one method
    @api.model
    def _pb_ledger_numbers(self, emp_ids, type_ids, today=None, with_expiry=False,
                           horizon=None):
        """``{(employee_id, type_id): {given, taken, booked, waiting, left,
        left_if_waiting, expiring, unit}}`` (days; sudo read — the caller has
        gated).

        Arithmetic (R9, ledger B3). ``_pb_balance_numbers`` gives, per pair,
        ``allocated`` and ``taken`` NET of the parts that ran out, and
        ``balance = allocated − taken``. Here:

        * ``left``  = that ``balance`` (the authority, unchanged);
        * ``given`` = that ``allocated``;
        * ``booked`` = approved leave starting AFTER today, capped at the old
          ``taken`` (a leave charged to an allocation that ran out is always
          in the past — core only charges inside the validity window — so the
          expired part is netted off the past, never off the future);
        * ``taken`` = old ``taken`` − ``booked``.

        Hence ``taken + booked == old taken`` and ``given − taken − booked ==
        left`` exactly. ``waiting`` = confirm + second approval (no effect on
        ``left``). Kinds that need no allocation: ``given``/``left`` are None
        and ``taken`` is this calendar year's approved days to today.

        TIMEOFF2 P5: ``corrected`` = days taken away by HR that still count
        (balance corrections); ``given − taken − booked − corrected == left``.
        Without corrections it is 0 and every other number is unchanged.
        """
        today = today or fields.Date.context_today(self)
        emp_ids, type_ids = list(emp_ids or []), list(type_ids or [])
        if not emp_ids or not type_ids:
            return {}
        types = self.env['hr.leave.type'].sudo().browse(type_ids)
        alloc_types = types.filtered('requires_allocation')
        free_types = types - alloc_types
        base = self._pb_balance_numbers(emp_ids, alloc_types.ids, today=today) if alloc_types else {}
        Leave = self.env['hr.leave'].sudo()
        common = [('employee_id', 'in', emp_ids), ('holiday_status_id', 'in', type_ids)]

        def fold(domain):
            out = {}
            for emp, lt, days in Leave._read_group(
                    domain, ['employee_id', 'holiday_status_id'], ['number_of_days:sum']):
                out[(emp.id, lt.id)] = days or 0.0
            return out

        future = fold(common + [('state', '=', 'validate'), ('request_date_from', '>', today)])
        waiting = fold(common + [('state', 'in', _QUEUE_STATES)])
        for key, reserved in self._pb_next_year_reservations(emp_ids, type_ids, today).items():
            future[key] = future.get(key, 0) - reserved['booked']
            waiting[key] = waiting.get(key, 0) - reserved['waiting']
        free_taken = {}
        if free_types:
            free_taken = fold([('employee_id', 'in', emp_ids),
                               ('holiday_status_id', 'in', free_types.ids),
                               ('state', '=', 'validate'),
                               ('request_date_from', '>=', date(today.year, 1, 1)),
                               ('request_date_from', '<=', today)])
        alloc_ids = set(alloc_types.ids)
        units = {t.id: ('hour' if t.request_unit == 'hour' else 'day') for t in types}
        out = {}
        for key in set(base) | set(future) | set(waiting) | set(free_taken):
            _emp, type_id = key
            w = _r(waiting.get(key))
            if type_id in alloc_ids:
                b = base.get(key) or {'allocated': 0.0, 'taken': 0.0, 'balance': 0.0}
                old_taken = _r(b['taken'])
                booked = _r(min(future.get(key, 0.0), old_taken))
                taken = _r(old_taken - booked)
                given, left = _r(b['allocated']), _r(b['balance'])
                corrected = _r(b.get('corrected'))
                left_w = _r(left - w)
            else:
                given = left = left_w = None
                corrected = 0.0
                taken = _r(free_taken.get(key))
                booked = _r(future.get(key))
            out[key] = {'given': given, 'taken': taken, 'booked': booked, 'waiting': w,
                        'left': left, 'left_if_waiting': left_w, 'expiring': False,
                        'unit': units.get(type_id, 'day'), 'corrected': corrected}
        if with_expiry and alloc_types:
            for key, exp in self._pb_expiring(emp_ids, alloc_types, today, horizon).items():
                if key in out:
                    out[key]['expiring'] = exp
        return out

    def _pb_expiring(self, emp_ids, kinds, today, horizon=None):
        """``{(emp, type): {'date': iso, 'days': n}}`` — the next REAL expiry
        (ruling A3): stock's own closest expiry (an allocation's end date or
        an accrual plan's carry-over date), read through stock's helper.
        Only allocations that can expire are looked at; with ``horizon`` only
        those ending within that many days."""
        Alloc = self.env['hr.leave.allocation'].sudo()
        dom = [('employee_id', 'in', list(emp_ids)), ('holiday_status_id', 'in', kinds.ids),
               ('state', '=', 'validate')]
        if horizon:
            until = today + timedelta(days=horizon)
            dom += ['|', '&', ('date_to', '>=', today), ('date_to', '<=', until),
                    '&', ('allocation_type', '=', 'accrual'),
                    '&', ('carried_over_days_expiration_date', '>=', today),
                    ('carried_over_days_expiration_date', '<=', until)]
        else:
            dom += ['|', ('date_to', '>=', today), ('allocation_type', '=', 'accrual')]
        cands = Alloc.search(dom)
        if not cands:
            return {}
        out = {}
        emps = cands.employee_id
        lts = cands.holiday_status_id
        for i in range(0, len(emps), _CHUNK):
            chunk = emps[i:i + _CHUNK]
            consumed = chunk._get_consumed_leaves(lts, target_date=today)[0]
            for emp in chunk:
                for lt in lts:
                    data = consumed.get(emp, {}).get(lt, {})
                    live = self.env['hr.leave.allocation']
                    for alloc, vals in data.items():
                        if not alloc or alloc.date_from > today or (alloc.date_to and alloc.date_to < today):
                            continue
                        if (vals or {}).get('virtual_remaining_leaves', 0) > 0:
                            live |= alloc
                    if not live:
                        continue
                    if any(a.allocation_type == 'accrual' or a.accrual_plan_id for a in live):
                        when, count = lt._get_closest_expiring_leaves_date_and_count(live, data, today)
                    else:
                        # plain allocations: stock's answer is the nearest end
                        # date and what is left on the allocations ending then
                        # (no carry-over date, no accrual) — without stock's
                        # per-allocation accrual simulation
                        ends = sorted({a.date_to for a in live if a.date_to})
                        when = ends[0] if ends else False
                        count = sum(data[a]['virtual_remaining_leaves'] for a in live
                                    if a.date_to == when) if when else 0
                    if not when or count <= 0:
                        continue
                    if horizon and when > today + timedelta(days=horizon):
                        continue
                    if lt.request_unit == 'hour':
                        per_day = emp._get_hours_per_day(today) or 8.0
                        count = count / per_day if per_day else 0.0
                    out[(emp.id, lt.id)] = {'date': fields.Date.to_string(when), 'days': _r(count, 2)}
        return out

    def _per_day(self, emps):
        """Working hours in a day, per employee (hour kinds are shown in
        hours; the numbers underneath are days, as core stores them)."""
        return {e.id: (e.resource_calendar_id.hours_per_day or 8.0) for e in emps}

    # ================================================================ Balances
    @api.model
    def get_balances_tab(self, scope=None, show='left', chip='', sort='name', offset=0,
                         limit=_TAB_PAGE):
        """The Balances tab for one country of work. ``show`` is the client's
        (the switch changes only the big number); totals for both come back.
        With no country chosen: ``{'needs_country': True}`` and no grid."""
        self._require_officer()
        try:
            offset = max(0, int(offset or 0))
            limit = max(1, min(int(limit or _TAB_PAGE), 200))
        except (TypeError, ValueError):
            offset, limit = 0, _TAB_PAGE
        return self.sudo()._balances_tab(scope, chip, sort, offset, limit)

    def _balances_tab(self, scope, chip, sort, offset, limit, everyone=False):
        s = self._scope_norm(scope)
        if not s['country']:
            return {'needs_country': True}
        chip = chip if chip in _CHIPS else ''
        sort = sort if sort in _SORTS else 'name'
        today = fields.Date.context_today(self)
        Emp = self.env['hr.employee']
        country_dom = self._emp_base_domain() + self._scope_emp_domain({'country': s['country']})
        kinds = self._country_kinds(s['country'], country_dom, today)
        country = self.env['res.country'].search([('code', '=', s['country'])], limit=1) \
            if s['country'] != _NO_COUNTRY else self.env['res.country']
        head = {
            'needs_country': False,
            'country': {'code': s['country'],
                        'name': country.name if country else _('No country set')},
            'types': [self._type_head(t, s['country']) for t in kinds],
            'kinds_action': ('pb_leave_setup.action_pb_leave_kinds'
                             if self.env.ref('pb_leave_setup.action_pb_leave_kinds',
                                             raise_if_not_found=False) else ''),
        }
        emps = Emp.search(self._emp_base_domain() + self._scope_emp_domain(s), order='name, id')
        alloc_kinds = kinds.filtered('requires_allocation')
        main = alloc_kinds[:1]
        sorts = [{'key': 'name', 'label': _('Name A–Z')}]
        if main:
            sorts += [{'key': 'least', 'label': _('Least %s left', main.name)},
                      {'key': 'most', 'label': _('Most %s left', main.name)}]
        head['sorts'] = sorts
        if not kinds:
            return dict(head, rows=[], total=0, totals={}, chips={}, offset=0,
                        people=len(emps), main_id=False)
        nums = self._pb_ledger_numbers(emps.ids, kinds.ids, today=today)
        expiring = self._pb_expiring(emps.ids, alloc_kinds, today, _EXPIRY_HORIZON) \
            if alloc_kinds and emps else {}
        caps = {t.id: t.pb_carry_cap_days for t in alloc_kinds if (t.pb_carry_cap_days or 0) > 0}
        took = set()
        if emps:
            took = {e.id for e, _n in self.env['hr.leave']._read_group(
                [('employee_id', 'in', emps.ids), ('holiday_status_id', 'in', kinds.ids),
                 ('state', '=', 'validate'),
                 ('request_date_from', '>=', date(today.year, 1, 1)),
                 ('request_date_from', '<=', today)],
                ['employee_id'], ['__count'])}
        empty = {'given': 0.0, 'taken': 0.0, 'booked': 0.0, 'waiting': 0.0, 'left': 0.0,
                 'left_if_waiting': 0.0, 'expiring': False, 'unit': 'day'}
        # TIMEOFF2 P2 (T0): the loops below run over plain ids and a small
        # tuple per kind — never over records — so 4,500 people x the kinds
        # cost dictionary lookups only. Same rules, same numbers as before.
        kspec = [(lt.id, bool(lt.requires_allocation), lt.request_unit == 'hour', caps.get(lt.id))
                 for lt in kinds]
        main_id = main.id if main else False
        emp_ids = emps.ids
        names = dict(zip(emp_ids, emps.mapped('name')))
        blanks = {}
        for kid, counted, hourly, _cap in kspec:
            n = dict(empty, unit='hour' if hourly else 'day')
            if not counted:
                n.update(given=None, left=None, left_if_waiting=None)
            blanks[kid] = n

        def cell(eid, kid):
            n = nums.get((eid, kid))
            return blanks[kid] if n is None else n

        flags = {}
        for eid in emp_ids:
            f = set()
            if main_id:
                m = cell(eid, main_id)
                if (m['given'] or 0) > 0 and m['left'] <= 2:
                    f.add('low')
            for kid, _counted, _hourly, cap in kspec:
                n = cell(eid, kid)
                if n['waiting'] > 0:
                    f.add('waiting')
                if (eid, kid) in expiring:
                    f.add('expiring')
                if cap is not None and n['left'] is not None and n['left'] >= cap:
                    f.add('above_warning')
            if eid not in took:
                f.add('none')
            flags[eid] = f
        chips = {k: sum(1 for eid in emp_ids if k in flags[eid]) for k in _CHIPS}
        if not caps:
            chips['above_warning'] = None
        if not main:
            chips['low'] = None
        chosen = [eid for eid in emp_ids if not chip or chip in flags[eid]]
        if sort in ('least', 'most') and main:
            # people who hold none of the main kind go last either way: they
            # are not "least left", they have nothing to count
            def key(eid):
                n = cell(eid, main_id)
                left = n['left'] if n['left'] is not None else 0.0
                return ((n['given'] or 0) <= 0, left if sort == 'least' else -left)
            chosen.sort(key=lambda eid: (names.get(eid) or '').lower())
            chosen.sort(key=key)
        hour_kinds = kinds.filtered(lambda t: t.request_unit == 'hour')
        per_day = self._per_day(Emp.browse(chosen)) if hour_kinds else {}
        kinds_by_id = {lt.id: lt for lt in kinds}

        def shown(eid, lt):
            n = dict(cell(eid, lt.id))
            k = per_day.get(eid, 8.0) if lt.request_unit == 'hour' else 1.0
            if k != 1.0:
                for f in ('given', 'taken', 'booked', 'waiting', 'left', 'left_if_waiting', 'corrected'):
                    if n.get(f) is not None:
                        n[f] = _r(n[f] * k, 2)
            exp = expiring.get((eid, lt.id))
            n['expiring'] = dict(exp, days=_r(exp['days'] * k, 2),
                                 label=self._fmt(fields.Date.to_date(exp['date']))) if exp else False
            n['low'] = bool(lt.requires_allocation and (n['given'] or 0) > 0 and n['left'] <= 2)
            return n

        totals = {}
        for kid, counted, hourly, _cap in kspec:
            left = taken = 0.0
            for eid in chosen:
                n = cell(eid, kid)
                k = per_day.get(eid, 8.0) if hourly else 1.0
                t, lf = n['taken'], n['left']
                if k != 1.0:
                    t = _r(t * k, 2) if t is not None else None
                    lf = _r(lf * k, 2) if lf is not None else None
                taken += t or 0.0
                left += lf or 0.0
            totals[kid] = {'left': _r(left, 2) if counted else None, 'taken': _r(taken, 2)}
        page = chosen if everyone else chosen[offset:offset + limit]
        # T0: the page's people read on their own, so showing 40 names does
        # not fetch every column of the whole country (4,500 people)
        page = Emp.browse(page)
        rows = [{'employee': self._emp_card(e),
                 'cells': {kid: shown(e.id, kinds_by_id[kid]) for kid, *_r4 in kspec}} for e in page]
        return dict(head, rows=rows, total=len(chosen), totals=totals, chips=chips,
                    offset=offset, people=len(emps), main_id=main.id or False,
                    page_size=limit)

    # ================================================================ download
    @api.model
    def download_balances(self, scope=None, chip='', sort='name'):
        """The Balances grid as a spreadsheet: every row the filters match
        (capped), per kind Given / Taken / Booked / Waiting / Left."""
        self._require_officer()
        su = self.sudo()
        data = su._balances_tab(scope, chip, sort, 0, _DOWNLOAD_CAP, everyone=True)
        if data.get('needs_country'):
            return {'ok': False, 'msg': _('Choose a country of work first.')}
        try:
            from odoo.addons.pb_filter_kit.models.filter_mixin import XLSX_MIME, _xlsx_bytes
        except ImportError:  # pragma: no cover - pb_filter_kit is a dependency
            return {'ok': False, 'msg': _('Spreadsheets cannot be written here yet.')}
        rows_all = data['rows']
        truncated = len(rows_all) > _DOWNLOAD_CAP
        rows_all = rows_all[:_DOWNLOAD_CAP]
        cols = [{'key': 'emp', 'label': _('Employee')},
                {'key': 'dept', 'label': _('Department')},
                {'key': 'country', 'label': _('Country of work')}]
        parts = [('given', _('Given')), ('taken', _('Taken')), ('booked', _('Booked')),
                 ('waiting', _('Waiting')), ('left', _('Left'))]
        for t in data['types']:
            unit = ' (h)' if t['unit'] == 'hour' else ''
            for key, label in parts:
                if not t['counted'] and key in ('given', 'left'):
                    continue
                cols.append({'key': '%s_%s' % (t['id'], key),
                             'label': '%s · %s%s' % (t['name'], label, unit)})
        keys = [c['key'] for c in cols]
        out = []
        for row in rows_all:
            r = {'emp': row['employee']['name'], 'dept': row['employee']['department'],
                 'country': data['country']['name']}
            for t in data['types']:
                c = row['cells'].get(t['id']) or {}
                for key, _label in parts:
                    v = c.get(key)
                    if v is not None:
                        r['%s_%s' % (t['id'], key)] = v
            out.append(r)
        sheet = _('Leave balances')
        try:
            blob = _xlsx_bytes(sheet, cols, out, keys)
        except ImportError:
            return {'ok': False, 'msg': _('Spreadsheets cannot be written here yet.')}
        import base64
        day = fields.Date.to_string(fields.Date.context_today(self))
        code = (data['country']['code'] or 'all').lower()
        return {
            'ok': True,
            'file_b64': base64.b64encode(blob).decode('ascii'),
            'filename': 'leave-balances-%s-%s.xlsx' % (code, day),
            'mimetype': XLSX_MIME,
            'rows': len(out),
            'total': data['total'],
            'truncated': truncated or data['total'] > len(out),
        }

    # ================================================================ person panel
    @api.model
    def get_person_panel(self, employee_id, type_id=False, on_date=False, leave_id=False):
        """Everything the person panel shows for one employee: cards per kind,
        the latest requests, the leave record of one kind and the balance on
        a date. Officer gate; the person must be in the current companies."""
        self._require_officer()
        su = self.sudo()
        try:
            emp = su.env['hr.employee'].with_context(active_test=False).browse(int(employee_id)).exists()
        except (TypeError, ValueError):
            emp = su.env['hr.employee']
        if not emp:
            raise UserError(_('This person could not be found.'))
        if emp.company_id.id not in su._co_ids():
            raise AccessError(_('This person works for a company you are not working in.'))
        return su._person_panel(emp, type_id, on_date, leave_id)

    def _person_panel(self, emp, type_id=False, on_date=False, leave_id=False):
        today = fields.Date.context_today(self)
        country = emp.pb_leave_country_id
        code = country.code if country else _NO_COUNTRY
        source = emp._pb_leave_country_source()
        kinds = self._kinds_for_country(code).filtered(
            lambda t: not t.company_id or t.company_id == emp.company_id)
        nums = self._pb_ledger_numbers([emp.id], kinds.ids, today=today, with_expiry=True)
        per_day = self._per_day(emp)[emp.id]
        cards = []
        shown_kinds = self.env['hr.leave.type']
        for lt in kinds:
            n = nums.get((emp.id, lt.id))
            if not n:
                continue
            if lt.requires_allocation:
                if not (n['given'] or n['taken'] or n['booked'] or n['waiting']):
                    continue
            elif not (n['taken'] or n['booked'] or n['waiting']):
                continue
            shown_kinds |= lt
            cards.append(self._person_card(emp, lt, n, per_day, today))
        # Keep the record reachable after the last booking was cancelled.
        changes = self._visible_changes(emp.ids)
        shown_kinds |= kinds & changes.leave_type_id
        alloc_shown = shown_kinds.filtered('requires_allocation')
        try:
            want = int(type_id or 0)
        except (TypeError, ValueError):
            want = 0
        kind = shown_kinds.filtered(lambda t: t.id == want)[:1] or alloc_shown[:1] or shown_kinds[:1]
        target = self._panel_date(on_date, today)
        dept = emp.department_id
        return {
            'employee': dict(self._emp_card(emp), department=dept.name or ''),
            'country': {'code': code if country else '',
                        'name': country.name if country else _('No country set'),
                        'from_company': source == 'company'},
            'cards': cards,
            'kinds': [{'id': t.id, 'name': t.name, 'counted': bool(t.requires_allocation)}
                      for t in shown_kinds],
            'type_id': kind.id or False,
            'type_name': kind.name or '',
            'requests': self._person_requests(emp, leave_id, changes),
            'record': self._person_record(emp, kind, nums.get((emp.id, kind.id)), today)
            if kind else [],
            'projection': self._person_projection(emp, kind, nums.get((emp.id, kind.id)),
                                                  today, target) if kind else False,
            'on_date': fields.Date.to_string(target),
            'min_date': fields.Date.to_string(today),
            'max_date': fields.Date.to_string(today + relativedelta(months=12)),
            'unit': 'hour' if kind and kind.request_unit == 'hour' else 'day',
        }

    def _panel_date(self, on_date, today):
        target = False
        if on_date:
            try:
                target = fields.Date.to_date(on_date)
            except (TypeError, ValueError):
                target = False
        if not target:
            if 'pb.timeoff.carry.watch' in self.env:
                target = self.env['pb.timeoff.carry.watch']._cutoff_for(today)
            else:
                target = date(today.year, 12, 31)
        return min(max(target, today), today + relativedelta(months=12))

    def _fmt(self, d, with_year=None):
        if not d:
            return ''
        today = fields.Date.context_today(self)
        if with_year is None:
            with_year = d.year != today.year
        return format_date(self.env, d, date_format='d MMM y' if with_year else 'd MMM')

    def _range(self, a, b):
        if not b or a == b:
            return format_date(self.env, a, date_format='EEE d MMM' if a.year ==
                               fields.Date.context_today(self).year else 'EEE d MMM y')
        return _('%(a)s to %(b)s', a=self._fmt(a), b=self._fmt(b))

    def _person_card(self, emp, lt, n, per_day, today):
        k = per_day if lt.request_unit == 'hour' else 1.0

        def v(x):
            return None if x is None else _r(x * k, 2)
        card = {
            'id': lt.id, 'name': lt.name,
            'color': _COLOR_HEX.get(int(lt.color or 0), _COLOR_HEX[0]),
            'counted': bool(lt.requires_allocation),
            'unit': 'hour' if lt.request_unit == 'hour' else 'day',
            'given': v(n['given']), 'taken': v(n['taken']), 'booked': v(n['booked']),
            'waiting': v(n['waiting']), 'left': v(n['left']),
            # TIMEOFF2 P5: days HR took away (a balance correction)
            'corrected': v(n.get('corrected') or 0.0),
            'expiring': False, 'next': '',
        }
        exp = n.get('expiring')
        if exp:
            card['expiring'] = {'date': exp['date'],
                                'label': self._fmt(fields.Date.to_date(exp['date'])),
                                'days': v(exp['days'])}
        Earning = self.env['pb.leave.earning'] if 'pb.leave.earning' in self.env else None
        if Earning is not None and hasattr(lt, '_pb_ls_earns') and lt._pb_ls_earns():
            try:
                when, days = Earning._next_credit(lt, emp, today)
            except Exception:  # noqa: BLE001 — a soft read, never a broken panel
                when, days = None, 0.0
            if when and days:
                card['next'] = _('Next: %(days)s on %(date)s',
                                 days=self._num(days * k), date=self._fmt(when))
        return card

    def _state_label(self, lv):
        if lv._pb_is_sent_back():
            return 'sent_back', _('Sent back')
        return lv.state, {'confirm': _('Waiting for approval'),
                          'validate1': _('Second approval'),
                          'validate': _('Approved'),
                          'cancel': _('Cancelled'),
                          'refuse': _('Refused')}.get(lv.state, lv.state)

    def _person_requests(self, emp, leave_id=False, changes=None):
        Leave = self.env['hr.leave']
        cancelled = changes.leave_id.ids if changes else []
        domain = [('employee_id', '=', emp.id), '|', ('id', 'in', cancelled),
                  ('state', 'in', ('confirm', 'validate1', 'validate', 'refuse'))]
        leaves = Leave.search(domain, order='request_date_from desc, id desc', limit=6)
        # A calendar click can refer to a request older than the latest six.
        if type(leave_id) is int and 0 < leave_id < 2**31:
            selected = Leave.sudo(False).search(domain + [('id', '=', leave_id)], limit=1)
            leaves = selected.sudo() | leaves
        readable = set(leaves.sudo(False)._filtered_access('read').ids)
        out = []
        for lv in leaves:
            df, dt = self._leave_dates(lv)
            state, label = self._state_label(lv)
            hours = lv.id in readable and lv.request_unit_hours
            out.append({
                'id': lv.id, 'range': self._range(df, dt) if df else '',
                'days': _r(lv.number_of_days, 2), 'type': self._type_chip(lv.holiday_status_id),
                'state': state, 'state_label': label,
                'duration': self._change_length(lv.number_of_hours, 'hour') if hours
                            else self._change_length(lv.number_of_days, 'day'),
                'part': lv._pb_day_part_label() if lv.id in readable else '',
            })
        self._approved_controls(out)
        return out

    # ---------------------------------------------------------------- record
    def _who(self, record):
        return record.create_uid.name or ''

    def _record_entries(self, emp_ids, lt, today):
        """``{employee id: [(date, order, row)]}`` — the leave record of one
        kind for MANY people, built only from rows that exist (ruling A4).
        ONE implementation for the person panel's record and Leave records ›
        Every entry (TIMEOFF2 P5): bulk reads, no per-person stock call.

        A row: ``{what, days, effect, by}`` (+ ``correction_id`` / ``undone``
        on a balance correction). ``effect`` False = shown in brackets (still
        waiting, or a number that is history only)."""
        out = defaultdict(list)
        emp_ids = list(emp_ids or [])
        if not emp_ids:
            return out
        counted = bool(lt.requires_allocation)
        if counted:
            Alloc = self.env['hr.leave.allocation']
            fnames = ['employee_id', 'number_of_days', 'date_from', 'date_to', 'name',
                      'allocation_type', 'create_uid', 'create_date']
            for opt in ('pb_policy_posting_id', 'pb_updates_leave_line_id', 'pb_ls_year'):
                if opt in Alloc._fields:
                    fnames.append(opt)
            allocs = Alloc.search_fetch(
                [('employee_id', 'in', emp_ids), ('holiday_status_id', '=', lt.id),
                 ('state', '=', 'validate')], fnames, order='date_from, id')
            ran_out = self._pb_expired_allocs(emp_ids, [lt.id], today=today) if allocs else {}
            corrections = self.env['pb.leave.correction']
            if 'pb.leave.correction' in self.env:
                corrections = corrections.search_fetch(
                    [('employee_id', 'in', emp_ids), ('leave_type_id', '=', lt.id)],
                    ['employee_id', 'kind', 'days', 'reason', 'date', 'allocation_id', 'undo_of_id',
                     'create_uid'], order='date, id')
            adds = {c.allocation_id.id: c for c in corrections if c.kind == 'add' and c.allocation_id}
            earned = defaultdict(list)
            if 'pb_ls_year' in fnames and 'pb.leave.earning' in self.env:
                with_year = [a.id for a in allocs if a.pb_ls_year]
                if with_year:
                    for row in self.env['pb.leave.earning'].search_fetch(
                            [('allocation_id', 'in', with_year)], ['allocation_id', 'period_start', 'days'],
                            order='period_start, id'):
                        earned[row.allocation_id.id].append(row)
            # plain allocations (the most) are read as plain values — a
            # record attribute per field per row costs seconds at 4,500
            # people; the few with a policy posting, an opening balance, a
            # monthly build-up or an HR change go through `_alloc_rows`
            special = set(adds)
            special |= set(earned)
            for opt in ('pb_policy_posting_id', 'pb_updates_leave_line_id'):
                if opt in fnames:
                    special |= {a.id for a in allocs if a[opt]}
            plain = [i for i in allocs.ids if i not in special]
            vals = {}
            users = {}
            if plain:
                self.env.cr.execute("""
                    SELECT a.id, a.employee_id, a.number_of_days, a.date_from, a.create_date, a.name,
                           a.allocation_type, p.name
                      FROM hr_leave_allocation a
                 LEFT JOIN res_users u ON u.id = a.create_uid
                 LEFT JOIN res_partner p ON p.id = u.partner_id
                     WHERE a.id = ANY(%s)""", [plain])
                vals = {r[0]: r for r in self.env.cr.fetchall()}
            t_given, t_given_name = _('Days given'), _('Days given · %s')
            t_accrual, by_accrual = _('Built up so far (accrual plan)'), _('Accrual plan')
            t_lost = _('Days not used in time')
            for a in allocs:
                v = vals.get(a.id)
                if v is None:
                    eid = a.employee_id.id
                    out[eid].extend(self._alloc_rows(a, earned.get(a.id), adds.get(a.id)))
                    date_to = a.date_to
                else:
                    _i, eid, days, dfrom, cdate, name, atype, who = v
                    start = dfrom or (cdate.date() if cdate else date.today())
                    if atype == 'accrual':
                        out[eid].append((start, 1, {'what': t_accrual, 'days': days or 0.0, 'effect': True,
                                                    'by': by_accrual}))
                    else:
                        name = (name or '').strip()
                        out[eid].append((start, 1, {'what': (t_given_name % name) if name else t_given,
                                                    'days': days or 0.0, 'effect': True, 'by': who or ''}))
                    info = ran_out.get(a.id)
                    date_to = info['date_to'] if info else None
                info = ran_out.get(a.id)
                if info:
                    lost = info['days'] - info['used'] - info['corrected']
                    if lost > 0.00001:
                        out[eid].append((date_to + timedelta(days=1), 0, {
                            'what': t_lost, 'days': -lost, 'effect': True,
                            'by': _('Ran out on %s', self._fmt(date_to, True))}))
            undone = {c.undo_of_id.id for c in corrections if c.undo_of_id}
            for c in corrections:
                if c.kind != 'remove':
                    continue
                out[c.employee_id.id].append((c.date, 2, {
                    'what': _('Balance correction: %s', c.reason or ''), 'days': -(c.days or 0.0),
                    'effect': True, 'by': c.create_uid.name or '', 'correction_id': c.id,
                    'undone': c.id in undone}))
        # the requests: ONE SQL read built from the ORM's own query (record
        # rules apply when the env is not sudo; gotcha G22), each pair of
        # dates formatted once, each sentence translated once
        Leave = self.env['hr.leave']
        Leave.flush_model(['employee_id', 'holiday_status_id', 'state', 'request_date_from',
                           'request_date_to', 'date_from', 'date_to', 'number_of_days',
                           'first_approver_id', 'second_approver_id'])
        query = Leave._search([('employee_id', 'in', emp_ids), ('holiday_status_id', '=', lt.id),
                               ('state', 'in', ('confirm', 'validate1', 'validate'))],
                              order='request_date_from, id')
        self.env.cr.execute(query.select(
            '"hr_leave"."employee_id"', '"hr_leave"."state"', '"hr_leave"."request_date_from"',
            '"hr_leave"."request_date_to"', '"hr_leave"."date_from"', '"hr_leave"."date_to"',
            '"hr_leave"."number_of_days"', '"hr_leave"."first_approver_id"',
            '"hr_leave"."second_approver_id"'))
        raw = self.env.cr.fetchall()
        approvers = {i for r in raw for i in (r[7], r[8]) if i}
        names = {}
        if approvers:
            self.env['hr.employee'].flush_model(['name'])
            self.env.cr.execute("SELECT id, name FROM hr_employee WHERE id = ANY(%s)", [list(approvers)])
            names = dict(self.env.cr.fetchall())
        year_start = date(today.year, 1, 1)
        t_taken, t_booked, t_wait = _('Leave taken · %s'), _('Booked · %s'), _('Waiting for approval · %s')
        ranges = {}
        for eid, state, rdf, rdt, dfrom, dto, days, first, second in raw:
            df = rdf or (dfrom.date() if dfrom else None)
            if not df:
                continue
            dt = rdt or (dto.date() if dto else df)
            rng = ranges.get((df, dt))
            if rng is None:
                rng = ranges[(df, dt)] = self._range(df, dt)
            if state == 'validate':
                if not counted and df < year_start:
                    continue
                what = (t_taken if df <= today else t_booked) % rng
                out[eid].append((df, 2, {'what': what, 'days': -(days or 0.0), 'effect': True,
                                         'by': names.get(second or first) or ''}))
            else:
                out[eid].append((df, 3, {'what': t_wait % rng, 'days': days or 0.0, 'effect': False,
                                         'by': ''}))
        # The current request above already reflects the change. These are
        # evidence only, never a second credit or a waiting request.
        for change in self._visible_changes(emp_ids, lt):
            when = fields.Datetime.context_timestamp(self, change.create_date)
            out[change.employee_id.id].append((when.date(), 4, {
                'what': '%s · %s' % (self._change_summary(change), change.reason),
                'days': 0, 'effect': False, 'history': True,
                'by': '%s · %s' % (change.create_uid.name, when.strftime('%H:%M'))}))
        for rows in out.values():
            rows.sort(key=lambda x: (x[0], x[1]))
        return out

    def _person_record(self, emp, lt, n, today):
        """The leave record of one kind, oldest first (ruling A4): built only
        from rows that exist. The running balance ends at the card's ``left``;
        when the rows cannot get there, ONE closing line says so rather than
        showing a wrong balance."""
        counted = bool(lt.requires_allocation)
        entries = self._record_entries([emp.id], lt, today).get(emp.id, [])
        rows = []
        run = 0.0
        for d, _o, row in entries:
            if row['effect']:
                run += row['days']
            rows.append(dict(row, date=fields.Date.to_string(d), date_label=self._fmt(d, True),
                             days=_r(row['days'], 2), run=_r(run, 2) if counted else None))
        earlier = False
        if counted and n is not None and n.get('left') is not None:
            gap = _r(n['left'] - run, 2)
            if abs(gap) >= 0.01:
                earlier = True
                run = n['left']
                rows.append({'what': _('Earlier changes (no dated record)'), 'days': gap,
                             'effect': True, 'by': '', 'date': '', 'date_label': '—',
                             'run': _r(run, 2), 'earlier': True})
        if lt.request_unit == 'hour':
            k = self._per_day(emp)[emp.id]
            for row in rows:
                row['days'] = _r(row['days'] * k, 2)
                if row.get('run') is not None:
                    row['run'] = _r(row['run'] * k, 2)
        return {'rows': rows, 'earlier': earlier, 'counted': counted}

    def _alloc_rows(self, a, earned=None, added=None):
        """One allocation → its dated lines (date, order, row). ``earned`` =
        its monthly build-up rows (pb_leave_setup); ``added`` = the
        "Change a balance" row that made it (TIMEOFF2 P5)."""
        days = a.number_of_days or 0.0
        start = a.date_from or (a.create_date.date() if a.create_date else date.today())
        if added:
            if added.undo_of_id:
                what = _('Balance correction undone: %s', added.reason or '')
            else:
                what = _('Changed by HR: %s', added.reason or '')
            return [(added.date or start, 1, {'what': what, 'days': days, 'effect': True,
                                              'by': added.create_uid.name or self._who(a)})]
        posting = a.pb_policy_posting_id if 'pb_policy_posting_id' in a._fields else False
        if posting:
            if posting.kind == 'annual':
                what = _('Days given for %s', posting.year)
            elif posting.kind == 'carry':
                what = _('Carried over from %s', posting.year - 1)
            else:
                what = _('Opening balance (reviewed)')
            rows = [(start, 1, {'what': what, 'days': days, 'effect': True, 'by': _('Leave policy')})]
            if posting.kind == 'opening' and (posting.opening_taken_days or 0) > 0:
                when = posting.cutover_date or start
                rows.append((when, 1, {'what': _('Taken before %s (opening balance)', self._fmt(when, True)),
                                       'days': posting.opening_taken_days, 'effect': False, 'by': ''}))
            return rows
        line = a.pb_updates_leave_line_id if 'pb_updates_leave_line_id' in a._fields else False
        if line:
            when = line.cutover_date or start
            rows = [(when, 1, {'what': _('Opening balance on %s', self._fmt(when, True)),
                               'days': days, 'effect': True, 'by': _('Opening balance')})]
            if (line.taken or 0) > 0:
                rows.append((when, 1, {'what': _('Taken before %s (opening balance)', self._fmt(when, True)),
                                       'days': line.taken, 'effect': False, 'by': ''}))
            return rows
        if earned:
            rows = []
            total = 0.0
            for row in earned:
                total += row.days or 0.0
                rows.append((row.period_start, 1, {
                    'what': _('Earned for %s', format_date(self.env, row.period_start, date_format='MMMM y')),
                    'days': row.days or 0.0, 'effect': True, 'by': _('Built up each month')}))
            rest = days - total
            if abs(rest) >= 0.005:
                rows.append((start, 1, {'what': _('Other change to the earned days'),
                                        'days': rest, 'effect': True, 'by': self._who(a)}))
            return rows
        if a.allocation_type == 'accrual':
            return [(start, 1, {'what': _('Built up so far (accrual plan)'), 'days': days,
                                'effect': True, 'by': _('Accrual plan')})]
        name = (a.name or '').strip()
        what = _('Days given · %s', name) if name else _('Days given')
        return [(start, 1, {'what': what, 'days': days, 'effect': True, 'by': self._who(a)})]

    # ---------------------------------------------------------------- balance on a date
    def _person_projection(self, emp, lt, n, today, target):
        """Balance on a date (F19, ruling A5): only steps that can be known.
        Anything that cannot be known is ONE line saying so."""
        if not lt.requires_allocation:
            return {'counted': False}
        n = n or {'given': 0.0, 'taken': 0.0, 'booked': 0.0, 'waiting': 0.0, 'left': 0.0}
        steps = []
        v = (n['given'] or 0.0) - (n['taken'] or 0.0)
        steps.append({'what': _('Today, after leave already taken'), 'days': _r(v, 2), 'start': True})
        Leave = self.env['hr.leave']
        for lv in Leave.search([('employee_id', '=', emp.id), ('holiday_status_id', '=', lt.id),
                                ('state', '=', 'validate'), ('request_date_from', '>', today),
                                ('request_date_from', '<=', target)], order='request_date_from, id'):
            df, dt = self._leave_dates(lv)
            v -= lv.number_of_days or 0.0
            steps.append({'what': _('Booked · %s', self._range(df, dt)),
                          'days': -_r(lv.number_of_days, 2)})
        # stock accrual plans: what the plan adds by that date
        Alloc = self.env['hr.leave.allocation']
        allocs = Alloc.search([('employee_id', '=', emp.id), ('holiday_status_id', '=', lt.id),
                               ('state', '=', 'validate')])
        unknown = False
        if target > today and allocs.filtered(lambda a: a.allocation_type == 'accrual'):
            data = lt.get_allocation_data(emp, target).get(emp) or []
            bonus = 0.0
            for _name, vals, _req, tid in data:
                if tid == lt.id:
                    bonus = vals.get('accrual_bonus') or 0.0
            if bonus > 0:
                v += bonus
                steps.append({'what': _('Still to be built up by %s', self._fmt(target)),
                              'days': _r(bonus, 2)})
        # allocations that run out between today and the date (real rules)
        ending = allocs.filtered(lambda a: a.date_to and today <= a.date_to < target)
        policy_rest = 0.0
        if ending:
            consumed = emp._get_consumed_leaves(lt, target_date=today)[0].get(emp, {}).get(lt, {})
            for a in ending.sorted('date_to'):
                rest = float((consumed.get(a) or {}).get('remaining_leaves') or 0.0)
                if lt.request_unit == 'hour' and rest:
                    rest = rest / (emp._get_hours_per_day(today) or 8.0)
                if rest > 0.00001:
                    v -= rest
                    steps.append({'what': _('Not used by %s, so these days run out',
                                            self._fmt(a.date_to)),
                                  'days': -_r(rest, 2)})
                    posting = a.pb_policy_posting_id if 'pb_policy_posting_id' in a._fields else False
                    if posting and a.date_to.month == 12 and a.date_to.day == 31:
                        policy_rest += rest
        # the leave policy's own carry-over (a real rule, ruling A3)
        if policy_rest > 0 and target.year > today.year:
            policy = emp._pb_policy_for_date(date(target.year, 1, 1))
            limit = None
            if policy:
                try:
                    start = policy._carry_start(emp)
                    limit = policy._carry_limit(target.year - start.year if start else 0)
                except Exception:  # noqa: BLE001 — no joining date: the rule is not knowable
                    limit = None
            if limit is not None:
                carried = min(limit, policy_rest)
                if carried > 0:
                    v += carried
                    steps.append({'what': _('Carried over into %(year)s (at most %(n)s days)',
                                            year=target.year, n=self._num(limit)),
                                  'days': _r(carried, 2)})
            else:
                unknown = True
        # earned and yearly kinds (pb_leave_setup) and policy grants
        earning = getattr(lt, 'pb_ls_earning', 'none') or 'none'
        per_year = lt['pb_ls_days_per_year'] if 'pb_ls_days_per_year' in lt._fields else 0.0
        crosses = target.year > today.year
        if earning == 'monthly' and target > today:
            done = False
            if 'pb.leave.earning' in self.env:
                try:
                    when, days = self.env['pb.leave.earning']._next_credit(lt, emp, today)
                except Exception:  # noqa: BLE001
                    when, days = None, 0.0
                if when and days and when <= target:
                    v += days
                    steps.append({'what': _('Next build-up on %s', self._fmt(when)), 'days': _r(days, 2)})
                    done = True
            if not done or target > today + relativedelta(months=1):
                unknown = True
        elif crosses and allocs.filtered(lambda a: a.date_from and a.date_from.year >= target.year):
            pass    # next year's days are already given, so already in today's number
        elif crosses:
            grant = 0.0
            if earning == 'yearly' and per_year:
                grant = per_year
            else:
                policy = emp._pb_policy_for_date(date(target.year, 1, 1)) if hasattr(
                    emp, '_pb_policy_for_date') else False
                if policy and getattr(lt, 'pb_policy_category', False) == 'annual':
                    grant = policy.annual_days or 0.0
            if grant:
                v += grant
                steps.append({'what': _('Days given for %s', target.year), 'days': _r(grant, 2)})
            else:
                unknown = True
        if lt.request_unit == 'hour':
            k = self._per_day(emp)[emp.id]
            for st in steps:
                st['days'] = _r(st['days'] * k, 2)
            v *= k
        waiting = (n.get('waiting') or 0.0) * (self._per_day(emp)[emp.id] if lt.request_unit == 'hour' else 1.0)
        return {
            'counted': True,
            'steps': steps,
            'unknown': unknown,
            'total': _r(v, 2),
            'total_label': _('Left on %s', self._fmt(target)),
            'waiting': _r(waiting, 2),
        }
