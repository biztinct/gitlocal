from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import ApprovalCase, build, people_step


@tagged('post_install', '-at_install', 'approval_policy')
class TestSafeguards(ApprovalCase):

    def route(self, steps=None, repeated='different', **opts):
        rules = dict(prepared=False, personal=False, reason=False, notify=0, exceptions=[])
        rules.update(opts)
        steps = steps or [people_step('s', [self.alice.id, self.bob.id], kind='any', all_required=False)]
        flow, version = self.workflow(build(steps, safeguards={
            'approval_rules': rules, 'repeated': repeated}))
        self.bind(flow)
        return version

    def send(self, subject=None):
        rec = self.ask(user=self.alice)
        if subject:
            rec.sudo().requester_user_id = subject
        return self.reload(self.submit(rec, user=self.alice)['id'])

    def test_balanced_employee_wins_over_sender(self):
        self.route(prepared=True)
        own = self.send()
        self.assertEqual(own.seat_ids.user_id, self.bob)
        with self.assertRaises(UserError):
            self.decide(own, self.alice, 's')
        other = self.send(self.bob)
        self.assertEqual(other.seat_ids.user_id, self.alice)
        self.decide(other, self.alice, 's')
        self.assertEqual(other.state, 'applied')

    def test_strict_nobody_waits(self):
        self.route()
        req = self.send(self.bob)
        self.assertEqual(req.state, 'blocked')
        self.assertFalse(req.seat_ids)
        self.assertFalse(req.decision_ids)

    def test_joint_does_not_shrink(self):
        self.route([people_step('s', [self.alice.id, self.bob.id], kind='joint')])
        self.assertEqual(self.send().state, 'blocked')

    def test_flexible_does_not_add_approvers(self):
        self.route(prepared=True, personal=True, reason=True, notify=self.carol.id)
        req = self.send()
        with self.assertRaises(UserError):
            self.decide(req, self.carol, 's', reason='Not named')
        with self.assertRaises(UserError):
            self.decide(req, self.alice, 's', reason=' ')
        self.decide(req, self.alice, 's', reason='Checked the request')
        self.assertEqual(req.state, 'applied')
        self.assertEqual(req.decision_ids.filtered(lambda d: d.action == 'approve').conflict_kind, 'subject')
        self.assertTrue(self.env['biz.approval.outbox'].sudo().search_count([
            ('request_id', '=', req.id), ('user_id', '=', self.carol.id), ('kind', '=', 'notified')]))

    def test_exception_does_not_waive_personal(self):
        self.route(exceptions=[self.alice.id])
        self.assertEqual(self.send().seat_ids.user_id, self.bob)
        req = self.send(self.bob)
        with self.assertRaises(UserError):
            self.decide(req, self.alice, 's')
        self.decide(req, self.alice, 's', reason='Checked against source')
        self.assertEqual(req.state, 'applied')

    def test_repeat_reason(self):
        self.route([people_step(k, [self.bob.id]) for k in ('first', 'last')], repeated='reason')
        req = self.send()
        self.decide(req, self.bob, 'first')
        with self.assertRaises(UserError):
            self.decide(req, self.bob, 'last')
        self.decide(req, self.bob, 'last', reason='Checked again')
        self.assertEqual(req.state, 'applied')

    def test_repeat_allowed(self):
        self.route([people_step(k, [self.bob.id]) for k in ('first', 'last')], repeated='allow')
        req = self.send()
        self.decide(req, self.bob, 'first')
        self.decide(req, self.bob, 'last')
        self.assertEqual(req.state, 'applied')

    def test_repeated_any_winner(self):
        self.route([people_step(k, [self.bob.id, self.carol.id], kind='any', all_required=False)
                    for k in ('first', 'last')])
        req = self.send()
        self.decide(req, self.bob, 'first')
        with self.assertRaises(UserError):
            self.decide(req, self.bob, 'last')
        self.decide(req, self.carol, 'last')
        self.assertEqual(req.state, 'applied')

    def test_bad_rule(self):
        with self.assertRaises(UserError):
            self.route(personal='False')
