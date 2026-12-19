# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P1 — tabs, the shared line, one ledger method, Balances by
country, the person panel and the download (handover §7, T2–T9, T11).

T1 (byte-equal old outputs) and T12 (performance) run against a seeded local
copy and are reported in TIMEOFF2_P1_REPORT.md; T10 and T13 are the foreign
pins and the browser check.
"""
import base64
import io
import re
from datetime import date, timedelta
from pathlib import Path

import polib

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.pb_timeoff.models.hr_leave_approval import ENGINE_APPLY

ROOT = Path(__file__).resolve().parents[1]
BANNED = re.compile(r'(?i)odoo')


def _weekday_back(d, days):
    d = d - timedelta(days=days)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def _weekday_ahead(d, days):
    d = d + timedelta(days=days)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


@tagged('post_install', '-at_install', 'timeoff2')
class TestTimeoff2P1(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ref = cls.env.ref
        cls.today = date.today()
        cls.vn, cls.idn, cls.sg = ref('base.vn'), ref('base.id'), ref('base.sg')
        Company = cls.env['res.company']
        cls.company = Company.create({'name': 'TF2 Co', 'country_id': cls.vn.id})
        cls.other = Company.create({'name': 'TF2 Other Co', 'country_id': cls.sg.id})
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def user(login, groups, companies):
            return Users.create({
                'name': login.split('@')[0].replace('.', ' ').title(), 'login': login,
                'email': login, 'company_id': companies[0].id,
                'company_ids': [(6, 0, [c.id for c in companies])],
                'group_ids': [(6, 0, [ref(g).id for g in groups])]})

        cls.officer = user('tf2.officer@example.invalid',
                           ['base.group_user', 'hr_holidays.group_hr_holidays_user'],
                           [cls.company, cls.other])
        cls.plain = user('tf2.plain@example.invalid', ['base.group_user'], [cls.company])
        cls.payroll = user('tf2.payroll@example.invalid',
                           ['base.group_user', 'om_hr_payroll.group_hr_payroll_manager'],
                           [cls.company])
        cls.TO = cls._facade(cls.officer, cls.company)

        Kind = cls.env['hr.leave.type'].sudo()

        def kind(name, seq, country=None, **kw):
            vals = {'name': name, 'company_id': cls.company.id, 'requires_allocation': True,
                    'request_unit': 'day', 'leave_validation_type': 'hr',
                    'allocation_validation_type': 'hr', 'sequence': seq}
            vals.update(kw)
            k = Kind.create(vals)
            k.write({'country_id': False, 'pb_policy_country_id': country.id if country else False})
            return k

        cls.annual = kind('TF2 Annual', 1, cls.vn, pb_carry_cap_days=5)
        cls.sick = kind('TF2 Sick', 2, cls.vn)
        cls.shared = kind('TF2 Shared', 50)              # every country
        cls.hours = kind('TF2 Hours', 60, cls.vn, request_unit='hour')
        cls.unpaid = kind('TF2 Unpaid', 70, cls.vn, requires_allocation=False)
        cls.id_annual = kind('TF2 ID Annual', 1, cls.idn)

        Emp = cls.env['hr.employee'].sudo()
        cls.has_payroll = 'payroll_country' in Emp._fields

        def emp(name, country=None, company=None):
            vals = {'name': name, 'company_id': (company or cls.company).id}
            if country and cls.has_payroll:
                vals['payroll_country'] = country
            return Emp.create(vals)

        # Alice: plain, past + future + waiting leave
        cls.alice = emp('TF2 Alice', 'VN')
        # Bob: expired allocation with part used, low on annual
        cls.bob = emp('TF2 Bob', 'VN')
        # Cara: Indonesia
        cls.cara = emp('TF2 Cara', 'ID')
        # Dan: no payroll country → the company's (VN); nothing taken
        cls.dan = emp('TF2 Dan')
        # Eve: second approval + refused + a future-dated allocation + expiring soon
        cls.eve = emp('TF2 Eve', 'VN')
        # Zed: another company, Singapore
        cls.zed = emp('TF2 Zed', 'SG', company=cls.other)

        t = cls.today
        long_ago = t - timedelta(days=200)
        cls.past = _weekday_back(t, 20)
        cls.fut = _weekday_ahead(t, 21)
        cls.fut2 = _weekday_ahead(cls.fut, 3)
        # ---- Alice: 14 given, 1 taken, 1 booked, 1 waiting; shared kind 3
        cls._alloc(cls.alice, cls.annual, 14, long_ago)
        cls._alloc(cls.alice, cls.shared, 3, long_ago)
        cls._alloc(cls.alice, cls.hours, 2, long_ago)
        cls._leave(cls.alice, cls.annual, cls.past, cls.past, 'validate')
        cls._leave(cls.alice, cls.annual, cls.fut, cls.fut, 'validate')
        cls._leave(cls.alice, cls.annual, cls.fut2, cls.fut2, 'confirm')
        cls.unpaid_day = _weekday_back(t, 9)
        cls._leave(cls.alice, cls.unpaid, cls.unpaid_day, cls.unpaid_day, 'validate')
        # ---- Bob: A ran out 40 days ago, 2 days of it used; B = 2 days now
        cls._alloc(cls.bob, cls.annual, 5, t - timedelta(days=400), t - timedelta(days=40))
        d1 = _weekday_back(t, 60)
        d2 = _weekday_back(d1, 1)
        cls._leave(cls.bob, cls.annual, d1, d1, 'validate')
        cls._leave(cls.bob, cls.annual, d2, d2, 'validate')
        cls._alloc(cls.bob, cls.annual, 2, t - timedelta(days=30))
        # ---- Cara: Indonesian kind only
        cls._alloc(cls.cara, cls.id_annual, 12, long_ago)
        # ---- Dan: given, nothing taken
        cls._alloc(cls.dan, cls.annual, 10, long_ago)
        # ---- Eve: expiring within 90 days, future-dated grant, second approval, refused
        cls._alloc(cls.eve, cls.annual, 6, long_ago, t + timedelta(days=45))
        cls._alloc(cls.eve, cls.annual, 4, t + timedelta(days=60))
        e1 = _weekday_back(t, 15)
        cls._leave(cls.eve, cls.annual, e1, e1, 'validate')
        cls._leave(cls.eve, cls.annual, cls.fut, cls.fut, 'validate1')
        cls._leave(cls.eve, cls.annual, cls.fut2, cls.fut2, 'refuse')
        cls._alloc(cls.eve, cls.sick, 5, long_ago)
        # who took something THIS calendar year (dates are relative to today)
        y = t.year
        cls.took = {n for n, days in (('TF2 Alice', (cls.past, cls.unpaid_day)),
                                      ('TF2 Bob', (d1, d2)), ('TF2 Eve', (e1,)))
                    if any(d.year == y for d in days)}
        cls.unpaid_this_year = cls.unpaid_day.year == y
        cls.people = cls.alice | cls.bob | cls.cara | cls.dan | cls.eve

    # ------------------------------------------------------------ helpers
    @classmethod
    def _facade(cls, user, company, companies=None):
        cos = companies or company
        return cls.env['pb.timeoff'].with_user(user).with_context(
            allowed_company_ids=cos.ids).with_company(company)

    @classmethod
    def _alloc(cls, emp, kind, days, date_from, date_to=False):
        a = cls.env['hr.leave.allocation'].sudo().create({
            'name': 'TF2 grant', 'employee_id': emp.id, 'holiday_status_id': kind.id,
            'number_of_days': days, 'allocation_type': 'regular',
            'date_from': date_from, 'date_to': date_to})
        if a.state != 'validate':
            a.action_approve()
        return a

    @classmethod
    def _leave(cls, emp, kind, start, end, state='confirm'):
        lv = cls.env['hr.leave'].sudo().with_context(
            leave_skip_state_check=True, mail_create_nolog=True).create({
                'employee_id': emp.id, 'holiday_status_id': kind.id,
                'request_date_from': start, 'request_date_to': end, 'name': 'TF2'})
        if state != lv.state:
            lv.with_context(**{ENGINE_APPLY: True}).write({'state': state})
        return lv

    def _ledger(self, emps=None, kinds=None, **kw):
        emps = emps or self.people
        kinds = kinds or (self.annual | self.sick | self.shared | self.hours | self.unpaid | self.id_annual)
        return self.env['pb.timeoff'].sudo()._pb_ledger_numbers(emps.ids, kinds.ids, **kw)

    def _tab(self, country='VN', **kw):
        return self.TO.get_balances_tab(scope={'country': country}, **kw)

    def _names(self, data):
        return [r['employee']['name'] for r in data['rows']]

    # ============================================================== T2 ledger
    def test_t2_ledger_splits_the_old_numbers(self):
        old = self.env['pb.timeoff'].sudo()._pb_balance_numbers(
            self.people.ids, (self.annual | self.sick | self.shared | self.hours | self.id_annual).ids)
        led = self._ledger()
        for key, b in old.items():
            n = led[key]
            self.assertAlmostEqual(n['left'], b['balance'], places=3, msg=key)
            self.assertAlmostEqual(n['taken'] + n['booked'], b['taken'], places=3, msg=key)
            self.assertAlmostEqual(n['given'] - n['taken'] - n['booked'], n['left'], places=3, msg=key)
        a = led[(self.alice.id, self.annual.id)]
        self.assertEqual((a['given'], a['taken'], a['booked'], a['waiting'], a['left'], a['left_if_waiting']),
                         (14.0, 1.0, 1.0, 1.0, 12.0, 11.0), 'past, future, waiting split')
        b = led[(self.bob.id, self.annual.id)]
        self.assertEqual((b['given'], b['taken'], b['booked'], b['left']), (2.0, 0.0, 0.0, 2.0),
                         'the part that ran out and the days taken from it are gone')
        e = led[(self.eve.id, self.annual.id)]
        self.assertEqual(e['given'], 10.0, 'a future-dated allocation counts, like the old board')
        self.assertEqual(e['waiting'], 1.0, 'second approval is waiting; refused is ignored')
        self.assertEqual((e['taken'], e['booked'], e['left']), (1.0, 0.0, 9.0))
        u = led[(self.alice.id, self.unpaid.id)]
        self.assertIsNone(u['given'])
        self.assertIsNone(u['left'])
        self.assertEqual(u['taken'], 1.0 if self.unpaid_this_year else 0.0,
                         'a kind without allocation: this year taken')
        h = led[(self.alice.id, self.hours.id)]
        self.assertEqual(h['unit'], 'hour')
        self.assertEqual(h['given'], 2.0)
        self.assertAlmostEqual(h['given'] - h['taken'] - h['booked'], h['left'], places=3)
        self.assertNotIn((self.cara.id, self.annual.id), led, 'nothing for a pair with nothing')

    def test_t2_ledger_matches_the_old_board_pages(self):
        """B3: for every (employee, kind) on the first three pages of the old
        board, left == balance and taken + booked == taken."""
        TO = self.env['pb.timeoff'].sudo().with_context(
            allowed_company_ids=self.company.ids).with_company(self.company)
        checked = 0
        for page in range(3):
            board = TO._balances(page)
            if not board['rows']:
                break
            type_ids = [t['id'] for t in board['types']]
            emp_ids = [r['id'] for r in board['rows']]
            led = TO._pb_ledger_numbers(emp_ids, type_ids)
            for row in board['rows']:
                for tid, cell in row['cells'].items():
                    n = led.get((row['id'], int(tid)))
                    if not n:
                        self.assertEqual(cell['balance'], 0.0)
                        self.assertEqual(cell['taken'], 0.0)
                        continue
                    checked += 1
                    self.assertAlmostEqual(n['left'], cell['balance'], places=2)
                    self.assertAlmostEqual(n['taken'] + n['booked'], cell['taken'], places=2)
        self.assertGreater(checked, 3)

    def test_t2_expiry_is_read_from_stock(self):
        led = self._ledger(self.eve, self.annual, with_expiry=True)
        exp = led[(self.eve.id, self.annual.id)]['expiring']
        self.assertTrue(exp, 'six days end in 45 days')
        self.assertEqual(exp['date'], str(self.today + timedelta(days=45)))
        self.assertGreater(exp['days'], 0)
        none = self._ledger(self.dan, self.annual, with_expiry=True)
        self.assertFalse(none[(self.dan.id, self.annual.id)]['expiring'], 'no end date, no expiry')

    # ============================================================== T3 country field
    def test_t3_country_of_work_three_branches_and_recompute(self):
        TO = self.env['pb.timeoff'].sudo()
        for e in self.people | self.zed:
            self.assertEqual(e.pb_leave_country_id.code or '', TO._emp_country(e), e.name)
        if self.has_payroll:
            self.assertEqual(self.alice.pb_leave_country_id, self.vn, 'payroll country')
            self.assertEqual(self.cara.pb_leave_country_id, self.idn)
            self.alice.payroll_country = 'SG'
            self.assertEqual(self.alice.pb_leave_country_id, self.sg, 'recomputed on payroll country')
            self.assertEqual(self.alice._pb_leave_country_source(), 'payroll')
        self.assertEqual(self.dan.pb_leave_country_id, self.vn, 'company country')
        self.assertEqual(self.dan._pb_leave_country_source(), 'company')
        self.company.country_id = self.idn
        self.assertEqual(self.dan.pb_leave_country_id, self.idn, 'recomputed on the company country')
        policy = self.env['pb.leave.policy.edition'].sudo().create({
            'name': 'TF2 policy', 'company_id': self.company.id, 'country_id': self.sg.id,
            'effective_from': date(self.today.year, 1, 1), 'source_reference': 'TF2'})
        self.dan.sudo().pb_leave_policy_id = policy
        self.assertEqual(self.dan.pb_leave_country_id, self.sg, 'the policy country wins')
        self.assertEqual(self.dan._pb_leave_country_source(), 'policy')
        policy.country_id = self.vn
        self.assertEqual(self.dan.pb_leave_country_id, self.vn, 'recomputed on the policy')
        for e in self.people | self.zed:
            self.assertEqual(e.pb_leave_country_id.code or '', TO._emp_country(e), e.name)

    # ============================================================== T4 scope
    def test_t4_scope_lists_countries_with_people_in_these_companies(self):
        info = self.TO.get_scope()
        codes = {c['code']: c for c in info['countries']}
        self.assertIn('VN', codes)
        self.assertNotIn('SG', codes, 'the other company is not selected')
        self.assertEqual(codes['VN']['people'], 4 if self.has_payroll else 5)
        self.assertEqual(codes['VN']['kinds'], 5 if self.unpaid_this_year else 4,
                         'annual, sick, hours, the used shared kind, unpaid (when taken this year)')
        both = self._facade(self.officer, self.company, self.company | self.other).get_scope()
        self.assertIn('SG', {c['code'] for c in both['countries']}, 'both companies: Singapore too')
        self.assertTrue(info['flags']['can_change_balance'])
        self.assertFalse(info['flags']['can_see_money'])

    # ============================================================== T5 balances
    def test_t5_types_follow_the_country(self):
        vn = self._tab('VN')
        names = [t['name'] for t in vn['types']]
        want = ['TF2 Annual', 'TF2 Sick', 'TF2 Shared', 'TF2 Hours'] + (
            ['TF2 Unpaid'] if self.unpaid_this_year else [])
        self.assertEqual(names, want, 'allocation kinds first (sequence), then the not-counted kind')
        self.assertNotIn('TF2 ID Annual', names)
        self.assertEqual([t['counted'] for t in vn['types']], [True] * 4 + [False] * (len(want) - 4))
        idn = self._tab('ID')
        id_names = [t['name'] for t in idn['types']]
        self.assertEqual(id_names[0], 'TF2 ID Annual')
        self.assertNotIn('TF2 Shared', id_names,
                         'a kind for every country that nobody there holds is left out')
        self.assertNotIn('TF2 Annual', id_names, "another country's kind is left out")
        self.assertEqual(self._names(idn), ['TF2 Cara'] if self.has_payroll else [])

    def test_t5_all_country_returns_no_grid(self):
        data = self.TO.get_balances_tab(scope={'country': ''})
        self.assertEqual(data, {'needs_country': True})

    def test_t5_chips_return_exactly_the_fixture_people(self):
        vn = ['TF2 Alice', 'TF2 Bob', 'TF2 Dan', 'TF2 Eve'] if self.has_payroll else None
        if not vn:
            self.skipTest('needs the payroll country field')
        base = self._tab('VN')
        self.assertEqual(self._names(base), vn)
        expect = {
            'low': ['TF2 Bob'],                       # 2 left of 2
            'waiting': ['TF2 Alice', 'TF2 Eve'],      # confirm / second approval
            'expiring': ['TF2 Eve'],                  # ends in 45 days
            'above_warning': ['TF2 Alice', 'TF2 Dan', 'TF2 Eve'],   # left >= 5
            'none': [n for n in vn if n not in self.took],   # nothing approved this year
        }
        for chip, names in expect.items():
            data = self._tab('VN', chip=chip)
            self.assertEqual(self._names(data), names, chip)
            self.assertEqual(base['chips'][chip], len(names), chip)

    def test_t5_totals_sort_and_paging(self):
        if not self.has_payroll:
            self.skipTest('needs the payroll country field')
        full = self._tab('VN', limit=200)
        for t in full['types']:
            left = sum((r['cells'][t['id']]['left'] or 0) for r in full['rows'])
            taken = sum((r['cells'][t['id']]['taken'] or 0) for r in full['rows'])
            if t['counted']:
                self.assertAlmostEqual(full['totals'][t['id']]['left'], left, places=2)
            self.assertAlmostEqual(full['totals'][t['id']]['taken'], taken, places=2)
        p1 = self._tab('VN', limit=2)
        p2 = self._tab('VN', limit=2, offset=2)
        self.assertEqual(self._names(p1) + self._names(p2), self._names(full))
        self.assertEqual(p1['totals'], full['totals'], 'totals are over every page')
        self.assertEqual(p1['total'], 4)
        least = self._names(self._tab('VN', sort='least'))
        most = self._names(self._tab('VN', sort='most'))
        self.assertEqual(least[0], 'TF2 Bob')
        self.assertEqual(most[0], 'TF2 Alice')
        self.assertEqual([s['key'] for s in full['sorts']], ['name', 'least', 'most'])
        self.assertIn('TF2 Annual', full['sorts'][1]['label'])

    def test_t5_scope_department_and_search(self):
        if not self.has_payroll:
            self.skipTest('needs the payroll country field')
        dept = self.env['hr.department'].sudo().create({'name': 'TF2 Ops', 'company_id': self.company.id})
        self.alice.department_id = dept
        data = self.TO.get_balances_tab(scope={'country': 'VN', 'department_id': dept.id})
        self.assertEqual(self._names(data), ['TF2 Alice'])
        data = self.TO.get_balances_tab(scope={'country': 'VN', 'q': 'eve'})
        self.assertEqual(self._names(data), ['TF2 Eve'])

    def test_t5_hour_kinds_are_shown_in_hours(self):
        if not self.has_payroll:
            self.skipTest('needs the payroll country field')
        data = self._tab('VN', limit=200)
        row = [r for r in data['rows'] if r['employee']['name'] == 'TF2 Alice'][0]
        cell = row['cells'][self.hours.id]
        self.assertEqual(cell['unit'], 'hour')
        per_day = self.alice.resource_calendar_id.hours_per_day or 8.0
        self.assertAlmostEqual(cell['given'], 2 * per_day, places=1)

    # ============================================================== T6 overview
    def test_t6_kpis_and_queue_without_scope_are_unchanged(self):
        self.assertEqual(self.TO.get_kpis(), self.TO.get_kpis(scope=None))
        a = self.TO.get_queue_page({'status': ['confirm', 'validate1']})
        b = self.TO.get_queue_page({'status': ['confirm', 'validate1']}, scope=None)
        self.assertEqual([c['id'] for c in a['cards']], [c['id'] for c in b['cards']])
        self.assertEqual(a['total'], 2)

    def test_t6_a_scope_narrows(self):
        q = self.TO.get_queue_page({'status': ['confirm', 'validate1']}, scope={'q': 'alice'})
        self.assertEqual([c['employee']['name'] for c in q['cards']], ['TF2 Alice'])
        self.assertEqual(self.TO.get_kpis(scope={'q': 'alice'})['pending'], 1)
        self.assertEqual(self.TO.get_kpis(scope={'country': 'ID'})['pending'], 0)
        counts = self.TO.with_context(pbf_ctx={'scope': {'q': 'eve'}}).pbf_counts(
            {'status': ['confirm', 'validate1']}, None)
        self.assertEqual(counts['matched'], 1, 'the panel counts follow the line')
        ov = self.TO.get_overview(scope={'country': 'VN'})
        self.assertNotIn('balances', ov)
        self.assertIn('heatmap', ov)

    # ============================================================== T7 person panel
    def test_t7_the_record_ends_at_left(self):
        TO = self.TO
        for emp in self.people:
            panel = TO.get_person_panel(emp.id)
            for card in panel['cards']:
                if not card['counted'] or card['unit'] == 'hour':
                    continue
                p = TO.get_person_panel(emp.id, type_id=card['id'])
                rows = p['record']['rows']
                self.assertTrue(rows, (emp.name, card['name']))
                self.assertAlmostEqual(rows[-1]['run'], card['left'], places=2, msg=(emp.name, card['name']))
                self.assertFalse(p['record']['earlier'], (emp.name, card['name']))
        bob = TO.get_person_panel(self.bob.id, type_id=self.annual.id)
        whats = [r['what'] for r in bob['record']['rows']]
        self.assertIn('Days not used in time', whats)

    def test_t7_projection(self):
        p = self.TO.get_person_panel(self.alice.id, type_id=self.annual.id,
                                     on_date=str(self.fut + timedelta(days=1)))
        steps = p['projection']['steps']
        self.assertEqual(steps[0]['days'], 13.0, 'today: given 14 − taken 1')
        self.assertTrue(any(s['what'].startswith('Booked') and s['days'] == -1.0 for s in steps))
        self.assertEqual(p['projection']['total'], 12.0)
        self.assertEqual(p['projection']['waiting'], 1.0)
        nxt = date(self.today.year + 1, 1, 15)
        if nxt <= self.today + timedelta(days=360):
            p = self.TO.get_person_panel(self.dan.id, type_id=self.annual.id, on_date=str(nxt))
            self.assertTrue(p['projection']['unknown'], 'a kind given by hand: next year is not known')
        if self.unpaid_this_year:
            u = self.TO.get_person_panel(self.alice.id, type_id=self.unpaid.id)
            self.assertEqual(u['type_id'], self.unpaid.id)
            self.assertFalse(u['projection']['counted'])
        if self.has_payroll:
            self.assertFalse(self.TO.get_person_panel(self.alice.id)['country']['from_company'])
        d = self.TO.get_person_panel(self.dan.id)
        self.assertTrue(d['country']['from_company'])

    def test_t7_another_company_is_refused(self):
        with self.assertRaises(AccessError):
            self.TO.get_person_panel(self.zed.id)
        with self.assertRaises(UserError):
            self.TO.get_person_panel(0)

    # ============================================================== T8 access
    def test_t8_outsiders_are_refused_everywhere(self):
        TO = self._facade(self.plain, self.company)
        calls = [
            lambda: TO.get_scope(),
            lambda: TO.get_overview(),
            lambda: TO.get_balances_tab(scope={'country': 'VN'}),
            lambda: TO.get_person_panel(self.alice.id),
            lambda: TO.download_balances(scope={'country': 'VN'}),
            lambda: TO.get_kpis(scope={'country': 'VN'}),
            lambda: TO.get_queue_page({}, scope={'country': 'VN'}),
        ]
        for call in calls:
            with self.assertRaises(AccessError):
                call()

    def test_t8_payroll_manager_reads(self):
        TO = self._facade(self.payroll, self.company)
        self.assertTrue(TO.get_scope()['countries'])
        self.assertTrue(TO.get_scope()['flags']['can_see_money'])
        self.assertIn('rows', TO.get_balances_tab(scope={'country': 'VN'}))
        self.assertTrue(TO.get_person_panel(self.alice.id)['cards'])

    # ============================================================== T9 download
    def test_t9_download(self):
        import openpyxl
        self.dan.sudo().name = '=SUM(1,1)'
        res = self.TO.download_balances(scope={'country': 'VN'})
        self.assertTrue(res['ok'])
        self.assertTrue(res['filename'].startswith('leave-balances-vn-'))
        wb = openpyxl.load_workbook(io.BytesIO(base64.b64decode(res['file_b64'])))
        ws = wb.active
        head = [c.value for c in ws[1]]
        self.assertEqual(head[:3], ['Employee', 'Department', 'Country of work'])
        self.assertIn('TF2 Annual · Given', head)
        self.assertIn('TF2 Annual · Left', head)
        self.assertIn('TF2 Unpaid · Taken', head)
        self.assertNotIn('TF2 Unpaid · Left', head)
        names = [r[0].value for r in ws.iter_rows(min_row=2)]
        if self.has_payroll:
            self.assertIn('=SUM(1,1)', names)
        for row in ws.iter_rows(min_row=2):
            if row[0].value == '=SUM(1,1)':
                self.assertEqual(row[0].data_type, 's', 'stored as text, never a formula')
        text = ' '.join(str(c.value) for r in ws.iter_rows() for c in r if c.value is not None)
        self.assertNotRegex(text, BANNED)
        props = wb.properties
        self.assertNotRegex(' '.join(str(getattr(props, k, '') or '') for k in
                                     ('creator', 'title', 'lastModifiedBy', 'description')), BANNED)
        none = self.TO.download_balances(scope={'country': ''})
        self.assertFalse(none['ok'])

    # ============================================================== T11 words
    def test_t11_new_words_in_both_languages(self):
        catalogs = {n: polib.pofile(str(ROOT / 'i18n' / n)) for n in ('vi_VN.po', 'id_ID.po')}
        sources = {
            'python': (ROOT / 'models' / 'timeoff_tabs.py').read_text(),
            'js': (ROOT / 'static' / 'src' / 'js' / 'timeoff_tabs.js').read_text()
            + (ROOT / 'static' / 'src' / 'js' / 'pb_timeoff.js').read_text(),
            'xml': (ROOT / 'static' / 'src' / 'xml' / 'timeoff_tabs.xml').read_text()
            + (ROOT / 'static' / 'src' / 'xml' / 'pb_timeoff.xml').read_text(),
        }
        words = [
            'Overview', 'Balances', 'Country of work', 'All departments', 'Find a person',
            'Leave balances', 'Days left', 'Days taken', 'Everyone', '2 days or less left',
            'Has a request waiting', 'Has days that expire', 'Above the carry-over warning',
            'Nothing taken this year', 'Nobody matches', 'Balance on a date',
            'Later changes are not shown for this kind of leave.',
            'Earlier changes (no dated record)', 'Days not used in time',
            'Today, after leave already taken', 'Left on %s', 'Leave record · %s',
            'Works in %s, so only the kinds of leave for that country apply.',
            '%s more would go if the waiting request is approved.',
            'Showing %(a)s–%(b)s of %(n)s', 'Least %s left', 'Most %s left',
            'No kinds of leave are set up for %s', 'Country taken from the company.',
        ]
        joined = '\n'.join(sources.values())
        for msg in words:
            self.assertIn(msg, joined, msg)
            self.assertNotRegex(msg, BANNED)
            for name, cat in catalogs.items():
                entry = cat.find(msg)
                self.assertIsNotNone(entry, (name, msg))
                self.assertTrue(entry.msgstr, (name, msg))
                self.assertNotRegex(entry.msgstr, BANNED, (name, msg))
                for ph in re.findall(r'%\(\w+\)s|%s', msg):
                    self.assertIn(ph, entry.msgstr, (name, msg))

    def test_t11_no_tenant_name_and_no_odoo_in_new_files(self):
        for rel in ('models/timeoff_tabs.py', 'static/src/js/timeoff_tabs.js',
                    'static/src/xml/timeoff_tabs.xml', 'static/src/scss/timeoff_tabs.scss'):
            text = (ROOT / rel).read_text()
            self.assertNotRegex(text, r'(?i)\brize\b', rel)
            if rel.endswith('.xml'):
                self.assertNotRegex(text, BANNED, rel)
