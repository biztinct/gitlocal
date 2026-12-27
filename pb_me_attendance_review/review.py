"""Private attendance inbox. No blanket model access for portal users.

The only entry point resolves the employee from the session, including on
preview, batch and repeat requests. Never accept a company or user from JS.
"""
import hashlib
import json
import logging
from datetime import datetime, time, timedelta

import pytz

from odoo import fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.pb_attendance_policy.models.policy import _CALC_TOKEN
from odoo.addons.pb_attendance_flow.models.hr_attendance import PB_ATT_CORRECTION_CTX, _CORR_TOKEN

_logger = logging.getLogger(__name__)

#: The dry run of "On leave" creates the request and rolls it back. Nothing it
#: does may reach anybody (the same keys pb_timeoff's own prediction uses).
QUIET = dict(mail_create_nolog=True, mail_create_nosubscribe=True, mail_notrack=True,
             tracking_disable=True, mail_activity_automation_skip=True, mail_notify_force_send=False)


#: What the checks read from a roster row, so one query brings it for any
#: number of rows (the ORM's own prefetch asks again for every 1,000).
CLOSER = ['employee_id', 'company_id', 'date', 'state', 'shift_template_id', 'start_datetime', 'end_datetime',
          'pb_policy_id', 'pb_attendance_id', 'pb_corrected_in', 'pb_corrected_out', 'pb_calculation_status']

#: Calculation notes that ask nothing of a reviewer.
CALM = ['Paid holiday without punches', 'In timesheets; attendance and overtime approval required',
        'This shift capture window has not finished yet.']

HISTORY = ['roster_id', 'employee_id', 'day', 'action', 'correction_id', 'leave_id']


class Said(str):
    """A plain sentence for the screen with a stable key (ATTREVIEW-V2 P2),
    so the page can show it in the reader's language. The text stays the
    English fallback for anything that does not know the key."""
    code = ''

    def __new__(cls, code, text):
        said = super().__new__(cls, text)
        said.code = code
        return said


def refuse(said):
    """A UserError carrying the sentence's key (portal.py passes it on)."""
    exc = UserError(str(said))
    exc.pb_code = getattr(said, 'code', '') or ''
    return exc


class _Rollback(Exception):
    """Leaves the dry run's savepoint the way it came in."""


def utc(value):
    return value.astimezone(pytz.utc).replace(tzinfo=None)


def local(value, zone):
    return pytz.utc.localize(value).astimezone(zone).replace(tzinfo=None)


def clock_text(hour):
    """A float hour as the HH:MM the shared request builder reads. A leave
    record cannot start at 00:00 (an empty hour there) nor end at 24:00, so
    those two edges move by one minute."""
    total = min(max(round(hour * 60), 1), 1439)
    return '%02d:%02d' % divmod(total, 60)


def hour_of(value, day):
    """Hours since `day`'s midnight for a naive local time (may pass 24)."""
    return (value - datetime.combine(day, time.min)).total_seconds() / 3600


def issue(note):
    note = (note or '').lower()
    if any(k in note for k in ('protected', 'closed', 'approved', 'submitted', 'frozen')):
        return 'locked'
    if 'overlap' in note or 'linked' in note or 'earlier punch' in note:
        return 'overlap'
    if 'overtime' in note:
        return 'ot'
    if 'first and last' in note or 'no clear' in note:
        return 'missing'
    return 'shift'


