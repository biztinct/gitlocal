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
