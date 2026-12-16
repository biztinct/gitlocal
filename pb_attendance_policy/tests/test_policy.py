import json
from datetime import datetime, timedelta
import pytz
from types import SimpleNamespace
from unittest.mock import patch
from odoo import Command, fields
from odoo.tests.common import TransactionCase, tagged
from odoo.exceptions import UserError, AccessError


@tagged('post_install', '-at_install')
class TestPolicy(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env['res.company'].create({'name': 'Attendance policy test company'})
        cls.env = cls.env['res.company'].with_company(company).env
        cls.employee = cls.env['hr.employee'].create({'name': 'Policy test worker', 'barcode': '991234567',
            'company_id': cls.env.company.id, 'pb_attendance_category': 'worker'})
        cls.template = cls.env['hr.shift.template'].create({'name': 'Policy test long day', 'code': 'TEST-POLICY',
            'company_id': cls.env.company.id, 'start_hour': 7.5, 'end_hour': 20.5, 'break_duration': 1., 'shift_type': 'morning'})
        cls.policy = cls.env['pb.attendance.policy'].create({'name': 'Policy test', 'company_id': cls.env.company.id,
            'tz': 'Asia/Ho_Chi_Minh', 'shift_ids': [Command.create({'template_id': cls.template.id,
            'normal_end_offset': 9., 'break_start_offset': 4., 'break_hours': 1.})],
            'band_ids': [Command.create({'category': category, 'minimum': 0, 'maximum': 10, 'hours': 0, 'confirmed': True}) for category in ('worker','manager')]
            + [Command.create({'category': category, 'minimum': 10, 'open_ended': True, 'hours': hours, 'confirmed': True}) for category,hours in [('worker',4),('manager',1)]]})
        cls.employee.pb_attendance_policy_id = cls.policy
        cls.day = fields.Date.today()-timedelta(days=fields.Date.today().weekday()+7)
        cls.zone = pytz.timezone('Asia/Ho_Chi_Minh')
        cls.start_local = datetime.combine(cls.day, datetime.min.time()).replace(hour=7, minute=30)
        cls.start = cls.zone.localize(cls.start_local).astimezone(pytz.utc).replace(tzinfo=None)
        cls.roster = cls.env['hr.shift.planning'].create({'employee_id': cls.employee.id, 'company_id': cls.env.company.id,
            'shift_template_id': cls.template.id, 'date': cls.day, 'start_datetime': cls.start,
            'end_datetime': cls.start+timedelta(hours=13), 'pb_policy_id': cls.policy.id})
        cls.connector = cls.env['pb.clock.connector'].create({'name': 'Policy test PC', 'company_id': cls.env.company.id,
            'source_group': 'policy-test', 'tz': 'Asia/Ho_Chi_Minh', 'history_from': cls.day})
        for number, dt in enumerate([cls.start_local, cls.start_local+timedelta(hours=13)]):
            cls.env['pb.clock.connector.event'].sudo().create({'connector_id': cls.connector.id,
                'row_hash': 'policy-test-'+str(number), 'state': 'ready', 'user_code': cls.employee.barcode,
                'punch_local': dt, 'raw_json': '{}'})

    def test_sweep_does_not_restart_and_late_inputs_take_priority(self):
        from odoo.addons.pb_attendance_policy.models import policy
        self.policy.action_activate()
        newer = self.roster.copy({'date': self.day + timedelta(days=3),
            'start_datetime': self.start + timedelta(days=3),
            'end_datetime': self.start + timedelta(days=3, hours=13)})
        shifts = self.roster | newer
        shifts.action_publish()
        domain = [('id', 'in', shifts.ids)]
        # Simulate a completed pass. Test time is ahead of the fixture writes.
        checked = fields.Datetime.now() + timedelta(minutes=1)
        shifts.with_context(_attendance_calc=policy._CALC_TOKEN).write({
            'pb_calculation_checked_at': checked})
        tick = checked + timedelta(minutes=16)
        with patch.object(policy, '_SWEEP_SIZE', 1):
            rows, remaining = shifts._policy_batch(domain, tick, 100)
            self.assertEqual((rows.ids, remaining), (self.roster.ids, 1))
            self.roster.with_context(_attendance_calc=policy._CALC_TOKEN).write({
                'pb_calculation_checked_at': tick})
            self.assertEqual(shifts._policy_batch(domain, tick, 100)[1], 0)
            # A late connector event bypasses the exhausted routine quota.
            event = self.env['pb.clock.connector.event'].sudo().create({
                'connector_id': self.connector.id, 'row_hash': 'late-policy-check',
                'state': 'ready', 'user_code': '0' + self.employee.barcode,
                'punch_local': self.start_local + timedelta(days=3), 'raw_json': '{}'})
            event.flush_recordset()
            self.env.cr.execute('UPDATE pb_clock_connector_event SET write_date=%s WHERE id=%s',
                                (tick, event.id))
            self.assertEqual(shifts._policy_batch(domain, tick, 100)[0], newer)
            self.assertEqual(shifts._policy_batch([('id', '=', self.roster.id)], tick, 100)[1], 0)

    def test_first_pass_and_edits_bypass_sweep_quota(self):
        from odoo.addons.pb_attendance_policy.models import policy
        self.policy.action_activate()
        self.roster.action_publish()
        domain = [('id', '=', self.roster.id)]
        now = fields.Datetime.now()
        with patch.object(policy, '_SWEEP_SIZE', 0):
            self.assertEqual(self.roster._policy_batch(domain, now, 1)[0], self.roster)
            self.roster.with_context(_attendance_calc=policy._CALC_TOKEN).write({
                'pb_calculation_checked_at': now})
            self.assertEqual(self.roster._policy_batch(domain, now, 1)[1], 0)
            self.env.cr.execute('UPDATE hr_shift_planning SET write_date=%s WHERE id=%s',
                                (now + timedelta(minutes=1), self.roster.id))
            self.assertEqual(self.roster._policy_batch(domain, now + timedelta(minutes=16), 1)[0],
                             self.roster)

    def test_preview_and_activation_gate(self):
        self.roster.action_preview_calculation()
        self.assertEqual(self.roster.pb_normal_hours, 8)
        self.assertEqual(self.roster.pb_overtime_hours, 4)
        self.assertFalse(self.roster.pb_attendance_id)
        with self.assertRaises(UserError): self.roster.action_recalculate()
        self.policy.band_ids[0].confirmed = False
        with self.assertRaises(UserError): self.policy.action_activate()

    def test_cron_resumes_after_error_and_does_not_starve_later_shifts(self):
        self.policy.action_activate()
        earlier = self.roster.copy({'date': self.day-timedelta(days=1),
            'start_datetime': self.start-timedelta(days=1),
            'end_datetime': self.start-timedelta(days=1)+timedelta(hours=13)})
        later = self.roster.copy({'date': self.day+timedelta(days=1),
            'start_datetime': self.start+timedelta(days=1),
            'end_datetime': self.start+timedelta(days=1,hours=13)})
        fixtures = earlier | self.roster | later
        fixtures.action_publish()
        R = type(self.roster)
        search, process = R.search, R._process_calculation
        def scoped(rec, domain, *args, **kw):
            return search(rec, domain+[('id','in',fixtures.ids)], *args, **kw)
        def fail_one(rec):
            if rec == earlier:
                raise UserError('Test record needs correction')
            return process(rec)
        with patch.object(R, 'search', scoped), \
             patch.object(R, '_process_calculation', fail_one), \
             patch.object(type(self.env['ir.cron']), '_commit_progress', return_value=60) as progress:
            self.roster._cron_policy_calculate(limit=2)
            self.assertIn('needs correction', earlier.pb_calculation_status)
            self.assertTrue(earlier.pb_calculation_checked_at)
            self.assertTrue(self.roster.pb_attendance_id)
            self.assertFalse(later.pb_calculation_checked_at)
            self.assertEqual(sum(c.args == (1,) for c in progress.call_args_list), 2)
            # The failed row is deferred; the next batch reaches the later day.
            self.roster._cron_policy_calculate(limit=2)
            self.assertTrue(later.pb_calculation_checked_at)
            self.assertFalse(later.pb_attendance_id)  # no invented missing punches
            first_check = self.roster.pb_calculation_checked_at
            self.roster._cron_policy_calculate(limit=2)
            self.assertEqual(self.roster.pb_calculation_checked_at, first_check)

    def test_cron_honours_time_budget_and_revisits_old_checks(self):
        from odoo.addons.pb_attendance_policy.models.policy import _CALC_TOKEN
        self.policy.action_activate()
        later = self.roster.copy({'date': self.day+timedelta(days=1),
            'start_datetime': self.start+timedelta(days=1),
            'end_datetime': self.start+timedelta(days=1,hours=13)})
        fixtures = self.roster | later
        fixtures.action_publish()
        R = type(self.roster)
        search = R.search
        def scoped(rec, domain, *args, **kw):
            return search(rec, domain+[('id','in',fixtures.ids)], *args, **kw)
        with patch.object(R, 'search', scoped), \
             patch.object(type(self.env['ir.cron']), '_commit_progress', side_effect=[60,0]):
            self.roster._cron_policy_calculate(limit=2)
        self.assertTrue(self.roster.pb_attendance_id)
        self.assertFalse(later.pb_calculation_checked_at)
        self.roster.with_context(_attendance_calc=_CALC_TOKEN).write({
            'pb_calculation_checked_at': fields.Datetime.now()-timedelta(minutes=16)})
        with patch.object(R, 'search', scoped), \
             patch.object(type(self.env['ir.cron']), '_commit_progress', return_value=60):
            self.roster._cron_policy_calculate(limit=2)
        self.assertTrue(later.pb_calculation_checked_at)
        self.assertGreater(self.roster.pb_calculation_checked_at, fields.Datetime.now()-timedelta(minutes=1))
        self.assertEqual(self.env['hr.attendance'].search_count([('pb_policy_roster_id','=',self.roster.id)]), 1)

    def test_calculation_weekly_handoff_and_no_double_deduction(self):
        self.policy.action_activate(); self.roster.action_publish(); self.roster.action_recalculate()
        a = self.roster.pb_attendance_id
        self.assertTrue(a)
        self.assertEqual(a.check_in, self.start)
        self.assertEqual(a.check_out, self.start+timedelta(hours=13))
        self.assertEqual(self.env['hr.attendance.weekentry']._att_hours(a), 8)
        self.assertTrue(a._pb_policy_valid(self.day))
        ot = self.env['hr.overtime.request'].search([('pb_policy_roster_id', '=', self.roster.id)])
        self.assertEqual(ot.planned_hours, 4)
        self.assertEqual(ot.state, 'draft')
        self.roster.action_recalculate()
        self.assertEqual(self.env['hr.attendance'].search_count([('pb_policy_roster_id', '=', self.roster.id)]), 1)
        self.assertEqual(self.env['hr.overtime.request'].search_count([('pb_policy_roster_id', '=', self.roster.id)]), 1)
        with self.assertRaises(UserError): a.write({'check_out': a.check_out+timedelta(minutes=1)})
        with self.assertRaises(UserError): self.policy.band_ids[0].write({'hours': 2})
        with self.assertRaises(UserError): self.roster.write({'date': self.day+timedelta(days=1)})

    def test_worker_penalty_and_missing_band(self):
        event = self.env['pb.clock.connector.event'].sudo().search([('connector_id','=',self.connector.id)],order='punch_local',limit=1)
        event.write({'punch_local': self.start_local+timedelta(minutes=10)})
        self.roster.action_preview_calculation()
        self.assertAlmostEqual(self.roster.pb_normal_hours, 8-10/60-4)
        self.assertEqual(self.roster.pb_deduction_hours, 4)

    def test_old_grid_behavior_unchanged(self):
        a = self.env['hr.attendance'].create({'employee_id':self.employee.id,
            'check_in':self.start-timedelta(days=2), 'check_out':self.start-timedelta(days=2)+timedelta(hours=9)})
        self.assertEqual(self.env['hr.attendance.weekentry']._att_hours(a), 9)

    def test_working_saturday_overtime_visible_and_not_manually_editable(self):
        saturday = self.day + timedelta(days=5)
        self.roster.write({'date': saturday, 'start_datetime': self.start+timedelta(days=5),
                           'end_datetime': self.start+timedelta(days=5,hours=13), 'pb_day_kind': 'weekday'})
        for event in self.env['pb.clock.connector.event'].sudo().search([('connector_id', '=', self.connector.id)]):
            event.punch_local += timedelta(days=5)
        config = self.env['hr.overtime.config'].create({'name': 'Policy weekday OT',
            'overtime_type': 'weekday', 'company_id': self.env.company.id, 'rate_multiplier': 1.5})
        grid = self.env['hr.attendance.weekentry']
        self.assertFalse(grid._config_applies(config, saturday, set()))
        self.policy.action_activate(); self.roster.action_publish(); self.roster.action_recalculate()
        data = grid.get_week_entries(self.day.isoformat(), search=self.employee.name)
        row = next(r for r in data['rows'] if r['id'] == self.employee.id)
        cell = row['cells'][saturday.isoformat()]['measures']
        self.assertEqual(cell['reg']['value'], 8)
        self.assertEqual(cell['weekday']['value'], 4)
        self.assertEqual(cell['weekday']['state'], 'draft')
        self.assertFalse(cell['weekday']['editable'])
        self.assertIn('recalculate', cell['weekday']['lock_reason'])

    def test_overlapping_roster_rejected(self):
        self.roster.copy({'start_datetime':self.start+timedelta(hours=12), 'end_datetime':self.start+timedelta(hours=20)})
        self.assertIn('overlaps', self.roster._policy_calculate()['error'])

    def test_state_cannot_be_forged(self):
        with self.assertRaises(UserError): self.policy.with_context(_policy_state_action=True).write({'state':'active'})
        with self.assertRaises(AccessError): self.roster.write({'pb_normal_hours':99})

    def test_overnight_payroll_handoff_and_changed_punch_block(self):
        self.template.write({'start_hour': 19.5, 'end_hour': 7.5, 'is_overnight': True})
        start = self.start + timedelta(hours=12)
        self.roster.write({'start_datetime': start, 'end_datetime': start+timedelta(hours=12)})
        events = self.env['pb.clock.connector.event'].search([('connector_id','=',self.connector.id)], order='punch_local')
        events[0].punch_local = self.start_local+timedelta(hours=12)
        events[1].punch_local = self.start_local+timedelta(hours=24)
        self.policy.action_activate(); self.roster.action_publish(); self.roster.action_recalculate()
        a = self.roster.pb_attendance_id
        self.assertEqual(a._pb_local_day(), self.day)
        self.assertEqual(self.roster.pb_normal_hours, 8)
        self.assertEqual(self.roster.pb_overtime_hours, 3)
        ot = self.env['hr.overtime.request'].search([('pb_policy_roster_id','=',self.roster.id)])
        ot.sudo().write({'state': 'approved', 'approved_hours': 3})
        config = self.env['hr.formula.config'].create({'name':'Night handoff test', 'code':'NIGHTHANDOFF',
            'country_code':'VN', 'company_id':self.env.company.id, 'payroll_basis':'timesheet'})
        contract = self.env['hr.contract'].create({'name':'Policy payroll test', 'employee_id':self.employee.id,
            'company_id':self.env.company.id, 'date_start':self.day, 'state':'open', 'wage':2200,
            'resource_calendar_id':self.employee.resource_calendar_id.id})
        cells = [{'date':str(self.day), 'reg':8., 'attendance_ids':a.ids,
            'ot':{'weekday':{'id':ot.id,'hours':3.,'state':'approved'}}}]
        packet = SimpleNamespace(id=999, write_date=datetime.now(), approved_hash='agreed', week_start=self.day,
            _live_stamp=lambda:'agreed', days=lambda:cells)
        cert = {'channels':dict.fromkeys(['leave','overtime','timesheets','adjustments'],True)}
        with patch.object(type(self.env['pb.timesheet.packet']), 'search', return_value=[packet]):
            facts = config._application_time_values(self.employee, contract, self.day, self.day, cert)
            self.assertEqual(facts['period.regular_work_hours']['value'],8)
            self.assertEqual(facts['period.ot.weekday.approved_hours']['value'],3)
            self.assertEqual(facts['period.paid_day_equivalents']['status'],'resolved',facts)
            events[1].punch_local += timedelta(minutes=1)
            facts = config._application_time_values(self.employee, contract, self.day, self.day, cert)
            self.assertEqual(facts['period.paid_day_equivalents']['status'],'conflict')

    def test_sanctioned_correction_recalculates_and_retains_raw(self):
        from odoo.addons.pb_attendance_flow.models.hr_attendance import PB_ATT_CORRECTION_CTX, _CORR_TOKEN
        self.policy.action_activate(); self.roster.action_publish(); self.roster.action_recalculate()
        a = self.roster.pb_attendance_id
        a.with_context(**{PB_ATT_CORRECTION_CTX:_CORR_TOKEN}).write({'check_in':self.start+timedelta(minutes=10)})
        self.assertAlmostEqual(self.roster.pb_normal_hours,8-10/60-4)
        self.assertEqual(a.pb_entry_source,'correction')
        self.assertTrue(a._pb_policy_valid())
        events = self.env['pb.clock.connector.event'].search([('connector_id','=',self.connector.id)],order='punch_local')
        self.assertEqual(events[0].punch_local,self.start_local)

    def test_dated_work_rules_credit_and_override_keep_original_punches(self):
        from ..models.work_rules import defaults
        v = defaults()
        v['groups'][0].update(method='bands', bands=[{'from': 0, 'to': 30, 'count': 0}])
        m = self.env['pb.work.rules']
        m.save_settings(self.env.company.id, m.load_settings()['revision'],
                        {'name': 'Reviewed calculation', 'date_from': str(self.day), 'values': v}, True)
        events = self.env['pb.clock.connector.event'].search([('connector_id', '=', self.connector.id)], order='punch_local')
        events[-1].punch_local = self.start_local + timedelta(hours=8)
        self.env['pb.work.arrangement'].save_employee(self.env.company.id, {
            'employee_id': self.employee.id, 'kind': 'short_day', 'date_from': str(self.day),
            'required_work_hours': 7, 'paid_normal_hours': 8, 'reason': 'Approved shorter paid day'})
        self.policy.action_activate(); self.roster.action_publish(); self.roster.work_recalculate()
        self.assertEqual(self.roster.pb_normal_hours, 8)
        proof = self.roster.pb_attendance_id._pb_policy_values()
        self.assertEqual(proof['worked_hours'], 7)
        self.assertEqual(proof['paid_credit_hours'], 1)
        self.assertEqual(self.roster.pb_attendance_id.check_out, self.start+timedelta(hours=8))
        events[-1].punch_local = self.start_local + timedelta(hours=13)
        self.roster.work_recalculate()
        self.assertTrue(self.roster.pb_attendance_id._pb_policy_values()['overtime_review'])
        self.env['pb.work.arrangement'].save_employee(self.env.company.id, {
            'employee_id': self.employee.id, 'kind': 'ot_change', 'date_from': str(self.day),
            'date_to': str(self.day), 'overtime_hours': 3, 'reason': 'Supervisor confirmed three hours'})
        self.roster.work_recalculate()
        req = self.env['hr.overtime.request'].search([('pb_policy_roster_id', '=', self.roster.id)])
        self.assertEqual(req.planned_hours, 3)
        self.assertEqual(req.state, 'draft')
        self.assertIn('Supervisor confirmed', req.reason)
        self.assertEqual(self.roster.pb_attendance_id.check_out, self.start+timedelta(hours=13))

    def test_auto_match_does_not_use_next_days_arrival_as_clock_out(self):
        from ..models.work_rules import defaults
        v = defaults()
        v.update(shift_choice='auto', match_templates=[self.template.id])
        m = self.env['pb.work.rules']
        m.save_settings(self.env.company.id, m.load_settings()['revision'],
                        {'name': 'Matching test', 'date_from': str(self.day), 'values': v}, True)
        events = self.env['pb.clock.connector.event'].search([('connector_id', '=', self.connector.id)], order='punch_local')
        events[-1].punch_local = self.start_local + timedelta(days=1)
        self.policy.action_activate(); self.roster.action_publish(); self.roster.work_recalculate()
        self.assertFalse(self.roster.pb_attendance_id)
        self.assertIn('No clear shift', self.roster.pb_calculation_status)
        events[-1].punch_local = self.start_local + timedelta(hours=13)
        self.roster.work_recalculate()
        self.assertTrue(self.roster.pb_attendance_id)
        self.assertTrue(self.roster.pb_work_auto_matched)
        self.assertEqual(self.roster.pb_normal_hours, 8)
        self.assertEqual(self.roster.pb_overtime_hours, 4)

    def test_day_finish_is_not_a_second_shift_start(self):
        from ..models.work_rules import defaults
        night = self.template.copy({'name': 'Overnight', 'code': 'TEST-NIGHT',
            'start_hour': 19.5, 'end_hour': 4.5, 'is_overnight': True})
        self.policy.write({'shift_ids': [Command.create({'template_id': night.id,
            'normal_end_offset': 9., 'break_start_offset': 4., 'break_hours': 1.})]})
        v = dict(defaults(), shift_choice='auto', match_templates=[self.template.id, night.id])
        self.env['pb.clock.connector.event'].sudo().create({'connector_id': self.connector.id,
            'row_hash': 'policy-next', 'state': 'ready', 'user_code': self.employee.barcode,
            'punch_local': self.start_local+timedelta(days=1), 'raw_json': '{}'})
        events = self.env['pb.clock.connector.event'].search([('connector_id', '=', self.connector.id)], order='punch_local')
        events[0].punch_local = self.start_local-timedelta(hours=1)
        events[1].punch_local = self.start_local+timedelta(hours=12)
        match = self.roster._work_match(SimpleNamespace(values=v))
        self.assertEqual(match['shift_template_id'], self.template.id)
        events[0].punch_local = self.start_local+timedelta(hours=5)
        self.assertIn('error', self.roster._work_match(SimpleNamespace(values=v)))

    def test_repeated_finish_is_one_boundary_even_with_a_morning_arrival(self):
        from ..models.work_rules import defaults
        self.roster.company_id.pb_clock_double_tap_min = 2
        night = self.template.copy({'name': 'Night', 'code': 'TEST-TAP-NIGHT',
            'start_hour': 19.5, 'end_hour': 4.5, 'is_overnight': True})
        self.policy.write({'shift_ids': [Command.create({'template_id': night.id,
            'normal_end_offset': 9., 'break_start_offset': 4., 'break_hours': 1.})]})
        v = SimpleNamespace(values=dict(defaults(), shift_choice='auto', capture_after_hours=4,
            match_templates=[self.template.id, night.id]))
        Event = self.env['pb.clock.connector.event'].sudo()
        end = self.start_local + timedelta(hours=13)
        extra = Event.create([{'connector_id': self.connector.id, 'user_code': self.employee.barcode,
            'row_hash': 'additional-tap-%s' % i, 'state': 'ready', 'punch_local': dt, 'raw_json': '{}'}
            for i, dt in enumerate([end + timedelta(seconds=3), self.start_local + timedelta(days=1)])])
        matched = self.roster._work_match(v)
        self.assertEqual(matched['shift_template_id'], self.template.id)
        self.assertEqual(matched['end_datetime'], self.start + timedelta(hours=13, seconds=3))
        self.roster.company_id.pb_clock_double_tap_min = 0
        self.assertIn('More than one', self.roster._work_match(v)['error'])
        self.roster.company_id.pb_clock_double_tap_min = 2
        # A tap exactly on the boundary, even after an intermediate tap,
        # is distinct. A possible second shift still needs a person.
        extra[0].punch_local = end + timedelta(minutes=2)
        Event.create({'connector_id': self.connector.id, 'user_code': self.employee.barcode,
            'row_hash': 'mid-tap', 'state': 'ready', 'punch_local': end + timedelta(minutes=1),
            'raw_json': '{}'})
        self.assertIn('More than one', self.roster._work_match(v)['error'])

    def test_repeated_arrival_alone_is_not_a_complete_shift(self):
        from ..models.work_rules import defaults
        self.roster.company_id.pb_clock_double_tap_min = 2
        events = self.env['pb.clock.connector.event'].search(
            [('connector_id', '=', self.connector.id)], order='punch_local')
        events[-1].punch_local = self.start_local + timedelta(seconds=3)
        v = SimpleNamespace(values=dict(defaults(), shift_choice='auto', match_templates=[self.template.id]))
        self.assertIn('No clear shift', self.roster._work_match(v)['error'])

    def test_paid_holiday_without_punches_and_one_punch(self):
        from ..models.work_rules import defaults
        self.roster.pb_day_kind = 'holiday'
        self.policy.action_activate()
        self.roster.action_publish()
        v = dict(defaults(), shift_choice='auto', match_templates=[self.template.id])
        events = self.env['pb.clock.connector.event'].search([('connector_id', '=', self.connector.id)])
        with patch.object(type(self.env['pb.clock.payroll']), '_holidays',
                          return_value={self.employee.id: {self.day: 'Paid holiday'}}):
            events[0].punch_local = self.start_local+timedelta(days=2)
            self.assertIn('error', self.roster._work_match(SimpleNamespace(values=v)))
            events[1].punch_local = self.start_local+timedelta(days=3)
            self.assertTrue(self.roster._work_match(SimpleNamespace(values=v))['holiday_off'])
        self.assertFalse(self.roster.pb_attendance_id)

    def test_generated_holiday_uses_company_country_if_missing(self):
        self.env.company.country_id = self.env.ref('base.vn')
        self.employee.country_id = False
        cfg = self.env['hr.overtime.config']
        data = dict(company_id=self.env.company.id, overtime_type='holiday', name='Holiday')
        cfg.create(dict(data, rate_multiplier=2.5))
        specific = cfg.create(dict(data, country_id=self.env.company.country_id.id, rate_multiplier=3.))
        self.roster.pb_day_kind = 'holiday'
        self.policy.action_activate()
        self.roster.action_publish()
        self.roster.action_recalculate()
        req = self.env['hr.overtime.request'].search([('pb_policy_roster_id', '=', self.roster.id),
                                                       ('overtime_type', '=', 'holiday')])
        self.assertEqual(req.overtime_config_id, specific)
        self.assertEqual(req.rate_multiplier, 3.)
