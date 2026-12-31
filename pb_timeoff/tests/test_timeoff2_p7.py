# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P7 — "By person" first, and the guided fix for a holiday that
"Cannot be added yet" (handover §4: T1–T5; T6 the silent upgrade, T7 the
foreign suites and T8 the browser are in TIMEOFF2_P7_REPORT.md).

Every fixture holiday is created BEFORE any leave of its company exists, or
on purpose to watch stock's re-count (ledger G3). A request is put over its
balance by lowering its grant afterwards (as P4's T7 does).
"""
import re
from datetime import date, timedelta
from pathlib import Path

import polib

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.pb_timeoff.models.hr_leave_approval import ENGINE_APPLY
from odoo.addons.pb_timeoff.models.holiday_blockers import PbHolidayBlocked

ROOT = Path(__file__).resolve().parents[1]
BANNED = re.compile(r'(?i)odoo')
#: customer names never appear in a screen string (ledger R2); spelled in
#: pieces so this file does not trip its own check
TENANTS = re.compile(r'(?i)\b(%s|%s)\b' % ('ri' + 'ze', 'sud' + 'ima'))
VN_TZ = 'Asia/Ho_Chi_Minh'


def _attendance(days):
    out = []
    for d in days:
        out.append((0, 0, {'name': 'AM %s' % d, 'dayofweek': str(d), 'hour_from': 8, 'hour_to': 12,
                           'day_period': 'morning'}))
        out.append((0, 0, {'name': 'PM %s' % d, 'dayofweek': str(d), 'hour_from': 13, 'hour_to': 17,
                           'day_period': 'afternoon'}))
    return out


@tagged('post_install', '-at_install', 'timeoff2')
class TestTimeoff2P7(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ref = cls.env.ref
        cls.vn, cls.sg = ref('base.vn'), ref('base.sg')
        Company = cls.env['res.company']
        cls.company = Company.create({'name': 'TF2P7 Co', 'country_id': cls.vn.id})
        cls.other = Company.create({'name': 'TF2P7 Other Co', 'country_id': cls.vn.id})
        Cal = cls.env['resource.calendar'].sudo()
        cls.cal_vn = Cal.create({'name': 'TF2P7 VN main', 'company_id': cls.company.id, 'tz': VN_TZ,
                                 'attendance_ids': _attendance(range(5))})
        cls.cal_vn2 = Cal.create({'name': 'TF2P7 VN second', 'company_id': cls.company.id, 'tz': VN_TZ,
                                  'attendance_ids': _attendance(range(5)), 'pb_country_id': cls.vn.id})
        cls.company.resource_calendar_id = cls.cal_vn
        cls.cal_other = Cal.create({'name': 'TF2P7 Other', 'company_id': cls.other.id, 'tz': VN_TZ,
                                    'attendance_ids': _attendance(range(5))})
        cls.other.resource_calendar_id = cls.cal_other
        Cal.search([('company_id', 'in', (cls.company | cls.other).ids),
                    ('id', 'not in', (cls.cal_vn | cls.cal_vn2 | cls.cal_other).ids)]).write({'active': False})

        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def user(login, groups, companies):
            return Users.create({
                'name': login.split('@')[0].replace('.', ' ').title(), 'login': login,
                'email': login, 'company_id': companies[0].id, 'tz': VN_TZ,
                'company_ids': [(6, 0, [c.id for c in companies])],
                'group_ids': [(6, 0, [ref(g).id for g in groups])]})

        both = [cls.company, cls.other]
        cls.officer = user('tf2p7.officer@example.invalid',
                           ['base.group_user', 'hr_holidays.group_hr_holidays_user'], both)
        # refusing a request re-checks the holiday timesheets (stock), which
        # a Time Off administrator in real use can read
        ts = ['hr_timesheet.group_hr_timesheet_user'] \
            if cls.env.ref('hr_timesheet.group_hr_timesheet_user', raise_if_not_found=False) else []
        cls.admin = user('tf2p7.admin@example.invalid',
                         ['base.group_user', 'hr_holidays.group_hr_holidays_manager'] + ts, both)
        cls.admin_one = user('tf2p7.adminone@example.invalid',
                             ['base.group_user', 'hr_holidays.group_hr_holidays_manager'], [cls.company])
        cls.plain = user('tf2p7.plain@example.invalid', ['base.group_user'], [cls.company])

        Emp = cls.env['hr.employee'].sudo()
        has_payroll = 'payroll_country' in Emp._fields

        def emp(name, cal, company=None, user_id=False):
            company = company or cls.company
            vals = {'name': name, 'company_id': company.id, 'tz': cal.tz, 'resource_calendar_id': cal.id}
            if has_payroll:
                vals['payroll_country'] = 'VN'
            if user_id:
                vals['user_id'] = user_id
            return Emp.create(vals)

        cls.vina = emp('TF2P7 Vina', cls.cal_vn2)
        cls.vinh = emp('TF2P7 Vinh', cls.cal_vn)
        cls.ada = emp('TF2P7 Ada', cls.cal_vn2, user_id=cls.admin.id)
        cls.oto = emp('TF2P7 Oto', cls.cal_other, company=cls.other)
        cls.env['hr.employee'].flush_model()

        Kind = cls.env['hr.leave.type'].sudo()

        def kind(name, unit='day', company=None, **kw):
            return Kind.create(dict({
                'name': name, 'company_id': (company or cls.company).id, 'requires_allocation': True,
                'leave_validation_type': 'hr', 'allocation_validation_type': 'hr',
                'request_unit': unit}, **kw))

        cls.annual = kind('TF2P7 Annual')
        cls.halfk = kind('TF2P7 Half', 'half_day')
        cls.hourk = kind('TF2P7 Hours', 'hour')
        cls.other_kind = kind('TF2P7 Other annual', company=cls.other)
        cls.free = Kind.create({'name': 'TF2P7 Free', 'company_id': cls.company.id,
                                'requires_allocation': False, 'leave_validation_type': 'hr'})

        # a working week well ahead (nothing of these companies exists then)
        ahead = (date.today().replace(day=1) + timedelta(days=70)).replace(day=1)
        cls.mon = ahead + timedelta(days=(0 - ahead.weekday()) % 7 + 7)
        cls.wed = cls.mon + timedelta(days=2)
        cls.fri = cls.mon + timedelta(days=4)
        # the users' "today" (the server runs in UTC; the fixture users in Vietnam)
        cls.today = fields.Date.context_today(cls.env['pb.timeoff'].with_user(cls.admin))
        # a new company is given the standard leave route; this fixture decides
        # leave the plain way (one test turns the route on, ledger G15)
        cls._route(cls.company, False)

    # ------------------------------------------------------------ helpers
    @classmethod
    def _route(cls, company, on):
        if 'biz.approval.process' not in cls.env:
            return False
        process = cls.env['biz.approval.process']._by_key('leave')
        Binding = cls.env['biz.approval.binding'].sudo().with_context(active_test=False)
        rows = Binding.search([('company_id', '=', company.id), ('process_id', '=', process.id)])
        if on and not rows:
            cls.env['hr.leave'].sudo()._approval_seed_default(company)
        else:
            rows.write({'active': bool(on)})
        return True

    def _H(self, user=None, companies=None):
        cos = companies or (self.company | self.other)
        return self.env['pb.holidays'].with_user(user or self.admin).with_context(
            allowed_company_ids=cos.ids).with_company(cos[0])

    def _TO(self, user=None, companies=None):
        cos = companies or (self.company | self.other)
        return self.env['pb.timeoff'].with_user(user or self.admin).with_context(
            allowed_company_ids=cos.ids).with_company(cos[0])

    def _rows(self, name, cal=None):
        dom = [('resource_id', '=', False), ('name', '=', name)]
        if cal:
            dom.append(('calendar_id', '=', cal.id))
        return self.env['resource.calendar.leaves'].sudo().search(dom, order='id')

    def _grant(self, emp, kind, days):
        alloc = self.env['hr.leave.allocation'].sudo().create({
            'name': 'TF2P7 grant', 'employee_id': emp.id, 'holiday_status_id': kind.id,
            'number_of_days': days, 'allocation_type': 'regular',
            'date_from': self.today - timedelta(days=30)})
        if alloc.state != 'validate':
            alloc.action_approve()
        return alloc

    def _leave(self, emp, kind, start, end, state='validate'):
        lv = self.env['hr.leave'].sudo().with_company(emp.company_id).with_context(
            leave_skip_state_check=True, mail_create_nolog=True).create({
                'employee_id': emp.id, 'holiday_status_id': kind.id,
                'request_date_from': start, 'request_date_to': end, 'name': 'TF2P7'})
        if state != lv.state:
            lv.with_context(**{ENGINE_APPLY: True}).write({'state': state})
        return lv

    def _lower(self, alloc, days):
        """The grant is lowered afterwards: the request is now over its balance."""
        self.env.flush_all()
        # (an hour kind reads the stored hours, which follow the days)
        self.env.cr.execute(
            "UPDATE hr_leave_allocation SET number_of_hours_display = number_of_hours_display * %s "
            "/ NULLIF(number_of_days, 0), number_of_days = %s WHERE id = %s", [days, days, alloc.id])
        self.env.invalidate_all()

    def _over(self, emp=None, kind=None, given=5, lowered=2, start=None, end=None, state='validate'):
        emp, kind = emp or self.vina, kind or self.annual
        alloc = self._grant(emp, kind, given)
        lv = self._leave(emp, kind, start or self.mon, end or self.fri, state=state)
        self._lower(alloc, lowered)
        return lv, alloc

    def _missing(self, name='TF2P7 Missing'):
        """A holiday on the VN main calendar that the second VN calendar lacks."""
        self._H()._create_row(self.company, self.cal_vn, name, self.wed, self.wed, calendars=self.cal_vn)
        return '%s|%s|%s' % (self.wed.isoformat(), self.wed.isoformat(), name)

    def _refused(self, lv, extra, valid_from=None, cal=None):
        """The review's check for ``lv`` with the holiday on ``cal`` (the
        second VN calendar) and ``extra`` days added. Rolled back."""
        H = self.env['pb.holidays'].sudo()
        return H._group_refused(lv, extra, valid_from or self.today,
                                holiday=(cal or self.cal_vn2, [(self.wed, self.wed)]))

    def _stock_accepts(self, lv, extra, name='TF2P7 Missing', cal=None):
        """Stock's OWN holiday write with ``extra`` days added to the
        person's balance first: accepted? Rolled back."""
        H = self.env['pb.holidays'].sudo()
        cal = cal or self.cal_vn2
        accepted = False
        try:
            with self.env.cr.savepoint():
                if extra:
                    H._probe_allocation(lv, extra, self.today)
                H._create_row(self.company, cal, name, self.wed, self.wed, calendars=cal)
                accepted = True
                raise RuntimeError('undo')
        except RuntimeError:
            pass
        except UserError:
            accepted = False
        return accepted

    # ============================================================== T1 view order
    def test_t1_by_person_first_and_the_default(self):
        """O14: "By person" comes first and opens first; a remembered choice
        still wins (the fallback is the only default)."""
        js = (ROOT / 'static/src/js/timeoff_calendar.js').read_text()
        self.assertIn('const VIEWS = ["person", "month", "dept"];', js)
        self.assertIn('export const DEFAULT_VIEW = "person";', js)
        recall = js.split('function recallView()')[1].split('\n}\n')[0]
        self.assertIn('VIEWS.includes(v) ? v : DEFAULT_VIEW', recall, 'a remembered view wins')
        self.assertEqual(recall.count('DEFAULT_VIEW'), 2, 'both fallbacks open By person')
        self.assertNotIn('"month"', recall)
        getter = js.split('get views()')[1].split('];')[0]
        keys = re.findall(r'key: "(\w+)"', getter)
        self.assertEqual(keys, ['person', 'month', 'dept'])
        # the deep-link verb still opens the tab
        page = (ROOT / 'static/src/js/pb_timeoff.js').read_text()
        self.assertIn('cmd.name === "tab_calendar"', page)
        anchors = (ROOT.parent / 'pb_learn/static/src/anchors.json')
        if anchors.exists():
            self.assertIn('By person (who is off, day by day; opens first), Month and By department',
                          anchors.read_text())

    # ============================================================== T2 the read
    def test_t2_one_blocking_request_and_short_by_is_exact(self):
        key = self._missing()
        lv, _alloc = self._over()
        res = self._H().catchup_blockers('VN', self.cal_vn2.id, key)
        self.assertTrue(res['blocked'])
        self.assertTrue(res['item']['blocked'], 'the review row reads the same')
        self.assertEqual(res['title'], 'Why TF2P7 Missing cannot be added yet')
        self.assertEqual(len(res['blockers']), 1)
        b = res['blockers'][0]
        self.assertEqual((b['leave_id'], b['employee'], b['kind'], b['unit']),
                         (lv.id, 'TF2P7 Vina', 'TF2P7 Annual', 'day'))
        # 5 days now, 4 once the holiday is counted (stock checks THAT), 2 left
        self.assertEqual((b['days'], b['days_counted'], b['left_now'], b['short_by']), (5, 4, 2, 2))
        self.assertTrue(b['can_add_days'])
        self.assertFalse(b['add_days_refusal'])
        self.assertEqual(b['add_label'], "Add 2 days to TF2P7 Vina's balance")
        self.assertIn('TF2P7 Vina has a request for 4 days of TF2P7 Annual once this holiday is counted',
                      b['sentence'])
        self.assertIn('but only 2 days left.', b['sentence'])
        self.assertIn('To allow the holiday TF2P7 Missing on', b['reason_default'])
        self.assertTrue(b['state_label'])
        self.assertFalse(b['can_refuse'])
        self.assertEqual(b['change']['id'], lv.id)
        self.assertFalse(b['waiting_for'])
        # exactness, with the same check the review runs
        self.assertFalse(self._refused(lv, b['short_by']), 'short_by lets it through')
        self.assertTrue(self._refused(lv, b['short_by'] - 0.5), 'half a day less does not')
        self.assertTrue(self._refused(lv, 0))
        # a read changes nothing
        self.assertEqual((lv.state, lv.number_of_days), ('validate', 5))
        self.assertFalse(self._rows('TF2P7 Missing', self.cal_vn2))
        self.assertEqual(self.env['hr.leave.allocation'].sudo().search_count(
            [('employee_id', '=', self.vina.id)]), 1, 'every probe was rolled back')

    def test_t2_short_by_is_exact_against_stock_itself(self):
        """Not only the review's check: stock's own holiday write accepts the
        holiday with ``short_by`` added and refuses it with half a day less."""
        key = self._missing()
        lv, _alloc = self._over()
        b = self._H().catchup_blockers('VN', self.cal_vn2.id, key)['blockers'][0]
        self.assertFalse(self._stock_accepts(lv, 0))
        self.assertFalse(self._stock_accepts(lv, b['short_by'] - 0.5))
        self.assertTrue(self._stock_accepts(lv, b['short_by']))
        self.assertFalse(self._rows('TF2P7 Missing', self.cal_vn2), 'all rolled back')

    def test_t2_the_holidays_own_day_back_is_counted(self):
        """A request over its balance by no more than the day the holiday
        gives back is NOT blocked: stock counts the request again with the
        holiday first (P4's review marked it blocked)."""
        key = self._missing()
        lv, _alloc = self._over(lowered=4)                    # 5 asked, 4 left, Wed becomes a holiday
        self.assertTrue(self._stock_accepts(lv, 0), 'stock accepts it')
        res = self._H().catchup_blockers('VN', self.cal_vn2.id, key)
        self.assertFalse(res['blocked'])
        prev = self._H().catchup_preview('VN')
        item = next(m for c in prev['calendars'] if c['id'] == self.cal_vn2.id
                    for m in c['missing'] if m['key'] == key)
        self.assertFalse(item['blocked'], 'the review agrees with stock')
        applied = self._H().catchup_apply('VN', self.cal_vn2.id, [key])
        self.assertEqual([a['name'] for a in applied['added']], ['TF2P7 Missing'])
        self.assertEqual(lv.number_of_days, 4)

    def test_t2_the_review_agrees_with_stock_both_ways(self):
        """Deviation 1 (the changed blocked-check is live in the review):
        across balances on both sides of the line, the review row and the
        fix panel say "blocked" EXACTLY when stock's own holiday write
        refuses — never blocked when stock accepts, never clear when stock
        refuses. Each case is rolled back."""
        key = self._missing()
        tue = self.mon + timedelta(days=1)
        cases = [
            # (kind, end, given, lowered, stock should accept)
            # Mon-Fri, 5 asked, 4 once Wed is a holiday
            (self.annual, self.fri, 5, 2, False),
            (self.annual, self.fri, 5, 3, False),
            (self.annual, self.fri, 5, 3.5, False),
            (self.annual, self.fri, 5, 4, True),       # the holiday's own day back is enough
            (self.annual, self.fri, 5, 5, True),
            # half-day kind, Mon-Wed, 3 asked, 2 once Wed is a holiday
            (self.halfk, self.wed, 3, 1.5, False),
            (self.halfk, self.wed, 3, 2, True),
            # a request over its balance that the holiday does not touch (Mon-Tue):
            # stock does not re-count it, so it does not block the holiday either
            (self.annual, tue, 2, 1, True),
        ]
        seen = set()
        for kind, end, given, lowered, expect in cases:
            with self.subTest(kind=kind.name, end=str(end), left=lowered):
                try:
                    with self.env.cr.savepoint():
                        lv, _alloc = self._over(self.vina, kind, given=given, lowered=lowered, end=end)
                        accepted = self._stock_accepts(lv, 0)
                        self.assertEqual(accepted, expect, 'the fixture reads stock as planned')
                        res = self._H().catchup_blockers('VN', self.cal_vn2.id, key)
                        prev = self._H().catchup_preview('VN')
                        item = next(m for c in prev['calendars'] if c['id'] == self.cal_vn2.id
                                    for m in c['missing'] if m['key'] == key)
                        self.assertEqual(res['blocked'], not accepted, 'the fix panel agrees with stock')
                        self.assertEqual(item['blocked'], not accepted, 'the review row agrees with stock')
                        self.assertEqual(bool(res['blockers']), not accepted)
                        seen.add(accepted)
                        raise RuntimeError('undo')
                except RuntimeError:
                    pass
                self.env.invalidate_all()
        self.assertEqual(seen, {True, False}, 'both directions were exercised')
        self.assertFalse(self._rows('TF2P7 Missing', self.cal_vn2), 'all rolled back')

    def test_t2_two_blocking_requests_on_the_same_holiday(self):
        key = self._missing()
        lv1, _a = self._over(self.vina, given=5, lowered=2)
        # the re-count is company-wide: a person on the other VN calendar blocks it too
        # (a holiday is on Wed on his calendar already: 4 days counted)
        lv2, _b = self._over(self.vinh, given=5, lowered=3)
        res = self._H().catchup_blockers('VN', self.cal_vn2.id, key)
        got = {b['leave_id']: b['short_by'] for b in res['blockers']}
        self.assertEqual(got, {lv1.id: 2, lv2.id: 1})
        self.assertEqual(res['item']['refuse'], 2)

    def test_t2_half_day_and_hour_kinds(self):
        key = self._missing()
        tue = self.mon + timedelta(days=1)
        # Mon-Wed: 3 days, 2 once the holiday is counted; half a day left
        lv_half, _a = self._over(self.vina, self.halfk, given=3, lowered=0.5, end=self.wed)
        per_day = self.env['pb.timeoff'].sudo()._per_day(self.vinh)[self.vinh.id]
        # his calendar has the holiday on Wed already: Tue and Thu are counted
        lv_hour, _b = self._over(self.vinh, self.hourk, given=3, lowered=1, start=tue,
                                 end=self.wed + timedelta(days=1))
        res = self._H().catchup_blockers('VN', self.cal_vn2.id, key)
        by = {b['leave_id']: b for b in res['blockers']}
        half = by[lv_half.id]
        self.assertEqual((half['unit'], half['short_by']), ('day', 1.5))
        self.assertEqual(half['add_label'], "Add 1.5 days to TF2P7 Vina's balance")
        self.assertFalse(self._refused(lv_half, 1.5))
        self.assertTrue(self._refused(lv_half, 1.0))
        hour = by[lv_hour.id]
        self.assertEqual(hour['unit'], 'hour')
        self.assertAlmostEqual(hour['short_by'], 2 * per_day - per_day, places=2,
                               msg='16 hours asked, 8 left: 8 hours short')
        self.assertEqual(hour['employee'], 'TF2P7 Vinh')
        self.assertIn('hours', hour['add_label'])
        self.assertIn('hours of TF2P7 Hours', hour['sentence'])
        self.assertFalse(self._refused(lv_hour, hour['short_by']))
        self.assertTrue(self._refused(lv_hour, hour['short_by'] - 0.5))

    def test_t2_add_days_refused_says_why(self):
        """The person's own balance (P5 refuses it): no button, P5's sentence."""
        key = self._missing()
        self._over(self.ada)
        res = self._H().catchup_blockers('VN', self.cal_vn2.id, key)
        b = next(x for x in res['blockers'] if x['employee'] == 'TF2P7 Ada')
        self.assertFalse(b['can_add_days'])
        self.assertEqual(b['add_days_refusal'], 'You cannot change your own balance. Ask another time off officer.')
        self.assertEqual(b['short_by'], 2, 'the number is still said')

    def test_t2_other_company_and_access(self):
        key = self._missing()
        self._over(self.vina)
        # another company's person over their balance on the same days
        self._over(self.oto, self.other_kind)
        res = self._H().catchup_blockers('VN', self.cal_vn2.id, key)
        self.assertEqual([b['employee'] for b in res['blockers']], ['TF2P7 Vina'])
        # a calendar of a company the reader does not work in
        with self.assertRaises(UserError):
            self._H(self.admin_one, self.company).catchup_blockers('VN', self.cal_other.id, key)
        for who in (self.officer, self.plain):
            with self.assertRaises(AccessError):
                self._H(who, self.company).catchup_blockers('VN', self.cal_vn2.id, key)

    def test_t2_not_blocked_and_kinds_without_a_balance(self):
        key = self._missing()
        self._leave(self.vina, self.free, self.mon, self.fri)
        res = self._H().catchup_blockers('VN', self.cal_vn2.id, key)
        self.assertFalse(res['blocked'])
        self.assertEqual(res['blockers'], [])
        self.assertEqual(res['done_line'], 'TF2P7 Missing can be added now.')

    # ============================================================== T3 add days
    def test_t3_add_days_through_the_panel_path_then_the_holiday_goes_on(self):
        key = self._missing()
        lv, _alloc = self._over()
        b = self._H().catchup_blockers('VN', self.cal_vn2.id, key)['blockers'][0]
        out = self._TO().change_balance(self.vina.id, self.annual.id, 'add', b['short_by'],
                                        b['reason_default'], valid_from=b['valid_from'])
        self.assertTrue(out['ok'])
        new = self.env['hr.leave.allocation'].sudo().search(
            [('employee_id', '=', self.vina.id), ('name', '=', b['reason_default'])])
        self.assertEqual((new.state, new.number_of_days, new.create_uid), ('validate', 2, self.admin))
        res = self._H().catchup_blockers('VN', self.cal_vn2.id, key)
        self.assertFalse(res['blocked'])
        prev = self._H().catchup_preview('VN')
        item = next(m for c in prev['calendars'] if c['id'] == self.cal_vn2.id
                    for m in c['missing'] if m['key'] == key)
        self.assertFalse(item['blocked'])
        applied = self._H().catchup_apply('VN', self.cal_vn2.id, [key])
        self.assertEqual([a['name'] for a in applied['added']], ['TF2P7 Missing'])
        change = next(c for c in applied['changes'] if c['id'] == lv.id)
        self.assertEqual((change['before'], change['after']), (5, 4))
        self.assertFalse(change['refused'])
        # the board and stock agree (2 + 2 given, 4 taken)
        board = self.env['pb.timeoff'].sudo()._pb_balance_numbers(
            [self.vina.id], [self.annual.id], today=self.mon)[(self.vina.id, self.annual.id)]['balance']
        stock = self.annual.sudo().get_allocation_data(self.vina, self.mon)[self.vina][0][1]
        self.assertAlmostEqual(board, 0.0, places=4)
        self.assertAlmostEqual(stock['remaining_leaves'], board, places=4)

    def test_t3_valid_from_reaches_a_request_before_today(self):
        """Days added for a request that started before today are valid from
        its first day (stock reads only allocations valid on that day)."""
        out = self._TO().change_balance(self.vina.id, self.annual.id, 'add', 1, 'TF2P7 early',
                                        valid_from=(self.today - timedelta(days=10)).isoformat())
        self.assertTrue(out['ok'])
        alloc = self.env['hr.leave.allocation'].sudo().search([('name', '=', 'TF2P7 early')])
        self.assertEqual(alloc.date_from, self.today - timedelta(days=10))
        self._TO().change_balance(self.vina.id, self.annual.id, 'add', 1, 'TF2P7 late',
                                  valid_from=(self.today + timedelta(days=10)).isoformat())
        late = self.env['hr.leave.allocation'].sudo().search([('name', '=', 'TF2P7 late')])
        self.assertEqual(late.date_from, self.today, 'never later than today')

    # ============================================================== T4 refuse
    def test_t4_after_refusing_the_request_the_holiday_is_no_longer_blocked(self):
        key = self._missing()
        # a request still waiting (refusing an APPROVED one also removes its
        # timesheet lines, which needs timesheet rights — stock's own rule)
        lv, _alloc = self._over(state='confirm')
        self.assertTrue(self._H().catchup_blockers('VN', self.cal_vn2.id, key)['blocked'])
        self._TO().act(lv.id, 'refuse', 'TF2P7 over its balance')
        self.assertEqual(lv.state, 'refuse')
        res = self._H().catchup_blockers('VN', self.cal_vn2.id, key)
        self.assertFalse(res['blocked'])
        applied = self._H().catchup_apply('VN', self.cal_vn2.id, [key])
        self.assertEqual([a['name'] for a in applied['added']], ['TF2P7 Missing'])

    def test_t4_a_request_waiting_for_someone_else_says_so(self):
        """On the approval route, a request whose open step is someone
        else's shows P3's sentence instead of a refuse button (ruling A17)."""
        if not self._route(self.company, True):
            self.skipTest('no approval route here')
        key = self._missing()
        lv, _alloc = self._over()
        if not lv.sudo()._leave_open_request():
            self.skipTest('the route made no open request here')
        b = self._H().catchup_blockers('VN', self.cal_vn2.id, key)['blockers'][0]
        self.assertFalse(b['can_refuse'])
        self.assertIn('not for you', b['waiting_for'])
        with self.assertRaises(UserError) as caught:
            self._TO().act(lv.id, 'refuse', 'TF2P7 try')
        self.assertEqual(str(caught.exception.args[0]), b['waiting_for'])

    # ============================================================== T5 the writers
    def test_t5_add_a_day_says_it_plainly_and_opens_the_fix(self):
        self._over()
        with self.assertRaises(PbHolidayBlocked) as caught:
            self._H().add(self.company.id, 'TF2P7 New day', self.wed.isoformat(), country='VN')
        msg = caught.exception.args[0]
        self.assertIn('TF2P7 New day cannot be added yet', msg)
        self.assertIn('TF2P7 Vina', msg)
        self.assertIn('Press Fix this', msg)
        self.assertNotIn('does not have a valid allocation', msg, 'not the raw sentence')
        pay = caught.exception.context['pb_holiday_blocked']
        self.assertEqual(pay['key'], '%s|%s|TF2P7 New day' % (self.wed.isoformat(), self.wed.isoformat()))
        self.assertEqual(pay['country'], 'VN')
        # the writer goes calendar by calendar, the company's default first:
        # it is refused on that first one (her days do not change there)
        self.assertEqual((pay['calendar_id'], pay['calendar_ids']), (self.cal_vn.id, []))
        self.assertTrue(pay['can_fix'])
        self.assertFalse(self._rows('TF2P7 New day'), 'nothing was written')
        # the same key opens the panel
        res = self._H().catchup_blockers('VN', pay['calendar_id'], pay['key'],
                                         calendar_ids=pay['calendar_ids'])
        self.assertEqual([b['employee'] for b in res['blockers']], ['TF2P7 Vina'])
        self.assertEqual(res['blockers'][0]['short_by'], 3, 'on that calendar her 5 days stay 5')
        # a calendar of another country or company is refused as a companion
        with self.assertRaises(UserError):
            self._H().catchup_blockers('VN', self.cal_vn.id, pay['key'], calendar_ids=[self.cal_other.id])
        # an officer gets the sentence and the pointer, not the button
        with self.assertRaises(PbHolidayBlocked) as caught2:
            self._H(self.officer).add(self.company.id, 'TF2P7 New day', self.wed.isoformat(), country='VN')
        self.assertFalse(caught2.exception.context['pb_holiday_blocked']['can_fix'])
        self.assertIn('Holiday calendar', caught2.exception.args[0])

    def test_t5_paste_and_import_keep_the_fix(self):
        self._over()
        with self.assertRaises(PbHolidayBlocked) as caught:
            self._H().add_many(self.company.id, 'TF2P7 Pasted | %s' % self.wed.isoformat(), country='VN')
        self.assertTrue(caught.exception.args[0].startswith('Line 1: TF2P7 Pasted cannot be added yet'))
        self.assertTrue(caught.exception.context['pb_holiday_blocked']['key'].endswith('|TF2P7 Pasted'))
        H = self._H()
        batch = H.prepare_import(self.company.id, self.wed.year, 'TF2P7 source',
                                 'TF2P7 Imported | %s | | public' % self.wed.isoformat(), country='VN')
        H.resolve_import(batch['id'], {'0': 'include'})
        with self.assertRaises(PbHolidayBlocked):
            H.publish_import(batch['id'])
        self.assertFalse(self._rows('TF2P7 Imported'))

    def test_t5_a_plain_overlap_is_still_said_as_before(self):
        self._H()._create_row(self.company, self.cal_vn, 'TF2P7 First', self.wed, self.wed, calendars=self.cal_vn)
        with self.assertRaises(UserError) as caught:
            self._H().add(self.company.id, 'TF2P7 Second', self.wed.isoformat(), country='VN')
        self.assertNotIsInstance(caught.exception, PbHolidayBlocked)

    def test_t5_taking_a_holiday_off_is_said_plainly(self):
        """Taking a holiday off makes a request longer; stock refuses it when
        that request is then over its balance — said in plain words."""
        self._H()._create_row(self.company, self.cal_vn2, 'TF2P7 Off day', self.wed, self.wed,
                              calendars=self.cal_vn2)
        self._grant(self.vina, self.annual, 4)
        lv = self._leave(self.vina, self.annual, self.mon, self.fri)
        self.assertEqual(lv.number_of_days, 4)
        row = self._rows('TF2P7 Off day', self.cal_vn2)
        with self.assertRaises(UserError) as caught:
            self._H().remove(row.id)
        self.assertIn('TF2P7 Off day cannot be taken off yet', caught.exception.args[0])
        self.assertTrue(row.exists())

    # ============================================================== words
    def test_t10_new_words_in_both_languages(self):
        catalogs = {n: polib.pofile(str(ROOT / 'i18n' / n)) for n in ('vi_VN.po', 'id_ID.po')}
        words = [
            'Fix this', 'Leave it for now', 'Open the request', 'Why %s cannot be added yet',
            '%s can be added now.',
            "Add %(amount)s to %(name)s's balance",
            '%(name)s has a request for %(days)s of %(kind)s (%(dates)s), but only %(left)s left.',
            'Adding this holiday re-counts that request, and the system refuses a request that is '
            'over its balance.',
            'To allow the holiday %(holiday)s on %(date)s',
            'Only Time Off administrators can fix what blocks a holiday.',
        ]
        for word in words:
            for name, cat in catalogs.items():
                entry = cat.find(word)
                self.assertTrue(entry and entry.msgstr.strip(), '%s: %s' % (name, word))
                self.assertNotRegex(entry.msgstr, BANNED)

    def test_t10_no_tenant_name_and_no_odoo_in_new_files(self):
        for rel in ('models/holiday_blockers.py', 'static/src/js/timeoff_fix.js',
                    'static/src/xml/timeoff_fix.xml', 'static/src/scss/timeoff_fix.scss',
                    'tests/test_timeoff2_p7.py'):
            text = (ROOT / rel).read_text()
            self.assertNotRegex(text, TENANTS, rel)
            if rel.endswith('.xml'):
                self.assertNotRegex(text, BANNED, rel)
