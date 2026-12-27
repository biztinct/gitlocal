# -*- coding: utf-8 -*-
"""PAYAI DESK P7 — employees and contracts: every answer, and every silence."""
import ast
import base64
import json
from datetime import timedelta
from unittest.mock import patch

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.tests import tagged
from odoo.tools import file_open, mute_logger
from odoo.tools.translate import code_translations

from odoo.addons.biz_approval_workflow.tests.common import build, role_step
from odoo.addons.pb_contracts.models.pb_contracts import STATE_LABEL
from odoo.addons.pb_payroll_ai_insights.tests.common import payai_group_ids

from ..desk import answer as A
from ..desk import checks_people as P
from ..desk import registry as R
from .common import DeskCase, FakeProvider, strings

WAGE = 73519.0
ACCOUNT = '5550099887'
IDENTITY = 'ID4477112'
TYPED = 'Typed reason about a private matter'
BLOCKED = 'Blocked because the team moved in the meantime'
PAY_RUN = "Why is this person missing from this month's pay run?"
PAY_CODES = {'no_contract', 'not_running', 'starts_later', 'ended'}
CHANGE_CODES = {'change_waiting', 'change_failed', 'change_scheduled'}
#: What is said when nothing is wrong (P8).
EVERYDAY = {'pay_run', 'time_off_path', 'time_off_only', 'manager', 'scheme', 'dates', 'bank',
            'login', 'dates_ended'}