class DayReview(models.Model):
    _name = 'pb.team.day.review'
    _description = 'Attendance review history'
    _order = 'id desc'

    # Append-only from the service. No direct RPC access, including to notes.
    roster_id = fields.Many2one('hr.shift.planning', required=True, index=True, ondelete='restrict')
    employee_id = fields.Many2one('hr.employee', required=True, index=True)
    company_id = fields.Many2one('res.company', required=True, index=True)
    day = fields.Date(required=True, index=True)
    action = fields.Selection([(k, k.title()) for k in
                               ('ask', 'suggest', 'return', 'save', 'publish', 'reopen', 'submit', 'refuse',
                                'leave')], required=True)
    reason = fields.Text(required=True)
    proposal = fields.Json()
    correction_id = fields.Many2one('hr.attendance.correction', ondelete='restrict', index=True)
    # ATTREVIEW-V2 P2: "On leave" sends a normal leave request; the day waits
    # for its decision and comes back for review when it is refused.
    leave_id = fields.Many2one('hr.leave', ondelete='set null', index=True)
    # Written when the request is sent, only when it asks for part of the day:
    # {part: am/pm/hours, hour_from, hour_to (as picked, on the shift's
    # clock), kind}. It outlives the leave record.
    leave_part = fields.Json()

    def _scope(self):
        user, company = self.env.user, self.env.company
        if user.has_group('hr_attendance.group_hr_attendance_manager') or user.has_group('base.group_system'):
            return True, []
        if user.share and company not in user._portal_supervisor_companies():
            raise AccessError(_('Ask your administrator for team access.'))
        me = self.env['hr.employee'].sudo().search([
            ('company_id', '=', company.id), ('user_id', '=', user.id)], limit=1)
        team = self.env['pb.me.team'].team(me).filtered(
            lambda e: e.company_id == company and e.user_id != user)
        if not team:
            raise AccessError(_('Only team managers can review attendance.'))
        return False, team.ids

    def _domain(self, team):
        domain = [('company_id', '=', self.env.company.id),
                  ('employee_id.company_id', '=', self.env.company.id),
                  ('employee_id.user_id', '!=', self.env.uid),
                  ('pb_policy_id.company_id', '=', self.env.company.id),
                  ('state', '!=', 'cancelled')]
        if team:
            domain.append(('employee_id', 'in', team))
        return domain

    def _history(self, row):
        return self.sudo().search([('company_id', '=', row.company_id.id),
            ('employee_id', '=', row.employee_id.id), ('day', '=', row.date), ('roster_id', '=', row.id)])

    def _steps(self, row):
        """The review steps that decide where the day stands. A part-day
        leave request is not one of them: approving it never clears the day,
        so the day keeps the state it had (ATTREVIEW V3-B)."""
        return self._history(row).filtered(lambda h: not h.leave_part)

    def _rules(self, row):
        return self.env['pb.work.rules']._for_day(row.company_id, row.date)

    def _queue(self, row):
        return self.env['pb.work.recalculation'].sudo().search([
            ('roster_id', '=', row.id), ('company_id', '=', row.company_id.id),
            ('rule_id', '=', self._rules(row).id)], limit=1)

    def _list(self, admin, team):
        company = self.env.company
        days = self._flags(team)
        people = self.env['hr.employee'].sudo().search([
            ('company_id', '=', company.id), ('user_id', '!=', self.env.uid)] +
            ([('id', 'in', team)] if team else []))
        departments = sorted({e.department_id.name or '—' for e in people} | {r['dep'] for r in days})
        return dict(admin=admin, departments=departments, company=company.name, user=self.env.user.name, days=days,
                    tz=self.env.user.tz or 'UTC', today=str(fields.Date.context_today(self)))

    @staticmethod
    def _of_rows(field, rows, days=None):
        """Domain for the records whose `field` is one of these roster rows.
        Thousands of numbers cost more to send and compare than the answer is
        worth, so a long period is asked for by its dates instead: the caller
        must then leave out what is not in `rows` (another team, a cancelled
        shift). `days` when the caller already knows the rows' dates."""
        if len(rows) <= 1000:
            return [(field, 'in', rows.ids)]
        days = days or rows.mapped('date')
        return [(field + '.date', '>=', min(days)), (field + '.date', '<=', max(days))]

    def _flags(self, team, within=None, excused=None, noted=None, days=None, domain=None):
        """Flagged days. `within` (roster rows) bounds every lookup to those
        rows only; each row's result depends on its own history, queue job
        and evidence, so a bounded call returns exactly the unbounded result
        restricted to `within`. `excused` may be passed when the caller has
        already computed it for a superset of `within`, and `noted`: the ids
        of the `within` rows whose calculation left a note that is not CALM.
        `days`: the dates of `within`. `domain`: which shifts count, when not
        those this reader may see (days worked out for everybody, sheet.py)."""
        # Both the nightly sweep and rule activation can flag a day. A later
        # successful sweep supersedes old matching warnings. Keep real locks.
        company = self.env.company
        if within is not None and not within:
            return []
        bound, ours = [], None
        if within is not None:
            bound, ours = self._of_rows('roster_id', within, days), set(within.ids)
        rules = self.env['pb.work.rules'].sudo().search([
            ('company_id', '=', company.id), ('state', '=', 'active')])
        history = self.sudo().search_fetch(field_names=HISTORY, domain=[('company_id', '=', company.id)] +
            ([('employee_id', 'in', team)] if team else []) + bound)
        if ours is not None:
            history = history.filtered(lambda h: h.roster_id.id in ours)
        latest = {(h.roster_id.id, h.employee_id.id, h.day): h for h in reversed(history)
                  if not h.leave_part}
        newest = {h.roster_id.id: h.id for h in reversed(history)}
        joined = self._leave_joined(self.sudo().browse(newest.values()))
        queue = self.env['pb.work.recalculation'].sudo().search([
            ('company_id', '=', company.id), ('state', '=', 'review')] +
            ([('roster_id.employee_id', 'in', team)] if team else []) + bound)
        queue.fetch(['roster_id', 'rule_id', 'note'])
        if ours is not None:
            queue = queue.filtered(lambda j: j.roster_id.id in ours)
        notes = {(j.roster_id.id, j.rule_id.id): j.note for j in queue}
        ids = history.roster_id.ids + queue.roster_id.ids
        noticed = ['|', ('id', 'in', ids), '&', ('pb_calculation_status', '!=', False),
                   ('pb_calculation_status', 'not in', CALM)]
        if noted is not None:
            noticed = [('id', 'in', list({*ids, *noted}))]
        elif within is not None:
            noticed = [('id', 'in', within.ids)] + noticed
        rows = self.env['hr.shift.planning'].sudo().search_fetch(
            (domain or self._domain(team)) + noticed, CLOSER, order='date desc,employee_id,id' if within is None else 'id')
        days = []
        if excused is None:
            excused = rows._pb_excused_dates()
        for row in rows:
            emp = row.employee_id
            last = latest.get((row.id, emp.id, row.date))
            # Approved whole-day leave closes the day even after a review.
            if row.id in excused and (not last or excused[row.id] == 'leave'):
                continue
            leave = joined.get(row.id) or self._leave_mark(last)
            rule = next((r.id for r in rules if r.date_from <= row.date), None)
            note = notes.get((row.id, rule))
            calc = row.pb_calculation_status or ''
            cleared = calc in ('Paid holiday without punches', 'In timesheets; attendance and overtime approval required')
            if cleared and issue(note) != 'locked':
                note = None
            if not last and not note and (cleared or not calc):
                continue
            state = 0
            if leave == 'wait' or last and (last.action in ('suggest', 'ask') or
                         (last.action == 'submit' and last.correction_id.state == 'submitted')):
                state = 1
            elif last and last.action == 'save' and cleared and not note:
                state = 2
            kind = 'draft' if row.state == 'draft' else issue(note or calc)
            if row.state == 'completed':
                kind = 'locked'
            days.append(dict(id=row.id, person=emp.id, name=emp.name, code=emp.barcode or emp.pb_clock_code or '',
                             dep=emp.department_id.name or '—', date=str(row.date), k=kind, status=state,
                             lv=leave))
        return days

    # ------------------------------------------------------------ on leave
    def _leave_joined(self, events):
        """{roster id: 'wait' or 'ok'} for the days whose newest step (these
        events) is a part-day request and whose open and approved leave
        together covers the day, such as a morning and an afternoon. One
        search for any number of days."""
        events = events.filtered('leave_part')
        if not events:
            return {}
        leaves = self.env['hr.leave'].sudo().search([
            ('employee_id', 'in', events.employee_id.ids), ('state', 'in', ('confirm', 'validate1', 'validate')),
            ('request_date_from', '<=', max(events.mapped('day'))),
            ('request_date_to', '>=', min(events.mapped('day')))])
        by_person = leaves.grouped('employee_id')
        out = {}
        for event in events:
            row = event.roster_id
            if row.employee_id != event.employee_id or row.date != event.day:
                continue
            there = by_person.get(event.employee_id, leaves.browse()).filtered(
                lambda v, day=event.day: v.request_date_from <= day <= v.request_date_to)
            if there and row._pb_leave_covers(there, row):
                out[row.id] = 'ok' if all(v.state == 'validate' for v in there) else 'wait'
        return out

    @staticmethod
    def _leave_mark(event):
        """'' unless this step sent a leave request; then where that request
        is: 'wait', 'ok' (approved) or 'back' (refused, sent back, cancelled
        or gone)."""
        if not event or event.action != 'leave':
            return ''
        # No exists(): a deleted leave empties this field, and a check per step
        # would cost one query for each.
        leave = event.leave_id.sudo()
        if not leave or leave.state in ('refuse', 'cancel'):
            return 'back'
        return 'ok' if leave.state == 'validate' else 'wait'

    def _no_clock(self, row):
        """No clock record at all for the day, read the way an approved leave
        excuses it (day_evidence._pb_excused_dates)."""
        if row.pb_attendance_id or row.pb_corrected_in or row.pb_corrected_out:
            return False
        zone = row.pb_policy_id.tz
        points = row._pb_day_punches()
        emp = row.employee_id.id
        if points.get((emp, zone, row.date)):
            return False
        stop = local(row.end_datetime, pytz.timezone(zone))
        return not (stop.date() > row.date and any(
            p <= stop + timedelta(hours=row.pb_policy_id.capture_after)
            for p in points.get((emp, zone, stop.date()), ())))

    def _leave_block(self, row, facts):
        """'' when "On leave" may be offered for this day, else why not.
        Never on a day with a clock record, not even for part of it: payroll
        reads leave on a clocked day as a conflict."""
        if facts['leave'] and facts['leave']['state'] == 'wait':
            return Said('leave_waiting', _('A leave request for this day is already waiting for a decision.'))
        if facts['pending']:
            return Said('day_waiting', _('This day is already waiting for a decision.'))
        if any(d['status'] == 2 for d in self._flags([], row)):
            return Said('reviewed', _('This day is already reviewed. Reopen it first.'))
        if facts['guard'] or row.state != 'published':
            return Said('locked', _('This day is closed or locked, so it cannot be marked as leave here.'))
        key = (row.employee_id.id, row.date)
        if key in self.env['pb.timesheet.freeze'].sudo().frozen_map({key}) or (
                'pb.wf.lock' in self.env and row.date in set(
                    self.env['pb.wf.lock'].sudo()._locked_dates(row.company_id, [row.date]))):
            return Said('locked', _('This day is closed or locked, so it cannot be marked as leave here.'))
        if self.env['hr.attendance.correction'].sudo().search_count([
                ('employee_id', '=', row.employee_id.id), ('date', '=', row.date),
                ('state', 'in', ['draft', 'submitted'])]):
            return Said('correction_waiting', _('A time correction is waiting for this day.'))
        joined = row.employee_id.sudo().date_of_joining
        if joined and row.date < joined:
            return Said('before_joining',
                        _('This day is before %s joined, so it cannot be marked as leave.', row.employee_id.name))
        if not self._no_clock(row):
            return Said('has_clock', _('This day has clock records, so it cannot be marked as leave.'))
        return ''

    def _leave_parts(self, history):
        """The day's part-day leave requests, newest first: those waiting or
        approved, and a refused one while it is the newest."""
        out = []
        for event in history.filtered('leave_part'):
            leave, mark = event.leave_id.sudo(), self._leave_mark(event)
            if mark == 'back' and out:
                continue
            state = {'wait': 'waiting', 'ok': 'approved'}.get(mark) or (
                'refused' if leave.state == 'refuse' else 'cancelled')
            out.append(dict(event.leave_part, state=state,
                            kind=leave.holiday_status_id.name or event.leave_part.get('kind') or ''))
        return out

    def _leave_info(self, event, mark):
        """What the drawer says about the day's leave request."""
        leave = event.leave_id.sudo().exists()
        info = dict(state=mark, kind=leave.holiday_status_id.name or '', waiting_for='', request=False)
        request = leave.approval_request_id if leave and 'approval_request_id' in leave._fields else False
        if not request:
            return info
        request = request.sudo()
        uid = self.env.uid
        if mark == 'wait':
            step = request.step_ids.filtered(lambda s: s.status == 'active')[:1]
            info['waiting_for'] = ', '.join(step.seat_ids.filtered(
                lambda seat: seat.status == 'open').acting_user_id.mapped('name'))
        # The approvals page lives on the person's own portal, which needs
        # an employee record; without one the link would only bounce home.
        if not self.env.user.sudo().employee_ids:
            return info
        if uid in request.step_ids.seat_ids.acting_user_id.ids or uid in request.decision_ids.user_id.ids:
            info['request'] = request.id
        return info

    def _leave_outcome(self, event, mark, zone):
        """The history line for a decided request, or None."""
        leave = event.leave_id.sudo().exists()
        if mark == 'wait' or not mark:
            return None
        if not leave:
            action = 'leave_cancelled'
        elif leave.state == 'validate':
            action = 'leave_ok'
        elif leave.state == 'refuse':
            action = 'leave_back' if getattr(leave, 'pb_sent_back', False) else 'leave_refused'
        else:
            action = 'leave_cancelled'
        request = leave.approval_request_id.sudo() if leave and 'approval_request_id' in leave._fields else False
        decision = request.decision_ids.sorted('id')[-1:] if request else False
        when = (decision.stamp if decision else leave.write_date) if leave else event.write_date
        return dict(action=action, reason=(decision.reason or '') if decision else '',
                    user=decision.user_id.name if decision else '',
                    at=local(when, zone).strftime('%d %b %Y · %H:%M') if when else '',
                    when=local(when, zone).strftime('%Y-%m-%d %H:%M') if when else '', times='')

    def _leave_kinds(self, emp, whole=True):
        """The kinds this person may use (their own page's list). When the
        whole day cannot be leave, only those that can be taken in part."""
        kinds = self.env['pb.ess.workforce']._my_appliable_types(emp)
        return kinds if whole else kinds.filtered(lambda k: k.request_unit in ('half_day', 'hour'))

    def _leave_there(self, row):
        """The person's open or approved leave on this day."""
        return self.env['hr.leave'].sudo().search([
            ('employee_id', '=', row.employee_id.id), ('state', 'not in', ('refuse', 'cancel')),
            ('request_date_from', '<=', row.date), ('request_date_to', '>=', row.date)])

    def _leave_overlap(self, row, part=False):
        """Any leave on the day stops a whole day; only leave that covers the
        day stops part of it (the leave rules check the hours themselves)."""
        there = self._leave_there(row)
        if part:
            there = there if row._pb_leave_covers(there, row) else there.browse()
        if there:
            return Said('overlap', _('%s already has leave on this day.', row.employee_id.name))
        return ''

    def _leave_times(self, row, facts):
        """The planned shift in hours since midnight, and the times to start
        from (a leave request in hours stops at midnight)."""
        zone = pytz.timezone(facts['tz'])
        start, end = (hour_of(local(v, zone), row.date) for v in (row.start_datetime, row.end_datetime))
        return dict(shift=[start, end], fill=[start, min(end, 24)])

    def _leave_options(self, row, facts, block):
        emp = row.employee_id
        problem = block or self._leave_overlap(row, part=True)
        there = bool(self._leave_there(row))
        whole = not there
        kinds = self._leave_kinds(emp, whole)
        if not problem and not kinds and there:
            problem = self._leave_overlap(row)
        TO = self.env['pb.timeoff'].sudo()
        nums = TO._pb_ledger_numbers([emp.id], kinds.ids) if kinds else {}

        # The ledger is in days for every kind. Kinds counted in hours show
        # hours: the same balance the preview takes the request from.
        W = self.env['pb.ess.workforce']
        hours = {k.id: (W._allocation_row(k, emp, row.date) or {}).get('virtual_remaining_leaves')
                 for k in kinds if k.request_unit == 'hour' and k.requires_allocation}
        # Extra hours worked and not used yet: no allowance, but still a limit.
        hours.update({k.id: self._leave_extra_hours(emp) for k in kinds if self._leave_from_extra(k)})

        def card(kind):
            n = nums.get((emp.id, kind.id)) or {}
            counted = bool(kind.requires_allocation) or kind.id in hours
            left = hours[kind.id] if kind.id in hours else n.get('left')
            return dict(counted=counted, left=round(left or 0.0, 2) if counted else None,
                        left_unit='hour' if kind.id in hours else 'day',
                        waiting=round(n.get('waiting') or 0.0, 2))
        out = []
        for kind in W._pb_kind_order(kinds, card):
            out.append(dict(card(kind), id=kind.id, name=kind.name or '', unit=kind.request_unit or 'day',
                            unpaid=bool(TO._kind_unpaid(kind))))
        # Nothing is chosen for the manager: the kind is always their pick.
        return dict(kinds=out, whole=whole, partly=there, times=self._leave_times(row, facts),
                    problem=problem, problem_code=getattr(problem, 'code', ''))

    @staticmethod
    def _leave_from_extra(kind):
        """Is this kind paid for with extra hours worked? Such a kind asks for
        no allowance, but the leave rules refuse it when the hours run out."""
        return bool('overtime_deductible' in kind._fields and kind.overtime_deductible
                    and not kind.requires_allocation)

    def _leave_extra_hours(self, emp):
        """The extra hours the leave rules still let this person take off;
        requests that are waiting are already taken out."""
        return self.env['hr.leave'].sudo()._get_deductible_employee_overtime(emp.sudo())[emp.sudo()]

    def _leave_ask(self, row, facts, kind, data):
        """The checked part of the day: (part, arguments for the shared
        request builder, [from, to] or None)."""
        unit, part = kind.request_unit or 'day', data.get('part') or 'full'
        if part not in ('full', 'am', 'pm', 'hours'):
            raise refuse(Said('choose_part', _('Choose which part of the day.')))
        if unit == 'hour' and part != 'hours':
            raise refuse(Said('only_hours', _('This kind of leave is counted in hours. Choose the start and end time.')))
        if unit == 'half_day' and part == 'hours':
            raise refuse(Said('only_half', _('This kind of leave is for a whole day, a morning or an afternoon.')))
        if unit == 'day' and part != 'full':
            raise refuse(Said('only_whole', _('This kind of leave is for whole days only.')))
        if part == 'full':
            return part, {}, None
        if part != 'hours':
            return part, dict(period_from=part, period_to=part), None
        begin, end = data.get('hour_from'), data.get('hour_to')
        if any(type(v) not in (int, float) or not 0 <= v <= 24 for v in (begin, end)) or begin >= end:
            raise refuse(Said('bad_hours', _('Choose a start time and an end time. The end must be after the start.')))
        times = self._leave_times(row, facts)
        low, high = times['shift']

        def same(a, b):
            return abs(a - b) < 1 / 120
        # A shift may start or end off the quarter hour; its own edges are fine.
        if any(not same(v * 4, round(v * 4)) and not same(v, low) and not same(v, high) for v in (begin, end)):
            raise refuse(Said('quarter', _('Use quarter hours, for example 13:00 or 13:15.')))
        if begin < low - 1 / 120 or end > high + 1 / 120:
            if high > 24:
                raise refuse(Said('after_midnight', _('This shift passes midnight. Only the hours before midnight can '
                                                      'be sent from here. Ask HR for the rest.')))
            raise refuse(Said('outside_shift', _('Choose times inside the planned shift.')))
        return part, self._leave_own_clock(row, facts, begin, end), [begin, end]

    def _leave_own_clock(self, row, facts, begin, end):
        """The hours picked on the shift's clock, as the leave record keeps
        them: on the person's own clock (hr.leave._to_utc), the same instant."""
        emp = row.employee_id.sudo()
        ours, theirs = pytz.timezone(facts['tz']), pytz.timezone(emp.tz or self.env.user.tz or 'UTC')
        midnight = datetime.combine(row.date, time.min)
        begin, end = (hour_of(local(utc(ours.localize(midnight + timedelta(hours=v))), theirs), row.date)
                      for v in (begin, end))
        if begin < 0 or end > 24:
            raise refuse(Said('other_zone', _('These hours fall on two dates on the clock %s works by. Ask HR to '
                                              'enter this leave.', emp.name)))
        return dict(hour_from=clock_text(begin), hour_to=clock_text(end))

    def _leave_plain(self, exc, emp, kind, part=False):
        """One plain sentence for a refusal from the leave rules."""
        text = str((exc.args and exc.args[0]) or exc or '')
        if getattr(exc, 'pb_code', ''):
            return Said(exc.pb_code, text)
        low = text.lower()
        if 'overlap' in low:
            return Said('overlap_part', _('%s already has leave at this time.', emp.name)) if part else \
                Said('overlap', _('%s already has leave on this day.', emp.name))
        if 'allocation' in low or 'balance' in low or 'enough' in low:
            left = self._leave_extra_hours(emp) if self._leave_from_extra(kind) else 0
            return self._not_enough(emp, kind) if left > 0 else self._no_days(emp, kind)
        if 'approver' in low:
            return self._nobody()
        first = ' '.join(text.replace('\t', ' ').split('\n')[0].split())
        if not first or 'odoo' in low or len(first) > 220:
            return self._cannot()
        return Said('', first)

    @staticmethod
    def _nobody():
        return Said('nobody', _('Nobody is set up to approve this leave yet. Ask the person who looks after '
                                'approvals to fix it.'))

    @staticmethod
    def _cannot():
        return Said('cannot', _('This leave request could not be made. Ask HR to enter it.'))

    def _leave_in_hours(self, kind):
        return kind.request_unit == 'hour' or self._leave_from_extra(kind)

    def _no_days(self, emp, kind):
        """Nothing left, said in the unit the kind is counted in."""
        if self._leave_in_hours(kind):
            return Said('no_hours', _('%s has no hours left of this kind. Choose another kind.', emp.name))
        return Said('no_days', _('%s has no days left of this kind. Choose another kind.', emp.name))

    def _not_enough(self, emp, kind):
        if self._leave_in_hours(kind):
            return Said('not_enough_hours', _('%s does not have enough hours of this kind left. Choose less time or '
                                              'another kind.', emp.name))
        return Said('not_enough', _('%s does not have enough leave of this kind left. Choose less time '
                                    'or another kind.', emp.name))

    @staticmethod
    def _own_entry():
        return Said('own_entry', _('Your approval rules do not let you approve leave that you send, and nobody else can '
                 'approve this step. Ask the person who looks after approvals to add another approver.'))

    def _leave_decide(self, request, step):
        """D3: a team manager who marks the day counts as the manager step.
        Their own decision through the approvals door every team manager
        uses (pb.approval.inbox._record_decision, real uid under sudo). Never
        with an approval exception: an exception exists to make a person
        write why they approve something they were part of, which this
        screen does not ask. Refused -> plain message, nothing is sent."""
        Inbox = self.env['pb.approval.inbox'].sudo()
        reason = _('Marked as leave from Attendance review. This counts as the manager approval.')
        request.invalidate_recordset()
        try:
            with self.env.cr.savepoint():
                Inbox._record_decision(request.id, step.key, 'approve', reason, request.lock_revision,
                                       'attreview-leave:%s:%s' % (request.id, step.key), False)
        except (UserError, AccessError):
            raise refuse(self._own_entry()) from None
        return True

    def _leave_route(self, leave, admin):
        """Where the new request went: who decides next, in plain facts."""
        leave.invalidate_recordset()
        out = dict(names='', self_step=False, approved=False, auto=False)
        if leave.state == 'validate':
            return dict(out, auto=True, approved=True)
        request = leave.approval_request_id if 'approval_request_id' in leave._fields else False
        if not request:
            # Not run by the approval engine: hr_holidays' own first approver.
            emp, kind = leave.employee_id.sudo(), leave.holiday_status_id.sudo()
            manager = emp.leave_manager_id or emp.parent_id.user_id
            first = (manager or kind.responsible_ids) if kind.leave_validation_type in ('manager', 'both') \
                else kind.responsible_ids
            return dict(out, names=', '.join(first.mapped('name')))
        request = request.sudo()
        if request.state == 'blocked':
            raise refuse(self._nobody())
        if not admin:
            step = request.step_ids.filtered(lambda s: s.status == 'active')[:1]
            if step.seat_ids.filtered(lambda s: s.status == 'open' and s.acting_user_id.id == self.env.uid):
                self._leave_decide(request, step)
                out['self_step'] = True
                request.invalidate_recordset()
                leave.invalidate_recordset()
        if leave.state == 'validate':
            return dict(out, approved=True, auto=not out['self_step'])
        if request.state in ('approved', 'applied'):
            # Every step said yes but the leave itself was not approved (the
            # last step could not be applied): never report it as approved.
            raise refuse(self._cannot())
        if request.state != 'pending':
            raise refuse(self._nobody())
        open_steps = request.step_ids.filtered(lambda s: s.status in ('pending', 'active'))
        stuck = {n.get('step') for n in request.seat_notes or []
                 if n.get('code') == 'conflict_no_backup'} & set(open_steps.mapped('title'))
        if stuck:
            # The sender is the one held back on a stuck step: say so.
            mine = open_steps.filtered(lambda s: s.title in stuck).seat_ids.acting_user_id
            raise refuse(self._own_entry() if self.env.uid in mine.ids else self._nobody())
        step = request.step_ids.filtered(lambda s: s.status == 'active')[:1]
        names = step.seat_ids.filtered(lambda s: s.status == 'open').acting_user_id.mapped('name')
        if not names:
            raise refuse(self._nobody())
        return dict(out, names=', '.join(names))

    def _leave_run(self, row, facts, admin, data, note='', dry=False):
        """Send (or, dry, try and roll back) a leave request for the ROW's
        employee and date: the whole day, a half day or some hours. The
        self-service builders and checks, the create under sudo after the
        scope gate (as the employee's own page does), the past-date fact and
        HR's alert (D2)."""
        emp = row.employee_id
        kinds = self._leave_kinds(emp)
        try:
            kind_id = int(data.get('type') or 0)
        except (TypeError, ValueError):
            kind_id = 0
        if kind_id not in kinds.ids:
            raise refuse(Said('choose_kind', _('Choose a kind of leave.')))
        part, asked, hours = self._leave_ask(row, facts, kinds.filtered(lambda k: k.id == kind_id), data)
        overlap = self._leave_overlap(row, part=part != 'full')
        if overlap:
            raise refuse(overlap)
        W = self.env['pb.ess.workforce']
        text = self._leave_text(self.env.user.name)
        if note:
            text = text + ' ' + note
        vals, kind = W._leave_vals(emp, kind_id, row.date, row.date, note=text, **asked)
        count = W._preview_leave_core(emp, kind_id, row.date, row.date, **asked)
        if not count.get('ok'):
            raise refuse(Said('', count['error']) if count.get('error')
                         else Said('choose_kind', _('Choose a kind of leave.')))
        if count.get('blocked'):
            if (count.get('left_before') or 0) > 0:
                raise refuse(self._not_enough(emp, kind))
            raise refuse(self._no_days(emp, kind))
        if not count.get('amount') and part != 'full':
            raise refuse(Said('not_working_part', _('%s is not due to work at this time in their work calendar, so no '
                                                    'leave can be counted. Ask HR.', emp.name)))
        if not count.get('amount'):
            raise refuse(Said('not_working', _('%s is not due to work on this day in their work calendar, so no '
                                               'leave can be counted. Ask HR.', emp.name)))
        if self._leave_from_extra(kind):
            # The leave rules say the same when the request is made; here the
            # answer is known before, with what would be left.
            left = self._leave_extra_hours(emp)
            taken = self.env['hr.leave'].sudo().new(vals).number_of_hours or 0.0
            if left <= 0:
                raise refuse(self._no_days(emp, kind))
            if left < taken:
                raise refuse(self._not_enough(emp, kind))
            if count.get('unit') == 'hour':
                count = dict(count, counted=True, after=round(left - taken, 2))
        Leave = self.env['hr.leave'].sudo()
        # D2: past days are allowed from here; the request is still marked as
        # entered late, and HR is told unless an officer entered it.
        verdict = Leave._pb_backdate_verdict(dict(vals), as_officer=self.env['hr.leave']._pb_is_officer(),
                                             refuse=False)
        result = dict(amount=count['amount'], counted=bool(count.get('counted')),
                      after=count.get('after'), kind=kind.name or '', unit=count.get('unit') or 'day',
                      part=part, hours=hours)
        try:
            with self.env.cr.savepoint():
                leave = Leave.with_context(**(QUIET if dry else {})).create(vals)
                if hasattr(leave, 'action_confirm') and leave.state == 'draft':
                    leave.action_confirm()
                leave.flush_recordset()
                # The day waits only for leave that would clear it, alone or
                # with the leave already there (a morning and an afternoon).
                result['waits'] = row._pb_leave_covers(self._leave_there(row), row)
                result.update(self._leave_route(leave, admin))
                if dry:
                    raise _Rollback()
                asked_part = None if row._pb_leave_covers(leave, row) else dict(
                    part=part, kind=kind.name or '', **(dict(zip(('hour_from', 'hour_to'), hours)) if hours else {}))
                self._event(row, 'leave', text, leave=leave, leave_part=asked_part)
        except _Rollback:
            return result
        except (UserError, ValidationError) as exc:
            raise refuse(self._leave_plain(exc, emp, kind, part != 'full')) from None
        except AccessError:
            _logger.info('attendance review: leave for roster %s refused', row.id, exc_info=True)
            raise refuse(self._cannot()) from None
        if verdict == 'late':
            try:
                with self.env.cr.savepoint():
                    leave._pb_alert_hr()
            except Exception:                               # noqa: BLE001
                _logger.warning('attendance review: leave %s is backdated and HR was not told',
                                leave.id, exc_info=True)
        return dict(result, id=leave.id, state=leave.state)

    def _leave_op(self, row, facts, data, admin):
        block = self._leave_block(row, facts)
        if data['op'] == 'leave_options':
            return self._leave_options(row, facts, block)
        if block:
            raise refuse(block)
        if data['op'] == 'leave_preview':
            return self._leave_run(row, facts, admin, data, dry=True)
        if data.get('version') != facts['version']:
            raise refuse(Said('changed', _('This day changed. Refresh the list and check again.')))
        note = data.get('note') or ''
        if not isinstance(note, str) or len(note.strip()) > 300:
            raise refuse(Said('note_long', _('Keep the note to 300 characters or fewer.')))
        return dict(self._leave_run(row, facts, admin, data, note.strip()), sent=True)

    def _punches(self, row, zone):
        emp = row.employee_id
        code = (emp.pb_clock_code or emp.barcode or '').strip()
        codes = row._pb_clock_codes(code) if code else None
        start = datetime.combine(row.date, time.min)
        stop = start + timedelta(days=2)
        points = set()
        if codes:
            points.update(self.env['pb.clock.connector.event'].sudo().search([
                ('company_id', '=', row.company_id.id), ('user_code', 'in', list(codes)),
                ('state', 'in', ['ready', 'posted', 'duplicate']), ('connector_id.tz', '=', zone.zone),
                ('punch_local', '>=', start), ('punch_local', '<', stop)]).mapped('punch_local'))
        ledger = self.env['pb.clock.punch'].sudo().search([
            ('employee_id', '=', emp.id), ('punch_utc', '>=', utc(zone.localize(start))),
            ('punch_utc', '<', utc(zone.localize(stop))),
            ('state', 'in', ['matched', 'paired', 'middle', 'held', 'ignored_duplicate_tap'])])
        points.update(local(p.punch_utc, zone) for p in ledger)
        return sorted(points)

    def _facts(self, row):
        zone = pytz.timezone(row.pb_policy_id.tz)
        history = self._history(row)
        parts = self._leave_parts(history)
        # A part-day leave request never decides where the day stands.
        latest = history.filtered(lambda h: not h.leave_part)[:1]
        correction = latest.correction_id
        request = correction.approval_request_id
        assigned = correction._chain_my_seat() if request else False
        rules = self._rules(row)
        templates = row.pb_policy_id.shift_ids.template_id
        if rules and rules.values.get('shift_choice') == 'auto' and rules.values.get('match_templates'):
            templates = templates.filtered(lambda t: t.id in rules.values['match_templates'])
        shifts = [dict(id=t.id, name=t.name, start=round(t.start_hour*60), end=round(t.end_hour*60))
                  for t in templates if t.active and t.company_id == row.company_id]
        points = self._punches(row, zone)
        actual = row.pb_attendance_id
        jobs = self._queue(row)
        changes = self.env['pb.work.arrangement']._on_day(row.employee_id, row.date)
        version = [row.id, row.employee_id.id, row.state, row.date, row.shift_template_id.id,
                   row.start_datetime, row.end_datetime, row.pb_policy_id.id, row.pb_day_kind, row.pb_category,
                   row.pb_corrected_in, row.pb_corrected_out, rules.id, actual.id, actual.write_date,
                   row.employee_id.pb_attendance_category, shifts,
                   [(i.id, i.write_date) for i in changes], zone.zone, row.pb_policy_id.write_date,
                   row.pb_policy_id.capture_before, row.pb_policy_id.capture_after]
        source = hashlib.sha256(str(version).encode()).hexdigest()
        submitted = latest.action == 'submit' and correction.state == 'submitted'
        mark = self._leave_mark(latest)
        outcome = self._leave_outcome(latest, mark, zone) if mark else None
        sent, joined = latest, self._leave_joined(history[:1]).get(row.id)
        if joined:
            # Together the part-day requests cover the day: it stands as one
            # leave request, shown by the one still waiting.
            mark, asked = joined, history.filtered('leave_part')
            sent = asked.filtered(lambda h: self._leave_mark(h) == joined)[:1] or asked[:1]
        leave = self._leave_info(sent, mark) if mark else None
        lock = sent.leave_id.sudo().exists().approval_request_id.lock_revision if mark == 'wait' else 0
        # Open screens notice a part-day request too (nothing added without one).
        seen = '-p%s%s' % (history[:1].id, ''.join(p['state'][0] for p in parts)) if parts else ''
        status = self._guard(row, correction if submitted else False)
        proposal = latest.proposal if latest.action == 'suggest' or submitted else None
        return dict(shift=row.shift_template_id.id, shifts=shifts, tz=zone.zone,
            punches=[str(p) for p in points], before=row.pb_policy_id.capture_before,
            after=(rules.values or {}).get('capture_after_hours') or row.pb_policy_id.capture_after,
            saved=[str(local(v, zone)) for v in (actual.check_in, actual.check_out) if v],
            source=source, version=f'{hashlib.sha256(str((source, points)).encode()).hexdigest()}-{latest.id or 0}-{request.lock_revision or 0}-{mark}{lock or 0}{seen}', guard=status, state=row.state,
            normal=row.pb_normal_hours, overtime=row.pb_overtime_hours, proposal=proposal,
            stale=bool(proposal and (proposal.get('source') != source or
                proposal.get('raw') != self._raw_window(row.date, shifts, proposal['shift'],
                    [str(p) for p in points], row.pb_policy_id.capture_before,
                    (rules.values or {}).get('capture_after_hours') or row.pb_policy_id.capture_after))),
            notice=row.pb_calculation_status or jobs.note or '',
            log=self._log_lines(history, latest, outcome, zone),
            pending=latest.action in ('ask', 'suggest') or submitted or mark == 'wait', leave=leave, leave_part=parts,
            submitted=submitted, own=latest.create_uid.id == self.env.uid,
            mine=bool(submitted and assigned and latest.create_uid.id != self.env.uid),
            request=request.id if assigned else False,
            waiting_for=self._waiting_for(correction) if submitted else '')

    def _waiting_for(self, correction):
        """Who a sent fix waits for: "HR" when the default route sent a
        manager's own fix there (TIMESHEETS S1 fix round), else the names."""
        label = getattr(correction, '_fix_waiting_label', None)
        if label:
            return label()
        return ', '.join(correction._chain_active_step().seat_ids.filtered(
            lambda seat: seat.status == 'open').acting_user_id.mapped('name'))

    def _log_lines(self, history, latest, outcome, zone):
        """Review history, newest first. Every decided leave request gets its
        own line just above the line that sent it, so an earlier refusal is
        still visible after the day is marked as leave again."""
        lines = []
        for h in history:
            if h == latest:
                done = outcome
            else:
                mark = self._leave_mark(h)
                done = self._leave_outcome(h, mark, zone) if mark and mark != 'wait' else None
            if done:
                lines.append(done)
            lines.append(dict(action=h.action, part=h.leave_part or None,
                              reason=self._leave_note(h) if h.action == 'leave' else h.reason,
                              user=h.create_uid.name,
                              at=local(h.create_date, zone).strftime('%d %b %Y · %H:%M'),
                              # `when` lets the page write the date in the screen's language
                              when=local(h.create_date, zone).strftime('%Y-%m-%d %H:%M'),
                              times=' → '.join(h.proposal[k] for k in ('first', 'last')) if h.proposal else ''))
        return lines

    @staticmethod
    def _leave_text(name):
        return _('Marked as leave by %s from Attendance review.', name)

    def _leave_note(self, event):
        """Only the manager's own note: the page writes "Marked as leave by
        <name>" itself, in the screen's language (the leave request keeps
        the whole English sentence for the approver)."""
        reason = event.reason or ''
        lead = self._leave_text(event.create_uid.name)
        return reason[len(lead):].strip() if reason.startswith(lead) else reason

    def _guard(self, row, correction=False):
        if row.state not in ('published', 'draft') or row.pb_policy_id.state != 'active':
            return _('This day is closed or its attendance rules are inactive.')
        try:
            row._assert_unfrozen()
        except UserError as exc:
            return str(exc)
        if self.env['hr.overtime.request'].sudo().search_count([
                ('employee_id', '=', row.employee_id.id), ('date', '=', row.date),
                ('state', 'in', ['submitted', 'approved'])]):
            return _('Overtime is already with an approver or approved. Return it to draft first.')
        if correction:
            if self.env['hr.attendance.correction'].sudo().search_count([
                    ('employee_id', '=', row.employee_id.id), ('date', '=', row.date),
                    ('state', '!=', 'refused'), ('id', '!=', correction.id)]):
                return _('Another correction exists for this day.')
            return ''
        return self.env['pb.clock.pairing'].sudo()._guards(row.employee_id, {row.date}).get(row.date, '')

    @staticmethod
    def _band(band):
        return dict(min=band.minimum, max=None if band.open_ended else band.maximum,
                    hours=band.hours, pay_late=band.pay_late_minutes)

    def _event(self, row, action, reason, proposal=None, correction=None, leave=None, leave_part=None):
        if not isinstance(reason, str) or not 0 < len(reason.strip()) <= 500:
            raise UserError(_('Add a short reason before continuing.'))
        return self.sudo().create(dict(roster_id=row.id, company_id=row.company_id.id,
            employee_id=row.employee_id.id, day=row.date, action=action, reason=reason.strip(),
            proposal=proposal, correction_id=correction.id if correction else False,
            leave_id=leave.id if leave else False, leave_part=leave_part or False))

    @staticmethod
    def _raw_window(day, shifts, key, points, before, after):
        # Tomorrow's unrelated punches must not invalidate today's suggestion.
        shift = next((s for s in shifts if s['id'] == key), None)
        if not shift:
            return None
        start = datetime.combine(day, time.min) + timedelta(minutes=shift['start'])
        end = start + timedelta(minutes=(shift['end'] - shift['start']) % 1440)
        low = start - timedelta(hours=before)
        high = min(end + timedelta(hours=after), low + timedelta(days=1))
        return [v for v in points if str(low) <= v < str(low + timedelta(days=1)) and v <= str(high)]

    def _plan(self, row, facts, data):
        if facts['guard']:
            raise UserError(facts['guard'])
        if row.state != 'published':
            raise UserError(_('Publish the roster first.'))
        shift = next((s for s in facts['shifts'] if s['id'] == data.get('shift')), None)
        if not shift:
            raise UserError(_('Choose a shift covered by the attendance rules.'))
        zone = pytz.timezone(facts['tz'])
        midnight = datetime.combine(row.date, time.min)
        start = midnight + timedelta(minutes=shift['start'])
        end = start + timedelta(minutes=(shift['end']-shift['start']) % 1440)
        low = start - timedelta(hours=facts['before'])
        high = min(end + timedelta(hours=facts['after']), low + timedelta(days=1))
        try:
            ci, co = [datetime.strptime(data[key], '%Y-%m-%d %H:%M:%S') for key in ('first', 'last')]
            if not (low <= ci < co <= high and co < low + timedelta(days=1) and ci.date() == row.date):
                raise UserError(_('Check both times. They must fit this shift and finish before the next shift.'))
            start, end, begin, finish = [utc(zone.localize(v, is_dst=None)) for v in (start, end, ci, co)]
        except (pytz.AmbiguousTimeError, pytz.NonExistentTimeError):
            raise UserError(_('A clock change affects this time. Check the roster.'))
        if finish > fields.Datetime.now() or finish <= begin:
            raise UserError(_('Check that the shift has finished.'))
        raw = self._raw_window(row.date, facts['shifts'], shift['id'], facts['punches'],
                               facts['before'], facts['after'])
        corrected = bool(row.pb_corrected_in) or len(raw) < 2 or [raw[0], raw[-1]] != [str(ci), str(co)]
        extra = data.get('extra')
        if extra is not None and (type(extra) is not int or not 0 <= extra <= 1440):
            raise UserError(_('Enter overtime in minutes.'))
        plan = dict(shift=shift['id'], first=str(ci), last=str(co), extra=extra, raw=raw, source=facts['source'])
        # Keep the normal boundary on the template. Extend only this day's
        # capture to its confirmed finish, as the automatic matcher does.
        vals = dict(shift_template_id=shift['id'], start_datetime=start,
                    end_datetime=max(end, finish), pb_work_shift_confirmed=True,
                    pb_work_auto_matched=True)
        if corrected:
            vals.update(pb_corrected_in=begin, pb_corrected_out=finish)
        return plan, vals

    def _calculate(self, row, plan, vals, reason, preview=False, corrected=False):
        work = row.with_context(_attendance_calc=_CALC_TOKEN, tracking_disable=preview)
        if corrected:
            work = work.with_context(**{PB_ATT_CORRECTION_CTX: _CORR_TOKEN})
        work.write(vals)
        result = work._policy_calculate()
        if result.get('error'):
            raise UserError(result['error'])
        extra = plan['extra']
        if extra is not None:
            if not result.get('work_rules_id'):
                raise UserError(_('Activate work rules before changing overtime.'))
            maximum = max(0, result['worked_hours'] - result['actual_normal_hours'])
            if extra > round(maximum*60):
                raise UserError(_('Overtime cannot exceed the extra time worked.'))
            if not preview:
                arrangements = self.env['pb.work.arrangement'].sudo()
                old = arrangements._on_day(row.employee_id, row.date).filtered(lambda a: a.kind == 'ot_change')
                values = dict(overtime_hours=extra/60, reason=reason)
                if old:
                    old.write(values)
                else:
                    arrangements.create(dict(values, employee_id=row.employee_id.id, company_id=row.company_id.id,
                        kind='ot_change', date_from=row.date, date_to=row.date))
        if preview:
            # The lateness steps of this person's policy and group, and the one
            # the calculator used (same match as pb_attendance_policy.engine).
            late = result.get('late_minutes') or 0
            category = result.get('category')
            steps = row.pb_policy_id.band_ids.filtered(
                lambda b: b.confirmed and b.category == category).sorted('minimum')
            step = next((i for i, b in enumerate(steps) if b.minimum <= late
                         and (b.open_ended or late < b.maximum)), None)
            return dict(normal=round(result['normal_hours']*60), breaks=round(result['break_hours']*60),
                        overtime=round(result['overtime_hours']*60) if extra is None else extra,
                        worked=round(result['worked_hours']*60), deduction=round(result['penalty_hours']*60),
                        night=round(result['night_hours']*60), warning=result.get('overtime_review') if extra is None else '',
                        pieces=[[s['start'], s['end'], s['kind']] for s in result['segments']],
                        late=int(late), pol=row.pb_policy_id.id, cat=category or '', step=step,
                        steps=[self._band(b) for b in steps])
        if not work._process_calculation():
            raise UserError(work.pb_calculation_status or _('Check the punches before continuing.'))
        if json.loads(work.pb_calculation_json).get('overtime_review'):
            raise UserError(_('Check the overtime minutes and enter the agreed amount.'))
        if corrected:
            work.pb_attendance_id.write({'pb_entry_source': 'correction'})
        work.write({'pb_calculation_checked_at': fields.Datetime.now()})
        job = self._queue(row)
        if job and job.state in ('review', 'queued'):
            job.write({'state': 'done', 'note': False})
        self._event(row, 'save', reason, plan)

    def _submit(self, row, plan, vals, reason):
        # Even a manager must send a changed punch through the correction
        # workflow. Submit as the actual reviewer, preserving create_uid.
        if not isinstance(reason, str):
            raise UserError(_('Add a short reason.'))
        reason = reason.strip()
        correction = self.env['hr.attendance.correction'].create(dict(
            employee_id=row.employee_id.id, date=row.date, reason=reason,
            attendance_id=row.pb_attendance_id.id,
            correction_type='adjust' if row.pb_attendance_id else 'create',
            new_check_in=vals['pb_corrected_in'], new_check_out=vals['pb_corrected_out']))
        self._event(row, 'submit', reason, plan, correction)
        correction.action_submit()

    def _handle(self, data):
        admin, team = self._scope()
        op = data['op']
        if op == 'list':
            return self._list(admin, team)
        if op == 'batch':
            items = data['items']
            if not admin or not 1 <= len(items) <= 20:
                raise AccessError(_('Choose up to 20 shifts.'))
            for item in sorted(items, key=lambda i: int(i['id'])):
                self._one(dict(item, op='save', reason=data.get('reason')), admin, team, bulk=True)
            return {'ok': True}
        return self._one(data, admin, team)

    def _one(self, data, admin, team, bulk=False):
        row = self.env['hr.shift.planning'].sudo().search(
            self._domain(team) + [('id', '=', int(data['id']))], limit=1)
        if not row:
            raise AccessError(_('This day is outside your team.'))
        op = data['op']
        if op not in ('detail', 'leave_options', 'leave_preview'):
            self.env.cr.execute('SELECT id FROM hr_shift_planning WHERE id = %s FOR UPDATE', (row.id,))
        if not self._steps(row):
            note = row.pb_calculation_status
            queue = self._queue(row)
            if (not note or note in ('In timesheets; attendance and overtime approval required',
                                     'Paid holiday without punches', 'This shift capture window has not finished yet.')) and (
                    queue.state != 'review' or (note and issue(queue.note) != 'locked')):
                raise UserError(_('This day no longer needs review. Refresh your list.'))
        facts = self._facts(row)
        if op == 'detail':
            facts['can_leave'] = not bulk and not self._leave_block(row, facts)
            return facts
        if op in ('leave_options', 'leave_preview', 'leave'):
            if bulk:
                raise AccessError(_('Check the selected action.'))
            return self._leave_op(row, facts, data, admin)
        if facts['leave'] and facts['leave']['state'] == 'wait':
            raise refuse(Said('leave_waiting', _('A leave request for this day is already waiting for a decision.')))
        if data.get('version') != facts['version']:
            raise UserError(_('This day changed. Refresh the list and check again.'))
        reason = data.get('reason')
        if op in ('save', 'ask', 'return', 'reopen', 'publish') and (
                not isinstance(reason, str) or not 0 < len(reason.strip()) <= 500):
            raise UserError(_('Enter a reason in 500 characters or fewer.'))
        if facts['pending'] and not admin and op != 'preview':
            raise AccessError(_('Already sent for review.'))
        if (self._steps(row)[:1].action == 'save' and op not in ('reopen', 'preview')
                and row.pb_calculation_status in ('Paid holiday without punches',
                    'In timesheets; attendance and overtime approval required') and self._queue(row).state != 'review'):
            raise UserError(_('Reopen the reviewed day first.'))
        if op == 'ask' and not facts['pending'] and not admin:
            self._event(row, 'ask', reason)
            return {'ok': True}
        if op == 'return' and admin and facts['pending'] and not facts['submitted']:
            self._event(row, 'return', reason)
            return {'ok': True}
        if facts['guard']:
            raise UserError(facts['guard'])
        if op == 'reopen' and admin and self._steps(row)[:1].action == 'save':
            self._event(row, 'reopen', reason)
            return {'ok': True}
        if op == 'publish' and admin and row.state == 'draft':
            row.sudo(False).action_publish()
            self._event(row, 'publish', reason)
            job = self._queue(row)
            if job and job.state == 'review':
                job.write({'state': 'queued', 'note': False})
            return {'ok': True}
        if op == 'approve' and admin and facts['mine']:
            if facts['stale']:
                raise UserError(_('The clock records changed. Return this request from Approvals.'))
            correction = self._steps(row)[:1].correction_id.sudo(False)
            correction.action_approve()
            if correction.approval_request_id.state == 'approved' and correction.state != 'approved':
                return {'attention': True}
            return {'ok': True, 'sent': correction.state != 'approved'}
        if op not in ('preview', 'save') or (facts['submitted'] and op != 'preview'):
            raise AccessError(_('Check the selected action.'))
        plan, vals = self._plan(row, facts, data)
        if facts['stale'] and op == 'save':
            raise UserError(_('Return the suggestion and check the latest times first.'))
        if bulk and ('pb_corrected_in' in vals or plan['extra'] is not None or facts['pending']
                     or row.shift_template_id.id != plan['shift'] or facts['saved']):
            raise UserError(_('Review changes to times or shifts one day at a time.'))
        if bulk or op == 'preview' or not admin or 'pb_corrected_in' in vals:
            # One calculator for preview and posting. No preview writes survive.
            with self.env.cr.savepoint() as sp:
                preview = self._calculate(row, plan, vals, reason, preview=True)
                preview['correction'] = 'pb_corrected_in' in vals
                sp.rollback()
            if op == 'preview':
                return preview
            if preview['warning']:
                raise UserError(_('Check the agreed overtime before sending.'))
            if bulk:
                if (preview['deduction'] or not preview['normal'] or len(plan['raw']) != 2
                        or plan['last'][:10] != str(row.date) or row.shift_template_id.end_hour <= row.shift_template_id.start_hour):
                    raise UserError(_('Review this day on its own.'))
                row.sudo(False).check_access('write')
                self._calculate(row, plan, vals, reason)
                return {'ok': True}
            if admin:
                row.sudo(False).check_access('write')
                self._submit(row, plan, vals, reason)
                return {'sent': self._steps(row)[:1].action != 'save'}
            self._event(row, 'suggest', reason, plan)
            return {'sent': True}
        row.sudo(False).check_access('write')
        self._calculate(row, plan, vals, reason)
        return {'ok': True}


