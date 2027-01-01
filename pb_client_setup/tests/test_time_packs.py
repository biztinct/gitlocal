"""Time settings through a real administrator's review, without demo data."""
from contextlib import closing
from datetime import timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..models.setting_adapters import ShiftPolicy, adapter_for
from ..models.time_packs import _display


class TimePackCase:
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.company, cls.other = cls.env['res.company'].create([
            {'name': 'Example workshop'}, {'name': 'Example office'}])
        groups = ['base.group_system', 'hr_attendance.group_hr_attendance_manager',
                  'hr.group_hr_manager']
        admin = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Setup administrator', 'login': 'time-admin@example.invalid',
            'company_id': cls.company.id, 'company_ids': [Command.set((cls.company | cls.other).ids)],
            'group_ids': [Command.set([cls.env.ref(g).id for g in groups if cls.env.ref(g, False)])]})
        cls.service = cls.env['pb.cs.plan'].with_user(admin).with_context(
            allowed_company_ids=[cls.company.id, cls.other.id], lang='en_US')
        cls.plan = cls.service._admin_plan()
        cls.plan.area_ids.write({'enabled': True})

    def week(self):
        if 'pb.workforce.setup' not in self.env:
            self.skipTest('Workforce is optional.')
        studio = self.service.env['pb.workforce.setup']
        self.shift = studio.save_shift(dict(name='Day', start='08:00', end='16:00', break_minutes=30))['id']
        self.week_id = studio.save_week(dict(name='Week', weeks=[[self.shift] * 7]))['id']
        return studio

    def pack(self, key):
        question = self.service.env.ref('pb_client_setup.q_' + key)
        pack = adapter_for(self.service.env, question)
        self.assertEqual(pack.name, question.adapter_key)
        self.assertFalse(pack.env.su)
        if pack.model not in self.env:
            self.skipTest('The owning app is optional.')
        return pack

    def confirm(self, pack, value):
        return self.service._save_answer(pack.question.id, 0, 'confirm', value)

    def change(self, answer, action='apply', omit=None):
        review = self.service.review_settings()
        row = next(r for r in review['rows'] if r['id'] == answer.id)
        accepted = [w['code'] for w in row.get('confirmations', []) if w['code'] != omit]
        result = self.service.change_review(review['token'], action, answer.id, {'confirm': accepted})
        return next(r for r in result['rows'] if r['id'] == answer.id)


