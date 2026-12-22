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

    def _flags(self, team, within=None, excused=None):
        """Flagged days. `within` (roster rows) bounds every lookup to those
        rows only; each row's result depends on its own history, queue job
        and evidence, so a bounded call returns exactly the unbounded result
        restricted to `within`. `excused` may be passed when the caller has
        already computed it for a superset of `within`."""
        # Both the nightly sweep and rule activation can flag a day. A later
        # successful sweep supersedes old matching warnings. Keep real locks.
        company = self.env.company
        if within is not None and not within:
            return []
        bound = [('roster_id', 'in', within.ids)] if within is not None else []
        rules = self.env['pb.work.rules'].sudo().search([
            ('company_id', '=', company.id), ('state', '=', 'active')])
        history = self.sudo().search_fetch(field_names=HISTORY, domain=[('company_id', '=', company.id)] +
            ([('employee_id', 'in', team)] if team else []) + bound)
        latest = {(h.roster_id.id, h.employee_id.id, h.day): h for h in reversed(history)}
        queue = self.env['pb.work.recalculation'].sudo().search([
            ('company_id', '=', company.id), ('state', '=', 'review')] +
            ([('roster_id.employee_id', 'in', team)] if team else []) + bound)
        queue.fetch(['roster_id', 'rule_id', 'note'])
        notes = {(j.roster_id.id, j.rule_id.id): j.note for j in queue}
        ids = history.roster_id.ids + queue.roster_id.ids
        rows = self.env['hr.shift.planning'].sudo().search_fetch(self._domain(team) + (
            [('id', 'in', within.ids)] if within is not None else []) + [
            '|', ('id', 'in', ids), '&', ('pb_calculation_status', '!=', False),
            ('pb_calculation_status', 'not in', ['Paid holiday without punches',
             'In timesheets; attendance and overtime approval required',
             'This shift capture window has not finished yet.'])], CLOSER, order='date desc,employee_id,id')
        days = []
        if excused is None:
            excused = rows._pb_excused_dates()
        for row in rows:
            emp = row.employee_id
            last = latest.get((row.id, emp.id, row.date))
            # Approved whole-day leave closes the day even after a review.
            if row.id in excused and (not last or excused[row.id] == 'leave'):
                continue
            leave = self._leave_mark(last)
            rule = next((r.id for r in rules if r.date_from <= row.date), None)
            note = notes.get((row.id, rule))
            calc = row.pb_calculation_status or ''
            cleared = calc in ('Paid holiday without punches', 'In timesheets; attendance and overtime approval required')
            if cleared and issue(note) != 'locked':
                note = None
            if not last and not note and (cleared or not calc):
                continue
            state = 0
            if last and (last.action in ('suggest', 'ask') or leave == 'wait' or
                         (last.action == 'submit' and last.correction_id.state == 'submitted')):
                state = 1
            elif last and last.action == 'save' and cleared and not note:
                state = 2
            kind = 'draft' if row.state == 'draft' else issue(note or calc)
            if row.state == 'completed':
                kind = 'locked'
            days.append(dict(id=row.id, name=emp.name, code=emp.barcode or emp.pb_clock_code or '',
                             dep=emp.department_id.name or '—', date=str(row.date), k=kind, status=state,
                             lv=leave))
        return days

    # ------------------------------------------------------------ on leave
    @staticmethod
    def _leave_mark(event):
        """'' unless the day's latest step sent a leave request; then where
        that request is: 'wait', 'ok' (approved) or 'back' (refused, sent
        back, cancelled or gone)."""
        if not event or event.action != 'leave':
            return ''
        leave = event.leave_id.sudo()
        if not leave.exists() or leave.state in ('refuse', 'cancel'):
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
        """'' when "On leave" may be offered for this day, else why not."""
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

    def _leave_kinds(self, emp):
        """The kinds this person may use (their own page's list), less the
        kinds counted in hours: this screen asks for whole days only."""
        kinds = self.env['pb.ess.workforce']._my_appliable_types(emp)
        return kinds.filtered(lambda k: (k.request_unit or 'day') != 'hour'), bool(
            kinds.filtered(lambda k: k.request_unit == 'hour'))

    def _leave_overlap(self, row):
        if self.env['hr.leave'].sudo().search_count([
                ('employee_id', '=', row.employee_id.id), ('state', 'not in', ('refuse', 'cancel')),
                ('request_date_from', '<=', row.date), ('request_date_to', '>=', row.date)]):
            return Said('overlap', _('%s already has leave on this day.', row.employee_id.name))
        return ''

    def _leave_options(self, row, block):
        emp = row.employee_id
        kinds, hours = self._leave_kinds(emp)
        TO = self.env['pb.timeoff'].sudo()
        nums = TO._pb_ledger_numbers([emp.id], kinds.ids) if kinds else {}

        def card(kind):
            n = nums.get((emp.id, kind.id)) or {}
            counted = bool(kind.requires_allocation)
            return dict(counted=counted, left=round(n.get('left') or 0.0, 2) if counted else None,
                        waiting=round(n.get('waiting') or 0.0, 2))
        out = []
        for kind in self.env['pb.ess.workforce']._pb_kind_order(kinds, card):
            out.append(dict(card(kind), id=kind.id, name=kind.name or '', unpaid=bool(TO._kind_unpaid(kind))))
        # Nothing is chosen for the manager: the kind is always their pick.
        problem = block or self._leave_overlap(row)
        return dict(kinds=out, hours=hours, problem=problem, problem_code=getattr(problem, 'code', ''))

    def _leave_plain(self, exc, emp):
        """One plain sentence for a refusal from the leave rules."""
        text = str((exc.args and exc.args[0]) or exc or '')
        if getattr(exc, 'pb_code', ''):
            return Said(exc.pb_code, text)
        low = text.lower()
        if 'overlap' in low:
            return Said('overlap', _('%s already has leave on this day.', emp.name))
        if 'allocation' in low or 'balance' in low or 'enough' in low:
            return self._no_days(emp)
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

    @staticmethod
    def _no_days(emp):
        return Said('no_days', _('%s has no days left of this kind. Choose another kind.', emp.name))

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

    def _leave_run(self, row, admin, kind_id, note='', dry=False):
        """Send (or, dry, try and roll back) a whole-day leave request for the
        ROW's employee and date. The self-service builders and checks, the
        create under sudo after the scope gate (as the employee's own page
        does), the past-date fact and HR's alert (D2)."""
        emp = row.employee_id
        kinds, _hours = self._leave_kinds(emp)
        try:
            kind_id = int(kind_id or 0)
        except (TypeError, ValueError):
            kind_id = 0
        if kind_id not in kinds.ids:
            raise refuse(Said('choose_kind', _('Choose a kind of leave.')))
        overlap = self._leave_overlap(row)
        if overlap:
            raise refuse(overlap)
        W = self.env['pb.ess.workforce']
        text = self._leave_text(self.env.user.name)
        if note:
            text = text + ' ' + note
        vals, kind = W._leave_vals(emp, kind_id, row.date, row.date, note=text)
        count = W._preview_leave_core(emp, kind_id, row.date, row.date)
        if not count.get('ok'):
            raise refuse(Said('', count['error']) if count.get('error')
                         else Said('choose_kind', _('Choose a kind of leave.')))
        if count.get('blocked'):
            raise refuse(self._no_days(emp))
        if not count.get('amount'):
            raise refuse(Said('not_working', _('%s is not due to work on this day in their work calendar, so no '
                                               'leave can be counted. Ask HR.', emp.name)))
        Leave = self.env['hr.leave'].sudo()
        # D2: past days are allowed from here; the request is still marked as
        # entered late, and HR is told unless an officer entered it.
        verdict = Leave._pb_backdate_verdict(dict(vals), as_officer=self.env['hr.leave']._pb_is_officer(),
                                             refuse=False)
        result = dict(amount=count['amount'], counted=bool(count.get('counted')),
                      after=count.get('after'), kind=kind.name or '')
        try:
            with self.env.cr.savepoint():
                leave = Leave.with_context(**(QUIET if dry else {})).create(vals)
                if hasattr(leave, 'action_confirm') and leave.state == 'draft':
                    leave.action_confirm()
                leave.flush_recordset()
                result.update(self._leave_route(leave, admin))
                if dry:
                    raise _Rollback()
                self._event(row, 'leave', text, leave=leave)
        except _Rollback:
            return result
        except (UserError, ValidationError) as exc:
            raise refuse(self._leave_plain(exc, emp)) from None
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
            return self._leave_options(row, block)
        if block:
            raise refuse(block)
        if data['op'] == 'leave_preview':
            return self._leave_run(row, admin, data.get('type'), dry=True)
        if data.get('version') != facts['version']:
            raise refuse(Said('changed', _('This day changed. Refresh the list and check again.')))
        note = data.get('note') or ''
        if not isinstance(note, str) or len(note.strip()) > 300:
            raise refuse(Said('note_long', _('Keep the note to 300 characters or fewer.')))
        return dict(self._leave_run(row, admin, data.get('type'), note.strip()), sent=True)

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
        latest = history[:1]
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
        leave = self._leave_info(latest, mark) if mark else None
        outcome = self._leave_outcome(latest, mark, zone) if mark else None
        lock = latest.leave_id.sudo().exists().approval_request_id.lock_revision if mark == 'wait' else 0
        status = self._guard(row, correction if submitted else False)
        proposal = latest.proposal if latest.action == 'suggest' or submitted else None
        return dict(shift=row.shift_template_id.id, shifts=shifts, tz=zone.zone,
            punches=[str(p) for p in points], before=row.pb_policy_id.capture_before,
            after=(rules.values or {}).get('capture_after_hours') or row.pb_policy_id.capture_after,
            saved=[str(local(v, zone)) for v in (actual.check_in, actual.check_out) if v],
            source=source, version=f'{hashlib.sha256(str((source, points)).encode()).hexdigest()}-{latest.id or 0}-{request.lock_revision or 0}-{mark}{lock or 0}', guard=status, state=row.state,
            normal=row.pb_normal_hours, overtime=row.pb_overtime_hours, proposal=proposal,
            stale=bool(proposal and (proposal.get('source') != source or
                proposal.get('raw') != self._raw_window(row.date, shifts, proposal['shift'],
                    [str(p) for p in points], row.pb_policy_id.capture_before,
                    (rules.values or {}).get('capture_after_hours') or row.pb_policy_id.capture_after))),
            notice=row.pb_calculation_status or jobs.note or '',
            log=self._log_lines(history, latest, outcome, zone),
            pending=latest.action in ('ask', 'suggest') or submitted or mark == 'wait', leave=leave,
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
            lines.append(dict(action=h.action, reason=self._leave_note(h) if h.action == 'leave' else h.reason,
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

    def _event(self, row, action, reason, proposal=None, correction=None, leave=None):
        if not isinstance(reason, str) or not 0 < len(reason.strip()) <= 500:
            raise UserError(_('Add a short reason before continuing.'))
        return self.sudo().create(dict(roster_id=row.id, company_id=row.company_id.id,
            employee_id=row.employee_id.id, day=row.date, action=action, reason=reason.strip(),
            proposal=proposal, correction_id=correction.id if correction else False,
            leave_id=leave.id if leave else False))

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
        if not self._history(row):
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
        if (self._history(row)[:1].action == 'save' and op not in ('reopen', 'preview')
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
        if op == 'reopen' and admin and self._history(row)[:1].action == 'save':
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
            correction = self._history(row)[:1].correction_id.sudo(False)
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
                return {'sent': self._history(row)[:1].action != 'save'}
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
        if link._history(row)[:1] != link:
            raise UserError(_('This proposal has changed.'))
        facts = link._facts(row)
        if facts['stale']:
            raise UserError(_('New information arrived. Return this correction and check the times again.'))
        plan, vals = link._plan(row, facts, link.proposal)
        if (self.new_check_in != vals.get('pb_corrected_in') or self.new_check_out != vals.get('pb_corrected_out')
                or self.correction_type != ('adjust' if row.pb_attendance_id else 'create')):
            raise UserError(_('Return this correction and check the original times.'))
        link._calculate(row, plan, vals, link.reason, corrected=True)
