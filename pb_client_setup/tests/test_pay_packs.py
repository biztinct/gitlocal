"""Calendar and pay policy changes through the client and the administrator's review."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from .test_time_packs import TimePackCase


@tagged('post_install', '-at_install')
class TestPayPacks(TimePackCase, TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = ('pb_hr_payroll_formula.group_formula_manager', 'om_hr_payroll.group_hr_payroll_manager')
        cls.env['res.users'].browse(cls.service.env.uid).write({
            'group_ids': [Command.link(cls.env.ref(g).id) for g in groups if cls.env.ref(g, False)]})
        user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Payroll contact', 'login': 'pay-contact@example.invalid', 'company_id': cls.company.id,
            'company_ids': [Command.set(cls.company.ids)],
            'group_ids': [Command.set(cls.env.ref('pb_client_setup.group_cs_client').ids)]})
        contact = cls.env['pb.cs.contact'].create(dict(
            plan_id=cls.plan.id, name=user.name, email=user.login, user_id=user.id))
        cls.plan.main_contact_id = contact
        cls.client = cls.service.with_user(user).with_context(allowed_company_ids=cls.company.ids)

    def scheme(self, country='VN', company=None):
        studio = self.service.env['pb.blueprint.studio'].with_company(company or self.company)
        result = studio.bp_start(dict(name='Monthly ' + country, country_code=country, cycle_type='regular',
                                      template_key='blank', situations={}), 'monthly-%s-%s' % (country, studio.env.company.id))
        self.assertTrue(result.get('ok'), result)
        return self.service.env['pb.formula.blueprint'].browse(result['blueprint_id'])

    def submit(self, pack, value):
        revision = 0
        for step in pack.steps(value):
            field = step['id']
            draft = self.client._change_pack_answer(pack.question.id, revision, 'pack_submit',
                                                    dict(changes={field: value[field]}))
            self.assertEqual(draft.state, 'open')
            revision = draft.revision
        answer = self.client._change_pack_answer(pack.question.id, revision, 'pack_confirm', {})
        self.assertEqual(answer.value, pack.clean(value))
        plan, contact = self.client._document_actor()
        document = self.client._document(plan, contact)
        self.assertIn(pack.question.id, [line.get('question') for line in document['lines']])
        return answer

    def round_trip(self, pack, value, tick):
        before = pack.current(self.company)
        hidden = pack.hidden(self.company, before)
        answer = self.submit(pack, value)
        self.assertEqual(pack.current(self.company), before)
        review = self.service.review_settings()
        row = next(r for r in review['rows'] if r['id'] == answer.id)
        self.assertFalse(row['blocked'], row)
        if tick:
            self.assertEqual([c['code'] for c in row['confirmations']], [tick])
            batch = self.service.change_review(review['token'], 'update', value=[answer.id])
            self.assertEqual(batch['batch_summary'], dict(saved=0, not_saved=1))
            self.assertTrue(self.change(answer, omit=tick)['save_failed'])
            self.assertEqual(pack.current(self.company), before)
        verify = type(pack).verify

        def mismatch(instance, *args):
            with patch.object(instance, 'equal', return_value=False):
                return verify(instance, *args)

        with patch.object(type(pack), 'verify', autospec=True, side_effect=mismatch):
            self.assertIn('Nothing was saved', self.change(answer)['issue'])
        self.assertEqual(pack.current(self.company), before)
        saved = self.change(answer)
        self.assertTrue(saved['can_undo'], saved)
        self.assertEqual(pack.current(self.company), pack.clean(value))
        self.assertEqual(saved['read_back'], pack.lines(pack.clean(value), self.company))
        if saved['confirmations']:
            with self.assertRaises(UserError):
                self.change(answer, 'undo', omit=saved['confirmations'][0]['code'])
        self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')
        self.assertEqual(pack.current(self.company), before)
        self.assertEqual(pack.hidden(self.company, before), hidden)
        self.assertTrue(self.change(answer)['can_undo'])
        return answer

    def test_same_draft_separate_fields_and_undo(self):
        close = self.pack('py_03')
        pay = self.pack('py_02')
        from odoo.addons.pb_blueprint.models import blueprint_calendar, payday
        for pack in (pay, close):
            self.assertTrue(pack.later(self.company))
            self.assertIn('no draft', pack.blocked(self.company))
        scheme = self.scheme()
        foreign = self.scheme('IN', self.other)
        original = foreign.calendar_json
        studio = self.service.env[close.model]
        with patch.object(type(studio), '_has_payslips', return_value=True):
            for pack in (pay, close):
                self.assertIn('payslips', pack.blocked(self.company))
        with patch.object(payday, 'MAX_DAYS_BEFORE', 7), patch.object(
                blueprint_calendar, 'LATE_POLICIES', ('next_cycle', 'new_policy')):
            self.assertEqual(close.choices(self.company)['days_before']['max'], 7)
            self.assertIn('new_policy', close.choices(self.company)['late_inputs'])
        self.assertEqual(set(close.choices(self.company)['rule']), set(payday.CUTOFF_RULES))
        self.assertEqual(close.next_step(dict(rule='before_payday'))['id'], 'days_before')
        for bad in [dict(rule='fixed', day=29), dict(rule='fixed', day=0), dict(rule='fixed', day=True),
                    dict(rule='before_payday', days_before=21), dict(rule='before_payday', day=3),
                    dict(rule='last_working', day=10), dict(rule='last_working', late_inputs='skip')]:
            with self.assertRaises(UserError) as error:
                close.clean(dict({'late_inputs': 'reopen'}, **bad))
            self.assertTrue(error.exception.time_box['field'])
        self.assertEqual(close.from_answer({'rows': [{'0': '21', '2': 'extra pay run'}]}),
                         dict(rule='fixed', day=21, late_inputs='off_cycle'))
        self.assertEqual(self.plan._sheet_value(close.question, 'Last working day | | next pay'),
                         dict(rule='last_working', late_inputs='next_cycle'))
        self.assertTrue(studio.bp_calendar_save(scheme.config_id.id, calendar={
            'cutoff_days_before': 13, 'cutoff_day': 17}, payment={'bank_id_type': 'swift'},
            revision=scheme.revision)['ok'])
        pay_answer = self.round_trip(pay, dict(rule='fixed', day=28), None)
        earlier = scheme.revision
        value = dict(rule='before_payday', days_before=0, late_inputs='off_cycle')
        self.assertIn('Monthly VN', str(pay.lines(pay.current(self.company), self.company)))
        self.assertIn('changes close', close.example(value, self.company, {}))
        answer = self.round_trip(close, value, 'team_date')
        self.assertGreater(scheme.revision, earlier)
        self.assertEqual(self.plan._check_inputs(pay.question.area_id)[1]['PY-03'].records, scheme.ids)
        self.assertEqual(self.change(pay_answer, 'undo')['kind'], 'draft')
        self.assertEqual(close.current(self.company), value)
        self.assertEqual(studio._calendar_prefs(scheme)[1]['bank_id_type'], 'swift')
        self.assertEqual(foreign.calendar_json, original)
        for item in [dict(rule='last_working', late_inputs='reopen'), dict(rule='fixed', day=28, late_inputs='next_cycle')]:
            close.confirmations = ('team_date',)
            close.apply(item, self.company)
            self.assertEqual(close.current(self.company), item)
        with self.assertRaisesRegex(UserError, 'changed since'):
            self.change(answer, 'undo')
        second = self.scheme('IN')
        self.assertNotEqual(second.config_id.currency_id, scheme.config_id.currency_id)
        for pack in (pay, close):
            self.assertIn('more than one draft', pack.blocked(self.company))
            self.assertFalse(pack.link()['context'])
            with self.assertRaises(UserError):
                pack.apply(value if pack == close else {'rule': 'fixed', 'day': 28}, self.company)

    def test_alert_bounds_shared_scope_and_restore_above_100(self):
        pack = self.pack('py_12')
        if not pack.can_open(self.company):
            self.skipTest('Pay run review is optional.')
        for bad in (-1, 101, 0.5, False, 'on', '1.5%'):
            with self.assertRaises(UserError) as error:
                pack.clean(dict(pb_review_change_pct=bad))
            self.assertEqual(error.exception.time_box['field'], 'pb_review_change_pct')
        self.assertEqual(pack.from_answer({'rows': [{'0': '15%'}]}), dict(pb_review_change_pct=15))
        self.assertEqual(pack.clean(dict(pb_review_change_pct='off')), dict(pb_review_change_pct=0))
        self.assertEqual(pack.clean(dict(pb_review_change_pct='100')), dict(pb_review_change_pct=100))
        with patch.object(pack, '_peer_companies', return_value=[]):
            self.assertFalse(pack.confirmation({}, self.company))
        service = pack.service(self.company)
        service.pb_save_section(pack.ref, dict(pb_review_change_pct=120), in_place=True)
        answer = self.round_trip(pack, dict(pb_review_change_pct=0), 'shared')
        self.assertEqual(pack.service(self.other).pb_read_section(pack.ref), dict(pb_review_change_pct=0))
        service.pb_save_section(pack.ref, dict(pb_review_change_pct=12), in_place=True)
        with self.assertRaisesRegex(UserError, 'changed since'):
            self.change(answer, 'undo')

    def test_payment_list_count_includes_seen_accounts_only_in_this_company(self):
        pack = self.pack('op_16')
        from odoo.addons.pb_pay_delivery.models import other_name
        with patch.object(other_name, 'POLICY', other_name.POLICY + [('new', 'New')]):
            self.assertIn('new', pack.choices(self.company))
        with self.assertRaises(UserError):
            pack.clean(dict(policy='yes'))
        self.assertEqual(pack.preview(dict(choice='yes')), 'Yes')
        for company in (self.company, self.other):
            person = self.env['hr.employee'].with_company(company).create(dict(
                name='Sample worker', company_id=company.id))
            bank = self.env['res.partner.bank'].create(dict(partner_id=person.work_contact_id.id,
                acc_number='TEST%s' % person.id, acc_holder_name='Different holder'))
            person.bank_account_ids = [Command.set(bank.ids)]
            person.action_pb_other_name_seen()
        value = dict(policy='pay')
        tick = pack.confirmation(value, self.company)[0]
        self.assertIn('1', tick['message'])
        self.assertNotIn('Different holder', tick['message'])
        answer = self.round_trip(pack, value, 'pay_other')
        self.assertEqual(self.other.pb_other_name_policy, 'leave_out')
        pack.service(self.company).set_other_name_policy('leave_out')
        with self.assertRaisesRegex(UserError, 'changed since'):
            self.change(answer, 'undo')

    def test_restricted_review_and_two_currencies(self):
        self.pack('py_02')
        self.scheme()
        self.submit(self.pack('py_02'), dict(rule='fixed', day=26))
        self.submit(self.pack('py_03'), dict(rule='last_working', late_inputs='reopen'))
        self.scheme('IN')
        if 'pb.bank.layout.studio' in self.env:
            self.submit(self.pack('op_16'), dict(policy='pay'))
        if 'pb_review_change_pct' in self.env['res.config.settings']._fields:
            self.submit(self.pack('py_12'), dict(pb_review_change_pct=79))
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Setup reader', 'login': 'pay-reader@example.invalid', 'company_id': self.company.id,
            'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})
        self.plan.write(dict(mode='analyst', analyst_id=user.id))
        reader = self.service.with_user(user).with_context(allowed_company_ids=self.company.ids)
        review = reader.review_settings()
        self.assertGreaterEqual(len(review['rows']), 2)
        for row in review['rows']:
            self.assertTrue(row['text'] and row['blocked'] and row['read_only'], row)
            self.assertFalse(row['can_undo'] or row['link']['action'] or row.get('confirmations'), row)
        with self.assertRaises(AccessError):
            reader.change_review(review['token'], 'update')
        if 'pb.bank.layout.studio' in self.env:
            user.write({'group_ids': [Command.link(self.env.ref('base.group_system').id)]})
            self.assertTrue(reader.env.ref('pb_client_setup.q_op_16')._pack().save_access(self.company, dict(policy='pay')))

    def test_history_privacy_and_links(self):
        q = self.service.env.ref('pb_client_setup.q_py_16')
        with self.assertRaisesRegex(UserError, 'nickname'):
            self.client._save_answer(q.id, 0, 'save', {'rows': [{'0': 'Salary 123456'}]})
        answer = self.client._save_answer(q.id, 0, 'save', {'rows': [{'0': 'Salary'}]})
        plan, contact = self.client._document_actor()
        self.assertNotIn('w%s' % answer.id, plan._inventory(contact, question=q))
        with patch.object(type(plan), '_connection') as connection:
            for key in ('py_02', 'py_03', 'py_12', 'op_16'):
                topic = plan.env.ref('pb_client_setup.q_' + key)
                self.assertEqual(plan._read_pack_words(topic, topic._pack(), {}, 'Pay Alex on day 26.'), ({}, False))
            connection.assert_not_called()
        self.assertIn(q.id, [line.get('question') for line in self.client._document(plan, contact)['lines']])
        for key in ('ns_12', 'ns_20', 'py_23', 'op_17', 'op_19', 'op_23'):
            self.assertNotIn(self.env.ref('pb_client_setup.q_' + key), plan._question_scope(contact))
        sources = self.service.env.ref('pb_client_setup.q_at_06')
        self.assertEqual(sources.area_id, q.area_id)
        if 'pb.blueprint.studio' in self.env:
            scheme = self.scheme()
            link = self.service._manual_link(sources)
            self.assertEqual(link['direct']['params']['config_id'], scheme.config_id.id)
            self.assertEqual(link['direct']['tag'], 'pb_application_sources')
            trial = self.service._manual_link(self.env.ref('pb_client_setup.q_op_21'))
            self.assertEqual(trial['context']['step'], 'test')
            for key, tab in [('py_02', 'calendar'), ('py_03', 'calendar'), ('py_06', 'components')]:
                link = self.service._manual_link(self.env.ref('pb_client_setup.q_' + key))
                self.assertEqual(link['context']['rules_tab'], tab)
                self.assertEqual(link['context']['config_id'], scheme.config_id.id)
            self.scheme('IN')
            self.assertFalse(self.service._manual_link(sources)['direct'])
            self.assertFalse(self.service._manual_link(self.env.ref('pb_client_setup.q_op_21'))['context'])
        self.assertFalse(self.service._manual_link(self.env.ref('pb_client_setup.q_py_27'))['action'])
        with patch.object(type(self.service.env), 'ref', return_value=False):
            self.assertFalse(self.service._manual_link(q)['action'])

    def test_migration_only_reopens_undecided_legacy_answers(self):
        answers = self.env['pb.cs.answer'].create([
            dict(plan_id=self.plan.id, question_id=self.env.ref('pb_client_setup.q_' + key).id,
                 revision=2, state='answered', value=data) for key, data in (
                     ('py_03', {'rows': [{'0': '23', '2': 'next pay'}]}),
                     ('py_12', {'rows': [{'0': '15%'}]}), ('op_16', {'choice': 'no'}),
                     ('op_17', {'rows': [{'0': 'Earlier fund'}]}))])
        previous = answers.mapped('value')
        self.env['pb.cs.requirement'].create(dict(answer_id=answers[1].id, revision=2, decision='updated'))
        spec = spec_from_file_location('pay_migration', Path(__file__).parents[1] / 'migrations/19.0.15.0.0/post-migrate.py')
        migration = module_from_spec(spec)
        spec.loader.exec_module(migration)
        for attempt in range(2):
            migration.migrate(self.env.cr, '19.0.14.3.7')
        self.assertEqual(answers.mapped('value'), previous)
        self.assertEqual(answers.mapped('state'), ['open', 'answered', 'open', 'answered'])
        self.assertIn('Earlier fund', str(self.service.review_settings()['later']))
