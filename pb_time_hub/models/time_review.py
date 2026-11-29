"""Read-only period review. No attendance, approval or payroll writes."""
import base64
import io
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
            ('overtime_type', '!=', 'night')], order='employee_id, date, id')
        by_employee = defaultdict(list)
        for r in rows:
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
            cache = {}
            Week = self.env['hr.attendance.weekentry']
            for a in atts:
                day = a._pb_local_day(cache)
                if not day or not first <= day <= last:
                    continue
                c = cell(a.employee_id.id, day.isoformat())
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
            for s in shifts:
                c = cell(s.employee_id.id, s.date.isoformat())
                c['scheduled'] += s.planned_hours
                if not c['punches'] and s.date < fields.Date.context_today(self):
                    c['issues'].append(_('Scheduled day without attendance — check leave, closure or punches'))
                if 'pb_calculation_status' in s._fields and s.pb_calculation_status and s.pb_calculation_status != 'In timesheets; attendance and overtime approval required':
                    c['issues'].append(s.pb_calculation_status)
            estimates = self._estimates(employees, first, last)
            requests = self.env['hr.overtime.request'].sudo().search([
                ('employee_id', 'in', employees.ids), ('company_id', 'in', self.env.companies.ids),
                ('date', '>=', first), ('date', '<=', last), ('state', '!=', 'refused')], order='date, id')
            for r in requests:
                c = cell(r.employee_id.id, r.date.isoformat())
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
                c['requests'].append({'id': r.id, 'type': r.overtime_type, 'state': r.state,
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
    def export_period(self, start, end, filters=None, search='', sort=None, focus='all'):
        data = self._data(start, end, filters, search, sort, focus)
        stream = io.BytesIO()
        book = xlsxwriter.Workbook(stream, {'in_memory': True, 'strings_to_formulas': False, 'strings_to_urls': False})
        head = book.add_format({'bold': True, 'bg_color': '#EDEAF8', 'font_color': '#241F52'})
        number = book.add_format({'num_format': '0.00'})
        def sheet(name, headers, records):
            ws = book.add_worksheet(name)
            ws.freeze_panes(1, 3)
            ws.set_column(0, 0, 18)
            ws.set_column(1, 2, 28)
            ws.set_column(3, len(headers) - 1, 22)
            for col, value in enumerate(headers):
                ws.write(0, col, value, head)
            for index, record in enumerate(records, 1):
                for col, value in enumerate(record):
                    ws.write(index, col, value, number if isinstance(value, float) else None)
            ws.autofilter(0, 0, max(1, len(records)), len(headers) - 1)
        ids = ['Employee code', 'Employee', 'Department']
        sheet('Employee summary', ids + list(LABELS) + ['Days needing review'], [
            [r['code'], r['name'], r['department']] + [float(r['totals'][k]) for k in MEASURES] + [r['review']]
            for r in data['rows']])
        daily, issues = [], []
        for r in data['rows']:
            for day, c in sorted(r['days'].items()):
                prefix = [r['code'], r['name'], r['department'], day]
                daily.append(prefix + [float(c[k]) for k in MEASURES] +
                             ['; '.join(c['issues']), '; '.join(f"{p['in']} / {p['out']}" for p in c['punches'])])
                issues.extend(prefix + [issue] for issue in c['issues'])
        sheet('Daily detail', ids + ['Work date'] + list(LABELS) + ['Review', 'Attendance timestamps (local)'], daily)
        sheet('Exceptions', ids + ['Work date', 'Review item'], issues)
        sheet('Definitions', ['Field', 'Meaning'], [
            ['Period', f'{start} to {end}'], ['Coverage', f"All {data['count']} matching employees; no screen page limit"],
            ['Normal hours', 'Hours from the existing attendance calculation, including its break and lateness rules.'],
            ['Recorded OT', 'Non-refused OT requests; draft, submitted and approved. Not automatically payable.'],
            ['Estimated excess', 'Pending requests allocated in date/ID order against configured ceilings; approved usage has priority. Read-only estimate, not a payment.'],
            ['Approved bonus', 'Stored bonus split on approved non-night OT only. Payment depends on payroll configuration.'],
            ['Night premium', 'Overlapping premium hours. Do not add these to worked hours.'],
            ['Review', 'Missing attendance is not proof of absence. Check leave, closures and pending downloads.'],
            ['Manual hours', 'Unrecorded workshop/cash hours are not inferred or included.'],
            ['Payroll', 'This workbook is a review export, not a payroll posting or approval.'],
        ])
        book.close()
        return {'filename': f'Attendance-{start}-to-{end}.xlsx', 'content': base64.b64encode(stream.getvalue()).decode()}
