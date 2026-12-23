"""Read-only period review. No attendance, approval or payroll writes."""
import json
from collections import defaultdict
from datetime import timedelta

import pytz

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

from .attendance_export import MEASURES, attendance_workbook, clock_columns, local_clock
from .time_format import punch_labels, zone_words

#: How a clock record came in — ONE rule for the day sheet's word and the Hours
#: grid's "By hand" mark (stage 4 fix round 1, C7). The record's own source
#: first, then how it was typed in (`in_mode` / `out_mode`); anything else was
#: typed in by a person.
SOURCE_KINDS = {
    'device': 'clock', 'kiosk': 'clock', 'portal': 'phone', 'systray': 'phone',
    'grid': 'hand', 'correction': 'hand', 'manual': 'hand',
    'import': 'file', 'technical': 'system', 'auto_check_out': 'auto',
}


def source_kind(source, mode):
    """'clock' / 'phone' / 'hand' / 'file' / 'system' / 'auto'."""
    return SOURCE_KINDS.get(source or '') or SOURCE_KINDS.get(mode or '') or 'hand'


def by_hand(att):
    """True when the day sheet says "By hand" for the clock-in or clock-out."""
    src = att.pb_entry_source if 'pb_entry_source' in att._fields else ''
    if source_kind(src, att.in_mode if 'in_mode' in att._fields else '') == 'hand':
        return True
    return bool(att.check_out) and source_kind(
        src, att.out_mode if 'out_mode' in att._fields else '') == 'hand'