class PeopleCase(DeskCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        def user(login, name, *groups, company=None):
            made = cls._user(login, name, company=company,
                             groups=('base.group_user',) + groups)
            made.group_ids = [(4, gid) for gid in payai_group_ids(cls.env)]
            return made

        # reads and changes everything, pay included
        cls.payroll = user('p7_payroll', 'Paula Payroll', 'hr.group_hr_manager',
                           'om_hr_payroll.group_hr_payroll_manager')
        # HR and contracts, but no pay amounts
        cls.people_lead = user('p7_lead', 'Harriet Lead', 'hr.group_hr_manager',
                               'hr_contract.group_hr_contract_manager')
        # HR, and the contracts of their own team only
        cls.narrow = user('p7_narrow', 'Nora Narrow', 'hr.group_hr_user',
                          'hr_contract.group_hr_contract_employee_manager')
        # reads contracts, changes none
        cls.reader = user('p7_reader', 'Rita Reader', 'hr.group_hr_manager',
                          'pb_hr_payroll_base.group_payroll_base_officer',
                          'hr_contract.group_hr_contract_employee_manager')
        cls.line = user('p7_line', 'Liam Line')
        cls.abroad = user('p7_abroad', 'Beatrix Abroad', 'hr.group_hr_manager',
                          'om_hr_payroll.group_hr_payroll_manager',
                          company=cls.other_company)
        Employee = cls.env['hr.employee']
        cls.e_line = Employee.create({'name': 'Liam Line', 'company_id': cls.company.id,
                                      'user_id': cls.line.id})
        cls.worker_login = cls._user('p7_worker', 'Quentin Sample')
        cls.today = fields.Date.context_today(Employee)
        cls.first = cls.today.replace(day=1)
        cls.last = cls.first + relativedelta(months=1, days=-1)
        cls.person = Employee.create({
            'name': 'Quentin Sample', 'company_id': cls.company.id,
            'parent_id': cls.e_line.id, 'user_id': cls.worker_login.id,
            'identification_id': IDENTITY})
        cls.give_bank(cls.person)
        cls.calendar = cls.company.resource_calendar_id or cls.env['resource.calendar'].create(
            {'name': 'Week', 'company_id': cls.company.id})
        cls.contract = cls.make_contract(cls.person)

    @classmethod
    def give_bank(cls, employee):
        partner = employee.work_contact_id or cls.env['res.partner'].create(
            {'name': employee.name})
        employee.bank_account_ids = [(4, cls.env['res.partner.bank'].create(
            {'acc_number': ACCOUNT, 'partner_id': partner.id}).id)]

    @classmethod
    def make_contract(cls, employee, state='open', start=None, end=None, **vals):
        values = dict({
            'name': 'Agreement', 'employee_id': employee.id,
            'company_id': employee.company_id.id, 'wage': WAGE,
            'resource_calendar_id': cls.calendar.id,
            'date_start': start or cls.first - relativedelta(years=1),
            'date_end': end or False}, **vals)
        contract = cls.env['hr.contract'].create(values)
        if state != 'draft':
            contract.write({'state': state})
        return contract

    def fresh(self, name='Uma Untouched', **vals):
        return self.env['hr.employee'].create(dict(
            {'name': name, 'company_id': self.company.id}, **vals))

    def change(self, model='pb.job.change', state='pending', **vals):
        """A change as the product leaves it behind, in this state."""
        base = {'company_id': self.company.id}
        if model == 'pb.contract.proposal':
            base.update(kind='terms', target_model='hr.contract', target_id=self.contract.id,
                        note=TYPED)
        else:
            base.update(employee_id=self.person.id)
            if model in ('pb.job.change', 'pb.pay.change'):
                base.update(contract_id=self.contract.id, reason=TYPED,
                            effective_date=self.today + timedelta(days=20))
        if model == 'pb.bank.change.request':
            base.update(attachment_id=self.env['ir.attachment'].create(
                {'name': 'letter.pdf', 'raw': b'%PDF-1.4'}).id)
        if model == 'pb.job.change':
            base.update(change_pay=True, new_wage=WAGE)
        row = self.env[model].create(dict(base, **vals))
        self.env.flush_all()
        # Straight to the state: the road there is each module's own test.
        self.env.cr.execute('UPDATE %s SET state = %%s WHERE id = %%s' % row._table,
                            (state, row.id))
        self.env.invalidate_all()
        return row

    # ------------------------------------------ a change on the real road
    def road(self, *process_keys):
        """One step, decided by Bob, for these kinds of change."""
        self.hold(self.role_approver, self.bob)
        for key in process_keys:
            with patch.object(self, 'process', self.env['biz.approval.process']._by_key(key)):
                flow, _version = self.workflow(
                    build([role_step('ok', 'approver', scope='company')]))
                self.bind(flow)

    def approve(self, row):
        """Bob says yes through the engine, which then carries the change out."""
        request = self.env['biz.approval.request'].search(
            [('res_model', '=', row._name), ('res_id', '=', row.id)])
        self.assertEqual((len(request), request.state), (1, 'pending'), request.block_reason)
        with mute_logger('odoo.addons.biz_approval_workflow.models.engine'):
            self.engine.with_user(self.bob).with_company(self.company).decide(
                request.id, request.current_step_key, 'approve', 'Agreed')
        self.env.invalidate_all()
        return request

    def sent_job_change(self, user=None, day=None, **vals):
        """Prepared and sent on the product's own screen."""
        if not self.env['biz.approval.binding'].search_count([
                ('company_id', '=', self.company.id), ('process_id.key', '=', 'jobchange')]):
            self.road('jobchange')
        answer = self.env['pb.job.change.board'].with_user(user or self.payroll).with_company(
            self.company).send(dict({
                'employee_id': self.person.id, 'reason_kind': 'promotion', 'reason': TYPED,
                'effective_date': fields.Date.to_string(day or self.today),
                'change_pay': True, 'new_wage': WAGE + 1000}, **vals))
        self.env.invalidate_all()
        return self.env['pb.job.change'].browse(answer['id'])

    def dots(self, user, record):
        return self.desk(user).rpc_spot(record._name, record.ids)

    def codes(self, user, record):
        return set(self.findings(user, record))

    def shut_out(self, user, record):
        look = self.look(user, record)
        self.assertEqual((look['ok'], look['state']), (False, 'no_access'), user.name)
        self.assertEqual(set(look), {'ok', 'state', 'text'})
        text = json.dumps(look)
        for secret in ('Quentin', 'Liam', str(int(WAGE))):
            self.assertNotIn(secret, text)
        self.assertEqual(self.desk(user).rpc_spot(record._name, [record.id]), {})


@tagged('post_install', '-at_install', 'payai_desk')
class TestDeskEmployee(PeopleCase):

    def test_01_nothing_wrong_is_no_problem(self):
        got = self.codes(self.payroll, self.person)
        self.assertFalse(got - EVERYDAY - {'no_scheme'})    # the schemes are the database's
        self.assertEqual(self.desk(self.payroll).rpc_spot('hr.employee', self.person.ids), {})

    def test_02_card(self):
        self.person.job_title = 'Baker'
        look = self.look(self.payroll, self.person)
        self.assertTrue(look['ok'], look)
        self.assertEqual(look['subject']['title'], 'Quentin Sample')
        self.assertIn('Baker', look['subject']['facts_line'])

    def test_03_no_contract(self):
        person = self.fresh()
        got = self.findings(self.payroll, person)['no_contract']['verdict']
        self.assertEqual((got['kind'], got['problem'], got['question']),
                         ('info', True, PAY_RUN))
        self.assertIn(P._month_name(self.env(context={'lang': 'en_US'}), self.first),
                      got['reason'])
        self.assertIn(self.company.name, got['reason'])
        self.assertEqual(self.desk(self.payroll).rpc_spot('hr.employee', person.ids),
                         {person.id: 'No contract with %s runs this month.' % self.company.name})

    def test_04_starts_later(self):
        for state, kanban in (('open', 'normal'), ('draft', 'done')):
            person = self.fresh()
            self.make_contract(person, state=state, start=self.last + timedelta(days=9),
                               kanban_state=kanban)
            got = self.findings(self.payroll, person)
            self.assertEqual(PAY_CODES & set(got), {'starts_later'}, state)

    def test_05_ended(self):
        person = self.fresh()
        for end in (self.first - timedelta(days=40), self.first - timedelta(days=5)):
            self.make_contract(person, state='close', start=end - timedelta(days=20), end=end)
        got = self.findings(self.payroll, person)
        self.assertEqual(PAY_CODES & set(got), {'ended'})
        # the latest of them, not the first
        ends = [f['value'] for f in got['ended']['facts'] if f['label'] == 'Contract ends']
        ctx = R.DeskContext(self.as_user(self.payroll), self.payroll.id)
        self.assertEqual(ends, [ctx.day(self.first - timedelta(days=5))])

    def test_06_ended_this_month_still_counts(self):
        person = self.fresh()
        self.make_contract(person, state='close', end=self.first)
        self.assertFalse(PAY_CODES & self.codes(self.payroll, person))

    def test_07_not_running(self):
        for state, archived in (('draft', False), ('cancel', False), ('open', True)):
            person = self.fresh()
            contract = self.make_contract(person, state=state)
            contract.active = not archived
            got = self.findings(self.payroll, person)
            self.assertEqual(PAY_CODES & set(got), {'not_running'}, state)
        self.assertIn('Archived', [f['value'] for f in got['not_running']['facts']])

    def test_08_a_contract_with_another_company_silences_the_answer(self):
        """S1: it runs elsewhere, whether the asker may see it or not."""
        person = self.fresh()
        self.make_contract(person, state='close', end=self.first - timedelta(days=5))
        self.assertIn('ended', self.codes(self.payroll, person))
        self.assertTrue(self.dots(self.payroll, person))
        abroad = self.make_contract(person, start=self.first)
        self.env.flush_all()
        self.env.cr.execute('UPDATE hr_contract SET company_id = %s WHERE id = %s',
                            (self.other_company.id, abroad.id))
        self.env.invalidate_all()
        self.assertFalse(self.as_user(self.payroll)['hr.contract'].search_count(
            [('id', '=', abroad.id)]))
        self.assertFalse(PAY_CODES & self.codes(self.payroll, person))
        self.assertEqual(self.dots(self.payroll, person), {})
        # what they read before, and what they read after, is still only their own
        mine = person.with_user(self.payroll).with_company(self.company)
        self.env.invalidate_all()
        self.assertEqual(len(mine.contract_ids), 1)
        self.assertEqual(P._left_out(mine.env, mine), {})
        self.assertEqual(len(mine.contract_ids), 1)
        self.payroll.company_ids = [(4, self.other_company.id)]
        both = self.desk(self.payroll).with_context(
            allowed_company_ids=(self.company + self.other_company).ids)
        self.assertTrue(both.env['hr.contract'].search_count([('id', '=', abroad.id)]))
        state, ctx = R.open_subject(both.env, self.payroll.id, 'hr.employee', person.id)
        self.assertEqual(state, 'ok')
        self.assertFalse(PAY_CODES & {f['verdict']['code'] for f in R.run_checks(ctx)
                                      if f['verdict']})
        self.assertEqual(both.rpc_spot('hr.employee', person.ids), {})

    def test_08b_every_sentence_names_the_company(self):
        """S1: a contract with another company that does not run changes nothing."""
        for how in (dict(state='draft'), dict(state='cancel'),
                    dict(state='open', start=self.last + timedelta(days=9)),
                    dict(state='close', end=self.first - timedelta(days=5)), None):
            person = self.fresh()
            if how:
                self.make_contract(person, **how)
            got = self.findings(self.payroll, person)
            code, = PAY_CODES & set(got)
            self.assertIn('with %s' % self.company.name, got[code]['verdict']['reason'], code)
            self.assertIn('with %s' % self.company.name, self.dots(self.payroll, person)[person.id])

    def test_08c_an_uncounted_type_is_never_guessed_about(self):
        """S1: the product's own count leaves some employee types out."""
        person = self.fresh()
        person.employee_type = 'contractor'
        self.assertFalse(PAY_CODES & self.codes(self.payroll, person))

    def test_08d_days_worked_here_from_another_company(self):
        """S2: the pay run takes them without a contract, so nobody is missing."""
        if 'pb.work.segment' not in self.env or 'pb.payrun.wizard' not in self.env:
            self.skipTest('work in two companies is not installed')
        who = self.env['pb.person'].create({'name': 'Uma Untouched'})
        home = self.fresh(company_id=self.other_company.id, pb_person_id=who.id)
        host = self.fresh(pb_person_id=who.id)
        stretch = self.env['pb.work.segment'].create({
            'person_id': who.id, 'home_employee_id': home.id,
            'host_company_id': self.company.id, 'host_employee_id': host.id,
            'date_from': self.first, 'date_to': self.first + timedelta(days=4)})
        self.assertIn('no_contract', self.codes(self.payroll, host))        # only a draft
        self.assertTrue(self.dots(self.payroll, host))
        stretch.state = 'confirmed'
        # the stretch belongs to the home company: this person may not even read it
        self.assertFalse(self.as_user(self.payroll)['pb.work.segment'].search_count(
            [('id', '=', stretch.id)]))
        self.assertFalse(PAY_CODES & self.codes(self.payroll, host))
        self.assertEqual(self.dots(self.payroll, host), {})

    def test_09_scheme(self):
        if 'pb.scheme.map' not in self.env:
            self.skipTest('pay schemes are not installed')
        Map, Employee = self.registry['pb.scheme.map'], self.registry['hr.employee']
        for answer, says in (({'config_id': False}, True), ({'config_id': 7}, False)):
            with patch.object(Employee, '_pb_main_cycle', lambda s, c: 'regular'), \
                    patch.object(Map, 'resolve_many',
                                 lambda s, ids, *a, **k: {i: answer for i in ids}):
                self.assertEqual('no_scheme' in self.codes(self.payroll, self.person), says)
        # somebody the map does not know gives no answer at all
        with patch.object(Employee, '_pb_main_cycle', lambda s, c: 'regular'), \
                patch.object(Map, 'resolve_many', lambda s, ids, *a, **k: {}):
            self.assertNotIn('no_scheme', self.codes(self.payroll, self.person))

    def test_10_scheme_needs_no_right_of_its_own(self):
        """E5: the map answers everybody alike, so an HR officer who may not open
        a scheme hears the same as the payroll manager."""
        if 'pb.scheme.map' not in self.env:
            self.skipTest('pay schemes are not installed')
        got = {'no_scheme' in self.codes(user, self.person)
               for user in (self.payroll, self.people_lead, self.officer)}
        self.assertEqual(len(got), 1)

    def test_11_bank(self):
        person = self.fresh()
        got = self.findings(self.payroll, person)['no_bank']['verdict']
        self.assertEqual((got['kind'], got['reason']),
                         ('info', 'This person has no bank account saved.'))
        # the same answer for an HR officer, and for somebody WITH an account
        self.assertIn('no_bank', self.codes(self.officer, person))
        self.assertNotIn('no_bank', self.codes(self.officer, self.person))
        if 'account_number' in person._fields:
            person.account_number = '123'
            self.assertNotIn('no_bank', self.codes(self.payroll, person))

    def test_12_bank_change_waiting(self):
        if 'pb.bank.change.request' not in self.env:
            self.skipTest('bank changes are not installed')
        person = self.fresh()
        self.change('pb.bank.change.request', 'hr_review', employee_id=person.id)
        reason = self.findings(self.payroll, person)['no_bank']['verdict']['reason']
        self.assertIn('waiting for approval', reason)
        # E4: an HR officer holds none of the four roles
        reason = self.findings(self.officer, person)['no_bank']['verdict']['reason']
        self.assertEqual(reason, 'This person has no bank account saved.')

    def test_13_login(self):
        self.assertFalse({'no_login', 'login_off'} & self.codes(self.officer, self.person))
        self.worker_login.active = False
        got = self.findings(self.officer, self.person)
        self.assertIn('login_off', got)
        self.assertNotIn('no_login', got)
        self.person.user_id = False
        got = self.findings(self.officer, self.person)
        self.assertIn('no_login', got)
        self.assertNotIn('login_off', got)

    def test_14_manager(self):
        self.assertNotIn('no_manager', self.codes(self.officer, self.person))
        self.person.write({'parent_id': False, 'leave_manager_id': self.bob.id})
        got = self.findings(self.officer, self.person)['no_manager']
        self.assertEqual(got['verdict']['kind'], 'info')
        self.assertIn('Bob Approver', [f['value'] for f in got['facts']])

    def test_15_left(self):
        self.person.active = False
        got = self.findings(self.payroll, self.person)
        self.assertEqual(got['left']['verdict']['kind'], 'info')
        self.assertFalse((PAY_CODES | {'no_scheme', 'no_bank', 'no_login', 'no_manager'})
                         & set(got))
        self.assertEqual(self.desk(self.payroll).rpc_spot('hr.employee', self.person.ids), {})

    def test_16_change_waiting(self):
        self.assertNotIn('change_waiting', self.codes(self.payroll, self.person))
        self.change()
        got = self.findings(self.payroll, self.person)['change_waiting']
        self.assertEqual(got['verdict']['kind'], 'info')
        self.assertIn('Job change', [f['value'] for f in got['facts']])
        # nobody's name: no approval this person can open is behind it
        self.assertNotIn('Waiting for', [f['label'] for f in got['facts']])

    def test_17_change_scheduled(self):
        self.change(state='scheduled')
        got = self.findings(self.payroll, self.person)
        self.assertIn('change_scheduled', got)
        self.assertNotIn('change_waiting', got)
        self.env['pb.job.change'].search([('employee_id', '=', self.person.id)]) \
            .effective_date = self.today
        self.assertNotIn('change_scheduled', self.codes(self.payroll, self.person))

    def test_18_change_failed(self):
        row = self.change(state='returned', block_note=BLOCKED)
        got = self.findings(self.payroll, self.person)
        self.assertEqual(got['change_failed']['verdict']['kind'], 'setup')
        self.assertIn(BLOCKED, got['change_failed']['verdict']['reason'])
        self.assertNotIn('change_waiting', got)
        self.assertEqual(self.desk(self.payroll).rpc_spot('hr.employee', self.person.ids),
                         {self.person.id: 'A change could not be made.'})
        # a later one that worked makes it history
        self.change(state='applied')
        self.assertNotIn('change_failed', self.codes(self.payroll, self.person))
        self.assertEqual(self.desk(self.payroll).rpc_spot('hr.employee', self.person.ids), {})
        self.assertTrue(row.block_note)

    def test_19_approved_but_stuck_is_not_waiting(self):
        self.change(state='pending', block_note=BLOCKED)
        got = self.findings(self.payroll, self.person)
        self.assertNotIn('change_waiting', got)
        self.assertIn('change_failed', got)

    def test_20_questions_stay_distinct(self):
        """A pressed question names its own finding, so no two may share one."""
        person = self.fresh()
        self.change(employee_id=person.id, contract_id=False, state='returned',
                    block_note=BLOCKED)
        got = self.findings(self.payroll, person)
        asked = [f['verdict']['question'] for f in got.values()]
        self.assertEqual(len(asked), len(set(asked)))
        look = self.look(self.payroll, person)
        self.assertEqual(look['questions'][0], PAY_RUN)
        self.assertLessEqual(len(look['questions']), 5)
        said = self.desk(self.payroll).rpc_ask(look['case_id'], PAY_RUN)
        self.assertEqual(said['state'], 'answer')
        self.assertIn('no contract', said['headline'])

    def assertFailed(self, record, row, *users):
        """Every one of them hears "could not be made", nobody "is waiting"."""
        for user in users:
            got = self.findings(user, record)
            self.assertNotIn('change_waiting', got, user.name)
            self.assertEqual(got['change_failed']['verdict']['kind'], 'setup', user.name)
            self.assertIn(row.name, [f['value'] for f in got['change_failed']['facts']])

    def test_21_a_real_job_change_that_could_not_be_carried_out(self):
        """B1: sent on the screen, approved through the engine, refused by the product."""
        row = self.sent_job_change()
        for record in (self.person, self.contract):
            self.assertIn('change_waiting', self.codes(self.payroll, record))
            self.assertNotIn('change_failed', self.codes(self.payroll, record))
            self.assertEqual(self.dots(self.payroll, record), {})
        self.contract.wage = WAGE + 500                 # somebody else, meanwhile
        request = self.approve(row)
        self.assertEqual((row.state, row.block_note, request.state),
                         ('pending', False, 'approved'))
        self.assertTrue(request.block_reason)
        for record in (self.person, self.contract):
            self.assertFailed(record, row, self.payroll, self.people_lead)
            self.assertEqual(self.dots(self.payroll, record),
                             {record.id: 'A change could not be made.'})
        # the reason is in the support note alone, and only from who may open the approval
        said = self.ask_desk(self.payroll, self.person, 'Why was the change not made?')
        note = self.note(self.payroll, said['case_id'])
        self.assertIn(request.block_reason, note['reason'])
        self.assertNothingOf(note, said, self.desk(self.payroll).rpc_case(said['case_id']))
        self.assertIn('try it again from the approval', ' '.join(note['fix_steps']))
        self.assertFalse(request.with_user(self.people_lead).has_access('read'))
        reason = self.findings(self.people_lead, self.person)['change_failed']['verdict']['reason']
        self.assertNotIn(request.block_reason, reason)
        # put right and tried again: nothing is left to say
        self.contract.wage = WAGE
        self.engine.with_user(self.payroll).with_company(self.company).retry_apply(request.id)
        self.env.invalidate_all()
        self.assertEqual(row.state, 'applied')
        self.assertFalse(CHANGE_CODES & self.codes(self.payroll, self.person))
        self.assertEqual(self.dots(self.payroll, self.person), {})

    def test_22_a_real_bank_change_that_could_not_be_carried_out(self):
        """B1: neither the change nor the "no bank account" answer says it waits."""
        if 'pb.bank.change.request' not in self.env:
            self.skipTest('bank changes are not installed')
        person = self.fresh()
        row = self.env['pb.bank.change.request'].create({
            'employee_id': person.id, 'company_id': self.company.id,
            'x_bank_name': 'Test Bank', 'x_account_name': 'UMA UNTOUCHED',
            'x_account_number': ACCOUNT, 'attachment_id': self.env['ir.attachment'].create({
                'name': 'letter.pdf', 'mimetype': 'application/pdf',
                'datas': base64.b64encode(b'%PDF-1.4 a letter')}).id})
        self.road(*{row._approval_process_key, row._approval_process_key_for()})
        row.with_user(self.payroll).with_company(self.company).action_submit()
        self.env.invalidate_all()
        got = self.findings(self.payroll, person)
        self.assertIn('waiting for approval', got['no_bank']['verdict']['reason'])
        self.assertIn('change_waiting', got)
        row.x_account_number = '%s1' % ACCOUNT          # not what was sent in any more
        request = self.approve(row)
        self.assertIn(row.state, P.CHANGES[row._name][1])
        self.assertEqual(request.state, 'approved')
        self.assertTrue(request.block_reason)
        self.assertFailed(person, row, self.payroll)
        # HR without the payroll role sees no bank change at all, so hears of none
        self.assertFalse(self.as_user(self.people_lead)[row._name].search_count(
            [('id', '=', row.id)]))
        self.assertFalse(CHANGE_CODES & self.codes(self.people_lead, person))
        for user in (self.payroll, self.people_lead):
            self.assertEqual(self.findings(user, person)['no_bank']['verdict']['reason'],
                             'This person has no bank account saved.')
        self.assertEqual(self.dots(self.payroll, person)[person.id][:8], 'No contr')
        self.make_contract(person)
        self.assertEqual(self.dots(self.payroll, person),
                         {person.id: 'A change could not be made.'})

    def test_23_an_approval_that_says_neither(self):
        """B1: when it cannot be told, neither word is said."""
        self.change()
        self.assertIn('change_waiting', self.codes(self.payroll, self.person))
        with patch.object(self.registry['pb.job.change'], 'approval_state', 'returned'):
            self.assertFalse(CHANGE_CODES & self.codes(self.payroll, self.person))

    def test_24_a_scheduled_change_is_tried_again_by_itself(self):
        """P1: on its first day it could not start; nobody has to send it in again."""
        self.env['biz.approval.seed'].sudo().set_no_approval_needed(self.company, 'jobchange')
        start = self.today + timedelta(days=3)
        row = self.sent_job_change(day=start)
        self.assertEqual(row.state, 'scheduled')
        self.assertIn('change_scheduled', self.codes(self.payroll, self.person))
        Change = self.registry['pb.job.change']

        def broken(*_a, **_k):
            raise ValueError('not today')
        with patch.object(Change, '_today_for', lambda s, company=None: start), \
                patch.object(Change, '_start_scheduled', broken), \
                mute_logger('odoo.addons.pb_job_change.models.job_change'):
            self.env['pb.job.change']._cron_start_due()
        self.env.invalidate_all()
        self.assertEqual(row.state, 'scheduled')
        self.assertIn('tried again', row.block_note)
        verdict = self.findings(self.payroll, self.person)['change_failed']['verdict']
        self.assertIn('tried again by itself', ' '.join(verdict['fix_steps']))
        self.assertNotIn('Then send it in again.', verdict['fix_steps'])
        row.sudo()._send_back('Prepare it again.')
        verdict = self.findings(self.payroll, self.person)['change_failed']['verdict']
        self.assertIn('Then send it in again.', verdict['fix_steps'])

    def test_25_a_typed_question_is_not_answered_with_the_only_problem(self):
        """S6: without the AI. A pressed question still finds its answer."""
        self.person.parent_id = False
        with patch.object(P, '_no_scheme', lambda env, employee: False):
            for record, problem in ((self.person, 'no_manager'), (self.contract, None)):
                if not problem:
                    self.contract.date_end = self.today - timedelta(days=1)
                got = self.findings(self.payroll, record)
                found = {c for c, f in got.items() if f['verdict']['problem']}
                if problem:
                    self.assertEqual(found, {problem})
                for typed in ('How many leave days are left?', 'Why was the payslip wrong?'):
                    said = self.ask_desk(self.payroll, record, typed)
                    self.assertEqual((said['state'], said['headline']), ('other', ''), typed)
                for finding in got.values():
                    said = self.ask_desk(self.payroll, record, finding['verdict']['question'])
                    self.assertEqual(said['state'], {'info': 'answer', 'setup': 'setup'}[
                        finding['verdict']['kind']])
        rows = [{'verdict': P.info('one', 'Q?', 'R', problem=True)}]
        self.assertTrue(A.without_ai(rows, 'typed'))    # approvals and leave, as before
        self.assertFalse(A.without_ai(rows, 'typed', False))
        self.assertEqual({m for m, row in R.SUBJECTS.items() if not row['guess']},
                         {'hr.employee', 'hr.contract'})

    def test_26_every_text_is_there_in_vietnamese(self):
        """S7: what the code itself would load, for every text in the file."""
        with file_open('pb_payai_desk/desk/checks_people.py') as source:
            tree = ast.parse(source.read())
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and node.args
                 and (getattr(node.func, 'attr', '') == '_'
                      or getattr(node.func, 'id', '') == '_lt')]
        texts = {call.args[0].value for call in calls
                 if isinstance(getattr(call.args[0], 'value', None), str)}
        self.assertGreater(len(texts), 90)
        known = code_translations.get_python_translations('pb_payai_desk', 'vi_VN')
        self.assertFalse([t for t in texts if not known.get(t) or known[t] == t])
        person = self.fresh()
        self.env['res.lang']._activate_lang('vi_VN')
        self.payroll.lang = 'vi_VN'
        env = self.as_user(self.payroll)
        env = env(context=dict(env.context, lang='vi_VN'))
        for word in STATE_LABEL.values():               # the contract screens' own words
            self.assertNotEqual(env._(word), str(word))
        state, ctx = R.open_subject(env, self.payroll.id, 'hr.employee', person.id)
        got = {f['verdict']['code']: f for f in R.run_checks(ctx) if f['verdict']}
        self.assertEqual(state, 'ok')
        self.assertEqual(got['no_contract']['facts'][0]['label'], 'Tháng')

    def assertNothingComing(self, row, state):
        self.env.invalidate_all()
        self.assertEqual(row.state, state)
        self.assertGreater(row.effective_date, self.today)
        self.assertFalse(CHANGE_CODES & self.codes(self.payroll, self.person), state)
        self.assertFalse(CHANGE_CODES & self.codes(self.payroll, self.contract), state)

    def test_27_a_pay_change_is_never_promised_to_start(self):
        """C2: nothing applies one by itself, and one taken back is "approved" again."""
        row = self.change('pb.pay.change', 'approved', new_wage=WAGE + 1000)
        self.assertNothingComing(row, 'approved')
        row.action_apply()
        self.assertEqual(self.contract.wage, WAGE + 1000)
        self.assertNothingComing(row, 'applied')
        row.action_undo()
        self.assertEqual(self.contract.wage, WAGE)
        self.assertNothingComing(row, 'approved')
        # while it waits, its card has the day it was made and no first day
        self.change('pb.pay.change', 'hr_review')
        labels = [f['label'] for f in
                  self.findings(self.payroll, self.person)['change_waiting']['facts']]
        self.assertIn('Made on', labels)
        self.assertNotIn('Starts on', labels)

    def test_28_a_job_change_taken_back_or_finished_is_not_coming(self):
        """C2: only one that still waits for its first day is."""
        self.env['biz.approval.seed'].sudo().set_no_approval_needed(self.company, 'jobchange')
        start = self.today + timedelta(days=3)
        row = self.sent_job_change(day=start)
        self.assertEqual(row.state, 'scheduled')
        self.assertIn('change_scheduled', self.codes(self.payroll, self.person))
        with patch.object(self.registry['pb.job.change'], '_today_for',
                          lambda s, company=None: start):
            self.env['pb.job.change']._cron_start_due()
        self.assertNothingComing(row, 'applied')
        row.with_user(self.payroll).with_company(self.company).action_undo()
        self.assertNothingComing(row, 'undone')
        row = self.sent_job_change(day=start)
        self.assertIn('change_scheduled', self.codes(self.payroll, self.person))
        row.with_user(self.payroll).with_company(self.company).action_cancel()
        self.assertNothingComing(row, 'cancelled')


