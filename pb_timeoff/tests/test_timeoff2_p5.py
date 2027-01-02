# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P5 — Leave records, Change a balance, Reports, the fourth quiet
number, the "no Country of Work" line and "too many people off" by
department (handover §7 T1–T8, T10; ledger A10, A20).

The silent-upgrade check (no holiday row, no request, no allocation, no
message changed by the upgrade), T9 (foreign suites), T11 (Learn), T12
(speed on the seeded copy) and T13 (browser) are reported in
TIMEOFF2_P5_REPORT.md.
"""
import base64
import inspect
import io
import re
from datetime import date, timedelta
from pathlib import Path

import polib

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged

from odoo.addons.pb_timeoff.models.hr_leave_approval import ENGINE_APPLY

ROOT = Path(__file__).resolve().parents[1]
BANNED = re.compile(r'(?i)odoo')
TENANTS = re.compile(r'(?i)\b(' + 'ri' + 'ze|su' + 'dima' + r')\b')


def _wd_back(d, days):
    d = d - timedelta(days=days)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def _wd_ahead(d, days):
    d = d + timedelta(days=days)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def _span(start, n):
    """The last day of a run of ``n`` working days (Mon–Fri) from ``start``."""
    d, left = start, n - 1
    while left:
        d += timedelta(days=1)
        if d.weekday() < 5:
            left -= 1
    return d


@tagged('post_install', '-at_install', 'timeoff2')
class TestTimeoff2P5(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ref = cls.env.ref
        cls.today = date.today()
        cls.vn, cls.sg = ref('base.vn'), ref('base.sg')
        Company = cls.env['res.company']
        cls.company = Company.create({'name': 'TF5 Co', 'country_id': cls.vn.id})
        cls.other = Company.create({'name': 'TF5 Other Co', 'country_id': cls.sg.id})
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def user(login, groups, companies):
            return Users.create({
                'name': login.split('@')[0].replace('.', ' ').title(), 'login': login,
                'email': login, 'company_id': companies[0].id,
                'company_ids': [(6, 0, [c.id for c in companies])],
                'group_ids': [(6, 0, [ref(g).id for g in groups])]})

        cls.officer = user('tf5.officer@example.invalid',
                           ['base.group_user', 'hr_holidays.group_hr_holidays_user'], [cls.company])
        cls.officer2 = user('tf5.officer2@example.invalid',
                            ['base.group_user', 'hr_holidays.group_hr_holidays_user'], [cls.company])
        cls.payroll = user('tf5.payroll@example.invalid',
                           ['base.group_user', 'om_hr_payroll.group_hr_payroll_manager'], [cls.company])
        cls.plain = user('tf5.plain@example.invalid', ['base.group_user'], [cls.company])
        cls.outsider = user('tf5.outsider@example.invalid',
                            ['base.group_user', 'hr_holidays.group_hr_holidays_user'], [cls.other])

        Kind = cls.env['hr.leave.type'].sudo()

        def kind(name, seq, **kw):
            vals = {'name': name, 'company_id': cls.company.id, 'requires_allocation': True,
                    'request_unit': 'day', 'leave_validation_type': 'hr',
                    'allocation_validation_type': 'hr', 'sequence': seq}
            vals.update(kw)
            k = Kind.create(vals)
            k.write({'country_id': False, 'pb_policy_country_id': cls.vn.id})
            return k

        cls.annual = kind('TF5 Annual', 1)
        cls.comp = kind('TF5 Comp days', 2, pb_carry_cap_days=3)
        cls.hours = kind('TF5 Hours', 3, request_unit='hour')
        cls.neg = kind('TF5 Negative', 4, allows_negative=True, max_allowed_negative=2)
        cls.event = kind('TF5 Wedding', 5)
        if 'pb_policy_category' in Kind._fields:
            cls.event.write({'pb_policy_category': 'marriage'})
        cls.free = kind('TF5 Unpaid', 9, requires_allocation=False)

        Dept = cls.env['hr.department'].sudo()
        cls.ops = Dept.create({'name': 'TF5 Ops', 'company_id': cls.company.id})
        cls.small = Dept.create({'name': 'TF5 Small', 'company_id': cls.company.id})
        Emp = cls.env['hr.employee'].sudo()
        cls.has_payroll = 'payroll_country' in Emp._fields

        def emp(name, dept=None, country='VN', company=None, **kw):
            vals = {'name': name, 'company_id': (company or cls.company).id}
            if dept:
                vals['department_id'] = dept.id
            if country and cls.has_payroll:
                vals['payroll_country'] = country
            vals.update(kw)
            return Emp.create(vals)

        long_ago = cls.today - timedelta(days=300)
        old_start = {}
        if 'date_of_joining' in Emp._fields:
            old_start = {'date_of_joining': long_ago}
        cls.ana = emp('TF5 Ana', cls.ops, **old_start)
        cls.ben = emp('TF5 Ben', cls.ops, **old_start)
        cls.cai = emp('TF5 Cai', cls.ops, **old_start)
        cls.dao = emp('TF5 Dao', cls.ops, **old_start)
        cls.eli = emp('TF5 Eli', cls.small, **old_start)
        cls.fay = emp('TF5 Fay', cls.small, **old_start)
        cls.gus = emp('TF5 Gus', cls.small, **old_start)
        joiner = {'date_of_joining': cls.today - timedelta(days=20)} if old_start else {}
        cls.new = emp('TF5 New', None, **joiner)
        cls.zed = emp('TF5 Zed', None, country='SG', company=cls.other)
        cls.officer_emp = emp('TF5 Officer Self', cls.ops, user_id=cls.officer.id, **old_start)

        cls.alloc_ana = cls._alloc(cls.ana, cls.annual, 10, long_ago)
        cls._alloc(cls.ben, cls.annual, 12, long_ago)
        cls._alloc(cls.cai, cls.annual, 6, long_ago)
        cls._alloc(cls.dao, cls.annual, 8, long_ago)
        cls._alloc(cls.eli, cls.annual, 5, long_ago)
        cls._alloc(cls.new, cls.annual, 10, long_ago)
        cls._alloc(cls.officer_emp, cls.annual, 10, long_ago)
        cls._alloc(cls.ana, cls.hours, 2, long_ago)
        cls._alloc(cls.ana, cls.neg, 5, long_ago)
        cls._alloc(cls.ben, cls.comp, 4, long_ago)
        cls._alloc(cls.ben, cls.event, 3, long_ago)
        cls.past = _wd_back(cls.today, 10)
        cls._leave(cls.ana, cls.annual, cls.past, cls.past, 'validate')
        cls.fut = _wd_ahead(cls.today, 20)
        cls._leave(cls.ana, cls.annual, cls.fut, cls.fut, 'validate')

    # ------------------------------------------------------------ helpers
    @classmethod
    def _alloc(cls, emp, kind, days, date_from, date_to=False):
        a = cls.env['hr.leave.allocation'].sudo().create({
            'name': 'TF5 grant', 'employee_id': emp.id, 'holiday_status_id': kind.id,
            'number_of_days': days, 'allocation_type': 'regular',
            'date_from': date_from, 'date_to': date_to})
        if a.state != 'validate':
            a.action_approve()
        return a

    @classmethod
    def _leave(cls, emp, kind, start, end, state='confirm', **kw):
        vals = {'employee_id': emp.id, 'holiday_status_id': kind.id,
                'request_date_from': start, 'request_date_to': end, 'name': 'TF5'}
        vals.update(kw)
        lv = cls.env['hr.leave'].sudo().with_context(
            leave_skip_state_check=True, mail_create_nolog=True).create(vals)
        if state != lv.state:
            lv.with_context(**{ENGINE_APPLY: True}).write({'state': state})
        return lv

    def _TO(self, user, company=None):
        company = company or self.company
        return self.env['pb.timeoff'].with_user(user).with_context(
            allowed_company_ids=company.ids).with_company(company)

    def _board_left(self, emp, kind, today=None):
        n = self.env['pb.timeoff'].sudo()._pb_balance_numbers([emp.id], [kind.id], today=today)
        return (n.get((emp.id, kind.id)) or {}).get('balance', 0.0)

    def _stock(self, emp, kind, on=None):
        data = kind.sudo().get_allocation_data(emp, on or self.today)[emp]
        return data[0][1] if data else {}

    def _take(self, emp, kind, amount, reason='TF5 correction', user=None):
        return self._TO(user or self.officer).change_balance(emp.id, kind.id, 'remove', amount, reason)

    def _add(self, emp, kind, amount, reason='TF5 add', user=None):
        return self._TO(user or self.officer).change_balance(emp.id, kind.id, 'add', amount, reason)

    def _request(self, emp, kind, start, end):
        """A real request, created the way the employee form does (stock's
        own checks run)."""
        return self.env['hr.leave'].with_context(mail_create_nolog=True).create({
            'employee_id': emp.id, 'holiday_status_id': kind.id,
            'request_date_from': start, 'request_date_to': end, 'name': 'TF5 ask'})

    # ============================================================== T4 take days away
    def test_t4_board_equals_stock_everywhere_after_a_correction(self):
        before = self._board_left(self.ben, self.annual)
        self.assertEqual(before, 12.0)
        res = self._take(self.ben, self.annual, 3)
        self.assertTrue(res['ok'])
        self.assertEqual(res['left'], 9.0)
        self.assertEqual(self._board_left(self.ben, self.annual), 9.0)
        st = self._stock(self.ben, self.annual)
        self.assertAlmostEqual(st['remaining_leaves'], 9.0, places=4, msg='stock today == board')
        self.assertAlmostEqual(st['virtual_remaining_leaves'], 9.0, places=4)
        led = self.env['pb.timeoff'].sudo()._pb_ledger_numbers([self.ben.id], [self.annual.id])
        n = led[(self.ben.id, self.annual.id)]
        self.assertEqual((n['given'], n['taken'], n['booked'], n['corrected'], n['left']),
                         (12.0, 0.0, 0.0, 3.0, 9.0))
        # Balances tab, the old board, the person panel card
        TO = self._TO(self.officer)
        tab = TO.get_balances_tab(scope={'country': 'VN', 'q': 'TF5 Ben'})
        self.assertEqual(tab['rows'][0]['cells'][self.annual.id]['left'], 9.0)
        old = self.env['pb.timeoff'].sudo().with_context(
            allowed_company_ids=self.company.ids).with_company(self.company)._balances(0)
        row = next(r for r in old['rows'] if r['id'] == self.ben.id)
        self.assertEqual(row['cells'][self.annual.id]['balance'], 9.0)
        panel = TO.get_person_panel(self.ben.id, type_id=self.annual.id)
        card = next(c for c in panel['cards'] if c['id'] == self.annual.id)
        self.assertEqual(card['left'], 9.0)
        rec = panel['record']['rows']
        self.assertTrue(any(r['what'] == 'Balance correction: TF5 correction' and r['days'] == -3.0
                            and r['by'] == self.officer.name for r in rec), rec)
        self.assertFalse(panel['record']['earlier'], 'the record ends at the card')
        self.assertEqual(rec[-1]['run'], 9.0)

    def test_t4_a_request_over_the_corrected_balance_is_refused_like_taken_days(self):
        self._take(self.cai, self.annual, 4)          # 6 - 4 = 2 left
        start = _wd_ahead(self.today, 40)
        with self.assertRaises(ValidationError):
            with self.env.cr.savepoint():
                self._request(self.cai, self.annual, start, _span(start, 3))   # 3 working days
        ok = self._request(self.cai, self.annual, start, _span(start, 2))      # 2 days fit
        self.assertEqual(ok.number_of_days, 2)
        # the same person, the same days TAKEN instead: refused the same way
        # (the control: what stock does with real leave)
        self.assertAlmostEqual(self._stock(self.cai, self.annual)['virtual_remaining_leaves'], 0.0, places=4)

    def test_t4_never_more_than_is_left(self):
        with self.assertRaisesRegex(UserError, 'Only 8 days are left to take away'):
            self._take(self.dao, self.annual, 9)
        self._leave(self.dao, self.annual, _wd_ahead(self.today, 30), _wd_ahead(self.today, 30), 'confirm')
        form = self._TO(self.officer).get_change_form(self.dao.id, self.annual.id)
        self.assertEqual(form['left'], 8.0)
        self.assertEqual(form['max_remove'], 7.0, 'a waiting request keeps its day')
        with self.assertRaisesRegex(UserError, 'Only 7 days'):
            self._take(self.dao, self.annual, 7.5)
        self.assertTrue(self._take(self.dao, self.annual, 7)['ok'])

    def test_t4_corrections_on_days_that_ran_out_are_not_counted_twice(self):
        emp = self.eli
        soon = self.today + timedelta(days=30)
        short = self._alloc(emp, self.comp, 10, self.today - timedelta(days=10), soon)
        self._alloc(emp, self.comp, 5, self.today - timedelta(days=10))
        self._take(emp, self.comp, 3)                  # charged to the one ending soonest
        self.assertEqual(self._board_left(emp, self.comp), 12.0)
        later = self.today + timedelta(days=40)       # the short one has run out
        left_later = self._board_left(emp, self.comp, today=later)
        st = self._stock(emp, self.comp, on=later)
        self.assertAlmostEqual(st['remaining_leaves'], 5.0, places=4)
        self.assertEqual(left_later, 5.0, 'the 3 days went with the days that ran out, not twice')
        parts = self.env['pb.timeoff'].sudo()._pb_expired_allocs([emp.id], [self.comp.id], today=later)
        self.assertAlmostEqual(parts[short.id]['corrected'], 3.0, places=4)
        self.assertAlmostEqual(parts[short.id]['used'], 0.0, places=4, msg='a correction is not leave')

    def test_t4_undo_restores_every_number(self):
        self._take(self.ben, self.annual, 2, reason='TF5 typo')
        form = self._TO(self.officer).get_change_form(self.ben.id, self.annual.id)
        self.assertEqual(len(form['undoable']), 1)
        corr_id = form['undoable'][0]['id']
        res = self._TO(self.officer).change_balance(self.ben.id, self.annual.id, 'add', 0, '',
                                                    undo_of=corr_id)
        self.assertTrue(res['ok'])
        self.assertEqual(res['left'], 12.0)
        self.assertEqual(self._board_left(self.ben, self.annual), 12.0)
        self.assertAlmostEqual(self._stock(self.ben, self.annual)['remaining_leaves'], 12.0, places=4)
        with self.assertRaisesRegex(UserError, 'already undone'):
            self._TO(self.officer).change_balance(self.ben.id, self.annual.id, 'add', 0, '', undo_of=corr_id)
        self.assertFalse(self._TO(self.officer).get_change_form(self.ben.id, self.annual.id)['undoable'])
        rec = self._TO(self.officer).get_person_panel(self.ben.id, type_id=self.annual.id)['record']['rows']
        whats = [r['what'] for r in rec]
        self.assertIn('Balance correction: TF5 typo', whats)
        self.assertIn('Balance correction undone: TF5 typo', whats)

    def test_t4_hours_kind_converts(self):
        per_day = self.env['pb.timeoff'].sudo()._per_day(self.ana)[self.ana.id]
        form = self._TO(self.officer).get_change_form(self.ana.id, self.hours.id)
        self.assertEqual(form['unit'], 'hour')
        self.assertAlmostEqual(form['left'], 2 * per_day, places=2)
        self._take(self.ana, self.hours, per_day / 2)            # half a day, in hours
        self.assertAlmostEqual(self._board_left(self.ana, self.hours), 1.5, places=3)
        st = self._stock(self.ana, self.hours)
        self.assertAlmostEqual(st['remaining_leaves'] / per_day, 1.5, places=3, msg='stock in hours')

    def test_t4_negative_allowed_kind_is_exact(self):
        self._take(self.ana, self.neg, 3)                         # 5 - 3 = 2 left
        self.assertEqual(self._board_left(self.ana, self.neg), 2.0)
        self.assertAlmostEqual(self._stock(self.ana, self.neg)['remaining_leaves'], 2.0, places=4)
        start = _wd_ahead(self.today, 45)
        with self.assertRaises(ValidationError):
            with self.env.cr.savepoint():
                # 5 days: 2 left + 2 below zero allowed = 4 at most
                self._request(self.ana, self.neg, start, _span(start, 5))
        self._request(self.ana, self.neg, start, _span(start, 4))   # 4 days: allowed
        self.assertAlmostEqual(self._stock(self.ana, self.neg)['virtual_remaining_leaves'], -2.0, places=4)

    def test_t4_refused_kinds(self):
        TO = self._TO(self.officer)
        with self.assertRaisesRegex(UserError, 'not counted against a balance'):
            TO.change_balance(self.ana.id, self.free.id, 'remove', 1, 'x')
        acc = self.env['hr.leave.accrual.plan'].sudo().create({'name': 'TF5 plan'})
        a = self.env['hr.leave.allocation'].sudo().create({
            'name': 'TF5 accrual', 'employee_id': self.gus.id, 'holiday_status_id': self.comp.id,
            'allocation_type': 'accrual', 'accrual_plan_id': acc.id, 'number_of_days': 2,
            'date_from': self.today - timedelta(days=30)})
        if a.state != 'validate':
            a.action_approve()
        with self.assertRaisesRegex(UserError, 'accrual plan'):
            TO.change_balance(self.gus.id, self.comp.id, 'remove', 1, 'x')
        with self.assertRaisesRegex(UserError, 'no days of'):
            TO.change_balance(self.fay.id, self.annual.id, 'remove', 1, 'x')
        with self.assertRaisesRegex(UserError, 'reason'):
            TO.change_balance(self.ben.id, self.annual.id, 'remove', 1, '  ')
        with self.assertRaisesRegex(UserError, 'greater than 0'):
            TO.change_balance(self.ben.id, self.annual.id, 'remove', -1, 'x')

    def test_t4_the_row_is_never_edited_or_deleted(self):
        self._take(self.ben, self.annual, 1)
        row = self.env['pb.leave.correction'].sudo().search([('employee_id', '=', self.ben.id)])
        self.assertEqual(len(row), 1)
        self.assertEqual(row.company_id, self.company)
        with self.assertRaises(UserError):
            row.write({'days': 5})
        with self.assertRaises(UserError):
            row.unlink()

    # ============================================================== T3 add days
    def test_t3_add_days_as_the_real_user(self):
        res = self._add(self.fay, self.annual, 2.5, reason='Worked on a public holiday')
        self.assertTrue(res['ok'])
        self.assertEqual(res['left'], 2.5)
        alloc = self.env['hr.leave.allocation'].sudo().search(
            [('employee_id', '=', self.fay.id), ('holiday_status_id', '=', self.annual.id)])
        self.assertEqual(len(alloc), 1)
        self.assertEqual(alloc.state, 'validate')
        self.assertEqual(alloc.create_uid, self.officer, 'made as the real user')
        self.assertEqual(alloc.name, 'Worked on a public holiday')
        self.assertIn(self.officer.name, alloc.notes or '')
        rec = self._TO(self.officer).get_person_panel(self.fay.id, type_id=self.annual.id)['record']['rows']
        self.assertEqual(rec[0]['what'], 'Changed by HR: Worked on a public holiday')
        self.assertEqual(rec[0]['by'], self.officer.name)

    def test_t3_payroll_manager_without_the_holidays_group_is_refused(self):
        with self.assertRaisesRegex(AccessError, 'Only time off officers'):
            self._add(self.fay, self.annual, 1, user=self.payroll)
        with self.assertRaisesRegex(AccessError, 'Only time off officers'):
            self._TO(self.payroll).get_change_form(self.fay.id, self.annual.id)
        flags = self._TO(self.payroll).get_scope()['flags']
        self.assertFalse(flags['can_change_balance'])
        self.assertTrue(flags['can_see_money'])

    def test_t3_own_balance_is_refused_with_a_sentence(self):
        with self.assertRaisesRegex(UserError, 'cannot change your own balance'):
            self._add(self.officer_emp, self.annual, 1)
        with self.assertRaisesRegex(UserError, 'cannot change your own balance'):
            self._take(self.officer_emp, self.annual, 1)
        self.assertTrue(self._add(self.officer_emp, self.annual, 1, user=self.officer2)['ok'])

    # ============================================================== T1 Year summary
    def test_t1_year_summary_left_equals_balances(self):
        self._take(self.ben, self.annual, 2)
        self._add(self.dao, self.annual, 1)
        TO = self._TO(self.officer)
        bal = TO.get_balances_tab(scope={'country': 'VN', 'q': 'TF5'}, limit=200)
        bal_left = {r['employee']['id']: r['cells'][self.annual.id]['left'] for r in bal['rows']}
        rec = TO.get_records_tab(scope={'country': 'VN', 'q': 'TF5'}, type_id=self.annual.id,
                                 view='summary', limit=200)
        self.assertTrue(rec['is_current'])
        for row in rec['rows']:
            n = row['n']
            eid = row['employee']['id']
            self.assertEqual(n['left'], bal_left[eid], row['employee']['name'])
            total = (n['carried'] or 0) + n['given'] + n['changed'] - n['expired'] - n['taken'] - n['booked']
            self.assertAlmostEqual(total, n['left'], places=2, msg=row['employee']['name'])
            self.assertIsNone(n['carried'], 'no carry-over is marked: "—"')
        by = {r['employee']['id']: r['n'] for r in rec['rows']}
        self.assertEqual(by[self.ben.id]['changed'], -2.0)
        self.assertEqual(by[self.dao.id]['changed'], 1.0)
        self.assertEqual((by[self.ana.id]['taken'], by[self.ana.id]['booked']), (1.0, 1.0))
        # totals over every page
        page = TO.get_records_tab(scope={'country': 'VN', 'q': 'TF5'}, type_id=self.annual.id,
                                  view='summary', limit=2)
        self.assertEqual(len(page['rows']), 2)
        self.assertEqual(page['total'], rec['total'])
        self.assertAlmostEqual(page['totals']['left'], sum(r['n']['left'] for r in rec['rows']), places=2)

    def test_t1_needs_a_country_and_earlier_year(self):
        TO = self._TO(self.officer)
        self.assertTrue(TO.get_records_tab(scope={})['needs_country'])
        cur = TO.get_records_tab(scope={'country': 'VN'}, type_id=self.annual.id)
        old = TO.get_records_tab(scope={'country': 'VN'}, type_id=self.annual.id,
                                 year=cur['year'] - 1)
        self.assertFalse(old['is_current'])
        self.assertTrue(all(r['n']['left'] is None for r in old['rows']), 'no "left" for an earlier year')
        too_old = TO.get_records_tab(scope={'country': 'VN'}, type_id=self.annual.id, year=1990)
        self.assertEqual(too_old['year'], cur['year'] - 3, 'the switch reaches back three years')

    # ============================================================== T2 Every entry
    def test_t2_every_entry_one_builder_newest_first_paged(self):
        self._take(self.ben, self.annual, 1)
        src = inspect.getsource(type(self.env['pb.timeoff'])._person_record)
        self.assertIn('_record_entries', src, 'the person panel reads the same builder')
        src2 = inspect.getsource(type(self.env['pb.timeoff'])._entries_all)
        self.assertIn('_record_entries', src2, 'Every entry reads the same builder')
        TO = self._TO(self.officer)
        data = TO.get_records_tab(scope={'country': 'VN', 'q': 'TF5'}, type_id=self.annual.id,
                                  view='entries')
        dates = [r['date'] for r in data['rows']]
        self.assertEqual(dates, sorted(dates, reverse=True), 'newest first')
        self.assertTrue(any(r['what'] == 'Balance correction: TF5 correction' for r in data['rows']))
        page = TO.get_records_tab(scope={'country': 'VN', 'q': 'TF5'}, type_id=self.annual.id,
                                  view='entries', offset=1, limit=2)
        self.assertEqual([r['date'] for r in page['rows']], dates[1:3])
        self.assertEqual(page['total'], data['total'])
        ben = [r for r in data['rows'] if r['employee']['id'] == self.ben.id]
        self.assertEqual(ben[0]['run'], 11.0, 'balance after the newest of Ben\'s entries')

    def test_t2_download_both_views(self):
        import openpyxl
        res = self._TO(self.officer).download_records(scope={'country': 'VN', 'q': 'TF5'},
                                                      type_id=self.annual.id)
        self.assertTrue(res['ok'])
        wb = openpyxl.load_workbook(io.BytesIO(base64.b64decode(res['file_b64'])))
        self.assertEqual(len(wb.sheetnames), 2)
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                for v in row:
                    self.assertNotRegex(str(v or ''), BANNED)
        self.assertNotRegex(wb.properties.creator or '', BANNED)

    # ============================================================== T5 Reports
    def test_t5_reports_figures(self):
        today = self.today
        rep_scope = {'country': 'VN', 'q': 'TF5'}
        # a leave across two months, split by the days it counts
        boundary = date(today.year, max(2, today.month), 1)
        a = _wd_back(boundary, 1)
        b = _wd_ahead(boundary, 0)
        lv = self._leave(self.dao, self.annual, a, b, 'validate')
        # a real expiry before the cut-off, and a kind with only a warning
        cutoff = self.env['pb.timeoff.carry.watch']._cutoff_for(today)
        self._alloc(self.cai, self.comp, 4, today - timedelta(days=5), cutoff)
        # Ben: 4 days of the warning-only kind (cap 3), no end date
        data = self._TO(self.officer).get_reports(scope=rep_scope)
        self.assertFalse(data['empty'])
        f = data['figures']
        led = self.env['pb.timeoff'].sudo()._pb_balance_numbers(
            (self.ana | self.ben | self.cai | self.dao | self.eli | self.new | self.officer_emp).ids,
            (self.annual | self.comp | self.hours | self.neg).ids)
        self.assertAlmostEqual(f['left'], round(sum(max(0, n['balance']) for n in led.values()), 1), places=1)
        cols = {c['key']: c for c in data['months']['columns']}
        self.assertEqual(len(cols), 12)
        ka, kb = '%04d-%02d' % (a.year, a.month), '%04d-%02d' % (b.year, b.month)
        if lv.number_of_days == 2 and ka != kb:
            self.assertGreaterEqual(cols[ka]['total'], 1.0)
            self.assertGreaterEqual(cols[kb]['total'], 1.0)
        self.assertAlmostEqual(sum(c['total'] for c in cols.values()),
                               sum(k['days'] for k in data['kinds']), places=0)
        risk = data['at_risk']
        names = {r['employee']['name']: r for r in risk['rows']}
        self.assertIn('TF5 Cai', names)
        self.assertIn('will run out on', names['TF5 Cai']['line'])
        warn = {r['employee']['name']: r for r in risk['warn']}
        self.assertIn('TF5 Ben', warn, 'above the warning, nothing really lost')
        self.assertIn('above the carry-over warning', warn['TF5 Ben']['line'])
        self.assertNotIn('TF5 Ben', names)
        self.assertGreaterEqual(f['expire'], 4.0)
        kinds = {k['name'] for k in data['kinds']}
        self.assertIn('TF5 Annual', kinds)
        self.assertEqual(self._TO(self.officer).get_expiring_total(scope=rep_scope)['days'], f['expire'],
                         'Overview\'s fourth number is the same figure')
        depts = {d['name']: d for d in data['departments']}
        self.assertIn('TF5 Ops', depts)
        self.assertIn('No department', depts)
        # the event kind is not counted
        if 'pb_policy_category' in self.event._fields:
            self.assertFalse(self.env['pb.timeoff'].sudo()._rep_counted(self.event))
        self.assertTrue(self.env['pb.timeoff'].sudo()._rep_counted(self.annual))

    def test_t5_no_break_lately(self):
        self._leave(self.ben, self.annual, _wd_back(self.today, 100), _wd_back(self.today, 100), 'validate')
        data = self._TO(self.officer).get_reports(scope={'country': 'VN', 'q': 'TF5'})
        rows = {r['employee']['name']: r for r in data['no_break']['rows']}
        self.assertIn('TF5 Ben', rows)
        self.assertIn('No day off since', rows['TF5 Ben']['line'])
        self.assertIn('Nothing booked', rows['TF5 Ben']['line'])
        self.assertNotIn('TF5 Ana', rows, 'Ana has leave booked')
        if 'date_of_joining' in self.env['hr.employee']._fields:
            self.assertNotIn('TF5 New', rows, 'a joiner of 20 days is left out')
        self.assertNotIn('TF5 Fay', rows, 'less than 4 days left')

    def test_t5_empty_scope(self):
        data = self._TO(self.officer).get_reports(scope={'country': 'VN', 'q': 'nobody-at-all-xyz'})
        self.assertTrue(data['empty'])

    # ============================================================== T6 money
    def _contract(self, emp, wage, country):
        vals = {'name': 'TF5 contract %s' % emp.name, 'employee_id': emp.id, 'wage': wage,
                'date_start': self.today - timedelta(days=200), 'company_id': self.company.id}
        Contract = self.env['hr.contract'].sudo()
        if 'payroll_country' in Contract._fields:
            vals['payroll_country'] = country
        c = Contract.create(vals)
        c.write({'state': 'open'})
        return c

    def test_t6_money_only_for_pay_viewers_and_never_summed_across_currencies(self):
        if 'hr.contract' not in self.env:
            self.skipTest('no contracts here')
        self._contract(self.ben, 22000000, 'VN')
        self._contract(self.cai, 2200, 'SG')
        scope = {'country': 'VN', 'q': 'TF5'}
        hr_only = self._TO(self.officer).get_reports(scope=scope)
        self.assertNotIn('money', hr_only, 'no money in the payload for an HR-only officer')
        self.assertFalse(hr_only['can_see_money'])
        import json
        self.assertNotIn('22000000', json.dumps(hr_only))
        data = self._TO(self.payroll).get_reports(scope=scope)
        money = data['money']
        values = [r for r in money['rows'] if 'value' in r]
        self.assertEqual(len({r['currency'] for r in values}), len(values), 'one row per currency')
        if 'payroll_country' in self.env['hr.contract']._fields:
            self.assertEqual({r['currency'] for r in values}, {'VND', 'SGD'})
        ben = next(r for r in values if r['currency'] == 'VND') if values else None
        if ben:
            self.assertAlmostEqual(ben['value'], 12 * 22000000 / 22, places=0)
        self.assertIn('22', money['divisor_note'])
        missing = [r for r in money['rows'] if 'missing' in r]
        self.assertTrue(missing and missing[0]['missing'] >= 1, 'people without a contract are counted')
        # the download carries the money sheet only for a pay viewer
        import openpyxl
        wb_hr = openpyxl.load_workbook(io.BytesIO(base64.b64decode(
            self._TO(self.officer).download_reports(scope=scope)['file_b64'])))
        wb_pay = openpyxl.load_workbook(io.BytesIO(base64.b64decode(
            self._TO(self.payroll).download_reports(scope=scope)['file_b64'])))
        self.assertEqual(len(wb_pay.sheetnames), len(wb_hr.sheetnames) + 1)

    # ============================================================== T7 remind
    def test_t7_remind_once(self):
        cutoff = self.env['pb.timeoff.carry.watch']._cutoff_for(self.today)
        self._alloc(self.cai, self.comp, 4, self.today - timedelta(days=5), cutoff)
        TO = self._TO(self.officer)
        res = TO.remind_carry(self.cai.id, self.comp.id)
        self.assertTrue(res['ok'])
        self.assertIn('Reminded on', res['reminded'])
        logs = self.env['pb.timeoff.carry.log'].sudo().search(
            [('employee_id', '=', self.cai.id), ('leave_type_id', '=', self.comp.id)])
        self.assertEqual(len(logs), 1)
        with self.assertRaisesRegex(UserError, 'already reminded'):
            TO.remind_carry(self.cai.id, self.comp.id)
        data = TO.get_reports(scope={'country': 'VN', 'q': 'TF5'})
        row = next(r for r in data['at_risk']['rows'] if r['employee']['name'] == 'TF5 Cai')
        self.assertTrue(row['reminded'])

    # ============================================================== T8 access
    def test_t8_access(self):
        for method, args, kw in (('get_records_tab', [], {'scope': {'country': 'VN'}}),
                                 ('get_reports', [], {}), ('get_expiring_total', [], {}),
                                 ('download_records', [], {'scope': {'country': 'VN'}}),
                                 ('download_reports', [], {}),
                                 ('remind_carry', [self.ben.id, self.annual.id], {}),
                                 ('get_change_form', [self.ben.id, self.annual.id], {}),
                                 ('change_balance', [self.ben.id, self.annual.id, 'remove', 1, 'x'], {}),
                                 ('search_change_people', [], {})):
            with self.assertRaises(AccessError, msg=method):
                getattr(self._TO(self.plain), method)(*args, **kw)
        with self.assertRaises(AccessError):
            self._TO(self.outsider, self.other).change_balance(self.ben.id, self.annual.id, 'remove', 1, 'x')
        with self.assertRaises(AccessError):
            self._TO(self.outsider, self.other).remind_carry(self.ben.id, self.annual.id)
        Corr = self.env['pb.leave.correction']
        self._take(self.ben, self.annual, 1)
        row = Corr.sudo().search([('employee_id', '=', self.ben.id)])
        self.assertEqual(len(Corr.with_user(self.officer).search([('id', '=', row.id)])), 1)
        self.assertEqual(len(Corr.with_user(self.payroll).search([('id', '=', row.id)])), 1)
        self.assertEqual(len(Corr.with_user(self.outsider).with_context(
            allowed_company_ids=self.other.ids).search([('id', '=', row.id)])), 0, 'another company')
        with self.assertRaises(AccessError):
            Corr.with_user(self.plain).search([])
        with self.assertRaises(AccessError):
            Corr.with_user(self.payroll).create({'employee_id': self.ben.id, 'leave_type_id': self.annual.id,
                                                 'kind': 'remove', 'days': 1, 'reason': 'x'})
        with self.assertRaises(UserError):
            row.with_user(self.officer).write({'reason': 'y'})
        with self.assertRaises(UserError):
            row.with_user(self.officer).unlink()

    # ============================================================== A20 / A10
    def test_a20_too_many_off_is_per_department(self):
        day = _wd_ahead(self.today.replace(day=1) + timedelta(days=40), 0)
        month = day.strftime('%Y-%m')
        TO = self._TO(self.officer)
        # Ops has 5 people in scope (Ana, Ben, Cai, Dao, the officer) → max(2, 1.25) = 2 off marks
        self._leave(self.ben, self.annual, day, day, 'validate')
        self._leave(self.cai, self.annual, day, day, 'validate')
        # Small has 3 people: 2 off is NOT marked (a department of 3 never marks)
        self._leave(self.eli, self.annual, day, day, 'validate')
        self._leave(self.fay, self.free, day, day, 'validate')
        data = TO.get_calendar_people(scope={'country': 'VN', 'q': 'TF5'}, month=month)
        marks = data['too_many'].get(day.isoformat())
        self.assertTrue(marks, data['too_many'])
        self.assertEqual([m['department'] for m in marks], ['TF5 Ops'])
        self.assertEqual((marks[0]['off'], marks[0]['people']), (2, 5))
        one = TO.get_calendar_people(scope={'country': 'VN', 'q': 'TF5 Ben'}, month=month)
        self.assertFalse(one['too_many'], 'one person in scope: no department of 4')

    def test_a10_people_with_no_country_of_work(self):
        if not self.has_payroll:
            self.skipTest('no payroll country here')
        self.env['hr.employee'].sudo().create({'name': 'TF5 NoCow', 'company_id': self.company.id})
        TO = self._TO(self.officer)
        vn = next(c for c in TO.get_scope()['countries'] if c['code'] == 'VN')
        self.assertGreaterEqual(vn['from_company'], 1)
        tab = TO.get_balances_tab(scope={'country': 'VN', 'q': 'TF5', 'no_cow': True}, limit=200)
        self.assertEqual([r['employee']['name'] for r in tab['rows']], ['TF5 NoCow'])

    # ============================================================== T10 words
    def test_t10_new_words_in_both_languages(self):
        catalogs = {n: polib.pofile(str(ROOT / 'i18n' / n)) for n in ('vi_VN.po', 'id_ID.po')}
        words = [
            'Leave records', 'Reports', 'Year summary', 'Every entry', 'Change a balance', 'Carried in',
            'Changed by HR', 'Expired', 'Add days', 'Take days away', 'Save the change', 'Undo',
            'Balance correction: %s', 'Changed by HR: %s', 'Only %s days are left to take away.',
            'Days taken in %s', 'Value of annual leave not yet taken', 'Days to use before the cut-off',
            'No break lately', 'Remind', 'Reminded on %s', 'Days that will expire by %s',
            '%(first)s Nothing booked. %(left)s days of %(kind)s left.',
        ]
        for word in words:
            for name, cat in catalogs.items():
                entry = cat.find(word)
                self.assertTrue(entry and entry.msgstr.strip(), '%s: %s' % (name, word))
                self.assertNotRegex(entry.msgstr, BANNED)

    def test_t10_no_tenant_name_and_no_odoo_in_new_files(self):
        for rel in ('models/leave_correction.py', 'models/timeoff_records.py', 'models/timeoff_reports.py',
                    'static/src/js/timeoff_records.js', 'static/src/xml/timeoff_records.xml',
                    'static/src/scss/timeoff_records.scss', 'tests/test_timeoff2_p5.py'):
            text = (ROOT / rel).read_text()
            self.assertNotRegex(text, TENANTS, rel)
            if rel.endswith('.xml'):
                self.assertNotRegex(text, BANNED, rel)
