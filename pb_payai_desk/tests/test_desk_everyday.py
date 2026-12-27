# -*- coding: utf-8 -*-
"""PAYAI DESK P8 — everyday answers: true when said, silent when it cannot be known."""
import json
from datetime import date, timedelta
from unittest.mock import patch

from odoo.tests import tagged

from odoo.addons.pb_leave_setup.tests.test_leavesetup_p1 import LeaveSetupCase

from ..desk import answer as A
from ..desk import checks_people as P
from ..desk import leave_route
from ..desk import registry as R
from .common import DeskHelp, FakeProvider, strings
from .test_desk_people import ACCOUNT, TYPED, WAGE, PeopleCase

TODAY = date(2026, 12, 27)
SAYS_PAY = {'pay_run', 'pay_ended', 'pay_ending'}
#: What a person really typed on a live site, and what has to be on offer for it.
TYPED_LIVE = (
    ('Why is this employee payroll not getting generated', 'pay_ended'),
    ('Why does his leave approval not going to CEO', 'time_off_only'),
    ('who is his manager', 'manager'),
)
NEW_CHECKS = {'pay_run', 'time_off', 'time_off_only', 'manager', 'time_off_waiting', 'scheme',
              'dates', 'bank', 'login'}


class OnThatDay:
    """27 December 2026 for the checks: the day of the live question."""

    def setUp(self):
        super().setUp()
        self.no_scheme = False
        for patcher in (patch.object(P, '_today', lambda env: TODAY),
                        patch.object(P, '_no_scheme', lambda env, employee: self.no_scheme)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def reason(self, user, record, code):
        return self.findings(user, record)[code]['verdict']['reason']


@tagged('post_install', '-at_install', 'payai_desk')
class TestDeskEveryday(OnThatDay, PeopleCase):

    def ended(self, end=date(2026, 12, 22), state='close', person=None):
        """A person as on the live site: bank, login, manager, a contract that ended."""
        person = person or self.person
        self.env['hr.contract'].search([('employee_id', '=', person.id)]).unlink()
        return self.make_contract(person, state=state, start=date(2026, 1, 1), end=end)

    def said(self, user=None, person=None):
        got = self.findings(user or self.payroll, person or self.person)
        code, = SAYS_PAY & set(got)
        return code, got[code]

    def slip(self, end=date(2026, 12, 31), person=None, run=True, state='draft', start=None,
             **on_run):
        run = run and self.env['hr.payslip.run'].create(dict({
            'name': 'December office pay', 'date_start': end.replace(day=1), 'date_end': end},
            **on_run))
        slip = self.env['hr.payslip'].create({
            'name': 'Slip', 'employee_id': (person or self.person).id,
            'company_id': self.company.id,
            'date_from': start or end.replace(day=1), 'date_to': end,
            'payslip_run_id': run.id if run else False})
        self.env.flush_all()
        self.env.cr.execute('UPDATE hr_payslip SET state = %s WHERE id = %s', (state, slip.id))
        self.env.invalidate_all()
        return slip

    # --------------------------------------------------------------- the pay run
    def test_01_the_live_case(self):
        self.ended()
        code, finding = self.said()
        verdict = finding['verdict']
        self.assertEqual((code, verdict['kind'], verdict['problem']), ('pay_ended', 'info', True))
        self.assertEqual(verdict['question'], "Why is this person's payroll not made?")
        self.assertEqual(verdict['reason'], (
            "This person's contract with %s ended on Tue 22 Dec 2026. A pay run for December 2026 "
            "can still take them, up to that day. A pay run for January 2027 leaves them out."
            % self.company.name))
        look = self.look(self.payroll, self.person)
        self.assertEqual(look['questions'][0], verdict['question'])
        self.assertGreaterEqual(len(look['questions']), 4)
        said = self.ask_desk(self.payroll, self.person, verdict['question'])
        self.assertEqual((said['state'], said['headline']), ('answer', verdict['reason']))
        # it is what the pay run itself would do, and no dot is added for it
        contract = self.env['hr.contract'].search([('employee_id', '=', self.person.id)])
        self.assertTrue(P._runs(contract, date(2026, 12, 1), date(2026, 12, 31)))
        self.assertFalse(P._runs(contract, date(2027, 1, 1), date(2027, 1, 31)))
        self.assertEqual(self.dots(self.payroll, self.person), {})

    def test_02_runs_and_ends_soon(self):
        self.ended(end=False, state='open')
        code, finding = self.said()
        self.assertEqual((code, finding['verdict']['problem'], finding['verdict']['reason']), (
            'pay_run', False, 'A pay run for December 2026 can take this person.'))
        self.assertEqual(finding['verdict']['question'], "Is this person in this month's pay run?")
        # S1: this month first, then the end date, then the months after it
        name = self.company.name
        for end, reason in (
                (date(2026, 12, 27), 'A pay run for December 2026 can take this person, up to Sun 27 '
                 "Dec 2026. This person's contract with %s ends on Sun 27 Dec 2026. A pay run for "
                 'January 2027 leaves them out.'),
                (date(2026, 12, 31), 'A pay run for December 2026 can take this person. This '
                 "person's contract with %s ends on Thu 31 Dec 2026. A pay run for January 2027 "
                 'leaves them out.'),
                (date(2027, 1, 15), 'A pay run for December 2026 can take this person. This '
                 "person's contract with %s ends on Fri 15 Jan 2027. A pay run for January 2027 can "
                 'take them, up to that day. A pay run for February 2027 leaves them out.')):
            contract = self.ended(end=end, state='open')
            code, finding = self.said()
            self.assertEqual((code, finding['verdict']['problem']), ('pay_ending', False), end)
            self.assertEqual(finding['verdict']['question'],
                             "Is this person in this month's pay run?")
            self.assertEqual(finding['verdict']['reason'], reason % name)
            self.assertTrue(P._runs(contract, date(2026, 12, 1), date(2026, 12, 31)))
        self.ended(end=date(2027, 1, 27), state='open')
        self.assertEqual(self.said()[0], 'pay_run')

    def test_03_a_later_contract(self):
        self.ended()
        later = self.make_contract(self.person, state='draft', start=date(2027, 1, 4))
        code, finding = self.said()                     # somebody still has to start it
        self.assertEqual(code, 'pay_ended')
        self.assertTrue(finding['verdict']['reason'].endswith(      # a fact, no how-to (D11)
            'leaves them out. Their next contract is still a draft.'), finding['verdict']['reason'])
        later.kanban_state = 'done'                     # it starts by itself
        code, finding = self.said()
        self.assertEqual((code, finding['verdict']['problem']), ('pay_run', False))
        self.assertIn('Their next contract starts on Mon 4 Jan 2027.',
                      finding['verdict']['reason'])
        self.assertNotIn('leaves them out', finding['verdict']['reason'])
        later.write({'date_start': date(2026, 12, 23), 'state': 'open'})    # no gap at all
        self.assertEqual(self.said()[1]['verdict']['reason'],
                         'A pay run for December 2026 can take this person.')

    def test_03b_a_long_gap_before_the_next_contract(self):
        for state, ready in (('draft', 'done'), ('open', 'normal')):
            self.ended()
            later = self.make_contract(self.person, state=state, start=date(2027, 3, 1))
            later.kanban_state = ready
            code, finding = self.said()
            self.assertEqual((code, finding['verdict']['problem']), ('pay_ended', True))
            self.assertTrue(finding['verdict']['reason'].endswith(
                'Pay runs from January 2027 to February 2027 leave them out. Their next contract '
                'starts on Mon 1 Mar 2027.'), finding['verdict']['reason'])
            later.date_start = date(2027, 2, 15)
            self.assertTrue(self.said()[1]['verdict']['reason'].endswith(
                'A pay run for January 2027 leaves them out. Their next contract starts on Mon 15 '
                'Feb 2027.'))

        # a next contract that is closed already, with its dates: the pay run takes it too
        self.ended()
        self.make_contract(self.person, state='close', start=date(2027, 1, 4),
                           end=date(2027, 1, 20))
        self.assertNotIn('leaves them out', self.said()[1]['verdict']['reason'])

    def test_03c_two_contracts_in_one_month_are_two(self):
        self.ended(end=date(2026, 12, 10))
        self.make_contract(self.person, state='open', start=date(2026, 12, 11))
        facts = [(f['label'], f['value']) for f in self.said()[1]['facts']]
        self.assertEqual(facts[:2], [('Contract', 'Thu 1 Jan 2026 to Thu 10 Dec 2026'),
                                     ('Contract', 'From Fri 11 Dec 2026')])
        self.assertNotIn('Contract starts', dict(facts))

    def test_04_no_scheme_is_never_can(self):
        """Without a pay scheme a pay run cannot work their pay out."""
        self.no_scheme = True
        self.ended()
        reason = self.said()[1]['verdict']['reason']
        self.assertNotIn(' can ', reason)
        self.assertIn('January 2027 leaves them out', reason)
        self.ended(end=False, state='open')
        got = self.codes(self.payroll, self.person)
        self.assertFalse(SAYS_PAY & got)
        self.assertIn('no_scheme', got)

    def test_05_not_all_contracts_seen_says_nothing(self):
        """E5: an officer, and a manager whose role shows only their own team."""
        self.ended()
        for user in (self.officer, self.narrow):
            self.assertFalse((SAYS_PAY | {'dates'}) & self.codes(user, self.person), user.name)
        abroad = self.make_contract(self.person, start=date(2026, 12, 23))
        self.env.flush_all()
        self.env.cr.execute('UPDATE hr_contract SET company_id = %s WHERE id = %s',
                            (self.other_company.id, abroad.id))
        self.env.invalidate_all()
        self.assertFalse(SAYS_PAY & self.codes(self.payroll, self.person))

    def test_06_work_here_from_another_company_says_nothing(self):
        self.ended()
        with patch.object(P, '_hosted', lambda env, who, start, end: set(who.ids)):
            self.assertFalse(SAYS_PAY & self.codes(self.payroll, self.person))
        with patch.object(P, '_hosted', lambda env, who, start, end: set(
                who.ids if start.month == 1 else ())):
            self.assertFalse(SAYS_PAY & self.codes(self.payroll, self.person))

    def test_07_payslips(self):
        self.ended(end=False, state='open')
        self.contract = self.env['hr.contract'].search([('employee_id', '=', self.person.id)])

        def facts(user):
            return {f['label']: f['value'] for f in self.said(user)[1]['facts']}
        self.assertEqual(facts(self.payroll).get('Payslip for December 2026'), 'No payslip yet')
        self.slip(end=date(2026, 11, 30), run=False, state='done')
        got = facts(self.payroll)
        self.assertEqual((got['Payslip for December 2026'], got['Newest payslip'],
                          got['Payslip status']), ('No payslip yet', 'November 2026', 'Done'))
        self.assertNotIn('Pay run', got)
        self.slip()
        got = facts(self.payroll)
        self.assertNotIn('Payslip for December 2026', got)
        self.assertEqual((got['Newest payslip'], got['Payslip status'], got['Pay run']),
                         ('December 2026', 'Draft', 'December office pay'))
        # somebody whose rights hide payslips hears nothing about them, not "none yet"
        self.assertFalse({'Payslip for December 2026', 'Newest payslip', 'Payslip status',
                          'Pay run'} & set(facts(self.people_lead)))
        clerk = self._user('p8_clerk', 'Cleo Clerk', groups=[
            'base.group_user', 'hr.group_hr_manager', 'om_hr_payroll.group_hr_payroll_user',
            'hr_contract.group_hr_contract_manager'])
        self.person.department_id = self.env['hr.department'].create(
            {'name': 'Bakery', 'company_id': self.company.id})
        self.assertFalse(self.as_user(clerk)['hr.payslip'].search_count(
            [('employee_id', '=', self.person.id)]))
        self.assertFalse({'Payslip for December 2026', 'Newest payslip'} & set(facts(clerk)))

    def test_07b_the_payslip_is_there(self):
        """M1: ended this month, and the payslip that covers the last day exists."""
        self.ended()
        for state, word in (('done', 'Done'), ('draft', 'Draft')):
            slip = self.slip(state=state)
            code, finding = self.said()
            verdict = finding['verdict']
            self.assertEqual((code, verdict['problem'], verdict['question']), (
                'pay_ended', False, "Is this person in this month's pay run?"))
            self.assertEqual(verdict['reason'], (
                "The payslip for December 2026 is there. Its status is: %s. This person's contract "
                'with %s ended on Tue 22 Dec 2026. A pay run for January 2027 leaves them out.'
                % (word, self.company.name)))
            self.assertNotIn("Why is this person's payroll not made?",
                             self.look(self.payroll, self.person)['questions'])
            self.assertNotIn('payslip for', verdict['ai_reason'])       # it stays here
            self.env.cr.execute("UPDATE hr_payslip SET state = 'cancel' WHERE id = %s", (slip.id,))
            self.env.invalidate_all()
            self.assertTrue(self.said()[1]['verdict']['problem'])       # a cancelled one is none
        # still employed: the real yes is said, not "can"
        self.ended(end=False, state='open')
        self.slip(state='done')
        self.assertEqual(self.said()[1]['verdict']['reason'],
                         'The payslip for December 2026 is there. Its status is: Done.')

        # in Vietnamese the status is not left in English
        self.env['res.lang']._activate_lang('vi_VN')
        env = self.as_user(self.payroll)(context={'lang': 'vi_VN'})
        slip = env['hr.payslip'].search([('employee_id', '=', self.person.id)], limit=1)
        self.assertEqual(P._status_word(env, slip), 'Hoàn thành')

    def test_07c_a_payslip_that_does_not_show_the_month_is_paid(self):
        self.ended()
        problem = lambda: self.said()[1]['verdict']['problem']      # noqa: E731
        self.slip(end=date(2026, 12, 15), state='done')             # the first half only
        self.assertTrue(problem())
        self.slip(state='done', pb_run_kind='topup')
        self.assertTrue(problem())
        self.assertIn('December 2026, an extra payslip',
                      [f['value'] for f in self.said()[1]['facts']])
        paid = self.slip(state='done')
        self.assertFalse(problem())
        # taken back: nothing is claimed either way
        self.slip(state='done').credit_note = True
        self.env.flush_all()
        verdict = self.said()[1]['verdict']
        self.assertFalse(verdict['problem'])
        self.assertNotIn('is there', verdict['reason'])
        self.assertNotIn('still', verdict['reason'])
        self.assertTrue(paid)

    def test_07d_who_may_not_see_payslips_hears_no_hint(self):
        """Not made, made: the same words for both."""
        self.ended()
        before = self.said(self.people_lead)[1]
        self.assertEqual((before['verdict']['problem'], before['verdict']['question']), (
            False, "Is this person in this month's pay run?"))
        self.assertEqual(before['verdict']['reason'], (
            'A pay run for December 2026 can take this person, up to Tue 22 Dec 2026. This '
            "person's contract with %s ended on Tue 22 Dec 2026. A pay run for January 2027 leaves "
            'them out.' % self.company.name))
        self.slip(state='done')
        self.assertEqual(self.said(self.people_lead)[1], before)

    def facts_of(self, finding):
        return [(f['label'], f['value']) for f in finding['facts'] if 'ontract' not in f['label']]

    def test_07e_a_payslip_for_part_of_the_month(self):
        """N1: the fact says which days, so it does not deny the question."""
        self.ended()
        self.slip(end=date(2026, 12, 15), state='done', run=False)
        code, finding = self.said()
        self.assertTrue(finding['verdict']['problem'])
        self.assertIn('A pay run for December 2026 can still take them',
                      finding['verdict']['reason'])
        self.assertEqual(self.facts_of(finding), [
            ('Newest payslip', 'Tue 1 Dec 2026 to Tue 15 Dec 2026'), ('Payslip status', 'Done')])
        # up to the last day of the contract: it is there, and it says for which days
        self.slip(end=date(2026, 12, 22), start=date(2026, 12, 16), state='done', run=False)
        code, finding = self.said()
        self.assertFalse(finding['verdict']['problem'])
        self.assertTrue(finding['verdict']['reason'].startswith(
            'The payslip for Wed 16 Dec 2026 to Tue 22 Dec 2026 is there. Its status is: Done.'))
        self.assertEqual(self.facts_of(finding)[0],
                         ('Newest payslip', 'Wed 16 Dec 2026 to Tue 22 Dec 2026'))

    def test_07f_a_payslip_with_another_company(self):
        """N1: neither "not made" nor "none yet", and no other company's payslip as a fact."""
        self.ended()
        slip = self.slip(state='done')
        self.payroll.company_ids = [(4, self.other_company.id)]
        self.env.flush_all()
        self.env.cr.execute('UPDATE hr_payslip SET company_id = %s WHERE id = %s',
                            (self.other_company.id, slip.id))
        self.env.invalidate_all()
        both = self.as_user(self.payroll)(context=dict(
            allowed_company_ids=[self.company.id, self.other_company.id]))
        _state, ctx = R.open_subject(both, self.payroll.id, 'hr.employee', self.person.id)
        self.assertTrue(ctx.env['hr.payslip'].search_count([('id', '=', slip.id)]))
        finding, = [f for f in R.run_checks(ctx) if f['key'] == 'pay_run']
        verdict = finding['verdict']
        self.assertEqual((verdict['problem'], verdict['question']), (
            False, "Is this person in this month's pay run?"))
        self.assertNotIn('still', verdict['reason'])
        self.assertNotIn('is there', verdict['reason'])
        self.assertEqual(self.facts_of(finding), [])

    def test_07g_a_refund_is_never_the_newest_payslip(self):
        self.ended()
        self.slip(end=date(2026, 11, 30), run=False, state='done')
        december = self.slip(state='done')
        self.assertEqual(dict(self.facts_of(self.said()[1]))['Newest payslip'], 'December 2026')
        refund = self.slip(state='done')
        refund.credit_note = True
        self.env.flush_all()
        finding = self.said()[1]
        self.assertFalse(finding['verdict']['problem'])
        self.assertEqual(finding['verdict']['question'], "Is this person in this month's pay run?")
        self.assertEqual(self.facts_of(finding), [])        # nor an older one, nor "none yet"
        # a refund of an older month leaves a newer payslip alone
        self.env.cr.execute("UPDATE hr_payslip SET date_from = '2026-11-01', date_to = "
                            "'2026-11-30' WHERE id = %s", (refund.id,))
        self.env.invalidate_all()
        finding = self.said()[1]
        self.assertIn('The payslip for December 2026 is there.', finding['verdict']['reason'])
        self.assertEqual(dict(self.facts_of(finding))['Newest payslip'], 'December 2026')
        # and with no other payslip this month, that is still said
        self.env.cr.execute("UPDATE hr_payslip SET state = 'cancel' WHERE id = %s", (december.id,))
        self.env.invalidate_all()
        self.assertEqual(self.facts_of(self.said()[1]),
                         [('Payslip for December 2026', 'No payslip yet')])

    def test_07h_pay_periods_that_are_no_calendar_months(self):
        """The 21st to the 20th: no sentence says which month's pay run takes them."""
        name = self.company.name
        self.ended()
        slip = self.slip(start=date(2026, 12, 21), end=date(2027, 1, 20), state='done', run=False)
        finding = self.said()[1]
        self.assertEqual(finding['verdict']['reason'], (
            'The payslip for Mon 21 Dec 2026 to Wed 20 Jan 2027 is there. Its status is: Done. '
            "This person's contract with %s ended on Tue 22 Dec 2026." % name))
        self.env.cr.execute("UPDATE hr_payslip SET date_from = '2026-11-21', date_to = "
                            "'2026-12-20' WHERE id = %s", (slip.id,))
        self.env.invalidate_all()
        finding = self.said()[1]
        self.assertTrue(finding['verdict']['problem'])
        self.assertEqual(finding['verdict']['reason'], (
            "This person's contract with %s ended on Tue 22 Dec 2026. A pay run can take them only "
            'for the days up to that day.' % name))
        self.assertEqual(self.facts_of(finding)[0],
                         ('Newest payslip', 'Sat 21 Nov 2026 to Sun 20 Dec 2026'))
        contract = self.ended(end=False, state='open')
        self.assertEqual(self.said()[1]['verdict']['reason'],
                         'A pay run for December 2026 can take this person.')
        contract.date_start = date(2026, 12, 22)        # which month's run: cannot be told
        self.assertFalse(SAYS_PAY & self.codes(self.payroll, self.person))
        # who may not see payslips gets the same words as ever
        self.assertEqual(self.said(self.people_lead)[1]['verdict']['reason'],
                         'A pay run for December 2026 can take this person.')

    def test_07i_an_old_draft_is_not_the_next_contract(self):
        """N2: only a draft that starts after the end can be."""
        self.ended()
        draft = self.make_contract(self.person, state='draft', start=date(2025, 1, 1))
        for start, said in ((date(2025, 1, 1), False), (date(2026, 12, 22), False),
                            (date(2026, 12, 23), True), (date(2027, 2, 1), True)):
            draft.date_start = start
            reason = self.said()[1]['verdict']['reason']
            self.assertEqual('Their next contract is still a draft.' in reason, said, start)

    def test_07j_ended_last_month(self):
        """N3: 31 December, asked on 2 January."""
        name, ends = self.company.name, 'Thu 31 Dec 2026'
        start = ("This person's last contract with %s ended on %s. No contract runs in January "
                 '2027. ' % (name, ends))
        can = 'A pay run for December 2026 can take this person, up to %s.' % ends
        self.ended(end=date(2026, 12, 31))

        def said(user=None):
            return self.findings(user or self.payroll, self.person)['ended']
        with patch.object(P, '_today', lambda env: date(2027, 1, 2)):
            blind = said(self.people_lead)
            self.assertEqual(blind['verdict']['reason'], start + can)
            self.assertEqual(self.facts_of(blind), [('Month', 'January 2027')])
            finding = said()
            self.assertEqual(finding['verdict']['reason'], start + can)
            self.assertIn(('Payslip for December 2026', 'No payslip yet'), self.facts_of(finding))
            self.slip(state='done')
            finding = said()
            self.assertEqual(finding['verdict']['reason'], start + (
                'The payslip for December 2026 is there. Its status is: Done.'))
            self.assertIn(('Newest payslip', 'December 2026'), self.facts_of(finding))
            self.assertNotIn(name, finding['verdict']['ai_reason'])
            self.assertNotIn('2026', finding['verdict']['ai_reason'])
            self.assertEqual(said(self.people_lead), blind)         # no hint (M1)
            self.assertFalse(SAYS_PAY & self.codes(self.payroll, self.person))
            # a next contract does not hide it
            self.make_contract(self.person, state='open', start=date(2027, 2, 1))
            later = self.findings(self.payroll, self.person)['starts_later']['verdict']['reason']
            self.assertIn('The contract before that ended on %s. The payslip for December 2026 '
                          'is there.' % ends, later)
            self.ended(end=date(2026, 12, 31))
            self.make_contract(self.person, state='draft', start=date(2027, 1, 1))
            self.assertIn('is still a draft.', self.reason(self.payroll, self.person, 'not_running'))
            self.assertIn('The contract before that ended on %s.' % ends,
                          self.reason(self.payroll, self.person, 'not_running'))
            # what cannot be told stays out
            self.ended(end=date(2026, 12, 31))
            self.env.cr.execute('UPDATE hr_payslip SET state = %s', ('cancel',))
            self.env.invalidate_all()
            self.no_scheme = True
            self.assertEqual(said()['verdict']['reason'], start.strip())
            self.no_scheme = False
            with patch.object(P, '_hosted', lambda env, who, start, end: set(
                    who.ids if start.month == 12 else ())):
                self.assertEqual(said()['verdict']['reason'], start.strip())
        with patch.object(P, '_today', lambda env: date(2027, 2, 1)):       # long ago by now
            self.assertNotIn('December 2026 can', said()['verdict']['reason'])

    def test_07l_a_payslip_though_no_contract_runs(self):
        """The contract was ended back in November, after December was paid."""
        self.ended(end=date(2026, 11, 30))
        missing = "Why is this person missing from this month's pay run?"
        before = self.findings(self.payroll, self.person)['ended']['verdict']
        blind = self.findings(self.people_lead, self.person)['ended']
        self.assertEqual(before['question'], missing)
        slip = self.slip(state='done')
        got = self.findings(self.payroll, self.person)['ended']['verdict']
        self.assertEqual(got['question'], "Is this person in this month's pay run?")
        self.assertIn('The payslip for December 2026 is there. Its status is: Done.', got['reason'])
        self.assertEqual(self.findings(self.people_lead, self.person)['ended'], blind)
        self.env.cr.execute('UPDATE hr_payslip SET credit_note = true WHERE id = %s', (slip.id,))
        self.env.invalidate_all()
        got = self.findings(self.payroll, self.person)['ended']['verdict']
        self.assertNotEqual(got['question'], missing)
        self.assertNotIn('payslip', got['reason'])

    def test_07k_no_month_is_skipped(self):
        """30 January, and the contract ends on 1 March: February is named too."""
        self.ended(end=date(2027, 3, 1), state='open')
        for day in (30, 31):
            with patch.object(P, '_today', lambda env: date(2027, 1, day)):     # noqa: B023
                self.assertEqual(self.said()[1]['verdict']['reason'], (
                    "A pay run for January 2027 can take this person. This person's contract with "
                    '%s ends on Mon 1 Mar 2027. Pay runs from February 2027 to March 2027 can take '
                    'them, up to that day. A pay run for April 2027 leaves them out.'
                    % self.company.name))

    # ----------------------------------------------------------- the other answers
    def test_08_manager(self):
        self.assertEqual(self.reason(self.officer, self.person, 'manager'),
                         "This person's manager is Liam Line.")
        self.e_line.active = False
        self.assertIn('archived', self.reason(self.officer, self.person, 'manager'))
        # a manager the asker may not open: neither the name nor "no manager"
        self.person.parent_id = self.env['hr.employee'].create(
            {'name': 'Zed Elsewhere', 'company_id': self.other_company.id})
        self.assertFalse({'manager', 'no_manager'} & self.codes(self.payroll, self.person))

    def test_09_good_news(self):
        got = self.findings(self.payroll, self.person)
        self.assertEqual(got['bank']['verdict']['reason'],
                         'Yes. This person has a bank account saved.')
        self.assertEqual(got['login']['verdict']['reason'],
                         'This person has a login, and it is switched on.')
        self.assertIn('It has no end date.', got['dates']['verdict']['reason'])
        for code in ('bank', 'login', 'dates', 'manager'):
            self.assertEqual((got[code]['verdict']['kind'], got[code]['verdict']['problem']),
                             ('info', False), code)
        self.contract.date_end = date(2027, 6, 30)
        self.assertIn('to Wed 30 Jun 2027.', self.reason(self.payroll, self.person, 'dates'))
        # the opposite news, and somebody who left, take their place
        self.worker_login.active = False
        self.person.bank_account_ids = [(5, 0, 0)]
        self.assertFalse({'bank', 'login'} & self.codes(self.payroll, self.person))
        self.person.active = False
        self.assertEqual(self.codes(self.payroll, self.person), {'left'})

    def test_10_scheme(self):
        if 'pb.scheme.board' not in self.env:
            self.skipTest('pay schemes are not installed')
        Board, asked = self.registry['pb.scheme.board'], []

        def scheme(board, employee_id):
            asked.append((board.env.uid, board.env.su, employee_id))
            return {'found': True, 'main': {'name': 'Monthly office staff'}}
        with patch.object(Board, 'person_scheme', scheme):
            for record in (self.person, self.contract):
                self.assertEqual(self.reason(self.payroll, record, 'scheme'),
                                 'The pay scheme “Monthly office staff” covers this person.')
        self.assertEqual(set(asked), {(self.payroll.id, False, self.person.id)})
        with patch.object(Board, 'person_scheme', lambda s, i: {'found': True, 'main': None}):
            self.assertNotIn('scheme', self.codes(self.payroll, self.person))
        with patch.object(Board, '_can_read', lambda s: False):      # the block's own rule
            self.assertNotIn('scheme', self.codes(self.payroll, self.person))

    def test_11_contract(self):
        got = self.findings(self.payroll, self.contract)
        self.assertEqual(got['running']['verdict']['reason'], 'Yes. This contract is running.')
        self.assertEqual(got['no_end']['verdict']['reason'], 'This contract has no end date.')
        self.contract.date_end = date(2027, 6, 30)
        got = self.findings(self.payroll, self.contract)
        self.assertEqual(got['ends']['verdict']['reason'], 'This contract ends on Wed 30 Jun 2027.')
        self.assertEqual(got['ends']['verdict']['question'], 'When does this contract end?')
        self.contract.date_end = date(2027, 1, 5)
        self.assertFalse({'ends', 'no_end'} & self.codes(self.payroll, self.contract))
        self.assertIn('ending_soon', self.codes(self.payroll, self.contract))
        self.contract.date_end = date(2026, 12, 22)
        got = self.codes(self.payroll, self.contract)
        self.assertIn('ended', got)
        self.assertFalse({'running', 'ends', 'no_end', 'ending_soon'} & got)

    def test_12_a_healthy_person_has_questions(self):
        for record, least in ((self.person, 4), (self.contract, 2)):
            findings = self.findings(self.payroll, record)
            self.assertFalse([c for c, f in findings.items() if f['verdict']['problem']])
            asked = [f['verdict']['question'] for f in findings.values()]
            self.assertEqual(len(asked), len(set(asked)))
            look = self.look(self.payroll, record)
            self.assertGreaterEqual(len(look['questions']), least)
            self.assertLessEqual(len(look['questions']), 5)
            # F3: what the card has no room for is still there to be offered
            self.assertEqual(look['questions'], asked[:5])
            self.assertEqual(sorted(look['questions'] + look['more']), sorted(asked))
        # problems first, and approvals keep their three
        self.worker_login.active = False
        self.assertEqual(self.look(self.payroll, self.person)['questions'][:2], [
            'Why can this person not sign in?', "Is this person in this month's pay run?"])
        self.assertEqual({m: s['questions'] for m, s in R.SUBJECTS.items()}, {
            'hr.employee': 5, 'hr.contract': 5, 'hr.leave': 3, 'biz.approval.request': 3})

    def test_12b_the_likeliest_come_first_on_the_next_card(self):
        """Pay, time off, the manager, then the rest, among those the first card left out."""
        def finding(key):
            return {'key': key, 'verdict': R.info(key, key, 'x')}
        everything = [finding(key) for key in (
            'login', 'dates', 'change_waiting', 'manager', 'time_off_waiting', 'time_off', 'bank',
            'scheme', 'pay_run')]
        self.assertEqual(A.rest(everything, ['pay_run']), [
            'bank', 'scheme', 'time_off_waiting', 'time_off', 'manager', 'login', 'dates',
            'change_waiting'])
        # for a real person whose problems took the first places
        self.worker_login.active = False
        self.person.write({'parent_id': False, 'bank_account_ids': [(5, 0, 0)]})
        look = self.look(self.payroll, self.person)
        rank = {f['verdict']['question']: A.LIKELY.get(f['key'], 3)
                for f in self.findings(self.payroll, self.person).values()}
        order = [rank[q] for q in look['more']]
        self.assertEqual(order, sorted(order))

    # ------------------------------------------------------- the three real questions
    def test_13_the_real_questions_reach_the_model(self):
        self.ended()
        self.person.name = 'Quentin Sample'
        route = patch.object(P.leave_route, 'outcomes', lambda env, employee, others=None: {
            1: ((False, (self.line.id,)), (False, (self.payroll.id,)))})
        with route:
            for typed, code in TYPED_LIVE:
                provider = FakeProvider({'pick': code, 'sure': True})
                with self.ai(provider):
                    said = self.ask_desk(self.payroll, self.person, typed)
                sent = json.loads(provider.calls[0]['messages'][1]['content'])
                offered = {row['code']: row for row in sent['findings']}
                self.assertIn(code, offered, typed)
                self.assertEqual(sent['question'], typed)
                self.assertEqual(said['headline'], A.shown(
                    self.findings(self.payroll, self.person)[code])['headline'])
                # no more personal data than before: no name, no date, no fact of a new answer
                for new in ('pay_ended', 'time_off_path', 'time_off_only', 'manager', 'scheme',
                            'bank', 'login'):
                    row = offered.get(new)
                    self.assertFalse(row and row['facts'], new)
                for secret in ('Quentin', 'Liam', 'Paula', '22 Dec', '2026', self.company.name,
                               str(int(WAGE)), ACCOUNT):
                    self.assertNotIn(secret, provider.sent, typed)
            sent = {row['code']: row for row in sent['findings']}
            self.assertIn('payroll', sent['pay_ended']['reason'])
            self.assertIn('CEO', sent['time_off_only']['reason'])
            self.assertIn('leave', sent['time_off_only']['reason'])

    def test_14_without_the_ai_the_common_ones_are_matched_and_the_rest_is_no_guess(self):
        self.ended()
        route = patch.object(P.leave_route, 'outcomes', lambda env, employee, others=None: {
            1: ((False, (self.line.id,)), (False, (self.payroll.id,)))})
        with route:
            found = self.findings(self.payroll, self.person)
            for typed, code in TYPED_LIVE:
                said = self.ask_desk(self.payroll, self.person, typed)
                self.assertEqual(said['headline'], A.shown(found[code])['headline'], typed)
            # the way to somebody else is a set-up matter: the soft sentence, no fix (D7)
            said = self.ask_desk(self.payroll, self.person, TYPED_LIVE[1][0])
            self.assertEqual(said['state'], 'setup')
            self.assertNothingOf(self.note(self.payroll, said['case_id']), said)
            said = self.ask_desk(self.payroll, self.person, 'Why was the payslip wrong?')
            self.assertEqual((said['state'], said['headline']), ('other', ''))

    # ---------------------------------------------------------------- nothing leaks
    def test_15_nothing_private_in_the_new_answers(self):
        self.ended()
        self.slip()
        for user in (self.payroll, self.people_lead):
            for record in (self.person, self.env['hr.contract'].search(
                    [('employee_id', '=', self.person.id)])):
                desk, look = self.desk(user), self.look(user, record)
                got = [look] + [desk.rpc_ask(look['case_id'], f['verdict']['question'])
                                for f in self.findings(user, record).values()]
                text = json.dumps(got, ensure_ascii=False)
                for secret in (str(int(WAGE)), '{:,.0f}'.format(WAGE), ACCOUNT, TYPED, 'ID4477112'):
                    self.assertNotIn(secret, text)

    def test_16_the_new_checks_only_run_as_the_asker(self):
        """S3, for each of them; and nobody else gets one of the answers."""
        checks = {c['key']: c for c in R.CHECKS['hr.employee']}
        self.assertTrue(NEW_CHECKS <= set(checks))
        env = self.as_user(self.payroll)
        _state, ctx = R.open_subject(env, self.payroll.id, 'hr.employee', self.person.id)
        for key in NEW_CHECKS:
            with self.assertRaises(R.DeskRefused):
                checks[key]['run'](env['base'].sudo().env, ctx.record, ctx)
            with self.assertRaises(R.DeskRefused):
                checks[key]['run'](env, ctx.record.sudo(), ctx)
        for user in (self.dave, self.line, self.worker_login, self.abroad):
            self.shut_out(user, self.person)


@tagged('post_install', '-at_install', 'payai_desk')
class TestDeskTimeOff(OnThatDay, DeskHelp, LeaveSetupCase):
    """Who approves time off, against what a REAL request does."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        def user(login, name, *groups):
            return cls.env['res.users'].with_context(no_reset_password=True).create({
                'name': name, 'login': login, 'company_id': cls.company.id,
                'company_ids': [(6, 0, cls.company.ids)],
                'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user',) + groups])]})
        cls.lead = user('p8_lead', 'DEMO Hope HR-manager', 'hr.group_hr_manager',
                        'hr_holidays.group_hr_holidays_manager')
        cls.clerk = user('p8_ls_clerk', 'DEMO Cleo Clerk', 'hr.group_hr_user',
                         'hr_holidays.group_hr_holidays_user')
        cls.serial = 0

    def setUp(self):
        super().setUp()
        self.no_provider()
        # this company's own kinds only, so each test says which there are
        self.env['hr.leave.type'].search([('company_id', 'in', (False, self.company.id))]).active \
            = False

    def desk(self, user):
        return self.env['payai.desk'].with_user(user).with_company(self.company)

    def findings(self, user, record):
        state, ctx = R.open_subject(self.desk(user).env, user.id, record._name, record.id)
        self.assertEqual(state, 'ok')
        return {f['verdict']['code']: f for f in R.run_checks(ctx) if f['verdict']}

    def expect(self, employee=None):
        env = self.desk(self.lead).env
        return leave_route.outcomes(env, env['hr.employee'].browse((employee or self.e_staff).id))

    def really(self, kind, user=None, employee=None, weeks=1):
        """The steps and seats of a request that is truly sent in."""
        request = self.request(self.leave(kind, user=user, employee=employee, weeks=weeks))
        self.assertEqual(request.state, 'pending', request.block_reason)
        turns = [(step.kind == 'joint', tuple(sorted(step.seat_ids.user_id.ids)))
                 for step in self.included(request) if step.kind not in ('notify', 'fast')]
        return tuple(t for i, t in enumerate(turns) if not i or t != turns[i - 1])

    def truly_asked(self, kind, weeks=1, day=None):
        """Who is asked, step by step, by a request that is sent in and approved."""
        if day:
            leave = self.env['hr.leave'].with_user(self.staff).with_company(self.company).create({
                'holiday_status_id': kind.id, 'employee_id': self.e_staff.id,
                'request_date_from': day, 'request_date_to': day})
        else:
            leave = self.leave(kind, weeks=weeks)
        out, request = [], self.request(leave)
        while request.state == 'pending':
            step = request.step_ids.filtered(lambda s: s.status == 'active')
            seats = step.seat_ids.filtered(lambda s: s.status == 'open')
            turn = (step.kind == 'joint', tuple(sorted(set(seats.acting_user_id.ids))))
            if turn not in out[-1:]:
                out.append(turn)
            leave.with_user(seats[0].acting_user_id).with_company(self.company).action_approve()
            request.invalidate_recordset()
            self.assertLess(len(out), 9)
        self.assertIn(request.state, ('approved', 'applied'), request.block_reason)
        return tuple(out)

    def hand_over(self, principal, delegate, days=(0, 3)):
        today = date.today()
        return self.env['biz.approval.delegation'].create({
            'company_id': self.company.id, 'principal_user_id': principal.id,
            'delegate_user_id': delegate.id, 'reason': 'DEMO away',
            'date_from': today + timedelta(days=days[0]),
            'date_to': today + timedelta(days=days[1])})

    def rules(self, **more):
        """Publish the approval rules on the paths of this company."""
        safe = {'prepared': False, 'personal': False, 'reason': False, 'notify': 0,
                'exceptions': []}
        repeated = more.pop('repeated', 'different')
        for version in self.lp_bindings().workflow_id.published_version_id:
            definition = json.loads(json.dumps(version.definition))
            definition['safeguards'].update(approval_rules=dict(safe, **more), repeated=repeated)
            self.env.flush_all()
            self.env.cr.execute(
                'UPDATE biz_approval_workflow_version SET definition = %s WHERE id = %s',
                (json.dumps(definition), version.id))
        self.env.invalidate_all()

    def test_10_a_hand_over_is_followed(self):
        """S2: who is asked TODAY, on both kinds of route and with the approval rules."""
        for way in ('legacy', 'paths', 'rules'):
            if way == 'paths':
                self.adopt()
            if way == 'rules':
                self.rules()
            both = self.kind('both')
            base = 1 + 3 * ('legacy', 'paths', 'rules').index(way)
            weeks = iter(range(base, base + 3))
            self.assertEqual(self.expect()[both.id], self.truly_asked(both, next(weeks)), way)
            cover = self.hand_over(self.boss, self.officer)
            said = self.expect()[both.id]
            self.assertEqual(said[0], (False, (self.officer.id,)), way)
            self.assertEqual(said, self.truly_asked(both, next(weeks)), way)
            cover.state = 'revoked'
            later = self.hand_over(self.boss, self.standin, days=(2, 5))    # not today
            said = self.expect()[both.id]
            self.assertEqual(said[0], (False, (self.boss.id,)), way)
            self.assertEqual(said, self.truly_asked(both, next(weeks)), way)
            later.state = 'revoked'
            both.active = False

    def test_11_a_stand_in_who_may_not_decide(self):
        self.adopt()
        self.rules()
        kind = self.kind('manager')
        # the stand-in is the person the time off is for: the engine leaves the seat alone
        cover = self.hand_over(self.boss, self.staff)
        self.assertEqual(self.expect()[kind.id], ((False, (self.boss.id,)),))
        self.assertEqual(self.expect()[kind.id], self.truly_asked(kind))
        cover.state = 'revoked'
        # the stand-in of step 2 approved step 1 already: the place stays with its owner
        two = self.kind('both')
        cover = self.hand_over(self.hr, self.boss)
        said = self.expect()[two.id]
        self.assertEqual(said, ((False, (self.boss.id,)), (False, (self.hr.id,))))
        self.assertEqual(said, self.truly_asked(two, weeks=3))
        cover.state = 'revoked'
        # the stand-in of step 1 holds step 2, and nobody may approve twice: a real request
        # stops there, so nothing is said
        self.hand_over(self.boss, self.hr)
        both = self.kind('both')
        self.assertIsNone(self.expect()[both.id])
        leave = self.leave(both, weeks=2)
        leave.with_user(self.hr).with_company(self.company).action_approve()
        self.assertEqual(self.request(leave).state, 'blocked')

    def test_12_a_stand_in_the_asker_may_not_read(self):
        self.adopt()
        kind = self.kind('manager')
        self.hand_over(self.boss, self.named)
        self.assertIn('goes to DEMO Nia Named.',
                      self.reason(self.lead, self.e_staff, 'time_off_path'))
        Users, real = self.registry['res.users'], self.registry['res.users']._filtered_access
        with patch.object(Users, '_filtered_access',
                          lambda users, op: real(users, op) - users.browse(self.named.id)):
            self.assertIsNone(self.expect()[kind.id])

    def test_13_while_this_month_is_being_paid(self):
        """S3: the ordinary request, not the extra step for a day in a month being paid."""
        self.adopt()
        self.company.pb_lp_payrun_on = True
        kind, today = self.kind('manager'), date.today()
        while today.weekday() > 4:          # a day somebody works
            today += timedelta(days=1)
        ordinary = self.expect()[kind.id]
        self.assertEqual(ordinary, ((False, (self.boss.id,)),))
        run = self._run(today.replace(day=1), self.e_staff, 'approval_pending')
        run.date_end = date.today() + timedelta(days=5)
        self.env.flush_all()
        self.assertEqual(self.expect()[kind.id], ordinary)
        self.assertIn('one for days whose pay is already being worked out',
                      self.reason(self.lead, self.e_staff, 'time_off_path'))
        after = run.date_end + timedelta(days=1)
        while after.weekday() > 4:
            after += timedelta(days=1)
        self.assertEqual(ordinary, self.truly_asked(kind, day=after))
        self.assertEqual(self.truly_asked(kind, day=today),
                         ordinary + ((False, (self.pay.id,)),))
        # no ordinary day to be found: silent
        run.date_end = date.today() + timedelta(days=600)
        self.env.flush_all()
        self.assertIsNone(self.expect()[kind.id])

    def test_14_kinds_approved_at_once_among_others(self):
        self.adopt()
        self.kind('manager')
        only = lambda: self.findings(self.lead, self.e_staff)['time_off_only']  # noqa: E731
        self.assertEqual(only()['verdict']['reason_user'], (
            'Time off for this person goes only to the people on its approval steps, and to '
            'whoever stands in for them.'))
        self.kind('manager')
        self.kind('no_validation')
        said = ('Some kinds of time off for this person are approved at once. The kinds that need '
                'approval go only to the people on their approval steps, and to whoever stands '
                'in for them.')
        self.assertEqual(only()['verdict']['reason_user'], said)
        self.kind('no_validation')              # neither way is the most
        self.assertEqual(only()['verdict']['reason_user'], said)
        self.kind('no_validation')
        got = self.findings(self.lead, self.e_staff)
        self.assertIn('Most kinds', got['time_off_path']['verdict']['reason'])
        self.assertNotIn('time_off_only', got)

    def test_15_more_ways_than_are_listed(self):
        self.adopt()
        kinds = [self.kind('manager').id for _i in range(6)]
        ways = [((False, (u.id,)),) for u in (
            self.boss, self.boss2, self.hr, self.pay, self.named, self.standin)]
        for n in (4, 6):
            with patch.object(leave_route, 'outcomes',
                              lambda env, employee, others=None: dict(
                                  zip(kinds[:n], ways))):     # noqa: B023
                facts = self.findings(self.lead, self.e_staff)['time_off_path']['facts']
            self.assertEqual([f['label'] for f in facts], [
                'One way', 'Another way', 'A third way', 'A fourth way'] + [
                'More ways, not listed here'] * (n > 4))
            self.assertEqual(str(facts[-1]['value']), '2' if n > 4 else 'DEMO Pat Payroll')

    def test_16_another_way_only_where_there_is_one(self):
        """Small 3: the examples follow the extra checks of this company, and a real request."""
        company = self.company
        company.write({'pb_lp_long_on': False, 'pb_lp_unpaid_on': False, 'pb_lp_payrun_on': False})
        self.adopt()
        kind = self.kind('manager')
        LONG, PAID = 'for example a long one', 'one for days whose pay is already being worked out'

        def said():
            reason = self.reason(self.lead, self.e_staff, 'time_off_path')
            self.assertTrue(reason.endswith('when somebody is away.'), reason)
            return LONG in reason, PAID in reason
        for long_on, payrun_on in ((False, False), (True, False), (False, True), (True, True)):
            company.write({'pb_lp_long_on': long_on, 'pb_lp_payrun_on': payrun_on})
            self.assertEqual(said(), (long_on, payrun_on))
        # HR is asked anyway on this path, so a long request goes the same way
        kind.active = False
        self.kind('both')
        self.assertEqual(said(), (False, True))

    def test_17_another_way_on_the_older_route(self):
        """No approval paths: what the route itself asks about decides."""
        self.company.write({'pb_lp_long_on': True, 'pb_lp_payrun_on': True})   # not in use here
        kind, env = self.kind('hr'), self.desk(self.lead).env
        version = self.company._lp_legacy_workflow().published_version_id
        base = json.loads(json.dumps(version.definition))

        def others(*conditions, ordinary=((False, (self.hr.id,)),)):
            """With one more step for each condition, asked of DEMO Pat Payroll."""
            definition = json.loads(json.dumps(base))
            for n, condition in enumerate(conditions):
                definition['steps'].append({
                    'key': 'more%s' % n, 'kind': 'approve', 'title': 'More', 'min_amount': 0,
                    'who': {'mode': 'people', 'user_ids': [self.pay.id]}, 'condition': condition})
            self.env.flush_all()
            self.env.cr.execute(
                'UPDATE biz_approval_workflow_version SET definition = %s WHERE id = %s',
                (json.dumps(definition), version.id))
            self.env.invalidate_all()
            found = set()
            got = leave_route.outcomes(env, env['hr.employee'].browse(self.e_staff.id), found)
            self.assertEqual(got[kind.id], ordinary)
            return found
        many = {'fact': 'days', 'op': 'gt', 'value': 5}
        paid = {'fact': 'overlaps_payroll_cutoff', 'op': 'eq', 'value': True}
        self.assertEqual(others(), set())
        self.assertEqual(others(many), {leave_route.LONG})
        self.assertEqual(others(paid), {leave_route.PAID})
        self.assertEqual(others(many, paid), {leave_route.LONG, leave_route.PAID})
        # every step has a condition: an ordinary day is approved at once, a long one is not
        for condition, words in ((many, 'a long one'), (paid, 'already being worked out')):
            for step in base['steps']:
                step['condition'] = condition
            self.assertEqual(others(ordinary=()), {
                leave_route.LONG if condition is many else leave_route.PAID})
            with patch.object(leave_route, 'kinds', lambda env, who: env['hr.leave.type'].browse(kind.id)):
                said = self.reason(self.lead, self.e_staff, 'time_off_path')
            self.assertIn('Some requests still need approval', said)
            self.assertIn(words, said)

    def test_01_the_same_people_as_a_real_request(self):
        """On the company's own route first, then on its approval paths."""
        for adopted in (False, True):
            if adopted:
                self.adopt()
            for week, validation in enumerate(('manager', 'both', 'hr'), 1 + 3 * adopted):
                kind = self.kind(validation)
                said = self.expect()[kind.id]
                self.assertTrue(said, (adopted, validation))
                self.assertEqual(said, self.really(kind, weeks=week), (adopted, validation))

    def test_02_people_who_step_aside(self):
        self.adopt()
        kind = self.kind('manager')
        self.e_staff.write({'parent_id': self.e_nologin.id, 'leave_manager_id': False})
        self.assertEqual(self.expect()[kind.id], ((False, (self.hr.id,)),))   # no login: HR
        self.assertEqual(self.expect()[kind.id], self.really(kind))
        # the head of HR asks: they are never the one who approves it
        e_hr = self.env['hr.employee'].create({
            'name': 'DEMO Hana HR', 'company_id': self.company.id, 'user_id': self.hr.id,
            'parent_id': self.e_boss.id})
        kind = self.kind('hr')
        said = self.expect(e_hr)[kind.id]
        self.assertFalse(said and self.hr.id in said[0][1])

    def test_03_the_answer(self):
        self.adopt()
        self.kind('both', name='DEMO Private medical')
        got = self.findings(self.lead, self.e_staff)
        self.assertEqual(got['time_off_path']['verdict']['reason'], (
            'Time off for this person goes to DEMO Bea Boss, then to DEMO Hana HR. A request can go '
            'another way when somebody is away.'))
        self.assertEqual([(f['label'], f['value']) for f in got['time_off_path']['facts']],
                         [('Step 1', 'DEMO Bea Boss'), ('Step 2', 'DEMO Hana HR')])
        # "why not somebody else" is set-up: one sentence, the rest for support
        look = self.desk(self.lead).rpc_look('hr.employee', self.e_staff.id)
        question = got['time_off_only']['verdict']['question']
        said = self.desk(self.lead).rpc_ask(look['case_id'], question)
        self.assertEqual((said['state'], said['headline']), (
            'setup', 'Time off for this person goes only to the people on its approval steps, and to '
            'whoever stands in for them.'))
        self.assertNotIn('facts', said)
        note = self.note(self.lead, look['case_id'])
        self.assertEqual(note['where'], ['Leave set-up: Approvals'])
        self.assertIn({'label': 'Step 1', 'value': 'DEMO Bea Boss'}, note['facts'])
        # the person who was meant may be on the steps: the note does not say otherwise
        self.assertNotIn('anybody else', note['reason'])
        self.assertIn('If the facts name them', note['fix_steps'][0])
        self.assertNothingOf(note, said, self.desk(self.lead).rpc_case(look['case_id']))
        self.assertNotIn('medical', json.dumps([look, said, strings(got)], default=str))

    def test_04_kinds_that_differ(self):
        self.adopt()
        self.kind('manager')
        self.kind('manager')
        self.kind('hr', name='DEMO Private medical')
        reason = self.reason(self.lead, self.e_staff, 'time_off_path')
        self.assertTrue(reason.startswith(
            'Most kinds of time off for this person go to DEMO Bea Boss.'), reason)
        self.kind('both')
        got = self.findings(self.lead, self.e_staff)
        self.assertTrue(got['time_off_path']['verdict']['reason'].startswith(
            'It depends on the kind of time off.'))
        self.assertEqual([f['label'] for f in got['time_off_path']['facts']],
                         ['One way', 'Another way', 'A third way'])
        self.assertEqual({f['value'] for f in got['time_off_path']['facts']}, {
            'DEMO Bea Boss', 'DEMO Hana HR', 'DEMO Bea Boss, then to DEMO Hana HR'})
        self.assertNotIn('medical', str(got))

    def test_05_approved_at_once(self):
        self.adopt()
        self.kind('no_validation')
        got = self.findings(self.lead, self.e_staff)
        self.assertEqual(got['time_off_path']['verdict']['reason'],
                         'Time off for this person is approved at once. Nobody is asked.')
        self.assertNotIn('time_off_only', got)

    def test_06_what_cannot_be_told_is_not_said(self):
        self.adopt()
        kind = self.kind('hr')
        codes = {'time_off_path', 'time_off_only'}
        self.assertTrue(codes <= set(self.findings(self.lead, self.e_staff)))
        # nobody holds the HR seat: a real request would be stuck
        self.env['biz.approval.responsibility'].search([
            ('company_id', '=', self.company.id), ('role_id', '=', self.role_hr.id)]).active = False
        self.assertIsNone(self.expect()[kind.id])
        self.assertFalse(codes & set(self.findings(self.lead, self.e_staff)))
        # no path at all
        self.env['biz.approval.binding'].search([
            ('company_id', '=', self.company.id),
            ('process_id', '=', self.leave_process.id)]).active = False
        self.assertFalse(codes & set(self.findings(self.lead, self.e_staff)))
        # no kind of time off at all
        kind.active = False
        self.assertFalse(codes & set(self.findings(self.lead, self.e_staff)))

    def test_07_a_name_the_asker_may_not_read(self):
        self.adopt()
        kind = self.kind('manager')
        Users, real = self.registry['res.users'], self.registry['res.users']._filtered_access

        def hidden(users, operation):
            return real(users, operation) - users.browse(self.boss.id)
        with patch.object(Users, '_filtered_access', hidden):
            self.assertIsNone(self.expect()[kind.id])

    def test_08_nothing_is_written(self):
        self.adopt()
        for validation in ('manager', 'both', 'hr'):
            self.kind(validation)
        self.findings(self.lead, self.e_staff)          # lazy settings are made once
        self.env.flush_all()
        ran, cursor = [], type(self.env.cr)
        real = cursor.execute

        def execute(cr, query, *args, **kw):
            ran.append(str(getattr(query, 'code', query)))
            return real(cr, query, *args, **kw)
        with patch.object(cursor, 'execute', execute):
            got = self.expect()
            self.env.flush_all()
        self.assertTrue(all(got.values()))
        self.assertTrue(ran)
        self.assertFalse([q for q in ran if q.lstrip().split(None, 1)[0].upper() in (
            'INSERT', 'UPDATE', 'DELETE')])

    def test_09_a_request_that_waits(self):
        self.adopt()
        kind = self.kind('manager', name='DEMO Private medical')
        self.assertNotIn('time_off_waiting', self.findings(self.lead, self.e_staff))
        leave = self.leave(kind)
        leave.sudo().name = TYPED
        got = self.findings(self.lead, self.e_staff)
        self.assertEqual(got['time_off_waiting']['verdict']['reason'],
                         'Yes. A time off request of this person is waiting for DEMO Bea Boss.')
        # may read the leave, but the approvals screen does not show it: not a word
        self.assertTrue(leave.with_user(self.clerk).has_access('read'))
        self.assertNotIn('time_off_waiting', self.findings(self.clerk, self.e_staff))
        self.leave(kind, weeks=3)
        got = self.findings(self.lead, self.e_staff)
        self.assertIn('Some time off requests', got['time_off_waiting']['verdict']['reason'])
        desk = self.desk(self.lead)
        look = desk.rpc_look('hr.employee', self.e_staff.id)
        everything = json.dumps([look, got] + [
            desk.rpc_ask(look['case_id'], f['verdict']['question']) for f in got.values()],
            default=str, ensure_ascii=False)
        for secret in (TYPED, 'medical', kind.name, 'DEMO LS time off'):
            self.assertNotIn(secret, everything)
        # whoever holds it can no longer sign in: "waiting for them" would be half the truth
        self.boss.active = False
        self.assertNotIn('time_off_waiting', self.findings(self.lead, self.e_staff))