class AttendanceCorrection(models.Model):
    _inherit = 'hr.attendance.correction'

    def _approval_detail(self, request):
        detail = super()._approval_detail(request)
        link = self.env['pb.team.day.review'].sudo().search([
            ('correction_id', '=', self.id)], limit=1)
        if link:
            # TIMESHEETS S1 fix round 2: the base chips already read the day
            # and times in the person's own zone (07:30 AM, with the zone);
            # this used to replace them with a stamp in seconds and UTC offset
            chips = list(detail['chips'])
            if link.proposal['extra'] is not None:
                chips.append(dict(label=_('Requested overtime (minutes)'), value=str(link.proposal['extra'])))
            detail['chips'] = chips
        return detail

    def _apply(self):
        link = self.env['pb.team.day.review'].sudo().search([
            ('correction_id', '=', self.id)], limit=1)
        if not link:
            return super()._apply()
        # A roster-linked correction must re-run policy, never create a
        # second free-standing attendance. The native workflow checks approval.
        row = link.roster_id
        if (self.env.company != row.company_id or row.employee_id != link.employee_id or row.date != link.day
                or self.employee_id != row.employee_id or self.date != row.date
                or self.attendance_id != row.pb_attendance_id or self.reason != link.reason):
            raise AccessError(_('A different reviewer must check the original correction.'))
        self.env.cr.execute('SELECT id FROM hr_shift_planning WHERE id = %s FOR UPDATE', (row.id,))
        if link._steps(row)[:1] != link:
            raise UserError(_('This proposal has changed.'))
        facts = link._facts(row)
        if facts['stale']:
            raise UserError(_('New information arrived. Return this correction and check the times again.'))
        plan, vals = link._plan(row, facts, link.proposal)
        if (self.new_check_in != vals.get('pb_corrected_in') or self.new_check_out != vals.get('pb_corrected_out')
                or self.correction_type != ('adjust' if row.pb_attendance_id else 'create')):
            raise UserError(_('Return this correction and check the original times.'))
        link._calculate(row, plan, vals, link.reason, corrected=True)
