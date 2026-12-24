"""Review real settings with an administrator who can also see a second company."""
from datetime import timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from .test_time_packs import TimePackCase


@tagged('post_install', '-at_install')
class TestRosterPacks(TimePackCase, TransactionCase):
    def employee(self, name='Example worker', company=None, department=None):
        return self.env['hr.employee'].create(dict(name=name, company_id=(company or self.company).id,
            department_id=department.id if department else False))

    def roster(self, person, day, **extra):
        grid = self.env['hr.shift.planning.grid']
        shift = self.env['hr.shift.template'].browse(self.shift)
        start, end = grid._pb_shift_window(shift, day, grid._pb_shift_tzname(person))
        return self.env['hr.shift.planning'].with_company(self.company).create(dict(
            employee_id=person.id, company_id=self.company.id, date=day, shift_template_id=self.shift,
            start_datetime=start, end_datetime=end, **extra))

    def review(self, answer):
        return next(r for r in self.service.review_settings()['rows'] if r['id'] == answer.id)

    def save_checked(self, pack, answer, codes=()):
        current = self.review(answer)
        self.assertEqual(current['kind'], 'draft', current)
        self.assertFalse(current['blocked'], current)
        self.assertEqual([t['code'] for t in current['confirmations']], list(codes))
        value = current['value']
        original = pack.hidden(self.company, value)
        if codes:
            result = self.service.change_review(self.service.review_settings()['token'], 'update', value=[answer.id])
            self.assertEqual(result['batch_summary'], dict(saved=0, not_saved=1))
        for code in codes:
            self.assertTrue(self.change(answer, omit=code)['save_failed'])
        with patch.object(type(pack), 'verify', side_effect=UserError('Nothing was saved.')) as verify:
            failed = self.change(answer)
            verify.assert_called_once()
            self.assertTrue(failed['save_failed'], failed)
        self.assertEqual(pack.hidden(self.company, value), original)
        row = self.change(answer)
        self.assertEqual(row['kind'], 'updated', row)
        self.assertTrue(row['can_undo'], row)
        self.assertEqual(pack.current(self.company, value), value)
        self.assertEqual(row['read_back'], pack.lines(value, self.company))
        if row['confirmations']:
            with self.assertRaises(UserError):
                self.change(answer, 'undo', omit=row['confirmations'][0]['code'])
        return original, value

    def undo_checked(self, pack, answer, original, value):
        self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')
        self.assertEqual(pack.hidden(self.company, value), original)

    def test_work_weeks_edit_create_keep_people_and_refuse_removal(self):
        studio = self.week()
        pack = self.pack('wf_02')
        self.assertIn(self.shift, pack.choices(self.company)['shifts'])
        other = pack.service(self.other)
        other_shift = other.save_shift(dict(name='Other', start='07:00', end='15:00', break_minutes=0))['id']
        other.save_week(dict(name='Week', weeks=[[other_shift] * 7]))
        other_weeks = other._week_rows()
        day = str(studio._today())
        studio.assign_week(self.employee().ids, self.week_id, day)
        for grid in [[], [[self.shift] * 6], [[other_shift] * 7], [['Day'] * 7], [[self.shift] * 7] * 9]:
            with self.assertRaises(UserError):
                pack.clean(dict(rows=[dict(name='Week', weeks=grid)]))
        row = dict(name='Week', weeks=[[self.shift] * 5 + [False, False]] * 8)
        answer = self.confirm(pack, dict(rows=[row, dict(row, name='New week')]))
        prior, value = self.save_checked(pack, answer, ['people0'])
        self.assertEqual(pack.hidden(self.company, value)[0]['members'], prior[0]['members'])
        self.undo_checked(pack, answer, prior, value)
        self.assertTrue(self.change(answer)['can_undo'])
        new = pack.target_ids(self.company, value)[1]
        studio.assign_week(self.employee('Second').ids, new, day)
        with self.assertRaisesRegex(UserError, 'Move people'):
            self.change(answer, 'undo')
        self.assertEqual(other._week_rows(), other_weeks)

    def test_rotation_keeps_teams_people_dates_and_notes(self):
        studio = self.week()
        pack = self.pack('wf_03')
        first = str(studio._today())
        people = [self.employee('First'), self.employee('Second')]
        teams = [dict(name='First team', offset=0), dict(name='Second team', offset=2)]
        service = pack.service(self.company)
        service.save_pattern(dict(name='Rotation', cycle_days=4, start_date=first, note='Keep this',
            slots=[dict(day=0, template_id=self.shift)], teams=[dict(t, key=str(i)) for i, t in enumerate(teams)],
            members=[dict(employee_id=e.id, team_key=str(i), date_from=first) for i, e in enumerate(people)]))
        row = dict(name='Rotation', days=[self.shift, False] * 3, start_date=first, work_on_holidays=True)
        for invalid in [dict(teams=teams[:1]), dict(days=[False] * 7), dict(days=[False] * 57),
                        dict(teams=[dict(name='First team', offset=6)]), dict(members=[])]:
            with self.assertRaises(UserError):
                pack.clean(dict(rows=[dict(row, **invalid)]))
        answer = self.confirm(pack, dict(rows=[row, dict(row, name='Short')]))
        prior, value = self.save_checked(pack, answer, ['people0'])
        now = pack.hidden(self.company, value)[0]
        for key in ('teams', 'members', 'note'):
            self.assertEqual(now[key], prior[0][key])
        self.undo_checked(pack, answer, prior, value)
        self.assertFalse(pack._patterns(self.other))

    def test_holidays_existing_planned_and_leave(self):
        studio = self.week()
        pack = self.pack('wf_05')
        calendar = self.company.resource_calendar_id
        self.company.resource_calendar_id = False
        self.assertTrue(pack.later(self.company))
        self.company.resource_calendar_id = calendar
        self.assertFalse(pack.later(self.company))
        day = studio._monday() + timedelta(days=30)
        old = dict(name='Existing', date=str(day - timedelta(days=10)), kind='public')
        row = dict(name='Day off', date=str(day), kind='collective')
        kept = studio.add_day_off(old['date'], old['name'], old['kind'])['ids']
        other = pack.service(self.other).add_day_off(row['date'], 'Other')['ids']
        for bad in [dict(site='North'), dict(country_id=1), dict(kind='site'), dict(date_to=old['date'])]:
            with self.assertRaises(UserError):
                pack.clean(dict(rows=[dict(row, **bad)]))
        emp = self.employee()
        roster = self.roster(emp, day)
        kind = self.env['hr.leave.type'].with_company(self.company).create(dict(name='Time away',
            company_id=self.company.id, requires_allocation=False, leave_validation_type='hr',
            include_public_holidays_in_duration=False))
        self.env['hr.leave'].with_company(self.company).with_context(leave_skip_state_check=True).create(dict(
            employee_id=emp.id, holiday_status_id=kind.id, request_date_from=day - timedelta(days=1),
            request_date_to=day + timedelta(days=1), name='Time away'))
        answer = self.confirm(pack, dict(rows=[old, row]))
        prior, value = self.save_checked(pack, answer, ['shifts', 'leave'])
        self.assertEqual(roster.pb_day_kind, 'holiday')
        self.undo_checked(pack, answer, prior, value)
        self.assertNotEqual(roster.pb_day_kind, 'holiday')
        self.assertEqual(len(self.env['resource.calendar.leaves'].browse(kept + other).exists()), len(kept + other))

    def test_schedule_headcount_and_budget_are_separate(self):
        studio = self.week()
        cover, budget = self.pack('wf_26'), self.pack('op_13')
        self.assertTrue(cover.later(self.company))
        self.assertTrue(budget.later(self.company))
        dept, foreign = self.env['hr.department'].create([
            dict(name='Assembly', company_id=c.id) for c in (self.company, self.other)])
        monday = str(studio._monday())
        item = dict(department_id=dept.id, weekday='0', template_id=self.shift, required_headcount=3)
        amount = dict(department_id=dept.id, week_start=monday, amount=250)
        other = budget._grid(self.other)
        other.set_budget(monday, False, 99)
        other.save_coverage_requirement(dict(weekday='0', required_headcount=9))
        grid = cover._grid(self.company)
        grid.save_coverage_requirement(dict(item, required_headcount=1))
        grid.set_budget(monday, dept.id, 50)
        for pack, row, extra, invalid in [
                (cover, item, dict(date=monday, required_headcount=4),
                 [dict(skill='Driving'), dict(date=monday), dict(required_headcount=-1), dict(required_headcount=1.2)]),
                (budget, amount, dict(week_start=monday, amount=300),
                 [dict(shift_id=self.shift), dict(amount=-1), dict(week_start=str(studio._monday()+timedelta(days=1)))])]:
            for mistake in invalid + [dict(department_id=foreign.id)]:
                with self.assertRaises(UserError):
                    pack.clean(dict(rows=[dict(row, **mistake)]))
            answer = self.confirm(pack, dict(rows=[row, extra]))
            prior, value = self.save_checked(pack, answer)
            self.undo_checked(pack, answer, prior, value)
            self.assertTrue(self.change(answer)['can_undo'])
            if pack == cover:
                grid.save_coverage_requirement(dict(item, required_headcount=5), prior[0]['ids'][0])
            else:
                grid.set_budget(monday, dept.id, 100)
            with self.assertRaisesRegex(UserError, 'changed since'):
                self.change(answer, 'undo')
        self.assertEqual(other.get_coverage_requirements()['rows'][0]['required_headcount'], 9)
        self.assertEqual(budget.service(self.other).search([('company_id', '=', self.other.id)]).amount, 99)

    def test_employee_matching_and_week_undo_after_expiry_and_publication(self):
        pack = self.pack('wf_04')
        self.assertTrue(pack.later(self.company))
        studio = self.week()
        self.assertTrue(pack.later(self.company))
        one, two = self.employee('Same name'), self.employee('Same name')
        foreign = self.employee('Same name', self.other)
        self.assertFalse(one.user_id)
        day = studio._today() + timedelta(days=7)
        previous = studio.save_week(dict(name='Old', weeks=[[self.shift] * 7]))['id']
        studio.assign_week(one.ids, previous, str(studio._today()))
        studio.assign_week(two.ids, previous, str(day))
        row = dict(audience='names', people=[one.name, two.name], date_from=str(day), week_id=self.week_id)
        for bad in [dict(employee_ids=one.ids), dict(date_from=str(studio._today()-timedelta(days=1))),
                    dict(people=['']), dict(start_week=2), dict(audience='all')]:
            with self.assertRaises(UserError):
                pack.clean(dict(rows=[dict(row, **bad)]))
        answer = self.confirm(pack, dict(rows=[row]))
        review = self.service.review_settings(answer.id, person_search='Same name')
        current = next(r for r in review['rows'] if r['id'] == answer.id)
        self.assertIn('Named people', current['blocked'])
        self.assertEqual({p['id'] for p in current['person_choices']}, {one.id, two.id})
        for ids in [[one.id], [one.id, one.id], [foreign.id, two.id]]:
            with self.assertRaises(UserError):
                self.service.change_review(review['token'], 'resolve_people', answer.id, ids)
        self.service.change_review(review['token'], 'resolve_people', answer.id, [one.id, two.id])
        self.assertNotIn('employee_ids', answer.value['rows'][0])
        prior, value = self.save_checked(pack, answer, ['move0'])
        self.env['pb.workforce.setup.undo'].search([('company_id', '=', self.company.id)]).unlink()
        self.undo_checked(pack, answer, prior, value)
        self.assertTrue(self.change(answer)['can_undo'])
        self.roster(one, day, pb_pattern_id=self.week_id, state='published')
        self.assertFalse(self.review(answer)['can_undo'])
        with self.assertRaisesRegex(UserError, 'published'):
            self.change(answer, 'undo')
        self.assertFalse(self.env['pb.shift.pattern.member'].search([('employee_id', '=', foreign.id)]))

    def test_late_groups_everyone_departments_and_immediate_tick(self):
        self.week()
        pack = self.pack('wf_08')
        self.assertTrue(pack.later(self.company))
        line = {'from': 1, 'to': None, 'hours': 0, 'pay_late_minutes': False}
        self.pack('wf_07').apply(dict(mode='bands', groups=dict(
            worker=[line], manager=[dict(line, pay_late_minutes=True)])), self.company)
        dept = self.env['hr.department'].create(dict(company_id=self.company.id, name='Office'))
        one = self.employee(department=dept)
        two = self.employee('Another worker')
        foreign = self.employee('Other office', self.other)
        self.assertFalse(pack.later(self.company))
        row = dict(audience='departments', departments=dept.ids, group='manager')
        everyone = dict(audience='everyone', group='worker')
        self.assertCountEqual(pack.review_payload(self.company, dict(rows=[everyone]))['rows'][0]['employee_ids'],
                              [one.id, two.id])
        with self.assertRaisesRegex(UserError, 'only once'):
            pack.review_payload(self.company, dict(rows=[row, everyone]))
        for bad in [dict(group='office'), dict(date_from='2030-01-01'), dict(departments=[])]:
            with self.assertRaises(UserError):
                pack.clean(dict(rows=[dict(row, **bad)]))
        before = (two.pb_attendance_category, foreign.pb_attendance_category)
        answer = self.confirm(pack, dict(rows=[row]))
        prior, value = self.save_checked(pack, answer, ['now'])
        self.assertEqual(one.pb_attendance_category, 'manager')
        self.env['pb.workforce.setup.undo'].search([('company_id', '=', self.company.id)]).unlink()
        self.undo_checked(pack, answer, prior, value)
        self.assertEqual((two.pb_attendance_category, foreign.pb_attendance_category), before)
        self.assertTrue(self.change(answer)['can_undo'])
        pack.service(self.company).set_late_rule(one.ids, 'worker')
        with self.assertRaisesRegex(UserError, 'changed since'):
            self.change(answer, 'undo')

    def test_history_links_and_reopening_only_undecided_rows(self):
        old = self.env.ref('pb_client_setup.q_wf_25')
        self.assertEqual(old.retired_into, self.env.ref('pb_client_setup.q_ap_09'))
        questions = self.plan._assigned_questions(False)
        self.assertNotIn(old, questions)
        for number in (1, 4, 5, 6, 7, 8, 25):
            self.assertNotIn(self.env.ref('pb_client_setup.q_ns_%02d' % number), questions)
        for key, ending in [('wf_27', 'action_pb_young_worker_rule'), ('at_08', 'action_pb_attendance_rule'),
                            ('op_15', 'action_pb_clock_lens'), ('wf_03', 'action_pb_shift_patterns'),
                            ('wf_26', 'action_pb_schedule')]:
            self.assertTrue(self.service._manual_link(self.env.ref('pb_client_setup.q_' + key))['action'].endswith(ending))
        history, draft, saved = self.env['pb.cs.answer'].create([
            dict(plan_id=self.plan.id, question_id=self.env.ref('pb_client_setup.q_' + key).id,
                 state='answered', revision=1, value=data) for key, data in [
                ('wf_25', dict(rows=[dict(kind='manager')])), ('wf_02', dict(rows=[{'1': 'Earlier week'}])),
                ('wf_04', dict(rows=[{'0': 'Earlier person'}]))]])
        self.env['pb.cs.requirement'].create(dict(answer_id=saved.id, revision=1, decision='updated'))
        spec = spec_from_file_location('roster_migration', Path(__file__).parents[1] / 'migrations/19.0.14.2.0/post-migrate.py')
        migration = module_from_spec(spec)
        spec.loader.exec_module(migration)
        for run in range(2):
            migration.migrate(self.env.cr, '19.0.14.1.0')
            self.assertEqual(draft.state, 'open')
            self.assertEqual(saved.state, 'answered')
            self.assertIn('Earlier week', draft._explanation())
            self.assertIn('Earlier person', saved._explanation())
        self.assertTrue(any('AP-64' in n['reason'] for n in self.service.review_settings()['later'] if n['id'] == old.id))
