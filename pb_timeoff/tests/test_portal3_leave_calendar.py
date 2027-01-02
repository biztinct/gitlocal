# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""PORTAL3 P2 — the employee's Leave calendar (`/my/leave-calendar`).

Privacy first (owner decision, health related): name and dates of APPROVED
leave of people with the same country of work and company, nothing else. The
tests make a kind of leave and a reason with unique names and prove neither
reaches the rendered page, then prove who is and is not listed.

Passwords are made at run time (never written in a file).
"""
import secrets
from datetime import date, datetime, time, timedelta
from pathlib import Path
from unittest.mock import patch

import polib
import pytz

from odoo.modules.module import get_module_path
from odoo.tests import HttpCase, TransactionCase, tagged

from odoo.addons.pb_timeoff.models import leave_calendar_mine
from odoo.addons.pb_timeoff.models.hr_leave_approval import ENGINE_APPLY

TZ = 'Asia/Ho_Chi_Minh'
SECRET_KIND = 'LC3SECRETKINDQ7'
SECRET_REASON = 'LC3SECRETREASONZ9'


def _attendance(days):
    out = []
    for d in days:
        out.append((0, 0, {'name': 'AM %s' % d, 'dayofweek': str(d), 'hour_from': 8, 'hour_to': 12,
                           'day_period': 'morning'}))
        out.append((0, 0, {'name': 'PM %s' % d, 'dayofweek': str(d), 'hour_from': 13, 'hour_to': 17,
                           'day_period': 'afternoon'}))
    return out


class LcFixture:

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Emp = cls.env['hr.employee'].sudo()
        if 'payroll_country' not in Emp._fields:
            cls.skip_all = True
            return
        cls.skip_all = False
        ref = cls.env.ref
        Company = cls.env['res.company']
        cls.company = Company.create({'name': 'LC3 Co', 'country_id': ref('base.vn').id})
        cls.other = Company.create({'name': 'LC3 Other Co', 'country_id': ref('base.vn').id})
        Cal = cls.env['resource.calendar'].sudo()
        cls.cal = Cal.create({'name': 'LC3 Mon-Fri', 'company_id': cls.company.id, 'tz': TZ,
                              'attendance_ids': _attendance(range(5))})
        cls.company.resource_calendar_id = cls.cal
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def user(login, groups):
            return Users.create({
                'name': login, 'login': login, 'email': login, 'company_id': cls.company.id,
                'tz': TZ, 'company_ids': [(6, 0, [cls.company.id])],
                'group_ids': [(6, 0, [ref(g).id for g in groups])]})

        cls.u_me = user('lc3.me@example.invalid', ['base.group_portal'])
        cls.u_nobody = user('lc3.nobody@example.invalid', ['base.group_portal'])
        cls.u_nocountry = user('lc3.nocountry@example.invalid', ['base.group_portal'])

        Kind = cls.env['hr.leave.type'].sudo()
        cls.annual = Kind.create({'name': 'LC3 Annual', 'company_id': cls.company.id,
                                  'requires_allocation': False, 'leave_validation_type': 'hr',
                                  'color': 10})
        cls.halfkind = Kind.create({'name': 'LC3 Half', 'company_id': cls.company.id,
                                    'requires_allocation': False, 'leave_validation_type': 'hr',
                                    'request_unit': 'half_day'})
        cls.secret = Kind.create({'name': SECRET_KIND, 'company_id': cls.company.id,
                                  'requires_allocation': False, 'leave_validation_type': 'hr',
                                  'color': 3})

        def emp(name, company=None, country='VN', user_id=False):
            company = company or cls.company
            vals = {'name': name, 'company_id': company.id, 'tz': TZ,
                    'resource_calendar_id': cls.cal.id if company == cls.company
                    else company.resource_calendar_id.id}
            if user_id:
                vals['user_id'] = user_id
            if country:
                vals['payroll_country'] = country
            return Emp.create(vals)

        cls.make = staticmethod(emp)
        cls.me = emp('LC3 Me', user_id=cls.u_me.id)
        cls.alice = emp('LC3 Alice')
        cls.bruno = emp('LC3 Bruno')            # waiting
        cls.dave = emp('LC3 Dave')              # refused
        cls.erin = emp('LC3 Erin')              # cancelled
        cls.frank = emp('LC3 Frank')            # approved, archived later
        cls.gina = emp('LC3 Gina', country='SG')   # another country
        cls.zed = emp('LC3 Zed', company=cls.other)  # another company
        cls.hana = emp('LC3 Hana')              # secret kind and reason
        cls.ivan = emp('LC3 Ivan')              # half day
        cls.cross = emp('LC3 Cross')            # across the month end
        cls.nocountry = emp('LC3 Nocountry', country=False, user_id=cls.u_nocountry.id)

        ahead = (date.today().replace(day=1) + timedelta(days=75)).replace(day=1)
        cls.first = ahead
        cls.month = ahead.strftime('%Y-%m')
        cls.mon = ahead + timedelta(days=(7 - ahead.weekday()) % 7 + 7)
        cls.tue, cls.wed = cls.mon + timedelta(days=1), cls.mon + timedelta(days=2)
        cls.thu, cls.fri = cls.mon + timedelta(days=3), cls.mon + timedelta(days=4)
        cls.sat, cls.sun = cls.mon + timedelta(days=5), cls.mon + timedelta(days=6)
        z = pytz.timezone(TZ)

        def utc(d, t):
            return z.localize(datetime.combine(d, t)).astimezone(pytz.utc).replace(tzinfo=None)
        hol = cls.env['resource.calendar.leaves'].sudo().create({
            'name': 'LC3 Founders Day', 'calendar_id': cls.cal.id, 'company_id': cls.company.id,
            'date_from': utc(cls.wed, time(0, 0)), 'date_to': utc(cls.wed, time(23, 59, 59)),
            'time_type': 'leave'})
        hol.write({'date_from': utc(cls.wed, time(0, 0)), 'date_to': utc(cls.wed, time(23, 59, 59))})
        cls._no_route(cls.company)
        cls._no_route(cls.other)

        cls.l_alice = cls._leave(cls.alice, cls.annual, cls.mon, cls.sun, 'validate')
        cls._leave(cls.bruno, cls.annual, cls.mon, cls.mon, 'confirm')
        cls._leave(cls.dave, cls.annual, cls.mon, cls.mon, 'refuse')
        cls._leave(cls.erin, cls.annual, cls.mon, cls.mon, 'cancel')
        cls._leave(cls.frank, cls.annual, cls.mon, cls.mon, 'validate')
        cls.frank.active = False
        cls._leave(cls.gina, cls.annual, cls.mon, cls.mon, 'validate')
        cls._leave(cls.zed, cls.annual, cls.mon, cls.mon, 'validate')
        cls._leave(cls.hana, cls.secret, cls.thu, cls.thu, 'validate', reason=SECRET_REASON)
        cls.l_ivan = cls._leave(cls.ivan, cls.halfkind, cls.tue, cls.tue, 'validate', half=True)
        cls._leave(cls.me, cls.annual, cls.fri, cls.fri, 'validate')
        nxt = (ahead + timedelta(days=32)).replace(day=1)
        cls.next_month = nxt.strftime('%Y-%m')
        last = nxt - timedelta(days=1)
        while last.weekday() >= 5:
            last -= timedelta(days=1)
        first_next = nxt
        while first_next.weekday() >= 5:
            first_next += timedelta(days=1)
        cls._leave(cls.cross, cls.annual, last, first_next, 'validate')
        cls.last_day, cls.next_first = last, first_next

    @classmethod
    def _no_route(cls, company):
        process = cls.env['biz.approval.process']._by_key('leave')
        rows = cls.env['biz.approval.binding'].sudo().with_context(active_test=False).search(
            [('company_id', '=', company.id), ('process_id', '=', process.id)])
        rows.write({'active': False})

    @classmethod
    def _leave(cls, emp, kind, start, end, state='confirm', reason='LC3', half=False):
        vals = {'employee_id': emp.id, 'holiday_status_id': kind.id,
                'request_date_from': start, 'request_date_to': end, 'name': reason}
        if half:
            vals.update({'request_date_from_period': 'am', 'request_date_to_period': 'am'})
        lv = cls.env['hr.leave'].sudo().with_company(emp.company_id).with_context(
            leave_skip_state_check=True, mail_create_nolog=True).create(vals)
        if state != lv.state:
            lv.with_context(**{ENGINE_APPLY: True}).write({'state': state})
        return lv

    def _page(self, user=None, month=None, day=None, q=None, emp=None):
        user = user or self.u_me
        emp = emp or self.me
        return self.env['pb.leave.calendar.mine'].with_user(user).page(emp, month, day, q)

    def _away(self, d, **kw):
        page = self._page(month=d.strftime('%Y-%m'), day=d.isoformat(), **kw)
        return [p['name'] for p in page['day']['people']]


@tagged('post_install', '-at_install', 'portal3')
class TestLeaveCalendarFacts(LcFixture, TransactionCase):

    def setUp(self):
        super().setUp()
        if self.skip_all:
            self.skipTest('the payroll base module is not installed')

    def test_vietnamese_phone_weekdays_are_distinct(self):
        if not self.env['res.lang']._lang_get('vi_VN'):
            self.env['res.lang']._activate_lang('vi_VN')
        calendar = self.env['pb.leave.calendar.mine'].with_user(self.u_me).with_context(lang='vi_VN')
        page = calendar.page(self.me, self.month, self.fri.isoformat(), None)
        self.assertEqual(page['weekdays'], ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'])
        self.assertEqual(page['short_weekdays'], page['weekdays'])

    def test_calendar_without_a_language(self):
        calendar = self.env['pb.leave.calendar.mine'].with_user(self.u_me).with_context(lang=False)
        page = calendar.page(self.me, self.month, self.fri.isoformat(), None)
        self.assertEqual(len(page['weekdays']), 7)
        self.assertEqual(page['short_weekdays'], [wd[:1] for wd in page['weekdays']])

    def test_01_only_approved_same_country_same_company_active(self):
        names = self._away(self.mon)
        self.assertEqual(names, ['LC3 Alice'])
        # the person themself, marked
        page = self._page(month=self.month, day=self.fri.isoformat())
        mine = [p for p in page['day']['people'] if p['name'] == 'LC3 Me']
        self.assertTrue(mine and mine[0]['you'])
        for gone in ('LC3 Bruno', 'LC3 Dave', 'LC3 Erin', 'LC3 Frank', 'LC3 Gina', 'LC3 Zed'):
            self.assertNotIn(gone, self._away(self.mon))

    def test_02_weekend_and_holiday_days_are_not_away_days(self):
        self.assertIn('LC3 Alice', self._away(self.mon))
        self.assertIn('LC3 Alice', self._away(self.thu))
        self.assertNotIn('LC3 Alice', self._away(self.wed), 'a holiday on her calendar')
        self.assertNotIn('LC3 Alice', self._away(self.sat))
        self.assertNotIn('LC3 Alice', self._away(self.sun))

    def test_03_half_day_and_range(self):
        page = self._page(month=self.month, day=self.tue.isoformat())
        ivan = [p for p in page['day']['people'] if p['name'] == 'LC3 Ivan'][0]
        self.assertEqual(ivan['part_label'], 'Half day')
        alice = [p for p in page['day']['people'] if p['name'] == 'LC3 Alice'][0]
        self.assertEqual(alice['part_label'], '')
        self.assertTrue(alice['range'])

    def test_04_month_boundary(self):
        self.assertIn('LC3 Cross', self._away(self.last_day))
        self.assertIn('LC3 Cross', self._away(self.next_first))
        page = self._page(month=self.next_month)
        self.assertTrue(any(c.get('total') for w in page['weeks'] for c in w))

    def test_05_timezone_today(self):
        class FakeDT(datetime):
            @classmethod
            def utcnow(cls):
                return datetime(2026, 12, 15, 20, 0)
        model = self.env['pb.leave.calendar.mine']
        with patch.object(leave_calendar_mine, 'datetime', FakeDT):
            self.emp_sydney = self.make('LC3 Sydney')
            self.emp_sydney.tz = 'Australia/Sydney'
            self.emp_la = self.make('LC3 La')
            self.emp_la.tz = 'America/Los_Angeles'
            self.assertEqual(model._lcm_today(self.emp_sydney), date(2026, 12, 16))
            self.assertEqual(model._lcm_today(self.emp_la), date(2026, 12, 15))

    def test_06_bad_month_falls_back_to_this_month(self):
        this = date.today().strftime('%Y-%m')
        for bad in ('zzz', '', '2026-13', '1999-01', '2099-01', '2026-1', None, '2026-01-05'):
            self.assertEqual(self._page(month=bad)['month'], this, bad)
        self.assertEqual(self._page(month=self.month)['month'], self.month)
        # the ends of the range
        page = self._page(month=this)
        self.assertTrue(page['prev_url'] and page['next_url'])

    def test_07_empty_country(self):
        page = self._page(user=self.u_nocountry, emp=self.nocountry)
        self.assertTrue(page['no_country'])
        self.assertNotIn('weeks', page)
        self.assertNotIn('days', page)
        self.assertNotIn('away_today', page)

    def test_08_the_session_owns_the_employee(self):
        model = self.env['pb.leave.calendar.mine']
        self.assertIsNone(model.with_user(self.u_me).page(self.env['hr.employee'], None))
        # somebody else's employee record is not accepted
        self.assertIsNone(model.with_user(self.u_me).page(self.alice, None))
        self.assertIsNone(model.with_user(self.u_nobody).page(self.me, None))

    def test_09_no_kind_in_the_facts(self):
        page = self._page(month=self.month, day=self.thu.isoformat())
        self.assertIn('LC3 Hana', [p['name'] for p in page['day']['people']])
        text = repr(page)
        self.assertNotIn(SECRET_KIND, text)
        self.assertNotIn(SECRET_REASON, text)
        self.assertNotIn('color', text)
        for w in page['weeks']:
            for c in w:
                for p in c.get('shown', []):
                    self.assertFalse({'kind', 'color', 'reason', 'state'} & set(p))

    def test_10_search_and_caps(self):
        page = self._page(month=self.month, day=self.mon.isoformat(), q='alice')
        self.assertEqual([p['name'] for p in page['day']['people']], ['LC3 Alice'])
        none = self._page(month=self.month, day=self.mon.isoformat(), q='nobody-called-this')
        self.assertFalse(none['day']['people'])
        self.assertFalse(none['visible_any'])
        # more than three people on a day: three named, then "+N more"
        for i in range(5):
            self._leave(self.make('LC3 Many %d' % i), self.annual, self.tue, self.tue, 'validate')
        page = self._page(month=self.month, day=self.tue.isoformat())
        cell = [c for w in page['weeks'] for c in w if c.get('date') == self.tue.isoformat()][0]
        self.assertEqual(len(cell['shown']), 3)
        self.assertTrue(cell['more'].startswith('+'))
        self.assertEqual(cell['total'], 7)

    def test_12_half_day_today_is_not_back_tomorrow(self):
        with patch.object(leave_calendar_mine.PbLeaveCalendarMine, '_lcm_today',
                          return_value=self.tue):
            page = self._page(month=self.month)
        ivan = [p for p in page['away_today'] if p['name'] == 'LC3 Ivan'][0]
        self.assertEqual(ivan['part_label'], 'Half day')
        self.assertEqual(ivan['back_label'], '')
        alice = [p for p in page['away_today'] if p['name'] == 'LC3 Alice'][0]
        self.assertTrue(alice['back_label'].startswith('Back on'))

    def test_13_today_note_is_true_on_a_day_off(self):
        def note(day):
            with patch.object(leave_calendar_mine.PbLeaveCalendarMine, '_lcm_today',
                              return_value=day):
                return self._page(month=self.month, q='zzzz-nobody')['today_note']
        quiet = self.mon + timedelta(days=7)      # a working day, nobody away
        self.assertEqual(note(quiet), 'Everyone is in today')
        self.assertEqual(note(self.sat), 'Today is not a working day.')
        self.assertEqual(note(self.wed), 'Today is a holiday: LC3 Founders Day.')

    def test_holiday_names_need_a_verified_work_calendar(self):
        with patch.object(leave_calendar_mine.PbLeaveCalendarMine, '_lcm_today',
                          return_value=self.wed), patch.object(
                type(self.env['pb.holidays']), '_own_calendar', return_value=None):
            page = self._page(month=self.month, day=self.wed.isoformat())
        self.assertNotIn('LC3 Founders Day', repr(page))
        self.assertFalse(page['day']['holiday'])
        self.assertTrue(page['has_any'], 'The approved leave list is still available')

    def test_14_month_label_and_default_day(self):
        page = self._page(month=self.month)
        self.assertEqual(page['month_label'],
                         '%s %s' % (self.first.strftime('%B'), self.first.year))
        self.assertTrue(page['day'], 'the opened day always exists')

    def test_11_query_count_does_not_grow_with_people(self):
        def count():
            self.env.flush_all()
            self._page(month=self.month, day=self.tue.isoformat())    # warm
            self.env.flush_all()
            before = self.cr.sql_log_count
            self._page(month=self.month, day=self.tue.isoformat())
            return self.cr.sql_log_count - before
        few = count()
        for i in range(40):
            e = self.make('LC3 Crowd %02d' % i)
            self._leave(e, self.annual, self.tue, self.thu, 'validate')
        many = count()
        self.assertEqual(few, many, 'the page reads per person')


@tagged('post_install', '-at_install', 'portal3')
class TestLeaveCalendarPage(LcFixture, HttpCase):

    def setUp(self):
        super().setUp()
        if self.skip_all:
            self.skipTest('the payroll base module is not installed')

    def _login(self, user):
        secret = secrets.token_urlsafe(18)
        user.sudo().password = secret
        self.authenticate(user.login, secret)

    def test_20_rendered_page_has_names_and_dates_and_nothing_else(self):
        self._login(self.u_me)
        url = '/my/leave-calendar?month=%s&day=%s' % (self.month, self.thu.isoformat())
        res = self.url_open(url)
        self.assertEqual(res.status_code, 200)
        html = res.text
        self.assertIn('LC3 Hana', html)
        self.assertIn('LC3 Alice', html)
        for hidden in (SECRET_KIND, SECRET_REASON, 'LC3 Annual', 'LC3 Bruno', 'LC3 Dave',
                       'LC3 Erin', 'LC3 Frank', 'LC3 Gina', 'LC3 Zed'):
            self.assertNotIn(hidden, html, hidden)
        self.assertIn('Vietnam', html)
        half = self.url_open('/my/leave-calendar?month=%s&day=%s' % (self.month, self.tue.isoformat()))
        self.assertIn('Half day', half.text)
        self.assertIn('You', self.url_open(
            '/my/leave-calendar?month=%s&day=%s' % (self.month, self.fri.isoformat())).text)

    def test_employee_holiday_page_and_home_counter(self):
        today = date.today()
        # A date in the current year, before the future leave fixtures.
        self.env['pb.holidays']._create_one_row(
            self.company, self.cal, 'My calendar only', today, today)
        self.env['resource.calendar.leaves'].sudo().with_company(self.other).create({
            'name': 'Other company only', 'calendar_id': False, 'time_type': 'leave',
            'date_from': datetime.combine(today, time(1)),
            'date_to': datetime.combine(today, time(10))})

        for user, expected in ((self.u_me, 1 + int(self.wed.year == today.year)),
                               (self.u_nobody, 0)):
            self._login(user)
            res = self.url_open('/my/holidays?year=%s&company_id=%s' % (today.year, self.other.id))
            self.assertEqual(res.status_code, 200)
            self.assertNotIn('Other company only', res.text)
            self.assertNotIn(self.other.name, res.text)
            self.assertEqual('My calendar only' in res.text, bool(expected))
            counts = self.make_jsonrpc_request('/my/counters', {'counters': ['pb_holidays_count']})
            self.assertEqual(counts['pb_holidays_count'], expected)

    def test_21_no_country_and_no_employee(self):
        self._login(self.u_nocountry)
        res = self.url_open('/my/leave-calendar')
        self.assertEqual(res.status_code, 200)
        self.assertIn('Your country of work is not set yet. Please ask HR to add it.', res.text)
        self.assertNotIn('LC3 Alice', res.text)
        self._login(self.u_nobody)
        res = self.url_open('/my/leave-calendar', allow_redirects=False)
        self.assertIn(res.status_code, (301, 302, 303))
        self.assertTrue(res.headers['Location'].rstrip('/').endswith('/my'))

    def test_22_bad_values_never_500(self):
        self._login(self.u_me)
        for qs in ('month=zzz', 'month=2099-01&day=nonsense', 'day=1999-01-01',
                   'q=%%00%%27%%22%%3Cb%%3E', 'month=%s&q=%s' % (self.month, 'x' * 500)):
            res = self.url_open('/my/leave-calendar?' + qs)
            self.assertEqual(res.status_code, 200, qs)

    def test_23_home_tile_is_registered_at_its_place(self):
        from odoo.addons.pb_me_portal.models import pb_me_home
        meta = pb_me_home.TILES['/my/leave-calendar']
        self.assertEqual(meta['group'], 'time')
        self.assertEqual(meta['seq'], pb_me_home.GROUPS.index('time') * 100 + 10)
        shown = self.env['pb.me.home'].tile_meta('/my/leave-calendar')
        self.assertEqual(shown['title'], 'Leave calendar')
        self.assertEqual(shown['text'], 'See who is away')
        self._login(self.u_me)
        home = self.url_open('/my/home').text
        self.assertIn('/my/holidays', home)
        self.assertIn('/my/leave-calendar', home)


@tagged('post_install', '-at_install', 'portal3')
class TestLeaveCalendarWords(TransactionCase):
    """The words: both language files carry every new string with the three
    things the loader needs; no vendor name anywhere a person reads."""

    FILES = ('vi_VN.po', 'id_ID.po')

    def _new_entries(self, po):
        keep = []
        for e in po:
            places = ' '.join(o[0] for o in e.occurrences)
            if 'leave_calendar_mine.py' in places or 'portal_my_leave_calendar' in places \
                    or 'lc_' in places or 'leave_calendar' in places:
                keep.append(e)
        return keep

    def test_30_po_entries(self):
        root = Path(get_module_path('pb_timeoff'))
        for name in self.FILES:
            po = polib.pofile(str(root / 'i18n' / name))
            entries = self._new_entries(po)
            self.assertGreater(len(entries), 20, name)
            for e in entries:
                self.assertTrue((e.comment or '').startswith('module: pb_timeoff'), e.msgid)
                self.assertTrue(e.msgstr, '%r is untranslated in %s' % (e.msgid, name))
                self.assertNotRegex(e.msgstr.lower(), r'\bodoo\b')
                if any(o[0].startswith('code:') for o in e.occurrences):
                    self.assertTrue('odoo-python' in (e.comment or '')
                                    or 'odoo-javascript' in (e.comment or ''), e.msgid)

    def test_31_every_new_word_is_in_both_files(self):
        import ast
        import re
        root = Path(get_module_path('pb_timeoff'))
        src = (root / 'models' / 'leave_calendar_mine.py').read_text(encoding='utf-8')
        pattern = re.compile(r'''\b_\(\s*(?P<q>'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")\s*[,)]''')
        code = {ast.literal_eval(m.group('q')) for m in pattern.finditer(src)}
        view = (root / 'views' / 'portal_leave_calendar.xml').read_text(encoding='utf-8')
        for name in self.FILES:
            have = {e.msgid for e in polib.pofile(str(root / 'i18n' / name))}
            self.assertFalse(sorted(code - have), name)
            for sentence in ('Leave calendar', 'Away today', 'Today',
                             'Search by name', 'Skip to the day\'s list', 'Nobody is away this month.', 'Day by day',
                             'Your country of work is not set yet. Please ask HR to add it.'):
                self.assertIn(sentence, have, name)
                self.assertIn(sentence, view)

    def test_32_no_vendor_name_for_a_reader(self):
        import re
        root = Path(get_module_path('pb_timeoff'))
        view = (root / 'views' / 'portal_leave_calendar.xml').read_text(encoding='utf-8')
        # comments are for engineers; look at text and attribute values only
        body = re.sub(r'<!--.*?-->', '', view, flags=re.S)
        self.assertNotRegex(body, r'(?i)>[^<]*\bodoo\b[^<]*<')
        src = (root / 'models' / 'leave_calendar_mine.py').read_text(encoding='utf-8')
        for m in re.finditer(r'''_\(\s*(['"])(.*?)\1''', src):
            self.assertNotRegex(m.group(2), r'(?i)\bodoo\b')
