# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 5 — the path-to-payroll strip above every Timesheets tab.

For the period in view it answers, in five small steps, how far the period is
from payroll:

  1. Clock records in   — how many clock records the period holds.
  2. Exceptions fixed   — the Exceptions tab's own count: the SAME function
                          (`pb.attendance.flow._open_exceptions`) with the SAME
                          filters as the tab under the strip (fix round 1, A2).
  3. Overtime approved  — overtime that still stops the pay run: not sent yet
                          (draft) and waiting for a decision (fix round 1, B2).
  4. Period closed      — days locked on the Close screen.
  5. Sent to payroll    — payslips made for the period; payslips whose clock
                          hours changed since they were worked out say so
                          (fix round 1, B1).

THE SCOPE follows the tab under the strip (A2):
  * Exceptions, Import and the other tabs — the shared context: week,
    department, picked person (exactly what the Exceptions tab reads);
  * Timeline and Hours grid — their own period, filters, search and "Show"
    choice (`pb.time.review._count_people`, the people the grid's own
    "N to fix" counts).

ONE COUNT, ONE RUN (stages 4 + 5 merged): the screen under the strip hands
over the "to fix" it already has from the same function (`scope['fix']`: the
grid's `get_period_counts`, or the tab badge's `get_hub_summary`), so the
engine runs once per screen for that number.

ACCESS (fix round 1, B3): a step whose screen the reader cannot open shows no
number and no link — never a count the reader could not see there.

