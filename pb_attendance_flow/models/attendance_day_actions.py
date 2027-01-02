# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 2 — the person was away: Convert to leave, Mark as day
off, Mark as absent, on an exception row of kind "No clock-in or clock-out"
(one row, or every ticked row in ONE call).

Who may do what (owner decisions 19 Dec 2026; never your own day, for any of
the three):

* Convert to leave — (a) time off officers, through the leave module's own
  ``pb.timeoff.apply_on_behalf`` as the real user; the link shows only for
  people the leave module really lets file for others (the time off officer
  group: an HR or payroll manager WITHOUT time off rights is not given them,
  the link stays hidden); (b) a LINE MANAGER for a direct report, through the
  leave module's narrow private path ``pb.timeoff._pb_file_for_report`` (owner
  A2). Either way the request follows the company's normal leave approval:
  nothing is approved here, and the balance moves only when the leave module
  moves it.
* Mark as day off — whoever may change that shift on the roster (the
  roster's own write right, ``_filtered_access``), AND HR / payroll officers
  (the cockpit's ``_is_officer``, owner A1): for them this action, and only
  this action, cancels that one shift through an audited elevated write
  after its own checks (officer, not their own day, the person in their
  people, the row still open). Their roster rights are not widened. A paid
  public holiday is never a day off (it would lose holiday pay).
* Mark as absent — HR or payroll (the cockpit's ``_is_officer``). No approval
  the product already has fits an absence, so a line manager cannot.

Every row runs in its own savepoint after the SAME server-side re-check as a
time fix (``_fix_batch``): the row must still be an open "No clock-in or
clock-out" exception for somebody inside the caller's people, with no fix
waiting and the day not sent to payroll. One bad row never fails the others.
"""

import logging
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .attendance_day_mark import (
    ABSENT_REASONS, DAY_OFF_REASONS, MARK_UNDO_MINUTES,
)
from .attendance_fix import MAX_FIX_ITEMS, _FixRefusal

_logger = logging.getLogger(__name__)

#: the only exception kind these three actions apply to
DAY_KIND = 'missing_punch'

#: the parts of a day a leave may cover from the row
LEAVE_PARTS = ('full', 'am', 'pm')


class PbAttendanceFlowDayActions(models.AbstractModel):
    _inherit = 'pb.attendance.flow'

    # ------------------------------------------------------------ who may
    @api.model
    def _leave_officer(self):
        """May the caller file leave for others the officer way? Only when
        the leave module itself will accept it: `apply_on_behalf`'s gate AND
        the leave's own record rules, which let only time off officers write
        other people's leave. An HR or payroll manager without time off
        rights passes the first and fails the second, so the link stays
        hidden for them (fix round B2; their rights are not widened)."""
        if 'pb.timeoff' not in self.env:
            return False
        try:
            return bool(self.env.user.has_group('hr_holidays.group_hr_holidays_user'))
        except (ValueError, KeyError):
            return False

    @api.model
    def _leave_mode(self, emp, officer=None):
        """'officer' | 'manager' | '' — how the caller may convert this
        person's day to leave. Never their own day (owner A2)."""
        if 'pb.timeoff' not in self.env or not emp:
            return ''
        emp = emp.sudo()
        user = self.env.user
        if not emp.active:
            # an archived person: refused as for no access (check 2 F4.5)
            return ''
        if emp.user_id and emp.user_id == user:
            return ''
        co_ids = self.env.companies.ids or [self.env.company.id]
        if emp.company_id.id not in co_ids:
            # another company's person: refused for everyone, officers too,
            # before any sentence can name them (check 3, finding 2)
            return ''
        if officer is None:
            officer = self._leave_officer()
        if officer:
            return 'officer'
        if emp.parent_id and emp.parent_id.user_id == user:
            return 'manager'
        return ''

    @api.model
    def _leave_gate(self, emp):
        mode = self._leave_mode(emp)
        if not mode:
            raise AccessError(_("You cannot request leave for this person."))
        return mode

    @api.model
    def _paid_holiday(self, emp, day):
        """Is ``day`` a paid public / company holiday for this person, as pay
        reads it? (the exception engine's `_holiday_map`)"""
        if not emp or not day:
            return False
        hol = self.env['pb.attendance.exception.engine']._holiday_map(
            emp.sudo(), day, day)
        return day.isoformat() in hol.get(emp.id, ())

    @api.model
    def _own_day(self, emp):
        emp = emp.sudo()
        return bool(emp.user_id and emp.user_id == self.env.user)

    @api.model
    def _day_shift(self, emp, day, row):
        """The published shift the row is about (the feed's own shift)."""
        Shift = self.env['hr.shift.planning'].sudo()
        shift = Shift.browse(row.get('shift_id') or 0).exists() if row else Shift
        if not shift:
            shift = Shift.search([('employee_id', '=', emp.id), ('date', '=', day),
                                  ('state', '=', 'published')],
                                 order='start_datetime', limit=1)
        return shift

    @api.model
    def _fix_enrich(self, rows):
        """Stage 1's row data, plus which of the three actions the reader may
        use on each "No clock-in or clock-out" row (batched: one write-right
        check over all the shifts on screen)."""
        out = super()._fix_enrich(rows)
        mine = [r for r in rows if r.get('kind') == DAY_KIND and r.get('fixable')]
        if not mine:
            return out
        leave_officer = self._leave_officer()
        officer = self._is_officer()
        shift_ids = [r['shift_id'] for r in mine if r.get('shift_id')]
        published = set(self.env['hr.shift.planning'].sudo().browse(shift_ids).filtered(
            lambda shift: shift.state == 'published').ids)
        writable = set()
        if shift_ids and not officer:
            shifts = self.env['hr.shift.planning'].browse(shift_ids)
            try:
                writable = set(shifts._filtered_access('write').ids)
            except AccessError:
                writable = set()
        emps = self.env['hr.employee'].sudo().browse(sorted({r['employee_id'] for r in mine}))
        own = {e.id for e in emps if e.user_id and e.user_id == self.env.user}
        leave_ok = {e.id for e in emps if self._leave_mode(e, officer=leave_officer)}
        for r in mine:
            is_own = r['employee_id'] in own
            r['acts'] = {
                'leave': bool(r['employee_id'] in leave_ok and not is_own),
                # owner A1: HR / payroll officers too, from this row only
                'day_off': bool(r.get('shift_id') in published and (officer or r['shift_id'] in writable)
                                and not is_own),
                'absent': bool(officer and not is_own),
            }
        return out

    # ------------------------------------------------------------ the row check
    @api.model
    def _day_row(self, item, batch):
        """(employee, day, row) of a STILL-open "No clock-in or clock-out"
        exception the caller may see — the time fix's own re-check
        (`_fix_file`), never the browser's word."""
        emp_id, day = self._fix_key(item)
        if not emp_id or not day:
            raise _FixRefusal(_("This row is not complete. Refresh the list and try again."))
        if (item.get('kind') or DAY_KIND) != DAY_KIND:
            raise _FixRefusal(_(
                "Only a day with no clock-in or clock-out can be changed this way."))
        emp = self.env['hr.employee'].sudo().browse(emp_id).exists()
        live = (emp_id, day) in batch['touched']
        if live:
            cohort, _cut = self._cohort(day, day, False, emp_id) if emp else (None, 0)
            allowed = bool(emp) and emp in cohort
        else:
            allowed = bool(emp) and (emp.id, day) in batch['cohort']
        if not allowed:
            if live and (emp.id, day) in batch['cohort']:
                # in the caller's people when the call began; an earlier row
                # of this same call took the day out (check finding 10)
                raise _FixRefusal(_(
                    "Someone already dealt with this day. The list will refresh."),
                    stale=True)
            raise _FixRefusal(_("You cannot change this person's days."))
        if live:
            rows = [r for r in self.env['pb.attendance.exception.engine']._get_exceptions(
                emp, day, day) if r['kind'] == DAY_KIND and r['date'] == day.isoformat()]
        else:
            rows = batch['rows'].get((emp.id, day.isoformat(), DAY_KIND))
        # the row of the item's own shift: a day may have two (check 2 F3)
        row = self._pick_row(rows, item)
        if not row:
            raise _FixRefusal(_(
                "Someone already dealt with this day. The list will refresh."),
                stale=True)
        if live:
            waiting = bool(self.env['hr.attendance.correction'].sudo().search_count([
                ('employee_id', '=', emp.id), ('date', '=', day),
                ('state', '=', 'submitted')]))
        else:
            waiting = (emp.id, day) in batch['waiting']
        if waiting:
            raise _FixRefusal(_(
                "A fix for this day is already waiting for approval."), stale=True)
        cid = emp.company_id.id or self.env.company.id
        if live:
            locked = 'pb.wf.lock' in self.env and day in \
                self.env['pb.wf.lock'].sudo()._locked_dates(cid, [day])
        else:
            locked = (cid, day) in batch['locked']
        if locked:
            raise _FixRefusal(_(
                "This day is already sent to payroll. Reopen it in "
                "Close & send to payroll first."))
        return emp, day, row

    @api.model
    def _open_day_row(self, item, batch, act):
        """`_day_row`, but a paid public holiday is said as one: it has no
        row any more (fix round B1), and "someone already dealt with this
        day" would not be true (a stale screen or a direct call; check 2
        F4.3)."""
        try:
            return self._day_row(item, batch)
        except _FixRefusal as exc:
            emp_id, day = self._fix_key(item)
            if exc.stale and emp_id and day and self._paid_holiday(
                    self.env['hr.employee'].sudo().browse(emp_id).exists(), day):
                raise _FixRefusal(self._holiday_refusal(act)) from None
            raise

    @api.model
    def _reason_note(self, item, allowed):
        code = item.get('reason_code') or ''
        if code not in allowed:
            raise _FixRefusal(_("Pick a reason."))
        note = (item.get('note') or '').strip()[:200]
        if code == 'other' and not note:
            raise _FixRefusal(_("Write a short note for Other."))
        return code, note

    @api.model
    def _mark_vals(self, emp, day, kind, **extra):
        vals = {
            'company_id': emp.company_id.id or self.env.company.id,
            'employee_id': emp.id,
            'date': day,
            'kind': kind,
            'marked_by_id': self.env.uid,
            'marked_at': fields.Datetime.now(),
        }
        vals.update(extra)
        return vals

    # ------------------------------------------------------------ one call, many rows
    @api.model
    def _day_run(self, items, one, per_day=False):
        """Run `one(item, batch)` per item in its own savepoint. One result
        per item, in order: ``{row_key, ok, outcome, message, stale,
        mark_id, whole_day, ...}``.

        ``per_day`` (absent, leave): the decision is about the person's DAY,
        not one shift. A second row of the same day in the same call (a day
        with two shifts, both ticked) gets the first row's result, so both
        rows say what really happened and one record is made."""
        self._require()
        if self.env.su:
            # the record names who did it and how: only a signed-in person
            # (as stage 1's direct apply; check 2 F4.1)
            raise AccessError(_("This must be saved by a signed-in person."))
        if not isinstance(items, (list, tuple)):
            raise UserError(_("Nothing was sent to save."))
        if len(items) > MAX_FIX_ITEMS:
            raise UserError(_(
                "Save at most %s rows at a time. Narrow the list first.",
                MAX_FIX_ITEMS))
        items = [item if isinstance(item, dict) else {} for item in items]
        batch = self._fix_batch(items)
        out = []
        done_days = {}
        for item in items:
            res = {'row_key': item.get('row_key') or '', 'ok': False,
                   'outcome': 'error', 'message': '', 'stale': False,
                   'mark_id': False, 'whole_day': False}
            day_key = self._fix_key(item)
            if per_day and day_key in done_days:
                res.update(ok=True, **done_days[day_key])
                out.append(res)
                continue
            try:
                with self.env.cr.savepoint():
                    extra = one(item, batch)
            except _FixRefusal as exc:
                res.update(message=exc.message, stale=exc.stale)
                out.append(res)
                continue
            except (UserError, ValidationError, AccessError) as exc:
                self.env.invalidate_all(flush=False)
                res['message'] = self._plain(exc)
                out.append(res)
                continue
            except Exception:   # noqa: BLE001 — one row must never fail the rest
                _logger.exception('pb_attendance_flow: day action row failed')
                self.env.invalidate_all(flush=False)
                res['message'] = _("This row could not be saved. Try again.")
                out.append(res)
                continue
            res.update(ok=True, **extra)
            batch['touched'].add(day_key)
            if per_day and extra.get('whole_day'):
                done_days[day_key] = extra
            out.append(res)
        return out

    # ------------------------------------------------------------ 1. leave
    @api.model
    def leave_kinds(self, employee_id, date=False):
        """The kinds of leave this person may take, for the row's teal box:
        the leave module's own list (`get_apply_kinds` for an officer, the
        same list through its narrow path for a line manager), with whether a
        half day is possible. A kind counted in hours is offered only when
        the day has a shift to take the hours from."""
        self._require()
        try:
            emp = self.env['hr.employee'].sudo().browse(int(employee_id or 0)).exists()
        except (TypeError, ValueError):
            emp = self.env['hr.employee']
        mode = self._leave_gate(emp)
        Timeoff = self.env['pb.timeoff']
        try:
            if mode == 'officer':
                data = Timeoff.get_apply_kinds(emp.id)
            else:
                data = Timeoff.sudo()._pb_apply_kinds_for(Timeoff._pb_report_gate(emp))
        except AccessError:
            raise AccessError(_("You cannot request leave for this person.")) from None
        hours_ok = False
        if date:
            day = fields.Date.to_date(date)
            if emp and day:
                hours_ok = bool(self._leave_hours(emp, day, None))
        kinds = []
        for k in data.get('kinds') or []:
            unit = k.get('request_unit') or 'day'
            if unit == 'hour' and not hours_ok:
                continue
            kinds.append({
                'id': k['id'], 'name': k['name'], 'sub': k.get('sub') or '',
                'counted': bool(k.get('counted')), 'left': k.get('left'),
                'unit': k.get('unit') or 'day', 'request_unit': unit,
                'half_ok': unit == 'half_day', 'low': bool(k.get('low')),
            })
        return {'kinds': kinds}

    @api.model
    def _kind_ids_for(self, emp, cache):
        """Ids of the kinds of leave this person may take: their country's
        kinds (the leave module's `_apply_types`), of no company or theirs.
        `cache` keeps the answer per (country, company) for a whole batch."""
        Timeoff = self.env['pb.timeoff'].sudo()
        if 'types' not in cache:
            cache['types'] = Timeoff._apply_types()
            cache['type_co'] = {lt.id: lt.company_id.id for lt in
                                self.env['hr.leave.type'].sudo().browse(
                                    [t['id'] for t in cache['types']])}
        key = (Timeoff._emp_country(emp), emp.company_id.id)
        if key not in cache:
            cache[key] = {t['id'] for t in cache['types']
                          if (not t['country'] or t['country'] == key[0])
                          and cache['type_co'].get(t['id']) in (False, key[1])}
        return cache[key]

    @api.model
    def leave_kinds_many(self, employee_ids):
        """Bulk (fix round B4): the kinds of leave at least one of these
        people CAN take — their country's kind (as in the leave module) AND,
        for a kind counted against a balance, some days left (or a kind that
        may go below zero). Per kind: ``ok`` (who can), ``empty`` (who may
        take it but has no days left). Sorted so the kind most of them can
        take comes first; the screen preselects it. One ledger read for all.
        People the caller may not convert for are left out."""
        self._require()
        if 'pb.timeoff' not in self.env:
            return {'kinds': [], 'people': 0}
        Timeoff = self.env['pb.timeoff'].sudo()
        try:
            ids = [int(e) for e in (employee_ids or [])][:MAX_FIX_ITEMS]
        except (TypeError, ValueError):
            ids = []
        co_ids = self.env.companies.ids or [self.env.company.id]
        officer = self._leave_officer()
        emps = self.env['hr.employee'].sudo().browse(ids).exists().filtered(
            lambda e: e.company_id.id in co_ids and self._leave_mode(e, officer=officer))
        if not emps:
            return {'kinds': [], 'people': 0}
        types = Timeoff._apply_types()
        Type = self.env['hr.leave.type'].sudo()
        by_id = {lt.id: lt for lt in Type.browse([t['id'] for t in types])}
        nums = Timeoff._pb_ledger_numbers(emps.ids, list(by_id))
        ok, empty, first = {}, {}, {}
        for emp in emps:
            country = Timeoff._emp_country(emp)
            for t in types:
                lt = by_id.get(t['id'])
                if not lt or (t['country'] and t['country'] != country):
                    continue
                if lt.company_id and lt.company_id != emp.company_id:
                    continue
                if (lt.request_unit or 'day') == 'hour':
                    continue
                first.setdefault(lt.id, t)
                left = (nums.get((emp.id, lt.id)) or {}).get('left') or 0.0
                if lt.requires_allocation and left <= 0 and not lt.allows_negative:
                    empty.setdefault(lt.id, []).append(emp.id)
                    continue
                ok.setdefault(lt.id, []).append(emp.id)
        kinds = [{'id': tid, 'name': first[tid]['name'], 'people': len(who),
                  'ok': who, 'empty': empty.get(tid, []),
                  'half_ok': by_id[tid].request_unit == 'half_day'}
                 for tid, who in ok.items()]
        kinds.sort(key=lambda k: (-k['people'], (k['name'] or '').lower()))
        return {'kinds': kinds, 'people': len(emps)}

    @api.model
    def _leave_hours(self, emp, day, row):
        """('HH:MM', 'HH:MM') of the day's shift in the person's zone, for a
        kind counted in hours, or None (no shift, or one that crosses
        midnight)."""
        shift = self._day_shift(emp, day, row)
        if not shift:
            return None
        tzinfo = self._fix_tz(emp, {})
        start, end = self._shift_local(shift, tzinfo)
        if not (start and end) or start.date() != end.date():
            return None
        return '%02d:%02d' % (start.hour, start.minute), '%02d:%02d' % (end.hour, end.minute)

    @api.model
    def _leave_args(self, emp, day, row, lt, part):
        """The keywords `apply_on_behalf` / `preview_request` take for this
        kind and part of the day, or the plain sentence why not."""
        part = part if part in LEAVE_PARTS else 'full'
        unit = lt.request_unit or 'day'
        if unit == 'half_day':
            if part in ('am', 'pm'):
                return {'period_from': part, 'period_to': part}
            return {}
        if part != 'full':
            raise _FixRefusal(_("This kind of leave is taken in whole days."))
        if unit == 'hour':
            hours = self._leave_hours(emp, day, row)
            if not hours:
                raise _FixRefusal(_(
                    "This kind of leave is counted in hours, and this day has no "
                    "shift to take the hours from."))
            return {'hour_from': hours[0], 'hour_to': hours[1]}
        return {}

    @api.model
    def leave_preview(self, employee_id, date, type_id, part='full', day_label=False):
        """What the teal box shows for one kind: balance now and after, who
        approves, and anything that would stop it — the leave module's own
        preview (`preview_request` for an officer, the same preview through
        its narrow path for a line manager; read-only). Every refusal is one
        plain sentence (`_leave_refusal`). ``day_label``: the row's own date
        label, so a sentence names the day exactly as the row does."""
        self._require()
        try:
            emp = self.env['hr.employee'].sudo().browse(int(employee_id or 0)).exists()
            lt = self.env['hr.leave.type'].sudo().browse(int(type_id or 0)).exists()
        except (TypeError, ValueError):
            return {'ok': False, 'error': _("Pick a kind of leave.")}
        day = fields.Date.to_date(date) if isinstance(date, str) and date else False
        mode = self._leave_gate(emp)
        if not (emp and day and lt):
            return {'ok': False, 'error': _("Pick a kind of leave.")}
        when = self._row_day_label(day, day_label)
        try:
            kw = self._leave_args(emp, day, None, lt, part)
        except _FixRefusal as exc:
            return {'ok': False, 'error': exc.message}
        Timeoff = self.env['pb.timeoff']
        args = dict(period_from=kw.get('period_from', False),
                    period_to=kw.get('period_to', False),
                    hour_from=kw.get('hour_from', False),
                    hour_to=kw.get('hour_to', False))
        try:
            if mode == 'manager':
                Timeoff._pb_report_gate(emp)
            if lt.id not in self._kind_ids_for(emp, {}):
                # the same check the save makes first
                return {'ok': False, 'error': self._leave_sentence('kind', emp, when, lt)}
            if mode == 'officer':
                p = Timeoff.preview_request(emp.id, lt.id, day, day, **args)
            else:
                p = Timeoff.sudo()._pb_preview_request(emp.id, lt.id, day, day, **args)
        except AccessError:
            return {'ok': False, 'error': _("You cannot request leave for this person.")}
        except (UserError, ValidationError) as exc:
            return {'ok': False, 'error': self._leave_refusal(exc, emp, day, lt, part, when)}
        if not p.get('ok'):
            return {'ok': False, 'error': self._leave_refusal(
                p.get('error'), emp, day, lt, part, when)}
        reason = ''
        if p.get('clash'):
            reason = self._leave_sentence('overlap', emp, when, lt)
        elif p.get('blocked'):
            reason = self._leave_refusal(p.get('block_reason'), emp, day, lt, part, when)
        else:
            reason = self._route_block(emp, lt, day, kw)
        su = Timeoff.sudo()
        unit = p.get('unit') or 'day'
        balance = ''
        if p.get('counted_kind') and p.get('ledger'):
            left = p['ledger'].get('left') or 0.0
            balance = _("%(now)s left now, %(after)s after approval",
                        now=su._len_label(left, unit),
                        after=su._len_label(p.get('left_after') or 0.0, unit))
            if (p.get('left_after') or 0.0) < 0:
                balance = _("%(now)s left now, %(after)s below zero after approval",
                            now=su._len_label(left, unit),
                            after=su._len_label(p.get('left_after') or 0.0, unit))
        elif p.get('unpaid'):
            balance = _("Unpaid. Not taken from a balance.")
        else:
            balance = _("Not taken from a balance.")
        return {
            'ok': True,
            'error': '',
            'amount': p.get('days_label') or '',
            'balance': balance,
            'approver': p.get('approver_label') or '',
            'blocked': bool(reason),
            'block_reason': reason,
        }

    # ------------------------------------------------------------ plain words
    @api.model
    def _row_day_label(self, day, given=False):
        """The row's day as the row shows it. The screen sends its own label
        (its date format comes from the browser, whose calendar names can
        differ from the server's); a direct call gets the server's
        `_day_label`. Only a short single line is taken."""
        if isinstance(given, str):
            given = ' '.join(given.split())
            if given and len(given) <= 40:
                return given
        return self._day_label(day) if day else ''

    @api.model
    def _leave_case(self, emp, day, lt, part='full'):
        """WHY the leave module refused, decided from facts and never from
        its message, which is already in the reader's language (check 2 F2):
        'kind' (not a kind this person may take), 'locked' (the day is sent
        to payroll), 'overlap' (the person already has leave that day),
        'balance' (a counted kind with too little left), else 'unknown'."""
        if not emp or not lt:
            return 'unknown'
        if lt.id not in self._kind_ids_for(emp, {}):
            return 'kind'
        cid = emp.company_id.id or self.env.company.id
        if day and 'pb.wf.lock' in self.env and day in \
                self.env['pb.wf.lock'].sudo()._locked_dates(cid, [day]):
            return 'locked'
        Timeoff = self.env['pb.timeoff'].sudo()
        if day and Timeoff._pb_clash(emp, day, day):
            return 'overlap'
        if lt.requires_allocation:
            nums = Timeoff._pb_ledger_numbers([emp.id], [lt.id]).get((emp.id, lt.id)) or {}
            left = nums.get('left') or 0.0
            if (lt.request_unit or 'day') == 'hour':
                need = 0.0
            else:
                need = 0.5 if part in ('am', 'pm') else 1.0
            floor = 0.0
            if getattr(lt, 'allows_negative', False):
                floor = -float(getattr(lt, 'max_allowed_negative', 0) or 0)
            if left - need < floor - 1e-6 or (need == 0.0 and left <= floor):
                return 'balance'
        return 'unknown'

    @api.model
    def _leave_sentence(self, case, emp, when, lt):
        """Our own sentence for a case, in the reader's language."""
        name = (emp.name if emp else '') or ''
        kind = (lt.name if lt else '') or ''
        if case == 'overlap':
            return _("%(name)s already has leave on %(day)s.", name=name, day=when)
        if case == 'locked':
            return _("Leave cannot be changed for this day: it is sent to payroll.")
        if case == 'balance':
            # one sentence for every kind and language: no "days" / "hours"
            # word next to a kind name that may already say it, in any
            # language ("Compensatory Days", "Ngày nghỉ bù")
            return _("%(name)s has no %(kind)s left.", name=name, kind=kind)
        if case == 'kind':
            return _("%(name)s cannot take %(kind)s.", name=name, kind=kind)
        if case == 'access':
            return _("You cannot request leave for this person.")
        return _("This leave could not be saved. Open Time off to see why.")

    @api.model
    def _leave_refusal(self, raw, emp, day, lt, part='full', when=None):
        """One short sentence, written for the HR reader, for a refusal from
        the leave module (fix round B3, check 2 F2): the case comes from
        `_leave_case`; an access refusal is said as one. The leave module's
        own text goes to the server log only."""
        if isinstance(raw, AccessError):
            case = 'access'
        else:
            case = self._leave_case(emp, day, lt, part)
        if isinstance(raw, Exception):
            raw = self._plain(raw)
        raw = ' '.join(str(raw or '').split())
        if raw:
            _logger.info('pb_attendance_flow: leave refusal (%s) for employee %s on %s: %s',
                         case, emp.id if emp else 0, day, raw)
        if when is None:
            when = self._day_label(day) if day else ''
        return self._leave_sentence(case, emp, when, lt)

    @api.model
    def _route_block_sentence(self):
        return _("You cannot approve leave you file, and nobody else is set to "
                 "approve it. Ask the person who looks after approvals.")

    @api.model
    def _route_nobody_sentence(self):
        return _("Nobody is set up to approve this leave yet. Ask the person "
                 "who looks after approvals.")

    @api.model
    def _route_block(self, emp, lt, day, kw):
        """Would the company's leave route ever let this request be
        approved? The same walk the real save makes (`engine.submit` →
        `_build_steps`), on an unsaved draft FILED BY THE CALLER, writing
        nothing: which steps apply (a leave path skips "Their manager" when
        the manager is the one filing), who holds each, and the independence
        swap to a backup. A step that cannot be held at all → the "nobody is
        set up" sentence; a step held only by the person filing it, with no
        backup → the "you cannot approve leave you file" sentence; else ''.
        These are exactly the two refusals `_leave_stuck` makes of the saved
        request, so the box, the bulk bar and a direct call agree (check 2
        F1). Never raises."""
        Leave = self.env['hr.leave'].sudo()
        if 'approval_request_id' not in Leave._fields or 'biz.approval.engine' not in self.env:
            return ''
        try:
            from odoo.addons.biz_approval_workflow.models import definition as D
            from odoo.addons.biz_approval_workflow.models.chain_shim import step_grouping_ref
            Timeoff = self.env['pb.timeoff'].sudo()
            vals = Timeoff._pb_request_vals(emp, lt, day, day, kw.get('period_from'),
                                            kw.get('period_to'), kw.get('hour_from'),
                                            kw.get('hour_to'))
            # the filer is the caller: the saved request's `create_uid`. The
            # draft must know it too — a leave path reads "who entered it" to
            # decide whether "Their manager" can approve (`_lp_conflict_uids`)
            draft = Leave.new(dict(vals, create_uid=self.env.uid))
            if not draft._leave_engine_managed():
                return ''
            engine = self.env['biz.approval.engine'].sudo()
            ctx = draft._approval_context()
            ctx['maker_uids'] = sorted(set(ctx.get('maker_uids') or []) | {self.env.uid})
            process = self.env['biz.approval.process']._by_key('leave')
            company = self.env['res.company'].sudo().browse(int(ctx['company_id']))
            _b, version, _t, error = engine._resolve_binding(
                company, process, ctx.get('scope_keys'), ctx.get('kind_key'))
            if error or not version:
                return ''
            d = D.normalise(version.definition)
            # the facts `engine.submit` adds before it builds the steps
            if any(step_grouping_ref(step['who']) for step in d['steps']):
                employee = engine._country_route_employee(draft, ctx, company)
                ctx['facts'] = dict(ctx.get('facts') or {}, **engine._grouping_unit_facts(
                    d, employee, fields.Date.to_date(ctx.get('scope_date'))
                    or fields.Date.context_today(self)))
            if any(step['who'].get('mode') == 'country' for step in d['steps']):
                employee = engine._country_route_employee(draft, ctx, company)
                ctx['facts'] = dict(ctx.get('facts') or {},
                                    approval_work_country={
                                        'value': getattr(employee, 'payroll_country', False) or ''},
                                    approval_country_employee={'value': employee.id or False})
            on_date = fields.Date.to_date(ctx.get('scope_date')) \
                or fields.Date.context_today(self)
            for step in d['steps']:
                if step['kind'] in ('notify', 'fast'):
                    continue
                included, _why = engine._step_included(d, step, ctx, record=draft)
                if not included:
                    continue
                people, issue = engine._resolve_step_people(
                    step, ctx, company, on_date, record=draft)
                if issue and issue.get('level') == 'block':
                    return self._route_nobody_sentence()
                _people, notes = engine._conflict_swap(people, ctx, d['safeguards'])
                if any(n.get('code') == 'conflict_no_backup' for n in notes):
                    return self._route_block_sentence()
        except Exception:  # noqa: BLE001 — a preview line never breaks the box
            _logger.info('pb_attendance_flow: the leave route could not be previewed',
                         exc_info=True)
        return ''

    @api.model
    def _leave_stuck(self, leave):
        """The same question asked of the request the route really made: it
        is blocked, or an open step waits only on the person who filed it."""
        if 'approval_request_id' not in leave._fields:
            return ''
        request = leave.sudo().approval_request_id
        if not request:
            return ''
        if request.state == 'blocked':
            return self._route_nobody_sentence()
        if request.state != 'pending':
            return ''
        open_steps = request.step_ids.filtered(lambda s: s.status in ('pending', 'active'))
        stuck = {n.get('step') for n in (request.seat_notes or [])
                 if n.get('code') == 'conflict_no_backup'} & set(open_steps.mapped('title'))
        if stuck:
            return self._route_block_sentence()
        return ''

    @api.model
    def convert_to_leave(self, items):
        """Make a leave request for each row: {employee_id, date, row_key,
        shift_id, type_id, part ('full' | 'am' | 'pm'), day_label}. Outcome
        'waiting' (on its approval path), 'approved' (the kind needs nobody),
        with `stays` when only half the day is covered (the other half still
        needs times). Per DAY: a whole-day leave clears every row of it."""
        return self._day_run(items, self._leave_one, per_day=True)

    @api.model
    def _leave_one(self, item, batch):
        emp, day, row = self._open_day_row(item, batch, 'leave')
        mode = self._leave_mode(emp, officer=batch.setdefault(
            'leave_officer', self._leave_officer()))
        if not mode:
            raise _FixRefusal(_("You cannot request leave for this person."))
        try:
            type_id = int(item.get('type_id') or 0)
        except (TypeError, ValueError):
            type_id = 0
        lt = self.env['hr.leave.type'].sudo().browse(type_id).exists() if type_id else False
        if not lt:
            raise _FixRefusal(_("Pick a kind of leave."))
        when = self._row_day_label(day, item.get('day_label'))
        if lt.id not in self._kind_ids_for(emp, batch.setdefault('kinds', {})):
            raise _FixRefusal(self._leave_sentence('kind', emp, when, lt))
        part = item.get('part') or 'full'
        kw = self._leave_args(emp, day, row, lt, part)
        Timeoff = self.env['pb.timeoff']
        try:
            # its own savepoint: a refused create is gone BEFORE the reason is
            # worked out from the facts (it must not find itself as "already
            # has leave")
            with self.env.cr.savepoint():
                if mode == 'officer':
                    # the leave module's own door, AS THE REAL USER: its checks
                    # (balance, overlap, country, past dates) and its route apply
                    res = Timeoff.apply_on_behalf(
                        emp.id, lt.id, day, day, note=False,
                        period_from=kw.get('period_from'), period_to=kw.get('period_to'),
                        hour_from=kw.get('hour_from'), hour_to=kw.get('hour_to'))
                    leave = self.env['hr.leave'].sudo().browse(res['id'])
                else:
                    # owner A2: the leave module's narrow path for a direct report
                    leave = Timeoff._pb_file_for_report(
                        emp, lt, day, day, kw.get('period_from'), kw.get('period_to'),
                        kw.get('hour_from'), kw.get('hour_to'))
        except AccessError:
            _logger.info('pb_attendance_flow: leave for %s on %s refused', emp.id, day,
                         exc_info=True)
            raise _FixRefusal(_("You cannot request leave for this person.")) from None
        except (UserError, ValidationError) as exc:
            self.env.invalidate_all(flush=False)
            raise _FixRefusal(self._leave_refusal(exc, emp, day, lt, part, when)) from None
        state = leave.state
        if state in ('refuse', 'cancel'):
            raise UserError(_("This leave could not be saved. Open Time off to see why."))
        stuck = self._leave_stuck(leave)
        if stuck:
            # a request nobody may ever approve is not made at all (the row's
            # savepoint takes it back)
            raise UserError(stuck)
        mark = self.env['pb.attendance.day.mark']._sealed().create(self._mark_vals(
            emp, day, 'leave', leave_id=leave.id, leave_state_at_save=state,
            leave_part=part if part in ('am', 'pm') else 'full',
            shift_id=row.get('shift_id') or False, via=mode))
        stays = part in ('am', 'pm')
        return {
            'outcome': 'approved' if state == 'validate' else 'waiting',
            'mark_id': mark.id,
            'stays': stays,
            'name': emp.name or '',
            'day': self._day_label(day),
            # the whole day is covered (every shift of it), unless half a day
            # or the hours of one shift were asked for
            'whole_day': not stays and (lt.request_unit or 'day') != 'hour',
        }

    # ------------------------------------------------------------ 2. day off
    @api.model
    def mark_day_off(self, items):
        """Cancel each row's published shift with a reason: {employee_id,
        date, row_key, shift_id, reason_code, note}. Per SHIFT: on a day with
        two shifts each row cancels its own."""
        return self._day_run(items, self._day_off_one)

    @api.model
    def _holiday_refusal(self, act='day_off'):
        if act == 'absent':
            return _("This day is a public holiday, so it stays paid. It cannot be "
                     "marked as absent.")
        if act == 'leave':
            return _("This day is a public holiday, so it stays paid. No leave is "
                     "needed.")
        return _("This day is a public holiday, so it stays paid. It cannot be "
                 "marked as day off.")

    @api.model
    def _day_off_one(self, item, batch):
        emp, day, row = self._open_day_row(item, batch, 'day_off')
        if self._own_day(emp):
            raise _FixRefusal(_(
                "You cannot change your own day. Ask someone else to do it."))
        if self._paid_holiday(emp, day):
            # cancelling the shift would take the holiday pay away
            raise _FixRefusal(self._holiday_refusal('day_off'))
        code, note = self._reason_note(item, DAY_OFF_REASONS)
        shift = self._day_shift(emp, day, row)
        if not shift or shift.state != 'published':
            raise _FixRefusal(_(
                "Someone already dealt with this day. The list will refresh."),
                stale=True)
        real = shift.with_env(self.env)
        if real._filtered_access('write'):
            # the roster's own right: its own verbs, as the real user
            writer, via = real, 'roster'
        elif self._is_officer():
            # owner A1: HR and payroll officers, from this row only. The
            # checks above are this action's own (officer, not their own
            # day, the person in their people, the row still open, the day
            # not sent to payroll); then ONE shift is cancelled through an
            # elevated write. sudo keeps the uid, so the shift's history and
            # the day mark name the real person; the mark says how.
            writer, via = shift.sudo(), 'officer'
        else:
            raise _FixRefusal(_("You cannot change the roster for this person."))
        prev = {'shift_prev_state': shift.state,
                'shift_prev_start': shift.start_datetime,
                'shift_prev_end': shift.end_datetime}
        # the reason is tracked on the shift, so its history says who and why
        writer.write({'pb_off_reason': code, 'pb_off_note': note or False})
        writer.action_cancel()
        if writer.state != 'cancelled':
            raise UserError(_("This shift could not be cancelled. Change it on the roster."))
        mark = self.env['pb.attendance.day.mark']._sealed().create(self._mark_vals(
            emp, day, 'day_off', reason_code=code, note=note or False,
            shift_id=shift.id, via=via, **prev))
        if via == 'officer':
            _logger.info('pb_attendance_flow: day off by officer uid %s for employee %s on %s '
                         '(shift %s, mark %s)', self.env.uid, emp.id, day, shift.id, mark.id)
        return {'outcome': 'done', 'mark_id': mark.id, 'name': emp.name or '',
                'day': self._day_label(day), 'whole_day': False}

    # ------------------------------------------------------------ 3. absent
    @api.model
    def mark_absent(self, items):
        """Accept each row's day as absent: {employee_id, date, row_key,
        reason_code, note}. Pay is unchanged: the day already counts as an
        absence (a shift with no clock times). Per DAY: on a day with two
        shifts one mark clears both rows, and Undo brings both back."""
        return self._day_run(items, self._absent_one, per_day=True)

    @api.model
    def _absent_one(self, item, batch):
        emp, day, row = self._open_day_row(item, batch, 'absent')
        if not self._is_officer():
            raise _FixRefusal(_("Only HR or payroll can mark a day as absent."))
        if self._own_day(emp):
            raise _FixRefusal(_(
                "You cannot change your own day. Ask someone else in HR to do it."))
        code, note = self._reason_note(item, ABSENT_REASONS)
        mark = self.env['pb.attendance.day.mark']._sealed().create(self._mark_vals(
            emp, day, 'absent', reason_code=code, note=note or False,
            shift_id=row.get('shift_id') or False))
        return {'outcome': 'done', 'mark_id': mark.id, 'name': emp.name or '',
                'day': self._day_label(day), 'whole_day': True}

    # ------------------------------------------------------------ undo
    @api.model
    def undo_day_marks(self, mark_ids):
        """Take back decisions made from the row: only by the person who made
        them, only for ten minutes, only on a day not sent to payroll. One
        result per id."""
        self._require()
        if not isinstance(mark_ids, (list, tuple)):
            mark_ids = [mark_ids]
        out = []
        Mark = self.env['pb.attendance.day.mark']
        # one neutral sentence for an id that does not exist and for one made
        # by somebody else: it never tells that a record exists (check 2 F4.4)
        refuse = _("You cannot undo this.")
        for raw in list(mark_ids)[:MAX_FIX_ITEMS]:
            res = {'mark_id': raw, 'ok': False, 'outcome': 'error', 'message': ''}
            try:
                if isinstance(raw, bool):
                    raise ValueError(raw)
                mid = int(raw)
            except (TypeError, ValueError):
                res['message'] = refuse
                out.append(res)
                continue
            res['mark_id'] = mid
            mark = Mark.sudo().browse(mid).exists()
            if not mark or mark.marked_by_id != self.env.user or self.env.su:
                res['message'] = refuse
                out.append(res)
                continue
            try:
                with self.env.cr.savepoint():
                    res['outcome'] = mark.with_env(self.env)._undo()
                    res['ok'] = True
            except (UserError, ValidationError, AccessError) as exc:
                self.env.invalidate_all(flush=False)
                res['message'] = self._plain(exc)
            out.append(res)
        return out

    # ------------------------------------------------------------ the last ten minutes
    @api.model
    def _recent_marks(self):
        """The caller's own day decisions still inside the undo window, in
        the shape of the "Saved in the last 10 minutes" line."""
        now = fields.Datetime.now()
        since = now - timedelta(minutes=MARK_UNDO_MINUTES)
        recs = self.env['pb.attendance.day.mark'].sudo().search([
            ('marked_by_id', '=', self.env.uid), ('undone', '=', False),
            ('marked_at', '>=', since)], order='id desc', limit=50)
        words = {
            'leave': _("Leave request"),
            'day_off': _("Day off"),
            'absent': _("Absent"),
        }
        out = []
        for m in recs:
            left = MARK_UNDO_MINUTES * 60 - int((now - m.marked_at).total_seconds())
            if left <= 0:
                continue
            out.append({
                'key': 'm%s' % m.id,
                'mark_id': m.id,
                'correction_id': False,
                'name': m.employee_id.name or '',
                'date': m.date.isoformat() if m.date else '',
                'times': words.get(m.kind, ''),
                'outcome': 'mark',
                'seconds_left': left,
            })
        return out

    @api.model
    def _recent_fixes(self):
        fixes = super()._recent_fixes()
        for f in fixes:
            f.setdefault('key', 'c%s' % f['correction_id'])
            f.setdefault('mark_id', False)
        rows = fixes + self._recent_marks()
        rows.sort(key=lambda r: -r['seconds_left'])
        return rows
