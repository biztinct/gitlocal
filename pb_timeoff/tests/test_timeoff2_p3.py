# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P3 — the Leave calendar (handover §5: T1–T5, T7) and the items
carried from P2 (§3b: A15, A17).

T6 (foreign suites) and T8 (performance) are reported in
TIMEOFF2_P3_REPORT.md; T9/T10 are the browser checks. A16 (the employee
page's language) lives in pb_ess_workforce, which owns that page.
"""
import math
import re
from datetime import date, datetime, time, timedelta
from pathlib import Path
from unittest.mock import patch

import polib
import pytz

from odoo.exceptions import AccessError, UserError
from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged

from odoo.addons.pb_timeoff.models import timeoff_calendar
from odoo.addons.pb_timeoff.models.hr_leave_approval import ENGINE_APPLY

ROOT = Path(__file__).resolve().parents[1]
BANNED = re.compile(r'(?i)odoo')
TZ = 'Asia/Ho_Chi_Minh'


def _attendance(days):
    out = []
    for d in days:
        out.append((0, 0, {'name': 'AM %s' % d, 'dayofweek': str(d), 'hour_from': 8, 'hour_to': 12,
                           'day_period': 'morning'}))
        out.append((0, 0, {'name': 'PM %s' % d, 'dayofweek': str(d), 'hour_from': 13, 'hour_to': 17,
                           'day_period': 'afternoon'}))
    return out


@tagged('post_install', '-at_install', 'timeoff2')
class TestTimeoff2P3(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ref = cls.env.ref
        cls.vn, cls.sg = ref('base.vn'), ref('base.sg')
        Company = cls.env['res.company']
        cls.company = Company.create({'name': 'TF2P3 Co', 'country_id': cls.vn.id})
        cls.other = Company.create({'name': 'TF2P3 Other Co', 'country_id': cls.sg.id})
        Cal = cls.env['resource.calendar'].sudo()
        cls.cal = Cal.create({'name': 'TF2P3 Mon-Fri', 'company_id': cls.company.id, 'tz': TZ,
                              'attendance_ids': _attendance(range(5))})
        cls.cal6 = Cal.create({'name': 'TF2P3 Mon-Sat', 'company_id': cls.company.id, 'tz': TZ,
                               'attendance_ids': _attendance(range(6))})
        cls.company.resource_calendar_id = cls.cal
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def user(login, groups, companies):
            return Users.create({
                'name': login.split('@')[0].replace('.', ' ').title(), 'login': login,
                'email': login, 'company_id': companies[0].id, 'tz': TZ,
                'company_ids': [(6, 0, [c.id for c in companies])],
                'group_ids': [(6, 0, [ref(g).id for g in groups])]})

        cls.officer = user('tf2p3.officer@example.invalid',
                           ['base.group_user', 'hr_holidays.group_hr_holidays_user'], [cls.company])
        cls.plain = user('tf2p3.plain@example.invalid', ['base.group_user'], [cls.company])
        cls.boss = user('tf2p3.boss@example.invalid',
                        ['base.group_user', 'hr_holidays.group_hr_holidays_responsible'], [cls.company])
        cls.portal = user('tf2p3.portal@example.invalid', ['base.group_portal'], [cls.company])
        cls.TO = cls._facade(cls.officer, cls.company)

        Kind = cls.env['hr.leave.type'].sudo()
        cls.annual = Kind.create({'name': 'TF2P3 Annual', 'company_id': cls.company.id,
                                  'requires_allocation': False, 'leave_validation_type': 'hr',
                                  'color': 10})
        cls.sick = Kind.create({'name': 'TF2P3 Sick', 'company_id': cls.company.id,
                                'requires_allocation': False, 'leave_validation_type': 'hr', 'color': 1})
        cls.mgr_kind = Kind.create({'name': 'TF2P3 Manager decides', 'company_id': cls.company.id,
                                    'requires_allocation': False, 'leave_validation_type': 'manager'})
        cls.sg_kind = Kind.create({'name': 'TF2P3 SG', 'company_id': cls.other.id,
                                   'requires_allocation': False, 'leave_validation_type': 'hr'})

        Dept = cls.env['hr.department'].sudo()
        cls.dept = Dept.create({'name': 'TF2P3 Team', 'company_id': cls.company.id})
        cls.dept2 = Dept.create({'name': 'TF2P3 Elsewhere', 'company_id': cls.company.id})
        Emp = cls.env['hr.employee'].sudo()
        has_payroll = 'payroll_country' in Emp._fields

        def emp(name, cal=None, dept=None, company=None, user_id=False, country='VN'):
            company = company or cls.company
            vals = {'name': name, 'company_id': company.id, 'tz': TZ,
                    'department_id': (dept or cls.dept).id,
                    'resource_calendar_id': (cal or cls.cal).id if company == cls.company
                    else company.resource_calendar_id.id}
            if user_id:
                vals['user_id'] = user_id
            if has_payroll and country:
                vals['payroll_country'] = country
            return Emp.create(vals)

        cls.alice = emp('TF2P3 Alice')
        cls.bruno = emp('TF2P3 Bruno', cal=cls.cal6)
        cls.carla = emp('TF2P3 Carla', user_id=cls.plain.id)
        cls.dmitri = emp('TF2P3 Dmitri', dept=cls.dept2)
        cls.dmitri.leave_manager_id = cls.boss
        cls.fillers = Emp.browse([emp('TF2P3 Zz Filler %02d' % i).id for i in range(9)])
        cls.zed = emp('TF2P3 Zed', company=cls.other, country='SG')

        # a month well ahead; Monday of its second week, its Wednesday a
        # holiday on the Mon-Fri calendar only (created BEFORE any leave:
        # a holiday write re-counts that company's leave, ledger G3)
        ahead = (date.today().replace(day=1) + timedelta(days=75)).replace(day=1)
        cls.first = ahead
        cls.month = ahead.strftime('%Y-%m')
        cls.mon = ahead + timedelta(days=(7 - ahead.weekday()) % 7 + 7)
        cls.wed = cls.mon + timedelta(days=2)
        cls.sat = cls.mon + timedelta(days=5)
        z = pytz.timezone(TZ)

        def utc(d, t):
            return z.localize(datetime.combine(d, t)).astimezone(pytz.utc).replace(tzinfo=None)
        hol = cls.env['resource.calendar.leaves'].sudo().create({
            'name': 'TF2P3 Founders Day', 'calendar_id': cls.cal.id, 'company_id': cls.company.id,
            'date_from': utc(cls.wed, time(0, 0)), 'date_to': utc(cls.wed, time(23, 59, 59)),
            'time_type': 'leave'})
        hol.write({'date_from': utc(cls.wed, time(0, 0)), 'date_to': utc(cls.wed, time(23, 59, 59))})
        cls._route(cls.company, False)

        # Alice: approved Mon..Fri (Wed is her holiday). Bruno: waiting
        # Mon..Sat (his calendar works Saturdays). Carla: refused. Dmitri:
        # approved. Zed (another company): approved.
        cls.l_alice = cls._leave(cls.alice, cls.annual, cls.mon, cls.mon + timedelta(days=4), 'validate')
        cls.l_bruno = cls._leave(cls.bruno, cls.sick, cls.mon, cls.sat, 'confirm')
        cls.l_carla = cls._leave(cls.carla, cls.annual, cls.mon, cls.mon, 'refuse')
        cls.l_carla_ok = cls._leave(cls.carla, cls.annual, cls.mon + timedelta(days=7),
                                    cls.mon + timedelta(days=7), 'validate')
        cls.l_dmitri = cls._leave(cls.dmitri, cls.sick, cls.mon + timedelta(days=1),
                                  cls.mon + timedelta(days=1), 'validate')
        cls.l_dmitri_wait = cls._leave(cls.dmitri, cls.sick, cls.mon + timedelta(days=8),
                                       cls.mon + timedelta(days=8), 'confirm')
        cls.l_zed = cls._leave(cls.zed, cls.sg_kind, cls.mon, cls.mon, 'validate')
        # across the end of the month (last working days -> first of the next)
        nxt = (ahead + timedelta(days=32)).replace(day=1)
        cls.next_month = nxt.strftime('%Y-%m')
        last = nxt - timedelta(days=1)
        while last.weekday() >= 5:
            last -= timedelta(days=1)
        start_next = nxt
        while start_next.weekday() >= 5:
            start_next += timedelta(days=1)
        cls.l_cross = cls._leave(cls.fillers[0], cls.annual, last, start_next, 'validate')
        cls.last_day, cls.next_first = last, start_next

    # ------------------------------------------------------------ helpers
    @classmethod
    def _route(cls, company, on):
        process = cls.env['biz.approval.process']._by_key('leave')
        Binding = cls.env['biz.approval.binding'].sudo().with_context(active_test=False)
        rows = Binding.search([('company_id', '=', company.id), ('process_id', '=', process.id)])
        if on and not rows:
            cls.env['hr.leave'].sudo()._approval_seed_default(company)
        else:
            rows.write({'active': bool(on)})

    @classmethod
    def _facade(cls, user, company, companies=None):
        cos = companies or company
        return cls.env['pb.timeoff'].with_user(user).with_context(
            allowed_company_ids=cos.ids).with_company(company)

    @classmethod
    def _leave(cls, emp, kind, start, end, state='confirm'):
        lv = cls.env['hr.leave'].sudo().with_company(emp.company_id).with_context(
            leave_skip_state_check=True, mail_create_nolog=True).create({
                'employee_id': emp.id, 'holiday_status_id': kind.id,
                'request_date_from': start, 'request_date_to': end, 'name': 'TF2P3'})
        if state != lv.state:
            lv.with_context(**{ENGINE_APPLY: True}).write({'state': state})
        return lv

    def _day(self, payload, d):
        return next(x for x in payload['days'] if x['date'] == d.isoformat())

    def _names(self, payload, d):
        day = self._day(payload, d)
        return [payload['leaves'][str(i)]['name'] for i in day['leave_ids']]

    # ============================================================== T1 month
    def test_t1_month_shows_approved_and_waiting_not_refused(self):
        res = self.TO.get_calendar_month(None, self.month)
        self.assertEqual(res['month'], self.month)
        shown = set(res['leaves'])
        self.assertIn(str(self.l_alice.id), shown)
        self.assertIn(str(self.l_bruno.id), shown)
        self.assertNotIn(str(self.l_carla.id), shown)
        self.assertNotIn(str(self.l_zed.id), shown, 'another company is never shown')
        self.assertEqual(res['leaves'][str(self.l_alice.id)]['state'], 'approved')
        self.assertEqual(res['leaves'][str(self.l_bruno.id)]['state'], 'waiting')
        # Alice is not drawn on her holiday; Bruno (another calendar) is
        self.assertNotIn('TF2P3 Alice', self._names(res, self.wed))
        self.assertIn('TF2P3 Bruno', self._names(res, self.wed))
        self.assertIn('TF2P3 Alice', self._names(res, self.mon))
        # the holiday label, once
        hols = self._day(res, self.wed)['holidays']
        self.assertEqual([h['name'] for h in hols], ['TF2P3 Founders Day'])
        # a weekend inside a request is not a day of it; Bruno's Saturday is
        self.assertIn('TF2P3 Bruno', self._names(res, self.sat))
        self.assertNotIn('TF2P3 Alice', self._names(res, self.sat))
        # the kinds in the key are the kinds shown
        self.assertEqual({k['name'] for k in res['kinds_used']}, {'TF2P3 Annual', 'TF2P3 Sick'})

    def test_t1_a_leave_across_the_month_end_is_in_both_months(self):
        one = self.TO.get_calendar_month(None, self.month)
        two = self.TO.get_calendar_month(None, self.next_month)
        self.assertIn(str(self.l_cross.id), one['leaves'])
        self.assertIn(str(self.l_cross.id), two['leaves'])
        self.assertIn(self.l_cross.id, self._day(one, self.last_day)['leave_ids'])
        self.assertIn(self.l_cross.id, self._day(two, self.next_first)['leave_ids'])

    def test_t1_scope_narrows_and_the_cap_says_so(self):
        res = self.TO.get_calendar_month({'department_id': self.dept2.id}, self.month)
        self.assertEqual({v['name'] for v in res['leaves'].values()}, {'TF2P3 Dmitri'})
        res = self.TO.get_calendar_month({'q': 'Bruno'}, self.month)
        self.assertEqual({v['name'] for v in res['leaves'].values()}, {'TF2P3 Bruno'})
        self.assertFalse(res['truncated'])
        with patch.object(timeoff_calendar, '_MONTH_SCAN', 2):
            capped = self.TO.get_calendar_month(None, self.month)
        self.assertTrue(capped['truncated'])
        self.assertLessEqual(len(capped['leaves']), 2)
        # the Calendar door has its own cap (1000) and says so too
        with patch.object(timeoff_calendar, '_MONTH_CAP', 1):
            door = self.TO.get_calendar_month_public(self.month)
        self.assertTrue(door['truncated'])

    def test_t1_a_busy_day_sends_three_names_and_the_rest_on_demand(self):
        day = self.mon + timedelta(days=28)
        while day.weekday() >= 5:
            day += timedelta(days=1)
        for emp in self.fillers[1:6]:
            self._leave(emp, self.annual, day, day, 'validate')
        res = self.TO.get_calendar_month(None, day.strftime('%Y-%m'))
        cell = self._day(res, day)
        self.assertEqual(cell['count'], 5)
        self.assertEqual(len(cell['leave_ids']), 3)
        for i in cell['leave_ids']:
            self.assertIn(str(i), res['leaves'])
        more = self.TO.get_calendar_day(None, day.isoformat())
        self.assertEqual(len(more['leaves']), 5)
        self.assertEqual([r['id'] for r in more['leaves']][:3], cell['leave_ids'])
        self.assertEqual(self.TO.get_calendar_day({'q': 'Filler 02'}, day.isoformat())['leaves'][0]['name'],
                         'TF2P3 Zz Filler 02')

    def test_t1_outsiders_are_refused(self):
        with self.assertRaises(AccessError):
            self._facade(self.plain, self.company).get_calendar_month(None, self.month)
        with self.assertRaises(AccessError):
            self._facade(self.plain, self.company).get_calendar_people(None, self.month)
        with self.assertRaises(AccessError):
            self._facade(self.plain, self.company).get_calendar_heatmap(None, self.month)
        with self.assertRaises(AccessError):
            self._facade(self.plain, self.company).get_calendar_day(None, self.mon.isoformat())

    # ============================================================== T2 people
    def _people(self, **kw):
        kw.setdefault('limit', 50)
        return self.TO.get_calendar_people(None, self.month, **kw)

    def _row(self, res, emp):
        return next(r for r in res['rows'] if r['employee']['id'] == emp.id)

    def test_t2_holiday_and_working_days_follow_each_persons_calendar(self):
        places = self.env['pb.timeoff'].sudo()._cal_emp_calendars([self.alice.id, self.bruno.id])
        self.assertEqual(places[self.alice.id][0], self.cal.id)
        self.assertEqual(places[self.bruno.id][0], self.cal6.id)
        res = self._people()
        a, b = self._row(res, self.alice), self._row(res, self.bruno)
        wed, sat, sun = self.wed.isoformat(), self.sat.isoformat(), (self.sat + timedelta(days=1)).isoformat()
        self.assertEqual(a['cells'][wed]['holiday']['name'], 'TF2P3 Founders Day')
        self.assertIn('leave', b['cells'][wed], 'no holiday on the Mon-Sat calendar')
        self.assertEqual(b['cells'][wed]['leave']['state'], 'waiting')
        self.assertTrue(a['cells'][sat].get('off'), 'Saturday is not a working day for Alice')
        self.assertIn('leave', b['cells'][sat], 'Bruno works Saturdays')
        self.assertTrue(b['cells'][sun].get('off'))
        self.assertEqual(a['cells'][self.mon.isoformat()]['leave']['state'], 'approved')
        # a free working day is an empty cell (press to apply)
        free = (self.mon + timedelta(days=14)).isoformat()
        self.assertEqual(a['cells'].get(free, {}), {})
        # nobody from another company, nobody refused
        self.assertNotIn(self.zed.id, [r['employee']['id'] for r in res['rows']])
        carla = self._row(res, self.carla)
        self.assertNotIn('leave', carla['cells'].get(self.mon.isoformat(), {}))

    def test_t2_counts_cover_every_page_and_the_limit_rule(self):
        full = self._people()
        paged = self._people(limit=1)
        self.assertEqual(full['counts'], paged['counts'])
        self.assertEqual(len(paged['rows']), 1)
        self.assertEqual(full['total'], paged['total'])
        people = full['people']
        self.assertEqual(full['limit_per_day'], max(3, math.ceil(people * 0.25)))
        # Monday: Alice and Bruno off (and nobody else)
        self.assertEqual(full['counts'][self.mon.isoformat()], 2)
        # Wednesday: Alice's holiday is not a day off for the count
        self.assertEqual(full['counts'][self.wed.isoformat()], 1)
        self.assertEqual(full['people_off'], 5)   # Alice, Bruno, Carla, Dmitri, the filler

    def test_t2_paging_and_only_the_people_off(self):
        first = self._people(limit=2)
        second = self._people(limit=2, offset=2)
        names = [r['employee']['name'] for r in first['rows'] + second['rows']]
        self.assertEqual(names, sorted(names))
        self.assertEqual(len(set(names)), 4)
        off = self._people(only_off=True)
        self.assertEqual(off['total'], 5)
        self.assertEqual({r['employee']['name'] for r in off['rows']},
                         {'TF2P3 Alice', 'TF2P3 Bruno', 'TF2P3 Carla', 'TF2P3 Dmitri', 'TF2P3 Zz Filler 00'})

    def test_t2_query_count_does_not_grow_with_the_page(self):
        def queries(limit):
            self.env.invalidate_all()
            n = self.env.cr.sql_log_count
            self._people(limit=limit)
            return self.env.cr.sql_log_count - n
        small, big = queries(2), queries(13)
        self.assertLessEqual(big, small + 3, (small, big))

    # ============================================================== T3 the Calendar door
    def test_t3_a_plain_employee_sees_approved_leave_and_own_kind(self):
        TO = self._facade(self.plain, self.company)
        res = TO.get_calendar_month_public(self.month)
        rows = {int(k): v for k, v in res['leaves'].items()}
        self.assertIn(self.l_carla_ok.id, rows)
        self.assertEqual(rows[self.l_carla_ok.id]['kind'], 'TF2P3 Annual', 'own kind is shown')
        self.assertNotIn(self.l_carla.id, rows, 'refused never shown')
        self.assertNotIn(self.l_bruno.id, rows, 'waiting never shown on the Calendar door')
        self.assertNotIn(self.l_zed.id, rows, 'another company is invisible')
        # whatever stock lets a plain employee see of colleagues never names the kind
        for lid, row in rows.items():
            if lid != self.l_carla_ok.id:
                self.assertEqual(row['kind'], 'Time off')
        self.assertTrue(all(r['state'] == 'approved' for r in rows.values()))
        self.assertIn('can_open', res)

    def test_t3_a_leave_manager_sees_the_team_kinds(self):
        TO = self._facade(self.boss, self.company)
        rows = {int(k): v for k, v in TO.get_calendar_month_public(self.month)['leaves'].items()}
        self.assertIn(self.l_dmitri.id, rows)
        self.assertEqual(rows[self.l_dmitri.id]['kind'], 'TF2P3 Sick')
        self.assertNotIn(self.l_dmitri_wait.id, rows)

    def test_t3_an_officer_sees_every_kind_but_only_approved(self):
        rows = {int(k): v for k, v in self.TO.get_calendar_month_public(self.month)['leaves'].items()}
        self.assertEqual(rows[self.l_alice.id]['kind'], 'TF2P3 Annual')
        self.assertNotIn(self.l_bruno.id, rows)

    def test_t3_portal_is_refused(self):
        with self.assertRaises(AccessError):
            self.env['pb.timeoff'].with_user(self.portal).get_calendar_month_public(self.month)

    # ============================================================== T4 heatmap
    def test_t4_heatmap_without_scope_is_the_old_heatmap(self):
        su = self.TO.sudo()
        first, last = su._month_bounds(self.month)
        res = self.TO.get_calendar_heatmap(None, self.month)
        self.assertEqual(res['heatmap'], su._heatmap(first, last))
        self.assertEqual(res['heatmap'], self.TO.get_overview(self.month)['heatmap'])
        narrowed = self.TO.get_calendar_heatmap({'department_id': self.dept2.id}, self.month)
        self.assertEqual([r['department'] for r in narrowed['heatmap']['rows']], ['TF2P3 Elsewhere'])
        # Overview asked without it gets an empty one; its numbers are unchanged
        ov = self.TO.get_overview(self.month, None, with_heatmap=False)
        self.assertEqual(ov['heatmap']['rows'], [])
        self.assertEqual(ov['kpis'], self.TO.get_overview(self.month)['kpis'])

    # ============================================================== T5 registry seam
    def test_t5_the_category_literal_matches_the_calendar_area(self):
        mine = (ROOT / 'static' / 'src' / 'js' / 'leave_month.js').read_text()
        m = re.search(r'export const LEAVE_MONTH_VIEW = "([^"]+)"', mine)
        self.assertTrue(m)
        self.assertIn('registry.category(LEAVE_MONTH_VIEW).add("default"', mine)
        hiring = get_module_path('pb_hiring')
        if not hiring:
            self.skipTest('the Calendar area is not in this addons path')
        theirs = Path(hiring, 'static', 'src', 'js', 'shared_calendar.js').read_text()
        self.assertIn('const LEAVE_MONTH_VIEW = "%s"' % m.group(1), theirs)
        manifest = (ROOT / '__manifest__.py').read_text()
        self.assertNotIn("'pb_hiring'", manifest, 'no dependency on the Calendar area (ruling A9)')

    # ============================================================== A15 batches
    def test_a15_approve_several_in_batches_and_stop(self):
        # 25 single working days, one request each (weekdays only: a request
        # on a day the person does not work cannot be approved)
        days, d = [], self.mon + timedelta(days=21)
        while len(days) < 25:
            if d.weekday() < 5:
                days.append(d)
            d += timedelta(days=1)
        reqs = [self._leave(self.fillers[1 + (i % 8)], self.annual, d, d, 'confirm')
                for i, d in enumerate(days)]
        ids = [r.id for r in reqs]
        # the screen sends ten at a time; "Stop" after the first batch
        rows = self.TO.act_many(ids[:10])
        self.assertTrue(all(r['ok'] for r in rows), rows)
        self.assertEqual(set(r.state for r in reqs[:10]), {'validate'})
        self.assertEqual(set(r.state for r in reqs[10:]), {'confirm'}, '15 left as they were')
        # carrying on: two more calls finish the 25
        for i in (10, 20):
            self.assertTrue(all(r['ok'] for r in self.TO.act_many(ids[i:i + 10])))
        self.assertEqual(set(r.state for r in reqs), {'validate'})
        js = (ROOT / 'static' / 'src' / 'js' / 'pb_timeoff.js').read_text()
        self.assertIn('export const BULK_BATCH = 10;', js)
        self.assertIn('ids.slice(i, i + BULK_BATCH)', js)
        self.assertIn('if (this.state.bulkStop) { break; }', js)

    # ============================================================== A17 a routed request
    def _routed_pair(self):
        self._route(self.company, True)
        other_boss = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'TF2P3 Other Boss', 'login': 'tf2p3.otherboss@example.invalid',
            'company_id': self.company.id, 'company_ids': [(6, 0, self.company.ids)],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        theirs = self.env['hr.employee'].sudo().create({
            'name': 'TF2P3 Not Mine', 'company_id': self.company.id, 'department_id': self.dept2.id,
            'leave_manager_id': other_boss.id, 'resource_calendar_id': self.cal.id})
        day = self.mon + timedelta(days=15)
        leave = self.env['hr.leave'].sudo().with_company(self.company).create({
            'employee_id': theirs.id, 'holiday_status_id': self.mgr_kind.id,
            'request_date_from': day, 'request_date_to': day, 'name': 'TF2P3'})
        self.assertTrue(leave.approval_request_id)
        return leave

    def test_a17_one_press_on_someone_elses_step_says_who(self):
        leave = self._routed_pair()
        with self.assertRaises(UserError) as ctx:
            self.TO.act(leave.id, 'approve')
        self.assertEqual(ctx.exception.args[0],
                         'This request is waiting for TF2P3 Other Boss, not for you.')
        self.assertNotIn('top-secret', ctx.exception.args[0])
        with self.assertRaises(UserError) as ctx:
            self.TO.act(leave.id, 'refuse', note='No')
        self.assertIn('not for you', ctx.exception.args[0])
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'confirm')
        # several at once says the same
        row = self.TO.act_many([leave.id])[0]
        self.assertEqual(row['error'], 'This request is waiting for TF2P3 Other Boss, not for you.')

    def test_a17_a_name_the_officer_may_not_read_is_someone_else(self):
        leave = self._routed_pair()
        self.assertEqual(self.TO._pb_waiting_for(leave),
                         'This request is waiting for TF2P3 Other Boss, not for you.')
        # only the sentence helper is made unable to read the name
        Users = type(self.env['res.users'])
        with patch.object(Users, 'check_access', side_effect=AccessError('no')):
            said = self.TO._pb_waiting_for(leave)
        self.assertEqual(said, 'This request is waiting for someone else, not for you.')

    # ============================================================== T7 words
    def test_t7_new_words_in_both_languages(self):
        catalogs = {n: polib.pofile(str(ROOT / 'i18n' / n)) for n in ('vi_VN.po', 'id_ID.po')}
        sources = ''.join((ROOT / rel).read_text() for rel in (
            'models/timeoff_calendar.py', 'models/timeoff_request.py', 'static/src/js/pb_timeoff.js',
            'static/src/js/leave_month.js', 'static/src/js/timeoff_calendar.js',
            'static/src/xml/pb_timeoff.xml', 'static/src/xml/leave_month.xml',
            'static/src/xml/timeoff_calendar.xml'))
        words = [
            'Leave calendar', 'Month', 'By person', 'By department', 'Who is off', 'People off',
            'Approved employee leave', 'No leave matches these dates and filters.',
            # TIMEOFF2 P4 (ruling A19): holidays go by country now, so the key says so
            'Striped = waiting for approval', "H = holiday in that person's country",
            'Press an empty day to apply for that person', 'Press a name to open that person',
            '+%s more', 'Off this month', 'Apply for %(who)s on %(day)s',
            'The leave calendar could not be loaded', 'Time off',
            'This request is waiting for %s, not for you.',
            'This request is waiting for someone else, not for you.',
            '%(done)s of %(total)s approved…', 'Stop',
            'Stopped. %s requests were not touched and are still ticked.',
        ]
        for word in words:
            self.assertIn(word, sources, word)
            for name, cat in catalogs.items():
                entry = cat.find(word)
                self.assertTrue(entry and entry.msgstr.strip(), '%s: %s' % (name, word))
                self.assertNotRegex(entry.msgstr, BANNED)

    def test_t7_no_tenant_name_and_no_odoo_in_new_files(self):
        for rel in ('models/timeoff_calendar.py', 'static/src/js/leave_month.js',
                    'static/src/js/timeoff_calendar.js', 'static/src/xml/leave_month.xml',
                    'static/src/xml/timeoff_calendar.xml', 'static/src/scss/leave_month.scss',
                    'static/src/scss/timeoff_calendar.scss', 'tests/test_timeoff2_p3.py'):
            text = (ROOT / rel).read_text()
            self.assertNotRegex(text, r'(?i)\brize\b', rel)
            if rel.endswith('.xml'):
                self.assertNotRegex(text, BANNED, rel)
