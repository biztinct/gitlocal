"""Any-day roster review. All entry points go through the portal's team gate."""

import hashlib
import json
from collections import defaultdict
from datetime import datetime, time, timedelta

import pytz
from odoo import _, fields, models
from odoo.addons.pb_attendance_policy.models.policy import _CALC_TOKEN
from odoo.exceptions import AccessError, UserError

from .review import utc

DAY = timedelta(days=1)
OPERATIONS = ('assign', 'remove', 'pause', 'resume', 'times', 'leave', 'reopen', 'other', 'custom')
DIRECT = ('assign', 'remove', 'pause', 'resume', 'times')


class DayChange(models.Model):
    """Private change log. No generic read/write ACL. Keep requests after removal."""

    _name = 'pb.team.day.change'
    _description = 'Team attendance change'
    _order = 'id desc'

    employee_id = fields.Many2one('hr.employee', required=True, index=True, ondelete='restrict')
    company_id = fields.Many2one('res.company', required=True, index=True)
    first = fields.Date(required=True, index=True)
    last = fields.Date(required=True)
    kind = fields.Selection([(k, k.title()) for k in OPERATIONS], required=True)
    reason = fields.Text(required=True)
    details = fields.Json(required=True)
    state = fields.Selection(
        [(k, k.title()) for k in ('waiting', 'applied', 'sent', 'returned', 'resolved')],
        default='waiting',
        required=True,
        index=True,
    )
    reply = fields.Text()
    decided_by = fields.Many2one('res.users')
    result = fields.Json()


class PatternEngine(models.AbstractModel):
    _inherit = 'pb.shift.pattern.engine'

    def _pb_wanted(self, pattern, first, last, today, only=None):
        wanted, off, past = super()._pb_wanted(pattern, first, last, today, only)
        # Only explicit removals and pauses suppress new drafts. A later
        # resume restores normal generation without resurrecting removed days.
        if wanted:
            changes = (
                self.env['pb.team.day.change']
                .sudo()
                .search(
                    [
                        ('company_id', '=', pattern.company_id.id),
                        ('state', '=', 'applied'),
                        ('employee_id', 'in', list({k[0] for k in wanted})),
                        ('first', '<=', last),
                        ('kind', 'in', ['pause', 'resume', 'remove']),
                    ],
                    order='write_date,id',
                )
            )
            by_person = defaultdict(list)
            for change in changes:
                by_person[change.employee_id.id].append(change)
            for key, (emp, _slot, day) in list(wanted.items()):
                paused = removed = False
                for change in by_person[emp.id]:
                    if change.first <= day:
                        if change.kind == 'remove':
                            removed |= day.isoformat() in change.result['changed']
                        else:
                            paused = change.kind == 'pause'
                if paused or removed:
                    del wanted[key]
                    off += 1
        return wanted, off, past


