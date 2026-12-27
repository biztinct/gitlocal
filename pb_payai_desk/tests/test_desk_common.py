# -*- coding: utf-8 -*-
"""Common typed questions without the AI: matched when sure, never when not."""
from datetime import date
from unittest.mock import patch

from odoo.tests import TransactionCase, tagged

from ..desk import checks_people as P
from ..desk import common_words as C
from ..desk import registry as R
from .common import FakeProvider
from .test_desk_everyday import OnThatDay
from .test_desk_people import PeopleCase

#: Every everyday answer, and every problem, of a person.
FINE = ('pay_run', 'time_off_path', 'time_off_only', 'manager', 'scheme', 'dates', 'bank', 'login')
ENDED = ('pay_ended', 'time_off_path', 'time_off_only', 'manager', 'scheme', 'dates_ended',
         'bank', 'login')
BAD = ('no_contract', 'no_manager', 'no_scheme', 'no_bank', 'no_login')
CONTRACT = ('running', 'ending_soon')
REQUEST = ('waiting_for', 'manager_no_login')

YES = [
    (ENDED, 'dates_ended', (
        'when did the contract expire', 'When did his contract end?', 'has the contract expired',
        'contract end date', "when did Quentin's contract finish", 'what is the last day of his contract',
        'Can you tell me when the contract ended?', 'Hợp đồng của người này kết thúc khi nào?',
        'hop dong cua nhan vien nay het han khi nao', 'Hợp đồng đã hết hạn chưa?')),
    (FINE, 'dates', ('when does the contract expire', 'when did her contract start?',
                     'contract start and end date', 'Hợp đồng bắt đầu khi nào')),
    (FINE, 'manager', ('who is his manager', "Who's the boss of this person?", 'who is her line manager?',
                       'who does he report to', "who is Quentin Sample's manager",
                       'Ai là quản lý của người này?', 'quan ly cua nhan vien nay la ai')),
    (FINE, 'bank', ('does he have a bank account', 'is there a bank account saved?',
                    'Người này có tài khoản ngân hàng không?')),
    (FINE, 'login', ('can he sign in?', 'can this employee log in', 'does she have a login',
                     'người này đăng nhập được không', 'Người này có tài khoản đăng nhập chưa?')),
    (FINE, 'scheme', ('which pay scheme is he on', 'what is the pay scheme',
                      'chương trình lương của người này la gi'.replace(' la gi', ''))),
    (FINE, 'time_off_path', ('who approves his leave', 'Who will approve her time off?',
                             'Ai duyệt nghỉ phép cho người này?')),
    (FINE, 'time_off_only', ('Why does his leave approval not going to CEO',
                             "why doesn't his time off go to somebody else",
                             'Vì sao đơn nghỉ của người này không gửi đến giám đốc?')),
    (ENDED, 'pay_ended', ('Why is this employee payroll not getting generated', 'why no payslip',
                          "why isn't he in this month's pay run", 'why was he not paid',
                          'Tại sao bảng lương của người này chưa được tạo?')),
    (BAD, 'no_bank', ('why can he not be paid by bank', 'does he have a bank account')),
    (BAD, 'no_login', ("why can't she sign in", 'can he log in')),
    (BAD, 'no_contract', ('why is he missing from the pay run',)),
    (BAD, 'no_manager', ('who is his manager',)),
    (CONTRACT, 'ending_soon', ('when does this contract end', 'when will the contract expire?')),
    (REQUEST, 'waiting_for', ('who should approve this?', 'who is it waiting for',
                              'Yêu cầu này đang chờ ai duyệt?'.replace('Yêu cầu này ', ''))),
]
#: Near a common question, and another question all the same.
NO = [
    (FINE, (
        "who is Sarah's manager", 'whose manager is he', 'who is he the manager of', 'who is Quentin the boss of now', 'who does he manage',
        'who reports to him', 'who is my manager', 'is he a manager', 'Người này là quản lý của ai?',
        'how do i change his manager', 'who was his last manager', 'who is his manager and when does the contract end',
        'what is his bank account number', 'why is his bank account wrong', 'when did he log in',
        'can i sign in', 'has he logged in today', 'why can he not sign in', 'what is his salary',
        'why was the payslip wrong?', 'why was he not paid last month', 'why did the contract end',
        'how do i extend the contract', 'when does his probation end', 'who approved his leave',
        'how many leave days are left?', 'which employees have a bank account',
        'why is his leave not approved', 'how do i add a scheme', 'is it raining', '', '?', 'hm',
        'who approves his overtime', 'why does his contract not end')),
    (ENDED, ('when did the contract start',)),
    (REQUEST, ('why was Marta not asked?', 'who approved this', 'who is his manager')),
]