ONE read (`get_payroll_path`), a handful of batched queries, no per-row work.
"""

from datetime import timedelta

import pytz
from babel.numbers import format_decimal

from odoo import _, api, fields, models

from .time_format import day_label

# The shell's overtime desk and Close lenses are offered to these groups
# (pb_mission LENSES); a step the reader could not open shows nothing.
_DESK_GROUPS = ('hr_attendance.group_hr_attendance_manager',
                'om_hr_payroll.group_hr_payroll_manager')
# Longest period the strip reads (a month is 31 days; anything longer is cut).
_MAX_DAYS = 42
# How many draft payslips the strip checks for "calculate again" (each check
# reads that person's clock facts); beyond it the step says the plain count.
_STALE_CHECK_MAX = 200
# The Hours grid / Timeline "Show" choices (`pb.time.review` focus).
_FOCUS = ('all', 'entries', 'review', 'excess')


class PbTimeHubPayrollPath(models.AbstractModel):
    _inherit = 'pb.time.hub'

    # ----------------------------------------------------------- helpers
    @api.model
    def _path_can_desk(self):
        u = self.env.user
        if u._is_admin():
            return True
        for g in _DESK_GROUPS:
            try:
                if u.has_group(g):
                    return True
            except (ValueError, KeyError):
                continue
        return False

    @api.model
    def _path_people(self, department_ids, employee_id=False):
        """Active employees of the reader's companies, narrowed to the
        departments (and the picked person) in view. Sudo, like every hub
        read; gated by the caller."""
        dom = [('company_id', 'in', self._company_ids())]
        if department_ids:
            dom.append(('department_id', 'child_of', department_ids))
        if employee_id:
            dom.append(('id', '=', int(employee_id)))
        return self.env['hr.employee'].sudo().search(dom)

    @api.model
    def _path_review_people(self, df, dt, scope):
        """The Timeline / Hours grid's own people: its filters, search and
        "Show" choice — the very people its "N to fix" counts
        (`pb.time.review._count_people`, stages 4 + 5 merged) — narrowed to
        the picked person when one is open (the badge and the Exceptions tab
        follow that person too, so all three say the same number)."""
        emps = self.env['pb.time.review']._count_people(
            df.isoformat(), dt.isoformat(), scope.get('filters') or {},
            scope.get('search') or '', scope.get('focus') or 'all')
        if scope.get('employee_id'):
            emps = emps.filtered(lambda e: e.id == scope['employee_id'])
        return emps

    @api.model
    def _path_clock_count(self, emps, df, dt):
        """Clock records whose LOCAL day is in [df, dt]: one exact count per
        time zone (the zone that decides each person's day), never a row
        loop."""
        if not emps:
            return 0
        Att = self.env['hr.attendance']
        cache, by_zone = {}, {}
        for emp in emps:
            tzinfo = Att._pb_local_tz(emp, cache)
            by_zone.setdefault(str(tzinfo), [tzinfo, []])[1].append(emp.id)
        n = 0
        Sudo = Att.sudo()
        for tzinfo, ids in by_zone.values():
            bounds = []
            for day in (df, dt + timedelta(days=1)):
                local = fields.Datetime.to_datetime(day)
                local = tzinfo.localize(local) if hasattr(tzinfo, 'localize') \
                    else local.replace(tzinfo=tzinfo)
                bounds.append(local.astimezone(pytz.UTC).replace(tzinfo=None))
            n += Sudo.search_count([('employee_id', 'in', ids),
                                    ('check_in', '>=', bounds[0]), ('check_in', '<', bounds[1])])
        return n

    @api.model
    def _path_num(self, n):
        """A count in the reader's own number style ("1,240" / "1.240")."""
        try:
            return format_decimal(n, locale=(self.env.lang or 'en_US'))
        except Exception:  # noqa: BLE001 — an odd language code falls back
            return str(n)

    @api.model
    def _path_exceptions(self, df, dt, scope, emps=None):
        """(count, first day) — the Exceptions tab's own function, with the
        filters of the tab under the strip.

        `scope['known']` (stages 4 + 5 merged): the number the screen under
        the strip already has from THE same function for exactly this period
        and these people (the Hours grid's / Timeline's "N to fix", or the
        tab badge's), so the engine is not run a second time for one number.
        Only a plain count and a day inside the period are taken; it is the
        reader's own screen talking to itself, never a way to see more.

        Fix round 2 (F2): on every tab the number is the WHOLE count for the
        period and filters — `_open_exceptions` never cuts a count at the
        Exceptions list's 400-person limit, and the badge's number handed
        over here is that same whole count."""
        known = scope.get('known')
        if known:
            return known['n'], known['first']
        Flow = self.env['pb.attendance.flow']
        if scope.get('review'):
            rows, _emps, _t = Flow._open_exceptions(
                df, dt, within=emps if emps is not None else self._path_review_people(df, dt, scope))
        else:
            rows, _emps, _t = Flow._open_exceptions(
                df, dt, scope.get('department_id') or False, scope.get('employee_id') or False)
        first = min((str(r['date']) for r in rows if r.get('date')), default=False)
        return len(rows), first

    @api.model
    def _path_scope(self, scope):
        """The scope argument, cleaned: {review, filters, search} for the
        Timeline / Hours grid, {department_id, employee_id} otherwise. A
        plain list is the old call (departments only)."""
        if isinstance(scope, (list, tuple)) or not isinstance(scope, dict):
            ids = scope if isinstance(scope, (list, tuple)) else ([scope] if scope else [])
            ids = [int(d) for d in ids
                   if isinstance(d, int) or (isinstance(d, str) and d.isdigit())]
            if len(ids) > 1:
                return {'review': True, 'filters': {'department': ids}, 'search': '',
                        'focus': 'all', 'employee_id': False, 'known': None}
            return {'review': False, 'department_id': ids[0] if ids else False,
                    'employee_id': False, 'known': None}

        def _int(v):
            try:
                return int(v) if v and not isinstance(v, bool) else False
            except (TypeError, ValueError):
                return False
        if scope.get('review'):
            filters = scope.get('filters') if isinstance(scope.get('filters'), dict) else {}
            search = scope.get('search') if isinstance(scope.get('search'), str) else ''
            focus = scope.get('focus') if scope.get('focus') in _FOCUS else 'all'
            return {'review': True, 'filters': filters, 'search': search[:128], 'focus': focus,
                    'employee_id': _int(scope.get('employee_id')), 'known': scope.get('fix')}
        return {'review': False, 'department_id': _int(scope.get('department_id')),
                'employee_id': _int(scope.get('employee_id')), 'known': scope.get('fix')}

    @api.model
    def _path_known(self, known, df, dt):
        """The screen's own "to fix" answer, if it is a plain one: {n, first}
        with a whole number and a first day inside the period (or none)."""
        if not isinstance(known, dict):
            return None
        n = known.get('n')
        if isinstance(n, bool) or not isinstance(n, int) or n < 0:
            return None
        first = known.get('first') or False
        if first:
            try:
                day = fields.Date.to_date(first) if isinstance(first, str) else None
            except (TypeError, ValueError):
                day = None
            if not day or not (df <= day <= dt):
                return None
            first = day.isoformat()
        if n and not first:
            return None
        return {'n': n, 'first': first if n else False}

    @api.model
    def _path_hidden(self, key, label):
        """B3: a step the reader cannot open — no number, no link, no tick."""
        return {'key': key, 'label': label, 'n': None, 'done': False, 'hidden': True,
                'value': _("Managers only"), 'link': False}

    # -------------------------------------------------------------- read
    @api.model
    def get_payroll_path(self, date_from, date_to, scope=False):
        """The strip's five steps for [date_from, date_to]. A READ (W21).

        Step = {key, label, value, done, n, link, hidden}; `link` is {lens} for
        a hub tab, {shell, day} for a Workforce screen, or False when the
        reader cannot open the screen that clears the step.
        """
        self._require_officer()
        df = fields.Date.to_date(date_from) or fields.Date.context_today(self)
        dt = fields.Date.to_date(date_to) or df
        if dt < df:
            df, dt = dt, df
        if (dt - df).days >= _MAX_DAYS:
            dt = df + timedelta(days=_MAX_DAYS - 1)
        scope = self._path_scope(scope)
        # the grid's own count covers its whole list, not one picked person
        scope['known'] = (None if scope['review'] and scope['employee_id']
                          else self._path_known(scope.get('known'), df, dt))
        today = fields.Date.context_today(self)
        can_desk = self._path_can_desk()
        if scope['review']:
            emps = self._path_review_people(df, dt, scope)
        else:
            emps = self._path_people(
                [scope['department_id']] if scope['department_id'] else [],
                scope['employee_id'])
        steps = []

        # 1. clock records in
        n = self._path_clock_count(emps, df, dt)
        steps.append({
            'key': 'clock', 'label': _("Clock records in"), 'n': n, 'done': bool(n),
            'value': (_("1 record") if n == 1 else _("%s records", self._path_num(n))) if n
            else _("None yet"),
            'link': {'lens': 'import'},
        })

        # 2. exceptions fixed — the Exceptions tab's own count
        n, first = self._path_exceptions(df, dt, scope, emps if scope['review'] else None)
        steps.append({
            'key': 'exceptions', 'label': _("Exceptions fixed"), 'n': n, 'done': not n,
            'value': _("%s to fix", self._path_num(n)) if n else _("All fixed"),
            'link': {'lens': 'exceptions', 'day': first or df.isoformat()},
        })

        # 3. overtime approved — what still stops the pay run (B2)
        if not can_desk:
            steps.append(self._path_hidden('overtime', _("Overtime approved")))
        else:
            OT = self.env['hr.overtime.request'].sudo()
            base = [('employee_id', 'in', emps.ids), ('date', '>=', df), ('date', '<=', dt)]
            n_draft = OT.search_count(base + [('state', '=', 'draft')]) if emps else 0
            n_wait = OT.search_count(base + [('state', '=', 'submitted')]) if emps else 0
            parts = []
            if n_draft:
                parts.append(_("%s not sent yet", self._path_num(n_draft)))
            if n_wait:
                parts.append(_("%s waiting", self._path_num(n_wait)))
            steps.append({
                'key': 'overtime', 'label': _("Overtime approved"), 'n': n_draft + n_wait,
                'done': not (n_draft or n_wait),
                'value': ' · '.join(parts) if parts else _("Nothing waiting"),
                'link': {'shell': 'overtime'},
            })

        # 4. period closed (pb_close, soft hook) — only days that have ended
        # can be closed; a period still to come says "Not yet"
        if 'pb.wf.lock' in self.env and not can_desk:
            steps.append(self._path_hidden('closed', _("Period closed")))
        elif 'pb.wf.lock' in self.env:
            last = min(dt, today)
            days = [df + timedelta(days=i) for i in range((last - df).days + 1)] if last >= df else []
            co_ids = list(set(emps.company_id.ids)) or self._company_ids()
            closed_day, n_closed, first_open = False, 0, False
            if days:
                Lock = self.env['pb.wf.lock'].sudo()
                locks = Lock.search([('company_id', 'in', co_ids), ('date', 'in', days),
                                     ('state', '=', 'locked')])
                per_day = {}
                for lk in locks:
                    per_day.setdefault(lk.date, set()).add(lk.company_id.id)
                need = set(co_ids)
                for d in days:
                    if need <= per_day.get(d, set()):
                        n_closed += 1
                    elif not first_open:
                        first_open = d
                if locks and n_closed == len(days):
                    closed_day = max(locks.mapped('locked_on'))
            if not days:
                value, done = _("Not yet"), False
            elif n_closed == len(days):
                tz = pytz.timezone(self.env.user.tz or 'UTC')
                on = pytz.UTC.localize(closed_day).astimezone(tz).date() if closed_day else last
                value, done = _("Closed %s", day_label(self.env, on)), True
            elif n_closed:
                value, done = _("%(n)s of %(m)s days", n=n_closed, m=len(days)), False
            else:
                value, done = _("Not closed"), False
            steps.append({
                'key': 'closed', 'label': _("Period closed"), 'n': n_closed, 'done': done,
                'value': value,
                'link': {'shell': 'close', 'day': (first_open or df).isoformat()},
            })

        # 5. sent to payroll — payslips made for the period; a draft whose
        # clock hours changed since it was worked out must be worked out again
        if 'hr.payslip' in self.env and not can_desk:
            steps.append(self._path_hidden('payroll', _("Sent to payroll")))
        elif 'hr.payslip' in self.env:
            Slip = self.env['hr.payslip'].sudo()
            dom = [('employee_id', 'in', emps.ids),
                   ('date_from', '<=', dt), ('date_to', '>=', df)]
            if 'state' in Slip._fields:
                dom.append(('state', '!=', 'cancel'))
            slips = Slip.search(dom) if emps else Slip
            n = len(slips)
            stale = 0
            if 'pb_clock_stamp' in Slip._fields:
                todo = slips.filtered(lambda s: s.state == 'draft' and s.pb_clock_stamp)
                for s in todo[:_STALE_CHECK_MAX]:
                    try:
                        if s._pb_clock_current_stamp() != s.pb_clock_stamp:
                            stale += 1
                    except Exception:  # noqa: BLE001 — a check that fails says nothing
                        continue
            if stale:
                value, done = _("%s to calculate again", self._path_num(stale)), False
            elif n:
                value, done = (_("1 payslip") if n == 1
                               else _("%s payslips", self._path_num(n))), True
            else:
                value, done = _("Not yet"), False
            steps.append({
                'key': 'payroll', 'label': _("Sent to payroll"), 'n': n, 'done': done,
                'value': value,
                'link': {'shell': 'close', 'day': df.isoformat()},
            })

        first_todo = next((s['key'] for s in steps
                           if not s['done'] and not s.get('hidden')), False)
        return {
            'date_from': df.isoformat(),
            'date_to': dt.isoformat(),
            'current': first_todo,
            'steps': steps,
        }
