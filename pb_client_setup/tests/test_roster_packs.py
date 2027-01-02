"""Review real settings with an administrator who can also see a second company."""
from datetime import timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from .test_time_packs import TimePackCase
from ..models.time_packs import _date_text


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

    def test_row_locations_dates_and_money_in_client_and_review(self):
        self.week()
        week, days = self.pack('wf_02'), self.pack('wf_05')
        with self.assertRaisesRegex(UserError, 'at least one shift'):
            week.clean(dict(rows=[dict(name='Closed', weeks=[[False] * 7])]))
        self.assertIn('08:00', week.choices(self.company)['shift_times'][self.shift])
        self.assertEqual(week._day_names([self.shift] * 5 + [False] * 2, {self.shift: 'Day'}), 'Mon–Fri Day · Sat–Sun Off')
        first = dict(name='Holiday', date='2027-02-01', date_to='2027-02-02', kind='company')
        for bad, field in [(dict(name=''), 'name'), (dict(date=''), 'date'), (dict(date_to='2027-01-31'), 'date_to')]:
            with self.assertRaisesRegex(UserError, 'Row 2') as caught:
                days.clean(dict(rows=[first, dict(first, **bad)]))
            self.assertEqual(caught.exception.time_box, dict(time=True, row=1, field=field))
        self.assertIn('1–2 Feb 2027', days.lines(dict(rows=[first]), self.company)[0][1])
        self.assertNotIn('2027-02-01', days.preview(dict(rows=[first])))
        budget = self.pack('op_13')
        row = dict(week_start='2027-01-04', department_id=False, amount=25000000)
        for lang, expected in [('en_US', '25,000,000'), ('id_ID', '25.000.000'), ('vi_VN', '25.000.000')]:
            with patch.object(budget, 'env', SimpleNamespace(lang=lang)):
                with patch.object(budget, '_departments', return_value={}):
                    label, amount = budget.lines(dict(rows=[row]), self.company)[0]
                    self.assertNotIn(row['week_start'], label)
                    self.assertEqual(amount, self.company.currency_id.name + ' ' + expected)

    def test_everyday_cannot_change_paid_hours_or_holidays(self):
        from .common import application_client, application_offer, refuse_offer
        studio = self.week()
        client = application_client(self, 'everyday')
        day = str(studio._monday() + timedelta(days=28))
        for key, row in [
                ('wf_01', dict(name='Day', start='08:00', end='16:00', break_minutes=45)),
                ('wf_05', dict(name='Closure', date=day, kind='company'))]:
            pack = self.pack(key)
            self.assertEqual(pack.sensitivity, 'pay')
            answer, card = application_offer(self, client, pack.question, dict(rows=[row]))
            self.assertTrue(card['team'])
            refuse_offer(self, answer, 'changed while',
                         lambda: pack.current(self.company, answer.value))

    def test_client_cards_never_show_resolved_people_or_earlier_weeks(self):
        from .common import application_client, application_offer, apply_offer, refuse_offer
        studio = self.week()
        dept = self.env['hr.department'].create(dict(company_id=self.company.id, name='Warehouse'))
        employee = self.employee('Example private name', department=dept)
        previous = studio.save_week(dict(name='Private earlier week', weeks=[[self.shift] * 7]))['id']
        day = str(studio._monday() + timedelta(days=28))
        week = self.pack('wf_04')
        old = week.review_payload(self.company, dict(rows=[dict(audience='everyone', week_id=previous, date_from=day)]))
        week.confirmations = tuple(t['code'] for t in week.confirmation(old, self.company))
        week.apply(old, self.company)
        line = dict(hours=0, pay_late_minutes=False, **{'from': 1, 'to': None})
        late = self.pack('wf_07')
        rules = dict(mode='bands', groups=dict(worker=[line], manager=[dict(line, pay_late_minutes=True)]))
        late.confirmations = tuple(t['code'] for t in late.confirmation(rules, self.company))
        late.apply(rules, self.company)
        client = application_client(self, 'everyday')
        for key, mode, changes in [
                ('wf_04', 'everyday', dict(week_id=self.week_id, date_from=day, mode='replace')),
                ('wf_08', 'all', dict(group='manager'))]:
            application_client(self, mode)
            pack = self.pack(key)
            value = dict(rows=[dict(changes, audience='departments', departments=dept.ids)])
            answer, card = application_offer(self, client, pack.question, value)
            self.assertEqual(card['before_lines'], [('', 'Current settings cover one person.')]
                             if key == 'wf_04' or employee.pb_attendance_category else [('', 'Not set yet')])
            self.assertNotIn(employee.name, str(card))
            self.assertNotIn('Private earlier week', str(card))
            self.assertIn(dept.name, str(card['after_lines']))
            payload = pack.review_payload(self.company, answer.value)
            before = pack.hidden(self.company, payload)
            refuse_offer(self, answer, 'changed while', lambda: pack.hidden(self.company, payload))
            apply_offer(self, answer, card)
            self.assertNotEqual(pack.hidden(self.company, payload), before)

    def test_review_matches_each_person_and_department_to_their_previous_week(self):
        studio = self.week()
        dept = self.env['hr.department'].create(dict(company_id=self.company.id, name='Warehouse'))
        self.employee('Team member', department=dept)
        self.employee('Alex Aaron')
        alex = self.employee('Alex')
        pack = self.pack('wf_04')
        self.assertEqual(pack.person_choices('Alex')[0]['id'], alex.id)
        base = dict(week_id=self.week_id, date_from=str(studio._today()))
        answer = self.confirm(pack, dict(rows=[dict(base, audience='names', people=['Alex']),
            dict(base, audience='departments', departments=dept.ids)]))
        draft = self.review(answer)
        self.assertFalse(draft['before_lines'])
        self.assertTrue(draft['blocked'])
        self.service.change_review(self.service.review_settings()['token'], 'resolve_people', answer.id, alex.ids)
        draft = self.review(answer)
        self.assertNotIn('Alex · Alex', draft['summary'])
        for key in ('comparison_before_lines', 'comparison_after_lines'):
            self.assertEqual([name for name, text in draft[key]], ['Alex', 'Warehouse'])
        self.assertEqual(draft['comparison_before_lines'][0][1], 'No working week')
        saved = self.change(answer)
        self.assertEqual(saved['comparison_before_lines'], draft['comparison_before_lines'])
        self.assertEqual(saved['comparison_current_lines'], draft['comparison_after_lines'])
        undone = self.change(answer, 'undo')
        self.assertEqual(undone['people_to_choose'][0]['selected'], alex.id)
        self.assertTrue(undone['blocked'])
        self.assertIn('undone', undone['undone'])

    def test_confirm_replacement_after_saved_shift_archived(self):
        studio = self.week()
        late = studio.save_shift(dict(name='Late', start='12:00', end='20:00', break_minutes=30))['id']
        pack = self.pack('wf_02')
        old = dict(name='Early week', weeks=[[self.shift] * 5 + [False, False]])
        answer = self.confirm(pack, dict(rows=[old]))
        self.assertTrue(self.change(answer)['can_undo'])
        revision = answer.revision
        self.env['hr.shift.template'].browse(self.shift).active = False
        self.service._change_pack_answer(pack.question.id, revision, 'pack_change', {})
        edit = self.plan._pack_pending_edit(answer)
        self.assertTrue(edit)

        def submit(action, **data):
            return self.service._change_pack_answer(pack.question.id, revision, action,
                dict(data, edit_id=edit.id, edit_revision=edit.revision))

        with self.assertRaisesRegex(UserError, 'choose a shift'):
            submit('pack_confirm')
        self.assertEqual(answer.revision, revision)
        replacement = dict(old, weeks=[[late] * 5 + [False, False]])
        submit('pack_submit_many', changes=dict(rows=[replacement]))
        submit('pack_confirm')
        self.assertEqual(answer.value, dict(rows=[replacement]))
        self.assertEqual(answer.revision, revision + 1)
        self.assertFalse(self.plan._pack_pending_edit(answer))
        self.assertEqual(self.review(answer)['kind'], 'draft')
        self.assertEqual(pack.current(self.company, answer.value)['rows'], [old])

    def test_future_week_allows_replacing_an_archived_department(self):
        studio = self.week()
        department = self.env['hr.department'].create(dict(company_id=self.company.id, name='Workshop'))
        self.employee(department=department)
        pack = self.pack('wf_04')
        row = dict(audience='departments', departments=department.ids, week_id=self.week_id,
                   date_from=str(studio._today() + timedelta(days=7)))
        answer = self.confirm(pack, dict(rows=[row]))
        self.assertTrue(self.change(answer)['can_undo'])
        department.active = False
        self.assertFalse(self.plan._saved_week_readonly(answer))
        revision = answer.revision
        self.service._change_pack_answer(pack.question.id, revision, 'pack_change', {})
        edit = self.plan._pack_pending_edit(answer)
        updated = dict(row, audience='everyone', departments=[])
        self.service._change_pack_answer(pack.question.id, revision, 'pack_submit_many', dict(
            edit_id=edit.id, edit_revision=edit.revision, changes=dict(rows=[updated])))
        self.service._change_pack_answer(pack.question.id, revision, 'pack_confirm', dict(
            edit_id=edit.id, edit_revision=edit.revision))
        self.assertEqual(answer.value['rows'][0]['audience'], 'everyone')
        self.assertEqual(answer.revision, revision + 1)

    def test_already_matching_week_stays_finished_after_start(self):
        studio = self.week()
        person = self.employee()
        day = studio._today()
        studio.assign_week(person.ids, self.week_id, str(day))
        pack = self.pack('wf_04')
        row = dict(audience='everyone', date_from=str(day), week_id=self.week_id)
        answer = self.confirm(pack, dict(rows=[row]))
        self.assertTrue(self.review(answer)['already'])
        decision = self.env['pb.cs.requirement'].search([('answer_id', '=', answer.id)])
        self.assertEqual(decision.before, {'already': True})
        with patch.object(type(studio), '_today', return_value=day + timedelta(days=1)):
            review = self.review(answer)
            self.assertEqual(review['text'], 'Already set this way')
            self.assertTrue(review['already'])
            self.assertFalse(review['blocked'] or review['issue'] or review['can_undo'])
            with self.assertRaisesRegex(UserError, 'Start date'):
                pack.clean(dict(rows=[row]))

    def test_recorded_match_names_departed_person_after_start(self):
        studio = self.week()
        person = self.employee('Alex')
        self.employee('Another worker')
        day = studio._today()
        studio.assign_week(person.ids, self.week_id, str(day))
        pack = self.pack('wf_04')
        row = dict(audience='names', people=[person.name], date_from=str(day), week_id=self.week_id)
        answer = self.confirm(pack, dict(rows=[row]))
        review = self.service.review_settings(answer.id)
        self.service.change_review(review['token'], 'resolve_people', answer.id, person.ids)
        # Choosing a name leaves the draft open for corrections until Confirm.
        draft = self.review(answer)
        self.assertTrue(draft['can_rematch'] and draft['already'], draft)
        self.assertEqual(draft['kind'], 'draft')
        confirmed = self.change(answer)
        self.assertTrue(confirmed['matched_at_review'], confirmed)
        self.assertFalse(confirmed['can_undo'])
        self.assertTrue(self.review(answer)['matched_at_review'])
        person.active = False
        with patch.object(type(studio), '_today', return_value=day + timedelta(days=1)):
            draft = self.review(answer)
            self.assertEqual(draft['kind'], 'draft')
            self.assertIn('Alex is no longer on the active staff list', draft['blocked'])
            self.assertIn('Check the staff list in Workforce', draft['blocked'])
            self.assertFalse(draft['can_undo'])

    def test_saved_assignment_names_departed_person_after_start(self):
        studio = self.week()
        person = self.employee('Alex')
        self.employee('Another worker')
        day = studio._today()
        pack = self.pack('wf_04')
        row = dict(audience='names', people=[person.name], date_from=str(day), week_id=self.week_id)
        answer = self.confirm(pack, dict(rows=[row]))
        review = self.service.review_settings(answer.id)
        self.service.change_review(review['token'], 'resolve_people', answer.id, person.ids)
        self.assertTrue(self.change(answer)['can_undo'])
        person.active = False
        with patch.object(type(studio), '_today', return_value=day + timedelta(days=1)):
            saved = self.review(answer)
            self.assertIn('Alex is no longer on the active staff list', saved['blocked'])
            self.assertNotIn('Start date', saved['issue'])
            self.assertFalse(saved['can_undo'] or saved['undo_available'])

    def test_client_submit_names_overlapping_departments_in_either_order(self):
        studio = self.week()
        department = self.env['hr.department'].create(dict(company_id=self.company.id, name='Operations'))
        team = self.env['hr.department'].create(dict(company_id=self.company.id, name='Warehouse',
                                                     parent_id=department.id))
        self.employee(department=team)
        pack = self.pack('wf_04')
        parent = dict(audience='departments', departments=department.ids, week_id=self.week_id,
                      date_from=str(studio._today()))
        child = dict(parent, departments=team.ids)
        for rows in ([parent, child], [child, parent]):
            with self.assertRaisesRegex(UserError, 'Operations already includes Warehouse'):
                self.service._change_pack_answer(pack.question.id, 0, 'pack_submit', dict(changes=dict(rows=rows)))
        with self.assertRaisesRegex(UserError, 'Operations in only one row'):
            pack.clean(dict(rows=[parent, parent]))
        answer = self.service._change_pack_answer(pack.question.id, 0, 'pack_submit', dict(changes=dict(rows=[parent])))
        self.assertEqual(pack.review_payload(self.company, answer.value)['rows'][0]['employee_ids'],
                         self.env['hr.employee'].search([('department_id', '=', team.id)]).ids)

    def test_attendance_manager_review_explains_missing_settings_access(self):
        studio = self.week()
        self.employee()
        pack = self.pack('wf_04')
        row = dict(audience='everyone', date_from=str(studio._today()), week_id=self.week_id)
        answer = self.confirm(pack, dict(rows=[row]))
        analyst = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Attendance reviewer', login='attendance-reviewer@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)], group_ids=[Command.set([
                self.env.ref('base.group_user').id, self.env.ref('hr_attendance.group_hr_attendance_manager').id])]))
        self.plan.write(dict(mode='analyst', analyst_id=analyst.id))
        service = self.service.with_user(analyst).with_context(allowed_company_ids=self.company.ids)
        self.assertTrue(service.env['pb.workforce.setup']._can_edit())
        self.assertFalse(service.env.user.has_group('base.group_system'))
        result = next(r for r in service.review_settings()['rows'] if r['id'] == answer.id)
        self.assertTrue(result['read_only'])
        self.assertIn('Settings administrator', result['blocked'])
        self.assertFalse(result['link']['action'] or result['can_undo'])
        self.assertFalse(pack.review_access(self.company))

    def test_real_holiday_recount_keeps_bookings_and_sends_no_staff_message(self):
        studio = self.week()
        from odoo.addons.pb_timeoff.models.hr_leave_approval import ENGINE_APPLY

        pack = self.pack('wf_05')
        monday = studio._monday() + timedelta(days=42)
        day = monday + timedelta(days=2)
        calendar = self.company.resource_calendar_id
        person = self.env['hr.employee'].with_company(self.company).create(dict(
            name='Alex', company_id=self.company.id, resource_calendar_id=calendar.id, tz=calendar.tz,
            work_contact_id=self.env['res.partner'].create(dict(name='Alex', email='alex@example.invalid')).id))
        kind = self.env['hr.leave.type'].with_company(self.company).create(dict(
            name='Annual leave', company_id=self.company.id, requires_allocation=True, request_unit='day',
            leave_validation_type='hr', allocation_validation_type='hr', include_public_holidays_in_duration=False))
        grant = self.env['hr.leave.allocation'].with_company(self.company).create(dict(
            name='Annual allowance', employee_id=person.id, holiday_status_id=kind.id, number_of_days=5,
            allocation_type='regular', date_from=studio._today() - timedelta(days=1)))
        if grant.state != 'validate':
            grant.action_approve()
        leave = self.env['hr.leave'].with_company(self.company).with_context(leave_skip_state_check=True).create(dict(
            employee_id=person.id, holiday_status_id=kind.id, request_date_from=monday,
            request_date_to=monday + timedelta(days=4), name='Annual leave'))
        if leave.state != 'validate':
            leave.with_context(**{ENGINE_APPLY: True}).action_approve()
        self.assertEqual((leave.state, leave.number_of_days), ('validate', 5))
        self.assertTrue(leave.employee_id.work_contact_id)
        # Approval normally finishes in an earlier request. Its status tracking
        # runs at cursor flush, otherwise the holiday savepoint can trigger it.
        before_flush = leave.message_ids
        self.env.cr.flush()
        for approval in leave.message_ids - before_flush:
            self.assertEqual(approval.subtype_id, self.env.ref('hr_holidays.mt_leave'))
            self.assertIn('state', approval.tracking_value_ids.field_id.mapped('name'))

        # Exercise follower delivery too, with a separate manager using the inbox.
        manager = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Leave manager', login='leave-manager@example.invalid',
            company_id=self.company.id, company_ids=[Command.set(self.company.ids)],
            group_ids=[Command.link(self.env.ref('base.group_user').id)]))
        manager.notification_type = 'inbox'
        person.leave_manager_id = manager
        followers = person.work_contact_id | manager.partner_id
        leave.message_subscribe(partner_ids=followers.ids)
        self.env.cr.flush()
        self.assertEqual(manager.notification_type, 'inbox')
        self.assertFalse(followers - leave.message_partner_ids)
        messages = leave.message_ids

        def observe(model, method):
            cls = type(self.env[model])
            return patch.object(cls, method, autospec=True, side_effect=getattr(cls, method))

        def check_recount(days, previous):
            self.env.cr.flush()
            self.assertEqual((leave.state, leave.number_of_days), ('validate', days))
            notify.assert_not_called()
            mail.assert_not_called()
            notification.assert_not_called()
            seen = set()
            for note in leave.message_ids - previous:
                self.assertEqual(note.subtype_id, self.env.ref('mail.mt_note'))
                self.assertFalse(note.partner_ids or note.notification_ids)
                key = (note.body, tuple(sorted(note.tracking_value_ids.field_id.ids)))
                self.assertNotIn(key, seen, 'Duplicate leave entry for one recount')
                seen.add(key)
            return leave.message_ids

        # Observe creation, including mail that is sent and immediately deleted.
        with observe('mail.thread', 'message_notify') as notify, \
                observe('mail.mail', 'create') as mail, observe('mail.notification', 'create') as notification:
            answer = self.confirm(pack, dict(rows=[dict(name='Midweek break', date=str(day), kind='public')]))
            ticks = {t['code']: t['message'] for t in self.review(answer)['confirmations']}
            self.assertIn('One person has leave booked', ticks['leave'])
            self.assertIn('No message will be sent', ticks['leave'])
            saved = self.change(answer)
            self.assertTrue(saved['can_undo'], saved)
            after_save = check_recount(4, messages)
            self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')
            after_undo = check_recount(5, after_save)

            # Reproduce a historical reduction after approval, as in the
            # Time Off holiday-blocker tests. Four days would still exceed two.
            self.env.flush_all()
            self.env.cr.execute("UPDATE hr_leave_allocation SET number_of_days = 2 WHERE id = %s", [grant.id])
            self.env.invalidate_all()
            failed = self.change(answer)
            self.assertTrue(failed['save_failed'], failed)
            self.assertRegex(failed['issue'], 'balance|allocation|refuse booked leave')
            self.assertEqual(check_recount(5, after_undo), after_undo)
            self.assertEqual(pack.hidden(self.company, answer.value), [False])

    def test_personal_answers_and_files_never_reach_the_reader(self):
        self.week()
        name = 'Alex'
        plan, person = self.service._document_actor()
        self.assertEqual(plan, self.plan)
        for key in ('wf_04', 'wf_08'):
            pack = self.pack(key)
            value = dict(rows=[dict(audience='names', people=[name])])
            answer = self.env['pb.cs.answer'].create(dict(plan_id=plan.id, question_id=pack.question.id,
                value=value, state='answered', revision=1, clarification=name, clarification_revision=1))
            self.assertIn(pack.question, plan._question_scope(person))
            with patch.object(type(plan), '_connection') as connection, \
                    patch.object(type(plan), '_request_reading') as send, \
                    patch.object(type(plan), '_topic_files', return_value=[SimpleNamespace(answer_id=answer, id=91)]):
                self.assertEqual(plan._read_pack_words(pack.question, pack, value, 'Alex follows the late week'), (value, False))
                self.assertFalse(plan._inventory(person, pack.question))
                inventory = plan._inventory(person, lookup=True)
                self.assertNotIn('w%s' % answer.id, inventory)
                self.assertNotIn('f91', inventory)
                connection.assert_not_called()
                send.assert_not_called()

    def test_settings_only_review_and_seven_pack_batch(self):
        studio = self.week()
        employee = self.employee()
        self.env['hr.department'].create(dict(company_id=self.company.id, name='Office'))
        line = dict(hours=0, pay_late_minutes=False, **{'from': 1, 'to': None})
        late = self.pack('wf_07')
        rules = dict(mode='bands', groups=dict(worker=[line], manager=[dict(line, pay_late_minutes=True)]))
        late.confirmations = tuple(tick['code'] for tick in late.confirmation(rules, self.company))
        self.assertIn('people', late.confirmations)
        late.apply(rules, self.company)
        original_group = employee.pb_attendance_category
        day = str(studio._monday() + timedelta(days=28))
        cases = dict(wf_02=dict(name='Extra', weeks=[[self.shift] * 7]),
                     wf_03=dict(name='Cycle', days=[self.shift, False], start_date=day),
                     wf_04=dict(audience='everyone', date_from=day, week_id=self.week_id),
                     wf_05=dict(name='Closure', date=day, kind='company'),
                     wf_08=dict(audience='everyone', group='manager'),
                     wf_26=dict(weekday='0', required_headcount=3),
                     op_13=dict(week_start=day, amount=250))
        answers = {key: self.confirm(self.pack(key), dict(rows=[row])) for key, row in cases.items()}
        restricted = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Settings only', login='settings-only@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)], group_ids=[Command.set(self.env.ref('base.group_system').ids)]))
        service = self.service.with_user(restricted).with_context(allowed_company_ids=self.company.ids)
        review = service.review_settings(answers['wf_05'].id)
        for key in ('wf_02', 'wf_03', 'wf_04', 'wf_05'):
            row = next(r for r in review['rows'] if r['id'] == answers[key].id)
            self.assertTrue(row['read_only'] and row['blocked'], row)
            self.assertNotEqual(row['summary'], row['question_name'])
            self.assertNotIn('employee_ids', row['summary'])
            self.assertFalse(row['can_undo'] or row['link']['action'])
            with self.assertRaises(UserError):
                service.change_review(review['token'], 'apply', row['id'])
        batch = self.service.change_review(self.service.review_settings()['token'], 'update',
                                           value=[a.id for a in answers.values()])
        # Late groups require explicit confirmation, never a batch tick.
        self.assertEqual(batch['batch_summary'], dict(saved=6, not_saved=1), batch['rows'])
        skipped = next(row for row in batch['rows'] if row['id'] == answers['wf_08'].id)
        self.assertEqual(skipped['kind'], 'draft')
        self.assertEqual([tick['code'] for tick in skipped['confirmations']], ['now'])
        self.assertEqual(skipped['batch_reason'], skipped['confirmations'][0]['message'])
        self.assertEqual(employee.pb_attendance_category, original_group)
        self.assertTrue(self.change(answers['wf_08'])['can_undo'])
        self.assertEqual(employee.pb_attendance_category, 'manager')

    def test_everyone_keep_existing_and_start_in_week_two(self):
        studio = self.week()
        one, two = self.employee('First'), self.employee('Second')
        day = str(studio._today())
        studio.assign_week(one.ids, self.week_id, day)
        rotation = studio.save_week(dict(name='Two weeks', weeks=[[self.shift] * 7, [self.shift] * 5 + [False] * 2]))['id']
        pack = self.pack('wf_04')
        row = dict(audience='everyone', date_from=day, week_id=rotation, start_week=2, mode='keep')
        answer = self.confirm(pack, dict(rows=[row]))
        self.assertNotIn(one.name, self.review(answer)['before'])
        prior, value = self.save_checked(pack, answer)
        state = pack.hidden(self.company, value)
        self.assertEqual(state[str(one.id)], prior[str(one.id)])
        self.assertEqual(state[str(two.id)][0]['week'], rotation)
        self.assertEqual(pack._args(value['rows'][0])[3], 1)
        self.assertIn('Draft shifts', self.review(answer)['confirmations'][0]['message'])
        self.undo_checked(pack, answer, prior, value)

    def test_rotation_edit_explains_unavailable_assignment_undo(self):
        studio = self.week()
        self.employee()
        day = str(studio._today())
        rotation = self.pack('wf_03')
        row = dict(name='Short', days=[self.shift, False], start_date=day)
        rotation.apply(dict(rows=[row]), self.company)
        week = rotation.target_ids(self.company, dict(rows=[row]))[0]
        answer = self.confirm(self.pack('wf_04'), dict(rows=[dict(audience='everyone', date_from=day, week_id=week)]))
        self.assertTrue(self.change(answer)['can_undo'])
        change = self.confirm(rotation, dict(rows=[dict(row, days=[False, self.shift])]))
        self.assertEqual(self.change(change)['kind'], 'updated')
        result = self.review(answer)
        self.assertFalse(result['can_undo'])
        self.assertIn('rotation changed', result['undo_blocked'])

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
        self.assertIn('Existing shifts stay', self.review(answer)['confirmations'][0]['message'])
        self.assertIn('Not set yet', self.review(answer)['before'])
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
        with self.assertRaisesRegex(UserError, 'whole weeks') as failure:
            pack.clean(dict(rows=[dict(row, days=[self.shift] * 7)]))
        self.assertEqual(failure.exception.time_box, dict(time=True, row=0, field='days'))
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
        row = dict(name='Day off', date=str(day), date_to=str(day + timedelta(days=1)), kind='collective')
        with self.assertRaisesRegex(UserError, _date_text(self.env, day)):
            pack.clean(dict(rows=[row, row]))
        with self.assertRaisesRegex(UserError, '31'):
            pack.clean(dict(rows=[dict(row, date_to=str(day + timedelta(days=31)))]))
        kept = studio.add_day_off(old['date'], old['name'], old['kind'])['ids']
        with self.assertRaisesRegex(UserError, _date_text(self.env, old['date']) + '.*Existing'):
            pack.hidden(self.company, pack.clean(dict(rows=[dict(old, name='Clash')])))
        other = pack.service(self.other).add_day_off(row['date'], 'Other')['ids']
        for bad in [dict(site='North'), dict(country_id=1), dict(kind='site'), dict(date_to=old['date'])]:
            with self.assertRaises(UserError):
                pack.clean(dict(rows=[dict(row, **bad)]))
        emp = self.employee()
        roster = self.roster(emp, day)
        kind = self.env['hr.leave.type'].with_company(self.company).create(dict(name='Time away',
            company_id=self.company.id, requires_allocation=False, leave_validation_type='hr',
            include_public_holidays_in_duration=False))
        leave = self.env['hr.leave'].with_company(self.company).with_context(leave_skip_state_check=True).create(dict(
            employee_id=emp.id, holiday_status_id=kind.id, request_date_from=day - timedelta(days=1),
            request_date_to=day + timedelta(days=1), name='Time away'))
        answer = self.confirm(pack, dict(rows=[old, row]))
        message = self.review(answer)['confirmations'][-1]['message']
        self.assertIn('One person', message)
        self.assertIn('No message', message)
        state = leave.state

        def refuse(calendars, domain):
            leave.with_env(calendars.env).action_refuse()

        with patch.object(type(self.env['resource.calendar.leaves']), '_reevaluate_leaves', refuse):
            failed = self.change(answer)
            self.assertIn('refuse booked leave', failed['issue'])
            self.assertEqual(leave.state, state)
        with patch.object(type(self.env['mail.thread']), 'message_notify') as notify:
            prior, value = self.save_checked(pack, answer, ['shifts', 'leave'])
            self.assertEqual(roster.pb_day_kind, 'holiday')
            with patch.object(type(self.env['resource.calendar.leaves']), '_reevaluate_leaves', refuse):
                with self.assertRaisesRegex(UserError, 'refuse booked leave'):
                    self.change(answer, 'undo')
            self.assertEqual(pack.current(self.company, value), value)
            self.undo_checked(pack, answer, prior, value)
            notify.assert_not_called()
        self.assertEqual(leave.state, state)
        self.assertNotEqual(roster.pb_day_kind, 'holiday')
        self.assertEqual(len(self.env['resource.calendar.leaves'].browse(kept + other).exists()), len(kept + other))

    def test_multi_calendar_day_and_identical_global_day(self):
        studio = self.week()
        self.company.country_id = self.env.ref('base.vn')
        calendar = self.company.resource_calendar_id
        calendar.pb_country_id = self.company.country_id
        other = calendar.copy(dict(name='Second calendar', company_id=self.company.id,
                                   pb_country_id=self.company.country_id.id))
        pack = self.pack('wf_05')
        day = studio._monday() + timedelta(days=42)
        row = dict(name='Closure', date=str(day), date_to=str(day + timedelta(days=2)), kind='company')
        answer = self.confirm(pack, dict(rows=[row]))
        prior, value = self.save_checked(pack, answer)
        self.assertEqual(set(pack.hidden(self.company, value)[0]['calendars']), {calendar.id, other.id})
        self.undo_checked(pack, answer, prior, value)
        holidays, calendars = pack._target(self.company)
        start, end = holidays._bounds(day, day + timedelta(days=2), holidays._tz(calendar, self.company))
        global_day = self.env['resource.calendar.leaves'].with_company(self.company).create(dict(
            name=row['name'], date_from=start, date_to=end, calendar_id=False, pb_holiday_kind='company'))
        self.assertEqual(pack.target_ids(self.company, value), global_day.ids)

    def test_budget_keeps_typed_grouping(self):
        budget = self.pack('op_13')
        for code in ('VND', 'IDR', 'SGD', 'USD'):
            self.company.currency_id = self.env.ref('base.' + code)
            raw = dict(rows=[dict(week_start='2027-01-04', amount='500.000')])
            if code in ('SGD', 'USD'):
                with self.assertRaisesRegex(UserError, 'Type 1000'):
                    budget.clean(raw)
                raw['rows'][0]['amount'] = '500.000,00'
            self.assertEqual(budget.clean(raw)['rows'][0]['amount'], 500000)

    def test_existing_budget_keeps_currency_precision(self):
        budget = self.pack('op_13')
        currency = self.env.ref('base.IDR')
        currency.active = True
        self.company.currency_id = currency
        for amount in (1500000.5, 10**12):
            raw = dict(rows=[dict(week_start='2027-01-04', amount=amount)])
            self.assertEqual(budget.clean(raw)['rows'][0]['amount'], currency.round(amount))
        with self.assertRaisesRegex(UserError, 'no cents'):
            budget.clean(dict(rows=[dict(week_start='2027-01-04', amount='1500000.5')]))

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
        unavailable = dict(item, date=False, department_id=foreign.id, template_id=-1)
        label = cover.lines({'rows': [unavailable]}, self.company)[0][0]
        self.assertIn('Earlier shift', label)
        self.assertIn('Earlier department', label)
        whole = dict(unavailable, department_id=False, template_id=False)
        label = cover.lines({'rows': [whole]}, self.company)[0][0]
        self.assertIn('All departments', label)
        self.assertIn('Whole day', label)
        other = budget._grid(self.other)
        other.set_budget(monday, False, 99)
        other.save_coverage_requirement(dict(weekday='0', required_headcount=9))
        grid = cover._grid(self.company)
        grid.save_coverage_requirement(dict(item, required_headcount=1))
        grid.set_budget(monday, dept.id, 50)
        for pack, expected in [(cover, 'People needed'), (budget, '50')]:
            lines = pack.client_steps({})[0]['choices']['current_lines']
            self.assertEqual(len(lines), 1)
            self.assertIn(expected, lines[0][1])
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
        matched = self.service.change_review(review['token'], 'resolve_people', answer.id, [two.id, one.id])
        reset = self.service.change_review(matched['token'], 'rematch_people', answer.id)
        suggested = next(item for item in reset['rows'] if item['id'] == answer.id)
        self.assertEqual([person['selected'] for person in suggested['people_to_choose']], [two.id, one.id])
        self.assertIn('Named people', self.review(answer)['blocked'])
        self.service.change_review(reset['token'], 'resolve_people', answer.id, [one.id, two.id])
        self.assertNotIn('employee_ids', answer.value['rows'][0])
        prior, value = self.save_checked(pack, answer, ['move0'])
        self.env['pb.workforce.setup.undo'].search([('company_id', '=', self.company.id)]).unlink()
        revision = answer.revision
        with patch.object(type(studio), '_today', return_value=day + timedelta(days=1)):
            plan, _person, _questions, question, current = self.service._answer_for(answer.question_id.id)
            self.assertEqual((plan, current), (self.plan, answer))
            view = plan._pack_client_view(question, current)
            self.assertTrue(view['confirmed'] and view['saved'] and view['complete'], view)
            self.assertEqual(view['status'], 'Saved in settings')
            self.assertTrue(view['readonly'])
            with self.assertRaisesRegex(UserError, 'already been saved'):
                self.service._change_pack_answer(pack.question.id, revision, 'pack_change', {})
            self.assertTrue(self.review(answer)['can_undo'])
            self.assertEqual(answer.revision, revision)
            with self.assertRaises(UserError):
                pack.clean(answer.value)
        self.undo_checked(pack, answer, prior, value)
        self.assertIn('Named people', self.review(answer)['blocked'])
        self.service.change_review(self.service.review_settings()['token'], 'resolve_people', answer.id, [one.id, two.id])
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
        child = self.env['hr.department'].create(dict(company_id=self.company.id, name='Team', parent_id=dept.id))
        one = self.employee(department=child)
        two = self.employee('Another worker')
        foreign = self.employee('Other office', self.other)
        self.assertFalse(pack.later(self.company))
        row = dict(audience='departments', departments=dept.ids, group='manager')
        everyone = dict(audience='everyone', group='worker')
        everyone_preview = pack.review_payload(self.company, dict(rows=[everyone]))
        self.assertCountEqual(everyone_preview['rows'][0]['employee_ids'], [one.id, two.id])
        self.assertIn(' · 2 people', pack.lines(everyone_preview, self.company)[0][0])
        team_preview = pack.review_payload(self.company, dict(rows=[row]))
        self.assertEqual(pack.lines(team_preview, self.company)[0][0], dept.name + ' · 1 person')
        with self.assertRaisesRegex(UserError, 'only once'):
            pack.review_payload(self.company, dict(rows=[row, everyone]))
        for bad in [dict(group='office'), dict(date_from='2030-01-01'), dict(departments=[])]:
            with self.assertRaises(UserError):
                pack.clean(dict(rows=[dict(row, **bad)]))
        before = (two.pb_attendance_category, foreign.pb_attendance_category)
        answer = self.confirm(pack, dict(rows=[row]))
        aligned = self.review(answer)
        self.assertEqual(aligned['comparison_before_lines'][0][0], dept.name)
        self.assertEqual(aligned['comparison_after_lines'][0], (dept.name, 'Manager'))
        prior, value = self.save_checked(pack, answer, ['now'])
        self.assertIn('undo', self.review(answer)['confirmations'][0]['message'])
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
        # The scheme-specific Payroll sources action is covered in TestPayPacks.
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
        self.assertTrue(any('Who should sign off on unlocking a day of attendance?' in n['reason']
                            for n in self.service.review_settings()['later'] if n['id'] == old.id))
