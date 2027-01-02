# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 4 fix round 2 — the Hours grid made fast again.

* The status (the Exceptions tab's engine) is worked out only for the 100
  people on the page; every person on a later page gets the SAME status as
  when the whole list is worked out in one go (the Excel path).
* The whole-period "N to fix" comes from ``get_period_counts``: equal to
  every cell's Fix count, for every focus choice.
* Ceilings on the number of database reads, so the speed cannot slip back.
* The day sheet's overtime is the Overall tag, never "+5 h"; the Exceptions
  person chip reads "Only <name>" (vi "Chỉ <name>").
"""
import logging
from datetime import date, datetime, timedelta

from odoo.tests import TransactionCase, tagged
from odoo.tools.misc import file_open

_logger = logging.getLogger(__name__)

START, END = '2026-11-02', '2026-11-08'
MON, TUE = date(2026, 11, 2), date(2026, 11, 3)
#: ceilings on the reads for one week of 105 people (measured 46 and 18 in
#: fix round 2; a little room for other modules' extra reads)
MAX_QUERIES_GRID = 55
MAX_QUERIES_COUNTS = 26


def utc(d, h, m=0):
    """Ho Chi Minh City wall clock (UTC+7) on day `d` → naive UTC."""
    return datetime(d.year, d.month, d.day) + timedelta(hours=h - 7, minutes=m)


@tagged('post_install', '-at_install')
class TestFixRound2(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.tz = 'Europe/London'
        cls.env.user.lang = 'en_US'
        cls.review = cls.env['pb.time.review']
        cls.company = cls.env.company
        cls.dept = cls.env['hr.department'].create({'name': 'DEMO S4R2 Floor', 'company_id': cls.company.id})
        cls.filters = {'department': [cls.dept.id]}
        cls.tmpl = cls.env['hr.shift.template'].create({
            'name': 'DEMO S4R2 Day', 'code': 'S4R2', 'start_hour': 8.0, 'end_hour': 17.0,
            'is_overnight': False, 'shift_type': 'morning', 'company_id': cls.company.id})
        # 105 people: the last five are on the second page
        cls.people = cls.env['hr.employee'].create([{
            'name': 'DEMO S4R2 %03d' % i, 'company_id': cls.company.id, 'tz': 'Asia/Ho_Chi_Minh',
            'department_id': cls.dept.id} for i in range(105)])
        shifts, atts = [], []
        for i, p in enumerate(cls.people):
            for d in (MON, TUE):
                shifts.append({'employee_id': p.id, 'shift_template_id': cls.tmpl.id, 'date': d,
                               'start_datetime': utc(d, 8), 'end_datetime': utc(d, 17), 'state': 'published'})
                kind = (i + d.day) % 4
                if kind == 0:
                    atts.append((p, utc(d, 8), utc(d, 17)))
                elif kind == 1:
                    atts.append((p, utc(d, 8, 35), utc(d, 17)))      # late
                elif kind == 2:
                    atts.append((p, utc(d, 8), utc(d, 19)))          # overtime, waiting
                # kind 3: no clock times
        made = cls.env['hr.shift.planning'].create(shifts)
        cls.env['hr.attendance'].create([{'employee_id': p.id, 'check_in': a, 'check_out': b,
                                          'pb_entry_source': 'device'} for p, a, b in atts])
        by = {(s.employee_id.id, s.date): s for s in made}
        for p, a, b in atts:
            by[p.id, (a + timedelta(hours=7)).date()].write({'actual_check_in': a, 'actual_check_out': b})
        cls.env['hr.overtime.request'].create([{
            'employee_id': p.id, 'company_id': cls.company.id, 'date': (a + timedelta(hours=7)).date(),
            'planned_hours': 2.0, 'actual_hours': 2.0, 'reason': 'DEMO S4R2', 'overtime_type': 'weekday'}
            for p, a, b in atts if (b - a) > timedelta(hours=10)])

    def whole(self, focus='all'):
        """Every cell worked out in one go — what "Download Excel" uses."""
        data = self.review._data(START, END, self.filters, '', None, focus)
        self.review._grid_cells(data, *self.review._range(START, END))
        return data

    def test_the_page_status_is_the_whole_list_status(self):
        whole = {r['id']: r for r in self.whole()['rows']}
        seen = 0
        for offset in (0, 100):
            data = self.review.get_period(START, END, self.filters, offset=offset)
            self.assertNotIn('_holidays', data)
            for row in data['rows']:
                full = whole[row['id']]
                self.assertEqual(row['fix'], full['fix'], row['name'])
                for iso, cell in row['days'].items():
                    ref = full['days'][iso]
                    for key in ('status', 'label', 'tag', 'fix', 'ot_wait', 'edited', 'minutes'):
                        self.assertEqual(cell.get(key), ref.get(key), (row['name'], iso, key))
                seen += 1
        self.assertEqual(seen, 105)

    def test_totals_still_cover_everyone(self):
        whole = self.whole()
        data = self.review.get_period(START, END, self.filters)
        self.assertEqual(len(data['rows']), 100)
        self.assertEqual(data['count'], 105)
        self.assertEqual(data['minutes'], whole['minutes'])
        self.assertEqual(data['ot_wait'], whole['ot_wait'])
        self.assertGreater(data['ot_wait'], 0)
        for day, ref in zip(data['calendar'], whole['calendar']):
            self.assertEqual(day['minutes'], ref['minutes'])
            self.assertEqual(day['ot_wait'], ref['ot_wait'])
            self.assertIsNone(day['fix'])

    def test_the_count_call_is_the_cells_and_the_exceptions_tab(self):
        whole = self.whole()
        counts = self.review.get_period_counts(START, END, self.filters)
        self.assertEqual(counts['fix'], whole['fix'])
        self.assertEqual(counts['fix'], sum(r['fix'] for r in whole['rows']))
        self.assertEqual(counts['days'], {d['date']: d['fix'] for d in whole['calendar']})
        self.assertGreater(counts['fix'], 100)
        engine = self.env['pb.attendance.exception.engine']._get_exceptions(
            self.people, *self.review._range(START, END))
        self.assertEqual(counts['fix'], len(engine))
        # the other "show" choices pick their people the grid's way
        for focus in ('entries', 'review', 'excess'):
            ref = self.whole(focus)
            self.assertEqual(self.review.get_period_counts(START, END, self.filters, '', focus)['fix'],
                             ref['fix'], focus)

    def test_reads_stay_under_a_ceiling(self):
        self.env.flush_all()
        for call, ceiling in ((lambda: self.review.get_period(START, END, self.filters), MAX_QUERIES_GRID),
                              (lambda: self.review.get_period_counts(START, END, self.filters), MAX_QUERIES_COUNTS)):
            self.env.invalidate_all()
            before = self.env.cr.sql_log_count
            call()
            used = self.env.cr.sql_log_count - before
            _logger.info('fix round 2 reads: %s of at most %s', used, ceiling)
            self.assertLessEqual(used, ceiling, used)

    def test_the_paid_holidays_are_read_once(self):
        """The grid hands the holidays it read to the statuses and to the
        engine (they used to be read three times)."""
        Payroll = type(self.env['pb.clock.payroll'])
        calls = []
        original = Payroll._holidays

        def counting(model, employees, first, last):
            calls.append(len(employees))
            return original(model, employees, first, last)
        Payroll._holidays = counting
        try:
            self.review.get_period(START, END, self.filters)
            self.assertEqual(len(calls), 1, calls)
            calls.clear()
            self.review.export_view(START, END, self.filters)
            self.assertEqual(len(calls), 1, calls)
        finally:
            Payroll._holidays = original

    def test_overtime_tag_and_only_chip_sources(self):
        def read(path):
            with file_open(path, 'r') as fh:
                return fh.read()
        sheet_js = read('pb_time_hub/static/src/js/day_sheet.js')
        sheet_xml = read('pb_time_hub/static/src/xml/day_sheet.xml')
        self.assertNotIn('`+${', sheet_js)
        self.assertIn('_t("OT %s"', sheet_js)
        self.assertIn('class="pbdy-ottag"', sheet_xml)
        flow = read('pb_attendance_flow/static/src/xml/pb_attendance_flow.xml')
        self.assertNotIn('<span class="s">only</span>', flow)
        self.assertEqual(flow.count('<span class="s">Only</span>\n'), 2)
        po = read('pb_attendance_flow/i18n/vi_VN.po')
        self.assertIn('msgid "Only"\nmsgstr "Chỉ"', po)
        grid_js = read('pb_time_hub/static/src/js/time_review.js')
        self.assertIn("'get_period_counts'", grid_js)
