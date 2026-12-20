# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 5 — the path-to-payroll strip's counts.

A department of its own, in a week long past, so demo data on the test
database cannot reach these numbers.
"""

from datetime import date, datetime, time, timedelta

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestPayrollPath(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.week = date(2019, 3, 4)          # a Monday, long closed elsewhere
        cls.end = cls.week + timedelta(days=6)
        cls.dept = cls.env['hr.department'].create({
            'name': 'DEMO S5 Path', 'company_id': cls.company.id})
        cls.other_dept = cls.env['hr.department'].create({
            'name': 'DEMO S5 Path Other', 'company_id': cls.company.id})
        Emp = cls.env['hr.employee']
        cls.emp = Emp.create({'name': 'DEMO Path One', 'company_id': cls.company.id,
                              'tz': 'UTC', 'department_id': cls.dept.id})
        cls.emp2 = Emp.create({'name': 'DEMO Path Two', 'company_id': cls.company.id,
                               'tz': 'UTC', 'department_id': cls.dept.id})
        cls.outsider = Emp.create({'name': 'DEMO Path Out', 'company_id': cls.company.id,
                                   'tz': 'UTC', 'department_id': cls.other_dept.id})
        cls.tmpl = cls.env['hr.shift.template'].create({
            'name': 'DEMO S5 Day', 'code': 'S5D', 'start_hour': 8.0, 'end_hour': 16.0,
            'is_overnight': False, 'shift_type': 'morning', 'company_id': cls.company.id})
        cls.officer = cls._user('s5_path_officer', ['hr_attendance.group_hr_attendance_officer'])
        cls.manager = cls._user('s5_path_manager', ['hr_attendance.group_hr_attendance_manager'])
        cls.plain = cls._user('s5_path_plain', [])

    @classmethod
    def _user(cls, login, groups):
        ids = [cls.env.ref('base.group_user').id] + [cls.env.ref(g).id for g in groups]
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': login, 'login': login, 'group_ids': [(6, 0, ids)],
            'company_id': cls.company.id, 'company_ids': [(6, 0, [cls.company.id])]})

    # ------------------------------------------------------------ helpers
    def _att(self, emp, d, start_h=8, hours=8):
        ci = datetime.combine(d, time(start_h, 0))
        return self.env['hr.attendance'].sudo().create({
            'employee_id': emp.id, 'check_in': ci, 'check_out': ci + timedelta(hours=hours),
            'pb_entry_source': 'grid'})

    def _path(self, user=None, depts=None, scope=None):
        Hub = self.env['pb.time.hub'].with_user(user or self.officer)
        if scope is None:
            scope = [self.dept.id] if depts is None else depts
        res = Hub.get_payroll_path(self.week.isoformat(), self.end.isoformat(), scope)
        return res, {s['key']: s for s in res['steps']}

    def _shifts(self, emp, days):
        for i in days:
            d = self.week + timedelta(days=i)
            self.env['hr.shift.planning'].create({
                'employee_id': emp.id, 'shift_template_id': self.tmpl.id, 'date': d,
                'start_datetime': datetime.combine(d, time(8, 0)),
                'end_datetime': datetime.combine(d, time(16, 0)),
                'state': 'published'})

    # ============================================================== counts
    def test_01_clock_records_count_the_department_only(self):
        self._att(self.emp, self.week)
        self._att(self.emp2, self.week + timedelta(days=1))
        self._att(self.outsider, self.week)
        self._att(self.emp, self.week - timedelta(days=1))       # the Sunday before
        res, s = self._path()
        self.assertEqual((s['clock']['n'], s['clock']['value']), (2, "2 records"))
        self.assertTrue(s['clock']['done'])
        self.assertEqual(s['clock']['link'], {'lens': 'import'})
        self.assertEqual(res['date_from'], self.week.isoformat())

    def test_02_empty_period(self):
        res, s = self._path(self.manager)
        self.assertEqual(s['clock']['value'], "None yet")
        self.assertEqual(res['current'], 'clock')
        self.assertEqual(s['exceptions']['value'], "All fixed")
        self.assertEqual(s['overtime']['value'], "Nothing waiting")
        if 'closed' in s:
            self.assertEqual(s['closed']['value'], "Not closed")
        if 'payroll' in s:
            self.assertEqual(s['payroll']['value'], "Not yet")

    def test_03_exceptions_match_the_exceptions_tab(self):
        for i in range(2):
            self.env['hr.shift.planning'].create({
                'employee_id': self.emp.id, 'shift_template_id': self.tmpl.id,
                'date': self.week + timedelta(days=i),
                'start_datetime': datetime.combine(self.week + timedelta(days=i), time(8, 0)),
                'end_datetime': datetime.combine(self.week + timedelta(days=i), time(16, 0)),
                'state': 'published'})
        self._att(self.emp, self.week + timedelta(days=1))
        _res, s = self._path()
        hub = self.env['pb.time.hub'].with_user(self.officer).get_hub_summary(
            self.dept.id, self.week.isoformat(), False)
        self.assertGreaterEqual(s['exceptions']['n'], 1)
        self.assertEqual(s['exceptions']['n'], hub['open_exceptions'],
                         "the strip and the Exceptions tab give the same number")
        self.assertEqual(s['exceptions']['value'], "%s to fix" % s['exceptions']['n'])
        self.assertFalse(s['exceptions']['done'])
        self.assertEqual(s['exceptions']['link']['lens'], 'exceptions')
        self.assertEqual(s['exceptions']['link']['day'], self.week.isoformat())

    def test_04_overtime_waiting(self):
        self.env['hr.overtime.request'].sudo().create({
            'employee_id': self.emp.id, 'date': self.week + timedelta(days=2),
            'planned_hours': 2.0, 'reason': 'DEMO S5', 'state': 'submitted'})
        self.env['hr.overtime.request'].sudo().create({
            'employee_id': self.outsider.id, 'date': self.week + timedelta(days=2),
            'planned_hours': 2.0, 'reason': 'DEMO S5', 'state': 'submitted'})
        _res, s = self._path(self.manager)
        self.assertEqual((s['overtime']['n'], s['overtime']['value']), (1, "1 waiting"))
        self.assertFalse(s['overtime']['done'])
        # fix round 1 (B2): overtime not sent yet also stops the pay run
        self.env['hr.overtime.request'].sudo().create({
            'employee_id': self.emp2.id, 'date': self.week + timedelta(days=3),
            'planned_hours': 1.0, 'reason': 'DEMO S5', 'state': 'draft'})
        _res, s = self._path(self.manager)
        self.assertEqual((s['overtime']['n'], s['overtime']['value']),
                         (2, "1 not sent yet · 1 waiting"))
        self.assertFalse(s['overtime']['done'])
        # approved and refused do not wait
        self.env['hr.overtime.request'].sudo().search([
            ('employee_id', 'in', (self.emp | self.emp2).ids)]).write({'state': 'approved'})
        _res, s = self._path(self.manager)
        self.assertEqual(s['overtime']['value'], "Nothing waiting")
        self.assertTrue(s['overtime']['done'])

    def test_05_period_closed(self):
        if 'pb.wf.lock' not in self.env:
            self.skipTest('pb_close not installed')
        Lock = self.env['pb.wf.lock'].sudo()
        for i in range(3):
            Lock.create({'company_id': self.company.id, 'date': self.week + timedelta(days=i),
                         'state': 'locked'})
        _res, s = self._path(self.manager)
        self.assertEqual(s['closed']['value'], "3 of 7 days")
        # fix round 1 (B3): an officer cannot open Close — no number, no link
        _res, s = self._path()
        self.assertEqual((s['closed']['n'], s['closed']['link'], s['closed']['done']),
                         (None, False, False))
        self.assertEqual(s['closed']['value'], "Managers only")
        for i in range(3, 7):
            Lock.create({'company_id': self.company.id, 'date': self.week + timedelta(days=i),
                         'state': 'locked'})
        _res, s = self._path(self.manager)
        self.assertTrue(s['closed']['done'])
        self.assertTrue(s['closed']['value'].startswith("Closed "))
        self.assertEqual(s['closed']['link']['shell'], 'close')

    def test_06_links_follow_the_reader(self):
        """B3: a step the reader cannot open shows no number and no link."""
        self.env['hr.overtime.request'].sudo().create({
            'employee_id': self.emp.id, 'date': self.week + timedelta(days=2),
            'planned_hours': 2.0, 'reason': 'DEMO S5', 'state': 'submitted'})
        self._att(self.emp, self.week)
        res, s = self._path(self.officer)
        for key in ('overtime', 'closed', 'payroll'):
            if key not in s:
                continue
            self.assertFalse(s[key]['link'], key)
            self.assertIsNone(s[key]['n'], key)
            self.assertTrue(s[key]['hidden'], key)
            self.assertFalse(s[key]['done'], key)
            self.assertEqual(s[key]['value'], "Managers only")
            self.assertNotEqual(res['current'], key, "a hidden step is never the current one")
        self.assertFalse(any(ch.isdigit() for ch in s['overtime']['value']))
        _res, s = self._path(self.manager)
        self.assertEqual(s['overtime']['link'], {'shell': 'overtime'})
        self.assertEqual(s['overtime']['value'], "1 waiting")
        self.assertFalse(s['overtime'].get('hidden'))

    def test_07_only_officers(self):
        with self.assertRaises(AccessError):
            self._path(self.plain)

    def test_08_whole_company_when_no_department(self):
        self._att(self.emp, self.week)
        self._att(self.outsider, self.week)
        _res, s = self._path(depts=[])
        self.assertGreaterEqual(s['clock']['n'], 2)

    # ============================================= fix round 1 (A2): filters
    def _board(self, dept_id=False, emp_id=False):
        """The Exceptions tab's own numbers: badge (hub summary) and queue."""
        Hub = self.env['pb.time.hub'].with_user(self.officer)
        badge = Hub.get_hub_summary(dept_id, self.week.isoformat(), emp_id)['open_exceptions']
        queue = self.env['pb.attendance.flow'].with_user(self.officer).get_control_data(
            self.week.isoformat(), self.end.isoformat(), dept_id, emp_id)
        return badge, len(queue['exceptions'])

    def test_09_same_count_as_the_tab_with_each_filter(self):
        """Department, a picked person, both, none: the strip's "to fix" is
        the tab's badge and the tab's queue, every time."""
        self._shifts(self.emp, range(3))
        self._shifts(self.emp2, range(2))
        self._shifts(self.outsider, range(1))
        self._att(self.emp, self.week + timedelta(days=1))
        cases = [(self.dept.id, False), (self.dept.id, self.emp.id),
                 (self.dept.id, self.emp2.id), (False, self.outsider.id), (False, False)]
        seen = set()
        for dept_id, emp_id in cases:
            _res, s = self._path(scope={'department_id': dept_id, 'employee_id': emp_id})
            badge, queue = self._board(dept_id, emp_id)
            self.assertEqual(s['exceptions']['n'], badge, (dept_id, emp_id))
            self.assertEqual(s['exceptions']['n'], queue, (dept_id, emp_id))
            seen.add(s['exceptions']['n'])
        self.assertGreater(len(seen), 1, "the filters really change the number")
        # the person filter narrows the other steps too
        _res, one = self._path(scope={'department_id': self.dept.id, 'employee_id': self.emp2.id})
        self.assertEqual(one['clock']['value'], "None yet")

    def test_10_timeline_filters_and_search(self):
        """Timeline / Hours grid: the strip counts the screen's own people —
        its filters (several departments) and its search — with the same
        function the Exceptions tab uses."""
        self._shifts(self.emp, range(3))
        self._shifts(self.emp2, range(2))
        self._shifts(self.outsider, range(1))
        Flow = self.env['pb.attendance.flow'].with_user(self.officer)
        Review = self.env['pb.time.review'].with_user(self.officer)
        for filters, search in (({'department': [self.dept.id]}, ''),
                                ({'department': [self.dept.id, self.other_dept.id]}, ''),
                                ({'department': [self.dept.id]}, 'Path Two'),
                                ({}, 'Path Out')):
            _res, s = self._path(scope={'review': True, 'filters': filters, 'search': search})
            people = Review._pbf_records().search(Review.pbf_domain(filters, search))
            rows, _e, _t = Flow._open_exceptions(self.week, self.end, within=people)
            self.assertEqual(s['exceptions']['n'], len(rows), (filters, search))
        _res, s = self._path(scope={'review': True, 'filters': {'department': [self.dept.id]},
                                    'search': 'Path Two'})
        _r2, s_all = self._path(scope={'review': True, 'filters': {'department': [self.dept.id]},
                                       'search': ''})
        self.assertLess(s['exceptions']['n'], s_all['exceptions']['n'])
        # a picked person (the open person drawer) narrows the Timeline's
        # strip like it narrows the Exceptions badge: the same number
        for emp in (self.emp, self.emp2):
            _res, s = self._path(scope={'review': True, 'filters': {'department': [self.dept.id]},
                                        'search': '', 'employee_id': emp.id})
            badge, _queue = self._board(self.dept.id, emp.id)
            self.assertEqual(s['exceptions']['n'], badge, emp.name)

    def test_11_pay_to_calculate_again(self):
        """B1: a draft payslip whose clock hours changed since it was worked
        out shows on the strip as "to calculate again"."""
        if 'hr.payslip' not in self.env or 'pb_clock_stamp' not in self.env['hr.payslip']._fields:
            self.skipTest('clock pay not installed')
        from unittest.mock import patch
        Slip = self.env['hr.payslip'].sudo()
        slip = Slip.create({'employee_id': self.emp.id, 'date_from': self.week,
                            'date_to': self.end, 'name': 'DEMO S5 slip'})
        self.env.cr.execute("UPDATE hr_payslip SET pb_clock_stamp = 'old' WHERE id = %s", [slip.id])
        slip.invalidate_recordset(['pb_clock_stamp'])
        with patch.object(type(Slip), '_pb_clock_current_stamp', lambda s: 'new'):
            _res, s = self._path(self.manager)
        self.assertEqual(s['payroll']['value'], "1 to calculate again")
        self.assertFalse(s['payroll']['done'])
        with patch.object(type(Slip), '_pb_clock_current_stamp', lambda s: 'old'):
            _res, s = self._path(self.manager)
        self.assertEqual(s['payroll']['value'], "1 payslip")
        self.assertTrue(s['payroll']['done'])

    # =================================== stages 4 + 5 merged: ONE count
    def test_12_one_count_everywhere(self):
        """The strip, the Exceptions badge and list, the Hours grid's
        "N to fix" (`get_period_counts`), the Timeline tiles and the grid's
        Fix statuses are the SAME number — one function behind all of them —
        for each of the grid's filters and "Show" choices."""
        self._shifts(self.emp, range(3))
        self._shifts(self.emp2, range(2))
        self._shifts(self.outsider, range(1))
        self._att(self.emp, self.week + timedelta(days=1))
        Review = self.env['pb.time.review'].with_user(self.officer)
        wk, end = self.week.isoformat(), self.end.isoformat()
        badge, queue = self._board(self.dept.id)
        for filters, search, focus in (({'department': [self.dept.id]}, '', 'all'),
                                       ({'department': [self.dept.id]}, '', 'review'),
                                       ({'department': [self.dept.id]}, 'Path Two', 'all'),
                                       ({'department': [self.dept.id, self.other_dept.id]}, '', 'all')):
            counts = Review.get_period_counts(wk, end, filters, search, focus)
            _res, s = self._path(scope={'review': True, 'filters': filters,
                                        'search': search, 'focus': focus})
            self.assertEqual(s['exceptions']['n'], counts['fix'], (filters, search, focus))
            self.assertEqual(counts['fix'], sum(counts['days'].values()))
            # the grid's cells (every person fits on the first page): their
            # Fix counts add up to the same number, day by day (the tiles)
            grid = Review.get_period(wk, end, filters, search, None, focus, 0)
            self.assertEqual(sum(row['fix'] or 0 for row in grid['rows']), counts['fix'],
                             (filters, search, focus))
            for iso, n in counts['days'].items():
                self.assertEqual(sum((row['days'].get(iso) or {}).get('fix', 0)
                                     for row in grid['rows']), n, iso)
        # the department alone: grid = strip = badge = Exceptions list
        counts = Review.get_period_counts(wk, end, {'department': [self.dept.id]}, '', 'all')
        self.assertEqual(counts['fix'], badge)
        self.assertEqual(counts['fix'], queue)
        self.assertGreater(counts['fix'], 0, "the case really has something to fix")

    def test_14_no_second_implementation(self):
        """No Time hub code runs the exceptions engine itself: every "to fix"
        goes through `pb.attendance.flow._open_exceptions`."""
        import glob
        import os
        from odoo.modules.module import get_module_path
        offenders = []
        for path in glob.glob(os.path.join(get_module_path('pb_time_hub'), 'models', '*.py')):
            with open(path, encoding='utf-8') as fh:
                if '._get_exceptions(' in fh.read():
                    offenders.append(os.path.basename(path))
        self.assertEqual(offenders, [])

    def test_13_the_strip_takes_the_screens_own_number(self):
        """One run for one number: a plain count the screen under the strip
        already has is shown as it is; anything odd is ignored and counted
        again; a picked person on the Timeline is always counted again."""
        self._shifts(self.emp, range(3))
        flt = {'department': [self.dept.id]}
        real = self._path(scope={'review': True, 'filters': flt, 'search': ''})[1]['exceptions']
        day = (self.week + timedelta(days=1)).isoformat()
        given = {'review': True, 'filters': flt, 'search': '', 'fix': {'n': 5, 'first': day}}
        s = self._path(scope=given)[1]['exceptions']
        self.assertEqual((s['n'], s['link']['day']), (5, day))
        for bad in ({'n': -1, 'first': day}, {'n': 'x', 'first': day}, {'n': True, 'first': day},
                    {'n': 2, 'first': '2001-01-01'}, {'n': 2, 'first': 'nonsense'},
                    {'n': 2, 'first': False}, 'seven', [3]):
            s = self._path(scope={**given, 'fix': bad})[1]['exceptions']
            self.assertEqual(s['n'], real['n'], bad)
        s = self._path(scope={**given, 'employee_id': self.emp2.id})[1]['exceptions']
        self.assertEqual(s['n'], 0, "a picked person is counted, never the grid's number")
        # the other tabs: the badge's own answer, for the same week
        badge = self.env['pb.time.hub'].with_user(self.officer).get_hub_summary(
            self.dept.id, self.week.isoformat(), False)
        s = self._path(scope={'department_id': self.dept.id, 'employee_id': False,
                              'fix': {'n': badge['open_exceptions'],
                                      'first': badge['first_day']}})[1]['exceptions']
        self.assertEqual(s['n'], real['n'])
        self.assertEqual(s['link']['day'], real['link']['day'])

    def test_15_more_than_400_people_one_whole_count(self):
        """Fix round 2 (F2): 410 people on shifts, no department picked. The
        strip, the tab badge, the Exceptions list (its rows plus those past
        its 400-person limit) and the Hours grid all say the WHOLE count; the
        strip is never cut to the first 400 people and never says "All
        fixed" while people past the limit still have days to fix."""
        Emp = self.env['hr.employee']
        # people already on the database first (making a person is slow);
        # only the shortfall is made
        dom = [('company_id', '=', self.company.id)]
        if 'date_of_joining' in Emp._fields:     # a shift before joining is refused
            dom += ['|', ('date_of_joining', '=', False), ('date_of_joining', '<=', self.week)]
        people = Emp.search(dom, order='id', limit=410)
        if len(people) < 410:
            people |= Emp.create([{'name': 'DEMO Big %03d' % i, 'company_id': self.company.id,
                                   'tz': 'UTC'} for i in range(410 - len(people))])
        d = self.week
        self.env['hr.shift.planning'].create([{
            'employee_id': e.id, 'shift_template_id': self.tmpl.id, 'date': d,
            'start_datetime': datetime.combine(d, time(8, 0)),
            'end_datetime': datetime.combine(d, time(16, 0)),
            'state': 'published'} for e in people])
        Flow = self.env['pb.attendance.flow'].with_user(self.officer)
        cohort, _cut = Flow._cohort(self.week, self.end, False, False, cap=False)
        self.assertGreater(len(cohort), 400)
        whole = len(self.env['pb.attendance.exception.engine']._get_exceptions(
            cohort, self.week, self.end))
        past_cap = len(self.env['pb.attendance.exception.engine']._get_exceptions(
            cohort[400:], self.week, self.end))
        self.assertGreater(past_cap, 0, "people past the first 400 have days to fix")
        Hub = self.env['pb.time.hub'].with_user(self.officer)
        badge = Hub.get_hub_summary(False, self.week.isoformat(), False)
        self.assertEqual(badge['open_exceptions'], whole, "the tab badge: whole")
        self.assertEqual(badge['truncated'], len(cohort) - 400)
        # the strip on the Exceptions / Import tabs: counted itself, and
        # with the badge's number handed over
        shared = {'department_id': False, 'employee_id': False}
        s = self._path(scope=shared)[1]['exceptions']
        self.assertEqual((s['n'], s['done']), (whole, False))
        s = self._path(scope={**shared, 'fix': {'n': badge['open_exceptions'],
                                                 'first': badge['first_day']}})[1]['exceptions']
        self.assertEqual(s['n'], whole)
        # the Exceptions list: 400 people shown, the rest counted and told
        data = Flow.get_control_data(self.week.isoformat(), self.end.isoformat(), False, False)
        self.assertEqual(data['truncated'], len(cohort) - 400)
        self.assertGreater(data['hidden_open'], 0)
        self.assertEqual(len(data['exceptions']) + data['hidden_open'], whole)
        self.assertLessEqual({x['employee_id'] for x in data['exceptions']},
                             set(cohort[:400].ids), "the list shows the first 400 people")
        # the Hours grid and the strip above it
        grid = self.env['pb.time.review'].with_user(self.officer).get_period_counts(
            self.week.isoformat(), self.end.isoformat(), {}, '', 'all')
        self.assertEqual(grid['fix'], whole)
        s = self._path(scope={'review': True, 'filters': {}, 'search': ''})[1]['exceptions']
        self.assertEqual(s['n'], whole)
        # every one of the first 400 people fixed: still not "All fixed"
        shown = cohort[:400]
        rest = len(self.env['pb.attendance.exception.engine']._get_exceptions(
            cohort - shown, self.week, self.end))
        self.assertGreater(rest, 0)
        for e in shown:
            self._att(e, d)
        s = self._path(scope=shared)[1]['exceptions']
        left = len(self.env['pb.attendance.exception.engine']._get_exceptions(
            cohort, self.week, self.end))
        self.assertEqual(s['n'], left)
        self.assertFalse(s['done'], "never a tick while people past the list still have days to fix")