class Review(models.Model):
    _inherit = 'pb.team.day.review'

    def _day_people(self, team, person=None):
        domain = [('company_id', '=', self.env.company.id), ('user_id', '!=', self.env.uid)]
        if team:
            domain.append(('id', 'in', team))
        if person is not None:
            domain.append(('id', '=', int(person)))
        return self.env['hr.employee'].sudo().search(domain, order='name,id')

    @staticmethod
    def _card(e):
        return {
            'person': e.id,
            'name': e.name,
            'code': e.barcode or e.pb_clock_code or '',
            'dep': e.department_id.name or '—',
        }

    def _gaps(self, people, first, last, lines):
        # Matched, unused punches only. Do not label an overnight exit
        # as a missing shift when the preceding shift still covers it.
        Shift = self.env['hr.shift.planning'].sudo()
        seen = {(r[1], r[2]) for r in lines}
        base = [('company_id', '=', self.env.company.id), ('employee_id', 'in', people.ids)]
        taps = (
            self.env['pb.clock.punch']
            .sudo()
            .search(
                base
                + [
                    ('state', '=', 'matched'),
                    ('attendance_id', '=', False),
                    ('punch_local', '>=', fields.Datetime.to_datetime(first)),
                    ('punch_local', '<', fields.Datetime.to_datetime(last + DAY)),
                ],
                order='punch_local,id',
            )
        )
        missing = defaultdict(list)
        for tap in taps:
            pair = tap.employee_id.id, tap.punch_local.date()
            if pair not in seen:
                missing[pair].append(tap)
        if not missing:
            return []
        prior = defaultdict(list)
        # Only the people with a loose record, and only what is read below: a
        # month holds thousands of shifts with a long calculation each.
        for r in Shift.search_fetch(
            base
            + [
                ('employee_id', 'in', list({person for person, _day in missing})),
                ('date', '>=', first - DAY),
                ('date', '<', last),
                ('state', 'in', ['published', 'completed']),
            ],
            ['employee_id', 'date', 'end_datetime'],
        ):
            prior[r.employee_id.id, r.date + DAY].append(r.end_datetime)
        gaps = []
        for (person, d), points in missing.items():
            if all(any(p.punch_utc <= end for end in prior[person, d]) for p in points):
                continue
            gaps.append(
                dict(
                    self._card(points[0].employee_id),
                    id=-points[0].id,
                    date=str(d),
                    k='unassigned',
                    status=0,
                    state='check',
                    pol=False,
                    normal=None,
                    taps=[p.punch_local.strftime('%H:%M:%S') for p in points],
                )
            )
        return gaps

    def _handle(self, data):
        op = data.get('op')
        if op not in ('day_view', 'day_preview', 'day_send', 'day_decide', 'day_index'):
            return super()._handle(data)
        admin, team = self._scope()
        Change = self.env['pb.team.day.change'].sudo()
        if op == 'day_index':
            people = self._day_people(team)
            pending = Change.search(
                [
                    ('employee_id', 'in', people.ids),
                    ('company_id', '=', self.env.company.id),
                    ('state', '=', 'waiting'),
                ],
                order='first,id',
            )
            return {
                'people': [self._card(p) for p in people],
                'waiting': [
                    {'person': c.employee_id.id, 'date': str(c.first), 'kind': c.kind, 'id': c.id}
                    for c in pending
                ],
            }
        emp = self._day_people(team, int(data['person']))
        if not emp:
            raise AccessError(_('Choose someone on your team.'))
        first = fields.Date.to_date(data['date'])
        if not first or first.year < 1900 or first.year > 2199:
            raise UserError(_('Check the date.'))
        if op == 'day_view':
            return self._day_view(emp, first, admin)
        self.env.cr.execute('SELECT id FROM hr_employee WHERE id=%s FOR UPDATE', [emp.id])
        if op == 'day_decide':
            if not admin:
                raise AccessError(_('An attendance manager must check this request.'))
            request = Change.search(
                [
                    ('company_id', '=', emp.company_id.id),
                    ('employee_id', '=', emp.id),
                    ('id', '=', int(data['request'])),
                    ('state', '=', 'waiting'),
                ]
            )
            if not request or not request.first <= first <= request.last:
                raise UserError(_('This request has changed. Open the day again.'))
            if data.get('decision') in ('returned', 'resolved'):
                request.write(
                    {'state': data['decision'], 'reply': self._note(data), 'decided_by': self.env.uid}
                )
                return {'ok': True}
            if data.get('decision') != 'apply' or request.kind not in DIRECT:
                raise UserError(_('Follow the approval process first.'))
            spec = self._spec(request.details, request.first)
        else:
            request = False
            spec = self._spec(data, first)
        plan = self._day_plan(emp, spec, apply=False)
        if op == 'day_preview':
            return plan
        if plan['signature'] != spec.get('signature'):
            raise UserError(_('The day changed. Check the latest times and preview again.'))
        if not request:
            request = Change.create(
                {
                    'employee_id': emp.id,
                    'company_id': emp.company_id.id,
                    'first': first,
                    'last': spec['end'],
                    'kind': spec['kind'],
                    'reason': self._note(data),
                    'details': spec,
                }
            )
        if not admin or request.kind not in DIRECT:
            return {'state': 'waiting'}
        if not plan['changed'] and request.kind != 'pause':
            raise UserError(_('No days can change. Check the reason shown in the preview.'))
        result = self._day_plan(emp, spec, apply=True, reason=request.reason)
        if result['signature'] != plan['signature']:
            raise UserError(_('The roster changed. Open the day again.'))
        state = 'sent' if request.kind == 'times' else 'applied'
        request.write({'state': state, 'decided_by': self.env.uid, 'result': result})
        return dict(state=state, **result)

    @staticmethod
    def _note(data):
        reason = data.get('reason')
        if not isinstance(reason, str) or not 0 < len(reason.strip()) <= 500:
            raise UserError(_('Enter a reason in 500 characters or fewer.'))
        return reason.strip()

    def _spec(self, data, first):
        kind = data['kind']
        end = fields.Date.to_date(data['end']) if kind in ('remove', 'assign', 'pause') else first
        if kind not in OPERATIONS or not end or not 0 <= (end - first).days <= 92:
            raise UserError(_('Choose up to 93 days.'))
        spec = {'kind': kind, 'date': str(first), 'end': str(end), 'signature': data.get('signature', '')}
        if kind in ('pause', 'resume') and first < fields.Date.context_today(self):
            raise UserError(_('Choose today or a future day to change automatic shifts.'))
        if kind == 'assign':
            spec['shift'] = int(data['shift'])
        if kind in ('times', 'custom'):
            for k in ('start', 'finish'):
                spec[k] = datetime.strptime(data[k], '%H:%M').strftime('%H:%M')
            spec['next'] = bool(data.get('next'))
            if (spec['start'] >= spec['finish']) != spec['next'] or spec['start'] == spec['finish']:
                raise UserError(_('Check the finish time and next day option.'))
        if kind == 'leave':
            part = data['part']
            if part not in ('cancel', 'morning', 'afternoon', 'full'):
                raise UserError(_('Choose which part of the day is leave.'))
            spec['part'] = part
        return spec

    def _context_days(self, emp, first, last):
        company = emp.company_id
        base = [('company_id', '=', company.id), ('employee_id', '=', emp.id)]
        shifts = self.env['hr.shift.planning'].sudo()
        rows = shifts.search(
            base + [('date', '>=', first - DAY), ('date', '<=', last + DAY), ('state', '!=', 'cancelled')],
            order='date,id',
        )
        days = [first + DAY * i for i in range((last - first).days + 1)]
        policy = emp.pb_attendance_policy_id
        zone = policy.tz or emp.tz or 'UTC'
        points = shifts._pb_day_punches({(company.id, zone): (set(days), {emp.id})})
        taps = {d: sorted(points[emp.id, zone, d]) for d in days}
        leaves = (
            self.env['hr.leave']
            .sudo()
            .search(
                [
                    ('employee_id', '=', emp.id),
                    ('state', 'not in', ['refuse', 'cancel']),
                    ('request_date_from', '<=', last),
                    ('request_date_to', '>=', first),
                ]
            )
        )
        kinds = shifts._pb_day_kinds([(emp.id, d) for d in days]) if hasattr(shifts, '_pb_day_kinds') else {}
        guards = self.env['pb.clock.pairing'].sudo()._guards(emp, days)
        for ot in (
            self.env['hr.overtime.request']
            .sudo()
            .search(base + [('date', 'in', days), ('state', 'in', ['submitted', 'approved'])])
        ):
            guards[ot.date] = _('Overtime is waiting for approval or approved.')
        by_date = defaultdict(lambda: shifts)
        for row in rows:
            by_date[row.date] |= row
        context = {}
        for d in days:
            here = by_date[d]
            away = leaves.filtered(lambda l, d=d: l.request_date_from <= d <= l.request_date_to)
            kind = here[:1].pb_day_kind or kinds.get((emp.id, d))
            context[d] = (here, away, kind, taps[d], guards.get(d, ''))
        return policy, zone, rows, context

    def _day_view(self, emp, day, admin):
        first = day.replace(day=1)
        last = (first + DAY * 32).replace(day=1) - DAY
        policy, zone, _rows, context = self._context_days(emp, first, last)
        history = (
            self.env['pb.team.day.change']
            .sudo()
            .search(
                [
                    ('employee_id', '=', emp.id),
                    ('company_id', '=', emp.company_id.id),
                    ('first', '<=', day),
                    '|',
                    ('last', '>=', day),
                    ('kind', 'in', ['pause', 'resume']),
                ],
                order='write_date desc,id desc',
            )
        )
        result = []
        for d, (here, away, kind, taps, guard) in context.items():
            result.append(
                {
                    'date': str(d),
                    'shifts': [
                        {
                            'id': r.id,
                            'name': r.shift_template_id.name,
                            'state': r.state,
                            'normal': r.pb_normal_hours if r.pb_attendance_id else None,
                        }
                        for r in here
                    ],
                    'leave': [l.state for l in away],
                    'kind': kind,
                    'taps': [p.strftime('%H:%M:%S') for p in taps],
                    'guard': guard,
                }
            )
        choices = [
            {'id': t.id, 'name': t.name}
            for t in policy.shift_ids.template_id
            if t.active and t.company_id == emp.company_id
        ]
        return {
            'admin': admin,
            'person': self._card(emp),
            'date': str(day),
            'days': result,
            'zone': zone,
            'choices': choices,
            'history': [
                {
                    'id': r.id,
                    'kind': r.kind,
                    'first': str(r.first),
                    'last': str(r.last),
                    'state': r.state,
                    'reason': r.reason,
                    'by': r.create_uid.name,
                    'reply': r.reply or '',
                    'decision': r.decided_by.name,
                    'details': r.details,
                    'result': r.result,
                }
                for r in history
            ],
        }

    def _day_plan(self, emp, spec, apply=False, reason=''):
        first, last = (fields.Date.to_date(spec[k]) for k in ('date', 'end'))
        policy, zone, rows, context = self._context_days(emp, first, last)
        kind = spec['kind']
        template = policy.shift_ids.template_id.filtered(
            lambda t: t.id == spec.get('shift') and t.active and t.company_id == emp.company_id
        )
        if kind == 'assign' and not template:
            raise UserError(_('Choose a shift from this person’s attendance rules.'))
        if rows:
            self.env.cr.execute(
                'SELECT id FROM hr_shift_planning WHERE id IN %s ORDER BY id FOR UPDATE', [tuple(rows.ids)]
            )
        previous = (
            self.env['pb.team.day.change']
            .sudo()
            .search(
                [
                    ('employee_id', '=', emp.id),
                    ('company_id', '=', emp.company_id.id),
                    ('state', 'in', ['applied', 'sent']),
                    ('first', '<=', last),
                    '|',
                    ('last', '>=', first),
                    ('kind', 'in', ['pause', 'resume']),
                ]
            )
        )
        fingerprint = [
            previous.ids,
            emp.id,
            emp.date_of_joining,
            policy.id,
            policy.write_date,
            zone,
            template.write_date if template else False,
            [(r.id, r.write_date, r.state, r.pb_attendance_id.id, r.shift_template_id.id) for r in rows],
            {k: v for k, v in spec.items() if k != 'signature'},
        ]
        changed, skipped, checks, before = [], [], [], {}
        for d, (here, away, day_kind, taps, guard) in context.items():
            fingerprint.append((str(d), day_kind, guard, taps, [(l.id, l.state, l.write_date) for l in away]))
            automatic = bool(
                len(here) == 1 and here.pb_pattern_id and here.pb_pattern_sig == here._pb_pattern_signature()
            )
            skip = guard
            if kind not in DIRECT or kind == 'resume':
                skip = ''
            elif emp.date_of_joining and d < emp.date_of_joining:
                skip = _('Before joining')
            elif len(here) > 1 or here.state == 'completed':
                skip = _('Completed or more than one shift')
            elif away and (
                kind != 'times'
                or any(l.state != 'validate' or here._pb_whole_day_leave(l) for l in away if here)
            ):
                skip = _('Check leave first')
            elif kind in ('pause', 'remove'):
                if not here or ((kind == 'pause' or first != last) and not automatic):
                    skip = _('No automatic shift') if here or kind == 'pause' else _('No shift')
                elif (
                    here.pb_attendance_id
                    or here.actual_check_in
                    or here.actual_check_out
                    or taps
                    or here.pb_corrected_in
                ):
                    skip = _('Clock records or hours exist')
                elif (
                    self.env['hr.overtime.request']
                    .sudo()
                    .search_count(
                        [('employee_id', '=', emp.id), ('date', '=', d), ('state', '!=', 'refused')]
                    )
                ):
                    skip = _('Check overtime first')
            elif not policy or policy.state != 'active' or (here and here.pb_policy_id != policy):
                skip = _('Check the attendance rules')
            elif kind == 'times' and (not here or here.state != 'published'):
                skip = _('Assign and publish a shift first')
            elif kind == 'assign' and first != last and (day_kind != 'weekday' or (here and not automatic)):
                skip = _('Rest day, holiday or manually assigned shift')
            elif (
                kind == 'assign' and here and here.state == 'published' and here.shift_template_id == template
            ):
                skip = _('Already assigned')
            if not skip and kind in ('assign', 'times', 'remove', 'pause') and here:
                latest = self._steps(here)[:1]
                if latest.action in ('suggest', 'ask') or (
                    latest.action == 'submit' and latest.correction_id.state == 'submitted'
                ):
                    skip = _('Check the pending request first')
            if not skip and kind == 'assign':
                if not day_kind:
                    skip = _('Set up the working calendar first')
                tz = pytz.timezone(zone)
                try:
                    start, finish = [
                        utc(tz.localize(datetime.combine(d, time.min) + timedelta(hours=h), is_dst=None))
                        for h in (
                            template.start_hour,
                            template.end_hour + (24 if template.end_hour <= template.start_hour else 0),
                        )
                    ]
                except (pytz.AmbiguousTimeError, pytz.NonExistentTimeError):
                    raise UserError(_('A clock change affects this shift.')) from None
                if any(r.date != d and r.start_datetime < finish and r.end_datetime > start for r in rows):
                    skip = _('Overlaps another shift')
                if here and here.pb_corrected_in:
                    skip = _('Check the existing correction')
            if skip:
                skipped.append([str(d), skip])
                continue
            if kind == 'times':
                facts = self._facts(here)
                pair = {
                    'shift': here.shift_template_id.id,
                    'first': f'{d} {spec["start"]}:00',
                    'last': f'{d + DAY if spec["next"] else d} {spec["finish"]}:00',
                }
                plan, vals = self._plan(here, facts, pair)
                if 'pb_corrected_in' not in vals:
                    raise UserError(_('These times already match the punches.'))
            changed.append(str(d))
            before[str(d)] = [r.shift_template_id.name for r in here]
            if not apply:
                continue
            if kind in ('remove', 'pause'):
                here._assert_unfrozen()
                here.action_cancel()
            elif kind == 'assign':
                vals = {'shift_template_id': template.id, 'start_datetime': start, 'end_datetime': finish}
                if here:
                    here._assert_unfrozen()
                    here.write(dict(vals, pb_pattern_id=False, pb_pattern_sig=False))
                    if here.state == 'published':
                        here._ess_mint_tokens()
                else:
                    here = rows.create(dict(vals, date=d, employee_id=emp.id, company_id=emp.company_id.id))
                here.with_context(_attendance_calc=_CALC_TOKEN).write(
                    {'pb_work_shift_confirmed': True, 'pb_work_auto_matched': False}
                )
                if here.state == 'draft':
                    here.action_publish()
                if finish <= fields.Datetime.now():
                    if not here._process_calculation():
                        if here.pb_attendance_id:
                            raise UserError(
                                _('Existing hours could not be updated. Check this shift separately.')
                            )
                        checks.append(str(d))
                    else:
                        job = self._queue(here)
                        if job and job.state in ('review', 'queued'):
                            job.write({'state': 'queued', 'note': False})
                elif here.pb_attendance_id:
                    raise UserError(_('This day already has hours. Wait for the shift to finish.'))
            elif kind == 'times':
                self._submit(here, plan, vals, reason)
        return {
            'signature': hashlib.sha256(
                json.dumps(fingerprint, default=str, sort_keys=True).encode()
            ).hexdigest(),
            'changed': changed,
            'skipped': skipped,
            'checks': checks,
            'before': before,
        }