@tagged('post_install', '-at_install', 'payai_desk')
class TestCommonWords(TransactionCase):

    def findings(self, codes):
        return [{'key': c, 'facts': [], 'verdict': R.info(c, c, c)} for c in codes]

    def picked(self, codes, typed):
        got = C.pick(self.findings(codes), typed, 'Quentin Sample')
        return got and got['verdict']['code']

    def test_common_questions(self):
        for codes, code, questions in YES:
            for typed in questions:
                with self.subTest(typed=typed):
                    self.assertEqual(self.picked(codes, typed), code, C.words_of(typed))

    def test_near_misses_stay_unanswered(self):
        for codes, questions in NO:
            for typed in questions:
                with self.subTest(typed=typed):
                    self.assertIsNone(self.picked(codes, typed), C.words_of(typed))


@tagged('post_install', '-at_install', 'payai_desk')
class TestCommonOnRecords(OnThatDay, PeopleCase):

    def ended(self, **values):
        self.env['hr.contract'].search([('employee_id', '=', self.person.id)]).unlink()
        return self.make_contract(self.person, **dict(
            {'state': 'close', 'start': date(2026, 1, 1), 'end': date(2026, 12, 22)}, **values))

    def test_the_live_question(self):
        """28 December 2026, no AI connected: "when did the contract expire"."""
        self.ended()
        said = self.ask_desk(self.payroll, self.person, 'when did the contract expire')
        self.assertEqual((said['state'], said['headline'], said['ai'], said['used']), (
            'answer', "This person's contract with %s ended on Tue 22 Dec 2026." % self.company.name,
            'off', 0))
        said = self.ask_desk(self.payroll, self.person, 'who is his manager')
        self.assertEqual(said['headline'], "This person's manager is Liam Line.")

    def test_the_end_only_for_who_sees_every_contract(self):
        contract = self.ended()
        self.assertIn('dates_ended', self.codes(self.payroll, self.person))
        with patch.object(P, '_every_contract', lambda env, employee: None):
            self.assertNotIn('dates_ended', self.codes(self.payroll, self.person))
        # the last day itself is not "ended", and a cancelled contract is no contract
        contract.date_end = date(2026, 12, 27)
        self.assertNotIn('dates_ended', self.codes(self.payroll, self.person))
        contract.write({'date_end': date(2026, 12, 22), 'state': 'cancel'})
        self.assertNotIn('dates_ended', self.codes(self.payroll, self.person))

    def test_why_nothing_matched(self):
        typed = 'How many leave days are left?'
        said = self.ask_desk(self.payroll, self.person, typed)
        self.assertEqual((said['state'], said['ai']), ('other', 'off'))
        with self.ai(FakeProvider(RuntimeError('secret'))):
            said = self.ask_desk(self.payroll, self.person, typed)
            self.assertEqual((said['state'], said['ai']), ('other', 'failed'))
        with self.ai(FakeProvider({'pick': 'none', 'sure': True}), desk_monthly_limit=1):
            said = self.ask_desk(self.payroll, self.person, typed)
            self.assertEqual((said['state'], said['ai']), ('other', ''))
            said = self.ask_desk(self.payroll, self.person, typed)
            self.assertEqual((said['state'], said['ai'], said['limit_hit']), ('other', 'limit', True))
            # the common ones still work with the month used up
            said = self.ask_desk(self.payroll, self.person, 'who is his manager')
            self.assertEqual(said['state'], 'answer')

    def test_with_ai_the_ai_picks(self):
        provider = FakeProvider({'pick': 'none', 'sure': True})
        with self.ai(provider):
            said = self.ask_desk(self.payroll, self.person, 'who is his manager')
        self.assertEqual((said['state'], len(provider.calls)), ('other', 1))
