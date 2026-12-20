# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""pb.time.hub — RPC facade for the Time hub cockpit (Workforce P1a).

The Time hub is ONE surface with lens tabs over the attendance dataset: it
absorbs Timecards, Weekly Entry and Attendance Control. The lenses keep calling
their own facades (``hr.attendance.weekentry``, ``pb.attendance.flow``) — this
model only owns what is genuinely the HUB's: the exception ribbon that sits
above every lens, and the person drawer that any avatar in any lens opens.

THE PERSON-WEEK DATA CONTRACT (inherited by every future phase — do not drift)
---------------------------------------------------------------------------
For one employee-week, per day:

  ``sched``    hr.shift.planning ``planned_hours`` for that calendar day, over
               shifts in state published/completed. ``0`` when the day is
               unplanned — the drawer renders that as "—", never as a 0-hour
               shortfall, because "no shift" and "a 0 h shift" are different
               facts.
  ``entered``  the SAME number the Week-Grid lens edits: the wall-clock span
               ``check_out - check_in`` of the day's hr.attendance rows,
               computed by calling ``hr.attendance.weekentry._att_hours`` rather
               than re-deriving it, so the two surfaces can never disagree.
  ``actual``   the sum of Odoo's own ``worked_hours`` for the same rows.
  ``delta``    ``entered - sched``.

