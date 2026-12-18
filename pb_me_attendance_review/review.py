"""Private attendance inbox. No blanket model access for portal users.

The only entry point resolves the employee from the session, including on
preview, batch and repeat requests. Never accept a company or user from JS.
"""
import hashlib
import json
from datetime import datetime, time, timedelta

import pytz

from odoo import fields, models, _
from odoo.exceptions import AccessError, UserError
from odoo.addons.pb_attendance_policy.models.policy import _CALC_TOKEN
from odoo.addons.pb_attendance_flow.models.hr_attendance import PB_ATT_CORRECTION_CTX, _CORR_TOKEN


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
                               ('ask', 'suggest', 'return', 'save', 'publish', 'reopen', 'submit', 'refuse')], required=True)
    reason = fields.Text(required=True)
    proposal = fields.Json()
    correction_id = fields.Many2one('hr.attendance.correction', ondelete='restrict', index=True)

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
        history = self.sudo().search([('company_id', '=', company.id)] +
            ([('employee_id', 'in', team)] if team else []) + bound)
        latest = {(h.roster_id.id, h.employee_id.id, h.day): h for h in reversed(history)}
        queue = self.env['pb.work.recalculation'].sudo().search([
            ('company_id', '=', company.id), ('state', '=', 'review')] +
            ([('roster_id.employee_id', 'in', team)] if team else []) + bound)
        notes = {(j.roster_id.id, j.rule_id.id): j.note for j in queue}
        ids = history.roster_id.ids + queue.roster_id.ids
        rows = self.env['hr.shift.planning'].sudo().search(self._domain(team) + (
            [('id', 'in', within.ids)] if within is not None else []) + [
            '|', ('id', 'in', ids), '&', ('pb_calculation_status', '!=', False),
            ('pb_calculation_status', 'not in', ['Paid holiday without punches',
             'In timesheets; attendance and overtime approval required',
             'This shift capture window has not finished yet.'])], order='date desc,employee_id,id')
        days = []
        if excused is None:
            excused = rows._pb_excused_dates()
        for row in rows:
            if row.id in excused and (row.id, row.employee_id.id, row.date) not in latest:
                continue
            emp = row.employee_id
            last = latest.get((row.id, emp.id, row.date))
            rule = next((r.id for r in rules if r.date_from <= row.date), None)
            note = notes.get((row.id, rule))
            calc = row.pb_calculation_status or ''
            cleared = calc in ('Paid holiday without punches', 'In timesheets; attendance and overtime approval required')
            if cleared and issue(note) != 'locked':
                note = None
            if not last and not note and (cleared or not calc):
                continue
            state = 0
            if last and (last.action in ('suggest', 'ask') or
                         (last.action == 'submit' and last.correction_id.state == 'submitted')):
                state = 1
            elif last and last.action == 'save' and cleared and not note:
                state = 2
            kind = 'draft' if row.state == 'draft' else issue(note or calc)
            if row.state == 'completed':
                kind = 'locked'
            days.append(dict(id=row.id, name=emp.name, code=emp.barcode or emp.pb_clock_code or '',
                             dep=emp.department_id.name or '—', date=str(row.date), k=kind, status=state))
        return days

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
        status = self._guard(row, correction if submitted else False)
        proposal = latest.proposal if latest.action == 'suggest' or submitted else None
        return dict(shift=row.shift_template_id.id, shifts=shifts, tz=zone.zone,
            punches=[str(p) for p in points], before=row.pb_policy_id.capture_before,
            after=(rules.values or {}).get('capture_after_hours') or row.pb_policy_id.capture_after,
            saved=[str(local(v, zone)) for v in (actual.check_in, actual.check_out) if v],
            source=source, version=f'{hashlib.sha256(str((source, points)).encode()).hexdigest()}-{latest.id or 0}-{request.lock_revision or 0}', guard=status, state=row.state,
            normal=row.pb_normal_hours, overtime=row.pb_overtime_hours, proposal=proposal,
            stale=bool(proposal and (proposal.get('source') != source or
                proposal.get('raw') != self._raw_window(row.date, shifts, proposal['shift'],
                    [str(p) for p in points], row.pb_policy_id.capture_before,
                    (rules.values or {}).get('capture_after_hours') or row.pb_policy_id.capture_after))),
            notice=row.pb_calculation_status or jobs.note or '',
            log=[dict(action=h.action, reason=h.reason, user=h.create_uid.name,
                      at=local(h.create_date, zone).strftime('%d %b %Y · %H:%M'),
                      times=' → '.join(h.proposal[k] for k in ('first', 'last')) if h.proposal else '') for h in history],
            pending=latest.action in ('ask', 'suggest') or submitted,
            submitted=submitted, own=latest.create_uid.id == self.env.uid,
            mine=bool(submitted and assigned and latest.create_uid.id != self.env.uid),
            request=request.id if assigned else False,
            waiting_for=', '.join(correction._chain_active_step().seat_ids.filtered(
                lambda seat: seat.status == 'open').acting_user_id.mapped('name')) if submitted else '')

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

    def _event(self, row, action, reason, proposal=None, correction=None):
        if not isinstance(reason, str) or not 0 < len(reason.strip()) <= 500:
            raise UserError(_('Add a short reason before continuing.'))
        return self.sudo().create(dict(roster_id=row.id, company_id=row.company_id.id,
            employee_id=row.employee_id.id, day=row.date, action=action, reason=reason.strip(),
            proposal=proposal, correction_id=correction.id if correction else False))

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
        if op != 'detail':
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
            return facts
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
            zone = pytz.timezone(link.roster_id.pb_policy_id.tz)
            chips = detail['chips'][:2]
            for label, value in [(_('Clock-in'), self.new_check_in), (_('Clock-out'), self.new_check_out)]:
                if value:
                    stamp = pytz.utc.localize(value).astimezone(zone).strftime('%d %b %Y · %H:%M:%S UTC%z')
                    chips.append(dict(label=label, value=stamp))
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
