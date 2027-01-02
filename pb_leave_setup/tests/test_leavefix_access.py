"""LEAVEFIX Part A (ruling A15): an HR manager changes leave policies like a
Time Off administrator, and gains nothing else."""
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'pb_leave_policy_studio')
class TestLeavefixAccess(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.studio = cls.env['pb.leave.policy.studio']
        cls.Policy = cls.env['pb.leave.policy.edition']
        cls.today = fields.Date.today()
        cls.start = cls.today + timedelta(days=60)
        cls.country = cls.env.ref('base.in')
        annual = {'category': 'annual', 'name': 'DEMO Annual leave', 'quantity': 20,
                  'counting': 'working', 'limit_period': 'year', 'pay_treatment': 'paid',
                  'pay_funding': 'employer'}
        cls.live = cls.Policy.create({
            'name': 'DEMO HR manager policy', 'code': 'DEMO-LFX', 'country_id': cls.country.id,
            'effective_from': cls.today - timedelta(days=3), 'source_reference': 'DEMO Handbook',
            'rule_ids': [Command.create(annual)]})
        cls.live.action_publish()
        cls.hr_manager = new_test_user(cls.env, login='DEMO_lfx_hr_manager',
                                       groups='base.group_user,hr.group_hr_manager')
        cls.reader = new_test_user(cls.env, login='DEMO_lfx_reader', groups='base.group_user')
        cls.other_company = cls.env['res.company'].create({'name': 'DEMO Other policy company'})
        cls.other = cls.Policy.create({
            'name': 'DEMO Other company policy', 'code': 'DEMO-LFX-OTHER', 'country_id': cls.country.id,
            'company_id': cls.other_company.id, 'effective_from': cls.today - timedelta(days=3),
            'source_reference': 'DEMO Handbook', 'rule_ids': [Command.create(annual)]})
        cls.other.action_publish()
        cls.other_draft = cls.other.copy({'effective_from': cls.start})

    def test_a1_hr_manager_is_not_a_time_off_administrator(self):
        self.assertTrue(self.hr_manager.has_group('hr.group_hr_manager'))
        self.assertFalse(self.hr_manager.has_group('hr_holidays.group_hr_holidays_manager'))
        home = self.studio.with_user(self.hr_manager).home()
        self.assertTrue(home['can_manage'])
        self.assertFalse(home['can_operate'])
        board = self.env['pb.leave.setup'].with_user(self.hr_manager).get_board()
        self.assertTrue(board['manage_policies'])

    def test_a2_hr_manager_runs_the_whole_studio(self):
        studio = self.studio.with_user(self.hr_manager)
        data = studio.blank()
        vals, kinds = data['edition'], data['kinds']
        vals.update(name='DEMO HR manager new policy', country_id=self.country.id,
                    effective_from=str(self.start), source_reference='DEMO Handbook')
        result = studio.save(False, vals, kinds)
        policy = self.Policy.browse(result['edition']['id'])
        self.assertEqual(policy.state, 'draft')
        self.assertFalse(result['readonly'])
        sick = dict(category='wellness', quantity=3, pay_treatment='unpaid', pay_funding='none')
        for step_values, step_kinds in (
            ({'annual_days': 18, 'joiner_proration': 'daily'}, kinds),
            ({'carry_cap': 5}, kinds),
            ({'exit_cashout_cap': 30, 'exit_proration': 'half_month'}, kinds),
            ({}, kinds + [sick]),
            ({'overtime_policy_enabled': True, 'overtime_monthly_limit': 30, 'overtime_annual_limit': 200}, kinds + [sick]),
            ({'workflow_mode': 'email_form', 'interpretation_notes': 'DEMO note'}, kinds + [sick]),
        ):
            vals.update(step_values)
            reply = studio.save(policy.id, vals, step_kinds)
            self.assertNotIn('ok', reply, reply)
        self.assertEqual((policy.annual_days, policy.carry_cap, policy.exit_cashout_cap), (18, 5, 30))
        self.assertEqual(sorted(policy.rule_ids.mapped('category')), ['annual', 'wellness'])
        self.assertTrue(studio.publish(policy.id)['ok'])
        self.assertEqual(policy.state, 'published')
        self.assertEqual(policy.published_by, self.hr_manager)

    def test_a3_hr_manager_changes_ends_and_deletes(self):
        studio = self.studio.with_user(self.hr_manager)
        change = studio.start_change(self.live.id, self.start)
        self.assertTrue(change['ok'])
        draft = self.Policy.browse(change['id'])
        self.assertEqual(draft.state, 'draft')
        self.assertTrue(studio.publish(draft.id)['ok'])
        self.assertEqual(self.live.effective_to, self.start - timedelta(days=1))
        self.assertEqual(draft.state, 'published')
        self.assertTrue(studio.set_end(self.live.id, self.today)['readonly'])
        self.assertEqual(self.live.effective_to, self.today)
        again = studio.start_change(self.live.id, self.today + timedelta(days=10))
        self.assertTrue(again['ok'])
        spare = self.Policy.browse(again['id'])
        self.assertTrue(studio.delete_draft(spare.id)['ok'])
        self.assertFalse(spare.exists())

    def test_a4_direct_model_calls_follow_the_same_gate(self):
        Policy = self.Policy.with_user(self.hr_manager)
        draft = Policy.browse(self.live.id).action_new_edition()
        draft = Policy.browse(draft['res_id'])
        draft.rule_ids[:1].write({'quantity': 21})
        self.env['pb.leave.policy.rule'].with_user(self.hr_manager).create({
            'name': 'DEMO Sick', 'edition_id': draft.id, 'category': 'wellness',
            'pay_treatment': 'paid', 'pay_funding': 'employer'})
        draft.rule_ids.filtered(lambda r: r.category == 'wellness').unlink()
        draft.unlink()
        self.assertFalse(draft.exists())

    def test_a5_hr_manager_gains_nothing_else(self):
        employee = self.env['hr.employee'].create({'name': 'DEMO LFX person', 'pb_leave_policy_id': self.live.id})
        leave_type = self.env['hr.leave.type'].create({
            'name': 'DEMO LFX annual', 'requires_allocation': True,
            'allocation_validation_type': 'no_validation', 'pb_policy_category': 'annual'})
        policy = self.live.with_user(self.hr_manager)
        for method, args in (
            ('post_annual_credit', (employee.id, leave_type.id, self.today.year, '2020-01-01')),
            ('post_opening_balance', (employee.id, leave_type.id, self.today, 5, 0, 0, 'DEMO ref')),
            ('post_rollover', (employee.id, leave_type.id, self.today.year, 'DEMO ref')),
            ('assess_exit', (employee.id, leave_type.id, self.today, '2020-01-01', 1000)),
        ):
            with self.subTest(method=method), self.assertRaises(AccessError):
                getattr(policy, method)(*args)
        operation = self.env['pb.leave.policy.operation'].create({
            'edition_id': self.live.id, 'employee_id': employee.id, 'leave_type_id': leave_type.id})
        with self.assertRaises(AccessError):
            operation.with_user(self.hr_manager).action_execute()
        with self.assertRaises(AccessError):
            self.env['pb.leave.policy.operation'].with_user(self.hr_manager).create({
                'edition_id': self.live.id, 'employee_id': employee.id, 'leave_type_id': leave_type.id})
        restricted = ['pb_policy_eligibility_verified', 'pb_policy_medical_ref', 'pb_policy_exception_ref',
                      'pb_policy_exception_authority', 'pb_policy_exception_by', 'pb_policy_exception_at']
        Leave = self.env['hr.leave'].with_user(self.hr_manager)
        for name in restricted:
            for operation_name in ('read', 'write'):
                with self.subTest(field=name, op=operation_name), self.assertRaises(AccessError):
                    Leave._check_field_access(Leave._fields[name], operation_name)

    def test_a6_plain_user_still_refused_and_sees_live_only(self):
        draft = self.live.copy({'effective_from': self.start})
        studio = self.studio.with_user(self.reader)
        home = studio.home()
        self.assertFalse(home['can_manage'])
        self.assertFalse(home['can_operate'])
        self.assertNotIn(draft.id, [r['id'] for r in home['policies']])
        self.assertTrue(studio.load(self.live.id)['readonly'])
        vals = studio.load(self.live.id)['edition']
        for method, args in (('blank', ()), ('save', (draft.id, vals, [])), ('start_change', (self.live.id, self.start)),
                             ('publish', (draft.id,)), ('set_end', (self.live.id, self.today)),
                             ('delete_draft', (draft.id,))):
            with self.subTest(method=method), self.assertRaises(AccessError):
                getattr(studio, method)(*args)
        with self.assertRaises(AccessError):
            self.Policy.with_user(self.reader).create({
                'name': 'DEMO refused', 'country_id': self.country.id, 'effective_from': self.start,
                'source_reference': 'DEMO'})
        with self.assertRaises(AccessError):
            self.live.with_user(self.reader).write({'effective_to': self.start})
        self.assertFalse(self.env['pb.leave.setup'].with_user(self.reader).get_board().get('manage_policies'))

    def test_a7_other_company_stays_invisible(self):
        studio = self.studio.with_user(self.hr_manager)
        ids = {r['id'] for r in studio.home()['policies']} | {r['id'] for r in studio.home()['ended_policies']}
        self.assertNotIn(self.other.id, ids)
        self.assertNotIn(self.other_draft.id, ids)
        for record in (self.other, self.other_draft):
            with self.assertRaises(AccessError):
                studio.load(record.id)
        self.assertFalse(self.Policy.with_user(self.hr_manager).search([('company_id', '=', self.other_company.id)]))