@tagged('post_install', '-at_install', 'payai_desk')
class TestDeskContract(PeopleCase):

    def test_01_nothing_wrong_is_no_problem(self):
        self.contract.struct_id = self.env['hr.payroll.structure'].search([], limit=1)
        self.assertEqual(self.codes(self.payroll, self.contract) - {'scheme'},
                         {'running', 'no_end'})
        self.assertEqual(
            self.desk(self.payroll).rpc_spot('hr.contract', self.contract.ids), {})

    def test_02_card(self):
        look = self.look(self.people_lead, self.contract)
        self.assertEqual(look['subject']['title'], 'Quentin Sample')
        self.assertNotIn('73', look['subject']['facts_line'].replace(',', ''))
        self.assertIn('From', look['subject']['facts_line'])
        self.contract.state = 'draft'                   # the screens' own word, never "New"
        self.assertIn('Draft', self.look(self.people_lead, self.contract)['subject']['facts_line'])

    def test_03_not_running(self):
        cases = {
            'draft': dict(state='draft'),
            'cancelled': dict(state='cancel'),
            'ended': dict(state='close', end=self.first - timedelta(days=3)),
            'starts_later': dict(state='open', start=self.last + timedelta(days=5)),
        }
        for code, how in cases.items():
            contract = self.make_contract(self.fresh(), **how)
            got = self.findings(self.payroll, contract)
            self.assertEqual({'draft', 'cancelled', 'ended', 'starts_later'} & set(got),
                             {code})
            self.assertEqual(got[code]['verdict']['question'],
                             'Why is this contract not running?')

    def test_04_overlap(self):
        """The rule contracts are saved under, asked before anybody starts it."""
        end = self.first + relativedelta(months=6)
        self.contract.date_end = end
        draft = self.make_contract(self.person, state='draft', start=end - timedelta(days=1))
        got = self.findings(self.payroll, draft)['overlap']
        self.assertTrue(got['verdict']['problem'])
        ctx = R.DeskContext(self.as_user(self.payroll), self.payroll.id)
        self.assertIn(ctx.day(end), [f['value'] for f in got['facts']])
        spot = self.desk(self.payroll).rpc_spot('hr.contract', (draft + self.contract).ids)
        self.assertEqual(spot, {draft.id: 'Another contract covers the same dates.'})
        with self.assertRaises(Exception), self.env.cr.savepoint():
            draft.state = 'open'                        # the product says the same
        # the day after the end, and somebody else's contract, are no clash
        draft.date_start = end + timedelta(days=1)
        self.assertNotIn('overlap', self.codes(self.payroll, draft))
        draft.state = 'open'
        other = self.make_contract(self.fresh(), state='draft')
        self.assertNotIn('overlap', self.codes(self.payroll, other))

    def test_05_overlap_matches_the_product_rule(self):
        """`_clash` against `_check_current_contract`, on the edges."""
        edge = self.first
        for theirs_end in (None, edge - timedelta(days=1), edge, edge + timedelta(days=1)):
            for mine_end in (None, edge + timedelta(days=30)):
                person = self.fresh()
                self.make_contract(person, start=edge - timedelta(days=60), end=theirs_end)
                mine = self.make_contract(person, state='draft', start=edge, end=mine_end)
                clash = bool(P._clashes(self.as_user(self.payroll), mine.with_user(
                    self.payroll)))
                try:
                    with self.env.cr.savepoint():
                        mine.kanban_state = 'done'
                    refused = False
                except Exception:                       # noqa: BLE001
                    refused = True
                self.env.invalidate_all()
                self.assertEqual(clash, refused, (theirs_end, mine_end))

    def test_06_ending_soon(self):
        self.contract.date_end = self.today + timedelta(days=30)
        self.assertIn('ending_soon', self.codes(self.payroll, self.contract))
        self.contract.date_end = self.today + timedelta(days=31)
        self.assertNotIn('ending_soon', self.codes(self.payroll, self.contract))

    def test_07_change_waiting_and_failed(self):
        self.change('pb.contract.proposal')
        got = self.findings(self.payroll, self.contract)
        self.assertIn('Contract change',
                      [f['value'] for f in got['change_waiting']['facts']])
        self.assertNotIn('change_failed', got)
        self.change('pb.contract.proposal', 'pending', block_note=BLOCKED)
        got = self.findings(self.payroll, self.contract)
        self.assertEqual(got['change_failed']['verdict']['kind'], 'setup')
        self.assertEqual(
            self.desk(self.payroll).rpc_spot('hr.contract', self.contract.ids),
            {self.contract.id: 'A change could not be made.'})

    def test_08_cannot_edit(self):
        """An officer whose role reads contracts and changes none."""
        self.person.parent_id.user_id = self.reader
        got = self.findings(self.reader, self.contract)['cannot_edit']['verdict']
        self.assertEqual(got['kind'], 'setup')
        self.assertNotIn('role', got['reason_user'])
        self.assertNotIn('cannot_edit', self.codes(self.payroll, self.contract))
        said = self.ask_desk(self.reader, self.contract, got['question'])
        self.assertEqual(said['state'], 'setup')
        self.assertNothingOf(self.note(self.reader, said['case_id']), said)

    def missing(self, user, **vals):
        """The check on a contract with these values. The database refuses some of
        them empty, so the contract is one that was never saved."""
        env = self.as_user(user)
        ctx = R.DeskContext(env, user.id)
        ctx.record = env['hr.contract'].new(dict({
            'employee_id': self.person.id, 'company_id': self.company.id, 'state': 'draft',
            'wage': WAGE, 'date_start': self.first, 'resource_calendar_id': self.calendar.id,
            'type_id': self.contract.type_id.id}, **vals))
        got = P.check_missing(env, ctx.record, ctx)
        return got['verdict']['reason'] if got else ''

    def test_09_missing_details(self):
        empty = {'wage': 0, 'resource_calendar_id': False, 'struct_id': False,
                 'type_id': False}
        structure = self.env['hr.payroll.structure'].search([], limit=1) \
            or self.env['hr.payroll.structure'].create({'name': 'S', 'code': 'P7S'})
        with patch.object(P, '_no_scheme', lambda env, employee: True):
            said = self.missing(self.payroll, **empty)
            for word in ('working hours', 'employee category', 'pay amount', 'pay scheme'):
                self.assertIn(word, said)
            self.assertFalse(self.missing(self.payroll, struct_id=structure.id))
            self.assertFalse(self.missing(self.payroll, **dict(empty, state='close')))
            # E3: no payroll manager role, not a word about the pay amount
            said = self.missing(self.people_lead, **empty)
            self.assertIn('working hours', said)
            self.assertNotIn('amount', said)
        with patch.object(P, '_no_scheme', lambda env, employee: False):
            self.assertFalse(self.missing(self.payroll, struct_id=False))

    def test_10_missing_pay_amount_on_a_saved_contract(self):
        self.contract.wage = 0
        got = self.findings(self.payroll, self.contract)['missing_details']['verdict']
        self.assertEqual((got['kind'], got['problem']), ('info', True))
        self.assertIn('pay amount', got['reason'])
        # E3: the same contract, asked by HR without the payroll manager role
        for finding in self.findings(self.people_lead, self.contract).values():
            self.assertNotIn('pay amount', finding['verdict']['reason'])

    def test_11_a_real_contract_change_that_could_not_be_carried_out(self):
        """B1, a second kind: proposed in the contract drawer, approved, refused."""
        self.road('contract')
        self.contract.wage = 4500                       # short, and with no separator (C1)
        answer = self.env['pb.contracts'].with_user(self.payroll).with_company(
            self.company).save_contract_360(self.contract.id, {'wage': 4800}, [], '')
        self.assertTrue(answer.get('pending'), answer)
        self.env.invalidate_all()
        row = self.env['pb.contract.proposal'].search([('target_id', '=', self.contract.id)])
        self.assertIn('change_waiting', self.codes(self.payroll, self.contract))
        self.contract.wage = 4600
        request = self.approve(row)
        self.assertEqual((row.state, row.block_note, request.state),
                         ('pending', False, 'approved'))
        for user in (self.payroll, self.people_lead):
            got = self.findings(user, self.contract)
            self.assertNotIn('change_waiting', got)
            self.assertEqual(got['change_failed']['verdict']['kind'], 'setup')
        self.assertEqual(self.dots(self.payroll, self.contract),
                         {self.contract.id: 'A change could not be made.'})
        # E3, C1: this reason quotes the pay, so support is sent to the request instead.
        self.assertIn('was 4500, now 4600', request.block_reason)

        def noted(why=None):
            if why:                 # the engine alone may write it
                self.env.flush_all()
                self.env.cr.execute('UPDATE biz_approval_request SET block_reason = %s '
                                    'WHERE id = %s', (why, request.id))
            self.env.invalidate_all()
            said = self.ask_desk(self.payroll, self.contract, 'Why was the change not made?')
            return self.note(self.payroll, said['case_id'])['reason']
        left_out = ('Contract change %s could not be carried out: The reason has a number in it, '
                    'so it is left out here. Read it on the request %s.' % (row.name, row.name))
        self.assertTrue(row.name)
        self.assertEqual(noted(), left_out)
        for why in ('was 4500, now 4600', 'Pay is 73 519', "Pay is 73'519", 'Pay is 950',
                    'Pay is 12.500.000', 'Pay is 73\u00a0519', 'Step 2'):
            self.assertEqual(noted(why), left_out, why)
        self.assertIn(BLOCKED, noted(BLOCKED))          # no digit: support reads it