``entered`` and ``actual`` deliberately differ (C18, Sudima E): Odoo 19's
``worked_hours`` subtracts the calendar lunch break while the grid round-trips
a lossless span, so an 8 h entry can read back as 7.0 actual. Showing both
side by side is the POINT of the drawer — it is where an officer sees why a
timesheet and a payslip disagree. Days are keyed by the employee-LOCAL day, again
matching the Week-Grid lens exactly.
"""

import logging
from datetime import date, timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError

from .time_format import day_label

_logger = logging.getLogger(__name__)

# Officer-and-up. `group_hr_attendance_user` ("Officer: Manage all attendances")
# and `group_hr_attendance_manager` both IMPLY `group_hr_attendance_officer`, so
# testing the officer group alone covers all three tiers — and matches the
# Weekly Entry persona this hub replaces. Timecards was previously ungated;
# folding it in here is a deliberate narrowing.
_OFFICER_GROUP = 'hr_attendance.group_hr_attendance_officer'

# Kind → human phrase for the ribbon sentence. Ordered: what blocks payroll
# first, what is merely a tolerance breach after.
# TIMESHEETS S3: the ribbon names each kind exactly as the Exceptions chips do
# ("No clock-in or clock-out 2"), so the banner and the tab read the same.
_KIND_ORDER = ('missing_punch', 'missing_checkout', 'late', 'early_leave')


def _kind_words():
    return {
        'missing_punch': _("No clock-in or clock-out"),
        'missing_checkout': _("No clock-out"),
        'late': _("Late arrival"),
        'early_leave': _("Early departure"),
    }

# OT type → pbim semantic tone (W1 chart order: indigo, amber, blue, rose).
_OT_TONE = {
    'weekday': 'amber',
    'weekend': 'rose',
    'holiday': 'cyan',
    'night': 'indigo',
    'extended': 'amber',
}

_PLANNED_STATES = ('published', 'completed')

# Timeline bar kind → pbim semantic tone. The legacy Timecards facade ships its
# own 2013-era hex palette (#e74c3c, #9b59b6 …) in `ot_legend`; we keep its
# GEOMETRY (bar_left / bar_width percentages are maths, not chrome) and throw
# the colours away — W1 allows no palette but pbim's.
_BAR_TONE = {
    'regular': 'indigo',
    'overtime': 'amber',
    'weekend': 'rose',
    'holiday': 'cyan',
    'weekday': 'amber',
    'night': 'indigo',
    'extended': 'amber',
    'trip': 'trip',
}
# The SHARED row budget (§2.6, P1b). This was 120 while the Week Grid capped at
# 200, so "the first N employees" meant a different N depending on which lens
# you were looking at, and narrowing a department until the grid was complete
# still left the timeline truncated. One number now: `WF_ROW_CAP` in
# pb_wf_kit/static/src/js/wf_rows.js, mirrored here and asserted equal by
# pb_today/tests/test_static.py.
_TIMELINE_MAX_ROWS = 200


class PbTimeHub(models.AbstractModel):
    _name = 'pb.time.hub'
    _description = 'Time Hub Cockpit'

    # ------------------------------------------------------------- access
    @api.model
    def _require_officer(self):
        u = self.env.user
        if not (u.has_group(_OFFICER_GROUP) or u.has_group('base.group_system')):
            raise AccessError(_("The Time hub is restricted to attendance officers."))

    @api.model
    def _company_ids(self):
        return self.env.companies.ids or [self.env.company.id]

    # ------------------------------------------------------------- helpers
    @api.model
    def _monday(self, week_start):
        """Delegated to the Week-Grid facade so the hub and the lens can never
        disagree about which Monday a week starts on."""
        return self.env['hr.attendance.weekentry']._monday(week_start)

    @api.model
    def _week_days(self, df):
        return [df + timedelta(days=i) for i in range(7)]

    # =========================================================== ribbon
    @api.model
    def get_hub_summary(self, department_id=False, week_start=False,
                        employee_id=False):
        """Ribbon sentence + per-lens badge counts for the context week.

        `employee_id` (P1b §2.4) is the shared context's pinned person, and it
        is NOT optional decoration: the Exceptions lens narrows its queue by the
        same pin, so a summary that ignored it would put "18" on the tab badge
        above a queue showing one person's 0. That is precisely the
        two-surfaces-disagree failure this method was written to prevent — the
        count has to be filtered by whatever filters the board, or the promise
        below is only true when nobody is using the filter.

        The exception engine's ``_get_exceptions`` is deliberately
        underscore-private (security fix G-C1): every read inside it is sudo, so
        an RPC-reachable name would hand any authenticated session the whole
        cohort's attendance story. We gate FIRST and then call it — and we reach
        it through ``pb.attendance.flow._cohort`` with the same window and
        department the Exceptions lens uses, so the ribbon's count and the
        board's count are the same number by construction rather than by luck.
        """
        self._require_officer()
        df = self._monday(week_start)
        dt = df + timedelta(days=6)

        Flow = self.env['pb.attendance.flow']
        # the ONE "to fix" answer the Exceptions tab and the strip share
        rows, emps, truncated = Flow._open_exceptions(df, dt, department_id, employee_id)

        by_kind = {}
        for r in rows:
            by_kind[r['kind']] = by_kind.get(r['kind'], 0) + 1

        total = len(rows)
        parts = []
        words = _kind_words()
        for kind in _KIND_ORDER:
            n = by_kind.get(kind)
            if n:
                parts.append('%s %s' % (words[kind], n))

        if total:
            head = (_("1 entry needs review") if total == 1
                    else _("%s entries need review", total))
            text = '%s — %s' % (head, ' · '.join(parts)) if parts else head
            tone = 'amber'
        else:
            text = _("Nothing needs review this week.")
            tone = 'green'

        lens_counts = {'exceptions': total}
        # CLOCK-1: lenses other modules register add their own badge here.
        # A failing hook costs its badge, never the ribbon.
        try:
            extra = self._extra_lens_counts({
                'week_start': df, 'week_end': dt,
                'department_id': department_id, 'employee_id': employee_id,
            }) or {}
            for key, n in extra.items():
                if key not in lens_counts:
                    lens_counts[key] = n
        except Exception:  # noqa: BLE001
            _logger.warning("Time hub: a lens badge could not be counted",
                            exc_info=True)

        # CLOCK-3: other modules add to the ribbon sentence (time-clock alerts).
        # `{key, n, text, lens}`; a failing hook costs its phrase, never the
        # ribbon. With no exception open the ribbon carries the extra phrases
        # alone and its button opens the lens of the first one.
        ribbon = {'tone': tone, 'text': text, 'extra': 0, 'lens': 'exceptions'}
        try:
            extra = [e for e in (self._extra_ribbon({
                'week_start': df, 'week_end': dt,
                'department_id': department_id, 'employee_id': employee_id,
            }) or []) if e.get('n') and e.get('text')]
        except Exception:  # noqa: BLE001
            _logger.warning("Time hub: a ribbon phrase could not be built",
                            exc_info=True)
            extra = []
        if extra:
            phrase = ' · '.join(e['text'] for e in extra)
            ribbon['extra'] = sum(int(e['n']) for e in extra)
            # TIMESHEETS S5 fix round 1: the strip already says the
            # exceptions count, so the hub shows the banner for these alone
            ribbon['extra_text'] = phrase
            ribbon['extra_lens'] = extra[0].get('lens') or 'exceptions'
            if total:
                ribbon['text'] = '%s · %s' % (text, phrase)
            else:
                ribbon.update({'text': phrase, 'tone': 'amber',
                               'lens': extra[0].get('lens') or 'exceptions'})

        return {
            'week_start': df.isoformat(),
            'week_end': dt.isoformat(),
            'open_exceptions': total,
            # stages 4 + 5 merged: handed to the strip with `total`, so the
            # strip shows this same answer without running the engine again
            'first_day': min((str(r['date']) for r in rows if r.get('date')), default=False),
            'by_kind': by_kind,
            'truncated': truncated,
            'ribbon': ribbon,
            # per-lens badge counts; a lens absent from this dict shows no badge
            'lens_counts': lens_counts,
        }

    @api.model
    def _extra_ribbon(self, ctx):
        """[{key, n, text, lens}] phrases other modules add to the ribbon
        (CLOCK-3: "2 time-clock alerts"). Same `ctx` as `_extra_lens_counts`.
        Extend with `_inherit` and append to super()'s answer. A READ."""
        return []

    @api.model
    def _extra_lens_counts(self, ctx):
        """{lens_key: badge count} for lenses registered by other modules.
        `ctx` = {week_start, week_end (dates), department_id, employee_id}.
        Extend with `_inherit` and merge into super()'s answer. A READ."""
        return {}

    # ========================================================== timeline
    @api.model
    def get_timeline(self, department_id=False, week_start=False, search=False):
        """Gated, company-scoped read-model for the Timeline lens.

        The day-bar arithmetic (OT classification, night split, the trip overlay
        contributed by pb_business_trip's `_inherit`) already exists in
        ``hr.attendance.timecard`` and is worth keeping — but that facade is
        ungated, is not company-scoped, and caps itself at 50 employees chosen
        by a plain name-ordered search. So we resolve the cohort ourselves,
        company-scoped and department/search-filtered, and hand it in as an
        explicit id list; the facade's `browse()` accepts one, so no legacy code
        has to change. Reads are sudo, exactly as the Week-Grid facade does, for
        the same reason: the officer record rules on hr.attendance are own-only,
        so a plain read would show an officer blank rows for their own team.
        """
        self._require_officer()
        df = self._monday(week_start)

        domain = [('active', '=', True), ('company_id', 'in', self._company_ids())]
        if department_id:
            domain.append(('department_id', '=', int(department_id)))
        if search:
            domain.append(('name', 'ilike', search))
        emps = self.env['hr.employee'].sudo().search(
            domain, order='name', limit=_TIMELINE_MAX_ROWS + 1)

        truncated = 0
        if len(emps) > _TIMELINE_MAX_ROWS:
            truncated = len(emps) - _TIMELINE_MAX_ROWS
            emps = emps[:_TIMELINE_MAX_ROWS]

        if not emps:
            dt = df + timedelta(days=6)
            return {
                'week_start': df.isoformat(), 'week_end': dt.isoformat(),
                'days': [], 'employees': [], 'legend': [], 'truncated': 0,
            }

        data = self.env['hr.attendance.timecard'].sudo().get_timecard_data(
            employee_id=emps.ids, week_start_str=df.isoformat())

        # Re-tint: drop the legacy hexes, hand the lens pbim TONES instead.
        legend = []
        for entry in data.get('ot_legend') or []:
            legend.append({
                'type': entry.get('type'),
                'name': entry.get('name'),
                'rate': entry.get('rate'),
                'tone': _BAR_TONE.get(entry.get('type'), 'amber'),
            })
        for emp in data.get('employees') or []:
            for card in (emp.get('days') or {}).values():
                for bar in card.get('entries') or []:
                    bar['tone'] = _BAR_TONE.get(bar.get('bar_type'), 'indigo')

        return {
            'week_start': data.get('week_start'),
            'week_end': data.get('week_end'),
            'days': data.get('days') or [],
            'employees': data.get('employees') or [],
            'hour_labels': data.get('hour_labels') or [],
            'legend': legend,
            'truncated': truncated,
        }

    # ====================================================== person drawer
    @api.model
    def get_person_week(self, employee_id, week_start=False):
        """One employee's week — see the data contract in the module docstring.

        Returns ``{}`` for an unknown employee or one outside ``env.companies``:
        the drawer is reachable from a typeahead, and a cross-company id must
        not leak a name, a schedule or an hours total through it.
        """
        self._require_officer()
        try:
            emp_id = int(employee_id)
        except (TypeError, ValueError):
            return {}
        emp = self.env['hr.employee'].sudo().browse(emp_id).exists()
        if not emp:
            return {}
        # company_id may legitimately be unset (a shared employee record)
        if emp.company_id and emp.company_id.id not in self._company_ids():
            return {}
        return self._person_week(emp, week_start)

    @api.model
    def _person_week(self, emp, week_start=False):
        """The person-week ARITHMETIC, with no gate of its own (W53).

        `get_person_week` is the officer door and keeps its gate; this twin
        exists because P8's ESS portal needs the identical numbers for the
        caller's OWN week, and an employee is not an attendance officer. Calling
        the public method there would have raised AccessError for every employee
        on earth — W40's failure shape, swallowed by a controller's try/except
        and shipped as a missing feature.

        Underscore-private on purpose: not reachable over `call_kw` (C18.32), so
        the only way in is a server-side caller that has already answered its own
        access question. `pb.ess.workforce.get_my_week` answers "is this MY
        employee record", which is a narrower question than the officer one.
        """
        if not emp:
            return {}
        df = self._monday(week_start)
        dt = df + timedelta(days=6)
        days = self._week_days(df)
        WeekEntry = self.env['hr.attendance.weekentry']

        # --- planned: one query -------------------------------------------
        shifts = self.env['hr.shift.planning'].sudo().search([
            ('employee_id', '=', emp.id),
            ('date', '>=', df), ('date', '<=', dt),
            ('state', 'in', _PLANNED_STATES),
        ])
        sched_by_day, planned_by_day = {}, {}
        for s in shifts:
            iso = s.date.isoformat()
            sched_by_day[iso] = sched_by_day.get(iso, 0.0) + (s.planned_hours or 0.0)
            planned_by_day.setdefault(iso, []).append(s)

        # --- worked: one query. Keyed by the employee-LOCAL day — IDENTICAL to
        # the Week-Grid lens (attendance_weekentry.get_week_entries, CLOCK-1),
        # so `entered` here is literally the cell the officer edits over there.
        Att = self.env['hr.attendance']
        lo_dt, hi_dt = Att._pb_week_window_utc(emp, df, dt)
        atts = Att.sudo().search([
            ('employee_id', '=', emp.id),
            ('check_in', '>=', lo_dt),
            ('check_in', '<=', hi_dt),
        ])
        att_by_day = {}
        tz_cache = {}
        for a in atts:
            day = a._pb_local_day(tz_cache)
            if not day or day < df or day > dt:
                continue
            att_by_day.setdefault(day.isoformat(), []).append(a)

        trip_days = self._trip_days(emp, df, dt)
        # TIMEOFF2 P6 (O9): the "holiday" flag is the PERSON's own public
        # holidays (their country of work), read through the week grid's
        # per-person seam — the same set the grid's row for them reads.
        by_person = getattr(WeekEntry, '_holidays_by_employee', None)
        if by_person is not None:
            holidays = by_person(emp, df, dt).get(emp.id) or set()
        else:
            holidays = WeekEntry._holidays(df, dt)
        today = date.today()

        out_days = []
        t_sched = t_actual = t_entered = 0.0
        for d in days:
            iso = d.isoformat()
            day_atts = att_by_day.get(iso, [])
            sched = round(sched_by_day.get(iso, 0.0), 2)
            entered = round(sum(WeekEntry._att_hours(a) for a in day_atts), 2)
            actual = round(sum(a.worked_hours or 0.0 for a in day_atts), 2)
            delta = round(entered - sched, 2)

            flags = []
            if iso in trip_days:
                flags.append('trip')
            if d in holidays:
                flags.append('holiday')
            if d.weekday() >= 5:
                flags.append('weekend')
            if not planned_by_day.get(iso):
                flags.append('unplanned')
            elif not day_atts and d <= today:
                flags.append('missing')
            if any(not a.check_out for a in day_atts):
                flags.append('open')
            if len(day_atts) > 1:
                flags.append('multi')
            if sched and delta > 0.01:
                flags.append('over')
            elif sched and delta < -0.01:
                flags.append('under')

            t_sched += sched
            t_actual += actual
            t_entered += entered
            out_days.append({
                'date': iso,
                'label': day_label(self.env, d),
                'is_today': d == today,
                # `planned` distinguishes "no shift" (sched is meaningless, the
                # drawer shows "—") from "a shift worth 0 h".
                'planned': bool(planned_by_day.get(iso)),
                'sched': sched,
                'actual': actual,
                'entered': entered,
                'delta': delta,
                'flags': flags,
            })

        return {
            'employee': self._employee_card(emp),
            'week_start': df.isoformat(),
            'week_end': dt.isoformat(),
            'days': out_days,
            'totals': {
                'sched': round(t_sched, 2),
                'actual': round(t_actual, 2),
                'entered': round(t_entered, 2),
                'delta': round(t_entered - t_sched, 2),
            },
            'ot': self._ot_chips(emp, df, dt),
            'compliance': self._compliance_chip(shifts),
        }

    # ------------------------------------------------------------- pieces
    @api.model
    def _employee_card(self, emp):
        return {
            'id': emp.id,
            'name': emp.name,
            'job': emp.job_title or (emp.job_id.name if emp.job_id else '') or '',
            'dept': emp.department_id.name if emp.department_id else '',
            # `barcode` is groups="hr.group_hr_user"; this whole facade is
            # officer-gated and reads sudo, so the badge is safe to surface.
            'badge': emp.barcode or '',
            'avatar_url': '/web/image/hr.employee/%s/avatar_128' % emp.id,
            'on_shift_now': self._on_shift_now(emp),
        }

    @api.model
    def _on_shift_now(self, emp):
        now = fields.Datetime.now()
        return bool(self.env['hr.shift.planning'].sudo().search_count([
            ('employee_id', '=', emp.id),
            ('state', 'in', _PLANNED_STATES),
            ('start_datetime', '<=', now), ('end_datetime', '>=', now),
        ]))

    @api.model
    def _trip_days(self, emp, df, dt):
        """{iso} of approved trip days — soft-hook, the hub stays installable
        without pb_business_trip (same pattern as the exception engine)."""
        if 'pb.business.trip' not in self.env:
            return set()
        try:
            return set(self.env['pb.business.trip']._get_trip_day_map(
                [emp.id], df, dt).get(emp.id, ()))
        except Exception:                            # pragma: no cover
            return set()

    @api.model
    def _ot_chips(self, emp, df, dt):
        """The week's overtime, by type, as drawer chips."""
        reqs = self.env['hr.overtime.request'].sudo().search([
            ('employee_id', '=', emp.id),
            ('date', '>=', df), ('date', '<=', dt),
        ])
        cfg_by_type = {}
        for c in self.env['hr.overtime.config'].sudo().search([('active', '=', True)]):
            cfg_by_type.setdefault(c.overtime_type, c)

        agg = {}
        for r in reqs:
            t = r.overtime_type
            slot = agg.setdefault(t, {'hours': 0.0, 'pending': 0})
            slot['hours'] += (r.actual_hours or r.approved_hours or 0.0)
            if r.state in ('draft', 'submitted'):
                slot['pending'] += 1

        chips = []
        for t, slot in agg.items():
            if not slot['hours']:
                continue
            cfg = cfg_by_type.get(t)
            chips.append({
                'type': t,
                'label': (cfg.rate_display if cfg and cfg.rate_display else t.title()),
                'hours': round(slot['hours'], 2),
                'pending': slot['pending'],
                'tone': _OT_TONE.get(t, 'amber'),
            })
        chips.sort(key=lambda c: -c['hours'])
        return chips

    @api.model
    def _compliance_chip(self, shifts):
        """On-time share of the week's planned shifts, or None when unplanned."""
        judged = shifts.filtered(
            lambda s: s.compliance_status in ('on_time', 'late', 'early_leave',
                                              'absent', 'overtime'))
        if not judged:
            return None
        ok = len(judged.filtered(
            lambda s: s.compliance_status in ('on_time', 'overtime')))
        return {'pct': int(round(100.0 * ok / len(judged))), 'of': len(judged)}
