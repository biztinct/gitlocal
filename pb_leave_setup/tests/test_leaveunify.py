# -*- coding: utf-8 -*-
"""LEAVEUNIFY — rules and requests on Leave set-up.

1. An "only when" rule with no answer chosen is refused at publish, and on a
   route already published it asks instead of skipping (nobody is ever
   approved with nobody asked).
2. A request approved with nobody asked is never carried out; "Send it
   again" sends it to today's route, keeping its history.
3. A request people approved but that was never recorded (the policy asked
   for an email and a form): "Record it" records it in the approver's name.
4. How people ask, per leave policy, changed in place from a date; requests
   still waiting follow the new version.
5. Gates: only a Time off administrator fixes requests; only an HR manager
   or leave administrator changes how people ask.
"""
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.biz_approval_workflow.models import definition as D

from .test_leavesetup_p1 import LeaveSetupCase
from odoo.addons.biz_approval_workflow.models.guard import engine_writes


@tagged('post_install', '-at_install', 'leavesetup', 'leaveunify')
class TestLeaveUnify(LeaveSetupCase):

    # ============================================================ helpers
    def fac(self, user=None):
        return self.env['pb.leave.setup'].with_user(
            user or self.admin).with_company(self.company)

    def publish(self, definition, confirm_errors=False):
        Version = self.env['biz.approval.workflow.version']
        engine = self.env['biz.approval.engine']
        workflow = self.legacy
        draft = Version.create({
            'workflow_id': workflow.id,
            'revision': max(workflow.version_ids.mapped('revision')) + 1,
            'status': 'draft', 'definition': definition})
        checks = engine.with_context(
            approval_skip_coverage=True).validate_for_publish(draft.id)
        if confirm_errors:
            return draft, checks
        self.assertFalse(checks['errors'], checks['errors'])
        engine.publish(draft.id, draft.draft_revision, None, 'DEMO',
                       [w['code'] for w in checks['warnings']])
        workflow.invalidate_recordset()
        return draft, checks

    def broken_route(self):
        """The defect seen live: one manager step whose rule has no answer."""
        seeded = D.normalise(self.legacy.published_version_id.definition)
        never = dict(seeded['steps'][0], condition={
            'fact': 'validation_type', 'op': 'eq', 'value': ''})
        return dict(seeded, steps=[never])

    def policy(self, mode='email_form', start=None, **values):
        vn = self.env.ref('base.vn')
        self.__class__.serial += 1
        edition = self.env['pb.leave.policy.edition'].with_company(
            self.company).create(dict({
                'name': 'DEMO LU policy', 'code': 'DEMO-LU-%s' % self.serial,
                'company_id': self.company.id, 'country_id': vn.id,
                'effective_from': start or '2026-01-01',
                'source_reference': 'DEMO Handbook',
                'workflow_mode': mode, 'notice_from_days': 10,
                'workflow_authority_ref': 'DEMO owner approval'}, **values))
        self.env['pb.leave.policy.rule'].with_company(self.company).create({
            'name': 'DEMO annual', 'edition_id': edition.id,
            'category': 'annual', 'quantity': 20, 'counting': 'working',
            'limit_period': 'year', 'pay_treatment': 'paid',
            'pay_funding': 'employer'})
        edition.action_publish()
        self.e_staff.write({'pb_leave_policy_id': edition.id,
                            'pb_policy_full_time_confirmed': True})
        return edition

    def annual_kind(self, validation='manager'):
        return self.kind(validation, pb_policy_category='annual',
                         pb_policy_country_id=self.env.ref('base.vn').id)

    # ================================================================= 1
    def test_01_a_rule_with_no_answer_is_refused_and_never_skips(self):
        draft, checks = self.publish(self.broken_route(), confirm_errors=True)
        self.assertIn('condition_never_true',
                      {e['code'] for e in checks['errors']})
        self.assertTrue(D.condition_never_true(
            {'fact': 'validation_type', 'op': 'eq', 'value': ''}))
        self.assertTrue(D.condition_never_true(
            {'fact': 'validation_type', 'op': 'in', 'value': []}))
        self.assertFalse(D.condition_never_true(
            {'fact': 'validation_type', 'op': 'in', 'value': ['both']}))
        self.assertFalse(D.condition_never_true(
            {'fact': 'is_unpaid', 'op': 'eq', 'value': False}))
        # a route published before the check: the step asks (fail safe)
        engine = self.env['biz.approval.engine']
        step = self.broken_route()['steps'][0]
        included, reason = engine._step_included(
            D.normalise(self.broken_route()), step, {'facts': {}})
        self.assertTrue(included)
        self.assertIn('always asks', reason)

    # ================================================================= 2
    def test_02_approved_with_nobody_asked_is_sent_again(self):
        kind = self.kind('manager')
        leave = self.leave(kind)
        request = self.request(leave)
        # make it look the way the live defect left it: the step left out
        # because its rule had no answer, the request "approved", nobody asked
        version = request.version_id.sudo()
        broken = self.broken_route()
        broken['steps'][0]['key'] = request.step_ids[:1].key
        self.env.cr.execute(
            'UPDATE biz_approval_workflow_version SET definition = %s '
            'WHERE id = %s', [__import__('json').dumps(broken), version.id])
        version.invalidate_recordset()
        with engine_writes():   # a fixture, made directly
            request.step_ids.sudo().write({'included': False, 'status': 'skipped'})
            request.seat_ids.sudo().write({'status': 'closed'})
            request.sudo().write({'state': 'approved'})
        engine = self.env['biz.approval.engine']
        self.assertTrue(engine._nobody_asked(request))
        self.assertFalse(engine.sudo()._run_apply(request))
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'confirm', 'never recorded with nobody asked')
        self.assertIn('Nobody was asked', request.block_reason)
        # the page lists it, with "Send it again"
        rows = self.fac().get_attention()['rows']
        row = next(r for r in rows if r['leave_id'] == leave.id)
        self.assertEqual(row['fix'], 'resend')
        self.assertEqual(row['action'], 'Send it again')
        # a plain officer may read the page but not press the button
        with self.assertRaises(AccessError):
            self.fac(self.officer).fix_request(row['key'])
        # restore the real route, then send it again
        self.env.cr.execute(
            'UPDATE biz_approval_workflow_version SET definition = %s '
            'WHERE id = %s', [__import__('json').dumps(
                D.normalise(self.legacy.published_version_id.definition)),
                version.id])
        version.invalidate_recordset()
        after = self.fac().fix_request(row['key'])
        self.assertFalse([r for r in after['rows'] if r['leave_id'] == leave.id])
        request.invalidate_recordset()
        self.assertEqual(request.state, 'cancelled')
        fresh = self.request(leave)
        self.assertNotEqual(fresh, request)
        self.assertEqual(fresh.state, 'pending')
        self.assertTrue(fresh.step_ids.filtered(
            lambda s: s.status == 'active').seat_ids.filtered(
            lambda s: s.acting_user_id == self.boss))
        # the manager approves, and only then it is recorded
        leave.with_user(self.boss).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')
        # a request somebody already approved is never "sent again"
        with self.assertRaises(UserError):
            engine.restart(fresh.id)

    # ================================================================= 3
    def test_03_approved_but_not_recorded_is_recorded_by_the_approver(self):
        self.policy('email_form')
        kind = self.annual_kind('manager')
        leave = self.leave(kind)
        request = self.request(leave)
        leave.with_user(self.boss).action_approve()
        request.invalidate_recordset()
        leave.invalidate_recordset()
        self.assertEqual(request.state, 'approved')
        self.assertEqual(leave.state, 'confirm')
        rows = self.fac().get_attention()['rows']
        row = next(r for r in rows if r['leave_id'] == leave.id)
        self.assertEqual((row['fix'], row['action']), ('record', 'Record it'))
        self.assertEqual(row['approved_by'], [self.boss.name])
        self.assertIn("manager's email and the signed leave form", row['why'])
        self.assertNotIn('not allowed', row['why'])
        self.assertIn('kept as the proof', row['after'])
        board = self.fac().get_set_up()
        self.assertEqual(board['steps']['rules']['state'], 'warn')
        self.assertIn('stuck', {c['key'] for c in board['checks']})
        self.fac().fix_request(row['key'])
        leave.invalidate_recordset()
        request.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')
        self.assertEqual(request.state, 'applied')
        self.assertIn(self.boss.name, leave.sudo().pb_policy_evidence_ref)
        self.assertIn(self.admin.name, leave.sudo().pb_policy_evidence_ref)
        self.assertEqual(self.fac().get_set_up()['steps']['rules']['state'],
                         'done')
        # the same key twice does nothing twice
        with self.assertRaises(UserError):
            self.fac().fix_request(row['key'])

    # ================================================================= 4
    def test_earlier_pending_and_later_submission_keep_original_rules(self):
        original = self.policy()
        kind = self.annual_kind('both')
        leave = self.leave(kind)
        setup = self.fac()
        date = str(self.monday(5))
        setup.set_policy_asking(original.id, True, date, 'DEMO HR')
        with self.assertRaises(AccessError):
            self.fac(self.officer).set_online_before(self.company.id, date, False)
        with self.assertRaises(AccessError):
            setup.set_online_before(self.company.id + 1, date, False)
        with self.assertRaises(UserError):
            setup.set_online_before(self.company.id, str(self.monday(4)), False)
        setup.set_online_before(self.company.id, date, False)
        with self.assertRaisesRegex(UserError, 'signed leave form'):
            leave.sudo()._pb_validate_policy()
        leave.sudo()._pb_validate_policy(preview=True)
        leave.with_user(self.boss).action_approve()
        self.assertEqual(self.request(leave).state, 'pending')
        leave.with_user(self.hr).action_approve()
        self.assertEqual(self.request(leave).state, 'applied')
        self.assertEqual(leave.sudo().pb_policy_rule_id.edition_id, original)
        self.assertFalse(leave.sudo().pb_policy_evidence_ref)
        one = self.leave(self.annual_kind(), weeks=2)
        one.with_user(self.boss).action_approve()
        self.assertEqual(self.request(one).state, 'applied')
        setup.set_online_before(self.company.id, False, date)
        self.assertEqual(one.state, 'validate')
        self.assertFalse(setup.get_asking()['earlier'])

    def test_earlier_online_still_requires_eligibility(self):
        original = self.policy()
        setup = self.fac()
        date = str(self.monday(3))
        setup.set_policy_asking(original.id, True, date, 'DEMO HR')
        setup.set_online_before(self.company.id, date, False)
        leave = self.leave(self.annual_kind())
        self.e_staff.pb_policy_full_time_confirmed = False
        leave.with_user(self.boss).action_approve()
        self.assertIn('full-time', self.request(leave).block_reason)
        self.assertFalse(leave.sudo().pb_policy_evidence_ref)

    def test_04_how_people_ask_changes_in_place_from_a_date(self):
        policy = self.policy('email_form')
        kind = self.annual_kind('manager')
        # waiting, starting in two weeks (after the change starts)
        later = self.leave(kind, weeks=3)
        data = self.fac().get_asking()
        row = next(r for r in data['policies'] if r['id'] == policy.id)
        self.assertEqual((row['online'], row['live'], row['people']),
                         (False, True, 1))
        self.assertTrue(data['can_change'])
        start = fields.Date.today() + timedelta(days=7)
        # refusals in plain words, nothing written
        with self.assertRaisesRegex(UserError, 'Say who agreed'):
            self.fac().set_policy_asking(policy.id, True, start, '  ')
        with self.assertRaisesRegex(UserError, 'tomorrow or a later day'):
            self.fac().set_policy_asking(policy.id, True,
                                         fields.Date.today(), 'DEMO HR head')
        with self.assertRaises(AccessError):
            self.fac(self.officer).set_policy_asking(
                policy.id, True, start, 'DEMO HR head')
        policy.invalidate_recordset()
        self.assertFalse(policy.effective_to)
        out = self.fac().set_policy_asking(policy.id, True, start,
                                           'DEMO HR head, by email')
        policy.invalidate_recordset()
        self.assertEqual(policy.effective_to, start - timedelta(days=1))
        self.assertEqual(policy.workflow_mode, 'email_form', 'never rewritten')
        fresh = self.env['pb.leave.policy.edition'].search([
            ('code', '=', policy.code), ('effective_from', '=', start)])
        self.assertEqual((fresh.state, fresh.workflow_mode,
                          fresh.workflow_authority_ref),
                         ('published', 'portal', 'DEMO HR head, by email'))
        self.assertEqual(len(fresh.rule_ids), len(policy.rule_ids))
        rows = {r['id']: r for r in out['policies']}
        self.assertTrue(rows[fresh.id]['online'])
        self.assertFalse(rows[fresh.id]['live'])
        # the waiting request now follows the new version's rules, so the
        # manager's yes records it: no email, no form, no notice
        later.invalidate_recordset()
        self.assertEqual(later.sudo().pb_policy_rule_id.edition_id, fresh)
        later.with_user(self.boss).action_approve()
        later.invalidate_recordset()
        self.assertEqual(later.state, 'validate')
        # the rail says so once it is in force; today it still uses paper
        self.assertEqual(
            self.fac().get_set_up()['steps']['rules']['line'],
            '1 policy uses email and form')
