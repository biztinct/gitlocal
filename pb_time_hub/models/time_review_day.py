"""TIMESHEETS stage 3 — the day sheet behind a click on a Timeline day.

`pb.time.review.get_day(..., sheet=True)` answers with one compact row per
person rostered or clocked that day (or, with `employee_id`, one row per day
of the period for that person: the one-person view). Everything is read in a
fixed number of batched queries; nothing is written.

The plain `get_day(...)` (no `sheet`) is unchanged for its existing callers.

The zone of every time on a row is `hr.attendance._pb_local_tz` — the zone
that decides which day a clock record counts under (stage 3, one zone rule).
"""
from collections import defaultdict
from datetime import datetime, time, timedelta

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError

from .attendance_export import MEASURES
from .time_review import source_kind
from .time_format import clock_label, crosses_year, day_label, local_dt, zone_label

#: the night window when no attendance policy names one (22:00 – 06:00)
NIGHT_START, NIGHT_END = 22.0, 6.0

#: leave states shown on the sheet (approved, and waiting for approval)
_LEAVE_STATES = ('validate', 'confirm', 'validate1')


class TimeReviewDay(models.AbstractModel):
    _inherit = 'pb.time.review'

    # ------------------------------------------------------------ scope
    def _pbf_base_domain(self):
        """The one-person view narrows the cohort to one id. It can only
        narrow: the company and active rules of the base domain still apply."""
        domain = super()._pbf_base_domain()
        ids = self.env.context.get('pb_review_employee_ids')
        if ids:
            domain = list(domain) + [('id', 'in', [int(i) for i in ids])]
        return domain

    # ------------------------------------------------------------ words
    def _source_words(self):
        """The word for each `source_kind` (one rule with the grid's mark)."""
        return {
            'clock': _('Time clock'), 'phone': _('Phone'), 'hand': _('By hand'),
            'file': _('From a file'), 'system': _('By the system'),
            'auto': _('Closed by the system'),
        }

    def _ot_words(self):
        return {
            'kinds': {'weekday': _('Weekday overtime'), 'weekend': _('Weekend overtime'),
                      'holiday': _('Public holiday overtime'), 'night': _('Night hours')},
            'states': {'draft': _('Not sent yet'), 'submitted': _('Waiting for approval'),
                       'approved': _('Approved')},
        }

    # ------------------------------------------------------------ RPC
    @api.model
    def get_day(self, start, end, day, filters=None, search='', sort=None, focus='all',
                sheet=False, employee_id=False):
        if not sheet:
            return super().get_day(start, end, day, filters, search, sort, focus)
        return self._day_sheet(start, end, day, filters, search, employee_id, focus)

    # ------------------------------------------------------------ sheet
    def _day_sheet(self, start, end, day, filters=None, search='', employee_id=False, focus='all'):
        self._gate()
        first, last = self._range(start, end)
        the_day = fields.Date.to_date(day)
        if not the_day or the_day < first or the_day > last:
            raise ValidationError(_('The day must be inside the selected period.'))
        with_year = crosses_year(first, last)
        if employee_id:
            review = self.with_context(pb_review_employee_ids=[int(employee_id)])
            data = review._data(first.isoformat(), last.isoformat(), None, '', None, 'all')
            days = [first + timedelta(days=i) for i in range((last - first).days + 1)]
        else:
            review = self
            if focus and focus != 'all':
                # fix round 1 (N6): the Timeline's "Needs review" / "With
                # entries" / "Over the limit" choice picks its people over the
                # whole period; the day lists the same people as the tile.
                period = self._data(first.isoformat(), last.isoformat(), filters, search, None, focus)
                review = self.with_context(pb_review_employee_ids=[r['id'] for r in period['rows']] or [0])
            data = review._data(the_day.isoformat(), the_day.isoformat(), filters, search, None, 'all')
            days = [the_day]
        rows = data['rows']
        employees = self.env['hr.employee'].sudo().browse([r['id'] for r in rows])
        pairs = []
        for r in rows:
            for d in days:
                cell = r['days'].get(d.isoformat())
                if cell is not None or employee_id:
                    pairs.append((r, d, cell))
        lo, hi = days[0], days[-1]
        ctx = self._sheet_context(employees, [p[0]['id'] for p in pairs], lo, hi,
                                  [c for _r, _d, c in pairs if c])
        out = [self._sheet_row(r, d, cell, ctx, with_year) for r, d, cell in pairs]
        if not employee_id:
            out.sort(key=lambda x: ((x['department'] or '').lower() or '￿', x['name'].lower(), x['id']))

        zones = {}
        for x in out:
            zones.setdefault(x['zone'], x['zone_label'])
        if not out:
            # an empty day still says which zone it would use
            # the company's work schedule zone, never the viewer's own
            try:
                tz = pytz.timezone(self.env.company.resource_calendar_id.tz or 'UTC')
            except Exception:   # noqa: BLE001
                tz = pytz.UTC
            zones = {tz.zone: zone_label(self.env, tz, the_day)}
        if len(zones) == 1:
            zone_line = _("Times follow each person's work zone: %s", next(iter(zones.values())))
        else:
            zone_line = _("Times follow each person's work zone. %s zones on this list: "
                          "each row shows its zone.", len(zones))
        reviewers = set()
        if 'pb.team.day.review' in self.env:
            try:
                manager, team = self.env['pb.team.day.review']._scope()
                reviewers = set(self.env['pb.team.day.review']._day_people(team).ids)
            except AccessError:
                pass
        for x in out:
            x['can_manage_day'] = x['id'] in reviewers
            x['show_zone'] = len(zones) > 1

        summary = {
            'people': len(out),
            'rostered': sum(1 for x in out if x['shift'] or x['kind'] in ('leave', 'absent', 'day_off')),
            'clocked': sum(1 for x in out if x['clock_in'] or x['clock_out']),
            'late': sum(1 for x in out if x['flags']['late']),
            'missing': sum(1 for x in out if x['flags']['missing']),
            'leave': sum(1 for x in out if x['flags']['leave']),
            'review': sum(1 for x in out if x['flags']['review']),
        }
        totals = {k: round(sum((x['hours'] or {}).get(k, 0) or 0 for x in out), 2) for k in MEASURES}
        # fix round 1, C4: in the "8 h 30 min" style a total is the sum of
        # the whole minutes each row shows, as on the Hours grid
        totals_minutes = {k: sum(int(round(((x['hours'] or {}).get(k, 0) or 0) * 60)) for x in out)
                          for k in MEASURES}
        prev_day = the_day - timedelta(days=1)
        next_day = the_day + timedelta(days=1)
        result = {
            'mode': 'person' if employee_id else 'day',
            'day': the_day.isoformat(),
            'title': day_label(self.env, the_day, with_year),
            'start': first.isoformat(), 'end': last.isoformat(),
            'period_label': '%s – %s' % (day_label(self.env, first, with_year),
                                         day_label(self.env, last, with_year)),
            'prev': prev_day.isoformat() if prev_day >= first else False,
            'next': next_day.isoformat() if next_day <= last else False,
            'prev_label': day_label(self.env, prev_day, with_year) if prev_day >= first else '',
            'next_label': day_label(self.env, next_day, with_year) if next_day <= last else '',
            'zone_line': zone_line,
            'zone_count': len(zones),
            'summary': summary,
            'totals': totals,
            'totals_minutes': totals_minutes,
            'rows': out,
        }
        if employee_id:
            emp = employees[:1]
            result['person'] = {
                'id': emp.id or int(employee_id),
                'name': emp.name or '',
                'department': emp.department_id.name or '' if emp else '',
            }
        return result

    def _sheet_context(self, employees, emp_ids, lo, hi, cells):
        """Every batched read the rows need: a fixed number of queries, never
        one per person."""
        Att = self.env['hr.attendance'].sudo()
        cache = {}
        zones = {e.id: Att._pb_local_tz(e, cache) for e in employees}
        emp_ids = list(dict.fromkeys(emp_ids))
        ctx = self._status_inputs(employees, emp_ids, lo, hi)

        att_ids = [p['id'] for c in cells for p in c.get('punches', [])]
        atts = Att.browse(att_ids)
        names = ['employee_id', 'check_in', 'check_out', 'pb_entry_source']
        names += [n for n in ('in_mode', 'out_mode') if n in Att._fields]
        atts.fetch(names)
        att_by_id = {a.id: a for a in atts}

        taps = defaultdict(list)
        if emp_ids and 'pb.clock.punch' in self.env:
            w_lo, w_hi = Att._pb_week_window_utc(employees, lo, hi)
            found = self.env['pb.clock.punch'].sudo().search_fetch([
                ('employee_id', 'in', emp_ids), ('company_id', 'in', self.env.companies.ids),
                ('attendance_id', '=', False), ('punch_utc', '>=', w_lo), ('punch_utc', '<=', w_hi),
                ('state', 'in', ['matched', 'paired', 'middle', 'held', 'new'])],
                ['employee_id', 'punch_utc', 'direction', 'state'], order='punch_utc')
            for t in found:
                tz = zones.get(t.employee_id.id) or Att._pb_local_tz(t.employee_id, cache)
                taps[t.employee_id.id, local_dt(tz, t.punch_utc).date()].append(t)

        ctx.update({'zones': zones, 'cache': cache, 'atts': att_by_id, 'taps': taps,
                    'employees': {e.id: e for e in employees},
                    'sources': self._source_words(), 'ot': self._ot_words()})
        return ctx

    def _status_inputs(self, employees, emp_ids, lo, hi, holidays=None):
        """What a day's status is decided from — shifts, leave, the Exceptions
        tab's own engine, day marks and paid holidays — read in a fixed number
        of batched queries for every person and day at once (fix round 1, A1:
        the Hours grid and the day sheet read the SAME inputs).

        ``holidays`` (fix round 2): the paid holidays the caller already read
        for these people and days (``_export_holidays``' answer), so they are
        read once — the engine gets them too."""
        emp_ids = list(dict.fromkeys(emp_ids))
        shifts = defaultdict(list)
        policy_night = {}
        if emp_ids:
            Shift = self.env['hr.shift.planning'].sudo()
            found = Shift.search([
                ('employee_id', 'in', emp_ids), ('date', '>=', lo), ('date', '<=', hi),
                ('company_id', 'in', self.env.companies.ids),
                ('state', 'in', ['published', 'completed'])], order='start_datetime, id')
            names = ['employee_id', 'date', 'start_datetime', 'end_datetime', 'shift_template_id',
                     'state', 'company_id', 'actual_check_in']
            if 'pb_policy_id' in found._fields:
                names.append('pb_policy_id')
            found.fetch(names)
            for s in found:
                shifts[s.employee_id.id, s.date].append(s)
                pol = s.pb_policy_id if 'pb_policy_id' in s._fields else False
                if pol and 'night_start' in pol._fields:
                    policy_night[s.id] = (pol.night_start, pol.night_end)

        leaves = defaultdict(list)
        if emp_ids and 'hr.leave' in self.env:
            found = self.env['hr.leave'].sudo().search([
                ('employee_id', 'in', emp_ids), ('state', 'in', list(_LEAVE_STATES)),
                ('request_date_from', '<=', hi), ('request_date_to', '>=', lo)])
            found.fetch(['employee_id', 'request_date_from', 'request_date_to', 'state',
                         'holiday_status_id', 'request_unit_half', 'request_unit_hours'])
            for lv in found:
                d = max(lo, lv.request_date_from)
                while d <= min(hi, lv.request_date_to):
                    leaves[lv.employee_id.id, d].append(lv)
                    d += timedelta(days=1)

        # paid company holidays (the payroll reader's own scope), read once
        found_hol = {}
        if emp_ids:
            if holidays is None:
                holidays = self._export_holidays(self.env['hr.employee'].sudo().browse(emp_ids), lo, hi)
            wanted = set(emp_ids)
            found_hol = {emp_id: days for emp_id, days in (holidays or {}).items() if emp_id in wanted}

        exceptions = defaultdict(list)
        if emp_ids:
            # the engine's own holiday map (it reads the payroll reader too),
            # from the same reading; without that reader it has none
            hol_map = None
            if 'pb.clock.payroll' in self.env:
                hol_map = {emp_id: {fields.Date.to_date(day).isoformat() for day in days}
                           for emp_id, days in found_hol.items() if days}
            # stages 4 + 5 merged: through THE one "to fix" function, so a
            # "Fix" status is exactly a row the Exceptions tab lists
            rows, _emps, _cut = self.env['pb.attendance.flow']._open_exceptions(
                lo, hi, within=self.env['hr.employee'].sudo().browse(emp_ids),
                holidays=hol_map)
            for x in rows:
                exceptions[x['employee_id'], x['date']].append(x)

        # ATTREVIEW V6: on a day with approved leave for part of it, late means
        # what the day's own result says. Same days as the Exceptions tab
        # judges (its list itself stays as it is), same minutes allowed.
        leave_late = {}
        firsts = self.env['hr.shift.planning'].sudo().union(*[
            rows[0] for (emp_id, day), rows in shifts.items()
            if rows[0].state == 'published' and rows[0].actual_check_in])
        if firsts:
            found = self.env['pb.attendance.exception.engine']._leave_late(
                firsts, {s.id: s.actual_check_in for s in firsts})
            grace = {}
            for s in firsts.filtered(lambda s: s.id in found):
                if s.company_id not in grace:
                    grace[s.company_id] = self.env['pb.attendance.rule']._grace_for_company(s.company_id)[0]
                minutes = found[s.id]
                leave_late[s.employee_id.id, s.date.isoformat()] = \
                    int(round(minutes)) if minutes > grace[s.company_id] else 0

        marks = {}
        if emp_ids and 'pb.attendance.day.mark' in self.env:
            Mark = self.env['pb.attendance.day.mark'].sudo()
            domain = [('employee_id', 'in', emp_ids), ('date', '>=', lo), ('date', '<=', hi),
                      ('kind', 'in', ['day_off', 'absent'])]
            if 'undone' in Mark._fields:
                domain.append(('undone', '=', False))
            for m in Mark.search(domain):
                marks[m.employee_id.id, m.date] = m.kind

        by_day = {}
        for emp_id, days in found_hol.items():
            for day, name in days.items():
                by_day[emp_id, fields.Date.to_date(day)] = name

        return {'shifts': shifts, 'night': policy_night, 'leaves': leaves,
                'exceptions': exceptions, 'marks': marks, 'holidays': by_day,
                'leave_late': leave_late,
                'words': self._state_words()}

    def _state_words(self):
        """``_day_state``'s words, looked up once per call rather than once
        per person-day (fix round 2, speed). Same texts as before."""
        return {
            'leave': _('Leave'), 'to_approve': _('%s · to approve'),
            'part': _('%s · part of the day'), 'absent': _('Absent'), 'day_off': _('Day off'),
            'holiday': _('Public holiday'), 'no_shift': _('No shift'),
            'missing_punch': _('No clock-in or clock-out'), 'missing_checkout': _('No clock-out'),
            'late': _('Late %s min'), 'early': _('Left %s min early'), 'look': _('Needs a look'),
            'ot': _('Overtime to approve'), 'ok': _('All good'),
        }

    def _day_state(self, emp_id, d, cell, inputs):
        """THE status of one person-day — the day sheet's pill, the Hours
        grid's dot / tag / Fix chip and the Excel "Status" column all come
        from here (fix round 1, A1). Any day the Exceptions tab lists (no
        clock-in or clock-out, late, left early) is never "All good" and never
        a calm tag.

        Returns kind (work / leave / absent / day_off / holiday / none), its
        tag, the pill {tone, label}, the grid's key (fix / review / ok / the
        quiet kinds / ''), the exception rows and the lateness."""
        iso = d.isoformat()
        cell = cell or {}
        has_punch = bool(cell.get('punches'))
        shift = bool(inputs['shifts'].get((emp_id, d)))
        exc = inputs['exceptions'].get((emp_id, iso), [])
        kinds = {x['kind']: x for x in exc}
        late = int(kinds['late']['minutes']) if 'late' in kinds else 0
        # approved part-day leave is never late time (the day's own figure)
        late = inputs.get('leave_late', {}).get((emp_id, iso), late)
        early = int(kinds['early_leave']['minutes']) if 'early_leave' in kinds else 0
        missing = 'missing_punch' in kinds or 'missing_checkout' in kinds

        W = inputs.get('words') or self._state_words()
        lv_all = inputs['leaves'].get((emp_id, d), [])
        leave_tag = ''
        leave_full = False
        for lv in lv_all:
            words_lv = lv.holiday_status_id.name or W['leave']
            part = lv.request_unit_half or lv.request_unit_hours
            if lv.state != 'validate':
                words_lv = W['to_approve'] % words_lv
            elif part:
                words_lv = W['part'] % words_lv
            else:
                leave_full = True
            leave_tag = leave_tag or words_lv
        mark = inputs['marks'].get((emp_id, d))
        holiday = inputs['holidays'].get((emp_id, d))
        kind, tag = 'work', ''
        if cell.get('absent') or mark == 'absent':
            kind, tag = 'absent', W['absent']
        elif mark == 'day_off':
            kind, tag = 'day_off', W['day_off']
        elif leave_full and not has_punch:
            kind, tag = 'leave', leave_tag
        elif cell.get('holiday_off'):
            kind, tag = 'holiday', cell.get('holiday') or holiday or W['holiday']
        elif not shift and not has_punch and not cell.get('requests'):
            # a paid company holiday on a day with nothing planned says so
            kind, tag = ('holiday', holiday) if holiday else ('none', W['no_shift'])

        waiting_ot = any(q['state'] in ('draft', 'submitted') for q in cell.get('requests', []))
        if 'missing_punch' in kinds:
            status, key = {'tone': 'bad', 'label': W['missing_punch']}, 'fix'
        elif 'missing_checkout' in kinds:
            status, key = {'tone': 'bad', 'label': W['missing_checkout']}, 'fix'
        elif late:
            # "Fix" is always a row the Exceptions tab lists
            status, key = {'tone': 'warn', 'label': W['late'] % late}, 'fix' if exc else 'review'
        elif early:
            status, key = {'tone': 'warn', 'label': W['early'] % early}, 'fix'
        elif exc:
            status, key = {'tone': 'warn', 'label': W['look']}, 'fix'
        elif kind in ('leave', 'absent', 'day_off', 'holiday', 'none'):
            status = {'tone': 'quiet', 'label': ''}
            key = '' if kind == 'none' else kind
        elif waiting_ot:
            status, key = {'tone': 'warn', 'label': W['ot']}, 'review'
        elif cell.get('issues'):
            status, key = {'tone': 'warn', 'label': W['look']}, 'review'
        elif has_punch:
            status, key = {'tone': 'ok', 'label': W['ok']}, 'ok'
        else:
            status, key = {'tone': 'quiet', 'label': ''}, ''
        return {'kind': kind, 'tag': tag, 'leave_tag': leave_tag, 'lv_all': lv_all,
                'status': status, 'key': key, 'exc': exc, 'kinds': kinds,
                'late': late, 'early': early, 'missing': missing, 'waiting_ot': waiting_ot}

    def _sheet_row(self, row, d, cell, ctx, with_year):
        Att = self.env['hr.attendance']
        emp_id = row['id']
        emp = ctx['employees'].get(emp_id)
        tz = ctx['zones'].get(emp_id) or Att._pb_local_tz(emp, ctx['cache'])
        midnight = datetime.combine(d, time.min)
        iso = d.isoformat()

        def rel(dt_utc):
            local = local_dt(tz, dt_utc)
            return int((local - midnight).total_seconds() // 60) if local else None

        # ---- shift
        shift_recs = ctx['shifts'].get((emp_id, d), [])
        shift = None
        night = (NIGHT_START, NIGHT_END)
        if shift_recs:
            s0, s1 = shift_recs[0], shift_recs[-1]
            s, e = rel(s0.start_datetime), rel(s1.end_datetime)
            name = s0.shift_template_id.name or _('Shift')
            if len(shift_recs) > 1:
                name = _('%s shifts', len(shift_recs))
            shift = {'name': name, 's': s, 'e': e,
                     'start': clock_label(s), 'end': clock_label(e),
                     'next_day': e is not None and e > 1440}
            night = ctx['night'].get(s0.id, night)

        # ---- clock records
        cell = cell or {}
        recs = [ctx['atts'][p['id']] for p in cell.get('punches', []) if p['id'] in ctx['atts']]
        recs.sort(key=lambda a: a.check_in)
        segments, events = [], []
        words = ctx['sources']
        for a in recs:
            ci, co = rel(a.check_in), rel(a.check_out) if a.check_out else None
            segments.append({'s': ci, 'e': co})
            src = a.pb_entry_source or ''
            in_word = words[source_kind(src, getattr(a, 'in_mode', ''))]
            out_word = words[source_kind(src, getattr(a, 'out_mode', ''))]
            events.append({'key': 'a%s-in' % a.id, 'm': ci, 'time': clock_label(ci), 'dir': 'in',
                           'source': in_word, 'next_day': ci >= 1440, 'used': True})
            if co is not None:
                events.append({'key': 'a%s-out' % a.id, 'm': co, 'time': clock_label(co), 'dir': 'out',
                               'source': out_word, 'next_day': co >= 1440, 'used': True})
        for t in ctx['taps'].get((emp_id, d), []):
            m = rel(t.punch_utc)
            events.append({'key': 't%s' % t.id, 'm': m, 'time': clock_label(m),
                           'dir': t.direction if t.direction in ('in', 'out') else 'tap',
                           'source': _('Time clock · not used yet'), 'next_day': m >= 1440,
                           'used': False})
        events.sort(key=lambda x: (x['m'], x['key']))
        first_in = segments[0]['s'] if segments else None
        last_out = segments[-1]['e'] if segments else None
        is_open = any(sg['e'] is None for sg in segments)

        # ---- exceptions, leave, day off, absent and the pill: THE one rule
        state = self._day_state(emp_id, d, cell, ctx)
        exc, kinds = state['exc'], state['kinds']
        late, early, missing = state['late'], state['early'], state['missing']
        lv_all, leave_tag = state['lv_all'], state['leave_tag']
        kind, tag = state['kind'], state['tag']

        # ---- hours
        hours = None
        if not cell.get('pending_update'):
            hours = {k: round(cell.get(k, 0.0) or 0.0, 2) for k in MEASURES}

        # ---- bar parts (minutes from the local midnight of the day)
        parts = []
        if kind == 'work' and segments:
            for sg in segments:
                if sg['e'] is None:
                    end = max(sg['s'] + 30, shift['e'] if shift and shift['e'] else sg['s'] + 30)
                    parts.append({'t': 'open', 's': sg['s'], 'e': end})
                    continue
                parts.append({'t': 'w', 's': sg['s'], 'e': sg['e']})
                if hours and hours['overtime'] and shift:
                    if sg['e'] > shift['e'] + 1:
                        parts.append({'t': 'ot', 's': max(sg['s'], shift['e']), 'e': sg['e']})
                    if sg['s'] < shift['s'] - 1:
                        parts.append({'t': 'ot', 's': sg['s'], 'e': min(sg['e'], shift['s'])})
                if hours and hours['night']:
                    n0 = int(round(night[0] * 60))
                    n1 = int(round(night[1] * 60)) + (1440 if night[1] < night[0] else 0)
                    for a, b in ((n0 - 1440, n1 - 1440), (n0, n1)):
                        s, e = max(sg['s'], a), min(sg['e'], b)
                        if e > s:
                            parts.append({'t': 'night', 's': s, 'e': e})
        if shift and late and kind == 'work':
            # with leave over the start, the late time is just before the clock-in
            begin = shift['s'] if (emp_id, iso) not in ctx['leave_late'] or first_in is None \
                else max(shift['s'], first_in - late)
            parts.append({'t': 'late', 's': begin, 'e': begin + late})
        if shift and early and kind == 'work':
            parts.append({'t': 'early', 's': shift['e'] - early, 'e': shift['e']})

        # ---- status pill
        requests = []
        ot_words = ctx['ot']
        waiting_ot = state['waiting_ot']
        for q in cell.get('requests', []):
            requests.append({'key': q['id'], 'kind': ot_words['kinds'].get(q['type'], _('Overtime')),
                             'hours': q['hours'], 'state': q['state'],
                             'state_label': ot_words['states'].get(q['state'], '')})
        status = state['status']

        exception = None
        if exc:
            first_exc = exc[0]
            exception = {'kind': first_exc['kind'], 'date': iso}
        name = row['name'] or ''
        return {
            'key': '%s-%s' % (emp_id, iso),
            'id': emp_id,
            'name': name,
            'initials': ''.join(w[:1] for w in name.split()[:2]).upper(),
            'department': row.get('department') or '',
            'date': iso,
            'day_label': day_label(self.env, d, with_year),
            'zone': tz.zone,
            'zone_label': zone_label(self.env, tz, d),
            'shift': shift,
            'clock_in': clock_label(first_in) if first_in is not None else '',
            'clock_out': clock_label(last_out) if (last_out is not None and not is_open) else '',
            'in_next_day': first_in is not None and first_in >= 1440,
            'out_next_day': last_out is not None and not is_open and last_out >= 1440,
            'open': is_open,
            'kind': kind,
            'tag': tag,
            'leave_tag': leave_tag if kind == 'work' else '',
            'parts': parts,
            'late': late,
            'early': early,
            'hours': hours,
            'pending_update': bool(cell.get('pending_update')),
            'issues': list(cell.get('issues', [])),
            'events': events,
            'requests': requests,
            'status': status,
            # the Hours grid's key for the same day (fix round 1, A1)
            'state_key': state['key'],
            'exception': exception,
            'flags': {
                'late': bool(late),
                'missing': missing,
                'leave': bool(lv_all) and kind in ('leave', 'work') and bool(leave_tag),
                'review': bool(exc or cell.get('issues') or waiting_ot),
            },
        }