class TimeReview(models.AbstractModel):
    _name = 'pb.time.review'
    _inherit = 'pb.filter.mixin'
    _description = 'Attendance period review'

    def _gate(self):
        self.env['pb.time.hub']._require_officer()

    def _pbf_model(self):
        return 'hr.employee'

    def _pbf_screen(self):
        return 'attendance-period-review'

    def _pbf_records(self):
        self._gate()
        return self.env['hr.employee'].sudo()

    def _pbf_base_domain(self):
        self._gate()
        return [('company_id', 'in', self.env.companies.ids), ('active', '=', True)]

    def _pbf_spec(self):
        self._gate()
        return [
            {'key': 'department', 'label': _('Department'), 'icon': 'building',
             'type': 'many2one', 'path': 'department_id', 'pinned': True, 'group': 'people'},
            {'key': 'job', 'label': _('Job'), 'icon': 'briefcase',
             'type': 'many2one', 'path': 'job_id', 'group': 'people'},
            {'key': 'company', 'label': _('Company'), 'icon': 'building',
             'type': 'many2one', 'path': 'company_id', 'group': 'people'},
        ]

    def _pbf_search_fields(self):
        return ['name', 'barcode', 'department_id.name', 'job_title']

    def _pbf_sorts(self):
        return [{'key': 'name', 'label': _('Name, A to Z'), 'order': 'name asc, id asc'},
                {'key': 'name_desc', 'label': _('Name, Z to A'), 'order': 'name desc, id desc'}]

    @staticmethod
    def _range(start, end):
        first, last = fields.Date.to_date(start), fields.Date.to_date(end)
        if not first or not last or last < first or (last - first).days > 30:
            raise ValidationError(_('Choose a period of between 1 and 31 days.'))
        return first, last

    def _outdated_rosters(self, rosters):
        """Do not label saved hours from an older rule version as current.

        Batch the version lookup; no calculation or approval writes on read.
        Tenants without the optional work-rules feature keep their behavior.
        """
        if not rosters or 'pb.work.rules' not in self.env or 'pb_calculation_json' not in rosters._fields:
            return set()
        # Restrict prefetch to the data needed for validity. The annual
        # overtime window can span many months of shift records.
        rosters.fetch(['company_id', 'date', 'pb_calculation_status'])
        versions = self.env['pb.work.rules'].sudo().search([
            ('company_id', 'in', rosters.company_id.ids), ('state', '=', 'active'),
            ('date_from', '<=', max(rosters.mapped('date')))], order='date_from desc,id desc')
        if not versions:
            return set()
        active_from = min(versions.mapped('date_from'))
        rosters = rosters.filtered(lambda r: r.date >= active_from)
        rosters.fetch(['pb_calculation_json'])
        current = {}
        outdated = set()
        for row in rosters:
            key = (row.company_id.id, row.date)
            if key not in current:
                current[key] = next((v.id for v in versions
                    if v.company_id == row.company_id and v.date_from <= row.date), False)
            if not current[key]:
                continue
            try:
                proof = json.loads(row.pb_calculation_json or '{}')
                saved = proof.get('work_rules_id')
            except (ValueError, TypeError):
                proof, saved = {}, None
            # A failed rematch must not leave prior hours in the download,
            # even if the rule version itself has not changed.
            status = row.pb_calculation_status
            if saved != current[key] or (status and status != 'In timesheets; attendance and overtime approval required'
                    and status != proof.get('overtime_review')):
                outdated.add(row.id)
        return outdated

    def _estimates(self, employees, first, last):
        """Reserve pending requests chronologically against all period caps.

        Approved usage has priority, including later approved days in a cap
        window. Pending rows outside the visible filter/date range participate.
        Night premium is overlapping and is not added to this OT estimate.
        Nothing is written; approval remains the authoritative split.
        """
        if not employees:
            return {}
        Ceiling = self.env['pb.ot.ceiling'].sudo()
        configs = {c.id: Ceiling._for_company(c) for c in employees.company_id}
        # Include the ISO week/fortnight crossing the year boundary, too.
        low = first.replace(month=1, day=1) - timedelta(days=14)
        high = last.replace(month=12, day=31) + timedelta(days=14)
        rows = self.env['hr.overtime.request'].sudo().search([
            ('employee_id', 'in', employees.ids), ('company_id', 'in', self.env.companies.ids),
            ('date', '>=', low), ('date', '<=', high),
            ('state', 'in', ['draft', 'submitted', 'approved']),
            ('overtime_type', '!=', 'night'), '|', ('date', '<=', last), ('state', '=', 'approved')],
            order='employee_id, date, id')
        rows.fetch(['employee_id', 'date', 'state', 'approved_hours', 'actual_hours', 'planned_hours']
                   + (['pb_policy_roster_id'] if 'pb_policy_roster_id' in rows._fields else []))
        outdated = self._outdated_rosters(rows.pb_policy_roster_id) if 'pb_policy_roster_id' in rows._fields else set()
        by_employee = defaultdict(list)
        for r in rows:
            if r.state != 'approved' and outdated and r.pb_policy_roster_id.id in outdated:
                continue
            by_employee[r.employee_id.id].append(r)
        out = {}
        for emp in employees:
            config = configs[emp.company_id.id]
            requests = by_employee[emp.id]
            windows = {}
            periods_by_id = {}
            for r in requests:
                periods = config._enforced_periods(r.date, emp.pb_ot_special_sector)
                periods_by_id[r.id] = periods
                for lo, hi, cap in periods:
                    windows[(lo, hi, cap)] = 0.0
            for r in requests:
                if r.state == 'approved':
                    for window in periods_by_id[r.id]:
                        windows[window] += r.approved_hours
            for r in requests:
                if r.state == 'approved':
                    continue
                hours = max(0, r.actual_hours or r.planned_hours)
                periods = periods_by_id[r.id]
                slack = min((cap - windows[(lo, hi, cap)] for lo, hi, cap in periods), default=hours)
                within = max(0, min(hours, slack))
                out[r.id] = round(hours - within, 2)
                for window in periods:
                    windows[window] += within
        return out

    def _data(self, start, end, filters=None, search='', sort=None, focus='all'):
        self._gate()
        first, last = self._range(start, end)
        employees = self._pbf_records().search(self.pbf_domain(filters, search), order=self.pbf_order(sort))
        dates = [(first + timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]
        rows = {}
        holidays = {}
        for e in employees:
            code = (e['vietnam_employee_id'] if 'vietnam_employee_id' in e._fields else False) or e.barcode or str(e.id)
            rows[e.id] = {'id': e.id, 'name': e.name, 'code': code,
                          'department': e.department_id.name or '', 'days': {},
                          'totals': dict.fromkeys(MEASURES, 0.0)}
        def cell(emp_id, day):
            return rows[emp_id]['days'].setdefault(day, {
                **dict.fromkeys(MEASURES, 0.0), 'date': day, 'punches': [],
                'requests': [], 'issues': [], 'scheduled': 0.0})
        if employees:
            Att = self.env['hr.attendance'].sudo()
            lo, hi = Att._pb_week_window_utc(employees, first, last)
            domain = (Att._pb_date_domain(lo, hi, first, last) if hasattr(Att, '_pb_date_domain')
                      else [('check_in', '>=', lo), ('check_in', '<=', hi)])
            atts = Att.search([('employee_id', 'in', employees.ids)] + domain)
            atts.fetch(['employee_id', 'check_in', 'check_out', 'worked_hours']
                       + [key for key in ('pb_policy_roster_id', 'pb_policy_proof', 'pb_entry_source',
                                          'in_mode', 'out_mode')
                          if key in atts._fields])
            outdated = self._outdated_rosters(atts.pb_policy_roster_id) if 'pb_policy_roster_id' in atts._fields else set()
            cache = {}
            Week = self.env['hr.attendance.weekentry']
            # TIMESHEETS S4 fix round 2 (speed): the zone of each person's
            # times, looked up once per zone — the same answer as asking
            # ``context_timestamp`` with that zone for every record
            zone_tz = {}

            def in_zone(zone, moment):
                if zone not in zone_tz:
                    zone_tz[zone] = a.with_context(tz=zone).env.tz
                return str(pytz.utc.localize(moment, is_dst=False).astimezone(zone_tz[zone]))
            for a in atts:
                day = a._pb_local_day(cache)
                if not day or not first <= day <= last:
                    continue
                c = cell(a.employee_id.id, day.isoformat())
                if outdated and a.pb_policy_roster_id.id in outdated:
                    c['pending_update'] = True
                    c['prior_attendance'] = True
                    c['issues'].append(_('Previous hours need review after a rule change. They are not included in these totals.'))
                else:
                    c['normal'] += Week._att_hours(a) if a.check_out else 0
                zone = Week._emp_tz(a.employee_id, cache)
                c['punches'].append({'id': a.id,
                    'in': in_zone(zone, a.check_in),
                    'out': in_zone(zone, a.check_out) if a.check_out else '',
                    # TIMESHEETS S3: the words a person reads ("07:30 AM")
                    **punch_labels(a, zone),
                    # TIMESHEETS S4: the day sheet's "By hand" (one rule)
                    'edited': by_hand(a)})
                if not a.check_out:
                    c['issues'].append(_('Missing check-out'))
            shifts = self.env['hr.shift.planning'].sudo().search([
                ('employee_id', 'in', employees.ids), ('date', '>=', first), ('date', '<=', last),
                ('company_id', 'in', self.env.companies.ids), ('state', 'in', ['published', 'completed'])])
            shifts.fetch(['employee_id', 'date', 'planned_hours', 'shift_template_id']
                         + [key for key in ('pb_calculation_status', 'pb_day_kind', 'pb_policy_id') if key in shifts._fields])
            holidays = self._export_holidays(employees, first, last)
            excused = shifts._pb_excused_dates() if hasattr(shifts, '_pb_excused_dates') else {}
            for s in shifts:
                c = cell(s.employee_id.id, s.date.isoformat())
                if s.id in excused and not c['punches']:
                    if excused[s.id] == 'leave':
                        c['scheduled'] += s.planned_hours
                    continue
                c['scheduled'] += s.planned_hours
                if s.date in holidays.get(s.employee_id.id, {}) and 'pb_day_kind' in s._fields and 'pb.work.rules' in self.env:
                    c['holiday'] = holidays[s.employee_id.id][s.date]
                    if (s.pb_day_kind == 'holiday' and not c['punches']
                            and s.pb_calculation_status == 'Paid holiday without punches'):
                        c['holiday_off'] = True
                        continue
                    if s.pb_policy_id:
                        shift_rule = s.pb_policy_id.shift_ids.filtered(lambda x: x.template_id == s.shift_template_id)
                        if len(shift_rule) == 1:
                            c['day_hours'] = shift_rule.normal_hours
                status = getattr(s, 'pb_calculation_status', False)
                if status and status != 'In timesheets; attendance and overtime approval required':
                    c['issues'].append(status)
                elif not c['punches'] and s.date < fields.Date.context_today(self):
                    c['issues'].append(_('Scheduled day without attendance — check leave, closure or punches'))
            # Include known employees whose clocks sent punches but who never
            # made it into attendance. A matched punch alone is not paid time.
            if 'pb.clock.punch' in self.env and 'pb.work.rules' in self.env:
                managed = employees.filtered('pb_attendance_policy_id')
                unmatched = self.env['pb.clock.punch'].sudo().search([
                    ('employee_id', 'in', managed.ids), ('company_id', 'in', self.env.companies.ids),
                    ('state', '=', 'matched'), ('attendance_id', '=', False),
                    ('punch_local', '>=', fields.Datetime.to_datetime(first)),
                    ('punch_local', '<', fields.Datetime.to_datetime(last + timedelta(days=1)))])
                for punch in unmatched:
                    c = cell(punch.employee_id.id, punch.punch_local.date().isoformat())
                    if not c['scheduled'] and not c['punches']:
                        c['needs_shift'] = True
                        c['issues'].append(_('Punch received without a published shift. Check this date and the previous night.'))
                        c['pending_update'] = True
            # TIMESHEETS S2: a day HR marked as absent carries a flag (and its
            # reason) for the day sheet and the grid to show later (stages 3
            # and 4). Nothing else about the day changes here.
            if 'pb.attendance.day.mark' in self.env:
                marks = self.env['pb.attendance.day.mark']._absent_map(employees.ids, first, last)
                for (emp_id, iso), why in marks.items():
                    if emp_id in rows:
                        c = cell(emp_id, iso)
                        c['absent'] = True
                        c['absent_reason'] = why
            estimates = self._estimates(employees, first, last)
            requests = self.env['hr.overtime.request'].sudo().search([
                ('employee_id', 'in', employees.ids), ('company_id', 'in', self.env.companies.ids),
                ('date', '>=', first), ('date', '<=', last), ('state', '!=', 'refused')], order='date, id')
            requests.fetch(['employee_id', 'date', 'state', 'approved_hours', 'actual_hours', 'planned_hours',
                            'bonus_hours', 'overtime_type', 'rate_multiplier']
                           + (['pb_policy_roster_id'] if 'pb_policy_roster_id' in requests._fields else []))
            outdated_ot = self._outdated_rosters(requests.pb_policy_roster_id) if 'pb_policy_roster_id' in requests._fields else set()
            for r in requests:
                c = cell(r.employee_id.id, r.date.isoformat())
                if outdated_ot and r.pb_policy_roster_id.id in outdated_ot:
                    c['pending_update'] = True
                    c['issues'].append(_('Previous overtime needs review after a rule change. It is not included in these totals; saved approvals are unchanged.'))
                    continue
                hours = r.actual_hours or r.planned_hours
                if r.overtime_type == 'night':
                    c['night'] += hours
                else:
                    c['overtime'] += hours
                    if r.state == 'approved':
                        c['approved'] += r.approved_hours
                        c['bonus'] += r.bonus_hours
                    else:
                        c['excess'] += estimates.get(r.id, 0)
                c['requests'].append({'id': r.id, 'rate': r.rate_multiplier, 'type': r.overtime_type, 'state': r.state,
                    'hours': hours, 'approved': r.approved_hours if r.state == 'approved' else 0,
                    'bonus': r.bonus_hours if r.state == 'approved' else 0,
                    'excess': estimates.get(r.id, 0)})
        result = []
        for row in rows.values():
            for c in row['days'].values():
                c['issues'] = list(dict.fromkeys(c['issues']))
                for key in MEASURES:
                    c[key] = round(c[key], 2)
                    row['totals'][key] += c[key]
            row['review'] = sum(bool(c['issues']) for c in row['days'].values())
            if focus == 'review' and not row['review']:
                continue
            if focus == 'excess' and not row['totals']['excess']:
                continue
            if focus == 'entries' and not any(c['punches'] or c['requests'] for c in row['days'].values()):
                continue
            result.append(row)
        totals = {k: round(sum(r['totals'][k] for r in result), 2) for k in MEASURES}
        calendar = []
        for day in dates:
            cells = [r['days'].get(day, {}) for r in result]
            calendar.append({'date': day, 'weekday': fields.Date.to_date(day).strftime('%a'),
                'totals': {k: round(sum(c.get(k, 0) for c in cells), 2) for k in MEASURES},
                'people': sum(bool(c.get('punches')) for c in cells),
                'review': sum(bool(c.get('issues')) for c in cells)})
        return {'start': start, 'end': end, 'rows': result, 'calendar': calendar,
                'totals': totals, 'count': len(result), 'review': sum(r['review'] for r in result),
                # TIMESHEETS S4 fix round 2: the paid holidays already read
                # here, so the day statuses do not read them again. Private:
                # every caller that answers a remote call drops it first.
                '_holidays': holidays}

    @api.model
    def get_period(self, start, end, filters=None, search='', sort=None, focus='all', offset=0):
        data = self._data(start, end, filters, search, sort, focus)
        offset = max(0, int(offset))
        data['rows'] = data['rows'][offset:offset + 100]
        data['offset'] = offset
        return data

    @api.model
    def get_day(self, start, end, day, filters=None, search='', sort=None, focus='all'):
        data = self._data(start, end, filters, search, sort, focus)
        if day < start or day > end:
            raise ValidationError(_('The day must be inside the selected period.'))
        return [{**{k: r[k] for k in ('id', 'name', 'code', 'department')}, 'cell': r['days'][day]}
                for r in data['rows'] if day in r['days']]

    @api.model
    def _export_holidays(self, employees, first, last):
        """Use the same employee/company holiday scope as the payroll reader."""
        if 'pb.clock.payroll' in self.env:
            return self.env['pb.clock.payroll']._holidays(employees, first, last)
        if 'hr.holidays.public' in self.env:
            return {emp.id: {line.date: line.name for line in
                    self.env['hr.holidays.public'].sudo().get_holidays_list(
                        start_dt=first, end_dt=last, employee_id=emp.id)} for emp in employees}
        return {}

    def _employment_rows(self, rows, first, last):
        """Split only for dated arrangements. Never infer a contract from punches."""
        if not rows or 'pb.work.arrangement' not in self.env:
            return rows
        dates = defaultdict(set)
        for trial in self.env['pb.work.arrangement'].sudo().search([
                ('company_id', 'in', self.env.companies.ids),
                ('employee_id', 'in', [r['id'] for r in rows]), ('kind', '=', 'probation'),
                ('date_from', '<=', last), '|', ('date_to', '=', False), ('date_to', '>=', first)]):
            start = max(trial.date_from, first)
            end = min(last, trial.date_to or last)
            if not trial.date_to:
                completed = trial._probation_progress(last=last)['complete_on']
                if completed:
                    end = min(end, fields.Date.to_date(completed))
            dates[trial.employee_id.id].update((start+timedelta(days=i)).isoformat()
                                              for i in range((end-start).days+1))
        result = []
        for row in rows:
            trial_dates = dates.get(row['id'])
            if not trial_dates:
                result.append(row)
                continue
            for label, trial in [('Probation', True), ('Outside probation', False)]:
                days = {d: c for d, c in row['days'].items() if (d in trial_dates) == trial}
                if not days and (row['days'] or not trial):
                    continue
                result.append(dict(row, period=label, days=days,
                    totals={key: round(sum(c[key] for c in days.values()), 2) for key in MEASURES},
                    review=sum(bool(c['issues']) for c in days.values())))
        return result

    def _holiday_detail(self, rows):
        # Use the rate on the actual request. No invented rate for a missing
        # request, no hours paid automatically and no fixed eight-hour divisor.
        out, cache = [], {}
        for r in rows:
            for day, c in sorted(r['days'].items()):
                if 'holiday' not in c:
                    continue
                reqs = [q for q in c['requests'] if q['type'] == 'holiday']
                base = 1 if c.get('holiday_off') else None
                worked = rate = equivalent = None
                if base:
                    worked, equivalent = 0., 1.
                elif reqs and not c.get('pending_update') and not c['issues'] and c.get('day_hours'):
                    company = self.env['hr.employee'].sudo().browse(r['id']).company_id
                    key = company.id, day
                    if key not in cache:
                        cache[key] = self.env['pb.work.rules']._for_day(company, fields.Date.to_date(day))
                    rules = cache[key]
                    rates = {q['rate'] for q in reqs}
                    if rules and len(rates) == 1 and all(rates):
                        base = int(rules.values.get('holiday_base_when_worked', False))
                        worked = sum(q['hours'] for q in reqs)
                        rate = rates.pop()
                        equivalent = round(base + worked * rate / c['day_hours'], 4)
                out.append([r['code'], r['name'], r['department'], day, c['holiday'],
                            base, worked, rate, c.get('day_hours'), equivalent,
                            'Check attendance and rate' if equivalent is None else
                            'Paid day off' if c.get('holiday_off') else 'For review',
                            c.get('clock'), r.get('period')])
        return out

    def _export_evidence(self, data, employees, first, last):
        """Attach clock evidence to the already filtered days only. Never create paid time."""
        if not employees:
            return
        week = self.env['hr.attendance.weekentry']
        tz_cache = {}
        zones = {e.id: week._emp_tz(e, tz_cache) for e in employees}
        shifts = self.env['hr.shift.planning'].sudo().search([
            ('employee_id', 'in', employees.ids), ('company_id', 'in', self.env.companies.ids),
            ('date', '>=', first), ('date', '<=', last),
            ('state', 'in', ['published', 'completed', 'draft'])], order='date, id')
        roster = defaultdict(list)
        for shift in shifts:
            roster[shift.employee_id.id, shift.date].append(shift)
        # Use the same connector evidence (including unpaired readings) as team review.
        points = shifts._pb_day_punches() if shifts and hasattr(shifts, '_pb_day_punches') else {}
        # TIMESHEETS S3 fix round 1 (N2): the raw taps are kept in UTC and
        # read in each cell's own zone (below), so a tap is never dropped when
        # the cell's zone (the shift's pay rule) differs from the person's.
        ledger_utc = defaultdict(list)
        ledger = {}

        def ledger_day(emp, zone_name, d):
            key = emp, zone_name
            if key not in ledger:
                by_day = defaultdict(set)
                for utc in ledger_utc.get(emp, ()):
                    stamp = local_clock(utc, zone_name)
                    by_day[stamp.date()].add(stamp)
                ledger[key] = by_day
            return ledger[key].get(d, ())

        if 'pb.clock.punch' in self.env:
            punches = self.env['pb.clock.punch'].sudo().search_fetch([
                ('employee_id', 'in', employees.ids), ('company_id', 'in', self.env.companies.ids),
                ('state', 'in', ['matched', 'paired', 'middle', 'held', 'ignored_duplicate_tap']),
                ('punch_utc', '>=', fields.Datetime.to_datetime(first - timedelta(days=1))),
                ('punch_utc', '<', fields.Datetime.to_datetime(last + timedelta(days=3)))],
                ['employee_id', 'punch_utc'])
            for punch in punches:
                ledger_utc[punch.employee_id.id].append(punch.punch_utc)

        for row in data['rows']:
            emp = row['id']
            for key, cell in row['days'].items():
                day = fields.Date.to_date(key)
                candidates = roster[emp, day]
                active = [s for s in candidates if s.state != 'draft'] or candidates
                templates = []
                for shift in active:
                    template = shift.shift_template_id
                    if template:
                        templates.append((template.start_hour, template.end_hour, template.is_overnight, shift.state))
                zone = zones[emp]
                if active and 'pb_policy_id' in shifts._fields and active[0].pb_policy_id:
                    zone = active[0].pb_policy_id.tz or zone
                def readings(d):
                    times = set(points.get((emp, zone, d), ()))
                    times.update(ledger_day(emp, zone, d))
                    return times
                cell['clock'] = clock_columns(day, cell, templates, zone, readings(day),
                                              readings(day + timedelta(days=1)))
                # TIMESHEETS S3: the zone in plain words, not its database name
                cell['clock'][6] = zone_words(self.env, zone, day)

    @api.model
    def export_period(self, start, end, filters=None, search='', sort=None, focus='all'):
        data = self._data(start, end, filters, search, sort, focus)
        first, last = self._range(start, end)
        employees = self.env['hr.employee'].sudo().browse([r['id'] for r in data['rows']])
        self._export_evidence(data, employees, first, last)
        holidays = self._export_holidays(employees, first, last)
        data['rows'] = self._employment_rows(data['rows'], first, last)
        return attendance_workbook(data, holidays, self._holiday_detail(data['rows']))
