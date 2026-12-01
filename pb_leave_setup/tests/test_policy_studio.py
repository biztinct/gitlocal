from datetime import timedelta

from odoo import Command, fields
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'pb_leave_policy_studio')
class TestPolicyStudio(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.studio = cls.env['pb.leave.policy.studio']
        cls.policy_model = cls.env['pb.leave.policy.edition']
        cls.today = fields.Date.today()
        cls.start = cls.today + timedelta(days=60)
        cls.country = cls.env.ref('base.in')
        cls.annual = {'category': 'annual', 'name': 'DEMO Annual leave', 'quantity': 20,
                      'counting': 'working', 'limit_period': 'year', 'pay_treatment': 'paid',
                      'pay_funding': 'employer'}
        cls.live = cls.policy_model.create({
            'name': 'DEMO Country policy', 'code': 'DEMO-LP', 'country_id': cls.country.id,
            'effective_from': cls.today - timedelta(days=3), 'source_reference': 'DEMO Handbook',
            'rule_ids': [Command.create(cls.annual), Command.create({
                'name': 'DEMO Sick leave', 'category': 'wellness', 'pay_treatment': 'paid'})]})
        cls.live.action_publish()
        cls.reader = new_test_user(cls.env, login='DEMO_policy_reader', groups='base.group_user')

    def test_01_home_selects_family_representative(self):
        draft = self.live.copy({'effective_from': self.start})
        self.env['hr.employee'].create({'name': 'DEMO Reader', 'company_id': self.live.company_id.id,
                                        'pb_leave_policy_id': draft.id})
        row, = [r for r in self.studio.home()['policies'] if r['live_id'] == self.live.id]
        self.assertEqual((row['id'], row['undecided'], row['people']), (draft.id, 1, 1))
        self.live.effective_to = self.today
        future = draft.copy({'effective_from': self.start + timedelta(days=1)})
        future.action_publish()
        row, = [r for r in self.studio.home()['policies'] if r['live_id'] == self.live.id]
        self.assertEqual(str(row['starts']), str(future.effective_from))
        upcoming = self.live.copy({'code': 'DEMO-FUTURE', 'effective_from': self.start})
        upcoming.action_publish()
        second = upcoming.copy({'effective_from': self.start + timedelta(days=20)})
        upcoming.effective_to = self.start + timedelta(days=19)
        second.action_publish()
        only_draft = self.live.copy({'code': 'DEMO-DRAFT', 'effective_from': self.start})
        newest = only_draft.copy({'effective_from': self.start + timedelta(days=10)})
        rows = self.studio.home()['policies']
        ids = {r['id'] for r in rows}
        self.assertIn(upcoming.id, ids)
        self.assertNotIn(second.id, ids)
        self.assertIn(newest.id, ids)
        self.assertNotIn(only_draft.id, ids)

    def test_02_non_manager_cannot_see_drafts(self):
        draft = self.live.copy({'effective_from': self.start})
        home = self.studio.with_user(self.reader).home()
        self.assertFalse(home['can_manage'])
        self.assertNotIn(draft.id, [r['id'] for r in home['policies']])
        self.assertTrue(self.studio.with_user(self.reader).load(self.live.id)['readonly'])

    def test_03_load_finds_live_sibling_and_visible_kinds(self):
        draft = self.live.copy({'effective_from': self.start})
        kind = self.env['hr.leave.type'].create({
            'name': 'DEMO Country sick leave', 'company_id': self.live.company_id.id,
            'pb_policy_category': 'wellness', 'pb_policy_country_id': self.country.id})
        data = self.studio.load(draft.id)
        self.assertEqual(data['base']['id'], self.live.id)
        self.assertEqual(data['prev_end'], self.start - timedelta(days=1))
        self.assertFalse(data['readonly'])
        self.assertIn(kind.name, next(k['used_by'] for k in data['kinds'] if k['category'] == 'wellness'))
        self.assertEqual(self.studio.load(self.live.id)['draft_id'], draft.id)