@tagged('post_install', '-at_install', 'payai_desk')
class TestDeskPeopleSecurity(PeopleCase):

    def test_01_no_access(self):
        """E2: staff, the person's own manager, the person, another company's HR."""
        for user in (self.dave, self.line, self.worker_login, self.abroad, self.outsider):
            self.shut_out(user, self.person)
            self.shut_out(user, self.contract)
        # an HR officer may open the person and not the contract
        self.assertTrue(self.look(self.officer, self.person)['ok'])
        self.shut_out(self.officer, self.contract)

    def test_02_read_access_alone_is_not_enough(self):
        """The contract right without the contracts screen's own role."""
        bare = self._user('p7_bare', 'Ben Bare', groups=[
            'base.group_user', 'hr_contract.group_hr_contract_employee_manager'])
        self.person.parent_id.user_id = bare
        contract = self.contract.with_user(bare)
        if self.env['pb.contracts'].with_user(bare)._cd_may_read():
            self.skipTest('this role opens the contracts screen here')
        self.assertTrue(contract.has_access('read'))
        self.shut_out(bare, self.contract)

    def test_03_a_narrowed_read_is_never_none(self):
        """E5: a contract exists and the asker cannot see it."""
        for user in (self.officer, self.narrow):
            env = self.as_user(user)
            try:
                seen = env['hr.contract'].search_count(
                    [('employee_id', '=', self.person.id)])
            except Exception:                           # noqa: BLE001
                seen = 0
            self.assertFalse(seen, user.name)
            self.assertFalse(PAY_CODES & self.codes(user, self.person), user.name)
            nobody = self.fresh()
            self.assertFalse(PAY_CODES & self.codes(user, nobody), user.name)
            self.assertEqual(self.desk(user).rpc_spot(
                'hr.employee', (self.person + nobody).ids), {}, user.name)
        # their own team is another matter: there they would have seen it
        boss = self.env['hr.employee'].create({
            'name': 'Nora Narrow', 'company_id': self.company.id, 'user_id': self.narrow.id})
        self.assertIn('no_contract', self.codes(self.narrow, self.fresh(parent_id=boss.id)))

    def test_04_changes_need_a_role(self):
        """E4: plain HR may read the table and still hears nothing."""
        self.change()
        self.change(state='returned', block_note=BLOCKED)
        self.assertTrue(self.as_user(self.officer)['pb.job.change'].has_access('read'))
        self.assertFalse({'change_waiting', 'change_failed', 'change_scheduled'}
                         & self.codes(self.officer, self.person))
        self.assertEqual(self.desk(self.officer).rpc_spot('hr.employee', self.person.ids), {})
        self.assertTrue({'change_waiting', 'change_failed'}
                        <= self.codes(self.people_lead, self.person))

    def test_05_never_about_yourself(self):
        """E4: the roles, asking about their own record and their own contract."""
        self.change()
        self.change(state='scheduled')
        self.change('pb.contract.proposal')
        self.change(state='returned', block_note=BLOCKED)
        self.person.user_id = self.payroll
        self.env.flush_all()
        for record in (self.person, self.contract):
            self.assertFalse({'change_waiting', 'change_failed', 'change_scheduled'}
                             & self.codes(self.payroll, record), record._name)
            self.assertEqual(self.desk(self.payroll).rpc_spot(record._name, record.ids), {})
        self.assertIn('change_waiting', self.codes(self.people_lead, self.person))

    def second_job(self, user):
        """(first record, second record) of one person; only the first has the login."""
        if 'pb_person_id' not in self.env['hr.employee']._fields:
            self.skipTest('work in two companies is not installed')
        who = self.env['pb.person'].create({'name': user.name})
        return (self.fresh(user.name, user_id=user.id, pb_person_id=who.id),
                self.fresh(user.name, pb_person_id=who.id))

    def test_05b_never_about_your_other_employment(self):
        """S5: joined by the person, with no login on the second record."""
        _first, second = self.second_job(self.payroll)
        contract = self.make_contract(second)
        self.change(employee_id=second.id, contract_id=contract.id)
        self.change('pb.contract.proposal', target_id=contract.id)
        failed = self.change(employee_id=second.id, contract_id=contract.id, state='returned',
                             block_note=BLOCKED)
        for record in (second, contract):
            self.assertFalse(CHANGE_CODES & self.codes(self.payroll, record), record._name)
            self.assertEqual(self.dots(self.payroll, record), {})
            self.assertTrue({'change_waiting', 'change_failed'}
                            <= self.codes(self.people_lead, record), record._name)
            self.assertTrue(self.dots(self.people_lead, record))
        # whose record it is cannot be told: nothing is said about anybody
        second.pb_person_id = False
        self.assertIn('change_failed', self.codes(self.payroll, second))
        real = P._would_read
        with patch.object(P, '_would_read', lambda env, model, known, rows: [False] * len(rows)
                          if model == 'hr.employee' else real(env, model, known, rows)):
            self.assertFalse(CHANGE_CODES & self.codes(self.payroll, second))
            self.assertEqual(self.dots(self.payroll, second), {})
        self.assertTrue(failed.exists())

    def test_05c_an_administrator_and_somebody_elses_case(self):
        """S4: what HR asked about the administrator is not the administrator's to read."""
        boss = self._user('p7_system', 'Sys Boss', groups=[
            'base.group_user', 'base.group_system', 'hr.group_hr_manager',
            'om_hr_payroll.group_hr_payroll_manager'])
        first, second = self.second_job(boss)
        contract = self.make_contract(second)
        self.make_contract(first)
        self.change(employee_id=first.id)
        self.change(employee_id=second.id, contract_id=contract.id)
        asked = 'Is a change waiting for approval?'
        for record in (first, second, contract):
            said = self.ask_desk(self.people_lead, record, asked)
            self.assertEqual(said['state'], 'answer')
            got = self.desk(boss).rpc_case(said['case_id'])
            self.assertEqual(got, {'ok': False, 'text': 'You cannot open this record, so PayAI '
                                                        'cannot explain it.'}, record._name)
            self.assertTrue(self.desk(self.people_lead).rpc_case(said['case_id'])['ok'])
        # their own question, and a question about somebody else, as before
        own = self.look(boss, first)['case_id']
        self.assertTrue(self.desk(boss).rpc_case(own)['ok'])
        self.change()
        other = self.ask_desk(self.people_lead, self.person, asked)
        self.assertTrue(self.desk(boss).rpc_case(other['case_id'])['ok'])

    def test_05d_a_later_change_that_is_hidden(self):
        """S3: HR officer and contract manager see only job changes of their own."""
        pair = self._user('p7_pair', 'Petra Pair', groups=[
            'base.group_user', 'hr.group_hr_user', 'hr_contract.group_hr_contract_manager'])
        self.assertFalse(pair.has_group('hr.group_hr_manager'))
        self.change(state='returned', block_note=BLOCKED, user_id=pair.id)
        for record in (self.person, self.contract):
            self.assertIn('change_failed', self.codes(self.payroll, record))
            self.assertTrue(self.dots(self.payroll, record))
        self.change(state='applied', user_id=self.payroll.id)
        self.assertEqual(self.as_user(pair)['pb.job.change'].search_count(
            [('employee_id', '=', self.person.id)]), 1)
        for user in (pair, self.payroll):
            for record in (self.person, self.contract):
                self.assertNotIn('change_failed', self.codes(user, record), user.name)
                self.assertEqual(self.dots(user, record), {}, user.name)
        # contract changes they do see, every one of them
        self.change('pb.contract.proposal', 'pending', block_note=BLOCKED)
        self.assertIn('change_failed', self.codes(pair, self.contract))

    def test_06_who_it_waits_for_goes_through_the_approvals_gate(self):
        row = self.change()
        gate = {'state': 'ok'}
        theirs = R.DeskContext(self.as_user(self.payroll), self.payroll.id)
        theirs.payload = {'state': 'pending', 'waiting_for': 'Bob Approver'}
        theirs.cache['dead'] = None
        asked = []

        def opened(env, uid, model, res_id, _depth=0):
            asked.append((env.uid, uid, model, res_id))
            return gate['state'], theirs

        request = self.waiting()
        field = type(row).approval_request_id
        with patch.object(P, 'open_subject', opened), \
                patch.object(type(row), 'approval_request_id', request):
            env = self.as_user(self.payroll)
            ctx = R.DeskContext(env, self.payroll.id)
            mine = env['pb.job.change'].browse(row.id)
            self.assertEqual(P._waiting_for(env, ctx, mine), 'Bob Approver')
            self.assertIn('Bob Approver', ctx.people)
            gate['state'] = 'no_access'
            self.assertEqual(P._waiting_for(env, ctx, mine), '')
        self.assertTrue(field)
        self.assertEqual(set(asked), {
            (self.payroll.id, self.payroll.id, 'biz.approval.request', request.id)})

    def test_07_nothing_private_leaves(self):
        """E3, on everything a screen or the AI ever gets, for every question."""
        self.change(state='returned', block_note=BLOCKED)
        self.change('pb.contract.proposal', 'pending', block_note=BLOCKED)
        self.change('pb.pay.change', 'proposed')
        self.contract.date_end = self.today + timedelta(days=9)
        self.make_contract(self.person, state='draft')
        secrets = (str(int(WAGE)), '{:,.0f}'.format(WAGE), ACCOUNT, IDENTITY, TYPED, BLOCKED)
        for user in (self.payroll, self.people_lead):
            for record in (self.person, self.contract):
                provider = FakeProvider(*[{'pick': 'none', 'sure': True}] * 6)
                with self.ai(provider), self.assertLogs(level='INFO') as logs:
                    R._logger.info('start')
                    desk = self.desk(user)
                    look = desk.rpc_look(record._name, record.id)
                    got = [look, desk.rpc_spot(record._name, record.ids)]
                    findings = self.findings(user, record)
                    self.assertIn('change_failed', findings)
                    for finding in findings.values():
                        got.append(desk.rpc_ask(look['case_id'],
                                                finding['verdict']['question']))
                        got.append(desk.rpc_case(look['case_id']))
                    desk.rpc_ask(look['case_id'], 'Something else about Quentin?')
                self.assertTrue(provider.calls)
                text = json.dumps(got, ensure_ascii=False, default=str)
                for secret in secrets:
                    self.assertNotIn(secret, text)
                    self.assertNotIn(secret, provider.sent)
                    self.assertNotIn(secret, '\n'.join(logs.output))
                self.assertNotIn('Quentin', provider.sent)
        # the support team does get the reason
        said = self.ask_desk(self.payroll, self.person, 'Why was the change not made?')
        self.assertEqual(said['state'], 'setup')
        note = self.note(self.payroll, said['case_id'])
        self.assertIn(BLOCKED, note['reason'])
        self.assertNothingOf(note, said, self.desk(self.payroll).rpc_case(said['case_id']))

    def test_08_setup_shows_one_sentence(self):
        for record, user in ((self.person, self.payroll), (self.contract, self.payroll)):
            self.change(state='returned', block_note=BLOCKED)
            for finding in self.findings(user, record).values():
                if finding['verdict']['kind'] == 'setup':
                    self.assertEqual(set(A.shown(finding)), {'state', 'headline'})
                    text = strings(A.shown(finding))
                    self.assertFalse(set(text) & set(strings(A.support_note(finding))))

    def test_09_dots_cost_the_same_for_one_and_for_eighty(self):
        def crowd(n):
            people = self.env['hr.employee'].create([
                {'name': 'Crowd %s' % i, 'company_id': self.company.id} for i in range(n)])
            self.env['hr.contract'].create([
                {'name': 'Crowd', 'employee_id': p.id, 'company_id': self.company.id,
                 'wage': 1, 'date_start': self.first, 'resource_calendar_id': self.calendar.id,
                 'state': 'draft'}
                for p in people[::2]])
            for person in people:                       # one open change for each of them
                self.change(employee_id=person.id, contract_id=False)
            return people

        def cost(desk, model, ids):
            desk.rpc_spot(model, ids)                   # rules and groups are cached
            self.env.flush_all()
            self.env.invalidate_all()
            start = self.env.cr.sql_log_count
            notes = desk.rpc_spot(model, ids)
            return self.env.cr.sql_log_count - start, notes

        few, many = crowd(4), crowd(R.SPOT_LIMIT)
        self.env.flush_all()
        for user in (self.payroll, self.narrow, self.officer):
            desk = self.desk(user)
            small, _notes = cost(desk, 'hr.employee', few.ids)
            large, notes = cost(desk, 'hr.employee', many.ids)
            self.assertEqual(small, large, user.name)
            self.assertLess(large, 40)
            self.assertEqual(len(notes), R.SPOT_LIMIT if user == self.payroll else 0)
        Contract = self.env['hr.contract']
        by = {n: Contract.search([('employee_id', 'in', p.ids)]).ids
              for n, p in (('few', few), ('many', many))}
        small, _notes = cost(self.desk(self.payroll), 'hr.contract', by['few'])
        large, _notes = cost(self.desk(self.payroll), 'hr.contract', by['many'])
        self.assertEqual(small, large)