@tagged('post_install', '-at_install')
class TestTimePacks(TimePackCase, TransactionCase):
    def test_first_window_cannot_turn_on_default_deductions(self):
        studio = self.week()
        question = self.env.ref('pb_client_setup.q_wf_09')
        legacy = ShiftPolicy(self.service.env, question)
        self.assertEqual(studio.rules()['state'], 'new')
        self.assertTrue(any(line['hours'] for line in studio.rules()['late']['worker']))
        payload = {'rows': [{'1': '1', '2': '3'}]}
        with self.assertRaisesRegex(UserError, 'Confirm the late-arrival answer first'):
            legacy._save(payload)
        self.assertEqual(studio.rules()['state'], 'new')

    def test_active_time_rules_are_read_once_per_page(self):
        studio = self.week()
        studio.save_rules({'clock': {'before': 2, 'after': 2},
                           'rates': {'normal': 180, 'holiday': 350, 'night': 40}})
        self.assertFalse(studio.confirm_rules()['problems'])
        expected = {key: self.pack(key).current(self.company) for key in ('wf_09', 'wf_10', 'wf_11')}
        self.assertTrue(all(expected.values()))
        model = type(studio)
        with patch.object(model, '_rules_payload', autospec=True, side_effect=model._rules_payload) as load:
            for page in (1, 2):
                cache = {}
                for key, values in expected.items():
                    pack = self.pack(key)
                    pack._usual_cache = cache
                    self.assertEqual(pack.usual_current(self.company), values)
                self.assertEqual(load.call_count, page)

    def test_approved_requests_follow_only_the_actual_rate_row(self):
        studio = self.week()
        self.env['hr.overtime.config'].search([]).active = False
        shared = self.env['hr.overtime.config'].create(dict(
            name='Standard', company_id=False, country_id=False, overtime_type='weekday', rate_multiplier=1.5))
        person = self.env['hr.employee'].create(dict(name='Example worker', company_id=self.company.id))

        def approved():
            return self.env['hr.overtime.request'].create(dict(
                employee_id=person.id, company_id=self.company.id, state='approved',
                planned_hours=1, approved_hours=1, reason='Extra work', overtime_type='weekday'))

        first = approved()
        self.assertEqual(first.overtime_config_id, shared)
        studio.save_rules({'rates': {'normal': 160}})
        self.assertFalse(studio.confirm_rules()['problems'])
        second = approved()
        self.assertEqual(second.rate_multiplier, 1.6)
        self.assertEqual(second.overtime_config_id.company_id, self.company)
        pack = self.pack('wf_11')
        value = dict(pack.current(self.company), normal=175)
        answer = self.confirm(pack, value)
        warnings = pack.confirmation(value, self.company)
        affected = next(w for w in warnings if w['code'] == 'earlier')
        self.assertEqual(affected['message'], 'One earlier overtime request will also use the new rate.')
        self.assertTrue(self.change(answer, omit='earlier')['save_failed'])
        self.assertEqual(second.rate_multiplier, 1.6)
        self.assertTrue(self.change(answer)['can_undo'])
        self.env.flush_all()
        self.assertEqual(first.rate_multiplier, 1.5)
        self.assertEqual(second.rate_multiplier, 1.75)
        self.assertEqual(second.state, 'approved')

    def round_trip(self, pack, payload, bad, *, shared=False):
        company = self.company
        value = pack.clean(payload)
        self.assertEqual(pack.clean(value), value)
        self.assertTrue(pack.choices(company))
        self.assertIsNone(pack.next_step(value))
        self.assertIsNotNone(pack.next_step({}))
        for invalid in [bad, dict(value, unknown=True)]:
            with self.assertRaises(UserError) as failure:
                pack.clean(invalid)
            self.assertNotIn('_', str(failure.exception))
        before = pack.current(company, value)
        self.assertIsNotNone(before)
        self.assertNotEqual(before, value)
        other = adapter_for(self.service.with_context(allowed_company_ids=self.other.ids).env, pack.question)
        untouched = other.current(self.other)
        if pack.name.startswith('rule_'):
            self.assertIsNotNone(untouched)
        answer = self.confirm(pack, value)
        self.assertEqual(pack.current(company, value), before)
        review = self.service.review_settings()
        row = next(r for r in review['rows'] if r['id'] == answer.id)
        self.assertFalse(row['blocked'], row)
        self.assertEqual(row['kind'], 'draft')
        if pack.name in ('ot_limits', 'clock_extra_hours', 'clock_handling', 'rule_rates'):
            self.assertTrue(row['change_notes'], row)
            self.assertEqual(row['comparison_after_lines'], pack.lines(value, company))
        ticks = row['confirmations']
        if ticks:
            batch = self.service.change_review(review['token'], 'update', value=[answer.id])
            self.assertEqual(batch['batch_summary'], dict(saved=0, not_saved=1))
            for tick in ticks:
                failed = self.change(answer, omit=tick['code'])
                self.assertTrue(failed['save_failed'], failed)
                self.assertEqual(pack.current(company, value), before)
        verify = type(pack).verify

        def mismatch(instance, *args):
            with patch.object(instance, 'equal', return_value=False):
                return verify(instance, *args)

        with patch.object(type(pack), 'verify', autospec=True, side_effect=mismatch) as check:
            failed = self.change(answer)
            check.assert_called_once()
            self.assertTrue(failed['save_failed'], failed)
            self.assertIn('Nothing was saved', failed['issue'])
        self.assertEqual(pack.current(company, value), before)
        saved = self.change(answer)
        self.assertTrue(saved['can_undo'], saved)
        self.assertEqual(pack.current(company, value), value)
        self.assertEqual(saved['read_back'][:len(pack.lines(value, company))], pack.lines(value, company))
        if not shared:
            self.assertEqual(other.current(self.other), untouched)
        else:
            self.assertFalse(self.other.pb_wfs_extra_hours_saved)
            self.assertTrue(company.pb_wfs_extra_hours_saved)
        if saved['confirmations']:
            with self.assertRaises(UserError):
                self.change(answer, 'undo', omit=saved['confirmations'][0]['code'])
            self.assertEqual(pack.current(company, value), value)
        self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')
        self.assertEqual(pack.current(company, value), before)
        self.assertEqual(other.current(self.other), untouched)
        self.assertTrue(self.change(answer)['can_undo'])
        pack.confirmations = tuple(w['code'] for w in pack.confirmation(before, company))
        pack.apply(before, company)
        with self.assertRaisesRegex(UserError, 'This setting has been changed since'):
            self.change(answer, 'undo')

    def rule_cases(self):
        line = dict(shift_id=self.shift, overtime_from='15:30', break_start='11:00', break_minutes=20,
                    second_break_start='14:00', second_break_minutes=10)
        night = {'on': True, 'from': '21:00', 'to': '05:00', 'extra': 25}
        rates = dict(normal=175, rest_day=225, holiday=325)
        return [('wf_06', dict(rows=[line]), dict(rows=[dict(line, break_minutes=21)])),
                ('wf_09', dict(before=0.5, after=3), dict(before=-1, after=7)),
                ('wf_10', night, dict(night, extra=501)),
                ('wf_11', rates, dict(rates, normal=99))]

    def test_each_rule_waits_for_late_including_selected_update(self):
        studio = self.week()
        keys = []
        for key, value, bad in self.rule_cases():
            pack = self.pack(key)
            keys.append(self.confirm(pack, value).id)
            self.assertEqual(pack.blocked(self.company, value), 'Confirm the late-arrival answer first.')
            with self.assertRaisesRegex(UserError, 'late-arrival'):
                pack.apply(value, self.company)
        late = self.confirm(self.pack('wf_07'), dict(mode='none'))
        review = self.service.review_settings()
        result = self.service.change_review(review['token'], 'update', value=keys)
        self.assertEqual(result['batch_summary'], dict(saved=0, not_saved=4))
        self.assertEqual(studio.rules()['state'], 'new')
        review = self.service.review_settings()
        result = self.service.change_review(review['token'], 'update', value=keys + [late.id])
        self.assertEqual(result['batch_summary'], dict(saved=5, not_saved=0), result)
        self.assertEqual(studio.rules()['clock'], dict(before=.5, after=3))
        self.assertFalse(any(line['hours'] for line in studio.rules()['late']['worker']))
        for key, value, bad in self.rule_cases():
            self.assertFalse(self.pack(key).blocked(self.company, value))

    def test_legacy_update_all_without_selected_late(self):
        studio = self.week()
        self.confirm(self.pack('wf_07'), dict(mode='none'))
        question = self.env.ref('pb_client_setup.q_wf_09')
        question.adapter_key = 'wf_09'
        raw = {'rows': [{'1': '1', '2': '2'}]}
        answer = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=question.id,
            state='answered', revision=1, value=raw))
        self.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1, decision='accepted', reviewed=raw))
        result = self.service.change_review(self.service.review_settings()['token'], 'update')
        self.assertEqual(result['batch_summary'], dict(saved=0, not_saved=1))
        self.assertIn('late-arrival', result['batch_skipped'][0]['reason'])
        self.assertEqual(studio.rules()['state'], 'new')

    def test_each_rule_with_real_people_and_independent_undo(self):
        studio = self.week()
        self.pack('wf_07').apply(dict(mode='none'), self.company)
        other = studio.with_context(allowed_company_ids=self.other.ids)
        shift = other.save_shift(dict(name='Office', start='09:00', end='17:00', break_minutes=0))['id']
        other.save_week(dict(name='Office week', weeks=[[shift] * 7]))
        other.save_rules({'clock': {'before': 2, 'after': 2}, 'rates': {'normal': 180, 'holiday': 350, 'night': 40}})
        self.assertFalse(other.confirm_rules()['problems'])
        other_rules = other.rules()
        self.assertEqual(other_rules['rates']['holiday'], 350)
        # The reversible case has one company-wide rate for each nationality.
        self.night_rate()
        # A displayed default is not a stored fallback for people with no nationality.
        self.env['hr.overtime.config'].create([
            dict(name=kind, company_id=self.company.id, country_id=False, overtime_type=kind, rate_multiplier=rate)
            for kind, rate in [('weekday', 1.5), ('weekend', 2.0), ('holiday', 2.5)]])
        person = self.env['hr.employee'].create(dict(name='Example staff member', company_id=self.company.id))
        person.pb_attendance_category = False
        for key, value, bad in self.rule_cases():
            with self.subTest(key=key), closing(self.env.cr.savepoint()):
                pack = self.pack(key)
                self.assertEqual([w['code'] for w in pack.confirmation(value, self.company)], ['people', 'worker'])
                self.round_trip(pack, value, bad)
                self.assertEqual(other.rules(), other_rules)
                self.assertFalse(any(line['hours'] for line in studio.rules()['late']['worker']))
                studio.change_rules()
                self.assertIn('draft', pack.blocked(self.company, value))

    def night_rate(self):
        self.env['hr.overtime.config'].create(dict(name='Night', company_id=self.company.id,
            country_id=False, overtime_type='night', rate_multiplier=1.30))

    def test_ungrouped_example_is_local_and_shows_late_minutes(self):
        studio = self.week()
        self.pack('wf_07').apply(dict(mode='none'), self.company)
        person = self.env['hr.employee'].create(dict(name='Example', company_id=self.company.id))
        studio.assign_week(person.ids, self.week_id, fields.Date.to_string(studio._today()))
        # Joining the active policy assigns Worker automatically on creation.
        person.pb_attendance_category = False
        self.assertFalse(person.pb_attendance_category)
        result = self.pack('wf_09').example(dict(before=1, after=4), self.company,
                                            dict(employee_id=person.id, in_minutes=5))
        self.assertIn('This example uses Worker because no group is set.', result)
        self.assertIn('Arrived 5 minutes late.', result)
        self.assertNotRegex(result, r'\d+\.\d{3,}')
        self.assertFalse(person.pb_attendance_category)
        for lang in ('vi_VN', 'id_ID'):
            self.assertEqual(_display(1.5, lang), '1,5')

    def test_undo_keeps_later_answers_and_example_is_read_only(self):
        studio = self.week()
        self.night_rate()
        self.pack('wf_07').apply(dict(mode='none'), self.company)
        person = self.env['hr.employee'].create(dict(name='Sample worker', company_id=self.company.id))
        studio.assign_week(person.ids, self.week_id, fields.Date.to_string(studio._today()))
        window = self.pack('wf_09')
        before = window.current(self.company)
        answer = self.confirm(window, dict(before=1, after=4))
        rules = studio.rules()
        token = self.service.review_settings()['token']
        sample = self.service.review_example(token, answer.id, dict(employee_id=person.id, out_minutes=180))
        self.assertIn('Overtime', sample['text'])
        self.assertEqual(studio.rules(), rules)
        self.assertTrue(self.change(answer)['can_undo'])
        night = self.pack('wf_10')
        value = {'on': True, 'from': '20:00', 'to': '05:30', 'extra': 33}
        self.assertTrue(self.change(self.confirm(night, value))['can_undo'])
        self.change(answer, 'undo')
        self.assertEqual(window.current(self.company), before)
        self.assertEqual(night.current(self.company), value)

    def test_undo_restores_only_originally_ungrouped_people(self):
        studio = self.week()
        self.pack('wf_07').apply(dict(mode='none'), self.company)
        people = self.env['hr.employee'].create([dict(name=name, company_id=self.company.id)
                                                  for name in ('One', 'Two', 'Three')])
        people[:2].pb_attendance_category = False
        people[2].pb_attendance_category = 'manager'
        pack = self.pack('wf_09')
        answer = self.confirm(pack, dict(before=1, after=4))
        saved = self.change(answer)
        self.assertTrue(saved['can_undo'], saved)
        self.assertTrue(any('2 people will go back' in t['message'] for t in saved['confirmations']))
        self.assertEqual(people.mapped('pb_attendance_category'), ['worker', 'worker', 'manager'])
        with self.assertRaises(UserError):
            self.change(answer, 'undo', omit='restore_groups')
        with closing(self.env.cr.savepoint()):
            people[0].pb_attendance_category = 'manager'
            with self.assertRaisesRegex(UserError, 'staff list'):
                self.change(answer, 'undo')
        self.change(answer, 'undo')
        self.assertEqual(people.mapped('pb_attendance_category'), [False, False, 'manager'])
        self.assertLessEqual(studio._rules_state()[1].name.count('(revision)'), 1)

    def test_night_times_and_missing_break_have_specific_errors(self):
        self.week()
        night = self.pack('wf_10')
        with self.assertRaisesRegex(UserError, 'different times') as caught:
            night.validate_client_step({'to': '22:00'}, {'on': True, 'from': '22:00', 'to': '22:00'})
        self.assertEqual(caught.exception.time_box, dict(time=True, field='to'))
        shift = self.pack('wf_06')
        row = dict(shift_id=self.shift, overtime_from='16:00', break_minutes=30, break_start='')
        with self.assertRaisesRegex(UserError, 'Row 1.*Day.*First break starts') as caught:
            shift.clean(dict(rows=[row]))
        self.assertEqual(caught.exception.time_box['field'], 'break_start')
        worker = self.env['hr.employee'].create(dict(name='Alex', company_id=self.company.id))
        with self.assertRaisesRegex(UserError, 'Alex.*working week.*Workforce'):
            self.pack('wf_09').example(dict(before=1, after=3), self.company, dict(employee_id=worker.id))

    def test_platform_administrator_cannot_borrow_attendance_rights(self):
        self.week()
        self.pack('wf_07').apply(dict(mode='none'), self.company)
        answer = self.confirm(self.pack('wf_09'), dict(before=1, after=3))
        restricted = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Review only', 'login': 'time-review@example.invalid', 'company_id': self.company.id,
            'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_system').ids)]})
        service = self.service.with_user(restricted).with_context(allowed_company_ids=self.company.ids)
        review = service.review_settings()
        self.assertIn('attendance manager', review['rows'][0]['blocked'])
        self.assertIn('Hours before each shift', review['rows'][0]['summary'])
        self.assertTrue(review['rows'][0]['read_only'])
        with self.assertRaises(UserError):
            service.change_review(review['token'], 'apply', answer.id)

    def test_shift_scope_later_times_and_bounds(self):
        pack = self.pack('wf_06')
        self.assertTrue(pack.later(self.company))
        with self.assertRaises(AccessError):
            self.confirm(pack, {})
        studio = self.week()
        self.assertFalse(pack.later(self.company))
        self.assertEqual([r['shift_id'] for r in pack.choices(self.company)['rows']], [self.shift])
        row = self.rule_cases()[0][1]['rows'][0]
        outside = studio.save_shift(dict(name='Evening', start='16:00', end='23:00', break_minutes=30))['id']
        for bad in [dict(row, overtime_from='08:00'), dict(row, overtime_from='16:01'),
                    dict(row, second_break_start='11:10'), dict(row, break_start='15:55'),
                    dict(row, shift_id=outside), dict(row, break_minutes=True)]:
            with self.assertRaises(UserError):
                pack.clean(dict(rows=[bad]))
        from odoo.addons.pb_workforce_setup.models import rules
        for key, field, constant in [('wf_09', 'before', 'CLOCK_HOURS'), ('wf_10', 'extra', 'NIGHT_EXTRA'),
                                     ('wf_11', 'holiday', 'OVERTIME_PERCENT')]:
            with patch.object(rules, constant, (0, 123)):
                self.assertEqual(self.pack(key).choices(self.company)[field]['max'], 123)
        night = self.pack('wf_10')
        with self.assertRaises(UserError):
            night.clean({'on': True, 'from': '06:00', 'to': '06:00', 'extra': 0})

    def test_limits_use_real_caps_and_keep_own_copy(self):
        pack = self.pack('wf_12')
        if 'pb.ot.ceiling' not in self.env:
            self.skipTest('Overtime limits are optional.')
        from odoo.addons.pb_settings.models import inplace_settings
        with patch.dict(inplace_settings.OT_MAX, weekly_cap=140):
            self.assertEqual(pack.choices(self.company)['weekly_cap']['max'], 140)
        caps = dict(pack.current(self.company), weekly_cap=17, annual_cap_special=280)
        self.assertEqual(pack.confirmation(caps, self.company)[0]['code'], 'bonus')
        self.assertIn('Undo', pack.undo_confirmation(dict(value=caps), self.company)[0]['message'])
        with self.assertRaises(UserError) as caught:
            pack.clean(dict(caps, weekly_cap=169))
        self.assertEqual(caught.exception.time_box, dict(time=True, field='weekly_cap'))
        for field, maximum in [('monthly_cap', 744), ('annual_cap', 8784), ('annual_cap_special', 8784)]:
            self.assertEqual(pack.clean(dict(caps, **{field: maximum}))[field], maximum)
            for invalid in (maximum + 1, 99999):
                with self.assertRaises(UserError) as caught:
                    pack.clean(dict(caps, **{field: invalid}))
                self.assertEqual(caught.exception.time_box, dict(time=True, field=field))
                self.assertIn(pack.choices(self.company)[field]['label'], str(caught.exception))
        self.round_trip(pack, caps, dict(caps, weekly_cap=169))
        self.assertTrue(pack.hidden(self.company, caps)['own'])

    def test_extra_hours_shared_warning_and_empty_restore(self):
        pack = self.pack('wf_20')
        state = pack.current(self.company)
        if not state:
            self.skipTest('Extra hours are optional.')
        self.assertTrue(state['on'])
        self.assertEqual(pack.confirmation(dict(on=False), self.company)[0]['code'], 'shared')
        self.round_trip(pack, dict(on=False), dict(on=1), shared=True)
        pack.service(self.company).extra_hours_off()
        other = self.pack('wf_20')
        self.assertIn('no saved', other.blocked(self.other, dict(on=True)))

    def test_clocks_later_reversed_switch_and_error_response(self):
        pack = self.pack('wf_23')
        self.assertTrue(pack.later(self.company))
        with self.assertRaises(AccessError):
            self.confirm(pack, {})
        device = self.env['pb.clock.device'].create(dict(name='Entry', company_id=self.company.id,
            kind='terminal', serial='TEST-CLOCK-1'))
        self.assertTrue(pack.later(self.company))
        device.allowed_at = fields.Datetime.now()
        self.assertFalse(pack.later(self.company))
        view = self.plan._pack_client_view(pack.question, self.env['pb.cs.answer'])
        self.assertTrue(view['step']['current'])
        device.state = 'blocked'
        self.assertTrue(pack.later(self.company))
        self.env['pb.clock.connector'].create(dict(name='Office', company_id=self.company.id,
                                                  source_group='Office', state='connected'))
        self.assertFalse(pack.later(self.company))
        from odoo.addons.pb_clock.models import clock_lens
        with patch.object(clock_lens, 'SPAN_HOURS', (9, 32)):
            self.assertEqual(pack.choices(self.company)['max_span_h']['min'], 9)
        value = dict(max_span_h=16.5, double_tap_min=3, trust_direction=True, encrypted=False, alert_mail=False)
        self.assertFalse(self.company.pb_clock_allow_plain)
        with self.assertRaises(UserError) as caught:
            pack.clean(dict(value, double_tap_min=31))
        self.assertEqual(caught.exception.time_box, dict(time=True, field='double_tap_min'))
        self.assertEqual(pack.confirmation(value, self.company)[0]['code'], 'plain')
        pack.confirmations = ('plain',)
        with patch.object(type(pack.service(self.company)), 'save_settings', return_value={'error': 'bad_field'}):
            with self.assertRaisesRegex(UserError, 'Check the settings'):
                pack.apply(value, self.company)
        pack.apply(value, self.company)
        self.assertTrue(self.company.pb_clock_allow_plain)
        pack.apply(dict(value, encrypted=True), self.company)
        self.assertFalse(self.company.pb_clock_allow_plain)
        self.round_trip(pack, value, dict(value, double_tap_min=31))

    def test_self_service_and_both_pay_switches(self):
        pack = self.pack('wf_24')
        if not pack.can_open(self.company):
            self.skipTest('Self-service is optional.')
        self.assertIn('immediately', pack.confirmation({}, self.company)[0]['message'])
        self.assertEqual(pack.sheet_choice('both'), dict.fromkeys(pack.fields, True))
        self.round_trip(pack, {k: not v for k, v in pack.current(self.company).items()}, {pack.fields[0]: True})

    def test_pay_switches_and_no_follow_up_when_off(self):
        pack = self.pack('at_05')
        if not pack.can_open(self.company):
            self.skipTest('Pay approvals are optional.')
        pack.confirmations = ('pay',)
        pack.apply(dict(pb_timesheet_payroll=False), self.company)
        before = pack.current(self.company)
        value = dict(pb_timesheet_payroll=True, pb_timesheet_block_run=not before['pb_timesheet_block_run'])
        self.round_trip(pack, value, dict(pb_timesheet_payroll=True))
        for block in (False, True):
            pack.apply(dict(pb_timesheet_payroll=True, pb_timesheet_block_run=block), self.company)
            off = dict(pb_timesheet_payroll=False)
            self.assertIsNone(pack.next_step(off))
            self.assertEqual(len(pack.steps(off)), 1)
            pack.apply(off, self.company)
            self.assertFalse(self.company.pb_timesheet_payroll)
            self.assertEqual(self.company.pb_timesheet_block_run, block)

    def test_reviewer_without_settings_access_sees_both_versions(self):
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Review analyst', 'login': 'reviewer@example.invalid', 'company_id': self.company.id,
            'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})
        self.plan.write(dict(mode='analyst', analyst_id=user.id))
        pack = self.pack('py_12')
        answer = self.plan.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=pack.question.id,
            state='answered', revision=1, value=dict(pb_review_change_pct=20)))
        # Seed the previous decision through the administrator's scoped plan.
        decisions = self.service._review_plan(changing=True).env['pb.cs.requirement']
        decisions.create(dict(answer_id=answer.id, revision=1,
            decision='accepted', reviewed=dict(pb_review_change_pct=10), accepted_correction=dict(pb_review_change_pct=10)))
        reviewer = self.service.with_user(user).with_context(allowed_company_ids=self.company.ids)
        with patch.object(type(decisions), 'create', side_effect=AssertionError('Review created a decision')), \
                patch.object(type(decisions), 'write', side_effect=AssertionError('Review changed a decision')):
            review = reviewer.review_settings()
        row = next(row for row in review['rows'] if row['id'] == answer.id)
        self.assertTrue(row['read_only'] and row['blocked'])
        self.assertIn('20', row['client_text'])
        self.assertNotIn('10', row['client_text'])
        self.assertIn('10', row['correction'])
        self.assertFalse(row.get('current_lines'))

        # A later answer edit may copy the correction without granting
        # the editor permission to create decisions or accepting it again.
        answer._write_revision(dict(revision=2, clarification='Please check.', clarification_revision=2))
        copy = answer._current_requirement()
        self.assertEqual(copy.accepted_correction, dict(pb_review_change_pct=10))
        self.assertFalse(copy.decision)
        self.assertEqual(copy.create_uid, self.service.env.user)

    def test_analyst_can_read_all_time_answers_without_settings_rights(self):
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Time analyst', 'login': 'time-analyst@example.invalid', 'company_id': self.company.id,
            'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})
        self.plan.write({'mode': 'analyst', 'analyst_id': user.id})
        cases = dict(wf_24=dict(pb_ess_portal_clock=True, pb_me_project_time_enabled=False),
                     at_05=dict(pb_timesheet_payroll=False))
        if 'pb.workforce.setup' in self.env:
            self.week()
            cases.update({key: value for key, value, bad in self.rule_cases()})
            day = str(self.service.env['pb.workforce.setup']._monday() + timedelta(days=14))
            self.env['hr.department'].create(dict(company_id=self.company.id, name='Office'))
            self.env['hr.employee'].create(dict(company_id=self.company.id, name='Worker'))
            for key, row in dict(wf_02=dict(name='Second', weeks=[[self.shift] * 7]),
                                 wf_03=dict(name='Cycle', days=[self.shift, False], start_date=day),
                                 wf_04=dict(audience='everyone', week_id=self.week_id, date_from=day),
                                 wf_05=dict(name='Day', date=day, kind='company'),
                                 wf_08=dict(audience='everyone', group='manager'),
                                 wf_26=dict(weekday='0', required_headcount=3),
                                 op_13=dict(week_start=day, amount=200)).items():
                if self.env.ref('pb_client_setup.q_' + key)._pack().model in self.env:
                    cases[key] = dict(rows=[row])
            cases.update(wf_01=dict(rows=[dict(name='Day', start='08:00', end='16:00', break_minutes=30)]),
                         wf_07=dict(mode='none'), wf_20=dict(on=False), wf_30=dict(on=True))
        if 'pb.work.rules' in self.env:
            cases['wf_13'] = self.pack('wf_13').prefill(self.company)
        if 'pb.ot.ceiling' in self.env:
            cases['wf_12'] = dict.fromkeys(self.pack('wf_12').fields, 0)
        if 'pb.clock.lens' in self.env:
            self.env['pb.clock.connector'].create(dict(name='Office', company_id=self.company.id,
                source_group='Office', state='connected'))
            cases['wf_23'] = dict(max_span_h=16, double_tap_min=1, trust_direction=False, encrypted=True, alert_mail=True)
        for key, value in cases.items():
            question = self.env.ref('pb_client_setup.q_' + key)
            self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=question.id,
                state='answered', value=value, revision=1))
        review = self.service.with_user(user).with_context(allowed_company_ids=self.company.ids).review_settings()
        self.assertEqual(len(review['rows']), len(cases))
        for row in review['rows']:
            self.assertTrue(row['text'] and row['blocked'], row)
            self.assertFalse(row['can_undo'] or row['link']['action'] or row.get('confirmations'), row)

    def test_missing_rate_is_not_an_existing_fallback(self):
        self.week()
        self.env['hr.overtime.config'].search([('overtime_type', '=', 'weekday')]).active = False
        pack = self.pack('wf_11')
        self.assertIn('normal', pack._differences(dict(normal=175, rest_day=225, holiday=325)))

    def test_rates_by_nationality_are_shown_and_undo_is_refused(self):
        self.week()
        self.pack('wf_07').apply(dict(mode='none'), self.company)
        self.company.country_id = self.env.ref('base.vn')
        config = self.env['hr.overtime.config']
        config.search([('overtime_type', '=', 'holiday')]).active = False
        for local in (False, True):
            with self.subTest(local=local), closing(self.env.cr.savepoint()):
                config.create(dict(name='General', company_id=False, country_id=False,
                                   overtime_type='holiday', rate_multiplier=2.5))
                config.create(dict(name='Country', company_id=self.company.id if local else False,
                                   country_id=self.company.country_id.id, overtime_type='holiday', rate_multiplier=3))
                pack = self.pack('wf_11')
                value = dict(pack.current(self.company), holiday=325)
                answer = self.confirm(pack, value)
                row = self.service.review_settings()['rows'][0]
                self.assertFalse(row['undo_available'])
                for text in ('250%', '300%', 'You cannot undo this change here.'):
                    self.assertIn(text, row['summary'])
                self.assertNotIn('Undo restores', row['summary'])
                saved = self.change(answer)
                self.assertFalse(saved['can_undo'])
                self.assertIn('You cannot undo this change here.', saved['summary'])
                self.assertEqual(pack.current(self.company), value)
                with self.assertRaises(UserError):
                    self.change(answer, 'undo')
        general = config.create(dict(name='Company', company_id=self.company.id, country_id=False,
                                     overtime_type='holiday', rate_multiplier=2.5))
        config.create(dict(name='Country', company_id=self.company.id, country_id=self.company.country_id.id,
                           overtime_type='holiday', rate_multiplier=3))
        self.assertIn('rates differ', pack.blocked(self.company, value))
        general.rate_multiplier = 2.125
        self.assertIn('fraction', pack.blocked(self.company, value))

    def test_unstored_defaults_need_a_real_save(self):
        studio = self.week()
        self.pack('wf_07').apply(dict(mode='none'), self.company)
        ident = studio.save_shift(dict(name='Short', start='08:00', end='12:00', break_minutes=0))['id']
        studio.save_week(dict(name='Short week', weeks=[[ident] * 7]))
        pack = self.pack('wf_06')
        value = pack.clean(dict(rows=[dict(shift_id=ident, overtime_from='12:00', break_minutes=0)]))
        self.assertIsNone(pack.current(self.company, value))
        self.assertIn('Day', pack.preview(value))
        self.assertEqual([label for label, text in pack.submitted_lines(value, self.company)], ['Short'])
        answer = self.confirm(pack, value)
        self.assertEqual(self.service.review_settings()['rows'][0]['kind'], 'draft')
        self.assertFalse(self.change(answer)['can_undo'])
        self.assertEqual(pack.current(self.company, value), value)
        self.assertTrue(next(r['stored'] for r in studio.rules()['shifts'] if r['shift_id'] == ident))

    def test_shared_only_week_and_draft_and_advanced_rules(self):
        studio = self.week()
        pack = self.pack('wf_06')
        with closing(self.env.cr.savepoint()):
            self.env['hr.shift.template'].browse(self.shift).company_id = False
            self.assertTrue(pack.later(self.company))
            with self.assertRaises(UserError):
                pack.clean(self.rule_cases()[0][1])
        studio.save_rules({'clock': {'before': 1}})
        self.assertEqual(studio.rules()['state'], 'draft')
        for key, value, bad in self.rule_cases():
            self.assertIn('draft', self.pack(key).blocked(self.company, value))
        self.assertFalse(studio.confirm_rules()['problems'])
        policy = self.env['pb.attendance.policy'].create(dict(name='Another policy', company_id=self.company.id,
            tz='UTC', shift_ids=[Command.create(dict(template_id=self.shift, normal_end_offset=8,
                break_start_offset=4, break_hours=.5))], band_ids=[Command.create(dict(category=c, minimum=0,
                open_ended=True, hours=0, confirmed=True)) for c in ('worker', 'manager')]))
        policy.action_activate()
        for key, value, bad in self.rule_cases():
            blocked = self.pack(key).compare(self.company, value)
            self.assertIn('more than one', blocked['blocked'])
            self.assertNotIn(('', blocked['blocked']), blocked['before_lines'])

    def test_short_answers_and_history(self):
        self.week()
        for key in ('wf_09', 'wf_12'):
            self.assertIn('3', self.pack(key).preview({'rows': [{'1': '1', '2': '3'}]}))
        self.assertEqual(self.pack('wf_09').lines(dict(before=1.0, after=.5), self.company)[0][1], '1')
        self.assertEqual(self.pack('wf_20').sheet_choice('yes'), dict(on=True))
        night = self.pack('wf_10')
        self.assertEqual(night.clean(dict(on='no')), dict(on=False))
        self.assertIsNone(night.next_step(dict(on=False)))
        self.assertEqual(len(night.steps(dict(on=False))), 1)
        self.pack('wf_07').apply(dict(mode='none'), self.company)
        night.apply(self.rule_cases()[2][1], self.company)
        before = night.current(self.company)
        answer = self.confirm(night, dict(on=False))
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(night.current(self.company), dict(before, on=False))
        self.change(answer, 'undo')
        self.assertEqual(night.current(self.company), before)

    def test_client_applies_workforce_menu(self):
        from .common import application_client, application_offer, apply_offer
        pack = self.pack('wf_30')
        desired = not self.company.pb_workforce_workspace_enabled
        client = application_client(self, 'everyday')
        answer, card = application_offer(client, pack.question, dict(on=desired))
        apply_offer(self, client, answer, card)
        self.assertEqual(self.company.pb_workforce_workspace_enabled, desired)

    def test_workforce_menu(self):
        pack = self.pack('wf_30')
        self.round_trip(pack, dict(on=not self.company.pb_workforce_workspace_enabled), dict(on='sometimes'))

    def test_overtime_menu_upgrade_keeps_custom_titles(self):
        from odoo.modules.module import get_module_path
        keys = ('pb_hr_workforce.action_pb_ot_ceiling', 'pb_hr_workforce.menu_ot_ceiling_config')
        if not all(self.env.ref(key, False) for key in keys):
            self.skipTest('Overtime limits are optional.')
        self.env['res.lang']._activate_lang('vi_VN')
        path = Path(get_module_path('pb_hr_workforce')) / 'migrations/19.0.4.27.6/post-migrate.py'
        spec = spec_from_file_location('overtime_menu_migration', path)
        migration = module_from_spec(spec)
        spec.loader.exec_module(migration)
        for key in keys:
            record = self.env.ref(key).with_context(lang='vi_VN')
            record.update_field_translations('name', {'vi_VN': 'Mức trần làm thêm giờ'})
            migration.migrate(self.env.cr, '19.0.4.27.5')
            self.assertEqual(record.name, 'Giới hạn làm thêm giờ')
            record.update_field_translations('name', {'vi_VN': 'Local title'})
            migration.migrate(self.env.cr, '19.0.4.27.5')
            self.assertEqual(record.name, 'Local title')

    def test_upgrade_only_replaces_old_stock_titles(self):
        for version in ('19.0.14.3.4', '19.0.14.3.5'):
            self._check_stock_titles(version)

    def _check_stock_titles(self, version):
        path = Path(__file__).parents[1] / 'migrations' / version / 'post-migrate.py'
        spec = spec_from_file_location('time_titles_migration', path)
        migration = module_from_spec(spec)
        spec.loader.exec_module(migration)
        for lang in ('vi_VN', 'id_ID'):
            self.env['res.lang']._activate_lang(lang)
            for key, titles in migration.TITLES.items():
                question = self.env.ref('pb_client_setup.' + key).with_context(lang=lang)
                *earlier, current = titles[lang]
                for old in earlier:
                    question.update_field_translations('name', {lang: old})
                    migration.migrate(self.env.cr, '19.0.14.3.3')
                    self.assertEqual(question.name, current)
                question.update_field_translations('name', {lang: 'Local title'})
                migration.migrate(self.env.cr, '19.0.14.3.3')
                self.assertEqual(question.name, 'Local title')

    def test_migration_keeps_clock_history_and_reopens_old_drafts_once(self):
        old = self.env.ref('pb_client_setup.q_op_14')
        owner = self.env.ref('pb_client_setup.q_wf_23')
        self.assertEqual(old.retired_into, owner)
        self.assertNotIn(old, self.plan._assigned_questions(False))
        history, draft = self.env['pb.cs.answer'].create([
            dict(plan_id=self.plan.id, question_id=old.id, state='answered', value=dict(choice='yes')),
            dict(plan_id=self.plan.id, question_id=owner.id, state='answered', value={'rows': [{'0': '3'}]})])
        path = Path(__file__).parents[1] / 'migrations/19.0.14.0.0/post-migrate.py'
        spec = spec_from_file_location('time_migration', path)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        for run in range(2):
            module.migrate(self.env.cr, '19.0.13.2.3')
            self.assertEqual(history.state, 'answered')
            self.assertEqual(history.value, dict(choice='yes'))
            self.assertEqual(draft.state, 'open')
            self.assertEqual(draft.value, {'rows': [{'0': '3'}]})
        notices = self.service.review_settings()['later']
        self.assertTrue(any(r['id'] == old.id and 'Now asked under' in r['reason'] for r in notices))

    def overtime(self):
        pack = self.pack('wf_13')
        self.assertTrue(pack.later(self.company))
        if 'pb.workforce.setup' in self.env:
            self.week()
        else:
            self.shift = self.env['hr.shift.template'].create(dict(name='Day', code='OT', company_id=self.company.id,
                start_hour=8, end_hour=16, break_duration=0)).id
        self.assertFalse(pack.later(self.company))
        self.assertTrue(pack.can_open(self.company))
        return pack, pack._service(self.company), pack.prefill(self.company)['rules']

    def test_overtime_one_version_ticks_preview_rollback_and_undo(self):
        pack, service, page = self.overtime()
        other = pack._service(self.other)
        prior = other.load_settings()
        own = other.save_settings(self.other.id, prior['revision'], dict(name='Office', date_from=page['date_from'],
            values=dict(prior['values'], tie_minutes=25)), activate=True)
        self.assertEqual(len(pack.steps({})), 1)
        self.assertEqual(page['date_from'], pack._suggested())
        first = pack.compare(self.company, dict(rules=page))
        self.assertTrue(all(label for label, value in first['before_lines']))
        self.assertIn(('Start date', 'Default rules'), first['before_lines'])
        self.assertIn('Example for a shift', pack.client_example(dict(rules=page), self.company))
        self.assertEqual(pack.choices(self.company)['times']['to'], 'Earlier than')
        self.assertTrue(page['date_from'].endswith('-01'))
        self.assertGreater(page['date_from'], str(pack._today()))
        self.assertTrue(pack.choices(self.company)['auto_later'])
        self.assertTrue(pack.choices(self.company)['allowance_later'])
        page.update(date_from=str(pack._today() - timedelta(days=1)), absence='review',
                    overtime_breaks=[dict(start='18:00', minutes=20)], holiday_base_when_worked=True)
        page['groups'][0].update(method='blocks', block=30, minimum=15, allow_late=False)
        page['groups'].append(dict(key='office', name='Office', basis='weekly', threshold=40))
        self.env['hr.employee'].create(dict(name='New worker', company_id=self.company.id))
        self.env['hr.employee'].create(dict(name='Other worker', company_id=self.other.id))
        value = pack.clean(dict(rules=page))
        self.assertEqual(pack.clean(value), value)
        answer = self.confirm(pack, value)
        review = self.service.review_settings()
        ticks = review['rows'][0]['confirmations']
        self.assertEqual([t['code'] for t in ticks], ['past', 'groups', 'review'])
        self.assertIn('One person', ticks[1]['message'])
        sample = self.service.review_example(review['token'], answer.id, dict(shift=self.shift, extra=44))
        self.assertIn('30 minutes of overtime', sample['text'])
        self.assertFalse(service.load_settings()['id'])
        result = self.service.change_review(review['token'], 'update', value=[answer.id])
        self.assertEqual(result['batch_summary'], dict(saved=0, not_saved=1))
        for warning in ticks:
            self.assertTrue(self.change(answer, omit=warning['code'])['save_failed'])
            self.assertFalse(service.load_settings()['id'])
        with patch.object(type(pack), 'verify', side_effect=UserError('Nothing was saved.')):
            self.assertTrue(self.change(answer)['save_failed'])
        self.assertFalse(service.load_settings()['id'])
        saved = self.change(answer)
        self.assertTrue(saved['can_undo'], saved)
        self.assertEqual([w['code'] for w in saved['confirmations']], ['past'])
        self.assertIn('default rules', saved['summary'])
        data = service.load_settings()
        self.assertEqual(len(data['history']), 1)
        self.assertEqual(pack.current(self.company), value)
        self.assertEqual(other.load_settings()['revision'], own['revision'])
        with self.assertRaises(UserError):
            self.change(answer, 'undo', omit='past')
        self.assertEqual(service.load_settings()['id'], data['id'])
        self.change(answer, 'undo')
        restored = service.load_settings()
        self.assertEqual(len(restored['history']), 2)
        self.assertEqual(restored['date_from'], page['date_from'])
        from odoo.addons.pb_attendance_policy.models.work_rules import defaults
        self.assertEqual(restored['values'], defaults())

    def test_overtime_undo_only_owned_keys_and_same_date(self):
        pack, service, page = self.overtime()

        def version(day, activate=True, **changes):
            current = service.load_settings()
            values = dict(current['values'], **changes)
            return service.save_settings(self.company.id, current['revision'],
                dict(name='Example', date_from=day, values=values), activate=activate)

        earlier = version(str(pack._today() - timedelta(days=7)), exit_repeat_minutes=3, absence='review')
        answer = self.confirm(pack, dict(rules=dict(page, holiday_base_when_worked=True)))
        saved = self.change(answer)
        self.assertTrue(saved['can_undo'])
        self.assertEqual([w['code'] for w in saved['confirmations']], ['review'])
        self.assertEqual(service.load_settings()['values']['exit_repeat_minutes'], 3)
        version(page['date_from'], exit_repeat_minutes=7, capture_after_hours=5)
        self.change(answer, 'undo')
        restored = service.load_settings()
        self.assertEqual(restored['date_from'], page['date_from'])
        self.assertEqual(restored['values'], dict(earlier['values'], exit_repeat_minutes=7, capture_after_hours=5))
        self.assertTrue(self.change(answer)['can_undo'])
        with closing(self.env.cr.savepoint()):
            version(page['date_from'], absence='review')
            with self.assertRaises(UserError):
                self.change(answer, 'undo')
        self.assertTrue(next(r for r in self.service.review_settings()['rows'] if r['id'] == answer.id)['can_undo'])
        later = str(pack._date(page['date_from']) + timedelta(days=1))
        later_version = version(later)
        with self.assertRaisesRegex(UserError, 'on or after'):
            self.change(answer, 'undo')
        self.assertEqual(service.load_settings()['id'], later_version['id'])
        with self.assertRaisesRegex(UserError, 'on or after'):
            pack.apply(dict(rules=page), self.company)
        version(later, activate=False)
        with self.assertRaisesRegex(UserError, 'draft'):
            pack.apply(dict(rules=dict(page, date_from=later)), self.company)

    def test_overtime_shift_offsets_and_real_preview(self):
        pack, service, page = self.overtime()
        page.update(shift_choice='auto', match_templates=[self.shift])
        self.assertIn('Confirm', pack.blocked(self.company, dict(rules=page)))
        self.pack('wf_07').apply(dict(mode='none'), self.company)
        self.assertFalse(pack.choices(self.company)['auto_later'])
        self.pack('wf_06').apply(self.rule_cases()[0][1], self.company)
        band = {'shift_id': self.shift, 'from': '16:00', 'to': '17:00', 'count': '16:00'}
        page['groups'][0].update(method='bands', bands=[band])
        value = pack.clean(dict(rules=page))
        self.assertEqual(value['rules']['groups'][0]['bands'], [band])
        self.assertIn('4:00 pm', pack.preview(value))
        self.assertEqual(pack.read_answer(value)['rules']['groups'][0]['bands'], [band])
        self.assertEqual(pack.clean(pack.read_answer(value)), value)
        self.assertIn('30 minutes', pack.example(value, self.company, dict(shift=self.shift, extra=45)))
        self.assertFalse(service.load_settings()['id'])
        self.assertTrue(self.change(self.confirm(pack, value))['can_undo'])
        self.assertEqual(pack.current(self.company), value)
        self.assertEqual(service.load_settings()['values']['groups'][0]['bands'], [
            {'templates': [self.shift], 'from': 30, 'to': 90, 'count': 30}])
        other = self.env['hr.shift.template'].create(dict(name='Other', code='OTHER', company_id=self.other.id,
            start_hour=8, end_hour=16, break_duration=0))
        with self.assertRaises(UserError):
            pack.clean(dict(rules=dict(page, match_templates=[other.id])))
        with self.assertRaises(UserError):
            pack.example(value, self.company, dict(shift=other.id))

    def test_overtime_both_answer_orders_use_confirmed_finish_and_detect_drift(self):
        pack, service, page = self.overtime()
        shifts = self.pack('wf_06')
        rules = self.rule_cases()[0][1]
        band = {'shift_id': self.shift, 'from': '16:00', 'to': '17:00', 'count': '16:00'}
        page['groups'][0].update(method='bands', bands=[band])
        for first in (True, False):
            with self.subTest(overtime_first=first), closing(self.env.cr.savepoint()):
                pair = [(pack, dict(rules=dict(page, shift_choice='auto', match_templates=[self.shift]))), (shifts, rules)]
                answers = [self.confirm(p, v) for p, v in (pair if first else reversed(pair))]
                answer = answers[0 if first else 1]
                self.assertIn('finishing times', pack.blocked(self.company, dict(rules=page)))
                late = self.confirm(self.pack('wf_07'), dict(mode='none'))
                review = self.service.review_settings()
                result = self.service.change_review(review['token'], 'update', value=[r.id for r in answers] + [late.id])
                self.assertEqual(result['batch_summary'], dict(saved=3, not_saved=0), result)
                self.assertEqual(answer.value['rules']['groups'][0]['bands'], [band])
                self.assertIn('30 to 90 minutes', pack.preview(answer.value))
                self.assertEqual(service.load_settings()['values']['groups'][0]['bands'][0]['from'], 30)
                shifts.apply(dict(rows=[dict(rules['rows'][0], overtime_from='15:45')]), self.company)
                row = next(r for r in self.service.review_settings()['rows'] if r['id'] == answer.id)
                self.assertIn('changed since', row['issue'])
                client = self.plan.sudo()._pack_client_view(answer.question_id, answer)
                self.assertEqual(client['status'], 'Changed since this answer')
                self.assertFalse(row['can_undo'])
                self.assertFalse(row['already'])
                with self.assertRaisesRegex(UserError, 'changed since'):
                    self.change(answer, 'undo')

    def test_overtime_next_day_and_overnight(self):
        pack, service, page = self.overtime()
        band = {'shift_id': self.shift, 'from': '04:00', 'to': '05:00', 'count': '04:00'}
        page['groups'][0].update(method='bands', bands=[band])
        with self.assertRaisesRegex(UserError, 'From .*4:00 am.*before.*4:00 pm.*Did you mean'):
            pack.clean(dict(rules=page))
        band.update(next_day=True)
        self.assertIn('4:00 am next day', pack.preview(dict(rules=page)))
        night = self.service.env['pb.workforce.setup'].save_shift(dict(
            name='Night', start='22:00', end='07:00', break_minutes=0))['id']
        page['groups'][0]['bands'] = [{'shift_id': night, 'from': '08:00', 'to': '09:00', 'count': '08:00'}]
        value = pack.clean(dict(rules=page))
        self.assertIn('7:00 am next day', pack.preview(value))
        self.assertIn('60 minutes of overtime', pack.example(value, self.company, dict(shift=night, extra=75)))
        self.assertEqual(self.change(self.confirm(pack, value))['kind'], 'updated')
        self.assertEqual(service.load_settings()['values']['groups'][0]['bands'][0]['from'], 60)
        self.assertEqual(pack.current(self.company), value)

    def test_undone_future_start_does_not_block_earlier_publication(self):
        pack, service, page = self.overtime()
        last = str(pack._bounds()[1])
        answer = self.confirm(pack, dict(rules=dict(page, date_from=last, holiday_base_when_worked=True)))
        self.assertTrue(self.change(answer, omit='scheduled')['save_failed'])
        self.assertTrue(self.change(answer)['can_undo'])
        self.change(answer, 'undo')
        restored = service.load_settings()['id']
        earlier = pack.clean(dict(rules=page))
        self.assertFalse(pack.blocked(self.company, earlier))
        self.assertIn('future', [tick['code'] for tick in pack.confirmation(earlier, self.company)])
        pack.confirmations = ('future',)
        pack.apply(earlier, self.company)
        self.assertEqual(pack.current(self.company, earlier), earlier)
        self.assertEqual(service.load_settings()['id'], restored)
        expired = str(pack._bounds()[0] - timedelta(days=1))
        self.assertIn('Start date', pack.undo_issue(self.company, dict(value=earlier, saved_hidden=dict(date_from=expired))))

    def test_unsupported_time_answers_skip_the_provider_and_read_budget(self):
        from ..models.reading import _LOCAL_TABLES, _LOCAL_TIME
        self.assertEqual(set(_LOCAL_TABLES), {'rule_shifts', 'overtime_rules', 'work_weeks', 'repeating_roster',
                                             'days_off', 'shift_cover', 'schedule_budget', 'week_people', 'late_groups'})
        with patch.object(type(self.plan), '_connection') as connection, \
                patch.object(type(self.plan), '_remaining_reads') as budget, \
                patch.object(type(self.plan), '_request_reading') as provider:
            for name in _LOCAL_TIME:
                value = dict(rows=[dict(people=['Alex'])])
                self.assertEqual(self.plan._read_pack_words(None, SimpleNamespace(name=name), value, 'Alex'),
                                 (value, False))
            connection.assert_not_called()
            budget.assert_not_called()
            provider.assert_not_called()

    def test_missing_rules_app_is_deferred_even_when_shifts_exist(self):
        from ..models.overtime_rules import WorkRulesPack
        if 'hr.shift.template' in self.env:
            self.env['hr.shift.template'].create(dict(name='Day', code='OT', company_id=self.company.id,
                start_hour=8, end_hour=16, break_duration=0))
        pack = WorkRulesPack(self.service.env, self.service.env.ref('pb_client_setup.q_wf_13'))
        # Simulate only the missing model. Translations need the caller's real environment.
        with patch.object(pack, 'model', 'pb.work.rules.unavailable'):
            reason = pack.later(self.company)
            self.assertIn('Overtime rules are unavailable', reason['client'])
            self.assertEqual(pack.review_access(self.company), reason['admin'])
            self.assertEqual(pack.choices(self.company), {})

    def test_overtime_midnight_hint_break_fields_and_review_notes(self):
        pack, service, page = self.overtime()
        band = {'shift_id': 1, 'from': '23:00', 'to': '01:00', 'to_day': 1, 'count': '00:30'}
        shifts = {1: dict(start=900, end=1380, normal_end=1380)}
        with self.assertRaisesRegex(UserError, 'Count up to.*Next day'):
            pack._band(band, shifts)
        self.assertEqual(pack._band(dict(band, count_day=1), shifts)[1]['count'], 90)
        for row, reason in [(dict(start='18:00'), 'minutes'), (dict(start='18:00', minutes=''), 'minutes'),
                            (dict(minutes=15), 'start time')]:
            with self.assertRaisesRegex(UserError, 'Unpaid break 1.*' + reason):
                pack.clean(dict(rules=dict(page, overtime_breaks=[row])))
        answer = self.confirm(pack, dict(rules=page))
        draft = next(r for r in self.service.review_settings()['rows'] if r['id'] == answer.id)
        self.assertIn('Undo', draft['change_notes'][0][1])
        self.assertEqual(draft['comparison_after_lines'], pack.lines(dict(rules=page), self.company))

    def test_overtime_errors_identify_group_and_shift(self):
        pack, service, page = self.overtime()
        group = dict(page['groups'][0], name='Dispatch', basis='weekly', threshold=0)
        with self.assertRaisesRegex(UserError, 'Dispatch.*weekly hours'):
            pack.clean(dict(rules=dict(page, groups=[group])))
        group.update(basis='shift', method='bands', bands=[dict(shift_id=self.shift, **{
            'from': '10:00', 'to': '18:00', 'count': '18:00'})])
        with self.assertRaisesRegex(UserError, 'Dispatch.*Day.*From') as caught:
            pack.clean(dict(rules=dict(page, groups=[group])))
        self.assertEqual(caught.exception.time_box, dict(time=True, field='from', group=0, band=0))
        choices = pack.example_fields(dict(rules=page), self.company)[0]['choices']
        self.assertIn('08:00–16:00', choices[str(self.shift)])

    def test_overtime_date_limits_distant_version_and_legacy_bands(self):
        pack, service, page = self.overtime()
        for date_from in ('0001-01-01', '2062-01-01', str(pack._bounds()[1] + timedelta(days=1))):
            with self.assertRaisesRegex(UserError, 'Start date'):
                pack.clean(dict(rules=dict(page, date_from=date_from)))
        with self.assertRaisesRegex(UserError, 'Standard .*Minimum extra minutes'):
            pack.clean(dict(rules=dict(page, groups=[dict(page['groups'][0], minimum=-1)])))
        data = service.load_settings()
        far = service.save_settings(self.company.id, data['revision'], dict(
            name='Later', date_from='2062-01-01', values=data['values']), activate=True)
        answer = self.confirm(pack, dict(rules=page))
        self.assertTrue(self.change(answer, omit='future')['save_failed'])
        self.assertEqual(self.change(answer)['kind'], 'updated')
        self.assertEqual(service.load_settings()['id'], far['id'])
        self.assertEqual(pack.current(self.company)['rules']['date_from'], page['date_from'])
        group = dict(page['groups'][0], method='bands', bands=[{'from': 1440, 'to': 1500, 'count': 1440}])
        service.save_settings(self.company.id, service.load_settings()['revision'], dict(
            name='Current', date_from=page['date_from'], values=dict(data['values'], groups=[group])), activate=True)
        value = pack.prefill(self.company)
        self.assertEqual(pack.clean(value), value)
        self.assertIn('next day', pack.preview(value))
        partial = pack.clean(dict(rules=dict(page, groups=[dict(key='standard', name='Renamed')])))
        self.assertEqual(partial['rules']['groups'][0]['bands'], value['rules']['groups'][0]['bands'])

    def test_overtime_today_queue_gaps_archived_and_short_days(self):
        pack, service, page = self.overtime()
        day = pack._today()
        page.update(date_from=str(day))
        employees = self.env['hr.employee'].create([dict(name=n, company_id=self.company.id)
            for n in ('Ending', 'Starting', 'Former')])
        arrange = self.env['pb.work.arrangement'].with_company(self.company)
        for emp, start, end in [(employees[0], day, day + timedelta(days=3)),
                                (employees[1], day + timedelta(days=1), False)]:
            arrange.create(dict(employee_id=emp.id, kind='group', group_key='standard',
                date_from=start, date_to=end, reason='Working group'))
        arrange.create(dict(employee_id=employees[0].id, kind='short_day', date_from=day, reason='Shorter day'))
        now = fields.Datetime.now()
        roster = self.env['hr.shift.planning'].with_company(self.company).create(dict(employee_id=employees[2].id,
            company_id=self.company.id, date=day, shift_template_id=self.shift,
            start_datetime=now - timedelta(hours=9), end_datetime=now - timedelta(hours=1)))
        employees[2].active = False
        page['groups'].append(dict(key='office', name='Office'))
        self.assertEqual(pack._missing_groups(self.company, day), 3)
        page['groups'][0].update(basis='daily')
        self.assertIn('shorter paid day', pack.blocked(self.company, dict(rules=page)))
        page['groups'][0].update(basis='shift')
        answer = self.confirm(pack, dict(rules=page))
        self.assertTrue(self.change(answer, omit='past')['save_failed'])
        for action in ('apply', 'undo'):
            self.change(answer, action)
            self.assertTrue(self.env['pb.work.recalculation'].search_count([
                ('rule_id', '=', service.load_settings()['id']), ('roster_id', '=', roster.id), ('state', '=', 'queued')]))
        self.assertEqual(len(service.load_settings()['history']), 2)

    def test_overtime_invalid_groups_dates_and_breaks(self):
        pack, service, page = self.overtime()
        group = page['groups'][0]
        band = {'shift_id': self.shift, 'from': '16:30', 'to': '17:00', 'count': '16:30'}
        bad = [dict(groups=[]), dict(groups=[group] * 31), dict(groups=[group, group]),
               dict(date_from='2026-02-29'), dict(date_from=''), dict(capture_after_hours=5),
               dict(shift_choice='auto', match_templates=[]), dict(holiday_base_when_worked='no'),
               dict(match_minutes=361), dict(tie_minutes=0), dict(allowance_days=32),
               dict(overtime_breaks=[dict(start='18:00', minutes=30, paid=True)]),
               dict(overtime_breaks=[dict(start='18:00', minutes=30, shift_id=self.shift)]),
               dict(overtime_breaks=[dict(start='18:00', minutes=30)] * 9),
               dict(overtime_breaks=[dict(start='24:00', minutes=5)]),
               dict(overtime_breaks=[dict(start='18:00', minutes=361)])]
        for change in [dict(basis='weekly', threshold=0), dict(threshold=169), dict(allow_late=1),
                       dict(method='blocks', block=0), dict(minimum=1441), dict(required_normal=25),
                       dict(grace=61), dict(method='bands', basis='daily', bands=[band]),
                       dict(method='bands', bands=[band, band]), dict(method='bands', bands=[]),
                       dict(method='bands', bands=[dict(band, count='16:45')])]:
            bad.append(dict(groups=[dict(group, **change)]))
        for change in bad:
            with self.subTest(change=change):
                with self.assertRaises(UserError) as failure:
                    pack.clean(dict(rules=dict(page, **change)))
                self.assertNotIn('_', str(failure.exception))
        allowance = dict(rules=dict(page, allowance_late='day', allowance_absence='month', allowance_days=22))
        with self.assertRaisesRegex(UserError, 'allowance'):
            pack.apply(allowance, self.company)
        self.assertFalse(service.load_settings()['id'])
        with patch.object(type(pack), '_has_allowance', return_value=True):
            self.assertFalse(pack.choices(self.company)['allowance_later'])
            self.assertTrue(self.change(self.confirm(pack, allowance))['can_undo'])
            self.assertEqual(service.load_settings()['values']['allowance_days'], 22)

    def test_overtime_dated_assignment_prevents_group_removal(self):
        pack, service, page = self.overtime()
        person = self.env['hr.employee'].create(dict(name='Office worker', company_id=self.company.id))
        self.env['pb.work.arrangement'].with_company(self.company).create(dict(employee_id=person.id, kind='group',
            group_key='office', date_from=page['date_from'], reason='Office team'))
        with self.assertRaisesRegex(UserError, 'before removing'):
            pack.apply(dict(rules=page), self.company)
        page['groups'].append(dict(key='office', name='Office'))
        self.assertFalse(pack.confirmation(dict(rules=page), self.company))
        row = self.change(self.confirm(pack, dict(rules=page)))
        self.assertEqual(row['kind'], 'updated', row)
        self.assertFalse(row['can_undo'])
        self.assertIn('before removing', row['undo_blocked'])
        self.assertEqual(service.load_settings()['values']['groups'][1]['key'], 'office')

    def test_overtime_migration_preserves_all_nine_answers(self):
        owner = self.env.ref('pb_client_setup.q_wf_13')
        keys = ['wf_14', 'wf_15', 'wf_16', 'wf_17', 'at_01', 'at_02', 'at_03', 'at_04']
        questions = [self.env.ref('pb_client_setup.q_' + k) for k in keys]
        rows = {'rows': [{'0': 'Earlier answer', '1': '20'}]}
        history = self.env['pb.cs.answer'].create([dict(plan_id=self.plan.id, question_id=q.id, revision=1,
            state='answered', value=dict(choice='check' if q.bank_key == 'AT-02' else 'yes')
            if q.shape == 'choice' else rows) for q in questions + [owner]])
        old = history.mapped('value')
        path = Path(__file__).parents[1] / 'migrations/19.0.14.1.0/post-migrate.py'
        spec = spec_from_file_location('overtime_migration', path)
        migration = module_from_spec(spec)
        spec.loader.exec_module(migration)
        for run in range(2):
            migration.migrate(self.env.cr, '19.0.14.0.0')
            self.assertEqual(history.mapped('value'), old)
            self.assertEqual(history[-1].state, 'open')
            self.assertEqual(set(history[:-1].mapped('state')), {'answered'})
            self.assertEqual(history[:-1].question_id.retired_into, owner)
            self.assertIn('Earlier answer', owner._summary(rows))
            self.assertFalse(owner._pack().read_answer(rows))
            self.assertTrue(owner._pack().validate(rows))
            review = self.service.review_settings()
            self.assertFalse(review['rows'])
            notices = {r['id']: r['reason'] for r in review['later']}
            for q in questions:
                self.assertIn('Now asked under', notices[q.id])
                self.assertIsNone(adapter_for(self.service.env, q))
