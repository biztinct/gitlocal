from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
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

    def _example_values(self):
        return dict(annual_days=20, joiner_proration='half_month', month_cutoff=15, carry_basis='service',
                    carry_cap=8, opening_cap=45, exit_proration='half_month', exit_divisor=30,
                    exit_cashout_cap=60, effective_from='2032-01-01')

    def test_11_unsaved_and_saved_helpers_match(self):
        from datetime import date
        vals = self._example_values()
        saved = self.policy_model.create(dict(vals,name='DEMO Independent sums',code='DEMO-SUMS',
                                              source_reference='DEMO Handbook',country_id=self.country.id))
        memory = self.policy_model.new(vals)
        for method, args in [('_carry_limit',(3,)), ('_half_months',(date(2032,3,20),date(2032,12,31))),
                             ('_joiner_days',(date(2032,3,20),2032)), ('_exit_months',(date(2032,1,1),date(2032,8,12)))]:
            self.assertEqual(getattr(saved,method)(*args),getattr(memory,method)(*args))

    def test_14_join_example_and_month_strip(self):
        vals = self._example_values()
        result = self.studio.example(vals, [], 'join', {'date':'2032-03-20'})
        self.assertAlmostEqual(result['days'],15.83333333333333)
        self.assertEqual(result['months'],[[0,0]]*2+[[0.5,0.5]]+[[0,1]]*9)
        self.assertAlmostEqual(self.studio.example(vals, [], 'join', {'date':'2032-03-10'})['days'],16.66666666666667)
        for mode in ('review','monthly'):
            result = self.studio.example(dict(vals,joiner_proration=mode), [], 'join', {'date':'2032-03-20'})
            self.assertIsNone(result['days'])
            self.assertEqual(result['months'][2], 'q')

    def test_15_carry_example_respects_both_limits(self):
        for basis,left,expected in [('service',14,(24,14,0,34)),('service',30,(24,24,6,44)),('fixed',30,(8,8,22,28))]:
            result=self.studio.example(dict(self._example_values(),carry_basis=basis),[], 'carry',{'left':left,'years':3})
            self.assertEqual(tuple(result[k] for k in ('limit','carried','lost','next_year')),expected)

    def test_16_exit_example_pay_and_payback(self):
        vals = self._example_values()
        inputs = dict(date='2032-08-12',taken=6,carried=4,salary=60000)
        result = self.studio.example(vals, [], 'exit',inputs)
        self.assertEqual(tuple(result[k] for k in ('months','earned','cash','amount')), (7.5,12.5,10.5,21000))
        result = self.studio.example(vals, [], 'exit',dict(inputs,taken=20))
        self.assertEqual((result['cash'],result['payback_days']), (0,3.5))
        result = self.studio.example(dict(vals,exit_proration='review'), [], 'exit',inputs)
        self.assertIsNone(result['amount'])
        self.assertEqual(result['strip'][7], 'q')

    def test_17_read_only_examples_reject_bad_input_and_write_nothing(self):
        models = ['pb.leave.policy.edition','pb.leave.policy.rule','pb.leave.policy.posting','hr.leave.allocation']
        counts = [self.env[m].search_count([]) for m in models]
        studio = self.studio.with_user(self.reader)
        vals=self._example_values()
        self.assertAlmostEqual(studio.example(vals,[],'join',{'date':'2032-03-20'})['days'],15.83333333333333)
        self.assertFalse(studio.example(vals,[],'carry',{'years':3,'left':'not a number'})['ok'])
        self.assertFalse(studio.example(vals,[],'join',{'date':'not a date'})['ok'])
        self.assertFalse(studio.example(vals,[],'ot',{'hours':float('inf')})['ok'])
        line=dict(self.annual,max_request_days=3,medical_after_days=4,event_evidence_required=True)
        result=studio.example(vals,[line],'ask',{'category':'annual','days':5})
        self.assertEqual((result['over_request'],result['note_needed'],result['proof_needed'],result['pay']),
                         (True, True, True, 'Paid by the company'))
        result=studio.example(dict(vals,overtime_policy_enabled=True,overtime_monthly_limit=40),[],'ot',{'hours':45})
        self.assertEqual((result['payable'],result['over']), (40,5))
        self.assertEqual([self.env[m].search_count([]) for m in models],counts)

    def test_09_start_change_reuses_existing_draft(self):
        for day in (self.today, self.live.effective_from, self.today-timedelta(days=1)):
            self.assertFalse(self.studio.start_change(self.live.id,day)['ok'])
        result=self.studio.start_change(self.live.id,self.start)
        self.assertTrue(result['ok'])
        second=self.studio.start_change(self.live.id,self.start+timedelta(days=1))
        self.assertEqual(result['id'],second['id'])
        draft=self.policy_model.browse(result['id'])
        self.assertEqual(draft.code,self.live.code)
        self.assertEqual(draft.name,self.live.name)
        self.assertEqual(draft.effective_from,self.start)
        self.assertEqual(draft.rule_ids.mapped('category'),self.live.rule_ids.mapped('category'))

    def test_10_publish_is_atomic_even_after_closing_current_policy(self):
        from unittest.mock import patch
        from odoo.exceptions import UserError
        draft=self.live.copy({'effective_from':self.start})
        with patch.object(type(self.live),'action_publish',side_effect=UserError('Published policy editions must not overlap.')):
            result=self.studio.publish(draft.id)
        self.assertEqual(result['message'],'Another live version covers those dates.')
        self.assertFalse(self.live.effective_to)
        self.assertEqual(draft.state,'draft')
        result=self.studio.publish(draft.id)
        self.assertTrue(result['ok'])
        self.assertEqual(self.live.effective_to,self.start-timedelta(days=1))
        self.assertEqual(draft.state,'published')
        self.assertEqual(result['prev_end'],self.live.effective_to)

    def test_18_each_check_kind_and_destination(self):
        draft=self.live.copy({'effective_from':self.start})
        draft.rule_ids[-1].review_reason='DEMO Question'
        draft.joiner_proration='review'
        draft.exit_proration='review'
        rows=self.studio.checks(draft.id)
        self.assertEqual([(r['kind'],r['step']) for r in rows],
                         [('ok',False),('ok',False),('warn',5),('warn',5),('warn',2),('warn',4),('ok',False),('warn',False)])
        self.assertIn('DEMO',draft.name)
        incomplete=self.policy_model.new({'workflow_mode':'portal','overtime_policy_enabled':True,'overtime_annual_limit':300})
        rows=self.studio._check_rows(incomplete,0,False)
        self.assertEqual({r['step'] for r in rows if r['kind']=='bad'},{1,5,6,7})
        draft.effective_from=self.today
        self.assertTrue(any(r['kind']=='bad' and r['step']==1 for r in self.studio.checks(draft.id)))

    def test_19_only_blockers_stop_publish(self):
        draft=self.live.copy({'effective_from':self.today})
        result=self.studio.publish(draft.id)
        self.assertFalse(result['ok'])
        self.assertTrue(any(r['kind']=='bad' for r in result['checks']))
        self.assertFalse(self.live.effective_to)
        self.assertEqual(draft.state,'draft')
        draft.effective_from=self.start
        self.assertTrue(any(r['kind']=='warn' for r in self.studio.checks(draft.id)))
        self.assertTrue(self.studio.publish(draft.id)['ok'])

    def test_20_end_date_delete_and_access(self):
        from odoo.exceptions import AccessError
        self.assertEqual(self.studio.set_end(self.live.id,self.today-timedelta(days=1))['message'],
                         'The end date must be today or later.')
        self.assertTrue(self.studio.set_end(self.live.id,self.today)['readonly'])
        self.assertEqual(self.live.effective_to,self.today)
        self.assertTrue(self.studio.set_end(self.live.id,self.start)['readonly'])
        draft=self.live.copy({'effective_from':self.start+timedelta(days=10)})
        for method, args in [('start_change',(self.live.id,self.start)),('publish',(draft.id,)),
                             ('set_end',(self.live.id,self.today)),('delete_draft',(draft.id,))]:
            with self.assertRaises(AccessError):
                getattr(self.studio.with_user(self.reader),method)(*args)
        self.assertTrue(self.studio.delete_draft(draft.id)['ok'])
        self.assertFalse(draft.exists())
        self.assertTrue(self.studio.delete_draft(self.live.id)['locked'])

    def test_08_publish_maps_existing_model_refusals(self):
        from unittest.mock import patch
        from odoo.exceptions import UserError
        draft = self.live.copy({'effective_from': self.start})
        for raw, step, expected in (
            ('Policy end must not precede its start.', 1, 'The end date must be after the start date.'),
            ('Add policy rules before publishing.', 5, 'Add at least one kind of leave.'),
            ('Record the policy owner approval for replacing email and form steps.', 7, 'Say who agreed to drop the email and form.'),
            ('A published edition cannot be closed retrospectively.', 1, 'The end date must be today or later.'),
            ('A policy edition already starts on this date.', 1, 'Another version of this policy already starts on that date.'),
            ('Only one rule per category and edition is allowed.', 5, 'That kind of leave is already on this policy.'),
            ('Published policy rules are frozen. Create a new edition.', 1, 'This policy is live and locked. Start a new version to change it.'),
            ('DEMO internal diagnostic', 1, 'That could not be saved. Check your answers and try again.'),
        ):
            with self.subTest(raw=raw), patch.object(type(draft), 'action_publish', side_effect=UserError(raw)):
                result = self.studio.publish(draft.id)
                self.assertEqual((result['step'], result['message']), (step, expected))
                self.assertNotIn(raw, result['message'])
                self.assertFalse(self.live.effective_to)

    def test_advance_settings_require_time_off_admin_and_validate_dates(self):
        year = self.today.year + 1
        jobs = self.env['pb.leave.policy.year.opening']
        original = jobs._planning(self.env.company, year)
        with self.assertRaises(AccessError):
            self.studio.with_user(self.reader).save_planning(year, original, original)
        with self.assertRaises(UserError):
            self.studio.save_planning(year, dict(original, expires=original['book_from']), original)
        with self.assertRaises(UserError):
            self.studio.save_planning(year, dict(original, show_from='%s-01-01' % (year-1)), original)
        other = self.env['res.company'].create({'name': 'Demo separate booking dates'})
        changed = dict(original, enabled=True, expires='%s-09-30' % year)
        self.studio.save_planning(year, changed, original)
        self.assertEqual(jobs._planning(self.env.company, year), changed)
        self.assertFalse(jobs._planning(other, year)['enabled'])
        with self.assertRaises(UserError):
            self.studio.save_planning(year, original, original)
