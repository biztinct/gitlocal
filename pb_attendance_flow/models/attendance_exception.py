# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""pb.attendance.exception.engine — the read-only exception feed (Phase G §3).

A per-day feed of attendance exceptions computed from PUBLISHED shifts + raw
attendances, MINUS approved-trip days, MINUS validated-leave days, MINUS days
before the employee's first contract day. It CONSUMES hr.shift.planning's own
``compliance_status`` (config-driven since Phase G) for late/early — it does not
re-derive the tolerance math — and NEVER writes anything (safety rail 3).
ATTREVIEW V4-A: when the attendance rules have counted a shift's lateness from
the end of approved time off, that saved figure is the lateness here too
(``_saved_lateness``).

Batched like ``pb.young.worker.check_period``: one search per model over the
whole cohort, folded in Python. All methods are ``@api.model``.
"""

from collections import defaultdict
from datetime import datetime, time, timedelta

import pytz

from odoo import _, api, fields, models

# kinds surfaced by the feed (icons/labels live in the cockpit)
KIND_MISSING_PUNCH = 'missing_punch'
KIND_MISSING_CHECKOUT = 'missing_checkout'
KIND_LATE = 'late'
KIND_EARLY = 'early_leave'


class PbAttendanceExceptionEngine(models.AbstractModel):
    _name = 'pb.attendance.exception.engine'
    _description = 'Attendance Exception Engine (read-only feed)'

    # ------------------------------------------------------------- helpers
    @api.model
    def _trip_days(self, employee_ids, df, dt):
        """{emp_id: set(iso)} of APPROVED trip days — soft-hook (module stays
        installable without pb_business_trip)."""
        if 'pb.business.trip' in self.env:
            return self.env['pb.business.trip']._get_trip_day_map(
                employee_ids, df, dt)
        return {}

    @api.model
    def _leave_days(self, employee_ids, df, dt):
        """{emp_id: set(iso)} of VALIDATED leave days overlapping [df, dt]
        that are WHOLE days off. A half day, or a few hours, is not a day off:
        the person still works the rest of it (WDGAP QF3 — see
        `_leave_parts`)."""
        return self._leave_maps(employee_ids, df, dt)[0]

    @api.model
    def _leave_parts(self, employee_ids, df, dt):
        """{(emp_id, iso): [(start_utc, end_utc)]} of VALIDATED leave that
        covers only PART of a day (half days, hours)."""
        return self._leave_maps(employee_ids, df, dt)[1]

    @api.model
    def _leave_partial_days(self, leave):
        """The local days of ``leave`` it covers only in part: every day of
        an hour leave; the first day of a half-day leave that starts in the
        afternoon and the last of one that ends in the morning (a single half
        day is both). A whole-day leave has none."""
        if getattr(leave, 'request_unit_hours', False):
            start, end = leave.request_date_from, leave.request_date_to
            if not start:
                return None     # unknown shape: treated as before
            days, cur = set(), start
            while cur <= (end or start):
                days.add(cur.isoformat())
                cur += timedelta(days=1)
            return days
        if not getattr(leave, 'request_unit_half', False):
            return set()
        start, end = leave.request_date_from, leave.request_date_to
        if not start:
            return set()
        p_from = leave.request_date_from_period
        p_to = leave.request_date_to_period
        if start == (end or start):
            return {start.isoformat()} if p_from == p_to else set()
        days = set()
        if p_from == 'pm':
            days.add(start.isoformat())
        if p_to == 'am':
            days.add(end.isoformat())
        return days

    @api.model
    def _leave_maps(self, employee_ids, df, dt, states=('validate',)):
        """(full days, part days) of leave in `states` — VALIDATED leave by
        default. TIMESHEETS S2 also asks it for leave still WAITING for
        approval (`_pending_leave_maps`)."""
        full, parts = defaultdict(set), defaultdict(list)
        if 'hr.leave' not in self.env:
            return full, parts
        # leaves carry UTC datetimes; read a day of slack each side, the
        # person's own day is worked out below
        start_dt = datetime.combine(df - timedelta(days=1), time.min)
        end_dt = datetime.combine(dt + timedelta(days=1), time.max)
        leaves = self.env['hr.leave'].sudo().search([
            ('employee_id', 'in', employee_ids),
            ('state', 'in', list(states)),
            ('date_from', '<=', end_dt), ('date_to', '>=', start_dt),
        ])
        Att = self.env['hr.attendance']
        tz_cache = {}
        for lv in leaves:
            partial = self._leave_partial_days(lv) or set()
            # TIMESHEETS S2 fix round (B5): the days a leave covers are the
            # PERSON's local days (`_pb_local_tz`, the zone every other day
            # here is read in), never the UTC dates: a Sydney leave for Tue
            # starts on Mon in UTC and used to hide Monday too. An end exactly
            # at local midnight does not cover the next day.
            first = Att._pb_local_day_of(lv.employee_id, lv.date_from, tz_cache)
            last = Att._pb_local_day_of(
                lv.employee_id,
                max(lv.date_from, lv.date_to - timedelta(seconds=1)), tz_cache)
            d0 = max(first, df)
            d1 = min(last, dt)
            cur = d0
            while cur <= d1:
                iso = cur.isoformat()
                if iso not in partial:
                    full[lv.employee_id.id].add(iso)
                cur += timedelta(days=1)
            for iso in partial:
                parts[(lv.employee_id.id, iso)].append(
                    (lv.date_from, lv.date_to))
        return full, parts

    @api.model
    def _saved_lateness(self, shifts, after_leave_only=False):
        """{shift id: {'minutes', 'due', 'arrived', 'after_leave'}}: the
        lateness the attendance rules saved with a shift's clock hours, the
        figure pay uses (ATTREVIEW V4-A). ``due`` and ``arrived`` are UTC.
        ``after_leave`` means it is counted from the end of approved time off
        and not from the start of the shift.

        Read, never worked out: a closed day answers with the result it was
        closed with. Soft-hook: empty without pb_attendance_policy."""
        out = {}
        if 'pb_policy_proof' not in self.env['hr.attendance']._fields:
            return out

        def utc(stamp):
            return datetime.fromisoformat(stamp).astimezone(pytz.UTC).replace(tzinfo=None)

        for shift in shifts.sudo():
            att = shift.pb_attendance_id
            raw = att.pb_policy_proof or ''
            if not raw or (after_leave_only and '"leave_start"' not in raw):
                continue
            saved = att._pb_policy_values() or {}
            if saved.get('late_minutes') is None or not saved.get('first'):
                continue
            due = saved.get('leave_start') or saved.get('afternoon_start')
            out[shift.id] = {
                'minutes': float(saved['late_minutes']),
                'due': utc(due) if due else shift.start_datetime,
                'arrived': utc(saved['first']),
                'after_leave': bool(saved.get('leave_start')),
            }
        return out

    @api.model
    def _holiday_map(self, employees, df, dt):
        """{emp_id: set(iso)} of the PAID public / company holidays of each
        person, exactly as pay reads them (`pb.clock.payroll._holidays`: their
        company's holiday rows on their own or the company calendar, in the
        calendar's zone). Soft-hook: empty without pb_attendance_policy.

        TIMESHEETS S2 fix round (B1): a paid holiday with no clock times is
        not an exception — the person was not expected in, and the day is
        paid as a holiday whatever the roster says."""
        if 'pb.clock.payroll' not in self.env or not employees:
            return {}
        if not isinstance(employees, models.BaseModel):
            employees = self.env['hr.employee'].browse([int(e) for e in employees])
        hol = self.env['pb.clock.payroll'].sudo()._holidays(
            employees.sudo().exists(), df, dt)
        return {eid: {d.isoformat() for d in days} for eid, days in hol.items() if days}

    @api.model
    def _first_contract_day(self, employee_ids):
        """{emp_id: date} of the employee's earliest contract start — days
        before it are never 'missing', the person had not joined."""
        out = {}
        if 'hr.contract' not in self.env:
            return out
        rows = self.env['hr.contract'].sudo().search_read(
            [('employee_id', 'in', employee_ids), ('date_start', '!=', False)],
            ['employee_id', 'date_start'], order='date_start')
        for r in rows:
            eid = r['employee_id'][0] if r['employee_id'] else False
            if eid and eid not in out:  # first (earliest) wins
                out[eid] = r['date_start']
        return out

    # --------------------------------------------------------- the feed
    @api.model
    def _get_exceptions(self, employees, date_from, date_to, holidays=None):
        """Exception rows for `employees` over [date_from, date_to].

        ``holidays`` (optional, TIMESHEETS S4 fix round 2): a caller that has
        just read the paid holidays for these people and days through the same
        payroll reader passes them as ``{employee_id: set(iso)}`` (the shape of
        ``_holiday_map``), so they are not read twice. Omitted, they are read
        here as always.

        Row = {employee_id, name, avatar_url, date, kind, shift_id, shift_code,
        detail, minutes}. Read-only.

        Underscore-private (C18.32, review G-C1): every read below is sudo, so
        an RPC-reachable name would hand any authenticated session the whole
        cohort's attendance story. Callers (this module's cockpit, pb_insights,
        pb_workforce_insights, pb_team) gate themselves first.
        """
        if not isinstance(employees, models.BaseModel):
            employees = self.env['hr.employee'].browse(
                [int(e) for e in (employees or [])])
        employees = employees.exists()
        df = fields.Date.to_date(date_from)
        dt = fields.Date.to_date(date_to)
        if not employees or not df or not dt:
            return []
        emp_ids = employees.ids
        now = fields.Datetime.now()

        trip_map = self._trip_days(emp_ids, df, dt)
        leave_map, part_map = self._leave_maps(emp_ids, df, dt)
        # TIMESHEETS S2: a day with no clock times is no longer asked about
        # while a leave request for the WHOLE shift waits for approval (it
        # comes back if the leave is refused or withdrawn), nor once HR has
        # marked it as absent. Only the missing punch is dropped: lateness and
        # open clock-outs are facts about punches that exist.
        wait_map, wait_parts = self._leave_maps(
            emp_ids, df, dt, states=('confirm', 'validate1'))
        absent_map = self.env['pb.attendance.day.mark']._absent_map(emp_ids, df, dt)
        holiday_map = (holidays if holidays is not None
                       else self._holiday_map(employees, df, dt))
        first_contract = self._first_contract_day(emp_ids)
        Rule = self.env['pb.attendance.rule']
        threshold_cache = {}  # company_id -> (grace_in, grace_out, open_checkout_hours)

        def thresholds(company):
            cid = company.id if company else False
            if cid not in threshold_cache:
                threshold_cache[cid] = Rule._grace_for_company(company)
            return threshold_cache[cid]

        def open_hours(company):
            return thresholds(company)[2]

        def excluded(emp_id, iso):
            return (iso in trip_map.get(emp_id, ())
                    or iso in leave_map.get(emp_id, ()))

        def covered(emp_id, iso, moment, closing=False):
            """Is ``moment`` (a shift's start, or its end) inside a part-day
            leave? Then lateness / an early leave there is the leave, not an
            exception (WDGAP QF3). A missing punch is never covered: the
            person still works the other half."""
            if not moment:
                return False
            for start, end in part_map.get((emp_id, iso), ()):
                if closing and start < moment <= end:
                    return True
                if not closing and start <= moment < end:
                    return True
            return False

        def waiting_covers(emp_id, iso, shift):
            """A waiting part-day leave (hours) that spans the whole shift."""
            start, end = shift.start_datetime, shift.end_datetime
            if not (start and end):
                return False
            for a, b in wait_parts.get((emp_id, iso), ()):
                if a <= start and end <= b:
                    return True
            return False

        # --- batch read: published shifts (1 query) ---
        shifts = self.env['hr.shift.planning'].sudo().search([
            ('employee_id', 'in', emp_ids),
            ('date', '>=', df), ('date', '<=', dt),
            ('state', '=', 'published'),
        ])

        # --- batch read: attendances in the window + a day of slack EACH side
        # (an employee-local day maps to the previous OR next UTC day depending
        # on the tz offset — review G-M5) ---
        atts = self.env['hr.attendance'].sudo().search([
            ('employee_id', 'in', emp_ids),
            ('check_in', '>=', datetime.combine(df - timedelta(days=1), time.min)),
            ('check_in', '<=', datetime.combine(dt + timedelta(days=1), time.max)),
        ])
        # Punch days are keyed by the EMPLOYEE-LOCAL date, not the UTC date
        # (review G-M5): in VN (UTC+7) a 05:58 local punch lands on the previous
        # UTC day, and UTC keying would invent exactly the missing_punch that
        # C18.49 forbids. Shift dates are already local calendar days.
        tz_cache = {}

        def local_day(emp, dt_utc):
            # TIMESHEETS S3: the one zone rule (person → company schedule → UTC)
            tzinfo = self.env['hr.attendance']._pb_local_tz(emp, tz_cache)
            return pytz.UTC.localize(dt_utc).astimezone(tzinfo).date()

        att_days = defaultdict(list)  # (emp_id, iso) -> [attendance]
        for a in atts:
            att_days[(a.employee_id.id,
                      local_day(a.employee_id, a.check_in).isoformat())].append(a)

        emp_by_id = {e.id: e for e in employees}
        after_leave = self._saved_lateness(shifts, after_leave_only=True)
        rows = []

        def add(emp, d, kind, detail, minutes=0, shift=None, punch=None):
            rows.append({
                'employee_id': emp.id,
                'name': emp.name,
                'avatar_url': '/web/image/hr.employee/%s/avatar_128' % emp.id,
                'date': d.isoformat(),
                'kind': kind,
                'shift_id': shift.id if shift else False,
                'shift_code': (shift.shift_template_id.code if shift
                               and shift.shift_template_id else ''),
                'detail': detail,
                'minutes': int(round(minutes)),
                # TIMESHEETS S1: the still-open punch a missing check-out is
                # about, so the row can be fixed without a second lookup
                'attendance_id': punch.id if punch else False,
            })

        # --- shift-derived exceptions (missing punch / late / early leave) ---
        for shift in shifts:
            emp = shift.employee_id
            d = shift.date
            iso = d.isoformat()
            if excluded(emp.id, iso):
                continue
            fc = first_contract.get(emp.id)
            if fc and d < fc:
                continue
            status = shift.compliance_status
            day_atts = att_days.get((emp.id, iso), [])
            # a part-day leave that in fact spans the whole shift is a day off
            if covered(emp.id, iso, shift.start_datetime) \
                    and covered(emp.id, iso, shift.end_datetime, closing=True):
                continue
            saved = after_leave.get(shift.id)
            if saved and saved['minutes'] > thresholds(shift.company_id)[0]:
                add(emp, d, KIND_LATE,
                    _("Checked in %(m)d min after the approved time off ended.",
                      m=round(saved['minutes'])),
                    minutes=saved['minutes'], shift=shift)
            elif status == 'absent':
                # a punch may exist but be unlinked to the shift — only a truly
                # punchless day is a missing punch (never invent an absence)
                if saved or (emp.id, iso) in absent_map or iso in wait_map.get(emp.id, ()) \
                        or waiting_covers(emp.id, iso, shift) \
                        or iso in holiday_map.get(emp.id, ()):
                    continue
                if not day_atts:
                    add(emp, d, KIND_MISSING_PUNCH,
                        _("No punch against the published %s shift.",
                          shift.shift_template_id.code or _('scheduled')),
                        shift=shift)
            elif status == 'late' and not saved \
                    and shift.actual_check_in and shift.start_datetime \
                    and not covered(emp.id, iso, shift.start_datetime):
                mins = (shift.actual_check_in - shift.start_datetime).total_seconds() / 60.0
                add(emp, d, KIND_LATE,
                    _("Checked in %(m)d min after the shift start.", m=round(mins)),
                    minutes=mins, shift=shift)
            elif status == 'early_leave' and shift.actual_check_out and shift.end_datetime \
                    and not covered(emp.id, iso, shift.end_datetime, closing=True):
                mins = (shift.end_datetime - shift.actual_check_out).total_seconds() / 60.0
                add(emp, d, KIND_EARLY,
                    _("Left %(m)d min before the shift end.", m=round(mins)),
                    minutes=mins, shift=shift)

        # --- missing check-out: a still-open punch older than the threshold ---
        for a in atts:
            if a.check_out or not a.check_in:
                continue
            d = local_day(a.employee_id, a.check_in)
            if not (df <= d <= dt):
                continue
            emp = a.employee_id
            hours_open = (now - a.check_in).total_seconds() / 3600.0
            if hours_open >= open_hours(emp.company_id):
                add(emp, d, KIND_MISSING_CHECKOUT,
                    _("Punch open %(h)d h with no check-out.", h=round(hours_open)),
                    punch=a)

        rows.sort(key=lambda r: (r['date'], r['name']), reverse=True)
        return rows
