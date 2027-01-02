# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""PAYAI DESK P1 - "Right now" for the Time screen (time_hub_learn.py) and the
name of the open tab the screen gives the learning helper (time_hub.js)."""
import re
from datetime import date, datetime, time, timedelta
from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged
from odoo.tools import file_open


@tagged('post_install', '-at_install')
class TestLearnRightNow(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Hub = cls.env['pb.time.hub']
        cls.week = date(2019, 3, 4)          # a Monday, long closed elsewhere
        cls.officer = cls._user('desk_p1_officer', ['hr_attendance.group_hr_attendance_officer'])
        cls.plain = cls._user('desk_p1_plain', [])

    @classmethod
    def _user(cls, login, groups):
        ids = [cls.env.ref(g).id for g in ['base.group_user'] + groups]
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': login, 'login': login, 'group_ids': [(6, 0, ids)],
            'company_id': cls.env.company.id, 'company_ids': [(6, 0, [cls.env.company.id])]})

    def _items(self, n=None, user=None, today=None):
        hub = self.Hub.with_user(user or self.officer)
        with patch('odoo.fields.Date.context_today', return_value=today or self.week):
            if n is None:
                return hub.learn_right_now()
            with patch.object(type(self.Hub), '_path_exceptions', return_value=(n, False)) as spy:
                out = hub.learn_right_now()
            self.assertEqual(spy.call_args.args[-3:], (self.week, self.week + timedelta(days=6), {}))
            return out

    def test_01_the_sentence(self):
        for n, en, vi in ((4, '4 entries need fixing this week', 'Tuần này có 4 mục cần sửa'),
                          (1, '1 entry needs fixing this week', 'Tuần này có 1 mục cần sửa')):
            item, = self._items(n)
            self.assertEqual((item['key'], item['count'], item['severity']), ('to_fix', n, 'warn'))
            self.assertEqual(item['text'], {'en': en, 'vi': vi})

    def test_02_nothing_to_fix_asks_for_nothing(self):
        item, = self._items(0)
        self.assertEqual((item['count'], item['severity'], item['action']), (0, 'ok', None))
        self.assertTrue(item['text']['en'] and item['text']['vi'])

    def test_03_any_day_of_the_week_counts_monday_to_sunday(self):
        with patch.object(type(self.Hub), '_path_exceptions', return_value=(2, False)) as spy, \
                patch('odoo.fields.Date.context_today', return_value=self.week + timedelta(days=6)):
            self.Hub.with_user(self.officer).learn_right_now()
        self.assertEqual(spy.call_args.args[-3:-1], (self.week, self.week + timedelta(days=6)))

    def test_04_the_same_number_as_the_exceptions_tab(self):
        emp = self.env['hr.employee'].create({
            'name': 'DEMO Desk One', 'company_id': self.env.company.id, 'tz': 'UTC'})
        tmpl = self.env['hr.shift.template'].create({
            'name': 'DEMO Desk Day', 'code': 'DSKP1', 'start_hour': 8.0, 'end_hour': 16.0,
            'is_overnight': False, 'shift_type': 'morning', 'company_id': self.env.company.id})
        for i in range(2):
            d = self.week + timedelta(days=i)
            self.env['hr.shift.planning'].create({
                'employee_id': emp.id, 'shift_template_id': tmpl.id, 'date': d,
                'start_datetime': datetime.combine(d, time(8, 0)),
                'end_datetime': datetime.combine(d, time(16, 0)), 'state': 'published'})
        item, = self._items()
        board = self.Hub.with_user(self.officer).get_hub_summary(False, self.week.isoformat(), False)
        self.assertGreaterEqual(item['count'], 2)
        self.assertEqual(item['count'], board['open_exceptions'])

    def test_05_the_button_opens_exceptions_for_everybody_this_week(self):
        act = self._items(3)[0]['action']
        self.assertEqual((act['kind'], act['focus']), ('open', 'this_week'))
        self.assertTrue(self.env.ref(act['xmlid'], raise_if_not_found=False))
        if self.env.ref('pb_mission.action_pb_workforce', raise_if_not_found=False):
            self.assertEqual((act['xmlid'], act['lens'], act['context']),
                             ('pb_mission.action_pb_workforce', 'time', {'pb_lens': 'exceptions'}))
        else:
            self.assertEqual((act['lens_key'], act['lens']), ('pb_lens', 'exceptions'))

    def test_06_only_officers(self):
        with self.assertRaises(AccessError):
            self._items(user=self.plain)

    def test_07_the_guide_never_counts_and_the_card_asks_alone(self):
        if 'learn.guide' not in self.env:
            self.skipTest('the learning module is not installed')
        Guide = self.env['learn.guide'].with_user(self.officer).with_context(lang='en_US')
        with patch.object(type(self.Hub), '_path_exceptions', return_value=(9, False)) as spy:
            out = Guide.guide('wftime')
            self.assertEqual(spy.call_count, 0, 'the count ran inside the Guide call')
            self.assertEqual(out['right_now'], {'ok': False, 'items': [], 'provider': True, 'lazy': True})
            self.assertTrue(out['fields'])
            now = Guide.rpc_right_now('wftime')
            self.assertEqual(spy.call_count, 1)
        self.assertEqual(now['missing'], [])
        self.assertTrue(now['right_now']['ok'])
        self.assertEqual(now['right_now']['items'][0]['text'], '9 entries need fixing this week')
        now = Guide.with_user(self.plain).rpc_right_now('wftime')
        self.assertEqual((now['right_now']['items'], now['missing']), ([], ['right_now: no access']))

    def test_08_the_screen_names_its_tab(self):
        with file_open('pb_time_hub/static/src/js/time_hub.js') as f:
            js = f.read()
        self.assertIn('useEffect((lens) => { this._publishTab(lens); }, () => [this.state.lens])', js)
        body = re.search(r'_publishTab\(lens\) \{.*?\n    \}\n', js, re.S).group(0)
        self.assertIn('if (!this.props.embedded) { return; }', body)
        self.assertIn('queueMicrotask', body)
        self.assertIn('startsWith("this_week:")', js)
