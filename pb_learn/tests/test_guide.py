# -*- coding: utf-8 -*-
"""LEARNREV P1 — the Guide, end to end (handover §6 T2, T3, T4, T6, T7).

One fixture scheme with four components, the smallest board that shows every
state the "Right now" list can name: a component nobody has answered yet, an
hours component wrongly set to add to net pay, and two that are fine.
Component codes are underscore-free and not substrings of one another (the
formula converter's contract).
"""
from odoo.tests.common import TransactionCase, new_test_user, tagged

from .test_guide_truth import load_vi

OFFICER = 'pb_hr_payroll_base.group_payroll_base_officer'


@tagged('post_install', '-at_install', 'learnrev')
class TestGuide(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.has_formula = 'hr.formula.config' in cls.env
        if not cls.has_formula:
            return
        load_vi(cls.env, {'pb_hr_payroll_formula', 'pb_formula_studio', 'pb_learn'})
        cls.config = cls.env['hr.formula.config'].create({
            'name': 'Guide Scheme', 'code': 'GDSCHEME', 'country_code': 'VN'})

        def rule(code, name, letter, **kw):
            vals = {'config_id': cls.config.id, 'code': code, 'name': name,
                    'column_letter': letter, 'forced_column_letter': letter,
                    'column_type': 'input'}
            vals.update(kw)
            return cls.env['hr.formula.rule'].create(vals)

        cls.r_basic = rule('GDBASIC', 'Basic Salary', 'A', value_kind='money',
                           net_role='earning', net_role_confidence='certain')
        cls.r_loan = rule('GDLOAN', 'Loan Installment', 'B', value_kind='money')
        cls.r_hours = rule('GDOTHRS', 'Overtime Hours', 'C', value_kind='quantity',
                           net_role='earning', net_role_confidence='certain')
        cls.r_net = rule('GDTAKEHOME', 'Take Home', 'D', value_kind='money',
                         net_role='net', net_role_confidence='certain')
        cls.Guide = cls.env['learn.guide']

    def setUp(self):
        super().setUp()
        if not self.has_formula:
            self.skipTest('the formula engine is not installed here')

    def _guide(self, lang, key='treatment', **args):
        return self.Guide.with_context(lang=lang).guide(key, args or None)

    # ------------------------------------------------------------ T2
    def test_02_treatment_guide_in_english(self):
        out = self._guide('en_US', config_id=self.config.id)
        self.assertEqual(out['lang'], 'en_US')
        self.assertEqual(out['screen']['name'], 'Component treatment')
        self.assertEqual([p['label'] for p in out['screen']['path']],
                         ['Mapping', 'Component treatment'])
        self.assertEqual(out['screen']['path'][1]['open'],
                         {'xmlid': 'pb_formula_studio.action_pb_mapping_studio',
                          'lens': 'treatment', 'lens_key': 'pb_mode'})
        self.assertTrue(out['screen']['purpose'])
        self.assertEqual(len(out['fields']), 6)
        cards = {f['key']: f for f in out['fields']}
        self.assertEqual([f['column'] for f in out['fields']],
                         ['Comes from', 'Report group', 'Pay role',
                          'Included in another total', 'Run signal', 'Value type'])
        pay_role = cards['pay_role']
        self.assertEqual(len(pay_role['choices']), 6)
        self.assertEqual(pay_role['choices'][0],
                         {'value': 'earning', 'label': 'Added to net pay',
                          'when': pay_role['choices'][0]['when']})
        self.assertTrue(all(c['when'] for c in pay_role['choices']))
        self.assertTrue(pay_role['help'])
        self.assertGreaterEqual(len(pay_role['used_by']), 10)
        self.assertEqual({s['value'] for s in pay_role['source_values']},
                         {'auto', 'user'})
        self.assertEqual(len(cards['value_kind']['choices']), 9)
        self.assertEqual(cards['run_signal']['label'], 'Run signal')
        self.assertTrue(cards['lane']['derived'])
        self.assertIn('calculated', {v['value'] for v in cards['lane']['values']})
        self.assertEqual(out['doors']['station'], 'treatment')
        self.assertTrue(out['doors']['lesson'])
        self.assertEqual([t['key'] for t in out['doors']['tasks']], ['sc_treatment'])
        self.assertEqual(len(out['doors']['terms']), 4)
        self.assertEqual(len(out['actions']), 3)
        self.assertFalse(out['missing'], out['missing'])
        self.assertTrue(out['right_now']['ok'])

    def test_02b_treatment_guide_in_vietnamese(self):
        out = self._guide('vi_VN', config_id=self.config.id)
        self.assertEqual(out['lang'], 'vi_VN')
        self.assertEqual([p['label'] for p in out['screen']['path']],
                         ['Ánh xạ', 'Xử lý thành phần'])
        cards = {f['key']: f for f in out['fields']}
        self.assertEqual(len(out['fields']), 6)
        roles = {c['value']: c['label'] for c in cards['pay_role']['choices']}
        self.assertEqual(len(roles), 6)
        self.assertEqual(roles['earning'], 'Cộng vào thực nhận')
        kinds = {c['value']: c['label'] for c in cards['value_kind']['choices']}
        self.assertEqual(len(kinds), 9)
        self.assertEqual(kinds['money'], 'Số tiền (tiền tệ)')
        en = {c['value']: c['label'] for c in
              {f['key']: f for f in self._guide('en_US')['fields']}
              ['value_kind']['choices']}
        for value, label in kinds.items():
            self.assertNotEqual(label, en[value], 'value type %s is English' % value)
        self.assertEqual(cards['pay_role']['column'], 'Vai trò trong lương')
        self.assertEqual(cards['run_signal']['label'], 'Tín hiệu cho đợt lương')
        self.assertIn('lương', cards['pay_role']['filled_by'])
        self.assertEqual(out['doors']['station'], 'treatment')
        self.assertTrue(all(u['label'] for u in cards['pay_role']['used_by']))
        texts = [i['text'] for i in out['right_now']['items']]
        self.assertTrue(texts and all(texts))
        self.assertIn('dòng', texts[0])

    # ------------------------------------------------------------ T3
    def _items(self, lang='en_US'):
        return {i['key']: i for i in
                self._guide(lang, config_id=self.config.id)['right_now']['items']}

    def test_03_right_now_names_what_to_do(self):
        items = self._items()
        self.assertEqual(list(items)[:2], ['needs_answer', 'type_conflict'])
        self.assertEqual(items['needs_answer']['count'], 1)
        self.assertIn('Loan Installment', items['needs_answer']['text'])
        self.assertEqual(items['needs_answer']['action'],
                         {'kind': 'filter', 'value': 'review'})
        self.assertEqual(items['type_conflict']['count'], 1)
        self.assertIn('Overtime Hours', items['type_conflict']['text'])
        self.assertEqual(items['type_conflict']['action'],
                         {'kind': 'filter', 'value': 'conflict'})
        self.assertNotIn('ok', items)

        self.r_loan.write({'net_role': 'deduction', 'net_role_confidence': 'certain'})
        self.r_hours.write({'net_role': 'info'})
        items = self._items()
        self.assertEqual(list(items), ['ok'])
        self.assertEqual(items['ok']['severity'], 'ok')

    def test_03b_a_run_computed_before_the_change_is_named(self):
        company = self.env.company
        employee = self.env['hr.employee'].create({'name': 'Guide Person'})
        run = self.env['hr.payslip.run'].create({
            'name': 'Guide June Run', 'date_start': '2026-06-01',
            'date_end': '2026-06-30'})
        vals = {'name': 'Guide slip', 'employee_id': employee.id,
                'date_from': '2026-06-01', 'date_to': '2026-06-30',
                'payslip_run_id': run.id, 'company_id': company.id,
                'formula_config_id': self.config.id}
        slip = self.env['hr.payslip'].create(vals)
        # Every write in one test transaction shares one timestamp, so "before
        # the change" is made explicit: the payslip was written yesterday.
        self.env.flush_all()
        self.env.cr.execute(
            "UPDATE hr_payslip SET write_date = now() - interval '1 day' "
            "WHERE id = %s", [slip.id])
        self.env.invalidate_all()
        items = self._items()
        self.assertIn('recompute', items)
        self.assertEqual(items['recompute']['count'], 1)
        self.assertIn('Guide June Run', items['recompute']['text'])
        self.assertTrue(items['recompute']['action']['kind'] in ('open', 'open_record'))
        vi = self._items('vi_VN')
        self.assertIn('Guide June Run', vi['recompute']['text'])
        self.assertIn('Đợt lương', vi['recompute']['text'])

    def test_03c_no_scheme_and_no_access_are_named_reasons(self):
        out = self._guide('en_US')
        self.assertIn('right_now: no scheme selected', out['missing'])
        self.assertEqual(len(out['fields']), 6)
        clerk = new_test_user(self.env, login='guide_clerk', groups='base.group_user')
        out = self.Guide.with_user(clerk).with_context(lang='en_US').guide(
            'treatment', {'config_id': self.config.id})
        self.assertIn('right_now: no access', out['missing'])
        self.assertEqual(out['right_now']['items'], [])
        self.assertEqual(len(out['fields']), 6)

    # ------------------------------------------------------------ T4
    def _unbalanced_run(self):
        """A draft run (dated far ahead, so it sorts first on a full board)
        whose stored figures do not reconcile, run for the fixture scheme."""
        employee = self.env['hr.employee'].create({'name': 'Board Person'})
        vals = {'name': 'Guide Unbalanced Run', 'date_start': '2099-06-01',
                'date_end': '2099-06-30'}
        if 'pb_formula_config_id' in self.env['hr.payslip.run']._fields:
            vals['pb_formula_config_id'] = self.config.id
        run = self.env['hr.payslip.run'].create(vals)
        self.env['hr.payslip'].create({
            'name': 'Board slip', 'employee_id': employee.id,
            'date_from': '2099-06-01', 'date_to': '2099-06-30',
            'payslip_run_id': run.id, 'company_id': self.env.company.id,
            'formula_config_id': self.config.id})
        self.env.flush_all()
        # The balance is a stored roll-up of payslip lines; set the outcome
        # directly rather than build a scheme that miscounts on purpose.
        self.env.cr.execute(
            "UPDATE hr_payslip_run SET pb_balance_ok = FALSE, pb_balance_gap = 897000 "
            "WHERE id = %s", [run.id])
        self.env.invalidate_all()
        return run

    def test_04_runs_board_names_a_run_that_does_not_add_up(self):
        if 'pb.payruns' not in self.env:
            self.skipTest('the Runs board is not installed here')
        run = self._unbalanced_run()
        items = self.env['pb.payruns'].learn_right_now({})
        hits = [i for i in items if i['key'] == 'not_balanced'
                and 'Guide Unbalanced Run' in i['text']['en']]
        self.assertEqual(len(hits), 1, items)
        self.assertIn('Guide Scheme', hits[0]['text']['en'])
        self.assertIn('Guide Scheme', hits[0]['text']['vi'])
        self.assertIn('897,000', hits[0]['text']['en'])
        self.assertIn('897.000', hits[0]['text']['vi'])
        action = hits[0]['action']
        # LEARNREV P2 §6.3/6.4: the shape the panel's openHub / doAction take.
        if action['kind'] == 'open':
            self.assertEqual(action['lens'], 'treatment')
            self.assertEqual(action['context'], {'pb_config': self.config.id})
            self.assertNotIn('config_id', action)
        else:
            self.assertEqual(action['res_id'], run.id)
        self.assertNotIn('ok', [i['key'] for i in items])
        # The same item through the Guide, in Vietnamese.
        out = self._guide('vi_VN', key='payruns')
        self.assertTrue(out['right_now']['ok'], out['missing'])
        texts = [i['text'] for i in out['right_now']['items']
                 if i['key'] == 'not_balanced']
        self.assertTrue(any('Guide Scheme' in t and 'không khớp' in t for t in texts),
                        texts)

    # ------------------------------------------------------------ all eight
    def test_05_every_screen_answers_in_both_languages(self):
        for key in ('treatment', 'mapping', 'runpayroll', 'payruns', 'payslips',
                    'approvals', 'dashboard', 'formula'):
            for lang in ('en_US', 'vi_VN'):
                out = self._guide(lang, key=key)
                self.assertTrue(out['screen']['purpose'], key)
                self.assertTrue(out['screen']['path'], key)
                self.assertTrue(out['fields'], key)
                self.assertTrue(all(f['column'] for f in out['fields']), key)
                self.assertFalse([m for m in out['missing']
                                  if not m.startswith('right_now')], (key, lang))
                self.assertEqual(out['doors']['station'], key)

    # ------------------------------------------------------------ T6
    def test_06_board_value_types_are_translated(self):
        board = self.config.with_context(lang='vi_VN').value_kind_board()
        options = {o['value']: o['label'] for o in board['options']}
        self.assertEqual(len(options), 9)
        self.assertEqual(options['money'], 'Số tiền (tiền tệ)')
        self.assertEqual(options['quantity'], 'Số lượng (giờ, ngày)')
        english = {o['value']: o['label'] for o in
                   self.config.with_context(lang='en_US').value_kind_board()['options']}
        self.assertEqual(english['money'], 'Amount (currency)')

    # ------------------------------------------------------------ T7
    def test_07_a_screen_without_a_manifest_still_answers(self):
        out = self._guide('en_US', key='hub_home')
        self.assertEqual(out['missing'], ['no manifest for this screen yet'])
        self.assertEqual(out['screen']['name'], 'Home')
        self.assertTrue(out['screen']['path'])
        self.assertEqual(out['fields'], [])
        self.assertIn('tasks', out['doors'])
        out = self._guide('vi_VN', key='no_such_screen')
        self.assertEqual(out['missing'], ['no manifest for this screen yet'])
        self.assertEqual(out['screen']['name'], 'no_such_screen')

    # ------------------------------------------------------------ PAYAI DESK P1
    def test_08_line_tabs_and_tab_keys(self):
        if 'pb.time.hub' not in self.env:
            self.skipTest('the Time screen is not installed')
        for lang, i in (('en_US', 'en'), ('vi_VN', 'vi')):
            out = self._guide(lang, key='wftime')
            self.assertTrue(out['screen']['line'])
            self.assertNotEqual(out['screen']['line'], out['screen']['purpose'])
            self.assertEqual(set(out['screen']['tabs']),
                             {'timeline', 'grid', 'exceptions', 'import', 'clocks'})
            self.assertTrue(all(t[i] for t in out['screen']['tabs'].values()))
            tabs = {f['key']: f.get('tab') for f in out['fields']}
            self.assertTrue(set(filter(None, tabs.values())) <= set(out['screen']['tabs']))
            self.assertTrue(any(tabs.values()))
            self.assertFalse(all(tabs.values()), 'the number on every tab stays untagged')
            task = next(t for t in out['doors']['tasks'] if t['key'] == 'sc_wftime')
            self.assertTrue(task['line'])
            self.assertFalse(task.get('tab'))
        en = self._guide('en_US', key='wftime')['screen']['line']
        self.assertNotEqual(en, self._guide('vi_VN', key='wftime')['screen']['line'])

    def test_09_a_screen_without_the_new_keys_is_unchanged(self):
        out = self._guide('en_US')
        self.assertFalse(out['screen'].get('line'))
        self.assertFalse(out['screen'].get('tabs'))
        self.assertFalse([f['key'] for f in out['fields'] if f.get('tab')])

    def test_10_the_truth_gate_reads_the_new_keys(self):
        from .guide_truth import card_key_errors, task_keys
        tabs = {'a': {'en': 'A', 'vi': 'B'}}
        good = {'line': {'en': 'One line.', 'vi': 'Mot dong.'}, 'tabs': tabs,
                'fields': [{'key': 'f', 'tab': 'a'}], 'tasks': ['x', {'key': 'y', 'tab': 'a'}]}
        self.assertEqual(card_key_errors(good), [])
        self.assertEqual(task_keys(good), ['x', 'y'])
        for bad in (dict(good, line={'en': 'One line.'}),
                    dict(good, line={'en': 'Two. Lines.', 'vi': 'Mot dong.'}),
                    dict(good, line={'en': 'word ' * 20 + 'end.', 'vi': 'Mot dong.'}),
                    dict(good, tabs={'a': {'en': 'A', 'vi': ''}}),
                    dict(good, tasks=[{'key': 'y', 'tab': 'zz'}])):
            self.assertTrue(card_key_errors(bad), bad)

    def test_11_only_a_lazy_screen_answers_later(self):
        lazy = {k for k, m in self.Guide._manifests().items() if m.get('right_now_lazy')}
        self.assertLessEqual(lazy, {'wftime'})
        self.assertNotIn('lazy', self._guide('en_US')['right_now'])
        out = self.Guide.rpc_right_now('no_such_screen')
        self.assertEqual((out['right_now']['items'], out['missing']), ([], ['no manifest for this screen yet']))
