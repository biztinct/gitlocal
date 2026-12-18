"""Team checks are evidence only. No timesheet packet, payroll or OT writes."""
from collections import defaultdict, Counter
from datetime import timedelta, datetime, time
import hashlib
import json
import logging

import pytz

from odoo import fields, models, _
from odoo.exceptions import AccessError, UserError

from .review import local

_logger = logging.getLogger(__name__)


class Confirmation(models.Model):
    _name = 'pb.team.day.confirmation'
    _description = 'Preliminary team attendance check'
    _order = 'id desc'

    # Private record of the current confirmation per day. create_uid is the
    # authenticated reviewer. Not a history: Undo / Reopen (unconfirm_days)
    # deletes the row, and only a server log line records that it happened.
    roster_id = fields.Many2one('hr.shift.planning', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', required=True, index=True)
    employee_id = fields.Many2one('hr.employee', required=True, index=True)
    signature = fields.Char(required=True)
    _unique = models.Constraint('UNIQUE(roster_id, signature)', 'This day has already been confirmed.')


def minutes(value):
    return round((value or 0) * 60)


def clock(hour):
    m = minutes(hour) % 1440
    return f'{m//60:02d}:{m%60:02d}'


def proposal(taps, row, rules):
    """Only offer observed pairs with one clear shift. Never make up a missing swipe."""
    if len(taps) < 2 or taps[0].date() != row.date:
        return
    options = []
    templates = row.pb_policy_id.shift_ids.template_id
    if rules.get('shift_choice') == 'auto':
        templates = templates.filtered(lambda t: t.id in rules.get('match_templates', []))
    else:
        templates = row.shift_template_id
    for template in templates:
        start = taps[0].replace(hour=0, minute=0, second=0) + timedelta(hours=template.start_hour)
        end = start + timedelta(hours=(template.end_hour-template.start_hour) % 24)
        if (abs(taps[0]-start) > timedelta(minutes=rules.get('match_minutes', 120))
                or taps[0] < start - timedelta(hours=row.pb_policy_id.capture_before)):
            continue
        near = [p for p in taps[1:] if abs(p-end) <= timedelta(hours=1) and p-taps[0] >= timedelta(hours=1)]
        if near and near[-1]-near[0] <= timedelta(minutes=rules.get('exit_repeat_minutes', 0)):
            options.append(dict(shift=template.id, label=clock(template.start_hour)+' – '+clock(template.end_hour), first=str(taps[0]), last=str(near[-1])))
    if len(options) == 1:
        return options[0]


class TeamTimesheets(models.Model):
    _inherit = 'pb.team.day.review'

    def _team_sheet(self, team, rows):
        if not rows:
            return []
        company = self.env.company
        days = set(rows.mapped('date'))
        people = rows.employee_id.ids
        pairs = {(r.employee_id.id, r.date) for r in rows}
        frozen = self.env['pb.timesheet.freeze'].sudo().frozen_map(pairs)
        closed = set(self.env['pb.wf.lock'].sudo()._locked_dates(company, list(days))) if 'pb.wf.lock' in self.env else set()
        pending = {(c.employee_id.id, c.date) for c in self.env['hr.attendance.correction'].sudo().search([
            ('employee_id', 'in', people), ('date', 'in', list(days)), ('state', 'in', ['draft', 'submitted'])])}
        approved = defaultdict(float)
        requests = defaultdict(list)
        for ot in self.env['hr.overtime.request'].sudo().search([
                ('company_id', '=', company.id), ('pb_policy_roster_id', 'in', rows.ids)], order='id'):
            requests[ot.pb_policy_roster_id.id].append((ot.id, ot.state, ot.write_date, ot.approved_hours, ot.bonus_hours))
            if ot.state == 'approved':
                approved[ot.pb_policy_roster_id.id] += ot.approved_hours
        checked = {(c.roster_id.id, c.signature): c for c in self.env['pb.team.day.confirmation'].sudo().search([
            ('company_id', '=', company.id), ('roster_id', 'in', rows.ids)])}
        # Evidence once for the whole range; flags bounded to these rows only
        # (never the whole review history).
        points = rows._pb_day_punches()
        excused = rows._pb_excused_dates(points)
        issues = {r['id']: r for r in self._flags(team, rows, excused)}
        versions = self.env['pb.work.rules'].sudo().search([
            ('company_id', '=', company.id), ('state', '=', 'active')], order='date_from desc,id desc')
        rules = {day: versions.filtered(lambda x: x.date_from <= day)[:1] for day in days}
        queued = {q.roster_id.id for q in self.env['pb.work.recalculation'].sudo().search([
            ('company_id', '=', company.id), ('roster_id', 'in', rows.ids), ('state', '=', 'queued')])
            if rules[q.roster_id.date] == q.rule_id}
        prior_times = defaultdict(list)
        earlier = self.env['hr.shift.planning'].sudo().search([
            ('employee_id', 'in', list({r.employee_id.id for r in rows if r.id in issues})),
            ('company_id', '=', company.id), ('date', '>=', min(days)-timedelta(days=30)),
            ('date', '<=', max(days)), ('state', 'in', ['published','completed']),
            ('pb_calculation_status', '=', 'In timesheets; attendance and overtime approval required'),
            ('pb_corrected_in', '=', False), ('pb_attendance_id', '!=', False)])
        for old in earlier:
            a = old.pb_attendance_id
            if a.check_in and a.check_out:
                prior_times[old.employee_id.id,old.shift_template_id.id].append((old.date, a.check_in, a.check_out))
        output = []
        for r in rows:
            emp, day, template = r.employee_id, r.date, r.shift_template_id
            key = emp.id, day
            policy, att = r.pb_policy_id, r.pb_attendance_id
            tz = pytz.timezone(policy.tz)
            first = local(att.check_in, tz) if att.check_in else None
            last = local(att.check_out, tz) if att.check_out else None
            night = template.end_hour < template.start_hour
            taps = sorted(points.get((emp.id, policy.tz, day), ()))
            tomorrow = sorted(points.get((emp.id, policy.tz, day+timedelta(days=1)), ()))
            end = last or datetime.combine(day+timedelta(days=1), time(9,30))
            if not last and taps and taps[0].hour < 12 and not night:
                end = datetime.combine(day+timedelta(days=1), time(5))
            taps += [p for p in tomorrow if p <= end]
            try:
                proof = json.loads(r.pb_calculation_json or '{}')
            except (ValueError, TypeError):
                proof = {}
            if not isinstance(proof, dict):
                proof = {}
            flag = issues.get(r.id, {})
            kind = flag.get('k', 'shift')
            clear = r.pb_calculation_status == 'In timesheets; attendance and overtime approval required'
            current = bool(clear and first and last and att.employee_id == emp and
                           (not rules[day] or proof.get('work_rules_id') == rules[day].id))
            if r.id in excused or (not att and r.pb_calculation_status == 'Paid holiday without punches' and not flag):
                continue
            # live: waiting only because today's shift is not counted yet (not
            # an approval or a recalculation). The screen says "At work" for it.
            live = False
            if r.state == 'completed' or key in frozen or day in closed or policy.state != 'active':
                state, kind = 'check', 'locked'
            elif key in pending or flag.get('status') == 1 or r.id in queued:
                state = 'wait'
            elif r.state == 'draft':
                state, kind = 'check', 'draft'
            elif flag.get('status') == 0:
                state = 'check'
            elif not current:
                state = 'wait' if not flag else 'check'
                live = state == 'wait' and day == datetime.now(tz).date()
            else:
                state = 'ready'
            # Hash the evidence again on submission. A new swipe, shift,
            # calculation or OT decision invalidates a previous confirmation.
            facts = [company.id, emp.id, day, r.id, r.pb_day_kind, template.id, r.start_datetime,
                     r.end_datetime, policy.id, rules[day].id, first, last, att.id, att.write_date,
                     proof, r.pb_normal_hours, r.pb_overtime_hours, requests[r.id], taps]
            if flag.get('lv'):
                # Only when a leave request exists, so older confirmations keep
                # their signature.
                facts.append(flag['lv'])
            signature = hashlib.sha256(json.dumps(facts, default=str, sort_keys=True).encode()).hexdigest()
            prior = checked.get((r.id, signature))
            if state == 'ready' and prior:
                state = 'yes'
            suggested = None
            if state == 'check' and not taps and kind in ('missing','shift'):
                kind = 'absent'
            if state == 'check' and kind in ('shift', 'missing') and (not att or
                    (r.pb_calculation_status or '').startswith('Different shift')) and taps:
                suggested = proposal(taps, r, rules[day].values or {})
                if suggested:
                    first, last = (fields.Datetime.to_datetime(suggested[k]) for k in ('first', 'last'))
                    kind = 'night' if last.date() > day else 'shift'
                elif len(taps) == 1:
                    kind = 'missing'
                    tap = taps[0]
                    opening = datetime.combine(day, time.min)+timedelta(hours=template.start_hour)
                    closing = opening+timedelta(hours=(template.end_hour-template.start_hour)%24)
                    if abs(tap-opening) <= timedelta(hours=1) or abs(tap-closing) <= timedelta(hours=1):
                        entry = abs(tap-opening) <= timedelta(hours=1)
                        first, last = (tap, None) if entry else (None, tap)
                        target = closing if entry else opening
                        history = Counter(local(v[2 if entry else 1], tz).strftime('%H:%M')
                            for v in prior_times[emp.id, template.id] if 0 < (day-v[0]).days <= 30)
                        common = history.most_common(1)
                        if common and common[0][1] >= 3 and common[0][1]*2 > sum(history.values()):
                            h, m = map(int,common[0][0].split(':'))
                            guess = target.replace(hour=h,minute=m,second=0)
                            if abs(guess-target) <= timedelta(minutes=30):
                                a, b = (tap, guess) if entry else (guess, tap)
                                suggested = dict(shift=template.id, first=str(a), last=str(b),
                                                 examples=common[0][1], total=sum(history.values()))
                else:
                    kind = 'unclear'
            output.append(dict(id=r.id, person=emp.id, version=signature, name=emp.name,
                code=emp.barcode or emp.pb_clock_code or '', dep=emp.department_id.name or '—',
                date=str(day), state=state, k=kind, night=night, suggest=suggested,
                shift=clock(template.start_hour)+' – '+clock(template.end_hour),
                taps=[p.strftime('%H:%M:%S') + (' +1' if p.date() > day else '') for p in taps],
                first=first.strftime('%H:%M') if first else '', last=last.strftime('%H:%M') if last else '',
                next=bool(last and last.date() > day), normal=minutes(r.pb_normal_hours) if current else None,
                ot=minutes(r.pb_overtime_hours) if current else None, approved=minutes(approved[r.id]),
                breaks=minutes(proof.get('break_hours')) if current else None,
                late=int(proof.get('late_minutes') or 0) if current else None,
                ded=minutes(proof.get('penalty_hours')) if current else None,
                pol=policy.id, cat=proof.get('category') or r.pb_category or emp.pb_attendance_category or '',
                by=prior.create_uid.name if state == 'yes' else '',
                # A team manager may only reopen their own confirmations.
                mine=bool(state == 'yes' and prior.create_uid == self.env.user),
                live=live and state == 'wait', leave=flag.get('lv', '')))
        return output

    def _rule_book(self, policy_ids):
        """Plain rules for the policies on screen: lateness steps per group
        (only confirmed ones; the calculator refuses unconfirmed steps) and
        each shift's unpaid breaks and normal window."""
        book = {}
        for policy in self.env['pb.attendance.policy'].sudo().browse(sorted(policy_ids)).exists():
            bands = {'worker': [], 'manager': []}
            for band in policy.band_ids.filtered('confirmed').sorted(lambda b: (b.category, b.minimum)):
                bands.setdefault(band.category, []).append(self._band(band))
            shifts = [dict(name=rule.template_id.name or '', start=rule.template_id.start_hour,
                           end=rule.template_id.end_hour, break_start=rule.break_start_offset,
                           break_hours=rule.break_hours, second_break_start=rule.second_break_start_offset,
                           second_break_hours=rule.second_break_hours, normal_hours=rule.normal_hours,
                           normal_end=rule.normal_end_offset)
                      for rule in policy.shift_ids.sorted(lambda r: (r.template_id.start_hour, r.id))]
            book[str(policy.id)] = dict(name=policy.name, bands=bands, shifts=shifts)
        return book

    def _handle(self, data):
        if data['op'] not in ('timesheets', 'confirm_days', 'unconfirm_days'):
            return super()._handle(data)
        admin, team = self._scope()
        Shift = self.env['hr.shift.planning'].sudo()
        domain = self._domain(team)
        if data['op'] == 'timesheets':
            start, end = (fields.Date.to_date(data[k]) for k in ('from', 'to'))
            if not start or not end or not 0 <= (end-start).days < 62:
                raise UserError('Choose a period of up to 62 days.')
            rows = Shift.search(domain + [('date', '>=', start), ('date', '<=', end)],
                                order='employee_id,date,id')
            output = self._team_sheet(team, rows)
            return {'rows': output, 'rules': self._rule_book({r['pol'] for r in output if r['pol']})}
        items = data['items']
        undo = data['op'] == 'unconfirm_days'
        if not isinstance(items, list) or not 1 <= len(items) <= 25000 or any(
                not isinstance(i, dict) or type(i.get('id')) is not int
                or (not undo and not isinstance(i.get('version'), str))
                for i in items):
            raise AccessError('Select ready days and try again.')
        versions = {i['id']: i.get('version') for i in items}
        rows = Shift.search(domain + [('id', 'in', list(versions))], order='id')
        if len(rows) != len(items) or (max(rows.mapped('date'))-min(rows.mapped('date'))).days >= 62:
            raise AccessError('Refresh your team and select the days again.')
        self.env.cr.execute('SELECT id FROM hr_shift_planning WHERE id IN %s ORDER BY id FOR UPDATE', [tuple(rows.ids)])
        days = self._team_sheet(team, rows)
        if undo:
            return self._unconfirm(admin, rows, days)
        if len(days) != len(items) or any(d['state'] != 'ready' or d['version'] != versions[d['id']] for d in days):
            raise UserError('A day changed or needs review. Refresh the list and check again.')
        self.env['pb.team.day.confirmation'].sudo().create([
            dict(roster_id=r.id, company_id=self.env.company.id, employee_id=r.employee_id.id,
                 signature=versions[r.id]) for r in rows])
        return {'count': len(rows)}

    def _unconfirm(self, admin, rows, days):
        """Undo a team check: the day goes back to Ready. Only the current
        confirmation (same evidence) is removed. An attendance manager may undo
        any day in scope; a team manager only a day they confirmed."""
        if any(d['k'] == 'locked' for d in days):
            raise UserError('This day is closed or locked, so it cannot be reopened here.')
        if len(days) != len(rows) or any(d['state'] != 'yes' for d in days):
            raise UserError('A day changed or is not confirmed any more. Refresh the list and check again.')
        current = {d['id']: d['version'] for d in days}
        checks = self.env['pb.team.day.confirmation'].sudo().search([
            ('company_id', '=', self.env.company.id), ('roster_id', 'in', rows.ids)]).filtered(
            lambda c: c.signature == current[c.roster_id.id])
        if not admin and any(c.create_uid != self.env.user for c in checks):
            raise UserError('Only the person who confirmed a day, or an attendance manager, can reopen it.')
        _logger.info('Team attendance check undone by user %s for roster rows %s', self.env.uid, checks.roster_id.ids)
        checks.unlink()
        return {'count': len(rows)}
