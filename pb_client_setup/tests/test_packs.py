"""Guided answers use the real settings services, including on undo."""
from datetime import timedelta
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tools import SQL

from .common import start_pay_scheme
from ..models.packs import Shifts
from ..models.setting_adapters import adapter_for


def shift(name='Night', start='20:00', end='04:00', minutes=30):
    return dict(name=name, start=start, end=end, break_minutes=minutes)


def band(start=1, end=None, hours=.75, paid=True):
    return {'from': start, 'to': end, 'hours': hours, 'pay_late_minutes': paid}


def bands(*rows):
    return {'mode': 'bands', 'groups': {'all': list(rows)}}


def route(*keys, scope='all', **extra):
    return dict(scope=scope, steps=[dict(kind=k) for k in keys], **extra)


@tagged('post_install', '-at_install')
class TestQuestionPacks(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.env['ir.config_parameter'].sudo().set_param('pb_client_setup.released_answers_10', False)
        cls.company = cls.env['res.company'].create({'name': 'Sample Workshop'})
        cls.service = cls.env['pb.cs.plan'].with_company(cls.company).with_context(lang='en_US')
        cls.plan = cls.service._admin_plan()
        cls.plan.area_ids.write({'enabled': True})

    def pack(self, key):
        q = self.service.env.ref('pb_client_setup.q_' + key)
        pack = adapter_for(self.service.env, q)
        self.assertEqual(pack.name, q.adapter_key)
        if pack.model not in self.env:
            self.skipTest('The owning app is optional.')
        return pack

    def confirm(self, pack, payload):
        _, _, _, q, prior = self.service._answer_for(pack.question.id)
        return self.service._save_answer(q.id, prior.revision or 0, 'confirm', payload)

    def change(self, action, answer, value=None):
        review = self.service.review_settings()
        return self.service.change_review(review['token'], action, answer.id, value)['rows'][0]

    def round_trip(self, pack, payload, elsewhere, expected):
        company = self.company
        value = pack.clean(payload)
        before = pack.current(company, value)
        self.assertIsNotNone(before)
        self.assertEqual(pack.lines(before, company), expected)
        self.assertFalse(pack.equal(before, value))
        answer = self.confirm(pack, payload)
        row = self.service.review_settings()['rows'][0]
        self.assertEqual(row['kind'], 'draft', row)
        self.assertEqual(before, pack.current(company, value))
        row = self.change('apply', answer)
        self.assertTrue(row['can_undo'], row)
        self.assertTrue(pack.equal(pack.current(company, value), value))
        self.assertEqual(row['read_back'], pack.lines(value, company))
        self.assertEqual(self.change('undo', answer)['kind'], 'draft')
        self.assertEqual(pack.current(company, value), before)
        row = self.change('apply', answer)
        self.assertTrue(row['can_undo'], row)
        pack.apply(elsewhere, company)
        with self.assertRaisesRegex(UserError, 'This setting has been changed since'):
            self.change('undo', answer)
        self.confirm(pack, elsewhere)
        row = self.service.review_settings()['rows'][0]
        self.assertTrue(row['already'], row)
        self.assertFalse(row['can_undo'])
        requirement = self.plan._check_inputs(pack.question.area_id)[1][pack.key]
        self.assertEqual(requirement.reviewed, pack.clean(elsewhere))
        self.assertEqual(requirement.records, pack.target_ids(company, elsewhere))
        with self.assertRaises(UserError):
            self.change('undo', answer)

    def scheme(self, name):
        start_pay_scheme(self.plan, name)

    def prior_answer(self, pack, value):
        # A confirmed answer can outlive the draft pay scheme.
        return self.plan.env['pb.cs.answer'].create(dict(
            plan_id=self.plan.id, question_id=pack.question.id, state='answered',
            value=value, revision=1, answered_by=self.env.uid))

    def test_payday_rules_dates_and_single_draft(self):
        p = self.pack('py_02')
        from odoo.addons.pb_blueprint.models import payday
        with patch.object(payday, 'PAYDAY_RULES', payday.PAYDAY_RULES + ('another_rule',)):
            self.assertIn('another_rule', p.choices(self.company)['rule'])
        for bad in [dict(rule='next_5'), dict(rule='fixed'), dict(rule='fixed', day=True),
                    dict(rule='fixed', day=32), dict(rule='last_working', day=1)]:
            with self.assertRaises(UserError):
                p.clean(bad)
        title = self.env.ref(p.review_link(self.company, {})['action']).name
        self.assertEqual(p.blocked(self.company), 'There is no draft pay scheme. Open %s to fix it.' % title)
        self.scheme('Monthly')
        self.assertFalse(p.blocked(self.company))
        fixed = dict(rule='fixed', day=31)
        for value in [fixed, dict(rule='second_last_working'), dict(rule='last_working')]:
            p.apply(value, self.company)
            self.assertEqual(p.current(self.company), value)
        self.assertIn('previous working day', str(p.lines(fixed, self.company)))
        self.assertIn('Next three pay dates', p.example(fixed, self.company, {}))
        self.round_trip(p, fixed, dict(rule='second_last_working'), [('Pay scheme', 'Monthly'), ('Payday', 'Last working day')])
        self.assertNotIn('No rule was given', str(self.plan._check_page('payroll')['rows']))
        self.scheme('Weekly')
        self.assertIn(p.question, self.plan._question_scope(False))
        self.assertTrue(p.blocked(self.company))
        with self.assertRaises(UserError):
            p.apply(fixed, self.company)

    def test_unanswered_payday_stays_available_without_a_draft_after_activation(self):
        pack = self.pack('py_02')
        self.scheme('Monthly')
        from odoo.addons.pb_hr_payroll_formula.models.scheme_proposal import SCHEME_APPLY_KEY, SCHEME_APPLY_TOKEN
        # The live scheme gate asks for approval; the test stands in for an approved change.
        config = pack._schemes(self.company).config_id.with_context(**{SCHEME_APPLY_KEY: SCHEME_APPLY_TOKEN})
        for transition in (config.action_activate, config.action_archive):
            transition()
            self.assertFalse(pack._schemes(self.company))
            self.assertIn(pack.question, self.plan._question_scope(False))
            self.assertIn('no draft pay scheme', pack.blocked(self.company))

    def test_shifts_match_create_and_preserve(self):
        p = self.pack('wf_01')
        self.assertEqual(p.prefill(self.company)['rows'], [dict.fromkeys(p.columns, '')])
        self.assertFalse(p.choices(self.company)['rows'])
        ident = p.studio.save_shift(shift())['id']
        other = p.studio.save_shift(shift('Early', '06:00', '14:00'))['id']
        self.assertEqual(len(p.choices(self.company)['rows']), 2)
        previous = p.current(self.company)
        value = {'rows': [shift('  NIGHT ', '19:30'), shift('Dusk', '14:00', '22:00')]}
        self.assertIn('ends the next day', str(p.lines(p.clean(value), self.company)))
        self.assertIn('8 hours', p.example(value, self.company, {}))
        self.round_trip(p, value, {'rows': [shift('Night', '21:00')]}, [
            ('Night', '20:00 to 04:00 (ends the next day) · 30 minutes unpaid'),
            ('', 'Shifts you did not list stay as they are.')])
        records = self.env['hr.shift.template']
        self.assertEqual(records.browse(ident).start_hour, 21)
        self.assertTrue(records.browse(ident).is_overnight)
        self.assertEqual(records.browse(other).start_hour, 6)
        self.assertIn(previous['rows'][1], p.current(self.company)['rows'])
        for rows in [[shift(), shift(' night ')], [shift(minutes=481)], [shift(minutes=480)],
                     [shift(start='24:00')], [shift(' ')], [shift(end='20:00')]]:
            with self.assertRaises(UserError):
                p.clean({'rows': rows})

    def test_late_owner_groups_engine_and_none(self):
        p = self.pack('wf_07')
        half = bands(band(30, hours=.5))
        self.assertFalse(p.supported(half, 'From 30 minutes late, deduct time.'))
        self.assertTrue(p.supported(half, 'From 30 minutes late, deduct 30 minutes.'))
        from odoo.addons.pb_workforce_setup.models import rules
        with patch.object(rules, 'GROUPS', rules.GROUPS + ('extra',)):
            self.assertIn('extra', p.choices(self.company)['groups'])
        for bad in [bands(band(0)), bands(band(1, 10), band(10)), bands(band(1, 9), band(11)),
                    bands(band(hours=.3)), bands(band(hours=25)), bands(band(1, 9)),
                    dict(mode='bands', groups={'unknown': [band()]})]:
            with self.assertRaises(UserError):
                p.clean(bad)
        ident = p.studio.save_shift(shift('Early', '06:00', '14:00'))['id']
        p.studio.save_week(dict(name='Week', weeks=[[ident] * 5 + [False, False]]))
        none = dict(mode='none')
        p.apply(none, self.company)
        self.assertEqual(p.current(self.company), p.clean(none))
        value = bands(band(1, 15, 0), band(16, hours=1.25))
        self.assertIn('No extra time', p.example(value, self.company, {'minutes': 15}))
        self.assertIn('1.25 extra', p.example(value, self.company, {'minutes': 16}))
        self.round_trip(p, value, bands(band(5, hours=.5, paid=False)),
                        [('Late arrival', 'Nothing is taken off')])

    def kinds(self):
        return self.service.env['hr.leave.type'].create([
            dict(name=name, requires_allocation=False, leave_validation_type=validation,
                 company_id=self.company.id, pb_pay_treatment='paid', pb_pay_funding='employer')
            for name, validation in [('Annual leave', 'manager'), ('Study leave', 'hr')]])

    def test_leave_main_path_reuse_exceptions_and_long_leave(self):
        p = self.pack('ap_27')
        from odoo.addons.pb_leave_setup.models import leave_path
        with patch.object(leave_path, 'STEP_KINDS', [('manager', 'Supervisor')]):
            self.assertEqual(p.choices(self.company)['steps'], {'manager': 'Supervisor'})
        annual, study = self.kinds()
        self.company._lp_adopt()
        studio = self.service.env[p.model]
        scope = annual.ids
        main = lambda kind: studio._ls_main(kind, self.company).path_id
        other = main(study)
        mixed = route('manager', scope=[annual.id, study.id])
        self.assertIsNone(p.current(self.company, mixed))
        lines = p.unreadable(self.company, mixed)
        self.assertEqual({label for label, _ in lines if label}, {annual.name, study.name}, lines)
        for bad in [dict(scope='all'), route('person'), route('manager', 'manager'), route('hr', scope=[-1]),
                    route('manager', long_days=0), route('hr', scope=[])]:
            with self.assertRaises(UserError):
                p.clean(bad)
        self.assertEqual(p.clean(route())['steps'], [])
        division = self.env['pb.division'].create({'name': 'Example unit'})
        result = studio.save_path(False, dict(name='Unit check', division_id=division.id, steps=[dict(kind='head')]))
        self.assertTrue(result['ok'], result)
        studio.set_kind_path(annual.id, result['path']['id'], division.id)
        exception = studio._ls_uses(self.company).filtered(lambda u: u.leave_type_id == annual and u.unit_key)
        self.assertTrue(exception)
        self.assertTrue(p.blocked(self.company, route(scope=scope)))
        prior = exception.path_id
        studio.set_extras(dict(long_on=True, long_days=9))
        p.apply(route('manager', 'hr', scope=scope), self.company)
        self.assertEqual(main(annual).ready_key, 'both')
        self.assertEqual(self.company.pb_lp_long_days, 9)
        custom = route('manager', 'manager2', scope=scope, long_days=4)
        self.assertIn('for every kind of leave', str(p.lines(custom, self.company)))
        self.round_trip(p, custom, route('hr', scope=scope, long_days=7), [
            ('Applies to', 'Annual leave'), ('Step 1', 'Their manager'), ('Step 2', 'The HR team'),
            ('Long leave', 'HR also checks leave longer than 9 days for every kind of leave')])
        self.assertEqual(main(study), other)
        self.assertEqual(exception.exists().path_id, prior)
        paths = self.env['pb.leave.path'].search([('company_id', '=', self.company.id), ('unit_key', '=', False)])
        self.assertEqual(len(paths.filtered(lambda path: p._path_steps(path) == custom['steps'])), 1)

    def test_leave_draft_example_has_no_writes(self):
        p = self.pack('ap_27')
        annual, study = self.kinds()
        self.company._lp_adopt()
        employee = self.env['hr.employee'].create(dict(name='Sample person', company_id=self.company.id))
        value = route('payroll', scope=annual.ids, long_days=2)
        before = p.current(self.company, value)
        Path = self.env['pb.leave.path']
        domain = [('company_id', '=', self.company.id)]
        count = Path.search_count(domain)
        result = p.example(value, self.company, dict(employee_id=employee.id, kind_id=annual.id, days=3))
        self.assertIn('payroll', result.lower())
        self.assertIn('Over 2 days', result)
        self.assertEqual(Path.search_count(domain), count)
        self.assertEqual(before, p.current(self.company, value))
        self.assertFalse(p.warnings(value, self.company))
        self.assertIn('department head', str(p.warnings(route('head'), self.company)))
        with self.assertRaises(UserError):
            p.example(value, self.company, dict(employee_id=employee.id, kind_id=study.id))
        answer = self.confirm(p, value)
        review = self.service.review_settings(check_id=answer.id)
        row = next(row for row in review['rows'] if row['id'] == answer.id)
        fields = {field['key']: field for field in row['example_fields']}
        self.assertEqual(fields['kind_id']['choices'], {annual.id: annual.name})
        people = self.service.review_example(review['token'], answer.id, {'search': employee.name})
        self.assertIn(employee.id, [person['id'] for person in people['employees']])
        inputs = dict(employee_id=employee.id, kind_id=annual.id, days=3)
        self.assertEqual(self.service.review_example(review['token'], answer.id, inputs)['text'], result)
        with self.assertRaises(UserError):
            self.service.review_example(review['token'], answer.id, dict(inputs, kind_id=study.id))
        self.assertEqual(Path.search_count(domain), count)
        self.assertEqual(before, p.current(self.company, value))

    def adoption_draft(self):
        pack = self.pack('ap_27')
        self.company._lp_unadopt()
        if not self.company._lp_legacy_workflow():
            self.env['hr.leave']._approval_seed_default(self.company)
        annual, study = self.kinds()
        value = route('payroll', scope=annual.ids, long_days=3)
        return pack, annual, study, self.confirm(pack, value)

    def test_adoption_preview_tick_batch_example_and_undo(self):
        pack, annual, study, answer = self.adoption_draft()
        studio = self.service.env[pack.model]
        studio.set_extras(dict(long_on=False, long_days=17))
        route_before = self.company._lp_legacy_workflow().published_version_id
        before = pack._main_ids(self.company, dict(scope=[annual.id, study.id]))
        employee = self.env['hr.employee'].create(dict(name='Example colleague', company_id=self.company.id))
        preview = studio.adoption_preview()
        stamp = pack._path_stamp(self.company)
        review = self.service.review_settings(check_id=answer.id)
        row = review['rows'][0]
        self.assertFalse(row['blocked'], row)
        self.assertIn(('Approval paths', 'Turned on'), row['after_lines'])
        warning, = row['confirmations']
        self.assertEqual(warning['message'].splitlines(), [
            'This also turns on Use approval paths for this company.', *preview['changes'], *preview['warnings']])
        example = self.service.review_example(review['token'], answer.id, dict(
            kind_id=annual.id, employee_id=employee.id, days=4))
        self.assertIn('payroll', example['text'].lower())
        batch = self.service.change_review(review['token'], 'update', value=[answer.id])
        self.assertEqual(batch['batch_skipped'][0]['reason'], warning['message'])
        refused = self.change('apply', answer)
        self.assertEqual(refused['kind'], 'draft', refused)
        self.assertIn('Tick the box', refused['issue'])
        self.assertFalse(self.company.pb_lp_adopted)
        self.assertEqual(pack._path_stamp(self.company), stamp)
        saved = self.change('apply', answer, {'confirm': [warning['code']]})
        self.assertTrue(saved['can_undo'], saved)
        self.assertTrue(self.company.pb_lp_adopted)
        self.assertEqual(pack.current(self.company, answer.value), answer.value)
        self.assertEqual(studio._ls_main(study, self.company).path_id.ready_key, 'hr')
        created = studio._ls_main(annual, self.company).path_id
        self.assertFalse(created.ready_key)
        self.assertEqual(self.change('undo', answer)['kind'], 'draft')
        self.assertFalse(created.exists())
        self.assertFalse(self.company.pb_lp_adopted)
        self.assertEqual(self.company._lp_legacy_workflow().published_version_id, route_before)
        self.assertEqual(pack._main_ids(self.company, dict(scope=[annual.id, study.id])), before)
        self.assertEqual(pack._long_rule(self.company), dict(long_on=False, long_days=17))

    def _check_legacy_adoption_round_trip(self, pack, annual, answer, state):
        studio = self.service.env[pack.model]
        studio.set_extras(dict(long_on=False, long_days=17))
        legacy = studio._ls_legacy(self.company)
        self.assertEqual(legacy['state'], state)
        self.assertIsNone(pack.current(self.company, answer.value))
        bindings = pack._legacy_bindings(self.company)
        mains = pack._main_ids(self.company, answer.value)
        approvals = pack._kind_approvals(self.company, answer.value)
        extras = pack._long_rule(self.company)
        result = self.service.review_settings(check_id=answer.id)
        for _ in range(2):
            # Use the token and row returned by each change, without a reload.
            row, = result['rows']
            self.assertEqual(row['kind'], 'draft', row)
            self.assertTrue(row['undo_available'], row)
            self.assertEqual(row['before_lines'], [('Approval paths', '\n'.join(legacy['lines']))])
            self.assertEqual([item['code'] for item in row['confirmations']], ['adopt_paths'])
            result = self.service.change_review(result['token'], 'apply', answer.id, {'confirm': ['adopt_paths']})
            saved, = result['rows']
            self.assertTrue(saved['can_undo'], saved)
            self.assertTrue(self.company.pb_lp_adopted)
            created = studio._ls_main(annual, self.company).path_id
            self.assertFalse(created.ready_key)
            result = self.service.change_review(result['token'], 'undo', answer.id)
            self.assertFalse(self.company.pb_lp_adopted)
            self.assertFalse(created.exists())
            self.assertEqual(studio._ls_legacy(self.company), legacy)
            self.assertEqual(pack._legacy_bindings(self.company), bindings)
            self.assertEqual(pack._main_ids(self.company, answer.value), mains)
            self.assertEqual(pack._kind_approvals(self.company, answer.value), approvals)
            self.assertEqual(pack._long_rule(self.company), extras)

    def test_adoption_undo_and_resave_without_a_company_route(self):
        pack, annual, study, answer = self.adoption_draft()
        pack._route().action_archive()
        self.assertFalse(self.company._lp_engine_managed())
        self._check_legacy_adoption_round_trip(pack, annual, answer, 'none')

    def test_adoption_undo_and_resave_with_a_custom_conditional_route(self):
        from copy import deepcopy
        pack, annual, study, answer = self.adoption_draft()
        draft = self.company._lp_legacy_workflow().action_new_draft()
        definition = deepcopy(draft.definition)
        definition['steps'][0]['condition'] = dict(fact='validation_type', op='in', value=['manager'])
        draft.write({'definition': definition})
        engine = self.service.env['biz.approval.engine']
        checks = engine.validate_for_publish(draft.id)
        self.assertFalse(checks['errors'], checks)
        engine.publish(draft.id, draft.draft_revision, confirmations=[w['code'] for w in checks['warnings']])
        self._check_legacy_adoption_round_trip(pack, annual, answer, 'custom')

    def test_adoption_undo_waits_for_leave_sent_since_the_save(self):
        from unittest.mock import patch
        pack, annual, study, answer = self.adoption_draft()
        saved = self.change('apply', answer, {'confirm': ['adopt_paths']})
        self.assertTrue(saved['can_undo'], saved)
        Leave = type(self.env['hr.leave'])
        real = Leave.search_count

        def waiting(records, domain, limit=None):
            if any(leaf[0] == 'create_date' for leaf in domain if isinstance(leaf, (list, tuple))):
                self.assertIn(('employee_id.company_id', '=', self.company.id), domain)
                return 1
            return real(records, domain, limit=limit)
        with patch.object(Leave, 'search_count', waiting):
            with self.assertRaisesRegex(UserError, 'still waiting'):
                self.change('undo', answer)
        self.assertTrue(self.company.pb_lp_adopted)
        self.change('undo', answer)
        self.assertFalse(self.company.pb_lp_adopted)

    def test_adoption_undo_refuses_to_archive_an_edited_seeded_binding(self):
        pack, annual, study, answer = self.adoption_draft()
        pack._route().action_archive()
        saved = self.change('apply', answer, {'confirm': ['adopt_paths']})
        self.assertTrue(saved['can_undo'], saved)
        seeded = pack._route()
        seeded.note = 'Updated separately'
        with self.assertRaisesRegex(UserError, 'Leave approvals have changed'):
            self.change('undo', answer)
        self.assertTrue(seeded.active)
        self.assertTrue(self.company.pb_lp_adopted)

    def test_adoption_undo_restores_shared_approval_and_different_dormant_main(self):
        pack, annual, study, answer = self.adoption_draft()
        other = self.env['res.company'].create({'name': 'Shared leave workshop'})
        self.enterContext(patch.object(type(pack), '_peer_companies', return_value=other))
        study.company_id = False
        other._lp_adopt()
        studio = self.service.env[pack.model]
        peer = studio.with_company(other)
        manager = self.env['pb.leave.path'].sudo().search([
            ('company_id', '=', other.id), ('ready_key', '=', 'manager')])
        peer.set_kind_path(study.id, manager.id)
        self.assertEqual(study.leave_validation_type, 'manager')
        before = studio._ls_main(study, self.company).path_id
        self.assertEqual(before.ready_key, 'hr')
        original_route = pack._route_version(self.company)
        answer = self.confirm(pack, route('manager', 'hr', scope=study.ids))
        saved = self.change('apply', answer, {'confirm': ['adopt_paths']})
        self.assertTrue(saved['can_undo'], saved)
        self.assertEqual(study.leave_validation_type, 'both')
        # If the second assignment mirrors again, read-back must roll the
        # entire undo back, including the switch to the company route.
        from odoo.addons.pb_leave_setup.models import leave_path
        quiet = leave_path._quiet
        with patch.object(leave_path, '_quiet', side_effect=lambda rows: (
                rows if rows._name == pack.model else quiet(rows))):
            with self.assertRaisesRegex(UserError, 'could not be restored'):
                self.change('undo', answer)
        self.assertTrue(self.company.pb_lp_adopted)
        self.assertEqual(study.leave_validation_type, 'both')
        self.assertEqual(studio._ls_main(study, self.company).path_id.ready_key, 'both')
        # A subsequent change in the other company must not be overwritten.
        with self.env.cr.savepoint() as point:
            hr = self.env['pb.leave.path'].sudo().search([
                ('company_id', '=', other.id), ('ready_key', '=', 'hr')])
            peer.set_kind_path(study.id, hr.id)
            with self.assertRaisesRegex(UserError, 'Leave approvals have changed'):
                self.change('undo', answer)
            self.assertEqual(study.leave_validation_type, 'hr')
            point.rollback()
        self.assertEqual(self.change('undo', answer)['kind'], 'draft')
        self.assertFalse(self.company.pb_lp_adopted)
        self.assertEqual(pack._route_version(self.company), original_route)
        self.assertEqual(study.leave_validation_type, 'manager')
        self.assertEqual(studio._ls_main(study, self.company).path_id, before)
        self.assertEqual(peer._ls_main(study, other).path_id, manager)

    def test_undo_preserves_reused_and_still_assigned_paths(self):
        pack = self.pack('ap_27')
        annual, study = self.kinds()
        self.company._lp_adopt()
        studio = self.service.env[pack.model]
        value = route('payroll', scope=annual.ids)
        answer = self.confirm(pack, value)
        self.assertTrue(self.change('apply', answer)['can_undo'])
        unused = studio._ls_main(annual, self.company).path_id
        self.change('undo', answer)
        self.assertFalse(unused.exists())
        self.assertTrue(self.change('apply', answer)['can_undo'])
        created = studio._ls_main(annual, self.company).path_id
        studio.set_kind_path(study.id, created.id)
        self.change('undo', answer)
        self.assertEqual(studio._ls_main(study, self.company).path_id, created)
        pack.apply(route('hr', scope=study.ids), self.company)
        self.assertTrue(self.change('apply', answer)['can_undo'])
        self.assertEqual(studio._ls_main(annual, self.company).path_id, created)
        self.change('undo', answer)
        self.assertTrue(created.exists())
        self.assertFalse(created.use_ids)

    def test_adoption_permission_and_failed_path_save_roll_back(self):
        pack, annual, study, answer = self.adoption_draft()
        studio = self.service.env[pack.model]
        with patch.object(type(studio), '_ls_can_adopt', return_value=False):
            row = self.service.review_settings()['rows'][0]
            self.assertEqual(row['blocked'], 'Only a Time off administrator can switch this on.')
            self.assertFalse(row.get('confirmations'))
            with self.assertRaisesRegex(UserError, 'Only a Time off administrator'):
                self.change('apply', answer, {'confirm': ['adopt_paths']})
        # Even a missing main must only be seeded inside the actual save.
        studio._ls_main(annual, self.company).unlink()
        stamp = pack._path_stamp(self.company)
        with patch.object(type(studio), 'set_kind_path', side_effect=UserError('Path save failed.')):
            row = self.change('apply', answer, {'confirm': ['adopt_paths']})
        self.assertIn('Path save failed', row['issue'], row)
        self.assertFalse(self.company.pb_lp_adopted)
        self.assertEqual(pack._path_stamp(self.company), stamp)
        self.assertFalse(studio._ls_main(annual, self.company))

    def test_adoption_undo_refused_after_unrelated_path_or_assignment_change(self):
        pack, annual, study, answer = self.adoption_draft()
        saved = self.change('apply', answer, {'confirm': ['adopt_paths']})
        self.assertTrue(saved['can_undo'], saved)
        studio = self.service.env[pack.model]
        for change in ('path', 'assignment'):
            with self.env.cr.savepoint() as point:
                if change == 'path':
                    result = studio.save_path(False, dict(name='Another check', steps=[dict(kind='head')]))
                    self.assertTrue(result['ok'], result)
                else:
                    pack.apply(route('manager', scope=study.ids), self.company)
                row = self.service.review_settings()['rows'][0]
                self.assertFalse(row['can_undo'])
                self.assertIn(self.env.ref(pack.action).name, row['undo_blocked'])
                with self.assertRaisesRegex(UserError, 'Leave approvals have changed'):
                    self.change('undo', answer)
                self.assertTrue(self.company.pb_lp_adopted)
                point.rollback()

    def test_adoption_checks_shared_kinds_and_exceptions_before_tick(self):
        pack, annual, study, answer = self.adoption_draft()
        other = self.env['res.company'].create({'name': 'Neighbour workshop'})
        self.enterContext(patch.object(type(pack), '_peer_companies', return_value=other))
        annual.company_id = False
        other._lp_adopt()
        studio = self.service.env[pack.model]
        peer = studio._ls_main(annual, other)
        prior = peer.path_id
        self.confirm(pack, route(scope=annual.ids))
        row = self.service.review_settings()['rows'][0]
        self.assertIn('another company', row['blocked'])
        self.assertFalse(row.get('confirmations'))
        division = self.env['pb.division'].create({'name': 'Example division'})
        path = studio.save_path(False, dict(name='Division check', division_id=division.id, steps=[dict(kind='head')]))
        self.assertTrue(path['ok'], path)
        studio.set_kind_path(study.id, path['path']['id'], division.id)
        self.confirm(pack, route(scope=study.ids))
        row = self.service.review_settings()['rows'][0]
        self.assertIn('exceptions', row['blocked'])
        self.assertFalse(row.get('confirmations'))
        self.confirm(pack, route('hr', scope=annual.ids))
        saved = self.change('apply', answer, {'confirm': ['adopt_paths']})
        self.assertEqual(saved['kind'], 'updated', saved)
        self.assertEqual(peer.path_id, prior)
        self.assertTrue(other.pb_lp_adopted)

    def test_leave_company_route_never_adopts(self):
        p = self.pack('ap_27')
        self.company._lp_unadopt()
        if not self.company._lp_legacy_workflow():
            self.env['hr.leave']._approval_seed_default(self.company)
        original = self.company._lp_legacy_workflow().published_version_id
        # The seeded conditional workflow cannot fit one answer. Establish a
        # readable prior value through the same administrator flow.
        answer = self.confirm(p, route('manager'))
        review = self.service.review_settings()
        batch = self.service.change_review(review['token'], 'update', value=[answer.id])
        self.assertEqual(batch['rows'][0]['kind'], 'draft')
        self.assertEqual(batch['batch_skipped'], [{'name': review['rows'][0]['name'],
            'reason': '\n'.join(w['message'] for w in review['rows'][0]['confirmations'])}])
        self.assertEqual(original, self.company._lp_legacy_workflow().published_version_id)
        refused = self.change('apply', answer)
        self.assertEqual(refused['kind'], 'draft', refused.get('issue') or refused)
        self.assertIn('Only one person', refused['issue'], refused.get('issue') or refused)
        codes = [w['code'] for w in refused['confirmations']]
        self.assertIn('single_person', codes)
        self.assertEqual(original, self.company._lp_legacy_workflow().published_version_id)
        self.assertFalse(self.company._lp_legacy_workflow().draft_version_id)
        saved = self.change('apply', answer, {'confirm': codes})
        self.assertEqual(saved['kind'], 'updated', saved.get('issue') or saved.get('blocked') or saved)
        self.assertEqual(p.current(self.company), route('manager'))
        version = self.company._lp_legacy_workflow().published_version_id
        self.assertEqual({item['code'] for item in version.confirmations}, set(codes))
        self.confirm(p, route('manager', 'manager2'))
        review = self.service.review_settings()['rows'][0]
        saved = self.change('apply', answer, {'confirm': [w['code'] for w in review['confirmations']]})
        self.assertEqual(saved['kind'], 'updated', saved.get('issue') or saved.get('blocked') or saved)
        self.assertTrue(saved['can_undo'], saved)
        self.assertEqual(p.current(self.company), route('manager', 'manager2'))
        codes = [w['code'] for w in saved['confirmations']]
        self.assertIn('single_person', codes)
        undone = self.change('undo', answer, {'confirm': codes})
        self.assertEqual(undone['kind'], 'draft', undone.get('issue') or undone)
        self.assertEqual(p.current(self.company), route('manager'))
        self.assertFalse(self.company.pb_lp_adopted)

    def test_steps_and_edit(self):
        pay = self.pack('py_02')
        self.assertEqual(pay.next_step({})['id'], 'rule')
        self.assertEqual(pay.next_step({'rule': 'fixed'})['id'], 'day')
        self.assertEqual(pay.edit(dict(rule='fixed', day=5), dict(rule='last_working')), dict(rule='last_working'))
        shifts = self.pack('wf_01')
        self.assertEqual(shifts.next_step({'rows': [{'name': 'Night'}]})['id'], 'rows')
        late = self.pack('wf_07')
        self.assertEqual(late.next_step({})['id'], 'mode')
        self.assertEqual(late.next_step({'mode': 'bands'})['id'], 'groups')
        self.assertEqual(late.edit(bands(band()), dict(mode='none')), dict(mode='none'))
        changed = late.edit(bands(band()), {'groups': {'worker': [band(hours=1)]}})
        self.assertEqual(changed['groups']['manager'], [band()])
        self.assertEqual(changed['groups']['worker'], [band(hours=1)])
        leave = self.pack('ap_27')
        partial = leave.edit({'long_days': 5}, {'steps': 'two'})
        self.assertEqual(leave.next_step(partial)['control'], 'ordered')
        partial = leave.edit(partial, {'steps': 'both'})
        self.assertEqual(leave.next_step(partial)['id'], 'scope')
        self.assertEqual(partial['long_days'], 5)
        self.assertIsNone(leave.next_step(leave.edit(partial, {'scope': 'all'})))

    def test_confirmation_permissions_stale_token_and_rollback(self):
        p = self.pack('wf_01')
        payload = {'rows': [shift()]}
        answer = self.service._save_answer(p.question.id, 0, 'save', payload)
        self.assertFalse(self.service.review_settings()['rows'])
        first = {'rows': [shift(minutes=45)]}
        self.confirm(p, first)
        stale = self.service.review_settings()['token']
        revision = answer.revision
        self.confirm(p, first)
        self.assertEqual(answer.revision, revision)
        self.assertEqual(self.service.review_settings()['token'], stale)
        self.confirm(p, payload)
        self.assertGreater(answer.revision, revision)
        with self.assertRaisesRegex(UserError, 'These answers have changed'):
            self.service.change_review(stale, 'apply', answer.id)
        original = Shifts.current

        def wrong_after_save(pack, company, payload=None):
            result = original(pack, company, payload)
            return {'rows': []} if result['rows'] else result

        with patch.object(Shifts, 'current', wrong_after_save):
            result = self.change('apply', answer)
            self.assertIn('Nothing was saved', result['issue'])
        self.assertFalse(p.current(self.company)['rows'])
        admin = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Sample administrator', 'login': 'packs-admin@example.invalid',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set([self.env.ref('base.group_system').id,
                                       self.env.ref('hr_attendance.group_hr_attendance_manager').id])]})
        self.service = self.service.with_user(admin).with_context(allowed_company_ids=self.company.ids)
        self.assertFalse(self.service.env.su)
        self.assertTrue(self.change('apply', answer)['can_undo'])
        self.assertEqual(p.current(self.company), payload)
        self.assertEqual(self.change('undo', answer)['kind'], 'draft')
        self.assertEqual(p.current(self.company), {'rows': []})
        self.assertTrue(self.change('apply', answer)['can_undo'])
        for group in ('base.group_user', 'pb_client_setup.group_cs_client'):
            user = self.env['res.users'].with_context(no_reset_password=True).create({
                'name': 'Example user', 'login': group + '@example.invalid', 'company_id': self.company.id,
                'company_ids': [Command.set(self.company.ids)], 'group_ids': [Command.set(self.env.ref(group).ids)]})
            if not user.share:
                self.plan.write({'mode': 'analyst', 'analyst_id': user.id})
                self.assertTrue(self.service.with_user(user).review_settings()['rows'])
            for action in ('apply', 'undo'):
                with self.assertRaises(AccessError):
                    self.service.with_user(user).change_review(self.service.review_settings()['token'], action, answer.id)
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'yes')
        for action in ('apply', 'undo'):
            with self.assertRaises(UserError):
                self.change(action, answer)

    def test_sheet_clean_and_selected_batch(self):
        p = self.pack('wf_01')
        with self.assertRaises(UserError):
            self.plan._sheet_value(p.question, 'Day | 09:00 | 09:00 | 0')
        payload = self.plan._sheet_value(p.question, 'Day | 09:00 | 17:00 | 30')
        self.assertEqual(payload['rows'][0]['break_minutes'], 30)
        answer = self.confirm(p, payload)
        pay = self.pack('py_02')
        blocked = self.prior_answer(pay, dict(rule='last_working'))
        response = self.service.change_review(self.service.review_settings()['token'], 'update',
                                              value=[blocked.id, answer.id])
        rows = response['rows']
        self.assertEqual(response['batch_skipped'], [{'name': next(r['name'] for r in rows if r['id'] == blocked.id),
            'reason': next(r['blocked'] for r in rows if r['id'] == blocked.id)}])
        self.assertEqual(next(r for r in rows if r['id'] == answer.id)['kind'], 'updated')
        self.assertTrue(next(r for r in rows if r['id'] == blocked.id)['blocked'])

    def test_system_administrator_saves_and_undoes_leave(self):
        p = self.pack('ap_27')
        annual = self.kinds()[:1]
        self.company._lp_adopt()
        value = route('hr', scope=annual.ids)
        before = p.current(self.company, value)
        answer = self.confirm(p, value)
        admin = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Review administrator', 'login': 'review-admin@example.invalid',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_system').ids)]})
        self.service = self.service.with_user(admin).with_context(allowed_company_ids=self.company.ids)
        self.assertFalse(self.service.env.su)
        self.assertTrue(self.change('apply', answer)['can_undo'])
        self.assertEqual(p.current(self.company, value), value)
        self.assertEqual(self.change('undo', answer)['kind'], 'draft')
        self.assertEqual(p.current(self.company, value), before)

    def test_mixed_leave_paths_have_no_undo(self):
        p = self.pack('ap_27')
        annual, study = self.kinds()
        self.company._lp_adopt()
        answer = self.confirm(p, route('payroll', scope=[annual.id, study.id]))
        row = self.service.review_settings()['rows'][0]
        self.assertFalse(row['undo_available'])
        self.assertTrue({annual.name, study.name} <= {label for label, _ in row['before_lines']})
        saved = self.change('apply', answer)
        self.assertFalse(saved['can_undo'])
        self.assertEqual([tuple(line) for line in saved['before_lines']], row['before_lines'])
        with self.assertRaisesRegex(UserError, 'This setting has been changed since'):
            self.change('undo', answer)

    def migrate(self):
        from pathlib import Path
        import runpy
        script = Path(__file__).parents[1] / 'migrations' / '19.0.17.17.0' / 'end-migrate.py'
        runpy.run_path(str(script))['migrate'](self.env.cr, '19.0.10.0.0')

    def _released_record(self, key, value):
        question = self.env.ref('pb_client_setup.q_' + key)
        return self.plan.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=question.id,
            value=value, state='answered', revision=1))

    def _released_line(self, answer):
        q = answer.question_id
        return self.plan.env['pb.cs.line'].create(dict(plan_id=self.plan.id, target_id=q.id, area_id=q.area_id.id,
            source='files', author_id=self.env.uid, statement='Earlier rule', kind='manual',
            proposal=answer.value, quote='File text', evidence=[dict(key='s1', quote='File text', revision=1)]))

    def test_every_pack_checks_released_cells_with_installed_validators(self):
        import json
        from ..models.packs import _PACKS
        from ..released import labels
        from .released_cases import BASES, MARKER, NEW_FORM_ONLY, extra_cells, pair
        from ..models.released_upgrade import _answer

        columns = labels()['en_US']['columns']
        for key, cls in _PACKS.items():
            question = self.service.env['pb.cs.question'].search([('adapter_key', '=', key)], limit=1)
            self.assertTrue(question, key)
            pack = cls(self.service.env, question)
            base, extra = pair(key)
            with self.subTest(pack=key):
                if (key in BASES or key in ('pay_change_alert', 'late')) and pack.model in pack.env:
                    self.assertTrue(pack.from_answer(base))
                with self.assertRaises(UserError):
                    pack.from_answer(extra)
                if key in NEW_FORM_ONLY or key == 'approval_cover':
                    # The original row is never convertible. A second refusal
                    # alone cannot prove that conversion saved all its cells.
                    original = json.loads(json.dumps(extra))
                    answer = self.plan.env['pb.cs.answer'].create(dict(plan_id=self.plan.id,
                        question_id=question.id, value=extra, state='answered', revision=1))
                    _answer(answer, None, False)
                    self.assertTrue(answer.released_current, key)
                    self.assertEqual((answer.value, answer.released_value), (original, original))
            for raw in extra_cells(key, columns.get(question.bank_key)):
                with self.subTest(pack=key, raw=raw):
                    try:
                        result = pack.from_answer(raw)
                    except UserError:
                        continue
                    self.assertIn(MARKER, json.dumps(result))

    def test_released_three_answers_and_three_suggestions(self):
        self.pack('wf_01')
        raw = {'rows': [{'name': 'Day', 'start': '08:00', 'end': '17:00', 'break': '60'}]}
        shift_answer = self._released_record('wf_01', raw)
        note = self._released_record('in_16', dict(words='Only after checking.'))
        choice = self._released_record('in_07', dict(choice='no', words='Only for managers.'))
        shift_answer.write(dict(clarification='Please keep this break.', clarification_revision=1))
        answers = shift_answer | note | choice
        lines = self.plan.env['pb.cs.line'].browse([self._released_line(a).id for a in answers])
        for answer, line in zip(answers, lines):
            line.evidence = [dict(key='w%s' % answer.id, quote='File text', revision=answer.revision)]
        original = (note.value, choice.value)
        events = self.plan.env['pb.cs.document.event']
        number = self.plan._document_numbers()[shift_answer.id]
        for action in ('comment', 'send'):
            events.create(dict(plan_id=self.plan.id, number=number, revision=1, user_id=self.env.uid,
                               action=action, text='Check the break.'))
        self.assertFalse(self.plan._is_live())
        token = self.service._document(self.plan, self.plan.env['pb.cs.contact'])['token']
        self.migrate()
        self.assertEqual(answers.mapped('revision'), [1, 1, 1])
        self.assertFalse(lines - self.plan._written(False))
        document = self.service._document(self.plan, self.plan.env['pb.cs.contact'])
        self.assertEqual({r['entry'] for r in document['lines'] if r['entry']}, set(lines.ids))
        row = next(r for r in document['lines'] if r['number'] == number)
        self.assertEqual(document['token'], token)
        self.assertTrue(row['sent'])
        self.assertIn('Check the break.', str(row['comments']))
        self.assertEqual(shift_answer.released_value, raw)
        self.assertEqual(shift_answer.value, dict(rows=[shift('Day', '08:00', '17:00', 60)]))
        self.assertEqual((note.value, choice.value), original)
        self.assertTrue(all(a.state == 'answered' for a in answers))
        for answer, words in [(shift_answer, ['Day', '08:00', '17:00', '60']),
                              (note, ['Only after checking.']), (choice, ['No', 'Only for managers.'])]:
            for word in words:
                self.assertIn(word, answer._answer_text())
        review = self.service.review_settings()
        self.assertIn('Only for managers.', next(r for r in review['rows'] if r['id'] == choice.id)['text'])
        self.assertFalse(lines.filtered('dropped'))
        self.assertEqual(lines.mapped('proposal'), answers.mapped('value'))
        before = lines.read(['revision', 'proposal', 'evidence'])
        self.migrate()
        self.assertEqual(lines.read(['revision', 'proposal', 'evidence']), before)

        self.service._change_pack_answer(shift_answer.question_id.id, 1, 'pack_confirm', {})
        self.assertEqual((shift_answer.revision, shift_answer.clarification), (1, 'Please keep this break.'))
        self.assertFalse(lines - self.plan._written(False))
        self.assertEqual(self.service._document(self.plan, self.plan.env['pb.cs.contact'])['token'], token)
        self.assertIn(shift_answer.id, [r['id'] for r in review['rows']])

    def test_faithful_answer_keeps_file_and_words_as_evidence(self):
        self.pack('wf_01')
        answer = self._released_record('wf_01', dict(rows=[dict(name='Day', start='08:00', end='17:00')]))
        original = self._released_line(answer)
        original.evidence = [dict(key='w%s' % answer.id, revision=1, quote='Day')]
        self.migrate()
        self.assertEqual(answer.state, 'answered')
        self.assertIn(original, self.plan._written(False))
        self.service._save_answer(answer.question_id.id, answer.revision, 'talk')
        self.assertNotIn(original, self.plan._written(False))

    def test_attachment_evidence_survives_actual_shift_conversion(self):
        self.pack('wf_01')
        old = dict(name='Day', start='08:00', end='17:00', **{'break': '45'})
        answer = self._released_record('wf_01', dict(rows=[old]))
        self.service._attach_answer_file(answer.question_id.id, answer.revision, 'hours.txt', b'Day')
        line = self._released_line(answer)
        key = 'f%s' % answer.file_ids.id
        revision = answer.revision
        line.evidence = [dict(key=key, revision=revision, quote='Day')]
        self.migrate()
        self.assertEqual(answer.value['rows'][0]['break_minutes'], 45)
        self.assertEqual(answer.revision, revision)
        self.assertIn(line, self.plan._written(False))
        document = self.service._document(self.plan, self.plan.env['pb.cs.contact'])
        item = next(r for r in document['lines'] if r['entry'] == line.id)
        self.assertIn('hours.txt', item['proof'][0]['name'])

    def test_current_suggestion_survives_a_sibling_evidence_change(self):
        q = self.env.ref('pb_client_setup.q_wf_21')
        from ..released import value_key
        answer = self._released_record('wf_21', dict(rows=[{'0': 'Front door'}]))
        line = self._released_line(answer)
        line.current_proposal_key = value_key(line.proposal)
        line.write(dict(revision=2, evidence=[dict(key='w%s' % answer.id, revision=2, quote='Front door')]))
        self.migrate()
        self.assertEqual(line.target_id, q)
        self.assertFalse(line.dropped or line.released_history)
        self.assertEqual(line.revision, 2)

    def test_notes_files_talk_and_restore_keep_old_headings_and_choice_words(self):
        table = self._released_record('pe_10', dict(rows=[{'0': 'Passport', '1': 'HR', '2': '2027-01', '3': '60 days'}]))
        choice = self._released_record('in_07', dict(choice='no', words='Except managers'))
        self.migrate()
        for answer, detail in [(table, '60 days'), (choice, 'Except managers')]:
            q = answer.question_id
            for action in ('talk', 'clarify', 'attach', 'skip', 'restore'):
                if action == 'attach':
                    self.service._attach_answer_file(q.id, answer.revision, 'note.txt', b'Check')
                else:
                    self.service._save_answer(q.id, answer.revision, action, dict(words='Please check.'))
                self.assertIn(detail, answer._answer_text())
                if answer.state in ('talk', 'answered'):
                    review = self.service.review_settings()
                    self.assertIn(detail, next(r['text'] for r in review['rows'] if r['id'] == answer.id))
                    document = self.service._document(self.plan, self.plan.env['pb.cs.contact'])
                    self.assertIn(detail, next(r['statement'] for r in document['lines'] if r['question'] == q.id))
        self.assertTrue(table.released_current)

    def test_accepted_shift_uses_the_correction_in_review_and_apply(self):
        pack = self.pack('wf_01')
        old = dict(name='Day', start='08:00', end='17:00', **{'break': '30'})
        answer = self._released_record('wf_01', dict(rows=[old]))
        correction = dict(rows=[dict(old, name='Day shift', **{'break': '45'})])
        decision = self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
            decision='accepted', reviewed=correction))
        self.env.flush_all()
        for table in ('pb_cs_answer', 'pb_cs_requirement'):
            self.env.cr.execute(SQL("UPDATE %s SET write_date = '2026-12-12 10:15:00', write_uid = %s WHERE id = %s",
                                    SQL.identifier(table), self.env.ref('base.user_admin').id,
                                    answer.id if table == 'pb_cs_answer' else decision.id))
        self.env.invalidate_all()
        audit = [(r.write_date, r.write_uid) for r in (answer, decision)]
        self.migrate()
        self.env.invalidate_all()
        self.assertEqual([(r.write_date, r.write_uid) for r in (answer, decision)], audit)
        review = self.service.review_settings()['rows'][0]
        self.assertTrue(review['can_send_back'])
        self.assertFalse(review['blocked'])
        self.assertEqual(review['value']['rows'][0]['break_minutes'], 45)
        self.assertEqual(answer.value['rows'][0]['break_minutes'], 30)
        saved = self.change('apply', answer)
        self.assertTrue(saved['can_undo'], saved)
        self.assertIn('Day shift', saved['current_text'])
        self.assertEqual(pack.current(self.company, review['value'])['rows'][0]['break_minutes'], 45)
        draft = self.change('undo', answer)
        self.assertEqual(decision.decision, 'accepted')
        self.assertEqual(draft['value'], review['value'])
        self.assertEqual(self.change('apply', answer)['value'], review['value'])

    def test_changed_match_reapplies_the_accepted_correction(self):
        pack = self.pack('wf_01')
        original = dict(rows=[shift(minutes=60)])
        expected = dict(rows=[shift(minutes=45)])
        answer = self._released_record('wf_01', original)
        decision = self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
            decision='accepted', reviewed=expected, accepted_correction=expected))
        pack.apply(expected, self.company)
        self.assertTrue(self.service.review_settings()['rows'][0]['already'])
        self.assertTrue(pack.recorded_match(decision))
        pack.apply(dict(rows=[shift(minutes=15)]), self.company)
        row = self.service.review_settings()['rows'][0]
        self.assertEqual((row['kind'], row['value']), ('draft', expected))
        self.change('apply', answer)
        self.assertEqual(pack.current(self.company, expected), expected)
        self.assertEqual(answer.value, original)
        self._add_request(answer)
        row = self.service.review_settings()['rows'][0]
        self.assertEqual((row['kind'], row['value']), ('draft', expected))

    def test_shift_correction_follows_import_and_reopened_answers(self):
        pack = self.pack('wf_01')
        value, correction = (dict(rows=[shift(minutes=n)]) for n in (60, 45))
        answer = self._released_record('wf_01', value)
        answer.sheet_revision = answer.revision
        decisions = self.plan.env['pb.cs.requirement']
        decisions.create(dict(answer_id=answer.id, revision=1, decision='accepted',
                              reviewed=correction, accepted_correction=correction))
        # Even a match against the original must not bypass the correction.
        pack.apply(value, self.company)

        def check():
            row = self.service.review_settings()['rows'][0]
            self.assertEqual((row['kind'], row['value']), ('draft', correction))
            self.assertTrue(row['corrected'] and row['correction'])

        def save(action):
            self.service._save_answer(pack.question.id, answer.revision, action)

        save('confirm')
        check()
        with self.assertRaisesRegex(UserError, 'Check the existing answer'):
            self.plan._accept_proposal(self._released_line(answer), False)
        check()
        for actions in [('skip', 'restore'), ('talk',)]:
            for action in actions:
                save(action)
            save('confirm')
            check()
        self.confirm(pack, dict(rows=[shift(minutes=20)]))
        row = self.service.review_settings()['rows'][0]
        self.assertEqual(row['value'], answer.value)
        self.assertFalse(row['corrected'])

    def test_raw_payday_correction_survives_words_and_ends_on_new_value(self):
        pack = self.pack('py_02')
        start_pay_scheme(self.plan)
        raw = dict(choice='last_working', words='Except on holidays')
        answer = self._released_record('py_02', raw)
        correction = dict(rule='fixed', day=15)
        self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
            decision='accepted', reviewed=correction))
        self.migrate()
        self.assertEqual(answer.value, raw)
        self._add_request(answer)
        row = self.service.review_settings()['rows'][0]
        self.assertEqual((row['kind'], row['value']), ('draft', correction))
        self.assertTrue(row['corrected'])
        self.confirm(pack, dict(rule='fixed', day=20))
        row = self.service.review_settings()['rows'][0]
        self.assertFalse(row['corrected'])
        self.assertEqual(row['value'], answer.value)

    def _add_request(self, answer):
        self.service._change_pack_answer(answer.question_id.id, answer.revision, 'pack_change', {})
        edit = self.plan._pack_pending_edit(answer)
        for action in ('pack_request', 'pack_confirm'):
            self.service._change_pack_answer(answer.question_id.id, answer.revision, action,
                dict(words='Check in March', edit_id=edit.id, edit_revision=edit.revision))

    def test_released_file_only_corrections(self):
        self.pack('wf_24')
        cases = [('wf_24', 'both'), ('ws_16', 'prepare')]
        for key, choice in cases:
            answer = self.service._attach_answer_file(self.env.ref('pb_client_setup.q_' + key).id,
                                                      0, 'instructions.txt', b'Please check this choice')
            answer.state = 'answered'
            reviewed = dict(choice=choice, words='')
            decision = self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=answer.revision,
                decision='accepted', reviewed=reviewed))
            for state in ('accepted', 'updated'):
                decision.write(dict(decision=state, reviewed=reviewed, accepted_correction=False,
                                    before=False, records=False, fingerprint=False))
                self.migrate()
                self.assertFalse(answer.value)
                self.assertEqual(decision.accepted_correction, reviewed)
                self.assertEqual(decision.released_reviewed, key == 'wf_24')
                row = next(r for r in self.service.review_settings()['rows'] if r['id'] == answer.id)
                self.assertTrue(row['corrected'])
                if key == 'wf_24':
                    # The old choice is preserved as history. It cannot be
                    # submitted directly to the two new switches.
                    self.assertTrue(row['earlier_answer'] and row['read_only'])
                    self.assertIn('Both', row['text'])
                    self.assertIn('instructions.txt', row['text'])
                doc = self.service._document(self.plan, self.plan.env['pb.cs.contact'])
                self.assertTrue(next(r['edited'] for r in doc['lines'] if r['question'] == answer.question_id.id))

    def test_file_suggestion_keeps_the_note_on_an_open_question(self):
        self.pack('wf_01')
        answer = self._released_record('wf_01', dict(rows=[shift()]))
        line = self._released_line(answer)
        answer.write(dict(state='open', value=False, clarification='Night staff only', clarification_revision=1,
            guided_input=dict(read_value=dict(rows=[shift(minutes=10)]), source_words='Check holidays',
                              steering='rows', words='Old reading', draft_words='Undated draft', step='rows')))
        self.assertFalse(line.from_question_id)
        self.plan._accept_proposal(line, False)
        self.assertEqual(line.accepted_id, answer)
        self.assertEqual(answer.revision, 2)
        self.assertEqual(answer._client_note(), 'Night staff only')
        view = self.plan._pack_client_view(answer.question_id, answer)
        self.assertEqual((view['value'], view['draft_words']), (line.proposal, 'Undated draft'))
        self.assertEqual(answer.guided_input, dict(source_words='Check holidays', draft_words='Undated draft', step='rows'))
        self.service._change_pack_answer(answer.question_id.id, answer.revision, 'pack_words', dict(words='', step='rows'))
        self.service._change_pack_answer(answer.question_id.id, answer.revision, 'pack_confirm', {})
        self.assertEqual(answer.value, line.proposal)

    def test_only_newer_draft_words_survive_a_suggestion(self):
        self.pack('wf_01')
        answer = self._released_record('wf_01', dict(rows=[shift()]))
        line = self._released_line(answer)
        answer.write(dict(state='open', value=False))
        self.service._change_pack_answer(answer.question_id.id, answer.revision, 'pack_words',
                                         dict(words='Newer words', step='rows'))
        self.assertTrue(answer.guided_input['draft_at'])
        for seconds in (1, 0, -1):
            stamp = (line.write_date + timedelta(seconds=seconds)).isoformat()
            answer.write(dict(state='open', value=False, guided_input=dict(
                draft_words='Check the break', step='rows', draft_at=stamp, source_words='Night staff')))
            self.plan._accept_proposal(line, False)
            self.assertEqual(answer.guided_input.get('draft_words'), 'Check the break' if seconds > 0 else None)
            self.assertEqual(answer.guided_input.get('step'), 'rows' if seconds > 0 else None)
            self.assertEqual(answer.guided_input['source_words'], 'Night staff')
        self.service._change_pack_answer(answer.question_id.id, answer.revision, 'pack_confirm', {})
        self.assertEqual(answer.value, line.proposal)

    def test_reading_updated_after_draft_supersedes_the_words(self):
        self.pack('wf_01')
        answer = self._released_record('wf_01', dict(rows=[shift()]))
        line = self._released_line(answer)
        line.write(dict(proposal=dict(rows=[shift(minutes=45)]), revision=line.revision + 1))
        line.flush_recordset()
        self.env.cr.execute("UPDATE pb_cs_line SET create_date = write_date - interval '2 days' WHERE id = %s",
                            (line.id,))
        line.invalidate_recordset(['create_date'])
        stamp = line.create_date + timedelta(days=1)
        self.assertLess(stamp, line.write_date)
        answer.write(dict(state='open', value=False, guided_input=dict(
            draft_words='Half written', step='rows', draft_at=stamp.isoformat())))
        self.plan._accept_proposal(line, False)
        self.assertEqual(answer.value, line.proposal)
        self.assertFalse((answer.guided_input or {}).get('draft_words'))

    def test_equal_file_suggestion_leaves_undo_and_open_edit_intact(self):
        pack = self.pack('wf_01')
        answer = self.confirm(pack, dict(rows=[shift()]))
        line = self._released_line(answer)
        self.assertTrue(self.change('apply', answer)['can_undo'])
        revision = answer.revision
        self.service._change_pack_answer(pack.question.id, revision, 'pack_change', {})
        edit = self.plan._pack_pending_edit(answer)
        self.assertTrue(edit)
        with self.assertRaisesRegex(UserError, 'Check the existing answer'):
            self.plan._accept_proposal(line, False)
        self.assertFalse(line.accepted_id)
        self.assertEqual(answer.revision, revision)
        self.assertTrue(self.plan._pack_confirmed(answer, pack))
        self.assertEqual(self.plan._pack_pending_edit(answer), edit)
        self.assertTrue(self.service.review_settings()['rows'][0]['can_undo'])

    def test_restricted_row_cannot_hide_a_later_unconfirmed_suggestion(self):
        first = self.pack('co_01')
        pack = self.pack('wf_01')
        self.assertLess(first.question.sequence, pack.question.sequence)
        self._released_record('co_01', dict(name='Test company', vat='', company_registry=''))
        value = dict(rows=[shift()])
        answer = self._released_record('wf_01', value)
        line = self._released_line(answer)
        line.write(dict(accepted_id=answer.id, accepted_revision=answer.revision))
        no_decision = self.plan.env['pb.cs.requirement']
        with patch.object(type(first), 'review_access', return_value='Restricted'):
            review = self.service.review_settings()
            earlier, row = review['rows']
            self.assertTrue(earlier['read_only'])
            self.assertTrue(row['needs_confirmation'])
            self.assertIn('confirm this answer', row['blocked'])
            self.assertEqual(row['source'], self.plan._document_types()[line.source])
            with self.assertRaisesRegex(UserError, 'confirm this answer'):
                self.service.change_review(review['token'], 'apply', answer.id)
            for save in (self.service._apply_pack, self.service._apply_answer):
                with self.assertRaisesRegex(UserError, 'confirm this answer'):
                    save(answer, no_decision, pack)
            batch = self.service.change_review(review['token'], 'update', value=[answer.id])
            self.assertEqual(batch['batch_summary'], dict(saved=0, not_saved=1))
        self.assertFalse(pack.equal(pack.current(self.company, value), value))
        pack.apply(value, self.company)
        answer.write(dict(clarification='Except in winter', clarification_revision=answer.revision))
        row = next(r for r in self.service.review_settings()['rows'] if r['id'] == answer.id)
        self.assertTrue(row['needs_confirmation'])
        self.assertFalse(row['already'])

    def test_released_choice_comment_stops_an_automatic_match(self):
        pack = self.pack('py_02')
        start_pay_scheme(self.plan)
        answer = self._released_record('py_02', dict(choice='last_working', words='Except on holidays'))
        self.migrate()
        with patch.object(type(pack), 'current', return_value=dict(rule='last_working')):
            row = self.service.review_settings()['rows'][0]
            self.assertEqual((row['kind'], row['words']), ('draft', 'Except on holidays'))
            self.assertIn('comment', row['issue'])
            self.assertFalse(row['already'])
            self.assertFalse(self.plan._pack_client_view(pack.question, answer)['saved'])
        self.assertFalse(self.plan.env['pb.cs.requirement'].search_count([('answer_id', '=', answer.id)]))

    def test_confirming_a_reading_needs_review_even_when_settings_match(self):
        pack = self.pack('wf_01')
        value = dict(rows=[shift()])
        pack.apply(value, self.company)
        answer = self._released_record('wf_01', value)
        words = 'Except during the holidays'
        answer.write(dict(state='open', guided_input=dict(source_words=words)))
        self.service._change_pack_answer(pack.question.id, 1, 'pack_confirm', {})
        row = self.service.review_settings()['rows'][0]
        self.assertEqual((row['kind'], row['words']), ('draft', words))
        self.assertFalse(row['already'])
        self.assertIn('comment', row['issue'])
        self.assertTrue(row['can_send_back'])
        self.assertFalse(self.plan.env['pb.cs.requirement'].search_count([('answer_id', '=', answer.id)]))

    def test_confirmation_keeps_a_note_and_evidence_in_open_and_talk(self):
        self.pack('wf_01')
        answer = self._released_record('wf_01', dict(rows=[shift()]))
        line = self._released_line(answer)
        line.evidence = [dict(key='w%s' % answer.id, revision=1, quote='Night')]
        for state in ('open', 'talk'):
            revision = answer.revision
            answer.write(dict(state=state, clarification='Peak season only', clarification_revision=revision))
            self.service._change_pack_answer(answer.question_id.id, revision, 'pack_confirm', {})
            self.assertEqual((answer.state, answer.revision), ('answered', revision + 1))
            self.assertEqual((answer.clarification, answer.clarification_revision), ('Peak season only', revision + 1))
            self.assertIn(line, self.plan._written(False))

    def test_returned_note_survives_autosave_submit_request_and_confirmation(self):
        pack = self.pack('wf_01')
        answer = self._released_record('wf_01', dict(rows=[shift(minutes=60)]))
        answer.write(dict(state='talk', clarification='Peak season only', clarification_revision=1))
        for action, data in [('pack_edit', dict(changes=dict(rows=[shift(minutes=45)]))),
                             ('pack_request', dict(words='Check the break')),
                             ('pack_submit', dict(changes=dict(rows=[shift(minutes=30)]))),
                             ('pack_confirm', {})]:
            self.service._change_pack_answer(pack.question.id, answer.revision, action, data)
            self.assertEqual(answer._client_note(), 'Peak season only')
        self.assertEqual(answer.state, 'answered')
        self.assertEqual(answer.value['rows'][0]['break_minutes'], 30)

    def test_identical_values_with_new_words_invalidate_the_previous_review(self):
        pack = self.pack('wf_01')
        answer = self.confirm(pack, dict(rows=[shift()]))
        self.change('apply', answer)
        old = answer.revision
        line = self._released_line(answer)
        line.evidence = [dict(key='w%s' % answer.id, revision=old, quote='Night')]
        self.service._change_pack_answer(pack.question.id, old, 'pack_change', {})
        edit = self.plan._pack_pending_edit(answer)
        for action in ('pack_request', 'pack_confirm'):
            self.service._change_pack_answer(pack.question.id, old, action,
                dict(words='Check in March', edit_id=edit.id, edit_revision=edit.revision))
        self.assertEqual(answer.revision, old + 1)
        self.assertNotIn(line, self.plan._written(False))
        self.assertEqual(answer.guided_input['source_words'], 'Check in March')
        self.assertFalse(answer.clarification)
        self.assertEqual(self.service.review_settings()['rows'][0]['kind'], 'draft')

    def test_choice_correction_precedes_original_words_in_both_reviews(self):
        answer = self._released_record('ws_16', dict(choice='other', words='Only for managers'))
        decision = self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
            decision='accepted', reviewed=dict(choice='read', words='')))
        self.migrate()
        for state in ('accepted', 'updated', 'pending'):
            decision.decision = state
            review = self.service.review_settings()
            document = self.service._document(self.plan, self.plan.env['pb.cs.contact'])
            for text in (next(r['text'] for r in review['rows'] if r['id'] == answer.id),
                         next(r['statement'] for r in document['lines'] if r['question'] == answer.question_id.id)):
                self.assertIn('Look things up', text)
                self.assertIn('\nOnly for managers', text)
                self.assertLess(text.index('Look things up'), text.index('Only for managers'))

    def test_guided_choice_shows_saved_setting_before_client_words(self):
        self.pack('wf_24')
        answer = self._released_record('wf_24', dict(choice='clock', words='Night staff'))
        self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1, decision='updated',
            reviewed=dict(choice='both', words='')))
        self.migrate()
        review = self.service.review_settings()['rows'][0]
        document = self.service._document(self.plan, self.plan.env['pb.cs.contact'])
        for text in (review['text'], review['summary'], document['lines'][0]['statement']):
            self.assertIn('Both\nNight staff', text)
            self.assertNotIn('Clock in · Night staff', text)

    def test_old_payday_with_words_compares_the_setting_not_the_format(self):
        pack = self.pack('py_02')
        start_pay_scheme(self.plan)
        answer = self._released_record('py_02', dict(choice='last_working', words='Unless it is a holiday'))
        decision = self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
            decision='updated', reviewed=dict(rule='last_working')))
        def edited():
            doc = self.service._document(self.plan, self.plan.env['pb.cs.contact'])
            return next(row['edited'] for row in doc['lines'] if row['question'] == pack.question.id)
        self.migrate()
        self.assertFalse(edited())
        decision.reviewed = dict(rule='fixed', day=15)
        self.assertFalse(edited())  # A read-back alone is never a correction.
        decision.accepted_correction = decision.reviewed
        self.assertTrue(edited())

    def test_released_decision_is_not_a_client_edit(self):
        self.pack('wf_01')
        raw = dict(rows=[dict(name='Day', start='08:00', end='17:00', **{'break': '30'})])
        answer = self._released_record('wf_01', raw)
        decision = self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
            decision='accepted', reviewed=raw))
        self.migrate()
        self.assertEqual(answer.value, decision.reviewed)
        doc = self.service._document(self.plan, self.plan.env['pb.cs.contact'])
        self.assertFalse(next(row['edited'] for row in doc['lines'] if row['question'] == answer.question_id.id))

    def test_bad_correction_keeps_earlier_headings_and_can_be_returned(self):
        self.pack('wf_01')
        old = dict(name='Day', start='08:00', end='17:00', **{'break': '30'})
        answer = self._released_record('wf_01', dict(rows=[old]))
        correction = dict(rows=[dict(old, **{'break': 'Varies'})])
        decision = self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
            decision='accepted', reviewed=correction))
        self.migrate()
        self.assertTrue(decision.released_reviewed)
        self.assertEqual(decision.reviewed, correction)
        self.assertEqual(self.plan._pack_client_view(answer.question_id, answer)['value'], answer.value)
        row = self.service.review_settings()['rows'][0]
        self.assertIn('Varies', row['text'])
        self.assertTrue(row['earlier_answer'])
        self.assertIn('30', row['client_text'])
        self.assertNotIn('Varies', row['client_text'])
        self.assertIn('Varies', row['correction'])
        self.assertTrue(row['blocked'] and row['can_send_back'])
        self._add_request(answer)
        # A second confirmation before the first review must not hide the notice.
        self.confirm(self.pack('wf_01'), dict(rows=[shift('Day', '08:00', '17:00', 40)]))
        row = self.service.review_settings()['rows'][0]
        self.assertIn('Varies', row['earlier_correction'])
        self.assertFalse(row.get('earlier_answer') or row['corrected'] or row['blocked'])
        self.assertEqual(row['value'], answer.value)
        saved = self.change('apply', answer)
        self.assertEqual(saved['kind'], 'updated')
        self.assertFalse(saved.get('earlier_correction'))
        self.assertTrue(decision.released_reviewed)

    def test_upgrade_recovers_unchanged_numbered_contact_after_a_note(self):
        pack = self.pack('co_03')
        original = {'rows': [{'0': 'Office', '1': '123'}]}
        corrected = {'rows': [{'0': 'Office', '1': '456'}]}
        answer = self._released_record('co_03', original)
        line = self._released_line(answer)
        line.write(dict(accepted_id=answer.id, accepted_revision=answer.revision))
        self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=answer.revision,
            decision='accepted', reviewed=corrected))
        answer.write(dict(revision=2, clarification='Office hours', clarification_revision=2))
        self.assertFalse(answer._same_value(original))
        self.migrate()
        self.migrate()
        recovered = self.plan.env['pb.cs.requirement'].search([
            ('answer_id', '=', answer.id), ('revision', '=', 2)])
        self.assertTrue(recovered.released_reviewed)
        self.assertEqual(recovered.accepted_correction, corrected)
        self.assertFalse(answer._same_value(original))
        self.confirm(pack, dict(phone='', email='', website=''))
        self.assertIn('456', self.service.review_settings()['rows'][0]['earlier_correction'])

    def test_unreadable_contact_and_correction_cannot_replace_keep(self):
        pack = self.pack('co_03')
        original = {'rows': [{'0': 'Office', '1': '123'}]}
        old = {'rows': [{'0': 'Office', '1': '456'}]}
        answer = self._released_record('co_03', original)
        decision = self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
            decision='accepted', reviewed=old))
        self.migrate()
        self.assertTrue(decision.released_reviewed)
        keep = dict(phone='', email='', website='')
        for value in (original, old, keep):
            self.assertFalse(answer._same_value(value))
        self.confirm(pack, keep)
        view = self.plan._pack_client_view(answer.question_id, answer)
        self.assertEqual(view['value'], keep)
        self.assertFalse(view['saved'])
        row = self.service.review_settings()['rows'][0]
        self.assertFalse(row['corrected'])
        self.assertIn('456', row['earlier_correction'])
        self.assertEqual(row['kind'], 'draft')

    def test_unreadable_payday_keeps_the_readable_earlier_choice(self):
        pack = self.pack('py_02')
        start_pay_scheme(self.plan)
        answer = self._released_record('py_02', dict(choice='next_5'))
        self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
            decision='accepted', reviewed=dict(choice='last_working')))
        self.migrate()
        self.confirm(pack, dict(rule='fixed', day=25))
        row = self.service.review_settings()['rows'][0]
        self.assertTrue(row['earlier_correction'])
        self.assertFalse(row['corrected'])
        self.assertEqual(row['value'], dict(rule='fixed', day=25))

    def test_unconverted_accepted_answer_can_be_returned(self):
        self.pack('wf_10')
        answer = self._released_record('wf_10', {'rows': [{'0': 'Morning'}]})
        self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
            decision='accepted', reviewed=answer.value))
        self.migrate()
        row = self.service.review_settings()['rows'][0]
        self.assertTrue(answer.released_current and row['can_send_back'] and row['blocked'])
        self.assertIn('Morning', row['text'])

    def test_new_acceptance_uses_only_new_value(self):
        pack = self.pack('wf_01')
        old = dict(name='Earlier shift', start='08:00', end='17:00', **{'break': '30'})
        answer = self._released_record('wf_01', dict(rows=[old]))
        self.migrate()
        self.confirm(pack, dict(rows=[shift('New shift')]))
        self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=answer.revision,
            decision='accepted', reviewed=answer.value))
        row = self.service.review_settings()['rows'][0]
        self.assertIn('New shift', row['text'])
        self.assertNotIn('Earlier shift', row['text'])

    def test_missing_app_keeps_original_without_retry(self):
        self.pack('wf_01')
        raw = {'rows': [{'name': 'Day', 'start': '08:00', 'end': '17:00', 'break': '60'}]}
        answer = self._released_record('wf_01', raw)
        line = self._released_line(answer)
        with patch.object(Shifts, 'model', 'missing.app'):
            self.migrate()
        self.assertTrue(answer.released_current)
        self.assertTrue(line.dropped and line.released_history)
        self.migrate()
        self.assertEqual((answer.state, answer.value, answer.revision), ('open', raw, 1))
        self.assertEqual((line.proposal, line.revision), (raw, 2))

    def test_upgrade_rearms_three_failed_starts_and_tries_signed_comparisons(self):
        from ..models import released_upgrade as upgrade
        params = self.env['ir.config_parameter'].sudo()
        params.set_param(upgrade.STAMP, 'needed')
        params.set_param(upgrade.ATTEMPTS, False)
        with patch.object(upgrade, '_scan', side_effect=RuntimeError()) as scan, self.assertLogs(
                upgrade.__name__, level='ERROR') as log:
            for _ in range(4):
                upgrade.recover(self.env)
        self.assertEqual(scan.call_count, 3)
        self.assertEqual(sum('stopped retrying' in line for line in log.output), 1)
        self.assertEqual(params.get_param(upgrade.STAMP), 'stopped')
        self.env['pb.cs.answer']._reset_answer_recovery()
        self.assertEqual(params.get_param(upgrade.STAMP), 'needed')
        self.assertFalse(params.get_param(upgrade.ATTEMPTS))
        check = self.plan
        with patch.object(upgrade, '_signed_comparisons', return_value=[(check, [])]), patch.object(
                upgrade, '_stamp_comparison') as stamp:
            upgrade.recover(self.env)
            upgrade.recover(self.env)
            stamp.assert_called_once_with(check, [])
        self.assertEqual(params.get_param(upgrade.STAMP), 'done')

    def test_branch_upgrade_skips_current_numbered_tables(self):
        from pathlib import Path
        import runpy
        from ..models.released_upgrade import STAMP
        answer = self._released_record('pe_10', {'rows': [{'0': 'Current heading'}]})
        line = self._released_line(answer)
        upgrade = Path(__file__).parents[1] / 'migrations/19.0.17.17.0'
        for step in ('post', 'end'):
            runpy.run_path(str(upgrade / (step + '-migrate.py')))['migrate'](self.env.cr, '19.0.17.3.0')
        self.assertFalse(self.env['ir.config_parameter'].sudo().get_param(STAMP))
        self.assertFalse(answer.released_value or line.released_proposal or line.dropped)
        self.assertEqual((answer.state, answer.revision), ('answered', 1))

    def test_interrupted_upgrade_retries_after_failure_and_rescans_after_rollback(self):
        from pathlib import Path
        import runpy
        from ..models import released_upgrade as upgrade
        answer = self._released_record('wf_19', dict(rows=[{'0': 'Original'}]))
        script = Path(__file__).parents[1] / 'migrations/19.0.17.17.0/post-migrate.py'
        runpy.run_path(str(script))['migrate'](self.env.cr, '19.0.10.0.1')
        params = self.env['ir.config_parameter'].sudo()
        good = self._released_record('pe_10', dict(rows=[{'0': 'Document'}]))
        original = upgrade._answer

        def fail_one(record, settled, live):
            original(record, settled, live)
            if record.id == answer.id:
                raise RuntimeError()

        with patch.object(upgrade, '_answer', side_effect=fail_one), self.assertLogs(
                upgrade.__name__, level='ERROR') as log:
            self.migrate()
        self.assertTrue(good.released_current)
        self.assertFalse(answer.released_value)
        self.assertIn('answer %s' % answer.id, log.output[0])
        self.assertEqual(len(log.records), 1)
        self.assertEqual(params.get_param(upgrade.STAMP), 'needed')
        self.assertEqual((answer.state, answer.revision), ('answered', 1))
        self.service._save_answer(answer.question_id.id, 1, 'talk')
        upgrade.recover(self.env)
        self.assertEqual(params.get_param(upgrade.STAMP), 'done')
        self.assertTrue(answer.released_current)
        self.assertEqual((answer.state, answer.revision), ('talk', 2))
        later = self._released_record('pe_02', dict(rows=[{'0': 'Old form'}]))
        upgrade.recover(self.env)
        self.assertEqual(later.state, 'answered')
        self.migrate()
        self.migrate()
        self.assertEqual((later.state, later.revision, answer.revision), ('open', 1, 2))

    def test_empty_current_and_accepted_answers(self):
        empty = self._released_record('wf_19', {})
        current = self._released_record('py_05', dict(choice='advance', words='Two runs'))
        accepted = self._released_record('pe_02', dict(rows=[{'0': 'Original'}]))
        decision = self.env['pb.cs.requirement'].create(dict(answer_id=accepted.id, revision=1,
            decision='accepted', reviewed=dict(rows=[{'0': 'Correction'}])))
        self.migrate()
        self.assertFalse(empty.released_value or empty.released_current)
        self.assertEqual((empty.state, empty.revision), ('answered', 1))
        self.assertEqual(current._answer_text(), 'An advance and a final payment each month · Two runs')
        self.assertEqual((accepted.state, decision.revision), ('answered', accepted.revision))
        row = next(r for r in self.service.review_settings()['rows'] if r['id'] == accepted.id)
        self.assertIn('Correction', row['text'])
        self.assertNotEqual(accepted.question_id._released_title(), accepted.question_id.name)
        self.assertIn(accepted.question_id._released_title(), row['text'])
        self.assertEqual(current.question_id._clean_answer(current.value), dict(choice='advance', words=''))

    def test_hidden_claim_history_uses_the_original_title_without_a_settings_link(self):
        old = self._released_record('ns_10', dict(rows=[{'0': 'Staff expenses', '1': 'Bank transfer'}]))
        self.migrate()
        item = next(r for r in self.service.review_settings()['later'] if r['id'] == old.question_id.id)
        self.assertEqual(item['name'], 'Which journal and payment methods should staff claims use?')
        self.assertFalse(item['link'])
        self.assertIn('Bank transfer', item['reason'])

    def test_same_quote_can_be_offered_again_until_a_person_dismisses_it(self):
        line = self._released_line(self._released_record('wf_15', dict(rows=[{'0': 'Office'}])))
        line.subject = 'WF-15'
        hidden = self._released_line(self._released_record('ap_26', dict(rows=[{'kind': 'manager'}])))
        same = self._released_line(self._released_record('py_03', dict(rows=[{'0': 'Unknown', '99': 'Extra'}])))
        same.subject = 'PY-03'
        same.quote = 'Second passage'
        same.evidence = [dict(key='s1', quote=same.quote, revision=1)]
        self.migrate()
        self.assertTrue(same.dropped and same.released_history)
        self.assertTrue(hidden.dropped and hidden.released_history)
        self.assertTrue(line.dropped and line.released_history)

        def reread(q, quote):
            return self.plan._merge_reading(False, [dict(source='s1', target=q.bank_key, topic='hours',
                statement='Check the hours.', quote=quote, kind='ask')],
                {'s1': dict(kind='files', revision=1, mapping={})}, {q.bank_key: q}, q.area_id, False)

        for prior, q in [(line, self.env.ref('pb_client_setup.q_wf_13')), (same, same.target_id)]:
            fresh = reread(q, prior.quote)
            self.assertTrue(fresh and fresh != prior and not fresh.dropped)
            fresh.dropped = True
            self.assertFalse(reread(q, prior.quote))

    def test_table_page_checks_the_actual_headings_before_saving(self):
        q = self.service.env.ref('pb_client_setup.q_pe_10')
        signature = q._column_signature()
        self.assertTrue(signature)
        for language in ('vi_VN', 'id_ID'):
            self.assertEqual(q.with_context(lang=language)._column_signature(), signature)
        q.answer_hint = 'Different heading'
        self.assertNotEqual(signature, q._column_signature())
        with self.assertRaisesRegex(UserError, 'This page is out of date'):
            self.service._save_answer(q.id, 0, 'save', {'rows': [{'0': 'Old cell'}]}, column_signature=signature)
        self.assertFalse(self.service._answer_for(q.id)[-1])

    def test_released_tables_first_save_and_sparse_rows(self):
        from ..released import labels
        columns = labels()['en_US']['columns']
        cases = {}
        for key in ('pe_02', 'pe_10', 'pe_16', 'pe_24', 'at_07', 'wf_19', 'wf_21', 'wf_22'):
            names = columns[key.upper().replace('_', '-')]
            old = dict(rows=[{str(i): 'Old %s' % i for i in range(len(names))}, {'0': 'Sparse'}])
            cases[key] = self._released_record(key, old), old, names
        self.migrate()
        for key, (answer, old, names) in cases.items():
            self.assertEqual(answer.state, 'open', key)
            self.assertTrue(answer.released_current)
            self.assertEqual(answer.revision, 1)
            for signature in ('', 'old-headings'):
                with self.assertRaisesRegex(UserError, 'This page is out of date. Refresh and answer again.'):
                    self.service._save_answer(answer.question_id.id, 1, 'save', {'rows': [{'0': 'Stale'}]},
                                              column_signature=signature)
            for name in names:
                self.assertIn(name, answer._answer_text())
            self.service._save_answer(answer.question_id.id, answer.revision, 'save', {'rows': [{'0': 'New'}]},
                                      column_signature=answer.question_id._column_signature())
            self.assertFalse(answer.released_current)
            self.assertEqual(answer.released_value, old)
            self.assertIn('Sparse', answer._earlier_answer())
            self.assertIn('New', answer._answer_text())

    def test_old_shift_breaks_and_approval_cells_stay_readable(self):
        shifts = self.pack('wf_01')
        old = dict(name='Morning', start='08:00', end='12:00')
        self.assertEqual(shifts.from_released(dict(rows=[old]))['rows'][0]['break_minutes'], 0)
        with self.assertRaises(UserError):
            shifts.from_released(dict(rows=[dict(old, **{'break': ''})]))
        earlier = {'rows': [{'name': 'A', 'start': '08:00', 'end': '17:00', 'break': '45'},
                            {'name': 'a', 'start': '09:00', 'end': '18:00', 'break': '60'}]}
        self.assertEqual([row['break_minutes'] for row in shifts.read_answer(earlier)['rows']], ['45', '60'])
        for key, row in [('ar_03', {'0': 'Acme', '1': 'Workshop', '2': 'HR lead', '3': 'Ana, Ben'}),
                         ('ar_04', {'0': 'Ana', '1': 'Ben', '2': 'Finance', '3': '2027-05-05', '4': '2027-05-12'})]:
            pack = self.pack(key)
            with self.assertRaises(UserError):
                pack.from_answer(dict(rows=[row]))
            self.assertEqual(pack.read_answer(dict(rows=[row])), {})
            for cell in row.values():
                self.assertIn(cell, pack.previous_text(dict(rows=[row])))

    def test_earlier_answer_survives_help_and_first_autosave(self):
        self.pack('co_03')
        raw = dict(rows=[{'0': 'Company', '1': '123', '2': 'admin@example.invalid', '3': 'example.invalid'}])
        answer = self._released_record('co_03', raw)
        self.migrate()
        for operation in ['pack_words', 'pack_read', 'pack_request']:
            self.service._change_pack_answer(answer.question_id.id, answer.revision, operation, dict(words='Please check.'))
            self.assertEqual(answer.value, raw)
            self.assertTrue(answer.released_current)
        self.service._change_pack_answer(answer.question_id.id, answer.revision, 'pack_edit_many',
                                         dict(changes={'phone': '456'}))
        self.assertEqual(answer.value, {'phone': '456'})
        self.assertEqual(answer.released_value, raw)
        self.assertIn('admin@example.invalid', answer._earlier_answer())

    def test_settled_company_logo_brand_and_closing_day(self):
        self.pack('co_01')
        self.pack('py_03')
        details = self._released_record('co_01', dict(rows=[{'0': 'Example company', '1': '123', '2': '456'}]))
        logo = self._released_record('co_04', {})
        brand = self._released_record('co_05', dict(rows=[{'0': 'Example', '1': 'Example HR', '2': '#112233'}]))
        close = self._released_record('py_03', dict(rows=[{'0': '', '1': '3', '2': ''}]))
        attachment = self.env['ir.attachment'].create(dict(name='Example logo', res_model=logo._name, res_id=logo.id))
        self.env['pb.cs.answer.file'].create(dict(answer_id=logo.id, attachment_id=attachment.id,
            name=attachment.name, added_by=self.env.uid))
        for answer in (details, logo, brand, close):
            self.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
                decision='updated', reviewed=answer.value))
        self.migrate()
        rows = {row['id']: row for row in self.service.review_settings()['rows']}
        self.assertIn('Example company', rows[details.id]['text'])
        self.assertEqual(rows[logo.id]['text'], 'Example logo')
        self.assertEqual(rows[brand.id]['kind'], 'updated')
        view = self.plan._pack_client_view(close.question_id, close)
        self.assertTrue(view['saved'] and view['confirmed'])
        self.assertIn('Working days before pay day', str(view['lines']))
        self.assertNotIn('late_inputs', close.value)

    def test_retired_file_and_late_band(self):
        self.pack('wf_07')
        old = self._released_record('wf_15', {'rows': [{'0': 'Office', '1': 'Full blocks', '2': '30'}]})
        line = self._released_line(old)
        late = self._released_record('wf_07', {'rows': [{'from': '15', 'to': '', 'who': 'all', 'outcome': 'half_hour'}]})
        suggested = self._released_line(late)
        self.migrate()
        self.assertTrue(line.dropped and line.released_history)
        self.assertEqual(line.proposal, old.value)
        later = self.service.review_settings()['later']
        self.assertIn('File text', str(later))
        keys = [item['history_key'] for item in later if item['id'] == old.question_id.id and 'history_key' in item]
        self.assertEqual(len(set(keys)), 2)
        self.assertIn('Full blocks', old._explanation())
        self.assertFalse(suggested.dropped)
        self.assertEqual(suggested.proposal, late.value)
        self.assertIn(14, late.guided_input['auto_bands'].values())
        self.assertIn('Added automatically', late._answer_text())
        self.service._save_answer(late.question_id.id, late.revision, 'confirm')
        self.assertIn('Added automatically', late._answer_text())

    def test_current_guided_answer_survives_rescan(self):
        answer = self.confirm(self.pack('wf_01'), {'rows': [shift()]})
        original = (answer.value, answer.revision)
        self.migrate()
        self.assertEqual(answer.state, 'answered')
        self.assertEqual((answer.value, answer.revision), original)
        self.assertFalse(answer.released_value)

    def test_workbook_invalid_pack_answer_needs_review(self):
        import base64
        from io import BytesIO
        from openpyxl import load_workbook

        p = self.pack('wf_01')
        pay = self.pack('py_02')
        self.scheme('Monthly')
        book = load_workbook(BytesIO(base64.b64decode(self.service.download_questions()['file_b64'])))
        for sheet in book.worksheets[1:]:
            for cells in sheet.iter_rows(min_row=2):
                if cells[0].value == p.question.name:
                    cells[1].value = 'Night | 20:00 | 04:00 | 480'
                elif cells[0].value == pay.question.name:
                    cells[1].value = pay.choices(self.company)['rule']['last_working']
        data = BytesIO()
        book.save(data)
        result = self.service.import_questions(base64.b64encode(data.getvalue()).decode())
        self.assertEqual((result['matched'], result['unclear']), (1, 1), result)
        self.assertFalse(self.service._answer_for(p.question.id)[-1])
        imported = self.service._answer_for(pay.question.id)[-1]
        self.assertEqual(imported.value, {'rule': 'last_working'})
        with self.assertRaisesRegex(UserError, 'confirm this answer'):
            self.change('apply', imported)

    def test_hidden_payday_and_long_leave_values_survive_undo(self):
        p = self.pack('py_02')
        self.scheme('Monthly')
        p.apply(dict(rule='fixed', day=17), self.company)
        p.apply(dict(rule='last_working'), self.company)
        with patch.object(type(p), '_save', side_effect=AssertionError('Unexpected settings write')):
            answer = self.confirm(p, dict(rule='last_working'))
            self.assertTrue(self.service.review_settings()['rows'][0]['already'])
            self.assertIn('PY-02', self.plan._check_inputs(p.question.area_id)[1])
        self.confirm(p, dict(rule='fixed', day=31))
        self.assertTrue(self.change('apply', answer)['can_undo'])
        self.change('undo', answer)
        scheme = p._schemes(self.company)
        self.assertEqual(p.current(self.company), dict(rule='last_working'))
        self.assertEqual(self.service.env[p.model]._calendar_prefs(scheme)[0]['payday_day'], 17)
        leave = self.pack('ap_27')
        annual, study = self.kinds()
        self.company._lp_adopt()
        self.service.env[leave.model].set_extras(dict(long_on=False, long_days=19))
        answer = self.confirm(leave, route('hr', scope=annual.ids, long_days=3))
        for action in ('apply', 'undo'):
            rows = self.service.change_review(self.service.review_settings()['token'], action, answer.id)['rows']
            row = next(r for r in rows if r['id'] == answer.id)
            self.assertEqual(row['kind'], 'updated' if action == 'apply' else 'draft', row)
        self.assertFalse(self.company.pb_lp_long_on)
        self.assertEqual(self.company.pb_lp_long_days, 19)

    def test_missing_break_and_confirmed_example(self):
        shifts = self.pack('wf_01')
        late = self.pack('wf_07')
        raw = {'rows': [shift('Day', '08:00', '16:00'), dict(name='Early', start='06:00', end='14:00')]}
        self.assertEqual(shifts.next_step(raw)['id'], 'break_minutes')
        self.assertEqual(shifts.question._next_detail(raw)['row'], 1)
        with self.assertRaises(UserError):
            shifts.from_answer(raw)
        value = shifts.edit(raw, {'break_minutes': 0})
        self.assertEqual(shifts.from_answer(value)['rows'][1]['break_minutes'], 0)
        self.assertFalse(shifts.next_step(value))
        rows = {shifts.question.id: self.confirm(shifts, value),
                late.question.id: self.confirm(late, bands(band(hours=.75)))}
        self.assertIn('6.75 hours', self.plan._worked_example(late.question, rows)['text'])
        self.confirm(late, dict(mode='none'))
        self.assertIn('7.5 hours', self.plan._worked_example(shifts.question, rows)['text'])

    def test_worked_example_uses_only_current_corrections(self):
        shifts, late = self.pack('wf_01'), self.pack('wf_07')
        original = dict(rows=[shift('Day', '08:00', '16:00')])
        corrected = dict(rows=[shift('Day', '08:00', '16:00', minutes=60)])
        answer = self.confirm(shifts, original)
        rows = {shifts.question.id: answer, late.question.id: self.confirm(late, bands(band(hours=.75)))}
        decision = self.plan._save_review(answer, answer._current_requirement(), dict(
            decision='accepted', reviewed=corrected, accepted_correction=corrected))
        self.assertIn('6.25 hours', self.plan._worked_example(late.question, rows)['text'])
        self.assertEqual(answer.value, original)
        decision.released_reviewed = True
        self.assertIn('6.75 hours', self.plan._worked_example(late.question, rows)['text'])
        decision.released_reviewed = False
        answer.released_current = True
        self.assertEqual(answer._guided_value(), original)

    def test_shared_leave_keeps_neighbours_company_route_before_and_after_adoption(self):
        from odoo.addons.biz_approval_workflow.models import definition

        pack = self.pack('ap_27')
        other = self.env['res.company'].create({'name': 'Company route workshop'})
        other._lp_unadopt()
        if not other._lp_legacy_workflow():
            self.env['hr.leave']._approval_seed_default(other)
        version = other._lp_legacy_workflow().published_version_id
        annual, study = self.kinds()
        # The neighbour can use this shared kind even without its own main.
        annual.company_id = False
        self.assertFalse(self.service.env[pack.model]._ls_main(annual, other))
        person = self.env['hr.employee'].create(dict(name='Another colleague', company_id=other.id))

        def approvers():
            leave = self.env['hr.leave'].with_company(other).new(dict(
                employee_id=person.id, holiday_status_id=annual.id))
            leave.number_of_days = 1
            facts = leave._approval_context()['facts']
            steps = definition.normalise(version.definition)['steps']
            return [step['who']['mode'] for step in steps if definition.condition_holds(step.get('condition'), facts)]

        self.assertEqual(approvers(), ['manager'])
        for adopted in (False, True):
            if adopted:
                self.company._lp_adopt()
            else:
                self.company._lp_unadopt()
            for key in ('hr', 'payroll'):
                answer = self.confirm(pack, route(key, scope=annual.ids))
                row = self.service.review_settings()['rows'][0]
                self.assertIn('another company', row['blocked'], row)
                self.assertFalse(row.get('confirmations'))
                with self.assertRaisesRegex(UserError, 'another company'):
                    self.change('apply', answer, {'confirm': ['adopt_paths']})
                self.assertEqual(self.company.pb_lp_adopted, adopted)
                self.assertEqual(annual.leave_validation_type, 'manager')
                self.assertEqual(other._lp_legacy_workflow().published_version_id, version)
                self.assertEqual(approvers(), ['manager'])
        # A custom path also mirrors HR. No hold when the shared value stays HR.
        study.company_id = False
        pack.apply(route('payroll', scope=study.ids), self.company)
        self.assertEqual(study.leave_validation_type, 'hr')

    def test_adopted_neighbour_without_a_main_still_uses_the_shared_setting(self):
        pack, annual, study, answer = self.adoption_draft()
        other = self.env['res.company'].create({'name': 'Newly shared workshop'})
        self.enterContext(patch.object(type(pack), '_peer_companies', return_value=other))
        # Only the first kind is shared when the neighbour seeds its mains.
        annual.company_id = False
        other._lp_adopt()
        study.company_id = False
        studio = self.service.env[pack.model]
        self.assertTrue(studio._ls_main(annual, other))
        self.assertFalse(studio._ls_main(study, other))
        value = route('manager', 'hr', scope=[annual.id, study.id])
        answer = self.confirm(pack, value)
        for adopted in (False, True):
            if adopted:
                self.company._lp_adopt()
            row = self.service.review_settings()['rows'][0]
            self.assertIn('another company', row['blocked'], row)
            self.assertFalse(row.get('confirmations'))
            with self.assertRaisesRegex(UserError, 'another company'):
                self.change('apply', answer, {'confirm': ['adopt_paths']})
            self.assertEqual(study.leave_validation_type, 'hr')
            self.assertFalse(studio._ls_main(study, other))
            self.assertEqual(self.company.pb_lp_adopted, adopted)
        other._lp_ensure_company()
        self.assertFalse(pack.blocked(self.company, value))

    def test_shared_leave_single_company_saves_immediate_approval_and_back(self):
        p = self.pack('ap_27')
        # Limit the tenant to the test companies without editing demo records.
        self.enterContext(patch.object(type(p), '_peer_companies', return_value=self.env['res.company']))
        # Seed privately, then share. This gives the kinds exactly the main
        # rows of a single-company installation even on a populated database.
        kinds = self.kinds()
        kinds.company_id = False
        self.company._lp_adopt()
        mains = self.env['pb.leave.path.use'].sudo().search([
            ('leave_type_id', 'in', kinds.ids), ('unit_key', '=', False)])
        self.assertEqual(mains.company_id, self.company)
        self.assertEqual(len(mains), len(kinds))
        for value in (route(scope=kinds.ids), route('manager', scope=kinds.ids)):
            p.apply(value, self.company)
            self.assertEqual(p.current(self.company, value), value)

    def test_shared_kinds_and_employee_counts_are_company_scoped(self):
        p = self.pack('ap_27')
        other = self.env['res.company'].create({'name': 'Second workshop'})
        self.enterContext(patch.object(type(p), '_peer_companies', return_value=other))
        peer = adapter_for(self.service.with_company(other).env, p.question)
        common, immediate = self.kinds()
        immediate.leave_validation_type = 'no_validation'
        (common | immediate).company_id = False
        private = self.env['hr.leave.type'].create(dict(
            name='Second workshop days', requires_allocation=False, leave_validation_type='manager',
            company_id=other.id, pb_pay_treatment='paid', pb_pay_funding='employer'))
        self.company._lp_adopt()
        other._lp_adopt()
        mains = self.env['pb.leave.path.use'].sudo().search([
            ('leave_type_id', 'in', [common.id, immediate.id]), ('unit_key', '=', False)])
        self.assertEqual(mains.company_id, self.company | other)
        self.assertEqual(len(mains), 4)
        studio = self.service.env[p.model]
        kinds = studio._Kind().search(studio._ls_kind_domain(self.company))
        self.assertEqual(set(p.choices(self.company)['scope']), set(kinds.ids))
        self.assertIn(common.id, kinds.ids)
        self.assertNotIn(private.id, kinds.ids)
        self.assertIn(private.id, peer.choices(other)['scope'])
        self.assertFalse(p.blocked(self.company))
        with self.assertRaises(UserError):
            p.clean(route('hr', scope=private.ids))
        with self.assertRaises(AccessError):
            p.apply(route('hr', scope=common.ids), other)
        value = route('hr', scope=common.ids)
        original = peer.current(other, value)
        self.assertEqual(original, route('manager', scope=common.ids))
        p.apply(value, self.company)
        self.assertEqual(p.current(self.company, value), value)
        self.assertEqual(peer.current(other, value), original)
        with self.assertRaisesRegex(UserError, 'another company'):
            p.apply(route(scope=common.ids), self.company)
        self.assertEqual(p.current(self.company, value), value)
        self.assertEqual(peer.current(other, value), original)
        automatic = route(scope=immediate.ids)
        with self.assertRaisesRegex(UserError, 'another company'):
            p.apply(route('manager', scope=immediate.ids), self.company)
        self.assertEqual(p.current(self.company, automatic), automatic)
        self.assertEqual(peer.current(other, automatic), automatic)
        self.env['hr.employee'].create([
            dict(name='Example employee %s' % i, company_id=company.id)
            for i, company in enumerate([self.company, self.company, other])])
        draft = route('manager', 'manager2', 'head', scope=common.ids)
        answer = self.confirm(p, draft)
        with patch.object(type(p), 'warnings', autospec=True, side_effect=type(p).warnings) as warnings:
            self.service.review_settings()
            warnings.assert_not_called()
            row = self.service.review_settings(check_id=answer.id)['rows'][0]
            warnings.assert_called_once()
            self.assertEqual(len(row['warnings']), 3)
            self.assertTrue(all(message.startswith('2 people') for message in row['warnings']), row)
            warnings.reset_mock()
            self.assertEqual(self.change('apply', answer)['kind'], 'updated')
            warnings.assert_called_once()
        self.assertEqual(peer.current(other, value), original)
        other_messages = peer.warnings(draft, other)
        self.assertEqual(len(other_messages), 3)
        self.assertTrue(all(msg.startswith('1 person') for msg in other_messages))

    def test_setting_becomes_equal_after_confirmation(self):
        p = self.pack('wf_01')
        answer = self.confirm(p, {'rows': [shift()]})
        self.assertFalse(self.plan._check_inputs(p.question.area_id)[1])
        ident = p.studio.save_shift(shift())['id']
        with patch.object(Shifts, '_save', side_effect=AssertionError('Unexpected settings write')):
            review = self.service.review_settings()
            self.assertEqual(self.service.review_settings()['token'], review['token'])
            self.assertTrue(review['rows'][0]['already'])
            decision = self.plan._check_inputs(p.question.area_id)[1]['WF-01']
            self.assertEqual(decision.records, [ident])
            self.assertEqual(decision.answer_id, answer)
            self.assertFalse(review['rows'][0]['can_undo'])

    def test_live_table_and_retired_route_stay_in_place(self):
        table = self._released_record('pe_02', dict(rows=[{'0': 'Earlier detail'}]))
        route_answer = self._released_record('ap_06', dict(rows=[{'kind': 'manager'}]))
        original = route_answer.question_id
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'yes')
        self.migrate()
        self.assertEqual((route_answer.question_id, route_answer.state), (original, 'answered'))
        self.assertEqual(table.state, 'answered')
        review = self.service.review_settings()
        self.assertIn('Earlier detail', next(r for r in review['rows'] if r['id'] == table.id)['text'])
        self.assertIn(original._released_title(), str(review['later']))

    def test_legacy_answers_and_proposals_on_live_database(self):
        pay, shifts, late, leave = [self.pack(k) for k in ('py_02', 'wf_01', 'wf_07', 'ap_27')]

        def old(pack, value):
            return self.plan.env['pb.cs.answer'].create(dict(
                plan_id=self.plan.id, question_id=pack.question.id, value=value, revision=1, state='answered'))

        previous = {'rows': [dict(kind='manager', name='', amount='', currency=''), dict(kind='manager2')]}
        self.assertEqual(leave.read_answer(previous), route('manager', 'manager2'))
        saved = old(leave, previous)
        self.plan._save_review(saved, self.plan.env['pb.cs.requirement'], dict(decision='updated', reviewed=previous))
        payday = old(pay, dict(choice='next_5', words=''))
        bonus = old(late, {'rows': [{'from': '10', 'who': 'all', 'outcome': 'bonus'}]})
        night = old(shifts, {'rows': [dict(name='Night', start='20:00', end='04:00', **{'break': '30'})]})
        lines = self.plan.env['pb.cs.line'].create([
            dict(plan_id=self.plan.id, area_id=p.question.area_id.id, author_id=self.env.uid,
                 target_id=p.question.id, proposal=proposal, source='own', statement='Old suggestion',
                 quote='Original wording', kind='manual')
            for p, proposal in [(leave, previous), (pay, payday.value)]])
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'yes')
        self.migrate()
        self.assertEqual(saved.value, route('manager', 'manager2'))
        self.assertEqual(night.value, {'rows': [shift()]})
        self.assertEqual(payday.state, 'answered')
        self.assertEqual(bonus.state, 'answered')
        rows = {r['id']: r for r in self.service.review_settings()['rows']}
        self.assertIn('5th of the next month', rows[payday.id]['text'])
        self.assertIn('attendance bonus', rows[bonus.id]['text'])
        self.assertIn('5th of the next month', payday._explanation())
        self.assertIn('attendance bonus', bonus._explanation())
        self.assertEqual(pay.read_answer(payday.value), {})
        self.assertEqual(late.read_answer(bonus.value), {})
        self.assertEqual(lines[0].proposal, saved.value)
        self.assertTrue(lines[1].dropped)
        self.assertEqual(lines[1].quote, 'Original wording')
        row = next(r for r in self.service.review_settings()['rows'] if r['id'] == saved.id)
        self.assertEqual(row['kind'], 'updated')
        self.assertFalse(row['issue'] or row['can_undo'] or row['blocked'])
        self.assertIn('Their manager', row['text'])

    def test_legacy_proposal_accepted_without_upgrading_first(self):
        p = self.pack('ap_27')
        entry = self.plan.env['pb.cs.line'].create(dict(
            plan_id=self.plan.id, area_id=p.question.area_id.id, author_id=self.env.uid,
            target_id=p.question.id, proposal={'rows': [{'kind': 'manager'}]}, source='own',
            statement='Their manager', quote='Their manager', kind='manual',
            evidence=[dict(key='s1', quote='Their manager', revision=1)]))
        self.plan._accept_proposal(entry, False)
        self.assertEqual(entry.accepted_id.value, route('manager'))
        with self.assertRaisesRegex(UserError, 'confirm this answer'):
            self.change('apply', entry.accepted_id)
        obsolete = entry.copy(dict(accepted_id=False, target_id=self.pack('py_02').question.id,
                                   proposal={'choice': 'next_5'}, quote='5th of the next month'))
        self.plan._accept_proposal(obsolete, False)
        self.assertTrue(obsolete.dropped)
        self.assertFalse(obsolete.accepted_id)
        self.assertEqual(obsolete.quote, '5th of the next month')
        valid = entry.copy(dict(accepted_id=False, target_id=obsolete.target_id.id,
                                proposal={'choice': 'last_working'}, quote='Last working day'))
        with self.assertRaisesRegex(UserError, 'Check this requirement in the form'):
            self.plan._accept_proposal(valid, False)
        self.assertFalse(valid.accepted_id or valid.dropped)

    def test_review_example_uses_draft_without_saving(self):
        pack = self.pack('wf_01')
        answer = self.confirm(pack, {'rows': [shift()]})
        review = self.service.review_settings(check_id=answer.id)
        row = next(row for row in review['rows'] if row['id'] == answer.id)
        self.assertEqual(row['question_name'], pack.question.name)
        before = pack.current(self.company)
        example = self.service.review_example(review['token'], answer.id, {})
        self.assertIn('7 hours and 30 minutes paid', example['text'])
        self.assertEqual(pack.current(self.company), before)
        self.confirm(pack, {'rows': [shift(minutes=60)]})
        with self.assertRaises(UserError):
            self.service.review_example(review['token'], answer.id, {})

    def test_batch_reports_rolled_back_failure_and_keeps_success(self):
        shifts = self.pack('wf_01')
        pay = self.pack('py_02')
        self.scheme('Monthly')
        pay.apply({'rule': 'last_working'}, self.company)
        pay_answer = self.confirm(pay, {'rule': 'fixed', 'day': 23})
        shift_answer = self.confirm(shifts, {'rows': [shift()]})
        before = shifts.current(self.company)
        original = Shifts._save

        def failing_save(pack, payload):
            original(pack, payload)
            raise UserError('The shift could not be checked.')

        with patch.object(Shifts, '_save', failing_save):
            result = self.service.change_review(self.service.review_settings()['token'], 'update',
                                                value=[pay_answer.id, shift_answer.id])
        self.assertEqual(result['batch_summary'], {'saved': 1, 'not_saved': 1})
        row = next(row for row in result['rows'] if row['id'] == shift_answer.id)
        self.assertTrue(row['save_failed'])
        self.assertEqual(row['issue'], 'The shift could not be checked.')
        self.assertEqual(result['batch_skipped'], [{'name': row['name'], 'reason': row['issue']}])
        self.assertEqual(shifts.current(self.company), before)
        self.assertEqual(pay.current(self.company), {'rule': 'fixed', 'day': 23})
        reopened = next(row for row in self.service.review_settings()['rows'] if row['id'] == shift_answer.id)
        self.assertTrue(reopened['save_failed'])
        self.confirm(shifts, {'rows': [shift(minutes=60)]})
        changed = next(row for row in self.service.review_settings()['rows'] if row['id'] == shift_answer.id)
        self.assertFalse(changed['save_failed'])
        with patch.object(Shifts, '_save', failing_save):
            self.service.change_review(self.service.review_settings()['token'], 'apply', shift_answer.id)
        saved = self.service.change_review(self.service.review_settings()['token'], 'apply', shift_answer.id)
        self.assertFalse(next(row for row in saved['rows'] if row['id'] == shift_answer.id)['save_failed'])

    def test_legacy_leave_acknowledges_exact_publication_warnings_on_save_and_undo(self):
        from ..models.setting_adapters import Approval
        pack = self.pack('ap_27')
        self.company._lp_unadopt()
        if not self.company._lp_legacy_workflow():
            self.env['hr.leave']._approval_seed_default(self.company)
        workflow = self.company._lp_legacy_workflow()
        approval = Approval(self.service.env, pack.question)
        engine = self.service.env['biz.approval.engine']
        draft = workflow.action_new_draft()
        definition = approval._proposed_definition(draft.definition, {'rows': route('manager')['steps']})
        definition['safeguards']['independent'] = False
        draft.write({'definition': definition})
        warnings = engine.validate_for_publish(draft.id)['warnings']
        engine.publish(draft.id, draft.draft_revision, confirmations=[w['code'] for w in warnings])

        answer = self.confirm(pack, route('manager', 'manager2'))
        count = len(workflow.version_ids)
        row = self.service.review_settings(check_id=answer.id)['rows'][0]
        expected = approval.publication_checks({'rows': route('manager', 'manager2')['steps']}, workflow)['warnings']
        self.assertEqual(row['confirmations'], expected)
        self.assertEqual(len(workflow.version_ids), count)
        self.assertFalse(workflow.draft_version_id)
        self.assertIn('independence_off', {w['code'] for w in expected})
        saved = self.change('apply', answer, {'confirm': [w['code'] for w in expected]})
        self.assertEqual(saved['kind'], 'updated', saved)
        self.assertEqual({w['code'] for w in workflow.published_version_id.confirmations}, {w['code'] for w in expected})
        restore = approval.publication_checks({'rows': route('manager')['steps']}, workflow)['warnings']
        self.assertEqual(saved['confirmations'], restore)
        self.assertTrue({'single_person', 'independence_off'} <= {w['code'] for w in restore})
        with self.assertRaises(UserError):
            self.change('undo', answer, {'confirm': ['single_person']})
        self.assertEqual(pack.current(self.company), route('manager', 'manager2'))
        undone = self.change('undo', answer, {'confirm': [w['code'] for w in restore]})
        self.assertEqual(undone['kind'], 'draft')
        self.assertEqual(pack.current(self.company), route('manager'))
        self.assertEqual({w['code'] for w in workflow.published_version_id.confirmations}, {w['code'] for w in restore})

    def test_blocked_leave_route_links_to_its_owning_screen(self):
        pack = self.pack('ap_27')
        self.company._lp_unadopt()
        if not self.company._lp_legacy_workflow():
            self.env['hr.leave']._approval_seed_default(self.company)
        self.company._lp_legacy_workflow().action_new_draft()
        answer = self.confirm(pack, route('manager'))
        row = self.service.review_settings(check_id=answer.id)['rows'][0]
        self.assertIn(self.env.ref('pb_approval_config.action_pb_approval_matrix').name, row['blocked'])
        self.assertEqual(row['link']['action'], 'pb_approval_config.action_pb_approval_matrix')
        annual, study = self.kinds()
        self.confirm(pack, route('head', scope=annual.ids))
        row = self.service.review_settings(check_id=answer.id)['rows'][0]
        self.assertFalse(row['blocked'], row)
        self.assertEqual(row['confirmations'][0]['code'], 'adopt_paths')
        self.assertEqual(row['link']['action'], 'pb_leave_setup.action_pb_leave_set_up')

    def test_analyst_cannot_send_back_draft(self):
        pack = self.pack('wf_01')
        answer = self.confirm(pack, {'rows': [shift()]})
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Example analyst', 'login': 'review-analyst@example.invalid',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})
        self.plan.write({'mode': 'analyst', 'analyst_id': user.id})
        service = self.service.with_user(user)
        review = service.review_settings()
        revision = answer.revision
        with self.assertRaises(AccessError):
            service.change_review(review['token'], 'send_back', answer.id)
        self.assertEqual(answer.revision, revision)
        self.assertEqual(answer.state, 'answered')

    def test_example_never_records_a_new_match(self):
        pack = self.pack('wf_01')
        answer = self.confirm(pack, {'rows': [shift()]})
        domain = [('answer_id.plan_id', '=', self.plan.id)]
        decisions = self.env['pb.cs.requirement']
        review = self.service.review_settings(check_id=answer.id)
        count = decisions.search_count(domain)
        self.service.review_example(review['token'], answer.id, {})
        self.assertEqual(decisions.search_count(domain), count)
        pack.studio.save_shift(shift())
        with self.assertRaises(UserError):
            self.service.review_example(review['token'], answer.id, {})
        self.assertEqual(decisions.search_count(domain), count)
        self.assertTrue(self.service.review_settings()['rows'][0]['already'])
        self.assertEqual(decisions.search_count(domain), count + 1)

    def test_platform_administrator_needs_own_payroll_and_attendance_rights(self):
        shifts = self.pack('wf_01')
        late = self.pack('wf_07')
        payday = self.pack('py_02')
        self.scheme('Monthly')
        payday.apply({'rule': 'last_working'}, self.company)
        ident = shifts.studio.save_shift(shift('Early', '06:00', '14:00'))['id']
        shifts.studio.save_week(dict(name='Week', weeks=[[ident] * 5 + [False, False]]))
        answers = {
            'shifts': self.confirm(shifts, {'rows': [shift()]}),
            'late': self.confirm(late, bands(band(hours=.5))),
            'payday': self.confirm(payday, {'rule': 'fixed', 'day': 23}),
        }
        admin = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Restricted administrator', 'login': 'restricted-review@example.invalid',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_system').ids)]})
        service = self.service.with_user(admin).with_context(allowed_company_ids=self.company.ids)
        self.assertFalse(service.env.su)
        review = service.review_settings()
        rows = {row['pack']: row for row in review['rows']}
        for key in ('shifts', 'late', 'payday'):
            self.assertTrue(rows[key]['blocked'], rows[key])
            self.assertFalse(rows[key]['link']['action'], rows[key])
            with self.assertRaises(UserError):
                service.change_review(review['token'], 'apply', answers[key].id)
        self.assertIn('Attendance manager', rows['shifts']['blocked'])
        self.assertIn('Attendance manager', rows['late']['blocked'])
        self.assertIn('Payroll configuration manager', rows['payday']['blocked'])
        admin.write({'group_ids': [Command.link(self.env.ref('hr_attendance.group_hr_attendance_officer').id),
                                    Command.link(self.env.ref('pb_hr_payroll_formula.group_formula_user').id)]})
        review = service.review_settings()
        for row in review['rows']:
            self.assertTrue(row['blocked'], row)
            self.assertTrue(row['link']['action'], row)
        admin.write({'group_ids': [Command.link(self.env.ref('hr_attendance.group_hr_attendance_manager').id),
                                    Command.link(self.env.ref('pb_hr_payroll_formula.group_formula_manager').id)]})
        for row in service.review_settings()['rows']:
            self.assertFalse(row['blocked'], row)
            self.assertTrue(row['link']['action'], row)

    def test_legacy_leave_requires_the_owning_publish_permission(self):
        pack = self.pack('ap_27')
        self.company._lp_unadopt()
        if not self.company._lp_legacy_workflow():
            self.env['hr.leave']._approval_seed_default(self.company)
        target = route('manager') if pack.current(self.company) != route('manager') else route('manager', 'manager2')
        answer = self.confirm(pack, target)
        matrix = self.service.env['pb.approval.matrix']
        with patch.object(type(matrix), '_can_publish', return_value=False):
            row = self.service.review_settings()['rows'][0]
            self.assertIn('permission to set up and publish', row['blocked'])
            self.assertEqual(row['link']['action'], 'pb_approval_config.action_pb_approval_matrix')
            with self.assertRaises(UserError):
                self.change('apply', answer)
        with patch.object(type(matrix), '_can_config', return_value=False):
            row = self.service.review_settings()['rows'][0]
            self.assertTrue(row['blocked'])
            self.assertFalse(row['link']['action'])

    def test_unreadable_settings_give_the_precise_admin_reason_and_fix_link(self):
        pay = self.pack('py_02')
        late = self.pack('wf_07')
        leave = self.pack('ap_27')
        self.prior_answer(pay, {'rule': 'fixed', 'day': 23})
        self.confirm(late, bands(band(hours=.5)))
        self.company._lp_unadopt()
        empty_policy = self.service.env['pb.attendance.policy']
        empty_binding = self.service.env['biz.approval.binding']
        with patch.object(type(late.studio), '_rules_state', return_value=('advanced', empty_policy, empty_policy)), patch.object(
                type(leave), '_route', return_value=empty_binding):
            self.confirm(leave, route('manager'))
            rows = {row['pack']: row for row in self.service.review_settings()['rows']}
            for name in ('payday', 'late', 'leave_approval'):
                row = rows[name]
                self.assertTrue(row['blocked'], row)
                self.assertEqual(row['issue'], row['blocked'])
                self.assertNotIn(('', row['blocked']), row['before_lines'])
            self.assertIn('no draft pay scheme', rows['payday']['blocked'])
            self.assertIn('more than one set of rules', rows['late']['blocked'])
            self.assertIn(self.env.ref('pb_approval_config.action_pb_approval_matrix').name, rows['leave_approval']['blocked'])
            self.assertEqual(rows['leave_approval']['link']['action'], 'pb_approval_config.action_pb_approval_matrix')

    def test_returned_review_token_allows_immediate_undo_and_resave(self):
        pack = self.pack('py_02')
        self.scheme('Monthly')
        pack.apply({'rule': 'fixed', 'day': 21}, self.company)
        answer = self.confirm(pack, {'rule': 'fixed', 'day': 29})
        initial = self.service.review_settings(check_id=answer.id)
        saved = self.service.change_review(initial['token'], 'apply', answer.id)
        self.assertTrue(saved['rows'][0]['can_undo'])
        # The next browser RPC has a fresh ORM cache, including JSONB values.
        self.env.invalidate_all()
        undone = self.service.change_review(saved['token'], 'undo', answer.id)
        self.assertEqual(undone['rows'][0]['kind'], 'draft')
        self.assertEqual(pack.current(self.company), {'rule': 'fixed', 'day': 21})
        self.env.invalidate_all()
        saved_again = self.service.change_review(undone['token'], 'apply', answer.id)
        self.assertEqual(saved_again['rows'][0]['kind'], 'updated')
        self.assertEqual(pack.current(self.company), {'rule': 'fixed', 'day': 29})
        self.env.invalidate_all()
        undone_again = self.service.change_review(saved_again['token'], 'undo', answer.id)
        self.env.invalidate_all()
        batch = self.service.change_review(undone_again['token'], 'update', value=[answer.id])
        self.assertEqual(batch['batch_summary'], {'saved': 1, 'not_saved': 0})
        self.env.invalidate_all()
        final = self.service.change_review(batch['token'], 'undo', answer.id)
        self.assertEqual(final['rows'][0]['kind'], 'draft')
        self.assertEqual(pack.current(self.company), {'rule': 'fixed', 'day': 21})

    def test_review_token_is_independent_of_json_object_key_order(self):
        pack = self.pack('py_02')
        self.scheme('Monthly')
        pack.apply({'rule': 'last_working'}, self.company)
        self.confirm(pack, {'rule': 'fixed', 'day': 29})
        lines, _ = self.service._review_lines(self.plan)
        token = self.service._review_token(self.plan, lines)
        row = lines[0][0]
        row['value'] = dict(reversed(list(row['value'].items())))
        self.assertEqual(token, self.service._review_token(self.plan, lines))
        row['value']['day'] = 28
        self.assertNotEqual(token, self.service._review_token(self.plan, lines))

    def test_blocked_draft_clears_an_earlier_failure(self):
        pack = self.pack('py_02')
        self.scheme('Monthly')
        pack.apply({'rule': 'last_working'}, self.company)
        answer = self.confirm(pack, {'rule': 'fixed', 'day': 23})
        with patch.object(type(pack), '_save', side_effect=UserError('An earlier save failed.')):
            result = self.service.change_review(self.service.review_settings()['token'], 'update', value=[answer.id])
        self.assertTrue(result['rows'][0]['save_failed'])
        blocker = 'Finish the current pay setup first.'
        with patch.object(type(pack), 'blocked', return_value=blocker):
            review = self.service.review_settings()
            self.assertEqual(review['rows'][0]['issue'], blocker)
            self.assertFalse(review['rows'][0]['save_failed'])
            result = self.service.change_review(review['token'], 'update', value=[answer.id])
            self.assertEqual(result['batch_skipped'][0]['reason'], blocker)
            self.assertFalse(result['rows'][0]['save_failed'])
        row = self.service.review_settings()['rows'][0]
        self.assertFalse(row['blocked'])
        self.assertFalse(row['save_failed'])
        self.assertFalse(row['issue'])
