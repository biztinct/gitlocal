"""ATTREVIEW V6 — every screen that says "late" on a day with approved leave for
part of it reads the day's own figure; live, the same rule. Shift 08:00-17:00,
break 12:00-13:00."""
import logging
from datetime import timedelta
from unittest.mock import patch

from freezegun import freeze_time

from odoo.tests.common import tagged
from odoo.tools.misc import file_path
from odoo.tools.translate import TranslationImporter

from .test_part_day_leave import PartDayLeaveCase

_logger = logging.getLogger(__name__)


@tagged('post_install', '-at_install', 'attreview6')
class TestLateOnLeaveDay(PartDayLeaveCase):

    def setUp(self):
        super().setUp()
        self.Engine = self.env['pb.attendance.exception.engine'].sudo()
        Rule = self.env['pb.attendance.rule'].sudo()
        Rule.search([]).write({'active': False})
        Rule.create({'name': 'DEMO grace', 'company_id': self.company.id, 'grace_in_minutes': 15,
                     'grace_out_minutes': 15, 'open_checkout_hours': 16})

    def _late(self, shift, arrived=None, now=None):
        found = self.Engine._leave_late(shift, {shift.id: arrived and self._at(self.day, arrived)},
                                        now and self._at(self.day, now))
        return found.get(shift.id)

    # ------------------------------------------------------------- the rule
    CASES = [('am', '13:20', 20), ('am', '12:40', 0), ((9., 11.), '11:10', 70), ((9., 11.), '08:50', 50),
             ((9., 11.), '10:00', 60), ('pm', '08:20', 20), ((8., 10.), '10:30', 30), ((10., 12.), '13:20', 140)]

    def test_live_figure_is_the_figure_of_the_result(self):
        for n, (part, first, minutes) in enumerate(self.CASES):
            with self.subTest(part=part, first=first):
                self.day += timedelta(days=1 if n else 0)
                while self.day.weekday() > 4:
                    self.day += timedelta(days=1)
                self._leave(part)
                shift = self._shift()
                self.assertAlmostEqual(self._late(shift, first), minutes)
                self._matched(shift, first, '17:00' if part != 'pm' else '12:00')
                saved = shift.pb_attendance_id._pb_policy_values()['late_minutes']
                self.assertAlmostEqual(saved, minutes)
                self.assertEqual(shift._pb_saved_late_minutes(), saved)
                self.assertEqual(self._late(shift, '09:59'), saved, 'the result wins over any other time')

    def test_no_rules_same_figure_from_the_working_hours(self):
        for n, (part, first, minutes) in enumerate(self.CASES):
            day = self.day + timedelta(days=n + (2 if n > 4 else 0))
            self._leave(part, day=day)
            shift = self._shift(day=day)
            shift.pb_policy_id = False
            found = self.Engine._leave_late(shift, {shift.id: self._at(day, first)})
            self.assertAlmostEqual(found[shift.id], minutes, msg=(part, first))

    def test_late_so_far(self):
        self._leave('am')
        self._leave((15., 16.))
        shift = self._shift()
        for rules in (True, False):
            if not rules:
                shift.pb_policy_id = False
            seen = [self._late(shift, now=at) for at in ('08:40', '11:59', '12:30', '13:00', '13:20', '15:30', '16:20')]
            self.assertEqual(seen, [0, 0, 0, 0, 20, 0, 140], rules)

    def test_no_answer_without_approved_part_day_leave(self):
        shift = self._shift()
        self.assertIsNone(self._late(shift, '08:40'))
        leave = self._leave('am', approve=False)
        self.assertIsNone(self._late(shift, '08:40'))
        self._decide(leave, 'refuse')
        self._leave('day')
        self.assertIsNone(self._late(shift, '08:40'))

    def test_leave_over_the_whole_shift_in_hours_stays_as_it_was(self):
        self._leave((8., 17.))
        shift = self._shift()
        self.assertIsNone(self._late(shift, '13:20'), 'a clash with clock records, as in the result')
        self.assertEqual(self._late(shift, now='13:20'), 0)

    def test_result_that_no_longer_fits_the_leave(self):
        shift = self._clocked('13:20', '17:00')
        self.assertEqual(shift.pb_attendance_id._pb_policy_values()['late_minutes'], 320)
        self._leave('am')
        self.assertEqual(self._late(shift, '13:20'), 20, 'live until the day is calculated again')

    def test_closed_day_keeps_its_result(self):
        shift = self._clocked('13:20', '17:00')
        self._close_week()
        self._leave('am')
        self.assertEqual(self._late(shift, '13:20'), 320)

    def test_night_shift(self):
        night = self._evening(True, 22., 6., (4., 1.), 8., 'night')
        self._leave((22., 24.))
        shift = self._on(night, '22:00', '+06:00')
        late = self.Engine._leave_late(shift, {shift.id: self._at(self.day + timedelta(days=1), '00:20')})
        self.assertEqual(late, {shift.id: 20})

    # ----------------------------------------------------------- the screens
    def _today_row(self, now, *punches, leave=None):
        """The Today board's row, at a moment of the seeded day."""
        if 'pb.today' not in self.env:
            self.skipTest('The Today board needs pb_today.')
        shift = self.env['hr.shift.planning'].search([('employee_id', '=', self.employee.id), ('date', '=', self.day)])
        atts = self.env['hr.attendance'].sudo().search([('employee_id', '=', self.employee.id)], order='check_in')
        return self.env['pb.today'].sudo()._row(self.employee, list(shift), list(atts), leave, 15,
                                                self._at(self.day, now), True)

    def _in(self, clock, out=None):
        return self.env['hr.attendance'].sudo().create({
            'employee_id': self.employee.id, 'check_in': self._at(self.day, clock),
            'check_out': out and self._at(self.day, out)})

    def test_today_board(self):
        leave = self._leave('am')
        self._shift()

        def seen(now):
            row = self._today_row(now, leave=leave)
            return row['state'], row['is_late'], row['minutes_late']
        self.assertEqual(seen('08:40'), ('on_leave', False, 0))
        self.assertEqual(seen('13:10'), ('on_leave', False, 0))
        self.assertEqual(seen('13:30'), ('not_started', True, 30))
        self._in('13:20')
        self.assertEqual(seen('14:00'), ('on_shift', True, 20))

    def test_today_board_without_leave_is_unchanged(self):
        self._shift()
        self.assertEqual([self._today_row(at)['minutes_late'] for at in ('08:10', '08:40')], [0, 40])
        self._in('08:25')
        row = self._today_row('09:00')
        self.assertEqual((row['state'], row['minutes_late']), ('on_shift', 25))

    def test_my_team_page(self):
        if 'pb.me.team' not in self.env:
            self.skipTest('The My team page needs pb_me_team.')
        boss = self._person('DEMO Boss', '0880109')
        self.employee.parent_id = boss
        self.env.user.tz = 'Asia/Ho_Chi_Minh'
        Team = self.env['pb.me.team'].sudo()

        def seen(now):
            with patch.object(type(Team), '_clock_in_use', lambda *a, **k: True):
                row = Team.today(boss, now=self._at(self.day, now))['rows'][0]
            return row['status'], row.get('since')
        leave = self._leave('am')
        self._shift()
        self.assertEqual([seen(at) for at in ('09:00', '12:30', '13:10')], [('leave', None)] * 3)
        self.assertEqual(seen('13:30'), ('late', None), 'the leave is over: due, as on Today')
        self.assertEqual(self._today_row('13:30', leave=leave)['is_late'], True)
        punch = self._in('13:20')
        self.assertEqual(seen('14:00'), ('late', '13:20'))
        punch.check_in = self._at(self.day, '13:05')
        self.assertEqual(seen('14:00'), ('in', '13:05'))
        self.env['hr.shift.planning'].search([('employee_id', '=', self.employee.id)]).action_cancel()
        self.assertEqual(seen('14:00'), ('in', '13:05'), 'from the working hours')
        punch.check_out = self._at(self.day, '15:00')
        self.assertEqual(seen('16:00'), ('leave', None), 'as before')
        self._decide(leave, 'refuse')
        self.assertEqual(seen('16:00'), ('out', '13:05'))

    def test_my_team_page_with_two_leaves(self):
        if 'pb.me.team' not in self.env:
            self.skipTest('The My team page needs pb_me_team.')
        boss = self._person('DEMO Boss', '0880109')
        self.employee.parent_id = boss
        self.env.user.tz = 'Asia/Ho_Chi_Minh'
        Team, clock = self.env['pb.me.team'].sudo(), [True]

        def seen(now):
            with patch.object(type(Team), '_clock_in_use', lambda *a, **k: clock[0]):
                out = Team.today(boss, now=self._at(self.day, now))
            self.assertEqual(out['counts'][out['rows'][0]['status']], 1)
            return out['rows'][0]['status']
        self._leave('am')
        self._leave((15., 16.))
        self._shift()
        # not in yet: due after the first leave, away again in the second
        self.assertEqual([seen(at) for at in ('10:00', '13:30', '15:30', '16:30')], ['leave', 'late', 'leave', 'late'])
        clock[0] = False
        self.assertEqual(seen('13:30'), 'leave', 'no clock-ins here: nobody is late')
        clock[0] = True
        self._in('13:05')
        self.assertEqual([seen(at) for at in ('14:00', '15:30', '16:30')], ['in', 'leave', 'in'])

    def test_my_team_words(self):
        if 'pb.me.team' not in self.env:
            self.skipTest('The My team page needs pb_me_team.')
        for lang, words in (('en_US', 'Late · no clock-in yet'), ('vi_VN', 'Trễ · chưa chấm công'),
                            ('id_ID', 'Terlambat · belum absen masuk')):
            if lang != 'en_US':
                self.env['res.lang']._activate_lang(lang)
                po = TranslationImporter(self.env.cr)
                po.load_file(file_path('pb_me_team/i18n/%s.po' % lang), lang)
                po.save()
                self.env.invalidate_all()
            page = self.env['ir.qweb'].with_context(lang=lang)._render('pb_me_team.pbmt_status', {'r': {'status': 'late'}})
            self.assertIn(words, str(page))

    def _sheet(self):
        if 'pb.time.review' not in self.env:
            self.skipTest('Timesheets need pb_time_hub.')
        iso = self.day.isoformat()
        rows = self.env['pb.time.review'].with_context(lang='en_US').get_day(iso, iso, iso, sheet=True, employee_id=self.employee.id)['rows']
        return rows[0]

    def test_timesheets(self):
        self._leave((9., 11.))
        shift = self._clocked('11:10', '17:00')
        # what the Exceptions tab needs to judge a day
        shift.write({'actual_check_in': self._at(self.day, '11:10')})
        row = self._sheet()
        self.assertEqual((row['late'], row['status']['label'], row['state_key']), (70, 'Late 70 min', 'fix'))
        self.assertEqual(row['exception']['kind'], 'late', 'the Exceptions list itself stays as it is')
        self.assertIn({'t': 'late', 's': 600, 'e': 670}, row['parts'])

    def test_timesheets_leave_over_the_start(self):
        self._leave('am')
        shift = self._clocked('13:20', '17:00')
        self.assertEqual(self._sheet()['late'], 0, 'a day the Exceptions tab does not judge')
        shift.write({'actual_check_in': self._at(self.day, '13:20')})
        row = self._sheet()
        self.assertEqual((row['late'], row['state_key'], row['exception']), (20, 'review', None))

    def test_timesheets_without_leave_is_unchanged(self):
        shift = self._clocked('08:40', '17:00')
        shift.write({'actual_check_in': self._at(self.day, '08:40')})
        row = self._sheet()
        self.assertEqual((row['late'], row['state_key'], row['flags']['late']), (40, 'fix', True))
        self.assertIn({'t': 'late', 's': 480, 'e': 520}, row['parts'])

    # ------------------------------------------------- reads per page
    PARTS = ['am', 'pm', (9., 11.), (8., 10.), (15., 17.)]

    def _crowd(self, size, start=0):
        """People with five days each; every second one without rules on the
        shift, some without a shift at all on the last day."""
        people = self.env['hr.employee']
        for i in range(start, start + size):
            person = self._person('DEMO Crowd %02d' % i, '66%05d' % i)
            person.write({'department_id': self.department.id, 'parent_id': self.boss.id})
            people |= person
            for n in range(5):
                day = self.day + timedelta(days=n)
                shift = self._shift(person, day)
                if i % 2:
                    shift.pb_policy_id = False
                attendance = self.env['hr.attendance'].sudo().create({
                    'employee_id': person.id, 'check_in': self._at(day, '13:20'),
                    'check_out': n < 4 and self._at(day, '17:00')})
                shift.actual_check_in = attendance.check_in
                if n == 4 and i % 4 > 1:
                    shift.action_cancel()
        return people

    def _pages(self):
        iso, last = self.day.isoformat(), (self.day + timedelta(days=6)).isoformat()
        friday = self.day + timedelta(days=4)
        now = self._at(friday, '14:00')
        team = self.env['hr.employee'].search([('parent_id', '=', self.boss.id)])
        out = {}
        if 'pb.time.review' in self.env:
            Review = self.env['pb.time.review'].with_context(lang='en_US')
            only = {'department': [self.department.id]}
            out['hours grid'] = lambda: Review.get_period(iso, last, only)
            out['excel'] = lambda: Review.export_view(iso, last, only)
            out['day sheet'] = lambda: Review.get_day(iso, last, friday.isoformat(), only, sheet=True)
            out['person'] = lambda: Review.get_day(iso, last, iso, sheet=True, employee_id=team[0].id)
        if 'pb.today' in self.env:
            def today():
                with freeze_time(now):
                    return self.env['pb.today'].sudo().get_today_data(self.department.id, friday.isoformat())
            out['today'] = today
        if 'pb.me.team' in self.env:
            Team = self.env['pb.me.team'].sudo()

            def my_team():
                with patch.object(type(Team), '_clock_in_use', lambda *a, **k: True):
                    return Team.today(self.boss, now=now)
            out['my team'] = my_team
        if 'pb.home.team' in self.env:
            state = {'reports': team, 'ids': set(team.ids), 'today': friday, 'now': now}
            out['home team'] = lambda: self.env['pb.home.team'].sudo()._today(state)
        return out

    def _counts(self):
        counts = {}
        for name, page in self._pages().items():
            page()              # what is read once per server
            self.env.flush_all()
            self.env.invalidate_all()
            before = self.env.cr.sql_log_count
            page()
            counts[name] = self.env.cr.sql_log_count - before
        return counts

    def test_reads_do_not_grow_with_leave_days_or_people(self):
        self.env.user.tz = 'Asia/Ho_Chi_Minh'
        self.department = self.env['hr.department'].create({'name': 'DEMO crowd', 'company_id': self.company.id})
        self.boss = self._person('DEMO Boss', '0889999')

        def off(people, days):
            for i, person in enumerate(people):
                for n in days:
                    self._leave(self.PARTS[(i + n) % 5] if n < 4 else 'am', person, self.day + timedelta(days=n))
        few = self._crowd(4)
        none = self._counts()
        off(few, [4])
        some = self._counts()
        off(few, [0, 1, 2, 3])
        many = self._counts()
        extra = self._crowd(8, 4)
        off(extra, range(5))
        crowd = self._counts()
        self.env.cr.execute("UPDATE hr_leave SET state='cancel' WHERE employee_id IN %s", (tuple((few | extra).ids),))
        self.env.invalidate_all()
        plain = self._counts()
        _logger.info('Reads per page: none %s, a leave day each %s, five each %s, 12 people %s, 12 without %s',
                     none, some, many, crowd, plain)
        for page in none:
            with self.subTest(page=page):
                self.assertLessEqual(abs(many[page] - some[page]), 6, 'more leave days')
                # My team asks per face whether the reader may see it, with or
                # without leave; nothing else grows
                faces = 8 if page == 'my team' else 0
                self.assertLessEqual(plain[page] - none[page], faces, 'more people, no leave')
                self.assertLessEqual(crowd[page] - many[page], faces, 'more people with leave')
                self.assertLessEqual(crowd[page] - plain[page], 30, 'what leave costs a page')
