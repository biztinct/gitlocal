"""Calendar and pay policy changes through the client and the administrator's review."""
from contextlib import closing
from datetime import date
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from .test_time_packs import TimePackCase


@tagged('post_install', '-at_install')
class TestPayPacks(TimePackCase, TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = ('pb_hr_payroll_formula.group_formula_manager', 'om_hr_payroll.group_hr_payroll_manager',
                  'pb_comp_ben.group_comp_head')
        cls.env['res.users'].browse(cls.service.env.uid).write({
            'group_ids': [Command.link(cls.env.ref(g).id) for g in groups if cls.env.ref(g, False)]})
        user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Payroll contact', 'login': 'pay-contact@example.invalid',
            'email': 'pay-contact@example.invalid', 'company_id': cls.company.id,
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
            data = dict(changes={field: value[field]})
            if pack.name == 'pay_month_dates' and field == 'rows':
                # The page always says which scheme supplied the table it shows.
                data['rows_scheme_id'] = value.get('scheme_id')
            draft = self.client._change_pack_answer(pack.question.id, revision, 'pack_submit', data)
            self.assertEqual(draft.state, 'open')
            revision = draft.revision
        answer = self.client._change_pack_answer(pack.question.id, revision, 'pack_confirm', {})
        self.assertEqual(answer.value, pack.clean(value))
        plan, contact = self.client._document_actor()
        document = self.client._document(plan, contact)
        self.assertIn(pack.question.id, [line.get('question') for line in document['lines']])
        return answer

    def round_trip(self, pack, value, tick):
        before = pack.current(self.company, value)
        hidden = pack.hidden(self.company, before)
        answer = self.submit(pack, value)
        self.assertEqual(pack.current(self.company, value), before)
        review = self.service.review_settings()
        row = next(r for r in review['rows'] if r['id'] == answer.id)
        self.assertFalse(row['blocked'], row)
        if tick:
            self.assertEqual([c['code'] for c in row['confirmations']], [tick])
            batch = self.service.change_review(review['token'], 'update', value=[answer.id])
            self.assertEqual(batch['batch_summary'], dict(saved=0, not_saved=1))
            self.assertTrue(self.change(answer, omit=tick)['save_failed'])
            self.assertEqual(pack.current(self.company, value), before)
        verify = type(pack).verify

        def mismatch(instance, *args):
            with patch.object(instance, 'equal', return_value=False):
                return verify(instance, *args)

        with patch.object(type(pack), 'verify', autospec=True, side_effect=mismatch):
            self.assertIn('Nothing was saved', self.change(answer)['issue'])
        self.assertEqual(pack.current(self.company, value), before)
        saved = self.change(answer)
        self.assertTrue(saved['can_undo'], saved)
        self.assertEqual(pack.current(self.company, value), pack.clean(value))
        self.assertEqual(saved['read_back'], pack.lines(pack.clean(value), self.company))
        if saved['confirmations']:
            with self.assertRaises(UserError):
                self.change(answer, 'undo', omit=saved['confirmations'][0]['code'])
        self.assertEqual(self.change(answer, 'undo')['kind'], 'draft')
        self.assertEqual(pack.current(self.company, value), before)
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
            bank = next(item for item in reader.review_settings()['rows'] if item.get('pack') == 'other_name_account')
            self.assertTrue(bank['read_only'] and bank['blocked'])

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

    def pay_table(self, key):
        self.pack('py_02')
        pack = self.pack(key)
        if not pack._available():
            self.skipTest('The owning app is optional.')
        return pack

    def enable_days(self, scheme, days=0):
        workspace = scheme.application_source_workspace()
        scheme.application_save_sources(workspace['stamp'], dict(
            application_data_enabled=True, application_effective_from='2026-01-01',
            fixed_standard_days=days), [])

    def activate(self, scheme):
        from odoo.addons.pb_hr_payroll_formula.models.scheme_proposal import SCHEME_APPLY_KEY, SCHEME_APPLY_TOKEN
        approved = scheme.with_context(**{SCHEME_APPLY_KEY: SCHEME_APPLY_TOKEN})
        approved.action_activate()
        return approved

    def test_client_applies_tax_year_row(self):
        from .common import application_client, application_offer, apply_offer, refuse_offer
        pack = self.pay_table('py_19')
        config = self.scheme().config_id
        client = application_client(self, 'everyday')
        answer, card = application_offer(client, pack.question, dict(rows=[dict(scheme_id=config.id, month='4')]))
        self.assertTrue(card['team'])
        refuse_offer(self, client, answer, 'team will check', lambda: config.tax_year_start_month)
        application_client(self, 'all')
        plan, contact = client._answer_actor()
        apply_offer(self, client, answer, plan._application_card(answer, contact))
        self.assertEqual(config.tax_year_start_month, '4')

    def test_tax_year_month_warning_scope_and_undo(self):
        pack = self.pay_table('py_19')
        self.assertTrue(pack.later(self.company))
        first, second = self.scheme().config_id, self.scheme('IN').config_id
        foreign = self.scheme('ID', self.other).config_id
        options = pack.choices(self.company)
        self.assertEqual(options['options'], dict(pack.service(self.company)._tax_year_payload(first)['options']))
        self.assertEqual([s['currency'] for s in options['schemes']], ['VND', 'INR'])
        self.assertFalse(pack.later(self.company))
        for bad in [True, '0', 13, [], 'April']:
            with self.assertRaises(UserError) as error:
                pack.clean(dict(rows=[dict(scheme_id=first.id, month=bad)]))
            self.assertEqual(error.exception.time_box['field'], 'month')
        value = dict(rows=[dict(scheme_id=first.id, month='4'), dict(scheme_id=second.id, month='7')])
        for ident in (first.id, foreign.id):
            with self.assertRaises(UserError):
                pack.clean(dict(rows=[value['rows'][0], dict(scheme_id=ident, month='1')]))
        person = self.env['hr.employee'].with_company(self.company).create(dict(name='Test worker', company_id=self.company.id))
        slip = self.env['hr.payslip'].with_company(self.company).create(dict(
            name='Finished pay', employee_id=person.id, formula_config_id=first.id,
            date_from='2026-01-01', date_to='2026-01-31'))
        slip.write({'state': 'done'})
        warning = first._pb_tax_year_change_warning('4')
        self.assertTrue(warning)
        self.assertIn(warning, pack.confirmation(value, self.company)[0]['message'])
        studio = type(pack.service(self.company))
        original = studio.save_tax_year_start
        calls = []

        def record(service, config_id, month, confirmed=False):
            self.assertFalse(service.env.su)
            calls.append((config_id, confirmed))
            return original(service, config_id, month, confirmed=confirmed)

        with patch.object(studio, 'save_tax_year_start', record):
            with self.assertRaises(UserError):
                pack.apply(value, self.company)
            self.assertFalse(calls)
            answer = self.round_trip(pack, value, 'scheme_%s' % first.id)
            self.assertTrue(calls)
            self.assertEqual(set(calls), {(first.id, True), (second.id, False)})
        self.assertEqual(foreign.tax_year_start_month, '1')
        self.assertTrue(pack.service(self.company).save_tax_year_start(second.id, '7')['unchanged'])
        pack.service(self.company).save_tax_year_start(second.id, '8')
        with self.assertRaisesRegex(UserError, 'changed since'):
            self.change(answer, 'undo')

    def test_normal_days_scoped_stamps_atomicity_and_hidden_number(self):
        pack = self.pay_table('at_06')
        first, second = self.scheme().config_id, self.scheme('IN').config_id
        foreign = self.scheme('ID', self.other).config_id
        self.assertTrue(pack.later(self.company))
        self.enable_days(first, 19)
        self.enable_days(foreign)
        self.assertEqual(pack.target_ids(self.company, {}), first.ids)
        self.enable_days(second)
        self.activate(first)
        self.assertFalse(pack.later(self.company))
        self.assertEqual(pack.choices(self.company)['schemes'][0]['status'], 'Live')
        self.assertEqual(set(pack.choices(self.company)['options']), {'calendar', 'fixed'})
        value = dict(rows=[dict(scheme_id=s.id, standard_day_basis='fixed', fixed_standard_days=n)
                           for s, n in [(first, 21.5), (second, 22)]])
        for bad in (True, 'NaN', 'Infinity', 0, -1, '2.00001', 'ten'):
            with self.assertRaises(UserError) as error:
                pack.clean(dict(rows=[dict(value['rows'][0], fixed_standard_days=bad), value['rows'][1]]))
            self.assertEqual(error.exception.time_box['field'], 'fixed_standard_days')
        before = pack.current(self.company)
        model = type(first)
        real_save = model.application_save_sources
        writes = []

        def save(scheme, stamp, settings, changes):
            self.assertFalse(scheme.env.su)
            self.assertEqual(set(settings), {'standard_day_basis', 'fixed_standard_days'})
            self.assertEqual(changes, [])
            self.assertEqual(stamp, scheme._application_settings_stamp())
            writes.append(scheme.id)
            if len(writes) == 2:
                raise UserError('Second scheme refused.')
            return real_save(scheme, stamp, settings, changes)

        with patch.object(model, 'application_save_sources', save):
            pack.confirmations = ('scheme_%s' % first.id,)
            with self.assertRaisesRegex(UserError, 'Second scheme'):
                pack.apply(value, self.company)
        self.assertEqual(writes, [first.id, second.id])
        self.assertEqual(pack.current(self.company), before)
        self.assertEqual(first.fixed_standard_days, 19)
        answer = self.round_trip(pack, value, 'scheme_%s' % first.id)
        self.assertEqual(foreign.standard_day_basis, 'calendar')
        for scheme in [first, second]:
            self.assertTrue(scheme.application_data_enabled)
            self.assertEqual(str(scheme.application_effective_from), '2026-01-01')
            self.assertEqual(scheme.payroll_basis, 'contractual')
        second.application_save_sources(second._application_settings_stamp(), dict(fixed_standard_days=20), [])
        with self.assertRaisesRegex(UserError, 'changed since'):
            self.change(answer, 'undo')

    def test_archived_scheme_does_not_block_a_replacement(self):
        pack = self.pay_table('py_19')
        first = self.scheme().config_id
        second = self.scheme('IN').config_id
        original = dict(rows=[dict(scheme_id=s.id, month='5') for s in [first, second]])
        answer = self.submit(pack, original)
        self.assertTrue(self.change(answer)['can_undo'])
        self.activate(first).action_archive()
        archived = next(row for row in self.service.review_settings()['rows'] if row['id'] == answer.id)
        self.assertIn('Monthly VN', str(archived['read_back']))
        self.assertIn('changed', archived['blocked'])
        with self.assertRaises(UserError):
            self.change(answer, 'undo')
        self.client._change_pack_answer(pack.question.id, answer.revision, 'pack_change', {})
        plan, contact = self.client._document_actor()
        edit = plan._pack_pending_edit(answer)
        value = dict(rows=[dict(scheme_id=second.id, month='6')])
        self.client._change_pack_answer(pack.question.id, answer.revision, 'pack_submit',
                                        dict(edit_id=edit.id, edit_revision=edit.revision, changes=value))
        self.assertEqual(answer.value, original)
        changed = self.client._change_pack_answer(pack.question.id, answer.revision, 'pack_confirm',
                                                  dict(edit_id=edit.id, edit_revision=edit.revision))
        self.assertEqual(changed.value, value)
        self.assertIn('June', str(self.client._document(plan, contact)['lines']))

    def test_calendar_suggestions_follow_both_saved_corrections(self):
        dates = self.pay_table('py_04')
        scheme = self.scheme()
        pay, close = self.pack('py_02'), self.pack('py_03')
        # Use working days in January and ensure both require an actual save.
        payday = 22 if pay.current(self.company).get('day') != 22 else 21
        cutoff = 20 if close.current(self.company).get('day') != 20 else 19
        for pack, original, day in [
                (pay, dict(rule='fixed', day=28), payday),
                (close, dict(rule='fixed', day=25, late_inputs='next_cycle'), cutoff)]:
            answer = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=pack.question.id,
                state='answered', revision=1, value=original, answered_by=self.plan.main_contact_id.user_id.id))
            corrected = dict(original, day=day)
            decision = self.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
                decision='accepted', reviewed=corrected, accepted_correction=corrected,
                correction_base=dict(value=original)))
            self.assertTrue(self.change(answer)['can_undo'])
            self.assertEqual(decision.records, scheme.ids)
            self.assertEqual(pack.current(self.company)['day'], day)
            self.assertEqual(answer.value, original)
        studio = self.service.env['pb.blueprint.studio']
        with patch.object(type(studio), '_company_calendar', return_value=(set(range(5)), set(), 'Weekdays', True)):
            row, = dates.suggestions(self.company, scheme.config_id.id, '2027-01-01', 1)
        self.assertEqual(row['cutoff_date'], '2027-01-%02d' % cutoff)
        self.assertEqual(row['pay_date'], '2027-01-%02d' % payday)
        self.assertFalse(dates.payday_source(self.company, scheme.config_id.id, [row]))

    def test_month_dates_from_answers_holiday_and_closed_rows(self):
        pack = self.pay_table('py_04')
        scheme = self.scheme()
        self.assertTrue(pack.later(self.company))
        self.submit(self.pack('py_02'), dict(rule='fixed', day=25))
        self.submit(self.pack('py_03'), dict(rule='before_payday', days_before=2, late_inputs='next_cycle'))
        self.assertFalse(pack.later(self.company))
        studio = self.service.env['pb.blueprint.studio']
        with patch.object(type(studio), '_company_calendar', return_value=(
                set(range(5)), {date(2027, 1, 25)}, 'Weekdays', True)):
            rows = pack.suggestions(self.company, scheme.config_id.id, '2027-01-01', 2)
        self.assertEqual((rows[0]['cutoff_date'], rows[0]['pay_date']), ('2027-01-20', '2027-01-22'))
        self.assertIn('22 Jan 2027', str(pack.lines(dict(scheme_id=scheme.config_id.id, rows=rows), self.company)))
        for key, bad in [('month', '2027-01-02'), ('pay_date', '2027-01-19'), ('cutoff_date', '2027-02-29'),
                         ('reminder_offset_days', '-1'), ('reminder_offset_days', '1.5')]:
            with self.assertRaises(UserError) as error:
                pack.clean(dict(rows=[dict(rows[0], **{key: bad})]))
            self.assertEqual(error.exception.time_box['field'], key)
            if key != 'month':
                self.assertIn('January 2027', str(error.exception))
                self.assertEqual(error.exception.time_box['row'], 0)
        with self.assertRaises(UserError):
            pack.clean(dict(rows=[rows[0], rows[0]]))
        other = self.scheme('IN')
        with self.assertRaises(UserError):
            pack.clean(dict(rows=rows))
        self.assertEqual(pack.steps({})[0]['id'], 'scheme_id')
        self.assertNotEqual(other.config_id.currency_id, scheme.config_id.currency_id)
        self.assertEqual(len(pack.choices(self.company)['schemes']), 2)
        service = pack.service(self.company)
        existing = service.build_year(11, 21, '2027-01-01', months=1)['ids'][0]
        service.set_state(existing, 'closed')
        value = dict(scheme_id=scheme.config_id.id, rows=rows)
        with self.assertRaisesRegex(UserError, 'closed'):
            pack.clean(value)
        fixed = pack.suggestions(self.company, other.config_id.id, '2027-01-01', 1)[0]
        self.assertEqual(fixed['pay_date'], '2027-01-21')
        self.assertEqual(pack.clean(dict(scheme_id=other.config_id.id, rows=[fixed]))['rows'], [fixed])

    def test_month_dates_restore_only_created_months_and_reminders(self):
        pack = self.pay_table('py_04')
        scheme = self.scheme()
        self.submit(self.pack('py_02'), dict(rule='fixed', day=25))
        self.scheme('IN')
        service = pack.service(self.company)
        service.set_reminders(False)
        existing = service.build_year(12, 14, '2042-01-01', months=1, offsets='4, 2')['ids'][0]
        foreign = pack.service(self.other).build_year(10, 20, '2042-02-01', months=1)['ids'][0]
        service.save_month(existing, dict(notes='Keep this note'))
        value = dict(scheme_id=scheme.config_id.id, rows=[
            dict(month='2042-01-01', cutoff_date='2042-01-25', pay_date='2042-01-31', reminder_offset_days='5,2,0'),
            dict(month='2042-02-01', cutoff_date='2042-02-20', pay_date='2042-02-20', reminder_offset_days='2,0')])
        self.assertFalse(pack.confirmation(value, self.company))
        service.set_reminders(True)
        calendar = type(pack._calendar(self.company))
        with patch.object(calendar, '_recipients', return_value=[]):
            self.assertIn('Nobody on the pay team', pack.confirmation(value, self.company)[0]['message'])
        with patch.object(calendar, '_recipients', return_value=['pay@example.invalid']):
            self.assertIn('1', pack.confirmation(value, self.company)[0]['message'])
        original_dates = pack.current(self.company, value)['rows'][0]
        answer = self.round_trip(pack, value, 'reminders')
        self.assertTrue(service.get_board(2042)['reminders_on'])
        self.assertEqual(pack._calendar(self.company).browse(existing).notes, 'Keep this note')
        self.assertEqual(str(pack._calendar(self.other).browse(foreign).pay_date), '2042-02-20')
        self.env['hr.payslip.run'].with_company(self.company).create(dict(name='Pay run', date_start='2042-02-01', date_end='2042-02-28'))
        result = self.change(answer, 'undo')
        self.assertIn('February 2042 was kept because it already has a pay run.', result['undone'])
        january, february = pack.current(self.company, value)['rows']
        self.assertEqual(january, original_dates)
        self.assertEqual(february, value['rows'][1])
        original = pack._calendar(self.company).browse(existing)
        self.assertEqual(original.reminder_offset_days, '4, 2')
        self.assertEqual(original.notes, 'Keep this note')

    def test_month_review_warns_before_save_and_undo_keeps_only_protected_months(self):
        pack = self.pay_table('py_04')
        scheme = self.scheme().config_id
        self.submit(self.pack('py_02'), dict(rule='fixed', day=25))
        service = pack.service(self.company)
        service.set_reminders(False)
        closed = service.build_year(10, 20, '2049-02-01', months=1)['ids'][0]
        service.set_state(closed, 'closed')
        rows = pack.suggestions(self.company, scheme.id, '2049-01-01', 4)
        answer = self.submit(pack, dict(scheme_id=scheme.id, rows=rows))
        token = self.service.review_settings()['token']
        employee = self.env['hr.employee'].with_company(self.company).create(dict(
            name='Calendar test', company_id=self.company.id))
        self.env['hr.payslip'].with_company(self.company).create(dict(
            employee_id=employee.id, name='Individual pay', company_id=self.company.id,
            date_from='2049-01-01', date_to='2049-01-31', payslip_run_id=False))
        with self.assertRaisesRegex(UserError, 'Open the review again'):
            self.service.change_review(token, 'apply', answer.id)
        draft = next(r for r in self.service.review_settings()['rows'] if r['id'] == answer.id)
        self.assertIn('January 2049 already has a payslip.', draft['month_notice'])
        self.assertIn('February 2049 is closed.', draft['month_notice'])
        self.assertNotIn('March', draft['month_notice'])
        self.assertTrue(self.change(answer)['can_undo'])
        first, second, third, fourth = pack.target_ids(self.company, answer.value)
        self.assertEqual(second, closed)
        service.set_state(third, 'closed')
        result = self.change(answer, 'undo')
        self.assertIn('January 2049 was kept because it already has a payslip.', result['undone'])
        for month in ('February', 'March'):
            self.assertIn(month + ' 2049 was kept because it is closed.', result['undone'])
        self.assertEqual(pack.target_ids(self.company, answer.value), [first, second, third])
        self.assertFalse(pack._calendar(self.company).browse(fourth).exists())
        refreshed = next(r for r in self.service.review_settings()['rows'] if r['id'] == answer.id)
        self.assertEqual(refreshed['undone'], result['undone'])
        self.assertFalse(result['month_notice'])
        self.assertFalse(refreshed['month_notice'])
        service.save_month(first, {'reminder_offset_days': '9,3'})
        changed = next(r for r in self.service.review_settings()['rows'] if r['id'] == answer.id)
        self.assertIn('January 2049 already has a payslip.', changed['month_notice'])
        self.assertNotIn('February 2049', changed['month_notice'])

    def test_calendar_prerequisites_do_not_grant_payroll_or_document_access(self):
        dates = self.pay_table('py_04')
        scheme = self.scheme().config_id
        self.enable_days(scheme)
        user = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Setup administrator', login='calendar-setup@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)], group_ids=[Command.set(self.env.ref('base.group_system').ids)]))
        plan = self.plan.with_user(user).with_context(allowed_company_ids=self.company.ids)
        self.assertFalse(plan.env.su)
        self.assertNotIn(dates.question, plan._question_scope(False))
        pay = self.pack('py_02')
        answer = self.submit(pay, dict(rule='fixed', day=15))
        self.assertIn(dates.question, plan._check_inputs(pay.question.area_id)[0])
        self.assertIn(dates.question, self.client._answer_for(dates.question.id)[2])
        self.assertEqual(dates._answers(self.company)['PY-02'], answer)
        self.assertFalse(dates._answers(self.company)['PY-02'].env.su)
        # A pending file suggestion must still exclude this payday. The
        # calendar can check the flag without reading the private text.
        line = self.env['pb.cs.line'].create(dict(plan_id=self.plan.id, area_id=pay.question.area_id.id,
            author_id=self.env.uid, statement='Payday suggestion', quote='Private example', source='files',
            kind='manual', target_id=pay.question.id, accepted_id=answer.id, accepted_revision=answer.revision))
        self.assertNotIn('PY-02', dates._answers(self.company))
        line.accepted_revision = answer.revision - 1
        self.assertIn('PY-02', dates._answers(self.company))
        for model in ('hr.formula.config', 'pb.cs.line'):
            with self.assertRaises(AccessError):
                plan.env[model].search_count([])
        with self.assertRaises(AccessError):
            self.service.env['pb.cs.line'].search_count([])

    def test_pay_tables_history_private_reader_and_analyst(self):
        tax, days, dates = (self.pay_table(key) for key in ('py_19', 'at_06', 'py_04'))
        scheme = self.scheme().config_id
        self.enable_days(scheme)
        self.submit(self.pack('py_02'), dict(rule='fixed', day=24))
        self.submit(tax, dict(rows=[dict(scheme_id=scheme.id, month='3')]))
        self.submit(days, dict(rows=[dict(scheme_id=scheme.id, standard_day_basis='fixed', fixed_standard_days=20)]))
        self.submit(dates, dict(scheme_id=scheme.id, rows=dates.suggestions(self.company, scheme.id, '2045-01-01', 1)))
        for pack in [tax, days, dates]:
            self.assertIn('Earlier answer', pack.preview({'rows': [{'0': 'Earlier answer'}]}))
            with patch.object(type(self.plan), '_connection') as connection:
                self.assertEqual(self.plan._read_pack_words(pack.question, pack, {}, 'Private note'), ({}, False))
                connection.assert_not_called()
        reader = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Setup reader', login='read-pay@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)], group_ids=[Command.set(self.env.ref('base.group_user').ids)]))
        self.plan.write(dict(mode='analyst', analyst_id=reader.id))
        review = self.service.with_user(reader).with_context(allowed_company_ids=self.company.ids).review_settings()
        rows = [r for r in review['rows'] if r.get('pack') in (tax.name, days.name, dates.name)]
        self.assertEqual(len(rows), 3)
        for row in rows:
            self.assertTrue(row['read_only'] and row['blocked'] and row['text'])
            self.assertFalse(row['link']['action'] or row['can_undo'] or row.get('confirmations'))

    def test_pay_table_migration_preserves_values_and_decisions(self):
        answers = self.env['pb.cs.answer'].create([
            dict(plan_id=self.plan.id, question_id=self.env.ref('pb_client_setup.q_' + key).id,
                 revision=3, state='answered', value={'rows': [{'0': 'Previous value', '1': 'Another detail'}]})
            for key in ('py_19', 'at_06', 'py_04')])
        self.env['pb.cs.requirement'].create(dict(answer_id=answers[2].id, revision=3, decision='updated'))
        previous = answers.mapped('value')
        spec = spec_from_file_location('pay_row_migration', Path(__file__).parents[1] / 'migrations/19.0.15.1.0/post-migrate.py')
        migration = module_from_spec(spec)
        spec.loader.exec_module(migration)
        for attempt in range(2):
            migration.migrate(self.env.cr, '19.0.15.0.0')
        self.assertEqual(answers.mapped('state'), ['open', 'open', 'answered'])
        self.assertEqual(answers.mapped('value'), previous)
        for answer in answers:
            self.assertIn('Another detail', answer._explanation())
            self.assertFalse(answer.question_id._pack().read_answer(answer.value))

    def test_tax_year_read_only_and_stale_review(self):
        pack = self.pay_table('py_19')
        scheme = self.scheme().config_id
        value = dict(rows=[dict(scheme_id=scheme.id, month='4')])
        answer = self.submit(pack, value)
        review = self.service.review_settings()
        with patch.object(type(pack), '_editable', return_value=False):
            self.assertTrue(pack.save_access(self.company, value))
            with self.assertRaises(UserError):
                pack.apply(value, self.company)
        self.assertEqual(scheme.tax_year_start_month, '1')
        pack.service(self.company).save_tax_year_start(scheme.id, '6')
        with self.assertRaises(UserError):
            self.service.change_review(review['token'], 'apply', answer.id)
        self.assertEqual(scheme.tax_year_start_month, '6')
        self.assertEqual(pack.implementer_link()['action'],
                         'pb_statutory.action_pb_statutory' if self.env.ref('pb_statutory.action_pb_statutory', False) else False)

    def test_calendar_undo_skips_a_month_already_removed(self):
        pack = self.pay_table('py_04')
        scheme = self.scheme().config_id
        self.submit(self.pack('py_02'), dict(rule='fixed', day=25))
        service = pack.service(self.company)
        service.set_reminders(False)
        rows = pack.suggestions(self.company, scheme.id, '2043-05-01', 2)
        answer = self.submit(pack, dict(scheme_id=scheme.id, rows=rows))
        self.assertTrue(self.change(answer)['can_undo'])
        first, second = pack.target_ids(self.company, answer.value)
        service.remove_month(first)
        result = self.change(answer, 'undo')
        self.assertEqual(result['undone'], 'This change was undone.')
        self.assertFalse(pack._calendar(self.company).browse([first, second]).exists())

    def test_calendar_undo_preserves_later_history(self):
        pack = self.pay_table('py_04')
        scheme = self.scheme().config_id
        self.submit(self.pack('py_02'), dict(rule='fixed', day=25))
        service = pack.service(self.company)
        service.set_reminders(False)
        rows = pack.suggestions(self.company, scheme.id, '2043-03-01', 2)
        answer = self.submit(pack, dict(scheme_id=scheme.id, rows=rows))
        self.assertTrue(self.change(answer)['can_undo'])
        first, second = pack.target_ids(self.company, answer.value)
        with patch.object(type(pack._calendar(self.company)), 'try_lock_for_update',
                          new=lambda months: months.browse()):
            with self.assertRaisesRegex(UserError, 'Someone else is changing this month'):
                self.change(answer, 'undo')
        service.save_month(second, dict(notes='Keep this new information'))
        row = next(r for r in self.service.review_settings()['rows'] if r['id'] == answer.id)
        self.assertTrue(row['can_undo'])
        self.assertIn('April 2043 has changed since', row['month_notice'])
        service.set_state(first, 'closed')
        with self.assertRaisesRegex(UserError, 'March 2043 is closed.*April 2043 has changed since'):
            self.change(answer, 'undo')
        self.assertEqual(pack.target_ids(self.company, answer.value), [first, second])

    def test_upgraded_pay_questions_in_both_client_languages(self):
        from ..question_wording import stock_wording
        stock = stock_wording()
        questions = ('q_py_03', 'q_py_04', 'q_py_05', 'q_at_06', 'q_py_16', 'q_py_19', 'q_py_27', 'q_wf_03')
        for lang in ('vi_VN', 'id_ID'):
            self.env['res.lang']._activate_lang(lang)
            for key in questions:
                question = self.env.ref('pb_client_setup.' + key)
                for field, translations in stock[key].items():
                    if lang in translations:
                        question.update_field_translations(field, {lang: translations[lang][0]})
            self.env.ref('pb_client_setup.q_py_10').update_field_translations('name', {lang: 'Local title'})
            self.env.ref('pb_client_setup.q_py_10').update_field_translations('detail', {lang: 'Local instructions'})
        action = self.env.ref('pb_client_setup.action_review')
        action.update_field_translations('name', {'vi_VN': 'Đưa vào hệ thống', 'id_ID': 'Terapkan ke sistem'})
        for lang, start in [('vi_VN', 'Đội Singapore'), ('id_ID', 'Tim Singapura')]:
            self.assertTrue(stock['q_py_19']['example'][lang][0].startswith(start))
        for version in ('19.0.15.1.0', '19.0.15.0.0', '19.0.15.1.1'):
            path = Path(__file__).parents[1] / 'migrations' / version / 'post-migrate.py'
            spec = spec_from_file_location('pay_wording', path)
            migration = module_from_spec(spec)
            spec.loader.exec_module(migration)
            for attempt in range(3):
                if attempt == 1:
                    for lang in ('vi_VN', 'id_ID'):
                        self.env.ref('pb_client_setup.q_py_19').update_field_translations(
                            'example', {lang: stock['q_py_19']['example'][lang][1]})
                migration.migrate(self.env.cr, '19.0.14.3.7')
                for lang in ('vi_VN', 'id_ID'):
                    custom = self.env.ref('pb_client_setup.q_py_10').with_context(lang=lang)
                    self.assertEqual((custom.name, custom.detail), ('Local title', 'Local instructions'))
                    for key in questions:
                        question = self.env.ref('pb_client_setup.' + key).with_context(lang=lang)
                        for field, translations in stock[key].items():
                            if lang in translations:
                                self.assertEqual(question[field], translations[lang][-1], (lang, key, field))

        self.assertEqual(action.with_context(lang='vi_VN').name, 'Xem lại cài đặt')
        self.assertEqual(action.with_context(lang='id_ID').name, 'Tinjauan pengaturan')
        for lang in ('vi_VN', 'id_ID'):
            with self.subTest(language=lang), closing(self.env.cr.savepoint()), patch.object(
                    self, 'client', self.client.with_context(lang=lang)):
                dates, days = self.pay_table('py_04'), self.pay_table('at_06')
                scheme = self.scheme().config_id
                self.enable_days(scheme)
                self.submit(self.pack('py_02'), dict(rule='fixed', day=25))
                for key, count in [('q_py_16', 1), ('q_py_27', 1), ('q_at_06', 3), ('q_py_04', 4)]:
                    question = self.env.ref('pb_client_setup.' + key).with_context(lang=lang)
                    self.assertEqual(len(question._columns()), count)
                    old = stock[key]['answer_hint'][lang][0].splitlines()
                    stale = dict(rows=[{str(i): 'Example' for i in range(len(old))}])
                    with self.assertRaises(UserError) as error:
                        question._clean_answer(stale)
                    self.assertIn(old[count], str(error.exception))
                    self.assertEqual(error.exception.time_box, dict(time=True, row=0, field=str(count)))
                    if count == 1:
                        answer = self.client._save_answer(question.id, 0, 'save', dict(rows=[{'0': 'Example'}]))
                        self.assertIn(question._columns()[0]['label'], answer._answer_text())
                self.submit(days, dict(rows=[dict(scheme_id=scheme.id, standard_day_basis='fixed',
                                                 fixed_standard_days=20)]))
                self.submit(dates, dict(scheme_id=scheme.id, rows=dates.suggestions(
                    self.company, scheme.id, '2045-03-01', 1)))
                plan, contact = self.client._document_actor()
                document = self.client._document(plan, contact)
                for key in ('q_py_16', 'q_py_27', 'q_at_06', 'q_py_04'):
                    self.assertIn(self.env.ref('pb_client_setup.' + key).id,
                                  [line['question'] for line in document['lines']])
                review = self.service.review_settings()['rows']
                for pack, label in [(days, 'Normal days'), (dates, 'Changes close on')]:
                    self.assertIn(label, next(row['text'] for row in review if row.get('pack') == pack.name))

    def test_calendar_matches_stay_readable_after_activation(self):
        pay, close = self.pack('py_02'), self.pack('py_03')
        blueprint = self.scheme()
        answers = [self.submit(pack, pack.current(self.company)) for pack in (pay, close)]
        self.service.review_settings()
        for answer in answers:
            decision = self.plan.env['pb.cs.requirement'].search([('answer_id', '=', answer.id)])
            self.assertTrue(decision.before['already'])
        self.activate(blueprint.config_id)
        self.scheme('IN')
        plan, contact = self.client._document_actor()
        for answer in answers:
            row = next(r for r in self.service.review_settings()['rows'] if r['id'] == answer.id)
            self.assertTrue(row['already'])
            self.assertFalse(row['blocked'] or row.get('undo_blocked') or row['can_undo'] or row['link']['action'])
            self.assertTrue(row['matched_at_review'])
            self.assertEqual(row['text'], 'Already set this way')
            self.assertEqual(plan._pack_client_view(answer.question_id, answer)['status'], 'Saved in settings')
            self.assertIn('Monthly VN', str(row['current_lines']))

    def test_recorded_matches_compare_values_not_display_formats(self):
        from datetime import date
        pack = self.pay_table('py_04')
        one = dict(month='2027-01-01', pay_date='2027-01-20', cutoff_date='2027-01-11')
        two = dict(month='2027-02-01', pay_date='2027-02-20', cutoff_date='2027-02-11')
        self.assertTrue(pack.match_equal(dict(rows=[one, two]), dict(rows=[
            two, dict(one, pay_date=date(2027, 1, 20))])))
        self.assertFalse(pack.match_equal(dict(rows=[one, two]), dict(rows=[one, dict(two, pay_date='2027-02-21')])))
        days = self.pay_table('at_06')
        self.assertTrue(days.match_equal(dict(rows=[dict(scheme_id=1, fixed_standard_days=20)]),
                                         dict(rows=[dict(scheme_id=1, fixed_standard_days=20.0)])))
        self.assertTrue(pack.match_equal(dict(day=None), dict(day=False)))
        self.assertFalse(pack.match_equal(dict(steps=[1, 2]), dict(steps=[2, 1])))

    def test_changed_matched_calendar_keeps_live_scheme_and_explains_the_block(self):
        pack = self.pack('py_03')
        blueprint = self.scheme()
        value = pack.current(self.company)
        answer = self.submit(pack, value)
        self.service.review_settings()
        day = 19 if value.get('day') != 19 else 18
        self.assertTrue(self.service.env[pack.model].bp_calendar_save(
            blueprint.config_id.id, dict(cutoff_rule='fixed', cutoff_day=day))['ok'])
        self.activate(blueprint.config_id)
        self.scheme('IN')
        row = next(row for row in self.service.review_settings()['rows'] if row['id'] == answer.id)
        self.assertEqual(row['kind'], 'draft')
        self.assertIn('pay scheme is live', row['blocked'])
        self.assertNotIn('undo', row['blocked'].lower())
        self.assertFalse(row['can_undo'] or row['link']['action'])

    def test_reconfirmed_closing_day_reopens_when_the_setting_changes(self):
        pack = self.pack('py_03')
        blueprint = self.scheme()
        value = dict(rule='fixed', day=19, late_inputs='next_cycle')
        answer = self.submit(pack, value)
        self.assertTrue(self.change(answer)['can_undo'])
        plan, contact = self.client._document_actor()
        revision = answer.revision
        self.client._change_pack_answer(pack.question.id, revision, 'pack_change', {})
        edit = plan._pack_pending_edit(answer)
        # New wording records a new revision with exactly the same settings.
        for action, data in [('pack_read', dict(words='Close on day 19.')),
                             ('pack_submit', dict(changes=dict(rule='fixed'))), ('pack_confirm', {})]:
            answer = self.client._change_pack_answer(pack.question.id, revision, action,
                dict(data, edit_id=edit.id, edit_revision=edit.revision))
        self.assertGreater(answer.revision, revision)
        self.assertEqual(answer.value, value)
        self.client._document(plan, contact)

        def reviewed():
            return next(row for row in self.service.review_settings()['rows'] if row['id'] == answer.id)

        # Even when day 19 matches, the new words need an explicit review.
        pending = reviewed()
        self.assertEqual(pending['kind'], 'draft')
        self.assertEqual(pending['words'], 'Close on day 19.')
        self.assertTrue(pending['comment_pending'])
        self.assertFalse(pending['already'])
        self.assertTrue(self.change(answer)['matched_at_review'])
        self.assertTrue(reviewed()['already'])
        self.assertTrue(self.service.env[pack.model].bp_calendar_save(
            blueprint.config_id.id, dict(cutoff_day=18))['ok'])
        row = reviewed()
        self.assertEqual(row['kind'], 'draft')
        self.assertFalse(row.get('matched_at_review') or row['already'] or row['can_undo'] or row['blocked'])
        self.assertEqual(plan._pack_client_view(answer.question_id, answer)['status'], 'Sent for review')
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(pack.current(self.company)['day'], 19)
        self.change(answer, 'undo')
        self.assertEqual(pack.current(self.company)['day'], 18)

    def test_saved_calendar_identity_and_undo_after_activation_or_payslips(self):
        pay, close = self.pack('py_02'), self.pack('py_03')
        first = self.scheme()
        answers = [self.submit(pay, dict(rule='fixed', day=28)),
                   self.submit(close, dict(rule='fixed', day=19, late_inputs='off_cycle'))]
        for answer in answers:
            self.assertTrue(self.change(answer)['can_undo'])
            saved = self.plan.env['pb.cs.requirement'].search([('answer_id', '=', answer.id)])
            self.assertEqual(saved.before['schemes'], [dict(id=first.config_id.id, name='Monthly VN',
                                                            blueprint=first.id)])
        with patch.object(type(self.service.env[pay.model]), '_has_payslips', return_value=True):
            for answer in answers:
                with self.assertRaisesRegex(UserError, 'payslips'):
                    self.change(answer, 'undo')
        self.activate(first.config_id)
        second = self.scheme('IN')
        original = second.calendar_json
        plan, contact = self.client._document_actor()
        document = self.client._document(plan, contact)
        for answer in answers:
            row = next(item for item in self.service.review_settings()['rows'] if item['id'] == answer.id)
            self.assertFalse(row['can_undo'] or row['link']['action'])
            self.assertIn('no longer a draft', row['undo_blocked'])
            line = next(item for item in document['lines'] if item['question'] == answer.question_id.id)
            view = plan._pack_client_view(answer.question_id, answer)
            for text in (line['statement'], line['quote'], row['text'], str(row['read_back']), str(view['lines'])):
                self.assertIn('Monthly VN', text)
                self.assertNotIn('Monthly IN', text)
            with self.assertRaisesRegex(UserError, 'no longer a draft'):
                self.change(answer, 'undo')
        self.assertEqual(second.calendar_json, original)
        # Pre-upgrade decisions only recorded the blueprint, never a label.
        for answer in answers:
            decision = plan.env['pb.cs.requirement'].search([('answer_id', '=', answer.id)])
            decision.before = {key: value for key, value in decision.before.items() if key != 'schemes'}
            row = next(item for item in self.service.review_settings()['rows'] if item['id'] == answer.id)
            self.assertIn('Monthly VN', str(row['read_back']))
            self.assertNotIn('Monthly IN', str(row['read_back']))

    def test_calendar_write_needs_payroll_rights_and_unused_scheme(self):
        pay, close = self.pack('py_02'), self.pack('py_03')
        scheme = self.scheme()
        original = scheme.calendar_json
        admin = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Settings administrator', login='settings-only@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)], group_ids=[Command.set(self.env.ref('base.group_system').ids)]))
        for pack, value in [(pay, dict(rule='fixed', day=28)),
                            (close, dict(rule='fixed', day=19, late_inputs='off_cycle'))]:
            answer = self.submit(pack, value)
            restricted_service = self.service.with_user(admin).with_context(allowed_company_ids=self.company.ids)
            review = restricted_service.review_settings()
            with self.assertRaisesRegex(UserError, 'Payroll configuration manager'):
                restricted_service.change_review(review['token'], 'apply', answer.id)
            restricted = pack.question.with_env(restricted_service.env)._pack()
            restricted.confirmations = pack.confirmations = ('team_date',)
            with self.assertRaisesRegex(UserError, 'Payroll configuration manager'):
                restricted.apply(value, self.company)
            with patch.object(type(self.service.env[pack.model]), '_has_payslips', return_value=True):
                with self.assertRaisesRegex(UserError, 'payslips'):
                    pack.apply(value, self.company)
        self.assertEqual(scheme.calendar_json, original)

    def test_pay_evidence_is_visible_only_for_lookup(self):
        topic = self.env.ref('pb_client_setup.q_py_06')
        answer = self.client._attach_answer_file(topic.id, 0, 'rules.txt', b'Check monthly pay.')
        text = self.client._save_answer(self.env.ref('pb_client_setup.q_py_16').id, 0, 'save',
                                        dict(rows=[{'0': 'Main salary'}]))
        plan, contact = self.client._document_actor()
        for key, source, record, quote in [('f%s' % answer.file_ids.id, 'files', answer, 'Check monthly pay.'),
                                            ('w%s' % text.id, 'own', text, 'Main salary')]:
            entry = plan.env['pb.cs.line'].create(dict(
                plan_id=plan.id, area_id=record.question_id.area_id.id, author_id=self.client.env.uid,
                statement=quote, quote=quote, source=source, kind='manual', from_question_id=record.question_id.id,
                evidence=[dict(key=key, revision=record.revision, quote=quote)]))
            self.assertNotIn(key, plan._inventory(contact))
            self.assertNotIn(key, plan._inventory(contact, record.question_id))
            self.assertIn(key, plan._inventory(contact, lookup=True))
            line = next(row for row in self.client._document(plan, contact)['lines'] if row['entry'] == entry.id)
            self.assertEqual(line['proof'][0]['quote'], quote)
            self.assertIn(-entry.id, [row['id'] for row in self.service.review_settings()['rows']])
        self.client._save_answer(text.question_id.id, text.revision, 'save', dict(rows=[{'0': 'New account'}]))
        self.assertNotIn(entry, plan._written(contact))

    def test_unchanged_workbook_percentage_keeps_the_saved_decision(self):
        pack = self.pack('py_12')
        if not pack.can_open(self.company):
            self.skipTest('Pay run review is optional.')
        answer = self.submit(pack, dict(pb_review_change_pct=15))
        row = next(item for item in self.service.review_settings()['rows'] if item['id'] == answer.id)
        if row['kind'] == 'draft':
            self.change(answer)
        # Simulate the stored workbook representation before this upgrade.
        answer.write(dict(value={'rows': [{'0': '15%'}]}))
        revision = answer.revision
        self.client._change_pack_answer(pack.question.id, revision, 'pack_change', {})
        plan, contact = self.client._document_actor()
        edit = plan._pack_pending_edit(answer)
        result = self.client._change_pack_answer(pack.question.id, revision, 'pack_confirm',
                                                  dict(edit_id=edit.id, edit_revision=edit.revision))
        self.assertEqual(result.revision, revision)
        self.assertFalse(plan._pack_pending_edit(result))
        self.assertEqual(next(row['kind'] for row in self.service.review_settings()['rows']
                              if row['id'] == result.id), 'updated')
        self.assertIn('15', str(self.client._document(plan, contact)['lines']))

    def test_next_three_paydays_include_the_current_pay_period(self):
        blueprint = self.scheme()
        blueprint.effective_from = '2026-01-01'
        pay = self.pack('py_02')
        value = dict(rule='fixed', day=15)
        studio = self.service.env[pay.model]
        with patch.object(fields.Date, 'context_today', return_value=date(2026, 12, 27)), patch.object(
                type(studio), '_company_calendar', return_value=(set(range(7)), set(), 'Every day', True)):
            self.assertIn('15 Jan 2027, 15 Feb 2027, 15 Mar 2027', pay.example(value, self.company, {}))
            self.assertTrue(studio.bp_calendar_save(blueprint.config_id.id, dict(
                payday_rule='fixed', payday_day=15))['ok'])
            close = self.pack('py_03')
            self.assertIn('15 Jan 2027', close.example(close.current(self.company), self.company, {}))
            first = self.pay_table('py_04').suggestions(self.company, blueprint.config_id.id, months=1)[0]
            self.assertEqual((first['month'], first['pay_date']), ('2026-12-01', '2027-01-15'))

    def test_calendar_examples_checks_and_past_pay_use_the_same_month(self):
        dates, pay = self.pay_table('py_04'), self.pack('py_02')
        blueprint = self.scheme()
        value = dict(rule='fixed', day=15)
        answer = self.submit(pay, value)
        self.assertTrue(self.change(answer)['can_undo'])
        saved = self.plan._check_inputs(pay.question.area_id)[1]
        studio = self.service.env[pay.model]
        with patch.object(fields.Date, 'context_today', return_value=date(2028, 1, 16)), patch.object(
                type(studio), '_company_calendar', return_value=(set(range(7)), set(), 'Every day', True)):
            preview = studio.bp_calendar_data(blueprint.config_id.id)['preview']
            self.assertEqual(preview['date'], '2028-02-15')
            example = pay.example(value, self.company, {})
            self.assertIn('January pay closes on 20 Jan 2028 and is paid on 15 Feb 2028.', example)
            self.assertIn('15 Feb 2028, 15 Mar 2028, 15 Apr 2028', example)
            self.assertEqual(dates.suggestions(self.company, blueprint.config_id.id)[0]['pay_date'], preview['date'])
            self.assertEqual(self.plan._cases_payroll(saved, 0)[0]['outcome'], preview['long'])
            result = self.plan._past_compare('payroll', saved, ['January pay', '2028-01', '2028-02-15'])
            self.assertEqual(result[0], preview['date'])

    def test_suggested_payday_steps_back_into_the_closing_month(self):
        dates = self.pay_table('py_04')
        blueprint = self.scheme()
        calendar = self.company.resource_calendar_id
        calendar.tz = 'Asia/Ho_Chi_Minh'
        # Only create applies a second timezone conversion. Write the exact
        # UTC bounds for 30 April in Vietnam after creating the placeholder.
        holiday = self.env['resource.calendar.leaves'].with_company(self.company).create(dict(
            name='Public holiday', calendar_id=calendar.id, resource_id=False,
            date_from='2127-04-29 17:00:00', date_to='2127-04-30 16:59:59'))
        start = fields.Datetime.to_datetime('2027-04-29 17:00:00')
        end = fields.Datetime.to_datetime('2027-04-30 16:59:59')
        holiday.write(dict(date_from=start, date_to=end))
        holiday.invalidate_recordset(['date_from', 'date_to'])
        self.assertEqual((holiday.date_from, holiday.date_to), (start, end))
        self.submit(self.pack('py_02'), dict(rule='fixed', day=1))
        row = dates.suggestions(self.company, blueprint.config_id.id, '2027-04-01', 1)[0]
        self.assertEqual((row['cutoff_date'], row['pay_date']), ('2027-04-20', '2027-04-29'))
        # The page loads the year's closures together. Compare every month
        # with the unbatched owner calculation, including the local holiday.
        args = self.company, blueprint.config_id.id, '2027-04-01', 12
        expected = dates.suggestions(*args)
        cached = self.pay_table('py_04')
        cached._usual_cache = {}
        leaves = type(holiday)
        with patch.object(leaves, 'search', autospec=True, side_effect=leaves.search) as queries, \
                patch.object(cached, '_confirmed_rules', wraps=cached._confirmed_rules) as answers:
            self.assertEqual(cached.suggestions(*args), expected)
            self.assertEqual(cached.suggestions(*args), expected)
            self.assertEqual(queries.call_count, 1)
            answers.assert_called_once_with(self.company)

    def test_payday_rolls_with_next_month_holidays_and_keeps_relative_closing(self):
        pack = self.pay_table('py_04')
        config = self.scheme().config_id
        self.submit(self.pack('py_02'), dict(rule='fixed', day=15))
        studio = self.service.env['pb.blueprint.studio']

        def calendar(service, scheme, year, month):
            holidays = {date(2027, 4, 15)} if month == 4 else set()
            return set(range(5)), holidays, 'Weekdays', True

        with patch.object(type(studio), '_company_calendar', calendar):
            rows = pack.suggestions(self.company, config.id, '2027-01-01')
            self.assertEqual(len(rows), 12)
            self.assertEqual(pack.clean(dict(rows=rows))['rows'], rows)
            self.assertEqual(rows[2]['pay_date'], '2027-04-14')
            self.assertEqual(rows[-1]['pay_date'], '2028-01-14')
            self.assertIn('closing rule', pack.client_steps(dict(rows=rows))[-1]['hint'])
            for rule, day, cutoff in [('fixed', 5, 'fixed'), ('fixed', 25, 'last_working'),
                                      ('second_last_working', 28, 'last_working'), ('fixed', 20, 'fixed')]:
                prefs = dict(payday_rule=rule, payday_day=day, cutoff_rule=cutoff, cutoff_day=20,
                             cutoff_days_before=0)
                with patch.object(pack, '_rules', return_value=prefs):
                    proposed = pack.suggestions(self.company, config.id, '2027-01-01')
                    self.assertEqual(pack.clean(dict(rows=proposed))['rows'], proposed)
                    self.assertTrue(proposed[0]['pay_date'].startswith('2027-02'))
            self.submit(self.pack('py_03'), dict(rule='before_payday', days_before=0, late_inputs='next_cycle'))
            same = pack.suggestions(self.company, config.id, '2027-01-01', 1)[0]
            self.assertEqual(same['cutoff_date'], same['pay_date'])
        for field, value in [('pay_date', '2072-01-22'), ('cutoff_date', '2020-01-22'), ('month', '9999-12-01')]:
            with self.assertRaises(UserError) as caught:
                pack.clean(dict(rows=[dict(rows[0], **{field: value})]))
            self.assertEqual(caught.exception.time_box['field'], field)
        with self.assertRaisesRegex(UserError, '24 months'):
            pack.clean(dict(rows=rows * 3))

    def test_closed_earlier_payday_and_other_scheme_calendar(self):
        pack = self.pay_table('py_04')
        first = self.scheme()
        answer = self.submit(self.pack('py_02'), dict(rule='fixed', day=15))
        self.assertTrue(self.change(answer)['can_undo'])
        self.activate(first.config_id)
        second = self.scheme('IN')
        studio = self.service.env['pb.blueprint.studio']
        self.assertTrue(studio.bp_calendar_save(second.config_id.id, revision=second.revision,
            calendar=dict(payday_rule='fixed', payday_day=26, cutoff_rule='fixed', cutoff_day=20))['ok'])
        with patch.object(type(studio), '_company_calendar', return_value=(set(range(7)), set(), 'Every day', True)):
            for scheme, expected in [(first, '2027-04-15'), (second, '2027-03-26')]:
                self.assertEqual(pack.suggestions(self.company, scheme.config_id.id, '2027-03-01', 1)[0]['pay_date'], expected)
        self.assertFalse(pack.payday_source(self.company, first.config_id.id))
        value = dict(scheme_id=second.config_id.id, rows=pack.suggestions(self.company, second.config_id.id, '2027-03-01', 2))
        source = pack.client_steps(value)[-1]['choices']['paydaySource']
        self.assertEqual(source['question'], answer.question_id.id)
        self.assertIn(second.config_id.name, source['note'])
        self.assertIn('These dates follow', source['note'])
        march, april = value['rows']
        reminders = dict(april, reminder_offset_days='7,3')
        self.assertEqual(pack.payday_source(self.company, second.config_id.id,
                                            [march, reminders])['note'], source['note'])
        edited = dict(march, cutoff_date='2027-03-10', pay_date='2027-03-16')
        changed = dict(value, rows=[edited, reminders])
        note = pack.client_steps(changed)[-1]['choices']['paydaySource']['note']
        self.assertIn('These dates started from the payday rule of ' + second.config_id.name, note)
        self.assertIn('1 month was changed by hand.', note)
        self.assertIn('2 months were changed by hand.', pack.payday_source(
            self.company, second.config_id.id, [edited, dict(april, cutoff_date='2027-04-10')])['note'])
        dates = self.submit(pack, changed)
        review = next(row for row in self.service.review_settings()['rows'] if row['id'] == dates.id)
        self.assertEqual(review['payday_note'], note)
        self.assertEqual(review['short_summary'], '2 months')
        service = pack.service(self.company)
        ident = service.build_year(20, 25, '2027-03-01', months=1)['ids'][0]
        service.save_month(ident, {'pay_date': '2027-03-15'})
        service.set_state(ident, 'closed')
        rows = pack.suggestions(self.company, second.config_id.id, '2027-03-01', 1)
        value = dict(scheme_id=second.config_id.id, rows=rows)
        self.assertEqual(pack.clean(value), value)
        self.assertEqual(pack.client_steps(value)[-1]['choices']['closed'], {'2027-03-01': rows[0]})
        with self.assertRaisesRegex(UserError, 'closed'):
            pack.clean(dict(value, rows=[dict(rows[0], pay_date='2027-03-21')]))

    def test_branch_does_not_add_questions_or_prevent_undo(self):
        tax, normal, dates = (self.pay_table(key) for key in ('py_19', 'at_06', 'py_04'))
        main = self.scheme()
        self.enable_days(main.config_id)
        answer = self.submit(tax, dict(rows=[dict(scheme_id=main.config_id.id, month='4')]))
        self.assertTrue(self.change(answer)['can_undo'])
        branch = tax.service(self.company).branch_create(main.config_id.id, 'Working copy')
        self.assertTrue(branch['ok'], branch)
        copy = self.service.env['hr.formula.config'].browse(branch['branch_id'])
        for state in ('open', 'merged'):
            if state == 'merged':
                copy.write({'branch_state': state})
            for pack in (tax, normal, dates):
                self.assertEqual(pack._schemes(self.company), main.config_id)
            self.assertEqual(dates.steps({})[0]['id'], 'rows')
            for key in ('py_02', 'py_03'):
                self.assertEqual(self.pack(key)._schemes(self.company), main)
            self.assertTrue(next(row for row in self.service.review_settings()['rows'] if row['id'] == answer.id)['can_undo'])
        self.change(answer, 'undo')
        self.assertEqual(main.config_id.tax_year_start_month, '1')

    def test_live_tax_year_both_warnings_and_manual_rights(self):
        tax, normal, dates = (self.pay_table(key) for key in ('py_19', 'at_06', 'py_04'))
        scheme = self.scheme().config_id
        self.enable_days(scheme)
        self.submit(self.pack('py_02'), dict(rule='fixed', day=25))
        self.activate(scheme)
        value = dict(rows=[dict(scheme_id=scheme.id, month='4')])
        with patch.object(type(scheme), '_pb_tax_year_change_warning', return_value='Finished payslips'):
            warning = tax.confirmation(value, self.company)[0]['message']
            self.assertIn('in use', warning)
            self.assertIn('Finished payslips', warning)
        answer = self.submit(tax, value)
        self.assertTrue(self.change(answer, omit='scheme_%s' % scheme.id)['save_failed'])
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(scheme.tax_year_start_month, '4')
        self.change(answer, 'undo')
        excluded = self.scheme('IN').config_id
        self.assertIn(excluded.name, normal.steps({})[0]['hint'])
        days = self.submit(normal, dict(rows=[dict(scheme_id=scheme.id, standard_day_basis='fixed', fixed_standard_days=23)]))
        months = self.submit(dates, dict(scheme_id=scheme.id, rows=dates.suggestions(self.company, scheme.id, '2047-01-01', 1)))
        user = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Settings reviewer', login='pay-table-reviewer@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)], group_ids=[Command.set(self.env.ref('base.group_system').ids)]))
        restricted = self.service.with_user(user).with_context(allowed_company_ids=self.company.ids)
        for item in (days, months):
            review = restricted.review_settings()
            row = next(line for line in review['rows'] if line['id'] == item.id)
            self.assertTrue(row['read_only'] and row['blocked'])
            with self.assertRaises(UserError):
                restricted.change_review(review['token'], 'apply', item.id)
        self.assertFalse(dates.target_ids(self.company, months.value))
