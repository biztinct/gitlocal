# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""APPROVALS P8 — a responsibility held by several people, and stuck requests
that try again by themselves.

Owner rulings 2026-12-10: O1 a responsibility may be a GROUP ("any one of
them"; the first to decide decides); O2 a request stuck because nobody could be
found re-tries hourly and once after an upgrade, and moves on when its people
can be found.

The engine contract is tested here on a group role of the test's own (this
module knows no "HR lead"); `pb_approval_config` tests the HR lead itself.
Numbering follows the handover: T2 backup kept but unused, T3 the five group
rules, T4 a person added while a request waits, T5 the engine's own readers,
T6 the hourly job.
"""

from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.biz_approval_workflow.models.guard import engine_writes

from .common import ApprovalCase, build, role_step


@tagged('post_install', '-at_install')
class TestP8Groups(ApprovalCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.group_role = cls.env['biz.approval.role'].create({
            'key': 'p8_group', 'name': 'P8 Group', 'is_pool': True,
            'fallback_to_company': True, 'sequence': 99})
        cls.Seat = cls.env['biz.approval.request.seat']
        cls.Outbox = cls.env['biz.approval.outbox']
        cls.Event = cls.env['biz.approval.event']

    # ------------------------------------------------------------- helpers
    def _route(self, kind='approve'):
        flow, version = self.workflow(build([
            role_step('g', 'p8_group', kind=kind, scope='company',
                      title='Group check')]))
        self.bind(flow)
        return flow, version

    def _group(self, *users, backup=None):
        return self.hold(self.group_role, users[0] if users else None,
                         backup=backup,
                         pool=self.env['res.users'].browse(
                             [u.id for u in users]))

    def _open_seats(self, request):
        return request.seat_ids.filtered(lambda s: s.status == 'open')

    def _req(self, payload):
        return self.Request.browse(payload['id'])

    # ===================================================== T2 backup unused
    def test_t2_a_group_of_one_from_a_holder_and_the_backup_is_never_used(self):
        row = self.hold(self.group_role, self.alice, backup=self.carol)
        self.assertEqual(row.pool_user_ids, self.alice,
                         'a group created with a holder is a group of one')
        self.assertEqual(row.backup_user_id, self.carol,
                         'the backup stays stored, recoverable')
        self._route()
        # the holder sent it in: a single holder's backup would take the
        # seat; a group's backup must not
        request = self._req(self.submit(self.ask(user=self.alice),
                                        user=self.alice))
        seats = request.seat_ids
        self.assertEqual(seats.user_id, self.alice)
        self.assertNotIn(self.carol, request.seat_ids.mapped('user_id'))
        self.assertFalse(seats.backup_user_id)

    def test_t2_a_holder_written_alone_replaces_a_group_of_one(self):
        row = self._group(self.alice)
        row.write({'user_id': self.bob.id})
        self.assertEqual(row.pool_user_ids, self.bob)
        row.write({'pool_user_ids': [(6, 0, (self.bob | self.carol).ids)]})
        row.write({'user_id': self.dave.id})
        self.assertEqual(row.pool_user_ids, self.bob | self.carol | self.dave,
                         'once it is a real group, a holder is ADDED')
        self.assertEqual(row._first_member(), self.dave)

    # ================================================= T3 the group rules
    def test_t3a_the_first_decision_closes_the_step_for_everyone(self):
        self._group(self.alice, self.bob)
        self._route()
        request = self._req(self.submit(self.ask()))
        self.assertEqual(self._open_seats(request).user_id,
                         self.alice | self.bob)
        self.decide(request, self.alice, 'g')
        request.invalidate_recordset()
        self.assertIn(request.state, ('approved', 'applied'))
        self.assertFalse(self._open_seats(request), 'no seat left open')
        bob_seat = request.seat_ids.filtered(lambda s: s.user_id == self.bob)
        self.assertEqual(bob_seat.status, 'closed')
        with self.assertRaises(UserError):
            self.decide(request, self.bob, 'g')
        with self.assertRaises(UserError):
            self.decide(request, self.alice, 'g')
        self.assertEqual(len(request.decision_ids.filtered(
            lambda d: d.action == 'approve')), 1)

    def test_t3a_a_refusal_also_closes_it_for_everyone(self):
        self._group(self.alice, self.bob)
        self._route()
        request = self._req(self.submit(self.ask()))
        self.decide(request, self.bob, 'g', 'reject', reason='No')
        request.invalidate_recordset()
        self.assertEqual(request.state, 'rejected')
        self.assertFalse(self._open_seats(request))

    def test_t3b_a_member_who_sent_it_in_steps_aside_the_others_decide(self):
        self._group(self.alice, self.bob)
        self._route()
        request = self._req(self.submit(self.ask(user=self.alice),
                                        user=self.alice))
        self.assertEqual(request.state, 'pending')
        self.assertEqual(self._open_seats(request).user_id, self.bob,
                         'only the member who was not part of it is asked')
        notes = request.seat_notes or []
        self.assertTrue(any(n['code'] == 'conflict_pool' for n in notes))
        self.assertIn('the others in the group decide',
                      ' '.join(n['msg'] for n in notes))
        with self.assertRaises(AccessError):
            self.decide(request, self.alice, 'g')
        self.decide(request, self.bob, 'g')
        request.invalidate_recordset()
        self.assertIn(request.state, ('approved', 'applied'))

    def test_t3c_when_everyone_was_part_of_it_the_request_says_so(self):
        """A group of one, and a group of two who were both part of it: the
        request is not blocked (a warning, never a refusal) and says plainly
        that nobody can approve it."""
        self._group(self.alice)
        self._route()
        request = self._req(self.submit(self.ask(user=self.alice),
                                        user=self.alice))
        self.assertEqual(request.state, 'pending')
        self.assertEqual(self._open_seats(request).user_id, self.alice)
        notes = request.seat_notes or []
        self.assertTrue(any(n['code'] == 'conflict_no_backup' for n in notes))
        self.assertIn('is the only person in the group for this step',
                      ' '.join(n['msg'] for n in notes))
        self.assertIn('Add a second person', ' '.join(n['msg'] for n in notes))
        with self.assertRaises(UserError):
            self.decide(request, self.alice, 'g')

    def test_t3c_adding_a_second_person_mends_it_and_drops_the_note(self):
        row = self._group(self.alice)
        self._route()
        request = self._req(self.submit(self.ask(user=self.alice),
                                        user=self.alice))
        row.write({'pool_user_ids': [(4, self.bob.id)]})
        request.invalidate_recordset()
        self.assertFalse([n for n in request.seat_notes or []
                          if n['code'] == 'conflict_no_backup'],
                         '"nobody can approve it yet" is no longer true')
        self.decide(request, self.bob, 'g')
        request.invalidate_recordset()
        self.assertIn(request.state, ('approved', 'applied'))

    def test_t3c_two_members_both_part_of_it(self):
        self.env['biz.approval.responsibility'].search([
            ('role_id', '=', self.group_role.id)]).write({'active': False})
        self._group(self.alice, self.bob)
        self._route()
        # Alice prepares and sends it; it is ABOUT Bob
        record = self.Generic.with_user(self.alice).with_company(
            self.company).create({
                'name': 'About Bob', 'company_id': self.company.id,
                'requester_user_id': self.bob.id, 'amount': 0.0,
                'currency_id': self.currency.id, 'kind_key': 'any'})
        request = self._req(self.submit(record, user=self.alice))
        self.assertEqual(request.state, 'pending')
        self.assertEqual(self._open_seats(request).user_id,
                         self.alice | self.bob)
        msgs = ' '.join(n['msg'] for n in request.seat_notes or [])
        self.assertIn(self.alice.name, msgs)
        self.assertIn(self.bob.name, msgs)
        self.assertIn('nobody can approve it yet', msgs)

    def test_t3d_removing_a_person_while_it_waits_leaves_it_to_the_rest(self):
        row = self._group(self.alice, self.bob)
        self._route()
        request = self._req(self.submit(self.ask()))
        row.write({'pool_user_ids': [(6, 0, self.bob.ids)]})
        request.invalidate_recordset()
        self.assertIn(self.bob, self._open_seats(request).user_id)
        self.decide(request, self.bob, 'g')
        request.invalidate_recordset()
        self.assertIn(request.state, ('approved', 'applied'))

    def test_t3_preview_says_nothing_while_somebody_in_the_group_is_free(self):
        self._group(self.alice, self.bob)
        flow, version = self._route()
        out = self.engine.with_user(self.admin_user).preview(
            version.id, {'company_id': self.company.id,
                         'submitter_uid': self.alice.id, 'scope_keys': ['']})
        step = out['steps'][0]
        self.assertFalse(step['issue'])
        self.assertTrue(all(p.get('pool') for p in step['people']))

    # ================================================ T4 added while waiting
    def test_t4_a_person_added_can_decide_what_is_already_waiting(self):
        row = self._group(self.alice)
        self._route()
        request = self._req(self.submit(self.ask()))
        outbox_before = self.Outbox.search_count([('user_id', '=', self.bob.id)])
        row.write({'pool_user_ids': [(4, self.bob.id)]})
        request.invalidate_recordset()
        bob_seat = self._open_seats(request).filtered(
            lambda s: s.user_id == self.bob)
        self.assertTrue(bob_seat, 'the person added gets a seat')
        self.assertIn('P8 Group', bob_seat.resolved_via)
        self.assertEqual(self.Outbox.search_count([
            ('user_id', '=', self.bob.id), ('kind', '=', 'your_turn'),
            ('request_id', '=', request.id)]), 1)
        self.assertEqual(
            self.Outbox.search_count([('user_id', '=', self.bob.id)]),
            outbox_before + 1)
        self.assertTrue(self.Event.search_count([
            ('request_id', '=', request.id), ('kind', '=', 'reassigned')]))
        # adding them again makes nothing twice
        row.write({'pool_user_ids': [(6, 0, (self.alice | self.bob).ids)]})
        self.assertEqual(len(request.seat_ids.filtered(
            lambda s: s.user_id == self.bob)), 1)
        self.decide(request, self.bob, 'g')
        request.invalidate_recordset()
        self.assertIn(request.state, ('approved', 'applied'))
        self.assertEqual(request.seat_ids.filtered(
            lambda s: s.user_id == self.alice).status, 'closed')

    def test_t4_not_for_someone_who_was_part_of_it_nor_a_joint_step(self):
        row = self._group(self.alice)
        self._route()
        request = self._req(self.submit(self.ask()))
        row.write({'pool_user_ids': [(4, self.preparer.id)]})
        self.assertNotIn(self.preparer, request.seat_ids.mapped('user_id'),
                         'the person who sent it in is never added to it')

    def test_t4_a_joint_step_keeps_the_people_it_was_given(self):
        row = self._group(self.alice, self.bob)
        self._route(kind='joint')
        request = self._req(self.submit(self.ask()))
        row.write({'pool_user_ids': [(4, self.carol.id)]})
        self.assertNotIn(self.carol, request.seat_ids.mapped('user_id'))

    def test_t4_another_company_is_not_touched(self):
        row = self._group(self.alice)
        self._route()
        request = self._req(self.submit(self.ask()))
        other = self.hold(self.group_role, self.outsider,
                          company=self.other_company)
        other.write({'pool_user_ids': [(4, self.dave.id)]})
        self.assertNotIn(self.dave, request.seat_ids.mapped('user_id'))
        self.assertTrue(row)

    # ============================================== T5 the engine's readers
    def test_t5_escalation_tells_the_whole_group(self):
        self._group(self.alice, self.bob, backup=self.carol)
        flow, version = self._route()
        request = self._req(self.submit(self.ask()))
        told = self.engine._escalate_to(request, {'to_role': 'p8_group'})
        # both are waiting on it themselves, so the owner hears it …
        self.assertEqual(told, flow.owner_user_id)
        # … and once one of them is no longer on it, the group is told
        with engine_writes():   # a fixture: Bob is no longer on it
            request.seat_ids.filtered(lambda s: s.user_id == self.bob).write(
                {'status': 'closed'})
        told = self.engine._escalate_to(request, {'to_role': 'p8_group'})
        self.assertEqual(told, self.bob, 'never the unused backup')

    def test_t5_validate_does_not_ask_a_group_for_a_backup(self):
        self._group(self.alice)
        flow, version = self.workflow(build([
            role_step('g', 'p8_group', scope='company')]), publish=False)
        checks = self.engine.with_user(self.admin_user).validate_for_publish(
            version.id)
        self.assertFalse([w for w in checks['warnings']
                          if w['code'].startswith('no_backup')])

    def test_t5_members_and_first_member(self):
        row = self._group(self.alice, self.bob)
        self.assertEqual(row._members(), self.alice | self.bob)
        self.assertEqual(row._first_member(), self.alice)
        single = self.hold(self.role_approver, self.carol, backup=self.dave)
        self.assertEqual(single._members(), self.carol,
                         'a single holder: the holder, never the backup')


@tagged('post_install', '-at_install')
class TestP8Retry(ApprovalCase):
    """T6 — the hourly job (`_cron_retry_stuck`)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.group_role = cls.env['biz.approval.role'].create({
            'key': 'p8_retry', 'name': 'P8 Retry', 'is_pool': True,
            'fallback_to_company': True, 'sequence': 98})
        cls.Outbox = cls.env['biz.approval.outbox']
        cls.Event = cls.env['biz.approval.event']
        flow, version = cls._class_route(cls)
        cls.flow = flow

    @staticmethod
    def _class_route(cls):
        Workflow = cls.env['biz.approval.workflow']
        flow = Workflow.create({
            'name': 'P8 retry route', 'company_id': cls.company.id,
            'process_id': cls.process.id,
            'owner_user_id': cls.admin_user.id})
        version = cls.env['biz.approval.workflow.version'].create({
            'workflow_id': flow.id, 'revision': 1, 'status': 'draft',
            'definition': build([role_step('r', 'p8_retry', scope='company',
                                           title='Retry check')])})
        engine = cls.env['biz.approval.engine']
        checks = engine.validate_for_publish(version.id)
        engine.publish(version.id, version.draft_revision, None, 'test',
                       [w['code'] for w in checks['warnings']])
        cls.env['biz.approval.binding'].create({
            'company_id': cls.company.id, 'process_id': cls.process.id,
            'scope_key': '', 'scope_label': 'the whole company',
            'kind_key': 'any', 'workflow_id': flow.id, 'mode': 'follow'})
        return flow, version

    def setUp(self):
        super().setUp()
        # only this test's stuck requests: everything else a copied database
        # holds is set aside for the length of the test (rolled back)
        self.env.cr.execute(
            "UPDATE biz_approval_request SET state = 'cancelled' "
            "WHERE state = 'blocked'")
        self.env.invalidate_all()

    def _stuck(self, name='Stuck one'):
        payload = self.submit(self.ask(name=name))
        request = self.Request.browse(payload['id'])
        self.assertEqual(request.state, 'blocked')
        return request

    def _snapshot(self, request):
        request.invalidate_recordset()
        self.env.cr.execute(
            "SELECT state, block_reason, lock_revision, write_date, "
            "seat_notes::text FROM biz_approval_request WHERE id = %s",
            (request.id,))
        row = self.env.cr.fetchone()
        return {
            'request': row,
            'steps': [(s.id, s.status, s.block_reason, str(s.write_date))
                      for s in request.step_ids],
            'seats': self.env['biz.approval.request.seat'].search_count(
                [('request_id', '=', request.id)]),
            'events': self.Event.search_count([('request_id', '=', request.id)]),
            'outbox': self.Outbox.search_count([('request_id', '=', request.id)]),
            'messages': self.env['mail.message'].sudo().search_count([
                ('model', '=', 'biz.approval.request'),
                ('res_id', '=', request.id)]),
        }

    def test_t6_the_job_exists_hourly_active_and_noupdate(self):
        cron = self.env.ref('biz_approval_workflow.cron_retry_stuck')
        self.assertTrue(cron.active)
        self.assertEqual((cron.interval_number, cron.interval_type),
                         (1, 'hours'))
        self.assertEqual(cron.name, 'Approvals: re-try stuck requests')
        data = self.env['ir.model.data'].search([
            ('module', '=', 'biz_approval_workflow'),
            ('name', '=', 'cron_retry_stuck')])
        self.assertTrue(data.noupdate)
        self.assertNotIn('Odoo', cron.name)

    def test_t6_nothing_stuck_costs_one_query(self):
        self.env.flush_all()
        with self.assertQueryCount(1):
            self.assertEqual(self.engine._cron_retry_stuck(), 0)

    def test_t6_it_moves_on_once_the_people_can_be_found(self):
        request = self._stuck()
        self.assertIn('P8 Retry', request.block_reason)
        self.hold(self.group_role, self.alice,
                  pool=self.alice | self.bob)
        moved = self.engine._cron_retry_stuck()
        self.assertEqual(moved, 1)
        request.invalidate_recordset()
        self.assertEqual(request.state, 'pending')
        self.assertFalse(request.block_reason)
        self.assertEqual(request.current_step_key, 'r')
        seats = request.seat_ids.filtered(lambda s: s.status == 'open')
        self.assertEqual(seats.user_id, self.alice | self.bob)
        turns = self.Outbox.search([('request_id', '=', request.id),
                                    ('kind', '=', 'your_turn')])
        self.assertEqual(turns.user_id, self.alice | self.bob,
                         'each person now asked hears it once')
        # a second run sends nothing and writes nothing
        before = self._snapshot(request)
        self.assertEqual(self.engine._cron_retry_stuck(), 0)
        self.assertEqual(self._snapshot(request), before)
        # and it can really be decided
        self.decide(request, self.bob, 'r')
        request.invalidate_recordset()
        self.assertIn(request.state, ('approved', 'applied'))

    def test_t6_still_stuck_is_left_exactly_as_it_was(self):
        request = self._stuck()
        before = self._snapshot(request)
        self.assertEqual(self.engine._cron_retry_stuck(), 0)
        self.assertEqual(self._snapshot(request), before)

    def test_t6_one_that_fails_does_not_stop_the_rest(self):
        first = self._stuck('First stuck')
        second = self._stuck('Second stuck')
        self.hold(self.group_role, self.alice)
        Engine = type(self.engine)
        original = Engine._repair_blocked

        def boom(engine, request, quiet=False):
            if request.id == first.id:
                raise ValueError('a broken record')
            return original(engine, request, quiet=quiet)

        with patch.object(Engine, '_repair_blocked', boom):
            moved = self.engine._cron_retry_stuck()
        self.assertEqual(moved, 1)
        first.invalidate_recordset()
        second.invalidate_recordset()
        self.assertEqual(first.state, 'blocked')
        self.assertEqual(second.state, 'pending')

    def test_t6_bounded_oldest_first(self):
        requests = [self._stuck('Stuck %s' % i) for i in range(3)]
        # make the order unmistakable
        for index, request in enumerate(requests):
            self.env.cr.execute(
                "UPDATE biz_approval_request SET submitted_at = "
                "now() - interval '%s days' WHERE id = %%s" % (10 - index),
                (request.id,))
        self.env.invalidate_all()
        self.hold(self.group_role, self.alice)
        self.assertEqual(self.engine._cron_retry_stuck(limit=2), 2)
        states = [self.Request.browse(r.id).state for r in requests]
        self.assertEqual(states, ['pending', 'pending', 'blocked'])
        self.assertEqual(self.engine._RETRY_BATCH, 200)

    def test_t6_the_button_is_still_gated_and_does_the_same(self):
        request = self._stuck()
        with self.assertRaises(AccessError):
            self.engine.with_user(self.bob).repair(request.id)
        self.hold(self.group_role, self.alice)
        self.engine.with_user(self.admin_user).repair(request.id)
        request.invalidate_recordset()
        self.assertEqual(request.state, 'pending')
        self.assertTrue(self.Outbox.search_count([
            ('request_id', '=', request.id), ('kind', '=', 'your_turn'),
            ('user_id', '=', self.alice.id)]))
