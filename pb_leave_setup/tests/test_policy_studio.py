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

    def _new_answers(self):
        data = self.studio.blank()
        data['edition'].update(name='DEMO New policy', country_id=self.country.id,
                               effective_from=str(self.start), source_reference='DEMO Handbook')
        return data['edition'], data['kinds']

    def test_04_four_answers_before_creation(self):
        vals, kinds = self._new_answers()
        before = self.policy_model.search_count([])
        for key in ('name', 'country_id', 'effective_from', 'source_reference'):
            reply = self.studio.save(False, dict(vals, **{key: False}), kinds)
            self.assertEqual((reply['ok'], reply['step'], reply['field']), (False, 1, key))
        self.assertEqual(self.policy_model.search_count([]), before)
        res = self.studio.save(False, vals, kinds)
        policy = self.policy_model.browse(res['edition']['id'])
        self.assertRegex(policy.code, r'^LEAVE-[0-9A-F]{8}$')
        self.assertEqual(policy.state, 'draft')
        self.assertEqual(policy.rule_ids.mapped('category'), ['annual'])
        self.assertEqual(policy.rule_ids.pay_funding, 'employer')

    def test_05_only_configurable_values_are_written(self):
        vals, kinds = self._new_answers()
        vals.update(code='DEMO-IGNORE', state='published', unknown=True, published_by=self.env.uid)
        res = self.studio.save(False, vals, kinds)
        policy = self.policy_model.browse(res['edition']['id'])
        self.studio.save(policy.id, dict(vals, annual_days=17), kinds)
        self.assertNotEqual(policy.code, vals['code'])
        self.assertFalse(policy.published_by)
        self.assertEqual((policy.annual_days, policy.state), (17, 'draft'))

    def test_06_fully_reconcile_kinds_and_annual_days(self):
        vals, kinds = self._new_answers()
        values = self.studio.save(False, vals, kinds)
        policy = self.policy_model.browse(values['edition']['id'])
        sick = dict(category='wellness', quantity=3, pay_treatment='unpaid', pay_funding='none')
        result = self.studio.save(policy.id, dict(vals, annual_days=18), kinds+[sick])
        self.assertEqual({k['category']:k['quantity'] for k in result['kinds']}, {'annual':18, 'wellness':3})
        result = self.studio.save(policy.id, vals, kinds+[dict(sick, quantity=5)])
        self.assertEqual(next(k['quantity'] for k in result['kinds'] if k['category']=='wellness'), 5)
        self.assertEqual(self.studio.save(policy.id, vals, kinds+[sick, sick])['message'],
                         'That kind of leave is already on this policy.')
        self.assertEqual(self.studio.save(policy.id, vals, [sick])['step'], 5)
        self.assertEqual(len(policy.rule_ids), 2)
        self.assertEqual(len(self.studio.save(policy.id, vals, kinds)['kinds']), 1)

    def test_07_lock_and_role_gate(self):
        from odoo.exceptions import AccessError
        vals, kinds = self._new_answers()
        self.assertTrue(self.studio.save(self.live.id, vals, kinds)['locked'])
        with self.assertRaises(AccessError):
            self.studio.with_user(self.reader).save(self.live.id, vals, kinds)
        with self.assertRaises(AccessError):
            self.studio.with_user(self.reader).blank()

    def test_08_validation_returns_plain_words_and_rolls_back(self):
        vals, kinds = self._new_answers()
        policy_id = self.studio.save(False, vals, kinds)['edition']['id']
        for changes, step, msg in (
            ({'annual_days': -1}, 2, 'Days cannot be below zero, and a day of pay needs a number above zero.'),
            ({'carry_cap': -1}, 3, 'Days cannot be below zero, and a day of pay needs a number above zero.'),
            ({'exit_divisor': 0}, 4, 'Days cannot be below zero, and a day of pay needs a number above zero.'),
            ({'annual_days': 20, 'opening_cap': 5}, 3, 'The start-of-year limit must be at least the yearly days. Use 0 for no limit.'),
            ({'joiner_proration':'half_month', 'month_cutoff':28}, 2, 'Pick a cutoff day from 1 to 27.'),
            ({'overtime_policy_enabled':True,'overtime_monthly_limit':41}, 6, 'Overtime: up to 40 hours a month, and 200 or 300 a year.'),
            ({'overtime_policy_enabled':True,'overtime_annual_limit':300,'overtime_monthly_limit':40,'overtime_extended_limit_authority':False}, 6, 'Say who allowed 300 overtime hours.'),
            ({'workflow_mode':'portal','workflow_authority_ref':False}, 7, 'Say who agreed to drop the email and form.'),
        ):
            with self.subTest(changes=changes):
                result = self.studio.save(policy_id, dict(vals, **changes), kinds)
                self.assertEqual((result['step'], result['message']), (step,msg))
        for changes, msg in (({'paid_fraction':1.3}, 'Days cannot be below zero and a share is between 0 and 100%.'),
                             ({'pay_treatment':'unpaid','pay_funding':'employer'}, 'Unpaid leave has nobody paying; paid leave needs someone who pays.')):
            result = self.studio.save(policy_id, vals, [dict(kinds[0], **changes)])
            self.assertEqual((result['step'], result['message']), (5,msg))
        self.assertEqual(self.policy_model.browse(policy_id).rule_ids.paid_fraction, 1)
