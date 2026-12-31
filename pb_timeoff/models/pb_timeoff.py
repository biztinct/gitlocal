# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""pb.timeoff — RPC facade for the Leave Command Center cockpit (Phase K §3b).

An AbstractModel (no table) exposing an org-wide HR leave board: who's out, the
approval queue, a department×day month heatmap, and a paged balance board — plus
apply-on-behalf. Facade doctrine (C18.17/C18.55a): this surface NEVER writes a
state field and NEVER sudo's a MUTATION. Every change (act / apply_on_behalf)
rides core hr.leave's OWN gated actions AS THE REAL USER; the model's own errors
surface verbatim. The READ board is a consolidation surface — like the audit
console (C18.65) it collects sudo BEHIND the ``_require_officer`` gate, so an
officer-set member who lacks a specific leave-model ACL (e.g. a payroll manager
without the hr_holidays group) still sees the org-wide board; company scoping
(C18.11/18) is preserved because ``env.companies`` is unchanged under sudo. The
one-permission-world split: reads sudo, mutations real-user.
"""

from datetime import date, timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

# Officer set (verified against the installed repo hr_holidays — the officer
# xmlid is hr_holidays.group_hr_holidays_user; reported in the handover §8).
_OFFICER_GROUPS = (
    'hr_holidays.group_hr_holidays_user',
    'hr.group_hr_manager',
    'om_hr_payroll.group_hr_payroll_manager',
)
# Palette index → hex, for the leave-type chip (hr.leave.type.color is an
# Integer palette index, not a hex string).
_COLOR_HEX = {
    0: '#6B7280', 1: '#EF4444', 2: '#F59E0B', 3: '#EAB308', 4: '#06B6D4',
    5: '#8B5CF6', 6: '#D6A77A', 7: '#14B8A6', 8: '#3B82F6', 9: '#EC4899',
    10: '#22C55E', 11: '#A855F7',
}
_QUEUE_STATES = ('confirm', 'validate1')
_LIVE_STATES = ('confirm', 'validate1', 'validate')   # heatmap = pending + approved
_HEATMAP_SCAN = 3000     # bounded leave scan for the heatmap (surfaced)
_BALANCE_PAGE = 30       # employees per balance page (4.5k world — never unbounded)
_TODAY_CARDS = 16        # on-leave-today card cap
#: What the queue's filter panel can show: waiting, approved and refused
#: requests (cancelled ones are gone). The first view, "Waiting for
#: approval", is the queue as it always was.
_PANEL_STATES = ('confirm', 'validate1', 'validate', 'refuse')
_QUEUE_PAGE = 30         # queue cards per page (FILTER W7: the queue pages)
#: TIMEOFF2 P2 (T0): remembered "days that ran out" answers, per worker
#: process, keyed by a fingerprint of every row they depend on.
_EXPIRED_MEMO = {}
_EXPIRED_MEMO_SIZE = 64


class PbTimeoff(models.AbstractModel):
    _name = 'pb.timeoff'
    _inherit = ['pb.filter.mixin']
    _description = 'Leave Command Center'

    # ------------------------------------------------------------- access
    @api.model
    def _require_officer(self):
        u = self.env.user
        if u.has_group('base.group_system'):
            return
        for g in _OFFICER_GROUPS:
            try:
                if u.has_group(g):
                    return
            except (ValueError, KeyError):
                continue
        raise AccessError(_("The Leave Command Center is restricted to HR officers."))

    # ------------------------------------------------------------- helpers
    def _co_ids(self):
        return self.env.companies.ids or [self.env.company.id]

    def _month_bounds(self, month):
        if month:
            try:
                y, m = [int(x) for x in str(month).split('-')[:2]]
                first = date(y, m, 1)
            except (ValueError, IndexError):
                first = date.today().replace(day=1)
        else:
            first = date.today().replace(day=1)
        if first.month == 12:
            last = date(first.year, 12, 31)
        else:
            last = date(first.year, first.month + 1, 1) - timedelta(days=1)
        return first, last

    def _type_chip(self, lt):
        return {
            'id': lt.id,
            'name': lt.name,
            'code': lt.code or '',
            'color': _COLOR_HEX.get(int(lt.color or 0), _COLOR_HEX[0]),
        }

    def _emp_card(self, emp):
        return {
            'id': emp.id,
            'name': emp.name,
            'avatar_url': '/web/image/hr.employee/%s/avatar_128' % emp.id,
            'department': emp.department_id.name if emp.department_id else '',
        }

    def _type_country(self, lt):
        """The country a leave type is for ('' = every country). The policy's
        employment country wins: the stock Country follows the company, so a
        company paying in several countries has every type tagged with its
        head-office country."""
        return (lt.pb_policy_country_id or lt.country_id).code or ''

    def _emp_country(self, emp):
        """The country an employee works in, for the leave types offered:
        their absence policy, else their payroll country, else the company's."""
        if emp.pb_leave_policy_id.country_id:
            return emp.pb_leave_policy_id.country_id.code
        if 'payroll_country' in emp._fields and emp.payroll_country:
            return emp.payroll_country
        return emp.company_id.country_id.code or ''

    def _leave_dates(self, leave):
        df = leave.request_date_from or (leave.date_from.date() if leave.date_from else None)
        dt = leave.request_date_to or (leave.date_to.date() if leave.date_to else df)
        return df, dt

    # ------------------------------------------------------------- board
    @api.model
    def get_board(self, month=False, balance_page=0, with_queue=True):
        """The whole board. `with_queue=False` (the cockpit since FILTER W7)
        leaves the unbounded queue out: the queue now comes one page at a
        time from `get_queue_page`, for the filter panel's state. Every other
        reader keeps the old payload (ruling R4)."""
        self._require_officer()          # real-user gate…
        su = self.sudo()                 # …then collect the board sudo (C18.65)
        first, last = su._month_bounds(month)
        return {
            'month': first.strftime('%Y-%m'),
            'month_label': first.strftime('%B %Y'),
            'kpis': su._kpis(),
            'queue': su._queue() if with_queue else [],
            'heatmap': su._heatmap(first, last),
            'balances': su._balances(int(balance_page or 0)),
            'leave_types': su._apply_types(),
        }

    @api.model
    def get_kpis(self, scope=None):
        """The numbers line and who is out today, after an approval (the
        heatmap and the balances are left as they are).

        TIMEOFF2 P1: ``scope`` = the shared line's country of work /
        department / person search; it ANDs onto every count. ``None``
        is exactly the old answer (R7)."""
        self._require_officer()
        su = self.sudo()
        return su._kpis(extra=su._scope_leave_domain(scope))

    def _kpis(self, extra=None):
        Leave = self.env['hr.leave']
        co_ids = self._co_ids()
        today = date.today()
        extra = list(extra or [])
        # on leave today (approved) — company-scoped (C18.11/18)
        out_today = Leave.search([
            ('state', '=', 'validate'),
            ('employee_id.company_id', 'in', co_ids),
            ('request_date_from', '<=', today),
            ('request_date_to', '>=', today),
        ] + extra, order='request_date_to, id')   # A12: a stable tie-breaker
        cards = []
        for lv in out_today[:_TODAY_CARDS]:
            _df, dt = self._leave_dates(lv)
            cards.append({
                **self._emp_card(lv.employee_id),
                'type': self._type_chip(lv.holiday_status_id),
                # NOT 'return' — a JS reserved word breaks the OWL expression
                # compiler when accessed as p['return'] in the template.
                'return_date': (dt + timedelta(days=1)).isoformat() if dt else '',
            })
        pending = Leave.search_count([
            ('state', 'in', _QUEUE_STATES),
            ('employee_id.company_id', 'in', co_ids)] + extra)

        # this week out-by-day (approved)
        monday = today - timedelta(days=today.weekday())
        week = []
        wk_leaves = Leave.search([
            ('state', '=', 'validate'),
            ('employee_id.company_id', 'in', co_ids),
            ('request_date_from', '<=', monday + timedelta(days=6)),
            ('request_date_to', '>=', monday),
        ] + extra)
        for i in range(7):
            d = monday + timedelta(days=i)
            n = sum(1 for lv in wk_leaves
                    if self._covers(lv, d))
            week.append({'iso': d.isoformat(), 'label': d.strftime('%a'),
                         'is_today': d == today, 'count': n})

        return {
            'out_today': cards,
            'out_today_count': len(out_today),
            'pending': pending,
            'week': week,
        }

    def _covers(self, leave, d):
        df, dt = self._leave_dates(leave)
        return bool(df and dt and df <= d <= dt)

    def _queue(self):
        Leave = self.env['hr.leave']
        co_ids = self._co_ids()
        leaves = Leave.search([
            ('state', 'in', _QUEUE_STATES),
            ('employee_id.company_id', 'in', co_ids),
        ], order='date_from')
        return [self._leave_card(lv) for lv in leaves]

    def _leave_card(self, lv):
        df, dt = self._leave_dates(lv)
        # WF2 P2b (D22): the same words as the time-off form and the
        # employee home ("Waiting for approval", "Second approval").
        state_label = {'confirm': _('Waiting for approval'),
                       'validate1': _('Second approval'),
                       'validate': _('Approved'),
                       'refuse': _('Refused')}.get(lv.state, lv.state)
        # WF2 P6c (D36): sent back, not refused — a mark on the request; it
        # is still refused underneath (`leave_sent_back.py`)
        sent_back = lv._pb_is_sent_back()
        if sent_back:
            state_label = _('Sent back')
        lines = lv._pb_again_lines()
        again = None
        if sent_back and lv._pb_can_ask_again():
            again = lv._pb_again_prefill()
            again['employee_country'] = self._emp_country(lv.employee_id)
            # what the drawer cannot change, said once: "as before"
            again['documents_note'] = _(
                "Documents are not copied. Add them on the new request if "
                "they are still needed.")
        return {
            'id': lv.id,
            'employee': self._emp_card(lv.employee_id),
            'type': self._type_chip(lv.holiday_status_id),
            'date_from': df.isoformat() if df else '',
            'date_to': dt.isoformat() if dt else '',
            'duration': round(lv.number_of_days or 0.0, 2),
            'state': lv.state,
            'state_label': state_label,
            'note': lv.name or '',
            # the one-click buttons are for requests still in the queue
            'in_queue': lv.state in _QUEUE_STATES,
            'can_approve': bool(lv.can_approve),
            'can_refuse': bool(getattr(lv, 'can_refuse', True)),
            # D1 — asked for AFTER the days had gone. A fact written once,
            # when the request was made, so an ordinary request does not
            # become backdated by getting old.
            'backdated': bool(getattr(lv, 'pb_backdated', False)),
            # WF2 P6c: the mark, the reason under it, the two link lines and
            # what "Ask again" fills the "Apply for" drawer with
            'sent_back': sent_back,
            'sent_back_note': lv._pb_sent_back_note() if sent_back else '',
            'again_of': lines['of'],
            'again_as': lines['as'],
            'again': again,
            # …and the certificate, if one came with it. Names only: this
            # card is a queue, and an officer who wants the file opens the
            # request.
            # TIERS T3b D6 (ledger T20): the attachment's own access token,
            # the one link shape that opens for every kind of login
            'papers': [
                {'id': att.id, 'name': att.name or _('Attachment'),
                 'url': '/web/content/%s?download=true&access_token=%s' % (
                     att.id, att.sudo().generate_access_token()[0])}
                for att in lv.supported_attachment_ids[:4]
            ] if 'supported_attachment_ids' in lv._fields else [],
        }

    def _heatmap(self, first, last, extra=None):
        """Department × day counts for the month, from ONE bounded leave scan.
        (read_group cannot EXPAND a multi-day span into per-day buckets, so the
        counts are folded in Python — a deliberate deviation from a plain
        read_group, C18-noted.) ``extra`` = the shared line's scope
        (TIMEOFF2 P1), ANDed on; empty = as before."""
        Leave = self.env['hr.leave']
        co_ids = self._co_ids()
        leaves = Leave.search([
            ('state', 'in', _LIVE_STATES),
            ('employee_id.company_id', 'in', co_ids),
            ('request_date_from', '<=', last),
            ('request_date_to', '>=', first),
        ] + list(extra or []), order='request_date_from', limit=_HEATMAP_SCAN + 1)
        truncated = len(leaves) > _HEATMAP_SCAN
        if truncated:
            leaves = leaves[:_HEATMAP_SCAN]

        n_days = (last - first).days + 1
        day_cols = [{'iso': (first + timedelta(days=i)).isoformat(),
                     'day': (first + timedelta(days=i)).day,
                     'is_weekend': (first + timedelta(days=i)).weekday() >= 5,
                     'is_today': (first + timedelta(days=i)) == date.today()}
                    for i in range(n_days)]

        rows = {}   # dept_name -> [counts per day]
        for lv in leaves:
            dep = lv.employee_id.department_id.name or _('No department')
            df, dt = self._leave_dates(lv)
            if not (df and dt):
                continue
            row = rows.setdefault(dep, [0] * n_days)
            span_start = max(df, first)
            span_end = min(dt, last)
            d = span_start
            while d <= span_end:
                row[(d - first).days] += 1
                d += timedelta(days=1)

        max_count = max((max(r) for r in rows.values()), default=0)
        heat_rows = [{'department': k, 'counts': v}
                     for k, v in sorted(rows.items())]
        return {
            'days': day_cols,
            'rows': heat_rows,
            'max': max_count,
            'truncated': truncated,
        }

    def _balances(self, page):
        """Employee × allocation-based leave type: validated allocations −
        validated taken. Server-paged (never unbounded — the 4.5k demo world).

        WDGAP S5-A: days that have RUN OUT (an allocation whose validity ended
        before today) count no more, and neither do the days taken from them —
        the same rule core's own "balance after" follows, so the HR board, the
        employee page and the manager's "left after this" give one number.
        The kinds are the companies' own and the shared ones (the board used
        to list every company's kinds)."""
        Emp = self.env['hr.employee']
        co_ids = self._co_ids()
        domain = [('active', '=', True), ('company_id', 'in', co_ids)]
        total = Emp.search_count(domain)
        emps = Emp.search(domain, order='name, id',   # A12: a stable tie-breaker
                          offset=page * _BALANCE_PAGE, limit=_BALANCE_PAGE)
        # allocation-based types only (requires_allocation Boolean, C18.22)
        types = self.env['hr.leave.type'].search(
            [('requires_allocation', '=', True),
             '|', ('company_id', '=', False), ('company_id', 'in', co_ids)])
        if not emps or not types:
            return {'page': page, 'page_size': _BALANCE_PAGE, 'total': total,
                    'has_more': (page + 1) * _BALANCE_PAGE < total,
                    'types': [self._type_chip(t) for t in types], 'rows': []}

        # validated allocations + taken, grouped once each (bounded to the page)
        nums = self._pb_balance_numbers(emps.ids, types.ids)

        rows = []
        for e in emps:
            cells = {}
            for t in types:
                n = nums.get((e.id, t.id)) or {}
                a = n.get('allocated', 0.0)
                k = n.get('taken', 0.0)
                # TIMEOFF2 P5: the balance itself (a correction lowers it;
                # with none it is exactly a - k, as before)
                bal = round(n.get('balance', a - k), 2)
                cells[t.id] = {'allocated': round(a, 2), 'taken': round(k, 2),
                               'balance': bal, 'low': bal <= 2.0 and a > 0}
            rows.append({**self._emp_card(e), 'cells': cells})
        return {
            'page': page, 'page_size': _BALANCE_PAGE, 'total': total,
            'has_more': (page + 1) * _BALANCE_PAGE < total,
            'types': [self._type_chip(t) for t in types],
            'rows': rows,
        }

    def _fold_group(self, groups):
        out = {}
        for g in groups:
            emp = g.get('employee_id')
            typ = g.get('holiday_status_id')
            if not (emp and typ):
                continue
            out[(emp[0], typ[0])] = g.get('number_of_days') or 0.0
        return out

    # ------------------------------------------------------------- balances
    # WDGAP S5-A (FACTS finding 5, ledger S5-4). One balance rule for every
    # Payobook reader: "validated allocations minus validated taken", as it
    # always was, LESS the days that have run out. An allocation has run out
    # when its validity ended before today (`date_to < today`); its days no
    # longer count, and nor do the days core charged to it while it was
    # valid (core charges a request to the allocation that runs out first,
    # `hr.employee._get_consumed_leaves`). With no allocation that has run
    # out the answer is EXACTLY the old one, read the old way.

    @api.model
    def _pb_expired_parts(self, emp_ids, type_ids, today=None):
        """``{(employee_id, type_id): (days_ran_out, taken_from_them)}`` —
        empty when nothing has run out, without asking core anything.

        TIMEOFF2 P2 (T0): the answer depends only on rows dated up to the
        last expiry date, so it is remembered per worker process under a
        fingerprint of exactly those rows (count, newest change, id sum of
        the allocations, of the requests up to that date and of the exit
        settlements). Any change to them is a new fingerprint, so a stale
        answer is never served; a request for a FUTURE date — the everyday
        case — leaves the fingerprint, and the answer, as they were."""
        today = today or fields.Date.context_today(self)
        if not emp_ids or not type_ids:
            return {}
        Alloc = self.env['hr.leave.allocation'].sudo()
        expired = Alloc.search([
            ('employee_id', 'in', list(emp_ids)), ('holiday_status_id', 'in', list(type_ids)),
            ('state', '=', 'validate'), ('date_to', '!=', False), ('date_to', '<', today)])
        if not expired:
            return {}
        if any(k.request_unit == 'hour' for k in expired.holiday_status_id):
            # hours become days through the working hours of the day, which
            # the fingerprint does not cover: worked out every time
            return self._pb_expired_fold(self._pb_expired_allocs_compute(expired, today))
        key = self._pb_expired_fingerprint(expired, today)
        hit = _EXPIRED_MEMO.get(key)
        if hit is not None:
            return dict(hit)
        out = self._pb_expired_fold(self._pb_expired_allocs(emp_ids, type_ids, today=today,
                                                            expired=expired))
        if len(_EXPIRED_MEMO) >= _EXPIRED_MEMO_SIZE:
            _EXPIRED_MEMO.pop(next(iter(_EXPIRED_MEMO)))
        _EXPIRED_MEMO[key] = dict(out)
        return out

    @api.model
    def _pb_expired_allocs(self, emp_ids, type_ids, today=None, expired=None):
        """TIMEOFF2 P5: per allocation that has run out, ``{allocation id:
        {'emp', 'type', 'date_to', 'days', 'used', 'corrected'}}`` (days):
        its days, the LEAVE stock charged to it, and the balance corrections
        charged to it (``leave_correction.py``). Remembered like
        ``_pb_expired_parts``, under the same fingerprint plus the
        corrections'."""
        today = today or fields.Date.context_today(self)
        if expired is None:
            if not emp_ids or not type_ids:
                return {}
            expired = self.env['hr.leave.allocation'].sudo().search([
                ('employee_id', 'in', list(emp_ids)), ('holiday_status_id', 'in', list(type_ids)),
                ('state', '=', 'validate'), ('date_to', '!=', False), ('date_to', '<', today)])
        if not expired:
            return {}
        if any(k.request_unit == 'hour' for k in expired.holiday_status_id):
            return self._pb_expired_allocs_compute(expired, today)
        key = ('allocs',) + self._pb_expired_fingerprint(expired, today) \
            + self._pb_correction_fingerprint(expired)
        hit = _EXPIRED_MEMO.get(key)
        if hit is not None:
            return dict(hit)
        out = self._pb_expired_allocs_compute(expired, today)
        if len(_EXPIRED_MEMO) >= _EXPIRED_MEMO_SIZE:
            _EXPIRED_MEMO.pop(next(iter(_EXPIRED_MEMO)))
        _EXPIRED_MEMO[key] = dict(out)
        return out

    def _pb_correction_fingerprint(self, expired):
        if 'pb.leave.correction' not in self.env:
            return ()
        self.env['pb.leave.correction'].flush_model()
        self.env.cr.execute("""SELECT count(*), max(id) FROM pb_leave_correction
                               WHERE employee_id = ANY(%s) AND leave_type_id = ANY(%s)""",
                            [sorted(set(expired.employee_id.ids)), sorted(set(expired.holiday_status_id.ids))])
        return (str(tuple(self.env.cr.fetchone())),)

    def _pb_expired_fold(self, per_alloc):
        """Per allocation → ``{(emp, type): (days_ran_out, taken_from_them)}``
        (the leave only — corrections are not leave)."""
        out = {}
        for row in per_alloc.values():
            key = (row['emp'], row['type'])
            days, used = out.get(key, (0.0, 0.0))
            out[key] = (days + row['days'], used + row['used'])
        return out

    def _pb_expired_allocs_compute(self, expired, today):
        emps = expired.employee_id
        kinds = expired.holiday_status_id
        consumed = emps._get_consumed_leaves(kinds, target_date=today)[0]
        out = {}
        for alloc in expired:
            data = consumed.get(alloc.employee_id, {}).get(alloc.holiday_status_id, {}).get(alloc) or {}
            corr_raw = float(data.get('pb_corrected') or 0.0)
            corr = float(data.get('pb_corrected_days') or 0.0)
            # stock counts the corrections charged to it as taken (so every
            # stock reader sees them); here they are kept apart from the leave
            taken = float(data.get('leaves_taken') or 0.0) - corr_raw
            if alloc.holiday_status_id.request_unit == 'hour' and taken:
                # core counts an hours kind in hours; this board in days
                hours = alloc.number_of_hours_display or 0.0
                per_day = (hours / alloc.number_of_days) if alloc.number_of_days and hours else (
                    alloc.employee_id._get_hours_per_day(alloc.date_from) or 8.0)
                taken = taken / per_day if per_day else 0.0
            out[alloc.id] = {'emp': alloc.employee_id.id, 'type': alloc.holiday_status_id.id,
                             'date_to': alloc.date_to, 'days': alloc.number_of_days or 0.0,
                             'used': taken, 'corrected': corr}
        return out

    def _pb_expired_fingerprint(self, expired, today):
        emp_ids = sorted(set(expired.employee_id.ids))
        type_ids = sorted(set(expired.holiday_status_id.ids))
        last = max(expired.mapped('date_to'))
        cr = self.env.cr
        self.env.flush_all()
        parts = [self.env.cr.dbname, str(today), hash(tuple(emp_ids)), tuple(type_ids), str(last)]
        cr.execute("""SELECT count(*), max(write_date), sum(id) FROM hr_leave_allocation
                       WHERE employee_id = ANY(%s) AND holiday_status_id = ANY(%s)""",
                   [emp_ids, type_ids])
        parts.append(tuple(cr.fetchone()))
        cr.execute("""SELECT count(*), max(write_date), sum(id) FROM hr_leave
                       WHERE employee_id = ANY(%s) AND holiday_status_id = ANY(%s)
                         AND request_date_from <= %s""",
                   [emp_ids, type_ids, last])
        parts.append(tuple(cr.fetchone()))
        if 'pb.leave.policy.settlement' in self.env:
            cr.execute("""SELECT count(*), max(write_date), sum(id) FROM pb_leave_policy_settlement
                           WHERE employee_id = ANY(%s)""", [emp_ids])
            parts.append(tuple(cr.fetchone()))
        return tuple(str(p) for p in parts)

    def _pb_expired_compute(self, expired, today):
        """Kept for its callers: the folded answer, worked out now."""
        return self._pb_expired_fold(self._pb_expired_allocs_compute(expired, today))

    @api.model
    def _pb_next_year_reservations(self, emp_ids, type_ids, today=None):
        """Keep January reservations off the current year's ledger."""
        year = (today or fields.Date.today()).year + 1
        jobs = self.env['pb.leave.policy.year.opening'].sudo().search([
            ('employee_id', 'in', list(emp_ids)), ('leave_type_id', 'in', list(type_ids)),
            ('year', '=', year), ('state', '=', 'scheduled')])
        enabled = jobs.company_id.filtered(lambda c: jobs._planning(c, year)['enabled'])
        jobs = jobs.filtered(lambda j: j.company_id in enabled)
        if not jobs:
            return {}
        pairs = {(j.employee_id.id, j.leave_type_id.id) for j in jobs}
        out = {}
        for emp, kind, state, days in self.env['hr.leave'].sudo()._read_group([
                ('employee_id', 'in', jobs.employee_id.ids), ('holiday_status_id', 'in', jobs.leave_type_id.ids),
                ('request_date_from', '>=', date(year, 1, 1)), ('request_date_to', '<=', date(year, 12, 31)),
                ('state', 'in', ['confirm', 'validate1', 'validate'])],
                ['employee_id', 'holiday_status_id', 'state'], ['number_of_days:sum']):
            key = (emp.id, kind.id)
            if key in pairs:
                out.setdefault(key, dict(booked=0., waiting=0.))['booked' if state == 'validate' else 'waiting'] += days
        return out

    @api.model
    def _pb_balance_numbers(self, emp_ids, type_ids, today=None):
        """``{(employee_id, type_id): {'allocated', 'taken', 'balance'}}`` for
        every pair that has an allocation or a taken day (sudo read; the
        caller has already decided the reader may see these people)."""
        emp_ids, type_ids = list(emp_ids or []), list(type_ids or [])
        if not emp_ids or not type_ids:
            return {}
        # TIMEOFF2 P1: `_read_group` instead of the legacy `read_group` —
        # the same SQL sums, without fetching every employee's and kind's
        # display name (0.29 s → 0.014 s for 600 people). Output unchanged
        # (checked on a seeded copy, report T1).
        domain = [('employee_id', 'in', emp_ids), ('state', '=', 'validate'),
                  ('holiday_status_id', 'in', type_ids)]

        def sums(Model):
            return {(e.id, t.id): (days or 0.0) for e, t, days in Model.sudo()._read_group(
                domain, ['employee_id', 'holiday_status_id'], ['number_of_days:sum'])
                if e and t}
        alloc = sums(self.env['hr.leave.allocation'])
        taken = sums(self.env['hr.leave'])
        for key, reserved in self._pb_next_year_reservations(emp_ids, type_ids, today).items():
            taken[key] = taken.get(key, 0) - reserved['booked']
        gone = self._pb_expired_parts(emp_ids, type_ids, today=today)
        # TIMEOFF2 P5: days taken away by HR (balance corrections) that still
        # count — none on a database without corrections, and then every
        # number below is exactly the old one
        corrected = self._pb_correction_live(emp_ids, type_ids, today=today)
        out = {}
        for key in set(alloc) | set(taken) | set(corrected):
            a = alloc.get(key, 0.0)
            k = taken.get(key, 0.0)
            if key in gone:
                a -= gone[key][0]
                k -= gone[key][1]
            a, k = round(max(a, 0.0), 4), round(max(k, 0.0), 4)
            c = round(corrected.get(key, 0.0), 4)
            out[key] = {'allocated': a, 'taken': k, 'balance': round(a - k - c, 4)}
            if c:
                out[key]['corrected'] = c
        return out

    @api.model
    def _pb_correction_live(self, emp_ids, type_ids, today=None):
        """TIMEOFF2 P5: ``{(emp, type): days}`` taken away by balance
        corrections that still count today — all of them, less the part stock
        charged to an allocation that has since run out (those days went with
        it, ``_pb_expired_parts`` already dropped them)."""
        if 'pb.leave.correction' not in self.env or not emp_ids or not type_ids:
            return {}
        today = today or fields.Date.context_today(self)
        Corr = self.env['pb.leave.correction'].sudo()
        total = {(e.id, t.id): (days or 0.0) for e, t, days in Corr._read_group(
            [('employee_id', 'in', list(emp_ids)), ('leave_type_id', 'in', list(type_ids)),
             ('kind', '=', 'remove')], ['employee_id', 'leave_type_id'], ['days:sum']) if e and t}
        if not total:
            return {}
        emps = sorted({k[0] for k in total})
        kinds = sorted({k[1] for k in total})
        for row in self._pb_expired_allocs(emps, kinds, today=today).values():
            key = (row['emp'], row['type'])
            if key in total:
                total[key] -= row['corrected']
        return {k: round(max(v, 0.0), 4) for k, v in total.items() if v > 0.00001}

    def _apply_types(self):
        """Leave types offered in apply-for, company-scoped. Each carries its
        country; the drawer offers only the picked employee's."""
        co_ids = self._co_ids()
        types = self.env['hr.leave.type'].search(
            ['|', ('company_id', '=', False), ('company_id', 'in', co_ids)],
            order='name')
        return [dict(self._type_chip(t), country=self._type_country(t))
                for t in types]

    # ------------------------------------------------------------- the filter panel
    # FILTER wave 7 (2026-10-31). The queue used to be every waiting request
    # of the companies, in one unbounded list with no filter, search or
    # order. It now sits on the shared filter panel. The panel reads the way
    # the board always read: behind `_require_officer`, then sudo, with the
    # board's company scope carried in the base domain (ledger §3a, counts
    # under sudo). Its first view, "Waiting for approval", is the queue
    # exactly as it was.

    @api.model
    def _pbf_records(self):
        # every kit call (layout, counts, find) passes the officer gate first
        self._require_officer()
        return self.env['hr.leave'].sudo()

    def _pbf_model(self):
        return 'hr.leave'

    def _pbf_screen(self):
        return 'leavequeue'

    def _pbf_base_domain(self):
        # TIMEOFF2 P1: the shared line's scope rides on the kit's context
        # (`pbf_ctx.scope`), so the panel's counts narrow with the queue.
        # No scope in the context = the domain as it always was.
        scope = self._pbf_ctx().get('scope')
        return [('employee_id.company_id', 'in', self._co_ids()),
                ('state', 'in', list(_PANEL_STATES))] + self._scope_leave_domain(scope)

    def _pbf_search_fields(self):
        return ['employee_id.name', 'name', 'holiday_status_id.name',
                'department_id.name']

    def _pbf_sorts(self):
        return [
            {'key': 'soonest', 'label': _('First day soonest'),
             'order': 'date_from asc, id asc'},
            {'key': 'latest', 'label': _('First day latest'),
             'order': 'date_from desc, id desc'},
            {'key': 'longest', 'label': _('Longest first'),
             'order': 'number_of_days desc, date_from asc, id asc'},
            {'key': 'newest', 'label': _('Newest request first'),
             'order': 'create_date desc, id desc'},
            {'key': 'name', 'label': _('Name A–Z'),
             'order': 'employee_id, date_from asc, id asc'},
        ]

    def _pbf_spec(self):
        return [
            # ---- pinned: where it is, what kind, which team
            {'key': 'status', 'label': _('Status'), 'icon': 'listChecks',
             'group': 'other', 'type': 'choice', 'pinned': True,
             'options': [
                 # WF2 P2b (D22): the form's and the board's own words
                 {'value': 'confirm', 'label': _('Waiting for approval'),
                  'tone': 'amber',
                  'domain': [('state', '=', 'confirm')]},
                 {'value': 'validate1', 'label': _('Second approval'),
                  'tone': 'blue',
                  'domain': [('state', '=', 'validate1')]},
                 {'value': 'validate', 'label': _('Approved'), 'tone': 'green',
                  'domain': [('state', '=', 'validate')]},
                 # WF2 P6c (D36): "Refused" is a real refusal only; a
                 # request sent back to the employee has its own value
                 {'value': 'sent_back', 'label': _('Sent back'),
                  'tone': 'amber',
                  'domain': [('state', '=', 'refuse'),
                             ('pb_sent_back', '=', True)]},
                 {'value': 'refuse', 'label': _('Refused'), 'tone': 'rose',
                  'domain': [('state', '=', 'refuse'),
                             ('pb_sent_back', '=', False)]},
             ]},
            {'key': 'type', 'label': _('Leave type'), 'icon': 'umbrella',
             'group': 'other', 'type': 'many2one', 'path': 'holiday_status_id',
             'pinned': True, 'label_sudo': True},
            {'key': 'department', 'label': _('Department'), 'icon': 'building',
             'group': 'people', 'type': 'many2one', 'path': 'department_id',
             'pinned': True, 'label_sudo': True, 'none_label': _('No department')},
            # ---- more filters
            {'key': 'employee', 'label': _('Who is asking'), 'icon': 'user',
             'group': 'people', 'type': 'many2one', 'path': 'employee_id',
             'label_sudo': True},
            {'key': 'from', 'label': _('First day'), 'icon': 'calendar',
             'group': 'dates', 'type': 'date', 'path': 'request_date_from',
             'presets': ['today', 'this_week', 'next_7', 'next_30', 'this_month',
                         'later', 'last_month', 'last_90', 'passed']},
            {'key': 'to', 'label': _('Last day'), 'icon': 'calendarClock',
             'group': 'dates', 'type': 'date', 'path': 'request_date_to',
             'presets': ['today', 'this_week', 'next_7', 'next_30', 'this_month',
                         'later', 'last_month', 'last_90', 'passed']},
            {'key': 'days', 'label': _('How many days'), 'icon': 'hash',
             'group': 'other', 'type': 'number', 'path': 'number_of_days'},
            {'key': 'backdated', 'label': _('Asked for afterwards'), 'icon': 'history',
             'group': 'other', 'type': 'choice', 'requires': ['pb_backdated'],
             'help': _('Asked for after the days had gone. The pay for those '
                       'days may already have been worked out.'),
             'options': [
                 {'value': 'yes', 'label': _('Backdated'), 'tone': 'amber',
                  'domain': [('pb_backdated', '=', True)]},
                 {'value': 'no', 'label': _('Asked for in advance'), 'tone': 'slate',
                  'domain': [('pb_backdated', '=', False)]},
             ]},
            # the papers a request came with (a certificate, a letter) are its
            # own attachments (`supported_attachment_ids` is computed, not
            # stored, so it cannot be searched)
            {'key': 'papers', 'label': _('Papers'), 'icon': 'paperclip',
             'group': 'other', 'type': 'choice', 'requires': ['attachment_ids'],
             'options': [
                 {'value': 'yes', 'label': _('Papers attached'), 'tone': 'blue',
                  'domain': [('attachment_ids', '!=', False)]},
                 {'value': 'no', 'label': _('No papers'), 'tone': 'slate',
                  'domain': [('attachment_ids', '=', False)]},
             ]},
            {'key': 'company', 'label': _('Company'), 'icon': 'landmark',
             'group': 'work', 'type': 'many2one', 'path': 'employee_company_id',
             'label_sudo': True},
        ]

    def _pbf_builtin_views(self):
        waiting = list(_QUEUE_STATES)
        return [
            {'key': 'waiting', 'label': _('Waiting for approval'), 'icon': 'inbox',
             'filters': {'status': waiting}},
            {'key': 'backdated', 'label': _('Backdated requests'), 'icon': 'history',
             'filters': {'status': waiting, 'backdated': ['yes']}},
            {'key': 'week', 'label': _('Starting this week'), 'icon': 'calendar',
             'filters': {'status': waiting + ['validate'], 'from': {'preset': 'this_week'}}},
            {'key': 'approved', 'label': _('Approved this month'), 'icon': 'checkCircle',
             'filters': {'status': ['validate'], 'from': {'preset': 'this_month'}}},
            # WF2 P6c (D36): beside "Refused", which now shows only real
            # refusals
            {'key': 'sent_back', 'label': _('Sent back'), 'icon': 'undo',
             'filters': {'status': ['sent_back']}},
            {'key': 'refused', 'label': _('Refused'), 'icon': 'xCircle',
             'filters': {'status': ['refuse']}},
        ]

    @api.model
    def pbf_layout(self):
        try:
            self._require_officer()
        except AccessError as e:
            return {'refused': str(e.args[0] if e.args else e)}
        return super().pbf_layout()

    @api.model
    def get_queue_page(self, filters=None, search=None, sort=None, offset=0,
                       limit=_QUEUE_PAGE, scope=None):
        """One page of queue cards for the panel's state (same gate, same
        sudo read, same card as the board's queue). TIMEOFF2 P1: ``scope``
        (the shared line) narrows it; ``None`` = as before."""
        self._require_officer()
        su = self.sudo()
        if scope:
            # the same scope the kit's counts read from its context
            su = su.with_context(pbf_ctx=dict(su._pbf_ctx(), scope=scope))
        Leave = su._pbf_records()
        try:
            offset = max(0, int(offset or 0))
            limit = max(1, min(int(limit or _QUEUE_PAGE), 200))
        except (TypeError, ValueError):
            offset, limit = 0, _QUEUE_PAGE
        filters = filters if isinstance(filters, dict) else {}
        domain = su.pbf_domain(filters, search)
        leaves = Leave.search(domain, order=su.pbf_order(sort) or 'date_from asc, id asc',
                              offset=offset, limit=limit)
        cards = [su._leave_card(lv) for lv in leaves]
        # TIMEOFF2 P2: what is left and who else is off, for the requests
        # still waiting — one batch for the page (R14), an additive key
        self._approved_controls(cards)
        ctx = su._queue_ctx(leaves)
        for card in cards:
            card['ctx'] = ctx.get(card['id']) or False
        return {
            'cards': cards,
            'total': Leave.search_count(domain),
            'offset': offset,
        }

    # ------------------------------------------------------------- act
    @api.model
    def act(self, leave_id, action, note=False):
        """Drive a leave via core hr.leave's OWN action AS THE REAL USER (C18.17).
        Whitelist only — the installed hr_holidays folds 1st/2nd approval into
        action_approve (there is no public action_validate here), so a single
        'approve' advances one tier and the model decides the resulting state."""
        self._require_officer()
        whitelist = {'approve': 'action_approve', 'refuse': 'action_refuse'}
        if action not in whitelist:
            raise AccessError(_("Unknown action."))
        leave = self.env['hr.leave'].browse(int(leave_id)).exists()
        if not leave:
            raise UserError(_("This leave request no longer exists."))
        if leave.state not in _QUEUE_STATES:
            if leave.sudo()._leave_open_request():
                raise UserError(self._pb_waiting_for(leave))
            raise UserError(_('This request is no longer waiting for approval.'))
        if action == 'refuse' and not (note and note.strip()):
            raise UserError(_("A reason is required to refuse a leave request."))
        try:
            getattr(leave, whitelist[action])()   # the model's own error surfaces verbatim
        except AccessError:
            # TIMEOFF2 P3 (ruling A17): a request on the approval route whose
            # step is someone else's gets a plain sentence, never the access
            # message (which is written for programmers)
            if not self._pb_routed(leave):
                raise
            raise UserError(self._pb_waiting_for(leave))
        # persist the refusal reason as an internal log note (existing core API,
        # no new mail code; mt_note does not email non-followers, and demo
        # employees are email-free — mail-safe, C18.47/48)
        if action == 'refuse' and note:
            try:
                leave.message_post(body=note, subtype_xmlid='mail.mt_note')
            except Exception:
                pass
        result = {'ok': True, 'id': leave.id, 'state': leave.state}
        if action == 'approve' and leave.state in _QUEUE_STATES:
            result['next_step'] = self._next_approval_step(leave)
        return result

    def _next_approval_step(self, leave):
        # A route can keep the leave in 'confirm'. Read only what this
        # officer may see, even after their part of the route has ended.
        if leave.state == 'validate1':
            return _('second approval')
        try:
            request = leave._leave_open_request()
            if request:
                active = request.step_ids.filtered(lambda s: s.status == 'active')
                return active.sorted('sequence')[:1].title if active else False
        except (AccessError, UserError):
            return False
        return False

    @api.model
    def apply_on_behalf(self, employee_id, type_id, date_from, date_to, note=False,
                        again_of=False, period_from=None, period_to=None,
                        hour_from=None, hour_to=None, files=None):
        """Create a leave for an employee AS THE REAL USER (no sudo). Core
        validation (overlap, balance, calendar) surfaces verbatim; the created
        leave defaults to 'confirm' (To Approve) — the installed hr_holidays has
        no separate action_confirm.

        WF2 P6c (D36): ``again_of`` = the sent-back request this one asks
        again ("Ask again" on a card). The new request names it; hr.leave's
        own ``create`` refuses anything but a sent-back request of the same
        person, once. The part of the day / the times are kept as before when
        the kind and the days are unchanged and none was given.

        TIMEOFF2 P2: OPTIONAL ``period_from`` / ``period_to`` (half-day
        kinds), ``hour_from`` / ``hour_to`` (hour kinds) — built by the SAME
        builder as the employee's own form — and ``files`` (``[{name, data}]``,
        base64), checked by the employee form's own document checks. Called
        without them it behaves exactly as before (R7)."""
        self._require_officer()
        emp = self.env['hr.employee'].browse(int(employee_id)).exists()
        if not emp:
            raise UserError(_("Select an employee."))
        if not type_id:
            raise UserError(_("Select a leave type."))
        if not (date_from and date_to):
            raise UserError(_("Pick a start and end date."))
        lt = self.env['hr.leave.type'].browse(int(type_id)).exists()
        type_country = self._type_country(lt) if lt else ''
        if type_country and type_country != self._emp_country(emp.sudo()):
            raise UserError(_("This leave type is for employees in another country."))
        vals = {
            'employee_id': emp.id,
            'holiday_status_id': int(type_id),
            'request_date_from': date_from,
            'request_date_to': date_to,
            'name': note or _('Filed by HR'),
        }
        parts = (period_from, period_to, hour_from, hour_to)
        if lt and any(p is not None for p in parts):
            df, dt = self._pb_dates(date_from, date_to)
            vals.update(self._pb_request_vals(emp.sudo(), lt.sudo(), df, dt, *parts))
            vals['request_date_from'], vals['request_date_to'] = date_from, date_to
        clean = []
        if files:
            clean = self._pb_check_leave_files(self._pb_decode_files(files))
        if again_of:
            old = self.env['hr.leave'].sudo().browse(int(again_of)).exists()
            if not old:
                raise UserError(_(
                    "Only a request that was sent back can be asked again."))
            vals['pb_again_of_id'] = old.id
            old._pb_again_carry(vals)
        leave = self.env['hr.leave'].create(vals)
        # belt-and-braces: the installed core creates at 'confirm', but honour an
        # action_confirm if a future core adds one.
        if hasattr(leave, 'action_confirm'):
            leave.action_confirm()
        if clean:
            self._pb_attach_leave_files(leave, clean, as_user=True)
        return {'ok': True, 'id': leave.id, 'state': leave.state}

    @api.model
    def get_balances_page(self, page):
        self._require_officer()
        return self.sudo()._balances(int(page or 0))

    @api.model
    def search_employees(self, query, limit=8):
        """Typeahead for apply-for, company-scoped (read → sudo)."""
        self._require_officer()
        query = (query or '').strip()
        if not query:
            return []
        emps = self.sudo().env['hr.employee'].search([
            ('active', '=', True),
            ('company_id', 'in', self._co_ids()),
            ('name', 'ilike', query),
        ], order='name', limit=int(limit))
        return [dict(self._emp_card(e), country=self._emp_country(e)) for e in emps]
