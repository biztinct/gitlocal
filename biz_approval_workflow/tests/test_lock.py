# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""APPROVAL-LOCK — a request, its steps, its seats, its decisions and its
history change only through the engine.

The fault (December 2026): every internal login held write and create on
requests, steps and seats and create on decisions and events, so a person not
on the route could write themselves into somebody's seat, or simply set a
request to approved, over plain RPC. These cases try every door a client has
— write, create, unlink, copy, web_save, load, one2many commands, ``sudo()``,
a system administrator — and then prove the real flow still runs, as the real
people.
"""

from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import JsonRpcException

from odoo.addons.biz_approval_workflow.models.guard import (
    engine_writes, engine_writing)

from .common import ApprovalCase, build, people_step

PASSWORD = 'approval-lock-probe-2026'


class LockCase(ApprovalCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.sysadmin = cls._user(
            'aw_sysadmin', 'Sam System',
            groups=['base.group_user', 'base.group_system'])
        cls.hr_manager = cls._user(
            'aw_hr_manager', 'Hana HR',
            groups=['base.group_user', 'hr.group_hr_manager'])

    def setUp(self):
        super().setUp()
        self.flow, self.version = self.workflow(
            build([people_step('s1', [self.alice.id]),
                   people_step('s2', [self.bob.id])]), name='Locked')
        self.bind(self.flow)
        self.record = self.ask()
        self.request = self.reload(self.submit(self.record)['id'])
        self.step = self.request.step_ids.filtered(lambda s: s.key == 's1')
        self.seat = self.step.seat_ids
        self.everyone = (self.preparer, self.alice, self.bob, self.dave,
                         self.hr_manager, self.admin_user, self.sysadmin)


@tagged('post_install', '-at_install', 'approval_lock')
class TestApprovalLock(LockCase):

    def test_lock_01_nobody_rewrites_a_request_a_step_or_a_seat(self):
        for user in self.everyone:
            for env_of in (lambda r: r.with_user(user),
                           lambda r: r.with_user(user).sudo()):
                with self.subTest(user=user.login):
                    with self.assertRaises(AccessError):
                        env_of(self.request).write({'state': 'approved'})
                    with self.assertRaises(AccessError):
                        env_of(self.seat).write({'acting_user_id': user.id})
                    with self.assertRaises(AccessError):
                        env_of(self.step).write({'status': 'done'})
                    with self.assertRaises(AccessError):
                        env_of(self.request).write({'seat_ids': [
                            (1, self.seat.id, {'acting_user_id': user.id})]})
                    with self.assertRaises(AccessError):
                        env_of(self.request).write({'step_ids': [
                            (0, 0, {'key': 'x', 'status': 'done'})]})
                    with self.assertRaises(AccessError):
                        env_of(self.seat).web_save(
                            {'acting_user_id': user.id}, {})
        # the superuser itself, outside the engine, is refused as well
        with self.assertRaises(AccessError):
            self.request.sudo().write({'state': 'applied'})
        self.request.invalidate_recordset()
        self.assertEqual(self.request.state, 'pending')
        self.assertEqual(self.seat.acting_user_id, self.alice)

    def test_lock_02_nothing_is_created_copied_or_deleted_directly(self):
        Step = self.env['biz.approval.request.step']
        Seat = self.env['biz.approval.request.seat']
        Decision = self.env['biz.approval.decision']
        Event = self.env['biz.approval.event']
        for user in self.everyone + (self.env.user,):
            with self.subTest(user=user.login):
                with self.assertRaises(AccessError):
                    self.Request.with_user(user).sudo().create({
                        'title': 'Forged', 'process_id': self.process.id,
                        'company_id': self.company.id,
                        'res_model': self.record._name,
                        'res_id': self.record.id, 'state': 'approved'})
                with self.assertRaises(AccessError):
                    Step.with_user(user).sudo().create({
                        'request_id': self.request.id, 'key': 'extra'})
                with self.assertRaises(AccessError):
                    Seat.with_user(user).sudo().create({
                        'step_id': self.step.id, 'key': 'u%s' % user.id,
                        'user_id': user.id, 'acting_user_id': user.id})
                with self.assertRaises(AccessError):
                    Decision.with_user(user).sudo().create({
                        'request_id': self.request.id, 'step_key': 's1',
                        'action': 'approve'})
                with self.assertRaises(AccessError):
                    Event.with_user(user).sudo().create({
                        'kind': 'decided', 'summary': 'Alice approved it',
                        'request_id': self.request.id})
                with self.assertRaises(AccessError):
                    self.seat.with_user(user).sudo().copy(
                        {'key': 'u%s' % user.id, 'acting_user_id': user.id})
                for rec in (self.seat, self.step, self.request):
                    with self.assertRaises(AccessError):
                        rec.with_user(user).sudo().unlink()
        # an import (load) reports the refusal and makes nothing
        before = Seat.sudo().search_count([])
        result = Seat.with_user(self.dave).load(
            ['step_id/.id', 'key', 'acting_user_id/.id'],
            [[str(self.step.id), 'udave', str(self.dave.id)]])
        self.assertFalse([i for i in result.get('ids') or [] if i])
        self.assertTrue(result.get('messages'))
        self.assertEqual(Seat.sudo().search_count([]), before)
        self.assertEqual(len(self.step.seat_ids), 1)

    def test_lock_03_a_forged_seat_changes_nothing_for_the_real_approver(self):
        with self.assertRaises(AccessError):
            self.seat.with_user(self.dave).write(
                {'acting_user_id': self.dave.id})
        with self.assertRaises(AccessError):
            self.decide(self.request, self.dave, 's1')
        # the stranger still cannot even find the request
        self.assertFalse(self.Request.with_user(self.dave).search(
            [('id', '=', self.request.id)]))
        self.decide(self.request, self.alice, 's1')
        self.assertEqual(self.request.state, 'pending')
        self.assertEqual(self.request.current_step_key, 's2')
        self.decide(self.request, self.bob, 's2')
        self.assertEqual(self.request.state, 'applied')
        self.assertEqual(self.record.state, 'done')
        decisions = self.request.decision_ids.sorted('id')
        self.assertEqual(decisions.mapped('user_id'), self.alice | self.bob)

    def test_lock_04_the_trail_keeps_the_real_names(self):
        sent = self.env['biz.approval.event'].search([
            ('request_id', '=', self.request.id), ('kind', '=', 'submitted')])
        self.assertEqual(sent.user_id, self.preparer)
        # any server code may still write a history line, in the person's
        # own name, through the one private door
        row = self.env['biz.approval.event'].with_user(self.dave)._log(
            'setting_changed', 'Dave changed a setting', company=self.company)
        self.assertEqual(row.sudo().user_id, self.dave)
        self.assertFalse(engine_writing(), 'the guard closes after the door')

    def test_lock_05_the_engine_and_a_fixture_may_still_write(self):
        with engine_writes():
            self.request.write({'return_note': 'fixture'})
        self.assertEqual(self.request.return_note, 'fixture')
        self.assertFalse(engine_writing())
        # the discussion stays open to the people who may write to it
        self.request.message_subscribe(partner_ids=self.dave.partner_id.ids)

    def test_lock_06_send_back_withdraw_move_and_late_still_work(self):
        # send back, then send in again
        self.decide(self.request, self.alice, 's1', 'return',
                    reason='Change the amount')
        self.assertEqual(self.request.state, 'returned')
        self.assertEqual(self.record.state, 'returned')
        again = self.reload(self.submit(self.record)['id'])
        self.assertEqual(again.attempt, 2)
        # move a waiting seat, as whoever looks after approvals
        seat = again.seat_ids.filtered(lambda s: s.step_id.key == 's1')
        self.engine.with_user(self.admin_user).reassign(
            again.id, seat.key, self.carol.id, 'Alice is away')
        self.assertIn(self.carol, again.seat_ids.filtered(
            lambda s: s.status == 'open').acting_user_id)
        moved = again.decision_ids.filtered(lambda d: d.action == 'reassign')
        self.assertEqual(moved.user_id, self.admin_user)
        # late: reminded and escalated by the job
        step = again.step_ids.filtered(lambda s: s.key == 's1')
        with engine_writes():
            step.write({'due_at': fields.Datetime.now() - timedelta(days=5)})
        self.engine.escalate_cron()
        self.assertTrue(step.reminded_at and step.escalated_at)
        # withdraw, by the person who sent it in
        self.engine.with_user(self.preparer).cancel(again.id, 'Not needed')
        self.assertEqual(again.state, 'cancelled')

    def test_lock_07_only_admins_move_a_request_to_a_new_route(self):
        with self.assertRaises(AccessError):
            self.engine.with_user(self.preparer).move_to_published(
                self.request.id, self.version.id)


@tagged('post_install', '-at_install', 'approval_lock')
class TestOtherRequestLock(LockCase):

    def test_generic_01_own_draft_yes_somebody_elses_no(self):
        draft = self.ask(name='My draft')
        draft.with_user(self.preparer).write({'name': 'My better draft'})
        self.assertEqual(draft.name, 'My better draft')
        with self.assertRaises(AccessError):
            draft.with_user(self.dave).write({'name': 'Dave was here'})
        with self.assertRaises(AccessError):
            self.engine.with_user(self.dave).submit(draft.with_user(self.dave))
        self.assertEqual(draft.state, 'draft')

    def test_generic_02_the_result_is_the_engines_alone(self):
        draft = self.ask(name='Result')
        for rec in (draft.with_user(self.preparer), draft.with_user(
                self.sysadmin), draft.sudo()):
            with self.assertRaises(UserError):
                rec.write({'state': 'done'})
            with self.assertRaises(UserError):
                rec.write({'decided_on': fields.Datetime.now()})
        made = self.Generic.with_user(self.preparer).create({
            'name': 'Born approved?', 'company_id': self.company.id,
            'state': 'done', 'decided_on': fields.Datetime.now()})
        self.assertEqual(made.state, 'draft')
        self.assertFalse(made.decided_on)
        made = self.Generic.sudo().create({
            'name': 'Born approved, as the system?',
            'company_id': self.company.id, 'state': 'done'})
        self.assertEqual(made.state, 'draft')
        # the engine still moves it, through the route
        self.assertEqual(self.record.state, 'pending')
        self.decide(self.request, self.alice, 's1')
        self.decide(self.request, self.bob, 's2')
        self.assertEqual(self.record.state, 'done')
        self.assertTrue(self.record.decided_on)


@tagged('post_install', '-at_install', 'approval_lock')
class TestHandoverLock(LockCase):

    def _vals(self, principal, delegate, **extra):
        today = fields.Date.context_today(self.env['biz.approval.delegation'])
        vals = {'company_id': self.company.id,
                'principal_user_id': principal.id,
                'delegate_user_id': delegate.id,
                'date_from': today, 'date_to': today + timedelta(days=5),
                'reason': 'Away'}
        vals.update(extra)
        return vals

    def test_handover_01_nobody_takes_somebody_elses_authority(self):
        Del = self.env['biz.approval.delegation']
        with self.assertRaises(AccessError):
            Del.with_user(self.dave).create(self._vals(self.alice, self.dave))
        own = Del.with_user(self.alice).create(
            self._vals(self.alice, self.dave, set_by_uid=self.bob.id))
        self.assertEqual(own.set_by_uid, self.alice)
        # the person covering cannot stretch it, or re-point it
        with self.assertRaises(AccessError):
            own.with_user(self.dave).write({
                'date_to': own.date_to + timedelta(days=300)})
        with self.assertRaises(AccessError):
            own.with_user(self.dave).write(
                {'principal_user_id': self.bob.id})
        # nor the person covered hand somebody else's authority instead
        with self.assertRaises(AccessError):
            own.with_user(self.alice).write(
                {'principal_user_id': self.bob.id})
        with self.assertRaises(UserError):
            own.with_user(self.alice).write({'set_by_uid': self.bob.id})
        own.with_user(self.alice).write({'reason': 'Away, longer'})
        own.with_user(self.alice).action_revoke()
        self.assertEqual(own.state, 'revoked')

    def test_handover_02_whoever_looks_after_approvals_arranges_it(self):
        row = self.env['biz.approval.delegation'].with_user(
            self.admin_user).create(self._vals(self.alice, self.carol))
        self.assertEqual(row.set_by_uid, self.admin_user)
        # and the cover really decides the seat it covers
        self.decide(self.request, self.alice, 's1')
        self.assertEqual(self.request.current_step_key, 's2')

    def test_handover_03_real_cover_decides(self):
        self.env['biz.approval.delegation'].with_user(self.bob).create(
            self._vals(self.bob, self.carol))
        self.decide(self.request, self.alice, 's1')
        seat = self.request.seat_ids.filtered(
            lambda s: s.step_id.key == 's2')
        self.assertEqual(seat.acting_user_id, self.carol)
        self.decide(self.request, self.carol, 's2')
        self.assertEqual(self.request.state, 'applied')


@tagged('post_install', '-at_install', 'approval_lock')
class TestApprovalLockOverHttp(HttpCase, LockCase):
    """The same refusals over the real JSON-RPC door a browser uses."""

    def _call(self, user, model, method, args, kwargs=None):
        user.sudo().write({'password': PASSWORD})
        self.authenticate(user.login, PASSWORD)
        return self.make_jsonrpc_request(
            '/web/dataset/call_kw/%s/%s' % (model, method),
            {'model': model, 'method': method, 'args': args,
             'kwargs': kwargs or {}})

    def test_http_01_a_stranger_cannot_take_a_seat_or_approve(self):
        for user in (self.dave, self.preparer, self.sysadmin):
            with self.subTest(user=user.login):
                with self.assertRaises(JsonRpcException) as err:
                    self._call(user, 'biz.approval.request.seat', 'write',
                               [[self.seat.id], {'acting_user_id': user.id}])
                self.assertIn('AccessError', str(err.exception))
                with self.assertRaises(JsonRpcException):
                    self._call(user, 'biz.approval.request', 'write',
                               [[self.request.id], {'state': 'approved'}])
                with self.assertRaises(JsonRpcException):
                    self._call(user, 'biz.approval.decision', 'create',
                               [{'request_id': self.request.id,
                                 'action': 'approve', 'step_key': 's1'}])
        self.request.invalidate_recordset()
        self.seat.invalidate_recordset()
        self.assertEqual(self.request.state, 'pending')
        self.assertEqual(self.seat.acting_user_id, self.alice)
        # the real approver still decides, over the same door
        self._call(self.alice, 'biz.approval.engine', 'decide',
                   [self.request.id, 's1', 'approve'])
        self.request.invalidate_recordset()
        self.assertEqual(self.request.current_step_key, 's2')
