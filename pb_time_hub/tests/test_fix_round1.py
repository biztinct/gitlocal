# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 4 fix round 1.

* A1 — one status: every Hours grid cell says what the day sheet says for
  the same person and day (the same function, ``_day_state``), for a week of
  hand-made cases and a month of many people. A day the Exceptions tab lists
  is never "All good" and never a calm tag. The strip's "to fix" is the
  Exceptions tab's own count for the same week and people.
* C4 — in "8 h 30 min", a total is the sum of the whole minutes the cells
  show, on the screen and in Excel; Excel writes "8 h" where the screen does.
* C8 — no "-0".
* B1 / B2 / C3 — the screen pieces that have no server side: checked in the
  sources (the walk in Chrome checks them on screen).
"""
import base64
import io
import zipfile
from datetime import date, datetime, timedelta
from xml.etree import ElementTree as ET

from odoo import fields
from odoo.tests import TransactionCase, tagged
from odoo.tools.misc import file_open

from ..models.time_format import hours_excel_format, hours_text

START, END = '2026-11-02', '2026-11-08'
TUE = date(2026, 11, 3)
QUIET = ('leave', 'day_off', 'absent', 'holiday')
NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


def utc(d, h, m=0):
    """Ho Chi Minh City wall clock (UTC+7) on day `d` → naive UTC."""
    return datetime(d.year, d.month, d.day) + timedelta(hours=h - 7, minutes=m)


@tagged('post_install', '-at_install')
class TestFixRound1(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.tz = 'Europe/London'
        cls.env.user.lang = 'en_US'
        cls.review = cls.env['pb.time.review']
        cls.company = cls.env.company
        cls.dept = cls.env['hr.department'].create({'name': 'DEMO S4F Week', 'company_id': cls.company.id})
        cls.filters = {'department': [cls.dept.id]}
        cls.tmpl = cls.env['hr.shift.template'].create({
            'name': 'DEMO S4F Day', 'code': 'S4FD', 'start_hour': 8.0, 'end_hour': 17.0,
            'is_overnight': False, 'shift_type': 'morning', 'company_id': cls.company.id})
        cls.leave_type = cls.env['hr.leave.type'].create({
            'name': 'DEMO S4F Annual', 'requires_allocation': False,
            'leave_validation_type': 'no_validation'})
        P = {}
        for key in ('ok', 'late', 'miss', 'ot', 'leave', 'off_ok', 'off_bad', 'open'):
            P[key] = cls._emp('DEMO S4F %s' % key, cls.dept)
        cls.P = P
        for key in P:
            cls._shift(P[key], TUE)
        Att = cls.env['hr.attendance']
        dev = {'pb_entry_source': 'device'}
        Att.create({'employee_id': P['ok'].id, 'check_in': utc(TUE, 8), 'check_out': utc(TUE, 17), **dev})
        Att.create({'employee_id': P['late'].id, 'check_in': utc(TUE, 8, 40), 'check_out': utc(TUE, 17), **dev})
        # typed in on the weekly entry screen: "By hand" on the grid and the sheet
        Att.create({'employee_id': P['ot'].id, 'check_in': utc(TUE, 8), 'check_out': utc(TUE, 19),
                    'pb_entry_source': 'grid'})
        Att.create({'employee_id': P['open'].id, 'check_in': utc(TUE, 8), **dev})
        # the roster's own record of the clock times (what lateness is read from)
        for key, (a, b) in {'ok': ((8, 0), (17, 0)), 'late': ((8, 40), (17, 0)),
                            'ot': ((8, 0), (19, 0))}.items():
            cls.env['hr.shift.planning'].search([('employee_id', '=', P[key].id), ('date', '=', TUE)]).write({
                'actual_check_in': utc(TUE, *a), 'actual_check_out': utc(TUE, *b)})
        cls.env['hr.overtime.request'].create({
            'employee_id': P['ot'].id, 'company_id': cls.company.id, 'date': TUE,
            'planned_hours': 2.0, 'actual_hours': 2.0, 'reason': 'DEMO S4F', 'overtime_type': 'weekday'})
        cls._leave(P['leave'], TUE)
        # a real day off: the shift is cancelled, as the Exceptions action does
        shift = cls.env['hr.shift.planning'].search([('employee_id', '=', P['off_ok'].id), ('date', '=', TUE)])
        shift.action_cancel()
        cls._mark(P['off_ok'], TUE, 'day_off')
        # a mark left on a day whose shift is still published: Exceptions still
        # lists the day, so it must never read as a calm "Day off"
        cls._mark(P['off_bad'], TUE, 'day_off')

    # ------------------------------------------------------------ fixtures
    @classmethod
    def _emp(cls, name, dept):
        return cls.env['hr.employee'].create({
            'name': name, 'company_id': cls.company.id, 'tz': 'Asia/Ho_Chi_Minh', 'department_id': dept.id})

    @classmethod
    def _shift(cls, emp, d):
        return cls.env['hr.shift.planning'].create({
            'employee_id': emp.id, 'shift_template_id': cls.tmpl.id, 'date': d,
            'start_datetime': utc(d, 8), 'end_datetime': utc(d, 17), 'state': 'published'})

    @classmethod
    def _leave(cls, emp, d):
        leave = cls.env['hr.leave'].create({
            'name': 'DEMO S4F', 'employee_id': emp.id, 'holiday_status_id': cls.leave_type.id,
            'request_date_from': d, 'request_date_to': d})
        if leave.state != 'validate':
            leave.sudo().action_approve()
        return leave

    @classmethod
    def _mark(cls, emp, d, kind):
        return cls.env['pb.attendance.day.mark']._sealed().create({
            'company_id': cls.company.id, 'employee_id': emp.id, 'date': d, 'kind': kind,
            'marked_by_id': cls.env.uid, 'marked_at': fields.Datetime.now()})

    # ------------------------------------------------------------ helpers
    def grid(self, start=START, end=END, filters=None):
        return self.review.get_period(start, end, filters or self.filters)

    def assert_grid_is_the_day_sheet(self, start, end, filters):
        """Every cell of every person == the day sheet for that person-day."""
        data = self.grid(start, end, filters)
        self.assertLessEqual(data['count'], 100)
        checked = 0
        for row in data['rows']:
            sheet = self.review.get_day(start, end, start, filters, sheet=True, employee_id=row['id'])
            for srow in sheet['rows']:
                c = row['days'].get(srow['date']) or {}
                where = '%s %s' % (row['name'], srow['date'])
                self.assertEqual(c.get('status', ''), srow['state_key'], where)
                if srow['state_key'] in QUIET:
                    self.assertEqual(c.get('tag'), srow['tag'], where)
                elif srow['state_key']:
                    self.assertEqual(c.get('label'), srow['status']['label'], where)
                # C7: the grid's "By hand" mark is the day sheet's "By hand"
                hand = any(e['source'] == 'By hand' for e in srow['events'] if e.get('used'))
                self.assertEqual(bool(c.get('edited')), hand, where)
                # a day Exceptions lists is never calm and never "All good"
                if srow['exception']:
                    self.assertEqual(c.get('status'), 'fix', where)
                    self.assertTrue(c.get('fix'), where)
                checked += 1
        self.assertGreater(checked, 0)
        return data

    def cell(self, data, key, d=TUE):
        row = next(r for r in data['rows'] if r['id'] == self.P[key].id)
        return row['days'].get(d.isoformat()) or {}

    # ------------------------------------------------------------ A1
    def test_a1_week_each_case(self):
        data = self.assert_grid_is_the_day_sheet(START, END, self.filters)
        self.assertEqual(self.cell(data, 'ok')['status'], 'ok')
        late = self.cell(data, 'late')
        self.assertEqual((late['status'], late['label']), ('fix', 'Late 40 min'))
        miss = self.cell(data, 'miss')
        self.assertEqual((miss['status'], miss['label']), ('fix', 'No clock-in or clock-out'))
        ot = self.cell(data, 'ot')
        self.assertEqual((ot['status'], ot['label']), ('review', 'Overtime to approve'))
        self.assertTrue(ot['edited'])
        self.assertFalse(self.cell(data, 'ok')['edited'])
        self.assertEqual(self.cell(data, 'leave')['status'], 'leave')
        self.assertEqual(self.cell(data, 'off_ok')['status'], 'day_off')
        bad = self.cell(data, 'off_bad')
        self.assertEqual((bad['status'], bad['label']), ('fix', 'No clock-in or clock-out'))
        self.assertEqual(self.cell(data, 'open')['status'], 'fix')

    def test_a1_one_count(self):
        """The strip's "to fix" = the cells' Fix counts = the Exceptions tab."""
        data = self.grid()
        cells = sum(c.get('fix', 0) for r in data['rows'] for c in r['days'].values())
        # fix round 2: the whole-period number comes from its own call
        self.assertIsNone(data['fix'])
        counts = self.review.get_period_counts(START, END, self.filters)
        self.assertEqual(counts['fix'], cells)
        hub = self.env['pb.time.hub'].get_hub_summary(department_id=self.dept.id, week_start=START)
        self.assertEqual(counts['fix'], hub['lens_counts']['exceptions'])
        # late, no clock times, a day off left on a published shift, no clock-out
        self.assertGreaterEqual(counts['fix'], 4)
        self.assertEqual(data['ot_wait'], 1)
        self.assertEqual(counts['days'][TUE.isoformat()], counts['fix'])
        # ... and the same as every cell worked out in one go (the Excel path)
        whole = self.review._data(START, END, self.filters)
        self.review._grid_cells(whole, *self.review._range(START, END))
        self.assertEqual(whole['fix'], counts['fix'])
        self.assertEqual({d['date']: d['fix'] for d in whole['calendar']}, counts['days'])
        # the Excel "Status" column says the day sheet's words
        export = self.review.export_view(START, END, self.filters, view={
            'show': ['overall'], 'clock': True, 'style': 'decimal'})
        words = [v for v, _f in _sheet(export, 'Hours by day').values() if isinstance(v, str)]
        self.assertIn('Late 40 min', words)
        # the overtime day was typed in on the grid, so it also says "By hand"
        self.assertIn('Overtime to approve · By hand', words)
        self.assertNotIn('Edited', ' '.join(words))
        totals = _sheet(export, 'Period totals')
        heads = [v for k, (v, _f) in totals.items() if k.endswith('5') and k[:-1].isalpha() and len(k) == 2]
        self.assertIn('To fix', heads)
        self.assertIn('Overtime to approve', heads)

    def test_a1_month_of_many_people(self):
        dept = self.env['hr.department'].create({'name': 'DEMO S4F Month', 'company_id': self.company.id})
        people = self.env['hr.employee'].create([{
            'name': 'DEMO S4F M%02d' % i, 'company_id': self.company.id, 'tz': 'Asia/Ho_Chi_Minh',
            'department_id': dept.id} for i in range(36)])
        first = date(2026, 11, 2)
        shifts, atts, ots = [], [], []
        for i, p in enumerate(people):
            for n in range(26):
                d = first + timedelta(days=n)
                if d.weekday() >= 5:
                    continue
                shifts.append({'employee_id': p.id, 'shift_template_id': self.tmpl.id, 'date': d,
                               'start_datetime': utc(d, 8), 'end_datetime': utc(d, 17),
                               'state': 'published'})
                kind = (i + n) % 6
                if kind == 0:
                    atts.append((p, utc(d, 8), utc(d, 17)))
                elif kind == 1:
                    atts.append((p, utc(d, 8, 35), utc(d, 17)))          # late
                elif kind == 2:
                    atts.append((p, utc(d, 8), utc(d, 15, 50)))          # left early
                elif kind == 3:
                    atts.append((p, utc(d, 8), utc(d, 19, 20)))
                    ots.append({'employee_id': p.id, 'company_id': self.company.id, 'date': d,
                                'planned_hours': 2.3, 'actual_hours': 2.3, 'reason': 'DEMO S4F',
                                'overtime_type': 'weekday'})
                elif kind == 4 and i % 3 == 0:
                    self._mark(p, d, 'absent')
                # kind 5 (and 4 otherwise): no clock times at all
        made = self.env['hr.shift.planning'].create(shifts)
        self.env['hr.attendance'].create([{'employee_id': p.id, 'check_in': a, 'check_out': b,
                                           'pb_entry_source': 'device'} for p, a, b in atts])
        by = {(s.employee_id.id, s.start_datetime.date()): s for s in made}
        for p, a, b in atts:
            by[p.id, (a + timedelta(hours=7)).date()].write({'actual_check_in': a, 'actual_check_out': b})
        self.env['hr.overtime.request'].create(ots)
        for p in people[:4]:
            self._leave(p, date(2026, 11, 12))
        filters = {'department': [dept.id]}
        data = self.assert_grid_is_the_day_sheet('2026-11-01', '2026-11-30', filters)
        statuses = {c.get('status') for r in data['rows'] for c in r['days'].values()}
        self.assertTrue({'ok', 'fix', 'review', 'leave'} <= statuses, statuses)

    # ------------------------------------------------------------ C4 / C8
    def test_c4_totals_are_the_sum_of_the_minutes_shown(self):
        dept = self.env['hr.department'].create({'name': 'DEMO S4F Minutes', 'company_id': self.company.id})
        p = self._emp('DEMO S4F Minutes', dept)
        for n in range(3):
            d = TUE + timedelta(days=n)
            # 8 h 20 min 24 s: each cell rounds to 8.34 h, shown "8 h 20 min"
            self.env['hr.attendance'].create({'employee_id': p.id, 'pb_entry_source': 'device',
                                              'check_in': utc(d, 8), 'check_out': utc(d, 16, 20) + timedelta(seconds=24)})
        data = self.review.get_period(START, END, {'department': [dept.id]})
        row = data['rows'][0]
        shown = [c['minutes']['normal'] for c in row['days'].values()]
        self.assertEqual(shown, [500, 500, 500])
        self.assertEqual(row['minutes']['normal'], 1500)
        self.assertEqual(data['minutes']['normal'], 1500)
        self.assertEqual(hours_text(self.env, row['minutes']['normal'] / 60, 'hm'), '25 h')
        # the old way (rounding the summed hours) would say 25 h 1 min
        self.assertEqual(hours_text(self.env, row['totals']['normal'], 'hm'), '25 h 1 min')
        export = self.review.export_view(START, END, {'department': [dept.id]}, view={
            'show': ['normal'], 'clock': False, 'style': 'hm'})
        totals = _sheet(export, 'Period totals')
        value, fmt = totals['D6']
        self.assertAlmostEqual(value * 24 * 60, 1500, places=6)
        self.assertEqual(fmt, '[h] "h"')
        day = _sheet(export, 'Hours by day')
        self.assertEqual(day['E6'][1], '[h] "h" m "min"')
        self.assertAlmostEqual(day['E6'][0] * 24 * 60, 500, places=6)
        # the person's day sheet adds up the same whole minutes
        sheet = self.review.get_day(START, END, TUE.isoformat(), {'department': [dept.id]},
                                    sheet=True, employee_id=p.id)
        self.assertEqual(sheet['totals_minutes']['normal'], 1500)

    def test_c8_numbers_written_one_way(self):
        env = self.env
        self.assertEqual(hours_text(env, -0.001), '0')
        self.assertEqual(hours_text(env, -0.004, 'hm'), '0')
        self.assertEqual(hours_excel_format(env, 'hm', 0), (24, '0'))
        self.assertEqual(hours_excel_format(env, 'hm', 480), (24, '[h] "h"'))
        self.assertEqual(hours_excel_format(env, 'hm', 30), (24, '[m] "min"'))
        self.assertEqual(hours_excel_format(env, 'hm', 485), (24, '[h] "h" m "min"'))
        lang = env['res.lang']._activate_lang('vi_VN') if hasattr(env['res.lang'], '_activate_lang') else False
        if lang:
            vi = env(context=dict(env.context, lang='vi_VN'))
            self.assertEqual(hours_text(vi, 8.5), '8,5')
            export = self.review.with_context(lang='vi_VN').export_view(START, END, self.filters, view={
                'show': ['overall'], 'clock': True, 'style': 'decimal'})
            self.assertIn('8,5', _sheet(export, 0)['A3'][0])

    # ------------------------------------------------------------ B1 / B2 / C3
    def test_b1_b2_c3_screen_sources(self):
        def read(path):
            with file_open(path, 'r') as fh:
                return fh.read()
        xml = read('pb_time_hub/static/src/xml/time_review.xml')
        js = read('pb_time_hub/static/src/js/time_review.js')
        # B1: overtime is a labelled tag ("OT 5 h"), never "9.17 +5"
        self.assertNotIn('+<t t-esc', xml)
        self.assertIn("_t('OT %s'", js)
        self.assertIn('pbtr-ottag', xml)
        # B2: the Fix chip opens Exceptions on that person and day; clock
        # times can be switched off in Overall; no long note on the grid
        self.assertIn('class="pbtr-fix"', xml)
        self.assertIn('openExceptions(r.id, d.date)', xml)
        self.assertNotIn('is-fixed', xml)
        self.assertIn('get showTimes() { return this.state.clock; }', js)
        self.assertIn('t-if="props.view === \'timeline\'" class="pbtr-note"', xml)
        # C3: the single-day choice is dropped when another tab is picked and
        # never applied to a week that does not hold it
        hub = read('pb_time_hub/static/src/js/time_hub.js')
        self.assertIn('onTab(key)', hub)
        self.assertIn('only_day, ...rest', hub)
        flow = read('pb_attendance_flow/static/src/js/pb_attendance_flow.js')
        self.assertIn('seedDay <= addDays(this.wf.weekStart, 6)', flow)


def _sheet(export, which):
    """{cell ref: (value, number format)} of one sheet (by name or index)."""
    z = zipfile.ZipFile(io.BytesIO(base64.b64decode(export['content'])))
    strings = [''.join(n.itertext()) for n in ET.fromstring(z.read('xl/sharedStrings.xml'))] \
        if 'xl/sharedStrings.xml' in z.namelist() else []
    names = [n.get('name') for n in ET.fromstring(z.read('xl/workbook.xml')).findall('.//m:sheet', NS)]
    index = which + 1 if isinstance(which, int) else names.index(which) + 1
    styles = ET.fromstring(z.read('xl/styles.xml'))
    numfmts = {n.get('numFmtId'): n.get('formatCode') for n in styles.findall('.//m:numFmts/m:numFmt', NS)}
    xfs = [x.get('numFmtId') for x in styles.findall('.//m:cellXfs/m:xf', NS)]
    cells = {}
    for c in ET.fromstring(z.read('xl/worksheets/sheet%d.xml' % index)).findall('.//m:c', NS):
        v = c.find('m:v', NS)
        value = None if v is None else (strings[int(v.text)] if c.get('t') == 's' else float(v.text))
        cells[c.get('r')] = (value, numfmts.get(xfs[int(c.get('s', 0))], xfs[int(c.get('s', 0))]))
    return cells
