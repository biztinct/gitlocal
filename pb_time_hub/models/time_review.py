"""Read-only period review. No attendance, approval or payroll writes."""
import base64
import io
import json
from collections import defaultdict
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
import xlsxwriter

MEASURES = ('normal', 'overtime', 'excess', 'bonus', 'approved', 'night')
LABELS = ('Normal hours', 'Recorded OT', 'Estimated excess (not approved)',
          'Approved bonus hours', 'Approved OT within ceiling', 'Night premium hours (overlapping)')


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
                       + [key for key in ('pb_policy_roster_id', 'pb_policy_proof') if key in atts._fields])
            outdated = self._outdated_rosters(atts.pb_policy_roster_id) if 'pb_policy_roster_id' in atts._fields else set()
            cache = {}
            Week = self.env['hr.attendance.weekentry']
            for a in atts:
                day = a._pb_local_day(cache)
                if not day or not first <= day <= last:
                    continue
                c = cell(a.employee_id.id, day.isoformat())
                if outdated and a.pb_policy_roster_id.id in outdated:
                    c['pending_update'] = True
                    c['issues'].append(_('Previous hours need review after a rule change. They are not included in these totals.'))
                else:
                    c['normal'] += Week._att_hours(a) if a.check_out else 0
                zone = Week._emp_tz(a.employee_id)
                c['punches'].append({'id': a.id,
                    'in': str(fields.Datetime.context_timestamp(a.with_context(tz=zone), a.check_in)),
                    'out': str(fields.Datetime.context_timestamp(a.with_context(tz=zone), a.check_out)) if a.check_out else ''})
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
                        c['issues'].append(_('Punch received without a published shift. Check this date and the previous night.'))
                        c['pending_update'] = True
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
                'totals': totals, 'count': len(result), 'review': sum(r['review'] for r in result)}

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
                            'Paid day off' if c.get('holiday_off') else 'For review'])
        return out

    @api.model
    def export_period(self, start, end, filters=None, search='', sort=None, focus='all'):
        data = self._data(start, end, filters, search, sort, focus)
        stream = io.BytesIO()
        book = xlsxwriter.Workbook(stream, {'in_memory': True, 'strings_to_formulas': False, 'strings_to_urls': False})
        head = book.add_format({'bold': True, 'bg_color': '#EDEAF8', 'font_color': '#241F52', 'text_wrap': True})
        number = book.add_format({'num_format': '0.00'})
        title = book.add_format({'bold': True, 'font_size': 18, 'font_color': '#241F52'})
        subtitle = book.add_format({'bold': True, 'font_color': '#5A4BB0'})
        note = book.add_format({'font_color': '#627596', 'text_wrap': True, 'valign': 'top'})
        period = '%s to %s' % tuple(fields.Date.to_date(d).strftime('%d %b %Y') for d in (start, end))
        def banner(ws, name, last_col, explanation):
            ws.hide_gridlines(2)
            ws.merge_range(0, 0, 0, max(1, last_col), name, title)
            ws.merge_range(1, 0, 1, max(1, last_col), 'Period: ' + period, subtitle)
            ws.merge_range(2, 0, 2, max(1, last_col), explanation, note)
            ws.set_row(0, 28)
            ws.set_row(2, 32)
            ws.set_landscape()
            ws.fit_to_pages(1, 0)
            ws.set_footer('&CPayobook | ' + period + ' | Page &P of &N')
        def sheet(name, headers, records):
            ws = book.add_worksheet(name)
            banner(ws, name, len(headers) - 1, 'All matching employees. Hours are decimal hours; pending overtime splits are estimates, not approval or payment.')
            ws.freeze_panes(5, min(3, len(headers)))
            ws.repeat_rows(0, 4)
            ws.set_column(0, 0, 18)
            ws.set_column(1, 2, 28)
            ws.set_column(3, len(headers) - 1, 22)
            ws.set_row(4, 32)
            if name == 'Definitions':
                ws.set_column(0, 0, 30)
                ws.set_column(1, 1, 110)
            if name == 'Daily detail':
                ws.set_column(len(headers) - 2, len(headers) - 1, 50)
            for col, value in enumerate(headers):
                ws.write(4, col, value, head)
            for index, record in enumerate(records, 5):
                if name == 'Definitions':
                    ws.set_row(index, 36)
                for col, value in enumerate(record):
                    ws.write(index, col, value, number if isinstance(value, float) else note if name == 'Definitions' else None)
            ws.autofilter(4, 0, 4 + len(records), len(headers) - 1)
        data['rows'] = self._employment_rows(data['rows'], fields.Date.to_date(start), fields.Date.to_date(end))
        periods = any(r.get('period') for r in data['rows'])
        keys = ['code', 'name', 'department'] + (['period'] if periods else [])
        ids = ['Employee code', 'Employee', 'Department'] + (['Employment period'] if periods else [])
        def identity(row):
            return [row.get(k, '') for k in keys]
        sheet('Employee summary', ids + list(LABELS) + ['Days needing review'], [
            identity(r) + [float(r['totals'][k]) for k in MEASURES] + [r['review']]
            for r in data['rows']])
        daily, issues = [], []
        for r in data['rows']:
            for day, c in sorted(r['days'].items()):
                prefix = identity(r) + [day]
                daily.append(prefix + [float(c[k]) for k in MEASURES] +
                             ['; '.join(c['issues']), '; '.join(f"{p['in']} / {p['out']}" for p in c['punches'])])
                issues.extend(prefix + [issue] for issue in c['issues'])
        sheet('Daily detail', ids + ['Work date'] + list(LABELS) + ['Review', 'Attendance timestamps (local)'], daily)
        sheet('Exceptions', ids + ['Work date', 'Review item'], issues)
        employees = self.env['hr.employee'].sudo().browse([r['id'] for r in data['rows']])
        holidays = self._export_holidays(employees, fields.Date.to_date(start), fields.Date.to_date(end))
        days = [fields.Date.to_date(d['date']) for d in data['calendar']]
        holiday_dates = {d for mapping in holidays.values() for d in mapping}
        formats = {}
        for shade, color in [('plain', '#FFFFFF'), ('sunday', '#EEF0F5'), ('holiday', '#FFF0C2')]:
            formats[shade] = book.add_format({'num_format': '0.00', 'bg_color': color, 'border': 1, 'border_color': '#E1E5EF'})
            formats[shade + '_head'] = book.add_format({'bold': True, 'align': 'center', 'bg_color': color if shade != 'plain' else '#EDEAF8',
                'font_color': '#241F52', 'border': 1, 'border_color': '#E1E5EF'})
        total_fmt = book.add_format({'bold': True, 'num_format': '0.00', 'bg_color': '#EDEAF8'})
        for name, split in [('Daily Regular', False), ('Daily Overtime', True)]:
            ws = book.add_worksheet(name)
            width = 2 if split else 1
            left = len(ids)
            end_col = left + len(days) * width
            banner(ws, name, end_col + width - 1,
                   ('Regular = OT within limits; Bonus = OT above limits. Pending requests use estimated splits; approved requests use their approved split.' if split else
                    'Normal working hours from posted attendance, after configured break and lateness rules.'))
            ws.merge_range(3, 0, 3, end_col + width - 1,
                'Grey = Sunday; amber = configured holiday (takes priority). Holiday headers apply to at least one included employee; cells follow each employee. Blank = no record.', note)
            ws.set_row(3, 30)
            ws.set_column(0, 0, 17)
            ws.set_column(1, 1, 28)
            ws.set_column(2, 2, 25)
            ws.set_column(left, end_col + width - 1, 10)
            ws.freeze_panes(7, left)
            if periods:
                ws.set_column(3, 3, 23)
            ws.repeat_rows(0, 6)
            ws.repeat_columns(0, left-1)
            for col, value in enumerate(ids):
                ws.write(6, col, value, head)
            for index, day in enumerate(days):
                col = left + index * width
                shade = 'holiday' if day in holiday_dates else 'sunday' if day.weekday() == 6 else 'plain'
                fmt = formats[shade + '_head']
                for line, label in [(4, day.strftime('%d %b')), (5, day.strftime('%a'))]:
                    if split:
                        ws.merge_range(line, col, line, col + 1, label, fmt)
                    else:
                        ws.write(line, col, label, fmt)
                for k, label in enumerate(['Regular', 'Bonus'] if split else ['Normal']):
                    ws.write(6, col + k, label, fmt)
            if split:
                ws.merge_range(4, end_col, 5, end_col + 1, 'Period total', head)
            else:
                ws.merge_range(4, end_col, 5, end_col, 'Period total', head)
            for k, label in enumerate(['Regular', 'Bonus'] if split else ['Normal']):
                ws.write(6, end_col + k, label, head)
            column_totals = [0.0] * (len(days) * width + width)
            for rownum, row in enumerate(data['rows'], 7):
                for col, value in enumerate(identity(row)):
                    ws.write(rownum, col, value)
                totals = [0.0] * width
                for index, day in enumerate(days):
                    cell = row['days'].get(day.isoformat())
                    shade = 'holiday' if day in holidays.get(row['id'], {}) else 'sunday' if day.weekday() == 6 else 'plain'
                    values = None
                    if cell and not cell.get('pending_update'):
                        if split:
                            requests = [q for q in cell['requests'] if q['type'] != 'night']
                            values = [round(sum(q['approved'] if q['state'] == 'approved' else max(0, q['hours'] - q['excess']) for q in requests), 2),
                                      round(sum(q['bonus'] if q['state'] == 'approved' else q['excess'] for q in requests), 2)]
                        else:
                            values = [cell['normal']]
                    for k in range(width):
                        col = left + index * width + k
                        if values is None:
                            ws.write_blank(rownum, col, None, formats[shade])
                        else:
                            ws.write_number(rownum, col, values[k], formats[shade])
                            totals[k] += values[k]
                            column_totals[index * width + k] += values[k]
                for k, value in enumerate(totals):
                    ws.write_number(rownum, end_col + k, round(value, 2), total_fmt)
                    column_totals[len(days) * width + k] += value
            footer_row = 7 + len(data['rows'])
            ws.merge_range(footer_row, 0, footer_row, left-1, 'All matching employees', head)
            for col, value in enumerate(column_totals, left):
                ws.write_number(footer_row, col, round(value, 2), total_fmt)
            ws.autofilter(6, 0, max(6, footer_row - 1), end_col + width - 1)
        holiday_rows = self._holiday_detail(data['rows'])
        if holiday_rows:
            sheet('Holiday detail', ['Employee code', 'Employee', 'Department', 'Work date', 'Holiday',
                'Base days', 'Recorded holiday OT hours', 'Rate multiplier', 'Normal hours per day',
                'Equivalent days (estimate)', 'Status'], holiday_rows)
        sheet('Definitions', ['Field', 'Meaning'], [
            ['Period', f'{start} to {end}'], ['Coverage', f"All {data['count']} matching employees; no screen page limit"],
            ['Normal hours', 'Hours from the attendance calculation, including breaks and lateness. Previous calculations awaiting a rule update are excluded and listed for review. Blank daily cells may need review; they do not mean zero hours worked.'],
            ['Recorded OT', 'Non-refused OT requests; draft, submitted and approved. Not automatically payable.'],
            ['Estimated excess', 'Pending requests allocated in date/ID order against configured ceilings; approved usage has priority. Read-only estimate, not a payment.'],
            ['Approved bonus', 'Stored bonus split on approved non-night OT only. Payment depends on payroll configuration.'],
            ['Daily Overtime — Regular / Bonus', 'Regular is within the ceiling; Bonus is above it. Draft/submitted requests use estimates; approved requests use their stored split. Night premium is excluded. Neither column automatically posts pay.'],
            ['Holiday detail', 'Equivalent days = base days + recorded holiday OT hours × rate ÷ normal hours per day. For checking only. Blank means the day still needs review.'],
            ['Employment period', 'Where probation dates are recorded, hours are separated by those dates. This does not confirm a contract or approve pay.'],
            ['Holiday shading', 'Configured employee/company holidays; header shading indicates a holiday for at least one included employee. Amber takes priority over Sunday grey. No unconfigured closure is inferred.'],
            ['Night premium', 'Overlapping premium hours. Do not add these to worked hours.'],
            ['Review', 'Missing attendance is not proof of absence. Check leave, closures and pending downloads.'],
            ['Manual hours', 'Unrecorded workshop/cash hours are not inferred or included.'],
            ['Payroll', 'This workbook is a review export, not a payroll posting or approval.'],
        ])
        book.close()
        return {'filename': f'Attendance-{start}-to-{end}.xlsx', 'content': base64.b64encode(stream.getvalue()).decode()}
