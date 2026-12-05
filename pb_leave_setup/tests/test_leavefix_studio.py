"""LEAVEFIX B2 in the studio: step 7 sets when longer annual leave needs notice."""
from datetime import timedelta

from odoo import Command, fields
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'pb_leave_policy_studio')
class TestLeavefixStudio(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.studio = cls.env['pb.leave.policy.studio']
        cls.country = cls.env.ref('base.in')
        cls.start = fields.Date.today() + timedelta(days=60)

    def _answers(self):
        data = self.studio.blank()
        data['edition'].update(name='DEMO Notice policy', country_id=self.country.id,
                               effective_from=str(self.start), source_reference='DEMO Handbook')
        return data['edition'], data['kinds']

    def test_b2_notice_box_saves_and_refuses_bad_numbers(self):
        vals, kinds = self._answers()
        self.assertEqual(vals['notice_from_days'], 10)
        policy_id = self.studio.save(False, vals, kinds)['edition']['id']
        policy = self.env['pb.leave.policy.edition'].browse(policy_id)
        self.assertEqual(policy.notice_from_days, 10)
        reply = self.studio.save(policy_id, dict(vals, notice_from_days=7), kinds)
        self.assertEqual(reply['edition']['notice_from_days'], 7)
        self.assertEqual(self.studio.load(policy_id)['edition']['notice_from_days'], 7)
        reply = self.studio.save(policy_id, dict(vals, notice_from_days=0), kinds)
        self.assertEqual(policy.notice_from_days, 0)
        for bad in (-1, '', 'many', float('inf')):
            with self.subTest(bad=bad):
                reply = self.studio.save(policy_id, dict(vals, notice_from_days=bad), kinds)
                self.assertEqual((reply['ok'], reply['step'], reply['field'], reply['message']),
                                 (False, 7, 'notice_from_days', 'Use 0 or more days. 0 = never.'))
        self.assertEqual(policy.notice_from_days, 0)

    def test_b2_a_new_version_keeps_the_number_and_live_stays_locked(self):
        live = self.env['pb.leave.policy.edition'].create({
            'name': 'DEMO Notice live', 'code': 'DEMO-NOTICE', 'country_id': self.country.id,
            'effective_from': fields.Date.today() - timedelta(days=3), 'source_reference': 'DEMO',
            'notice_from_days': 6, 'rule_ids': [Command.create({
                'name': 'DEMO Annual', 'category': 'annual', 'quantity': 20, 'pay_treatment': 'paid',
                'pay_funding': 'employer'})]})
        live.action_publish()
        data = self.studio.load(live.id)
        self.assertTrue(data['readonly'])
        self.assertEqual(data['edition']['notice_from_days'], 6)
        self.assertTrue(self.studio.save(live.id, dict(data['edition'], notice_from_days=9), data['kinds'])['locked'])
        self.assertEqual(live.notice_from_days, 6)
        change = self.studio.start_change(live.id, self.start)
        draft = self.env['pb.leave.policy.edition'].browse(change['id'])
        self.assertEqual(draft.notice_from_days, 6)
        loaded = self.studio.load(draft.id)
        self.assertEqual(loaded['base']['notice_from_days'], 6)
