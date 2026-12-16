# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""PORTAL3 P3 — the approval: the four routes, one approval when the manager
is the country head, the CEO's login before the stand-in, nobody approving
their own request, the abroad ticks through every door, HR told and never
asked, and every rule again at approval."""

import re
from datetime import date
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.pb_remote_work.models.remote_rules import PbRemoteRules
from odoo.addons.pb_remote_work.models.remote_work import feature_writes

from .common import RemoteFixtures


@tagged('post_install', '-at_install')
class TestRemoteApproval(RemoteFixtures, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._rw_setup('appr')

    def setUp(self):
        super().setUp()
        self._rw_today()

    def steps(self, rec):
        request = self.request_of(rec)
        return [(s.key, s.status) for s in request.step_ids.sorted('sequence')]

    def seated(self, rec, key):
        step = self.request_of(rec).step_ids.filtered(lambda s: s.key == key)
        return step.seat_ids.mapped('acting_user_id')

    # ------------------------------------------------------------- the seed
    def test_a01_every_company_has_the_route(self):
        process = self.env['biz.approval.process']._by_key('remote_work')
        self.assertTrue(process, 'the catalogue row ships with the module')
        self.assertFalse(process.bulk_ok, 'never one of a batch')
        self.assertTrue(process.connected)
        Binding = self.env['biz.approval.binding'].sudo()
        for company in (self.env.ref('base.main_company'), self.company):
            self.assertTrue(Binding.search_count([
                ('company_id', '=', company.id), ('process_id', '=', process.id),
                ('active', '=', True)]), company.name)

    # ------------------------------------------------------------ the routes
    def test_a02_manager_then_country_head_and_hr_told(self):
        rec = self.send(self.vals())
        self.assertEqual(self.steps(rec), [('mgr', 'active'), ('head', 'pending'),
                                           ('ceo', 'skipped'), ('hr', 'done')])
        self.assertEqual(self.seated(rec, 'mgr'), self.mgr_user)
        self.assertEqual(self.seated(rec, 'head'), self.head_user)
        # HR is told, never asked
        self.assertFalse(self.seated(rec, 'hr'))
        told = self.env['biz.approval.outbox'].sudo().search([
            ('request_id', '=', self.request_of(rec).id), ('kind', '=', 'notified')])
        self.assertIn(self.hr_user, told.mapped('user_id'))
        self.decide(rec, self.mgr_user)
        self.assertEqual(rec.state, 'submitted')
        self.decide(rec, self.head_user)
        self.assertEqual(rec.state, 'approved')

    def test_a03_one_approval_when_the_manager_is_the_country_head(self):
        self.emp.parent_id = self.head
        rec = self.send(self.vals())
        self.assertEqual(self.steps(rec)[:3], [('mgr', 'skipped'), ('head', 'active'),
                                               ('ceo', 'skipped')])
        self.decide(rec, self.head_user)
        self.assertEqual(rec.state, 'approved')

    def test_a04_the_ceo_alone_for_leadership_and_direct_reports(self):
        self.policy.leadership_ids = [(6, 0, [self.emp.id])]
        rec = self.send(self.vals())
        self.assertEqual(self.steps(rec)[:3], [('mgr', 'skipped'), ('head', 'skipped'),
                                               ('ceo', 'active')])
        self.assertEqual(self.seated(rec, 'ceo'), self.ceo_user, 'the CEO login beats the stand-in')
        self.decide(rec, self.ceo_user)
        self.assertEqual(rec.state, 'approved')
        # reporting to the CEO
        self.policy.leadership_ids = [(5, 0, 0)]
        self.other.parent_id = self.ceo
        rec2 = self.send(self.vals('2027-04-05', '2027-04-06'), emp=self.other)
        self.assertEqual(self.steps(rec2)[2], ('ceo', 'active'))

    def test_a05_the_stand_in_approves_while_the_ceo_has_no_login(self):
        self.ceo.user_id = False
        self.policy.leadership_ids = [(6, 0, [self.emp.id])]
        rec = self.send(self.vals())
        self.assertEqual(self.seated(rec, 'ceo'), self.standin_user)
        self.decide(rec, self.standin_user)
        self.assertEqual(rec.state, 'approved')

    def test_a06_nobody_approves_their_own_request(self):
        # the country head asks (not reporting to the CEO): the CEO decides,
        # not the head
        self.head.parent_id = False
        rec = self.send(self.vals(), emp=self.head)
        self.assertEqual(self.steps(rec)[:3], [('mgr', 'skipped'), ('head', 'skipped'),
                                               ('ceo', 'active')])
        self.assertEqual(self.seated(rec, 'ceo'), self.ceo_user)
        # the CEO asks: nobody else may approve, the request waits with a reason
        rec2 = self.send(self.vals(), emp=self.ceo)
        request = self.request_of(rec2)
        self.assertEqual(request.state, 'blocked')
        self.assertIn('person asking', request.block_reason)
        self.assertEqual(self.env['pb.me.remote'].status_key(rec2), 'blocked')

    def test_a07_neither_ceo_login_nor_stand_in_waits_with_a_reason(self):
        self.ceo.user_id = False
        self.policy.ceo_standin_user_id = False
        self.policy.leadership_ids = [(6, 0, [self.emp.id])]
        rec = self.send(self.vals())
        request = self.request_of(rec)
        self.assertEqual(request.state, 'blocked')
        self.assertIn('stand-in', request.block_reason)
        # HR can read it (and was told)
        self.assertTrue(rec.with_user(self.hr_user).read(['state']))
        # the stand-in cannot approve their own request either
        self.policy.ceo_standin_user_id = self.emp_user
        self.assertFalse(self.env['pb.remote.rules'].ceo_users(self.emp, self.policy))

    def test_a08_a_missing_manager_waits(self):
        self.emp.parent_id = False
        rec = self.send(self.vals())
        self.assertEqual(self.request_of(rec).state, 'blocked')

    # ----------------------------------------------------- abroad: the ticks
    def _abroad_with_equipment(self):
        za = self.env.ref('base.za')
        return self.send(self.abroad(za, other_item='DEMO projector'))

    def test_a09_the_last_approver_ticks_through_every_door(self):
        rec = self._abroad_with_equipment()
        # the manager is not last: no tick needed
        self.decide(rec, self.mgr_user)
        request = self.request_of(rec)
        step = self.active_step(rec)
        self.assertEqual(step.key, 'head')
        # the engine itself
        with self.assertRaises(UserError):
            self.decide(rec, self.head_user)
        with self.assertRaises(UserError):
            self.decide(rec, self.head_user, abroad_ok='1')
        # the HR inbox (backend)
        Inbox = self.env['pb.approval.inbox'].with_user(self.head_user)
        with self.assertRaises(UserError):
            Inbox.decide(request.id, step.key, 'approve')
        # the dock's one verb
        with self.assertRaises(UserError):
            Inbox.act('pb.remote.work', rec.id, 'approve')
        # "Approve selected" (never allowed for this kind)
        result = Inbox.decide_many([request.id], confirmed=True)
        self.assertEqual(result['done'], 0)
        # the manager pages
        with self.assertRaises(UserError):
            self.env['pb.me.team'].with_user(self.head_user).decide(
                request.id, step.key, 'approve', '', request.lock_revision, 'demo-idem-1')
        self.assertEqual(rec.state, 'submitted')
        self.assertFalse(rec.abroad_approved_by)
        # with both ticks
        self.decide(rec, self.head_user, abroad_ok='1', equipment_ok='1')
        self.assertEqual(rec.state, 'approved')
        self.assertEqual(rec.abroad_approved_by, self.head_user)
        self.assertEqual(rec.equipment_approved_by, self.head_user)
        self.assertTrue(rec.abroad_approved_at and rec.equipment_approved_at)

    def test_a10_ticks_pass_through_the_manager_pages(self):
        rec = self.send(self.abroad(self.env.ref('base.za')))
        self.decide(rec, self.mgr_user)
        request = self.request_of(rec)
        step = self.active_step(rec)
        # P4: the manager pages read the request's own declaration
        page = self.env['pb.me.team'].with_user(self.head_user).approval(self.head, request.id)
        self.assertEqual([i['key'] for i in page['inputs']], ['abroad_ok'], 'no equipment, no equipment tick')
        self.env['pb.me.team'].with_user(self.head_user).with_context(
            approval_inputs={'abroad_ok': '1'}).decide(
            request.id, step.key, 'approve', '', request.lock_revision, 'demo-idem-2')
        self.assertEqual(rec.state, 'approved')
        self.assertFalse(rec.equipment_approved_by, 'no equipment, no equipment tick')

    def test_a11_send_back_and_turn_down_need_no_tick(self):
        rec = self._abroad_with_equipment()
        self.decide(rec, self.mgr_user)
        self.decide(rec, self.head_user, 'return')
        self.assertEqual(rec.state, 'draft')
        self.assertEqual(self.env['pb.remote.rules'].held(self.emp, 2027), (0, 0))
        needs = self.env['pb.me.remote'].waiting_on_me(self.emp)
        self.assertEqual(needs['returned'], rec)
        # changed and sent again: the same record goes round again
        again = self.env['pb.me.remote'].with_user(self.emp_user).send(
            self.emp, self.abroad(self.env.ref('base.za')), draft=rec)
        self.assertEqual(again, rec)
        self.assertEqual(rec.state, 'submitted')
        self.assertFalse(rec.item_ids)

    def test_a12_every_rule_again_at_approval(self):
        rec = self.send(self.vals('2027-03-01', '2027-03-12'))
        self.policy.days_per_request = 5
        with self.assertRaises(UserError) as caught:
            self.decide(rec, self.mgr_user)
        self.assertIn('longer than the rules allow', str(caught.exception))
        self.assertEqual(rec.state, 'submitted')

    def test_a13_a_route_without_approvers_cannot_approve_abroad_unticked(self):
        rec = self.send(self.abroad(self.env.ref('base.za')))
        with feature_writes():      # test set-up
            rec.sudo().write({'state': 'submitted'})
        with self.assertRaises(UserError):
            rec._approval_apply(self.request_of(rec))

    def test_a14_approvers_read_through_their_seat_only(self):
        rec = self.send(self.vals())
        self.assertTrue(rec.with_user(self.mgr_user).read(['city']))
        with self.assertRaises(Exception):
            rec.with_user(self.standin_user).read(['city'])

    def test_a15_the_detail_and_count_for_the_inbox(self):
        rec = self._abroad_with_equipment()
        detail = rec._approval_detail(self.request_of(rec))
        # P4: why and the address each on a labelled line of their own, then the equipment
        self.assertEqual([r['head'] for r in detail['rows']], ['Why', 'Address while away', 'DEMO projector'])
        self.assertFalse(detail['note'])
        self.assertEqual(rec._approval_card_count(None), '5 working days')

    # ------------------------------------------------ waiting past day one
    def test_a16_a_request_sent_in_time_stays_approvable_after_its_first_day(self):
        rec = self.send(self.vals('2027-01-05', '2027-01-08'))
        # it waited: "today" is now after its first day
        self.startPatcher(patch.object(PbRemoteRules, 'person_today',
                                       lambda self_, emp, pol: date(2027, 1, 7)))
        self.decide(rec, self.mgr_user)
        self.decide(rec, self.head_user)
        self.assertEqual(rec.state, 'approved')
        # the send keeps the rule: a new request starting yesterday is refused
        check = self.evaluate(self.vals('2027-01-06', '2027-01-08'))
        self.assertIn('past', [p['code'] for p in check['problems']])
        # every other rule still runs at approval
        rec2 = self.send(self.vals('2027-02-01', '2027-02-05'))
        self.policy.days_per_request = 2
        with self.assertRaises(UserError):
            self.decide(rec2, self.mgr_user)

    def test_a17_equipment_handed_back_while_waiting(self):
        if 'pb.asset.assignment' not in self.env:
            self.skipTest('the equipment module is not installed')
        cat = self.env['pb.asset.category'].create({'name': 'DEMO laptops', 'code': 'RWLQ'})
        asset = self.env['pb.asset'].create({'name': 'DEMO laptop', 'category_id': cat.id,
                                             'country_id': self.vn.id,
                                             'company_id': self.company.id})
        given = self.env['pb.asset.assignment'].create({
            'asset_id': asset.id, 'employee_id': self.emp.id, 'company_id': self.company.id})
        rec = self.send(self.abroad(self.env.ref('base.za'), asset_ids=[str(given.id)]))
        given.sudo().write({'state': 'returned'})
        with self.assertRaises(UserError) as caught:
            self.decide(rec, self.mgr_user)
        self.assertEqual(str(caught.exception),
                         'Some of the equipment is no longer with this person. '
                         'Send the request back.')

    def test_a18_approver_messages_never_say_you(self):
        rec = self.send(self.vals())
        codes = ['no_rules', 'abroad_off', 'home_city', 'per_request', 'no_working_days',
                 'per_year', 'requests', 'overlap', 'time_diff', 'equipment', 'city',
                 'purpose', 'cost_ack', 'phone', 'address', 'tz', 'something_new']
        for code in codes:
            kind = 'limit' if code in ('per_request', 'per_year', 'requests') else 'input'
            text = rec._rw_approver_reason({'problems': [{'kind': kind, 'code': code}]})
            self.assertTrue(text, code)
            self.assertNotRegex(text, re.compile(r'\byou(r|rs)?\b', re.I), code)

    # ----------------------------------- switched-off logins, archived people
    def test_a19_a_switched_off_or_archived_manager_counts_as_none(self):
        for off in ('login', 'employee'):
            with self.subTest(off=off):
                if off == 'login':
                    self.mgr_user.active = False
                else:
                    self.mgr.active = False
                rec = self.send(self.vals('2027-03-01', '2027-03-02') if off == 'login'
                                else self.vals('2027-04-05', '2027-04-06'))
                request = self.request_of(rec)
                self.assertEqual(request.state, 'blocked')
                self.assertIn('No manager is recorded', request.block_reason)
                self.mgr_user.active = True
                self.mgr.active = True

    def test_a20_a_switched_off_or_archived_country_head_counts_as_none(self):
        Rules = self.env['pb.remote.rules']
        self.head_user.active = False
        self.assertFalse(Rules.head_users(self.emp, self.policy))
        rec = self.send(self.vals())
        if self.request_of(rec).state != 'blocked':
            self.decide(rec, self.mgr_user)
        request = self.request_of(rec)
        self.assertEqual(request.state, 'blocked')
        self.assertIn('no working login', request.block_reason)
        self.head_user.active = True
        self.head.active = False
        self.assertFalse(Rules.head_users(self.emp, self.policy))

    def test_a21_a_ceo_without_a_working_login_falls_to_the_stand_in(self):
        Rules = self.env['pb.remote.rules']
        self.policy.leadership_ids = [(6, 0, [self.emp.id])]
        self.assertEqual(Rules.ceo_users(self.emp, self.policy), self.ceo_user)
        self.ceo_user.active = False
        self.assertEqual(Rules.ceo_users(self.emp, self.policy), self.standin_user)
        rec = self.send(self.vals())
        self.assertEqual(self.seated(rec, 'ceo'), self.standin_user)
        self.ceo_user.active = True
        self.ceo.active = False
        self.assertEqual(Rules.ceo_users(self.emp, self.policy), self.standin_user)
        # nobody left: a switched-off stand-in counts as none, with a reason
        self.standin_user.active = False
        self.assertFalse(Rules.ceo_users(self.emp, self.policy))
        rec2 = self.send(self.vals('2027-04-05', '2027-04-06'))
        request = self.request_of(rec2)
        self.assertEqual(request.state, 'blocked')
        self.assertIn('no working login', request.block_reason)
        self.assertIn('stand-in', request.block_reason)

    def test_a22_a_switched_off_hr_login_is_not_told(self):
        Rules = self.env['pb.remote.rules']
        self.assertEqual(Rules.hr_users(self.emp, self.policy), self.hr_user)
        self.hr_user.active = False
        self.assertFalse(Rules.hr_users(self.emp, self.policy))
        rec = self.send(self.vals())
        self.decide(rec, self.mgr_user)
        self.decide(rec, self.head_user)
        self.assertEqual(rec.state, 'approved', 'nobody to tell never stops the approval')
