from datetime import timedelta
from unittest.mock import patch
from odoo.exceptions import UserError, AccessError
from .test_policy import TestPolicy
from ..models.work_rules import defaults


class TestWorkRecalculation(TestPolicy):
    def rules(self, day=None):
        return self.env['pb.work.rules'].create({'name': 'Queue test rules',
            'company_id': self.env.company.id, 'date_from': day or self.day, 'values': defaults()})

    def queue(self, rule):
        return self.env['pb.work.recalculation'].sudo().search([('rule_id', '=', rule.id)])

    def test_activation_old_dates_and_idempotency(self):
        self.policy.action_activate()
        self.roster.action_publish()
        old = self.roster.copy({'date': self.day-timedelta(days=90),
            'start_datetime': self.start-timedelta(days=90), 'end_datetime': self.start-timedelta(days=90)+timedelta(hours=13)})
        rule = self.rules(old.date)
        rule.action_activate()
        self.assertEqual(set(self.queue(rule).roster_id.ids), {old.id, self.roster.id})
        rule.action_activate()
        self.assertEqual(len(self.queue(rule)), 2)
        later = self.rules(self.day)
        later.action_activate()
        queued = self.queue(rule).filtered(lambda x: x.roster_id == self.roster)
        queued._run_one()
        self.assertEqual(queued.state, 'skipped')
        self.assertEqual(later.attendance_progress()['queued'], 1)

    def test_activation_respects_later_version_and_future_roster(self):
        later = self.rules(self.day)
        later.action_activate()
        earlier = self.rules(self.day-timedelta(days=60))
        earlier.action_activate()
        self.assertFalse(self.queue(earlier))
        future = self.roster.copy({'date': self.day+timedelta(days=90),
            'start_datetime': self.start+timedelta(days=90), 'end_datetime': self.start+timedelta(days=90,hours=13)})
        self.assertNotIn(future, self.queue(later).roster_id)

    def test_queue_updates_attendance_and_preserves_punches(self):
        self.policy.action_activate(); self.roster.action_publish()
        rule = self.rules(); rule.action_activate()
        item = self.queue(rule)
        item._run_one()
        self.assertEqual(item.state, 'done')
        self.assertEqual(self.roster.pb_normal_hours, 8)
        self.assertEqual(self.roster.pb_overtime_hours, 4)
        attendance = self.roster.pb_attendance_id
        item._run_one()
        self.assertEqual(self.roster.pb_attendance_id, attendance)
        self.assertEqual(rule.attendance_progress()['done'], 1)

    def test_queue_protected_day_is_not_changed(self):
        self.policy.action_activate(); self.roster.action_publish()
        rule = self.rules(); rule.action_activate()
        with patch.object(type(self.roster), '_assert_unfrozen', side_effect=UserError('Closed day')):
            with self.assertRaisesRegex(UserError, 'Closed day'):
                self.queue(rule)._run_one()
        self.assertFalse(self.roster.pb_attendance_id)

    def test_queue_reports_missing_punches_and_retry(self):
        self.policy.action_activate(); self.roster.action_publish()
        self.env['pb.clock.connector.event'].search([('connector_id', '=', self.connector.id)]).unlink()
        rule = self.rules(); rule.action_activate()
        self.queue(rule)._run_one()
        self.assertEqual(rule.attendance_progress()['review'], 1)
        self.assertIn('punch', rule.attendance_progress()['rows'][0]['reason'])
        self.assertEqual(rule.retry_attendance()['queued'], 1)

    def test_queue_company_scope(self):
        rule = self.rules(); rule.action_activate()
        company = self.env['res.company'].create({'name': 'Other queue company'})
        with self.assertRaises(AccessError):
            rule.with_company(company).attendance_progress()

    def test_submitted_overtime_stays_unchanged(self):
        self.policy.action_activate(); self.roster.action_publish()
        request = self.env['hr.overtime.request'].create({'employee_id': self.employee.id,
            'company_id': self.env.company.id, 'date': self.day, 'overtime_type': 'weekday',
            'planned_hours': 2, 'actual_hours': 2, 'state': 'submitted', 'reason': 'Previously submitted'})
        rule = self.rules(); rule.action_activate()
        with self.assertRaises(UserError):
            self.queue(rule)._run_one()
        self.assertEqual(request.actual_hours, 2)
        self.assertFalse(self.roster.pb_attendance_id)

    def test_worker_records_failure_and_continues(self):
        # Isolate this worker batch from queues already present in the test database.
        # TransactionCase rolls this change back along with the fixtures.
        self.env['pb.work.recalculation'].sudo().search([('state', '=', 'queued')]).write({'state': 'skipped'})
        rule = self.rules(); rule.action_activate()
        # Draft roster is a review item, not a success or an endless queue retry.
        with patch.object(type(self.env['ir.cron']), '_commit_progress', return_value=60):
            self.env['pb.work.recalculation']._cron_update()
        self.assertEqual(rule.attendance_progress()['review'], 1)
        self.assertIn('Publish', rule.attendance_progress()['rows'][0]['reason'])

    def test_updates_attendance_older_than_35_days(self):
        old_day = self.day-timedelta(days=90)
        self.roster.write({'date': old_day, 'start_datetime': self.start-timedelta(days=90),
                           'end_datetime': self.start-timedelta(days=90)+timedelta(hours=13)})
        for event in self.env['pb.clock.connector.event'].search([('connector_id', '=', self.connector.id)]):
            event.punch_local -= timedelta(days=90)
        self.policy.action_activate(); self.roster.action_publish()
        rule = self.rules(old_day); rule.action_activate()
        self.queue(rule)._run_one()
        self.assertEqual(self.queue(rule).state, 'done')
        self.assertEqual(self.roster.pb_normal_hours, 8)

    def test_recalculation_can_remove_previous_draft_overtime(self):
        self.policy.action_activate(); self.roster.action_publish()
        first = self.rules(); first.action_activate()
        self.queue(first)._run_one()
        self.assertEqual(self.roster.pb_overtime_hours, 4)
        second = self.rules()
        values = defaults()
        values['groups'][0]['minimum'] = 300
        second.values = values
        second.action_activate()
        self.queue(second)._run_one()
        self.assertEqual(self.queue(second).state, 'done')
        self.assertEqual(self.roster.pb_overtime_hours, 0)
        self.assertFalse(self.env['hr.overtime.request'].search([
            ('pb_policy_roster_id', '=', self.roster.id), ('overtime_type', '=', 'weekday')]))

    def test_period_report_excludes_old_hours_until_recalculated(self):
        if 'pb.time.review' not in self.env:
            self.skipTest('Optional period report is not installed')
        self.policy.action_activate(); self.roster.action_publish()
        first = self.rules(); first.action_activate()
        self.queue(first)._run_one()
        review = self.env['pb.time.review']
        read = lambda: review._data(str(self.day), str(self.day), search=self.employee.name)
        self.assertEqual(read()['totals']['normal'], 8)
        self.assertEqual(read()['totals']['overtime'], 4)
        second = self.rules()
        values = defaults(); values['groups'][0]['minimum'] = 300
        second.values = values; second.action_activate()
        old = (self.roster.pb_calculation_json, self.roster.pb_attendance_id.write_date)
        data = read()
        self.assertEqual(data['totals']['normal'], 0)
        self.assertEqual(data['totals']['overtime'], 0)
        self.assertTrue(data['rows'][0]['days'][str(self.day)]['pending_update'])
        self.assertEqual(old, (self.roster.pb_calculation_json, self.roster.pb_attendance_id.write_date))
        self.queue(second)._run_one()
        self.assertEqual(read()['totals']['normal'], 8)
        self.assertEqual(read()['totals']['overtime'], 0)

    def test_basic_day_matches_long_overtime_with_second_break(self):
        self.template.end_hour = 16.5
        self.roster.end_datetime = self.start + timedelta(hours=9)
        events = self.env['pb.clock.connector.event'].search([('connector_id', '=', self.connector.id)], order='punch_local')
        events[-1].punch_local = self.start_local + timedelta(hours=20.5)
        self.env['pb.clock.connector.event'].create({'connector_id': self.connector.id,
            'row_hash': 'next-day-arrival', 'state': 'ready', 'user_code': self.employee.barcode,
            'punch_local': self.start_local+timedelta(days=1), 'raw_json': '{}'})
        self.policy.action_activate(); self.roster.action_publish()
        values = defaults()
        values.update(shift_choice='auto', match_templates=self.template.ids, capture_after_hours=12,
                      overtime_breaks=[{'start': '23:30', 'minutes': 60}])
        values['groups'][0].update(method='blocks', block=30)
        rules = self.rules(); rules.values = values; rules.action_activate()
        screen_shift = next(t for t in rules.load_settings()['templates'] if t['id'] == self.template.id)
        self.assertTrue(screen_shift['has_rules'])
        self.assertEqual(screen_shift['normal_end'], 990)
        self.assertEqual(screen_shift['breaks'], [[690, 750]])
        match = self.roster._work_match(rules)
        self.assertEqual(match['end_datetime'], self.start+timedelta(hours=20.5))
        self.roster._process_calculation()
        self.assertEqual(self.roster.shift_template_id, self.template)
        self.assertEqual(self.roster.pb_normal_hours, 8)
        self.assertEqual(self.roster.pb_overtime_hours, 10.5)
        self.assertTrue(self.roster.pb_attendance_id)
        preview = rules.preview(values, {'start':450, 'normal_end':990, 'end':1680,
            'first':450, 'last':1680, 'breaks':[[690,750]], 'template_id':self.template.id})
        self.assertEqual(preview[0]['break_hours'], 2)
        self.assertEqual(preview[0]['overtime_hours'], 10.5)
        with self.assertRaisesRegex(UserError, 'break start time'):
            rules.preview(dict(values, overtime_breaks=[{'start': '25:30', 'minutes': 60}]),
                          {'start':450, 'normal_end':990, 'end':990, 'first':450, 'last':1680})

    def _schedule_both(self, offsets):
        self.template.end_hour = 16.5
        self.roster.end_datetime = self.start + timedelta(hours=9)
        night = self.env['hr.shift.template'].create(dict(name='Evening', code='T-NIGHT',
            start_hour=19.5, end_hour=4.5, shift_type='night', is_overnight=True,
            company_id=self.env.company.id, break_duration=1))
        self.policy.write({'shift_ids': [(0, 0, dict(template_id=night.id,
            normal_end_offset=9., break_start_offset=4., break_hours=1.))]})
        event = self.env['pb.clock.connector.event']
        taps = event.search([('connector_id', '=', self.connector.id)], order='punch_local')
        for i, offset in enumerate(offsets):
            stamp = self.start_local + timedelta(hours=offset)
            if i < 2:
                taps[i].punch_local = stamp
            else:
                event.create(dict(connector_id=self.connector.id, row_hash=f'match-{i}',
                    user_code=self.employee.barcode, state='ready', punch_local=stamp, raw_json='{}'))
        self.policy.action_activate()
        self.roster.action_publish()
        rules = self.rules()
        rules.values = dict(defaults(), shift_choice='auto', match_templates=[self.template.id, night.id],
                            capture_after_hours=12, exit_repeat_minutes=10, review_shift_change=True)
        rules.action_activate()
        return rules, night

    def test_two_exits_keep_the_last_and_respect_ten_minute_window(self):
        rules, _night = self._schedule_both([0, 13-10/60, 13, 24])
        self.assertEqual(self.roster._work_match(rules)['end_datetime'], self.start + timedelta(hours=13))
        events = self.env['pb.clock.connector.event'].search([('connector_id', '=', self.connector.id)], order='punch_local')
        self.assertEqual(len(events), 4)
        events[1].punch_local -= timedelta(seconds=1)
        self.assertIn('error', self.roster._work_match(rules))

    def test_overnight_uses_earlier_exit_and_keeps_planned_shift_for_review(self):
        rules, night = self._schedule_both([12, 21, 24, 33])
        nxt = self.roster.copy(dict(date=self.day+timedelta(days=1), start_datetime=self.start+timedelta(days=1),
                                    end_datetime=self.start+timedelta(hours=33), state='draft'))
        nxt.action_publish()
        result = self.roster._work_match(rules)
        self.assertEqual(result['shift_template_id'], night.id)
        self.assertEqual(result['end_datetime'], self.start+timedelta(hours=21))
        self.assertFalse(self.roster._process_calculation())
        self.assertIn('Different shift', self.roster.pb_calculation_status)
        self.assertEqual(self.roster.shift_template_id, self.template)
        self.assertFalse(self.roster.pb_attendance_id)

    def test_approved_leave_only_excuses_an_empty_day(self):
        category = self.env['hr.leave.type'].create(dict(name='Leave test', requires_allocation=False))
        leave = self.env['hr.leave'].create(dict(name='Leave test', employee_id=self.employee.id,
            holiday_status_id=category.id, request_date_from=self.day, request_date_to=self.day))
        leave.write({'state': 'validate'})
        self.assertEqual(self.roster._pb_excused_dates({}), {self.roster.id: 'leave'})
        self.assertFalse(self.roster._pb_excused_dates())

    def _approved_leave(self, unit, **vals):
        kind = self.env['hr.leave.type'].create(dict(name='Leave unit ' + unit, requires_allocation=False,
                                                     request_unit=unit))
        leave = self.env['hr.leave'].create(dict(name='Leave unit test', employee_id=self.employee.id,
            holiday_status_id=kind.id, request_date_from=self.day, request_date_to=self.day, **vals))
        leave.write({'state': 'validate'})
        return leave

    def test_full_day_request_on_half_day_kind_excuses(self):
        # ATTREVIEW-V2 P2: the REQUEST decides, not the kind's unit
        leave = self._approved_leave('half_day', request_date_from_period='am', request_date_to_period='pm')
        self.assertTrue(leave.request_unit_half)
        self.assertEqual(self.roster._pb_excused_dates({}), {self.roster.id: 'leave'})

    def test_half_day_request_does_not_excuse(self):
        self._approved_leave('half_day', request_date_from_period='am', request_date_to_period='am')
        self.assertEqual(self.roster._pb_excused_dates({}), {})

    def test_afternoon_half_day_request_does_not_excuse(self):
        self._approved_leave('half_day', request_date_from_period='pm', request_date_to_period='pm')
        self.assertEqual(self.roster._pb_excused_dates({}), {})

    def test_half_day_request_over_several_days_excuses_only_whole_days(self):
        # Mon afternoon to Wed morning: Mon and Wed are half days, Tue is whole.
        rows = self.roster
        for n in (1, 2):
            rows |= self.roster.copy({'date': self.day + timedelta(days=n),
                                      'start_datetime': self.roster.start_datetime + timedelta(days=n),
                                      'end_datetime': self.roster.end_datetime + timedelta(days=n)})
        kind = self.env['hr.leave.type'].create(dict(name='Leave unit span', requires_allocation=False,
                                                     request_unit='half_day'))
        leave = self.env['hr.leave'].create(dict(name='Leave span test', employee_id=self.employee.id,
            holiday_status_id=kind.id, request_date_from=self.day, request_date_to=self.day + timedelta(days=2),
            request_date_from_period='pm', request_date_to_period='am'))
        leave.write({'state': 'validate'})
        self.assertEqual(rows._pb_excused_dates({}), {rows[1].id: 'leave'})

    def test_hour_request_excuses_only_when_it_covers_the_shift(self):
        leave = self._approved_leave('hour', request_hour_from=9.0, request_hour_to=11.0)
        self.assertTrue(leave.request_unit_hours)
        self.assertEqual(self.roster._pb_excused_dates({}), {})
        # Times that cover the whole planned shift (stored directly: the
        # leave's own compute clamps them to the working calendar).
        self.env.cr.execute('UPDATE hr_leave SET date_from=%s, date_to=%s WHERE id=%s', (
            self.roster.start_datetime - timedelta(hours=1), self.roster.end_datetime + timedelta(hours=1), leave.id))
        leave.invalidate_recordset(['date_from', 'date_to'])
        self.assertEqual(self.roster._pb_excused_dates({}), {self.roster.id: 'leave'})

    def test_default_week_applies_to_new_hires_and_respects_joining_date(self):
        company = self.env.company
        pattern = self.env['pb.shift.pattern'].create(dict(name='Weekly rota', company_id=company.id,
            cycle_days=7, start_date=self.day, slot_ids=[(0, 0, dict(day_index=0, template_id=self.template.id))]))
        model = self.env['pb.work.rules']
        preview = model.set_week_default(company.id, 0, pattern.id)
        self.assertFalse(model.week_options()['current'])
        model.set_week_default(company.id, 0, pattern.id, confirm=preview['signature'])
        joined = self.day + timedelta(days=40)
        hire = self.env['hr.employee'].create(dict(name='Future hire', company_id=company.id, date_of_joining=joined))
        member = self.env['pb.shift.pattern.member'].search([('employee_id', '=', hire.id)])
        self.assertEqual(member.pattern_id, pattern)
        self.assertEqual(member.date_from, joined)

    def test_selected_dates_only_and_duplicate_confirmation(self):
        self.policy.action_activate()
        following = self.roster.copy({'date': self.day + timedelta(days=1),
            'start_datetime': self.start + timedelta(days=1),
            'end_datetime': self.start + timedelta(days=1, hours=13)})
        (self.roster | following).action_publish()
        rule = self.rules()
        rule.action_activate()
        self.queue(rule).write({'state': 'review', 'note': 'Keep outside dates'})
        other = self.queue(rule).filtered(lambda q: q.roster_id == following)
        preview = rule.recalculate_dates(self.day, self.day)
        self.assertEqual(preview['total'], 1)
        self.assertFalse(self.queue(rule).filtered(lambda q: q.state == 'queued'))
        run = rule.recalculate_dates(self.day, self.day, preview['signature'])
        self.assertEqual(run['period']['waiting'], 1)
        self.assertEqual(other.state, 'review')
        self.assertEqual(other.note, 'Keep outside dates')
        with self.assertRaises(UserError):
            rule.retry_attendance()
        item = self.queue(rule) - other
        item._run_one()
        self.assertEqual(rule.attendance_progress()['period']['updated'], 1)
        with self.assertRaises(UserError):
            rule.recalculate_dates(self.day, self.day, preview['signature'])
        self.assertFalse(following.pb_attendance_id)

    def test_date_preview_guards_and_new_shift(self):
        self.policy.action_activate()
        rule = self.rules()
        rule.action_activate()
        self.queue(rule).unlink()
        self.assertEqual(rule.recalculate_dates(self.day, self.day)['total'], 0)
        self.roster.action_publish()
        for a, b in [(self.day, self.day-timedelta(days=1)), ('', ''), ('bad', 'bad'),
                     (self.day, self.day+timedelta(days=64)), (self.day-timedelta(days=1), self.day)]:
            with self.assertRaises(UserError):
                rule.recalculate_dates(a, b)
        company = self.env['res.company'].create({'name': 'Example elsewhere'})
        with self.assertRaises(AccessError):
            rule.with_company(company).recalculate_dates(self.day, self.day)
        with self.assertRaises(AccessError):
            rule.with_user(self.env.ref('base.public_user')).recalculate_dates(self.day, self.day)
        preview = rule.recalculate_dates(self.day, self.day)
        with self.assertRaises(UserError):
            rule.recalculate_dates(self.day, self.day + timedelta(days=1), preview['signature'])
        rule.recalculate_dates(self.day, self.day, preview['signature'])
        self.assertEqual(len(self.queue(rule)), 1)
        self.queue(rule).range_day = self.day - timedelta(days=1)
        with self.assertRaisesRegex(UserError, 'moved'):
            self.queue(rule)._run_one()
        self.assertFalse(self.roster.pb_attendance_id)
