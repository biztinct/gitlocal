# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P6 (owner ruling O9): overtime pay rates, the overtime week grid
and the timesheet "holiday" flag follow the PERSON's own country's public
holidays, not every holiday of the company.

Fixture (on top of the S5-B one): the company's two existing schedules are
set to Vietnam; a third one is Indonesia's. A Vietnam holiday sits on the
Vietnam shift schedule (Monday), an Indonesia holiday on the Indonesia one
(Tuesday) and a company-wide one on no schedule (Wednesday). Everybody is on
UTC so a local day is the UTC day.
"""

import json
from datetime import date, datetime, time, timedelta
from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests import tagged

from odoo.addons.pb_time_pay.models.time_pay import PbTimePay

from .common import TimePayCase


def _old_rule(self, emps, d_from, d_to):
    """The behaviour before P6: no per-person holidays (company-wide)."""
    return None


@tagged('post_install', '-at_install', 'timeoff2_p6')
class TestTimeoff2P6(TimePayCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Country = cls.env['res.country'].sudo()
        cls.vn = Country.search([('code', '=', 'VN')], limit=1)
        cls.idn = Country.search([('code', '=', 'ID')], limit=1)
        cls.Grid = cls.env['hr.attendance.weekentry']
        cls.Hub = cls.env['pb.time.hub']
        cls.Holidays = cls.env['pb.holidays'].sudo()
        cls.cal_flex.pb_country_id = cls.vn
        cls.cal_office.pb_country_id = cls.vn
        cls.cal_id = cls.cal_office.copy({'name': 'P6 Indonesia hours'})
        cls.cal_id.write({'pb_country_id': cls.idn.id, 'tz': 'UTC'})
        emp_vals = {
            'name': 'DEMO P6 Indonesia', 'company_id': cls.company.id,
            'tz': 'UTC', 'parent_id': cls.boss.id,
            'department_id': cls.dept.id,
            'resource_calendar_id': cls.cal_id.id}
        if 'payroll_country' in cls.env['hr.employee']._fields:
            emp_vals['payroll_country'] = 'ID'
        cls.idp = cls.env['hr.employee'].sudo().create(emp_vals)
        assert cls.idp.resource_calendar_id == cls.cal_id
        cls.vn_day = cls._row('DEMO P6 Vietnam day', cls.mon, cls.cal_flex)
        cls.id_day = cls._row('DEMO P6 Indonesia day', cls.tue, cls.cal_id)
        cls.all_day = cls._row('DEMO P6 company day', cls.wed, None)
        cls.payroll_user = cls._mk_user('p6_payroll', [
            'hr.group_hr_user', 'om_hr_payroll.group_hr_payroll_manager'])

    @classmethod
    def _row(cls, name, day, calendar):
        """A holiday row with exact UTC times (G14: created far out, then
        written, so the stock create does not shift it)."""
        far = timedelta(days=36500)
        start = datetime.combine(day, time(0, 0))
        end = datetime.combine(day, time(23, 59, 59))
        row = cls.env['resource.calendar.leaves'].sudo().create({
            'name': name, 'company_id': cls.company.id,
            'calendar_id': calendar.id if calendar else False,
            'date_from': start + far, 'date_to': end + far,
            'time_type': 'leave'})
        row.write({'date_from': start, 'date_to': end})
        return row

    def _kinds(self, emp, day, rows):
        return {r['kind'] for r in rows
                if r['employee_id'] == emp.id and r['date'] == day.isoformat()}

    def _cell(self, data, emp, day):
        row = next(r for r in data['rows'] if r['id'] == emp.id)
        return row['cells'][day.isoformat()]['measures']

    # ================================================================ T2
    def test_t2_each_person_reads_their_own_countrys_holidays(self):
        own = self.TP._person_holiday_days(
            self.shifty | self.office | self.idp, self.mon, self.sat)
        self.assertIn(self.mon, own[self.shifty.id], 'Vietnam day, own schedule')
        self.assertIn(self.mon, own[self.office.id],
                      'Vietnam day on another Vietnam schedule counts too')
        self.assertNotIn(self.mon, own[self.idp.id])
        self.assertIn(self.tue, own[self.idp.id])
        self.assertNotIn(self.tue, own[self.shifty.id])
        self.assertNotIn(self.tue, own[self.office.id])
        for emp in (self.shifty, self.office, self.idp):
            self.assertIn(self.wed, own[emp.id], 'a holiday on no schedule is everybody\'s')

    def test_t2_holiday_rate_follows_the_person(self):
        for emp in (self.shifty, self.idp):
            for day in (self.mon, self.tue, self.wed):
                self._punch(emp, day, 8.5, 17)
        rows, late = self.TP._week(self.shifty | self.idp, self.week_start, self.sat)
        # Monday: Vietnam's holiday
        self.assertEqual(self._kinds(self.shifty, self.mon, rows), {'holiday'})
        self.assertNotIn('holiday', self._kinds(self.idp, self.mon, rows))
        # Tuesday: Indonesia's holiday
        self.assertEqual(self._kinds(self.idp, self.tue, rows), {'holiday'})
        self.assertNotIn('holiday', self._kinds(self.shifty, self.tue, rows))
        # Wednesday: on no schedule — both
        self.assertEqual(self._kinds(self.shifty, self.wed, rows), {'holiday'})
        self.assertEqual(self._kinds(self.idp, self.wed, rows), {'holiday'})
        # a normal working day: the Indonesia person can be late on Monday,
        # nobody on their own holiday
        lates = {(r['employee_id'], r['date'], r['kind']) for r in late}
        self.assertIn((self.idp.id, self.mon.isoformat(), 'late'), lates)
        self.assertNotIn((self.idp.id, self.tue.isoformat(), 'late'), lates)
        self.assertNotIn((self.shifty.id, self.mon.isoformat(), 'late'), lates)

    def test_t2_without_the_helper_everything_is_as_before(self):
        self._punch(self.idp, self.mon, 8, 12)
        with patch.object(PbTimePay, '_person_holiday_days', _old_rule):
            rows, _late = self.TP._week(self.idp, self.week_start, self.sat)
        self.assertEqual(self._kinds(self.idp, self.mon, rows), {'holiday'},
                         'company-wide, as before P6')

    # ================================================================ T1
    def test_t1_one_calendar_company_is_exactly_as_before(self):
        """Every person and every holiday on one schedule: the three readers
        answer exactly what they answered before."""
        company = self.env['res.company'].sudo().create({
            'name': 'DEMO P6 One Calendar', 'country_id': self.vn.id})
        cal = company.resource_calendar_id
        cal.sudo().write({'tz': 'Asia/Ho_Chi_Minh'})
        Emp = self.env['hr.employee'].sudo()
        people = Emp.browse()
        for i in range(3):
            people |= Emp.create({
                'name': 'DEMO P6 One %s' % i, 'company_id': company.id,
                'tz': 'Asia/Ho_Chi_Minh', 'resource_calendar_id': cal.id})
        self.assertEqual(set(people.mapped('resource_calendar_id').ids), {cal.id})
        self.Holidays._create_one_row(company, cal, 'DEMO P6 one A', self.mon, self.mon)
        self.Holidays._create_one_row(company, cal, 'DEMO P6 one B', self.wed, self.thu_())
        start = datetime.combine(self.sat, time(0)) - timedelta(hours=7)
        row = self.env['resource.calendar.leaves'].sudo().create({
            'name': 'DEMO P6 one none', 'company_id': company.id,
            'calendar_id': False, 'time_type': 'leave',
            'date_from': start + timedelta(days=36500),
            'date_to': start + timedelta(days=36500, hours=23, minutes=59)})
        row.write({'date_from': start,
                   'date_to': start + timedelta(hours=23, minutes=59)})
        first, last = self.week_start - timedelta(days=7), self.sat + timedelta(days=7)
        # reader 1 (overtime rates): the person's set == the company's set
        old = self.TP._closure_days(company, first, last)[company.id]
        own = self.TP._person_holiday_days(people, first, last)
        self.assertTrue(old)
        for emp in people:
            self.assertEqual(own[emp.id], old)
        # ... and the week itself, with punches on holidays and normal days
        for emp in people:
            for day in (self.mon, self.tue, self.wed, self.sat):
                self._punch(emp, day, 1, 12)
        new_week = self.TP._week(people, self.week_start, self.sat)
        with patch.object(PbTimePay, '_person_holiday_days', _old_rule):
            old_week = self.TP._week(people, self.week_start, self.sat)
        self.assertTrue(new_week[0])
        self.assertEqual(json.dumps(new_week, sort_keys=True, default=str),
                         json.dumps(old_week, sort_keys=True, default=str))
        # reader 2 (the week grid) for that company
        Grid = self.Grid.with_context(allowed_company_ids=[company.id])
        flat = Grid._holidays(first, last)
        per = Grid._holidays_by_employee(people, first, last)
        for emp in people:
            self.assertEqual(per[emp.id], flat)
        # reader 3 (the timesheet flag)
        for emp in people:
            new = self.Hub.sudo().with_context(
                allowed_company_ids=[company.id])._person_week(emp, self.week_start)
            with patch.object(type(self.Grid), '_holidays_by_employee',
                              lambda s, e, a, b: {x.id: s._holidays(a, b) for x in e}):
                old_pw = self.Hub.sudo().with_context(
                    allowed_company_ids=[company.id])._person_week(emp, self.week_start)
            self.assertEqual([d['flags'] for d in new['days']],
                             [d['flags'] for d in old_pw['days']])
        self.assertIn('holiday', next(d['flags'] for d in new['days']
                                      if d['date'] == self.mon.isoformat()))

    def thu_(self):
        return self.mon + timedelta(days=3)

    # ================================================================ T3
    def test_t3_the_grid_offers_holiday_overtime_on_each_persons_own_days(self):
        Grid = self.Grid.with_user(self.manager_user)
        data = Grid.get_week_entries(self.week_start.isoformat(), self.dept.id, False)
        self.assertIn('holiday', self._cell(data, self.shifty, self.mon))
        self.assertNotIn('weekday', self._cell(data, self.shifty, self.mon))
        self.assertNotIn('holiday', self._cell(data, self.idp, self.mon))
        self.assertIn('weekday', self._cell(data, self.idp, self.mon))
        self.assertIn('holiday', self._cell(data, self.idp, self.tue))
        self.assertNotIn('holiday', self._cell(data, self.shifty, self.tue))
        for emp in (self.shifty, self.idp):
            self.assertIn('holiday', self._cell(data, emp, self.wed))
        # the one calm line names the days and counts the people it touches
        self.assertIn("follow each person's country of work", data['holiday_note'])
        self.assertIn('people here', data['holiday_note'])
        # saving follows the same rule, row by row
        res = Grid.save_week_entries({'cells': [
            {'rowId': self.idp.id, 'dayISO': self.mon.isoformat(),
             'measure': 'holiday', 'value': 2},
            {'rowId': self.idp.id, 'dayISO': self.mon.isoformat(),
             'measure': 'weekday', 'value': 2},
            {'rowId': self.shifty.id, 'dayISO': self.mon.isoformat(),
             'measure': 'holiday', 'value': 3},
        ]})['results']
        self.assertEqual([(r['ok'], r['error']) for r in res],
                         [(False, 'notapplicable'), (True, None), (True, None)])
        reqs = self.OT.sudo().search([('employee_id', 'in', (self.idp | self.shifty).ids),
                                      ('date', '=', self.mon)])
        self.assertEqual(sorted((r.employee_id.id, r.overtime_type) for r in reqs),
                         sorted([(self.idp.id, 'weekday'), (self.shifty.id, 'holiday')]))

    def test_t3_no_line_when_nobody_is_touched(self):
        Grid = self.Grid.with_user(self.manager_user)
        data = Grid.get_week_entries(
            (self.week_start - timedelta(days=21)).isoformat(), self.dept.id, False)
        self.assertEqual(data['holiday_note'], '')

    # ================================================================ T4
    def test_t4_the_timesheet_flag_follows_the_person(self):
        Hub = self.Hub.with_user(self.manager_user)
        flags = {}
        for emp in (self.shifty, self.idp):
            week = Hub.get_person_week(emp.id, self.week_start.isoformat())
            flags[emp.id] = {d['date']: d['flags'] for d in week['days']}
        self.assertIn('holiday', flags[self.shifty.id][self.mon.isoformat()])
        self.assertNotIn('holiday', flags[self.idp.id][self.mon.isoformat()])
        self.assertIn('holiday', flags[self.idp.id][self.tue.isoformat()])
        self.assertNotIn('holiday', flags[self.shifty.id][self.tue.isoformat()])
        self.assertIn('holiday', flags[self.idp.id][self.wed.isoformat()])

    # ================================================================ T5
    def _snap_request(self, req):
        req.invalidate_recordset()
        return (req.overtime_type, req.overtime_config_id.id, req.rate_multiplier,
                req.approved_hours, req.bonus_hours, req.actual_hours, req.state,
                str(req.write_date))

    def test_t5_history_does_not_move(self):
        """Public-holiday overtime approved (and paid) on Monday for the
        Indonesia person — a holiday for everyone before P6, a normal day for
        them now — keeps its kind, rule, rate, hours and payslip lines through
        every path that reads the holidays."""
        paid = self._approved(self.idp, self.mon, 3.0, kind='holiday')
        open_one = self.OT.sudo().create({
            'employee_id': self.idp.id, 'date': self.mon, 'overtime_type': 'night',
            'planned_hours': 1.0, 'actual_hours': 1.0, 'reason': 'DEMO P6',
            'company_id': self.company.id})
        self.assertEqual(paid.rate_multiplier, 3.0)
        slip, before_slip = self._paid_slip(self.idp, paid)
        before = self._snap_request(paid)
        before_open = self._snap_request(open_one)
        # punches that, on a normal day, would be late and weekday overtime
        self._punch(self.idp, self.mon, 8.5, 21)
        # 1. the Close (suggestions + late minutes)
        payload = self._payload(self.manager_user)
        mine = [r for r in payload['suggestions']
                if r['employee_id'] == self.idp.id and r['date'] == self.mon.isoformat()]
        self.assertFalse([r for r in mine if r['kind'] in ('weekday', 'weekend', 'holiday')],
                         'the same hours are not offered again as weekday overtime')
        self.assertFalse([r for r in payload['late']
                          if r['employee_id'] == self.idp.id
                          and r['date'] == self.mon.isoformat()],
                         'a day paid as a holiday is a holiday for lateness too')
        # 2. the week grid: shown, locked, and nothing can be added on top
        Grid = self.Grid.with_user(self.manager_user)
        data = Grid.get_week_entries(self.week_start.isoformat(), self.dept.id, False)
        cell = self._cell(data, self.idp, self.mon)
        self.assertEqual(cell['holiday']['request_id'], paid.id)
        self.assertFalse(cell['holiday']['editable'])
        self.assertFalse(cell['weekday']['editable'])
        res = Grid.save_week_entries({'cells': [
            {'rowId': self.idp.id, 'dayISO': self.mon.isoformat(),
             'measure': 'weekday', 'value': 4}]})['results']
        self.assertEqual((res[0]['ok'], res[0]['error']), (False, 'locked'))
        # 3. the timesheet person week
        self.Hub.with_user(self.manager_user).get_person_week(
            self.idp.id, self.week_start.isoformat())
        # 4. the stored rule and rate, recomputed on purpose
        for req in (paid, open_one):
            self.env.add_to_compute(req._fields['overtime_config_id'], req)
        (paid | open_one).flush_recordset()
        # 5. the payslip, recomputed while it is still a draft elsewhere
        self.assertEqual(self._snap_request(paid), before)
        self.assertEqual(self._snap_request(open_one), before_open)
        self.assertEqual(self._slip_snapshot(slip), before_slip)
        self.assertFalse(self.OT.sudo().search_count([
            ('employee_id', '=', self.idp.id), ('date', '=', self.mon),
            ('overtime_type', '=', 'weekday')]))

    def test_t5_a_draft_payslip_still_pays_the_holiday_rate(self):
        """The payslip reads the stored kind, never the holidays: a draft
        recomputed after P6 still carries the hours as public-holiday
        overtime."""
        paid = self._approved(self.idp, self.mon, 3.0, kind='holiday')
        cfg = self._scheme()
        slip = self._make_slip(self.idp, cfg)
        slip.compute_sheet()
        inputs = json.loads(slip.formula_input_values or '{}')
        self.assertEqual(inputs.get('OTHRS300'), 3.0)
        self.assertEqual(paid.overtime_type, 'holiday')

    # payslip fixture (the S5-B T20 way)
    def _scheme(self):
        category = self.env['hr.salary.rule.category'].search([], limit=1)
        cfg = self.env['hr.formula.config'].sudo().create({
            'name': 'DEMO P6 scheme', 'code': 'P6SCHEME', 'cycle_type': 'end_cycle',
            'country_code': 'VN', 'company_id': self.company.id, 'state': 'active'})
        seq = 1
        for label, code in (('Basic', 'BASIC'), ('OT holiday', 'OTHRS300')):
            self.env['hr.formula.rule'].sudo().create({
                'config_id': cfg.id, 'name': label, 'code': code,
                'column_type': 'input', 'sequence': seq, 'default_value': 0.0,
                'value_kind': 'money', 'net_role': 'earning',
                'appears_on_payslip': True, 'category_id': category.id})
            seq += 1
        self.env['hr.formula.rule'].sudo().create({
            'config_id': cfg.id, 'name': 'Holiday OT pay', 'code': 'PSIXOTPAY',
            'column_type': 'formula', 'sequence': 20, 'default_value': 0.0,
            'value_kind': 'money', 'net_role': 'earning', 'appears_on_payslip': True,
            'category_id': category.id, 'excel_formula': '=OTHRS300*3000'})
        return cfg

    def _make_slip(self, emp, cfg):
        first = self.mon.replace(day=1)
        last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        contract = self.env['hr.contract'].sudo().create({
            'name': 'DEMO P6 contract', 'employee_id': emp.id,
            'company_id': self.company.id, 'wage': 10_000_000.0,
            'state': 'open', 'date_start': first - timedelta(days=60)})
        return self.env['hr.payslip'].sudo().create({
            'name': 'DEMO P6 slip', 'employee_id': emp.id,
            'contract_id': contract.id, 'date_from': first, 'date_to': last,
            'company_id': self.company.id, 'formula_config_id': cfg.id,
            'calculation_method': 'formula'})

    def _slip_snapshot(self, slip):
        slip.invalidate_recordset()
        return (slip.state, slip.formula_input_values, slip.formula_computed_values,
                sorted((l.code, l.amount) for l in slip.line_ids))

    def _paid_slip(self, emp, req):
        slip = self._make_slip(emp, self._scheme())
        slip.compute_sheet()
        self.assertEqual(json.loads(slip.formula_input_values or '{}').get('OTHRS300'),
                         req.approved_hours)
        slip.sudo().write({'state': 'done'})
        return slip, self._slip_snapshot(slip)

    # ================================================================ T7
    def test_t7_who_is_affected(self):
        self._approved(self.idp, self.mon, 3.0, kind='holiday')
        self.OT.sudo().create({
            'employee_id': self.idp.id, 'date': self.mon, 'overtime_type': 'holiday',
            'planned_hours': 2.0, 'actual_hours': 2.0, 'reason': 'DEMO P6',
            'company_id': self.company.id})
        TO = self.env['pb.timeoff'].with_user(self.payroll_user).with_context(
            allowed_company_ids=[self.company.id])
        got = TO.overtime_holiday_impact(self.week_start.isoformat(), self.sat.isoformat())
        country = self.idp.pb_leave_country_id
        line = next(r for r in got['rows']
                    if r['company_id'] == self.company.id
                    and r['country_code'] == (country.code or ''))
        monday = next(d for d in line['dates'] if d['date'] == self.mon.isoformat())
        self.assertGreaterEqual(monday['people'], 1)
        self.assertEqual(monday['open_entries'], 1)
        self.assertEqual(monday['open_hours'], 2.0)
        self.assertEqual(monday['approved_entries'], 1)
        self.assertEqual(monday['approved_hours'], 3.0)
        self.assertEqual(monday['name'], 'DEMO P6 Vietnam day')
        # Tuesday (Indonesia's) stops being a holiday for the Vietnam people
        tuesday_people = sum(d['people'] for r in got['rows']
                             if r['company_id'] == self.company.id
                             for d in r['dates'] if d['date'] == self.tue.isoformat())
        self.assertGreaterEqual(tuesday_people, 3)
        # Wednesday (on no schedule) is nobody's loss
        self.assertFalse([d for r in got['rows'] for d in r['dates']
                          if d['date'] == self.wed.isoformat()])
        # hours, never money
        text = json.dumps(got)
        for word in ('wage', 'money', 'amount', 'salary'):
            self.assertNotIn(word, text)
        # the gate: pay rights only
        with self.assertRaises(AccessError):
            self.env['pb.timeoff'].with_user(self.officer_user).overtime_holiday_impact()
        with self.assertRaises(AccessError):
            self.env['pb.timeoff'].with_user(self.manager_user).overtime_holiday_impact()

    # ================================================================ T10
    def test_t10_new_words_in_both_languages_and_no_brand(self):
        import os
        import re
        import polib
        from odoo.modules.module import get_module_path
        words = {
            'pb_time_pay': [
                "Entered when this day was a public holiday for everyone. "
                "It keeps its rate; change it on the overtime request.",
                "Public-holiday overtime is already on file for this person on this day.",
                "Public holidays follow each person's country of work. "
                "Not a holiday for 1 person here: %(days)s.",
                "Public holidays follow each person's country of work. "
                "Not a holiday for %(count)s people here: %(days)s.",
            ],
            'pb_timeoff': [
                "Only people who can see pay can see who is affected.",
                "The end date is before the start date.",
                "Choose at most two years at a time.",
                "No country set",
            ],
        }
        for module, ids in words.items():
            for lang in ('vi_VN', 'id_ID'):
                po = polib.pofile(os.path.join(get_module_path(module), 'i18n', '%s.po' % lang))
                have = {e.msgid: e.msgstr for e in po if e.msgstr}
                for msgid in ids:
                    self.assertIn(msgid, have, '%s %s: %s' % (module, lang, msgid))
                    self.assertNotIn('odoo', have[msgid].lower())
        files = [('pb_time_pay', 'models/weekentry.py'), ('pb_time_pay', 'models/time_pay.py'),
                 ('pb_timeoff', 'models/holiday_people.py'),
                 ('pb_hr_workforce', 'static/src/xml/attendance_weekgrid.xml')]
        for module, rel in files:
            with open(os.path.join(get_module_path(module), rel), encoding='utf-8') as fh:
                text = fh.read()
            for s in re.findall(r'_\(\s*((?:"[^"]*"\s*)+)', text):
                self.assertNotRegex(s.lower(), r'odoo|rize|sudima')
