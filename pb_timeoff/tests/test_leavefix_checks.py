# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""LEAVEFIX Part B: four leave-request checks follow the policy's own numbers.

Hard constraint: with Rize's live values (annual max 10 working days; maternity
IN 182 calendar, SG 112 calendar, VN 6 months, ID 3 months) every outcome is
identical to the code before LEAVEFIX. T3 proves it against a copy of the old
arithmetic.
"""
import re
from datetime import date, timedelta
from pathlib import Path

import polib
from dateutil.relativedelta import relativedelta

from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged

ROOT = Path(__file__).resolve().parents[1]
BANNED = re.compile(r'\b(?:odoo|editions?|absences?|proration|funding|treatment|divisor|postings?|allocations?|native)\b', re.I)


def old_maternity_cap(code, quantity, start, surviving, children):
    """Verbatim copy of the cap arithmetic in _pb_validate_maternity before LEAVEFIX."""
    max_days = quantity
    if code == 'IN':
        max_days = 182 if surviving < 2 else 84
    if code == 'VN':
        max_days = ((start + relativedelta(months=6 + children - 1)) - start).days
    elif code == 'ID':
        max_days = ((start + relativedelta(months=3)) - start).days
    return max_days


@tagged('post_install', '-at_install', 'pb_leave_policy')
class TestLeavefixChecks(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env['res.company'].create({'name': 'DEMO LEAVEFIX company'})
        cls.env.user.write({'company_ids': [(4, cls.company.id)]})
        cls.Policy = cls.env['pb.leave.policy.edition'].with_company(cls.company)
        cls.Rule = cls.env['pb.leave.policy.rule'].with_company(cls.company)
        cls.LeaveType = cls.env['hr.leave.type'].with_company(cls.company)
        cls.serial = 0

    def setUp(self):
        super().setUp()
        self.types = {}  # leave types made inside a test roll back with it

    def _policy(self, country, lines, **values):
        """A published policy (portal asking, so the evidence check stays out of the way)."""
        self.__class__.serial += 1
        policy = self.Policy.create(dict({
            'name': 'DEMO LEAVEFIX %s' % self.serial, 'code': 'DEMO-LFX-%s' % self.serial,
            'company_id': self.company.id, 'country_id': self.env.ref('base.%s' % country.lower()).id,
            'effective_from': '2026-01-01', 'source_reference': 'DEMO Handbook', 'workflow_mode': 'portal',
            'workflow_authority_ref': 'DEMO owner approval'}, **values))
        for line in lines:
            self.Rule.create(dict({'name': 'DEMO %s' % line['category'], 'edition_id': policy.id,
                                   'pay_treatment': 'paid', 'pay_funding': 'employer'}, **line))
        policy.action_publish()
        return policy

    def _person(self, policy, sex='female'):
        return self.env['hr.employee'].with_company(self.company).create({
            'name': 'DEMO LEAVEFIX person', 'company_id': self.company.id,
            'resource_calendar_id': self.company.resource_calendar_id.id,
            'pb_leave_policy_id': policy.id, 'pb_policy_full_time_confirmed': True, 'sex': sex})

    def _type(self, category, country=False):
        key = (category, country)
        if key not in self.types:
            self.types[key] = self.LeaveType.create({
                'name': 'DEMO LEAVEFIX %s %s' % (category, country or ''), 'company_id': self.company.id,
                'requires_allocation': False, 'leave_validation_type': 'hr', 'pb_policy_category': category,
                'pb_policy_country_id': self.env.ref('base.%s' % country.lower()).id if country else False})
        return self.types[key]

    def _leave(self, employee, category, start, end, country=False, **extra):
        values = {'employee_id': employee.id, 'holiday_status_id': self._type(category, country).id,
                  'request_date_from': str(start), 'request_date_to': str(end), 'name': 'DEMO request'}
        values.update(extra)
        leave = self.env['hr.leave'].with_company(self.company).with_context(leave_fast_create=True).create(values)
        self.assertTrue(leave.pb_policy_rule_id)
        return leave

    # ------------------------------------------------------------------ T1
    def test_t1_max_request_message_names_the_policy_number(self):
        seed = self._policy('VN', [{'category': 'annual', 'quantity': 20, 'counting': 'working',
                                    'limit_period': 'year', 'max_request_days': 10}])
        leave = self._leave(self._person(seed), 'annual', date(2030, 1, 7), date(2030, 1, 25))
        self.assertEqual(leave.number_of_days, 15)
        with self.assertRaisesRegex(UserError, r'^One request of this kind of leave may be at most 10 working days; record an authorised exception\.$'):
            leave._pb_validate_policy()
        ok = self._leave(self._person(seed), 'annual', date(2030, 1, 7), date(2030, 1, 18),
                         pb_policy_evidence_ref='DEMO notice')
        self.assertEqual(ok.number_of_days, 10)
        ok._pb_validate_policy()
        seven = self._policy('VN', [{'category': 'annual', 'quantity': 20, 'counting': 'working',
                                     'limit_period': 'year', 'max_request_days': 7}])
        leave = self._leave(self._person(seven), 'annual', date(2030, 1, 7), date(2030, 1, 16))
        with self.assertRaisesRegex(UserError, r'at most 7 working days;'):
            leave._pb_validate_policy()
        calendar_line = self._policy('VN', [{'category': 'unpaid', 'counting': 'calendar', 'limit_period': 'event',
                                             'max_request_days': 5, 'pay_treatment': 'unpaid', 'pay_funding': 'none'}])
        leave = self._leave(self._person(calendar_line), 'unpaid', date(2030, 1, 7), date(2030, 1, 12))
        with self.assertRaisesRegex(UserError, r'at most 5 calendar days;'):
            leave._pb_validate_policy()
        half = self._policy('VN', [{'category': 'unpaid', 'counting': 'calendar', 'limit_period': 'event',
                                    'max_request_days': 2.5, 'pay_treatment': 'unpaid', 'pay_funding': 'none'}])
        leave = self._leave(self._person(half), 'unpaid', date(2030, 1, 7), date(2030, 1, 9))
        with self.assertRaisesRegex(UserError, r'at most 2\.5 calendar days;'):
            leave._pb_validate_policy()

    # ------------------------------------------------------------------ T2
    def test_t2_notice_threshold_follows_the_policy(self):
        # the threshold is a rule of the email-and-form way of asking; online
        # (LEAVEUNIFY) the request itself is the notice, tested below
        policy = self._policy('VN', [{'category': 'annual', 'quantity': 20, 'counting': 'working',
                                      'limit_period': 'year', 'max_request_days': 0}],
                              workflow_mode='email_form')
        self.assertEqual(policy.notice_from_days, 10)
        # A row that existed before the column: the ORM fills the default by SQL.
        self.env.cr.execute('UPDATE pb_leave_policy_edition SET notice_from_days = NULL WHERE id = %s', [policy.id])
        policy.invalidate_recordset()
        stamp = policy.write_date
        self.Policy._init_column('notice_from_days')
        policy.invalidate_recordset()
        self.assertEqual((policy.notice_from_days, policy.state, policy.write_date), (10, 'published', stamp))
        self.assertEqual(policy.copy({'effective_from': '2031-01-01'}).notice_from_days, 10)
        # Email and form: without them any request is refused, in plain words;
        # with them on the request, long annual leave has its notice too.
        for end in (date(2030, 1, 9), date(2030, 1, 18)):          # 3 and 10 days
            with self.subTest(paper=end):
                with self.assertRaisesRegex(UserError, r"^This leave policy asks for the manager's email and the signed leave form\. "
                                                       r"HR adds them to the request, then it can be recorded\.$"):
                    self._leave(self._person(policy), 'annual', date(2030, 1, 7), end)._pb_validate_policy()
                self._leave(self._person(policy), 'annual', date(2030, 1, 7), end,
                            pb_policy_evidence_ref='DEMO email and form')._pb_validate_policy()
        # LEAVEUNIFY (owner, 13 Dec 2026): asked online, the request is the
        # notice. Long annual leave needs nothing more, whatever the threshold.
        for threshold, end in ((10, date(2030, 1, 18)), (5, date(2030, 1, 11)), (0, date(2030, 2, 15))):
            with self.subTest(online=threshold):
                online = self._policy('VN', [{'category': 'annual', 'quantity': 20, 'counting': 'working',
                                              'limit_period': 'year', 'max_request_days': 0}],
                                      notice_from_days=threshold)
                self.assertEqual(online.workflow_mode, 'portal')
                self._leave(self._person(online), 'annual', date(2030, 1, 7), end)._pb_validate_policy()
        self.assertEqual(online.copy({'effective_from': '2031-01-01'}).notice_from_days, 0)
        draft = policy.copy({'effective_from': '2032-01-01'})
        for bad in (-1, float('inf'), float('nan')):
            with self.subTest(bad=bad), self.assertRaises(ValidationError), self.env.cr.savepoint():
                draft.write({'notice_from_days': bad})
        with self.assertRaises(UserError):
            policy.write({'notice_from_days': 7})

    # ------------------------------------------------------------------ T3
    def test_t3_maternity_parity_with_live_values(self):
        lines = {'IN': (182, 'calendar'), 'SG': (112, 'calendar'), 'VN': (6, 'months'), 'ID': (3, 'months')}
        rules = {}
        for code, (quantity, counting) in lines.items():
            policy = self.Policy.create({
                'name': 'DEMO parity %s' % code, 'code': 'DEMO-PARITY-%s' % code, 'company_id': self.company.id,
                'country_id': self.env.ref('base.%s' % code.lower()).id, 'effective_from': '2026-01-01',
                'source_reference': 'DEMO'})
            rules[code] = self.Rule.create({'name': 'DEMO maternity', 'edition_id': policy.id, 'category': 'maternity',
                                            'quantity': quantity, 'counting': counting, 'limit_period': 'event'})
        starts = [date(y, m, d) for y, m, d in (
            (2027, 1, 1), (2027, 1, 15), (2027, 1, 28), (2027, 1, 29), (2027, 1, 30), (2027, 1, 31),
            (2027, 2, 28), (2027, 3, 31), (2027, 4, 30), (2027, 5, 31), (2027, 6, 30), (2027, 7, 31),
            (2027, 8, 29), (2027, 8, 30), (2027, 8, 31), (2027, 9, 30), (2027, 10, 31), (2027, 11, 30),
            (2027, 12, 31), (2028, 1, 31), (2028, 2, 28), (2028, 2, 29), (2028, 3, 31), (2028, 8, 31),
            (2028, 11, 30), (2028, 12, 31), (2030, 6, 15), (2031, 12, 1))]
        variants = {'IN': [(0, 1), (1, 1), (2, 1), (5, 1)], 'SG': [(0, 1)], 'VN': [(0, 1), (0, 2), (0, 3)], 'ID': [(0, 1)]}
        compared = 0
        for code, rule in rules.items():
            for start in starts:
                for surviving, children in variants[code]:
                    old = old_maternity_cap(code, rule.quantity, start, surviving, children)
                    new, hr_decides = rule._pb_maternity_cap(start, surviving, children)
                    self.assertFalse(hr_decides)
                    self.assertEqual(new, old, (code, start, surviving, children))
                    compared += 1
        self.assertEqual(compared, len(starts) * 9)

    def test_t3b_maternity_outcomes_end_to_end(self):
        lines = {'IN': (182, 'calendar'), 'SG': (112, 'calendar'), 'VN': (6, 'months'), 'ID': (3, 'months')}
        for code, (quantity, counting) in lines.items():
            policy = self._policy(code, [{'category': 'maternity', 'quantity': quantity, 'counting': counting,
                                          'limit_period': 'event'}])
            for start, surviving, children in ((date(2030, 1, 31), 0, 1), (date(2030, 8, 31), 2, 2)):
                cap = old_maternity_cap(code, quantity, start, surviving, children)
                for days, over in ((cap, False), (cap + 1, True)):
                    with self.subTest(code=code, start=start, days=days):
                        leave = self._leave(self._person(policy), 'maternity', start, start + timedelta(days=days - 1),
                                            country=code, pb_policy_medical_ref='DEMO medical',
                                            pb_policy_expected_delivery=str(start + timedelta(days=7)),
                                            pb_policy_event_key='DEMO-%s-%s' % (code, days),
                                            pb_policy_surviving_children=surviving,
                                            pb_policy_children_in_birth=children)
                        if over:
                            message = 'Additional maternity / PL use needs HR interpretation'
                        elif code == 'ID':
                            message = 'Indonesia 1.5-month pre/post-birth split'
                        else:
                            message = None
                        if message:
                            with self.assertRaisesRegex(UserError, re.escape(message)):
                                leave._pb_validate_policy()
                        else:
                            leave._pb_validate_policy()

    # ------------------------------------------------------------------ T4
    def test_t4_maternity_follows_a_changed_amount(self):
        def rule_for(code, quantity, counting):
            policy = self.Policy.create({
                'name': 'DEMO changed %s %s' % (code, quantity), 'code': 'DEMO-CHG-%s-%s' % (code, quantity),
                'company_id': self.company.id, 'country_id': self.env.ref('base.%s' % code.lower()).id,
                'effective_from': '2026-01-01', 'source_reference': 'DEMO'})
            return self.Rule.create({'name': 'DEMO maternity', 'edition_id': policy.id, 'category': 'maternity',
                                     'quantity': quantity, 'counting': counting, 'limit_period': 'event'})
        start = date(2030, 1, 31)
        self.assertEqual(rule_for('IN', 200, 'calendar')._pb_maternity_cap(start, 0, 1), (200, False))
        self.assertEqual(rule_for('IN', 201, 'calendar')._pb_maternity_cap(start, 2, 1), (84, False))
        four = rule_for('VN', 4, 'months')
        self.assertEqual(four._pb_maternity_cap(start, 0, 1),
                         ((start + relativedelta(months=4) - start).days, False))
        self.assertEqual(four._pb_maternity_cap(start, 0, 2),
                         ((start + relativedelta(months=5) - start).days, False))
        self.assertEqual(rule_for('SG', 0, 'calendar')._pb_maternity_cap(start, 0, 1), (None, False))
        self.assertEqual(rule_for('IN', 0, 'calendar')._pb_maternity_cap(start, 2, 1), (84, False))
        self.assertEqual(rule_for('ID', 1.5, 'months')._pb_maternity_cap(start, 0, 1), (None, True))
        # End to end: IN 200 days allowed, 201 refused; SG 0 = no cap; 1.5 months = HR decides.
        india = self._policy('IN', [{'category': 'maternity', 'quantity': 200, 'counting': 'calendar', 'limit_period': 'event'}])
        facts = dict(country='IN', pb_policy_medical_ref='DEMO medical', pb_policy_surviving_children=0,
                     pb_policy_expected_delivery=str(start + timedelta(days=7)))
        self._leave(self._person(india), 'maternity', start, start + timedelta(days=199), **facts)._pb_validate_policy()
        with self.assertRaisesRegex(UserError, 'Additional maternity'):
            self._leave(self._person(india), 'maternity', start, start + timedelta(days=200), **facts)._pb_validate_policy()
        singapore = self._policy('SG', [{'category': 'maternity', 'quantity': 0, 'counting': 'calendar', 'limit_period': 'event'}])
        self._leave(self._person(singapore), 'maternity', start, start + timedelta(days=299), country='SG',
                    pb_policy_medical_ref='DEMO medical',
                    pb_policy_expected_delivery=str(start + timedelta(days=7)))._pb_validate_policy()
        vietnam = self._policy('VN', [{'category': 'maternity', 'quantity': 1.5, 'counting': 'months', 'limit_period': 'event'}])
        with self.assertRaisesRegex(UserError, r'^This maternity length is a part month\. HR must decide'):
            self._leave(self._person(vietnam), 'maternity', start, start + timedelta(days=10), country='VN',
                        pb_policy_medical_ref='DEMO medical',
                        pb_policy_expected_delivery=str(start + timedelta(days=7)))._pb_validate_policy()

    # ------------------------------------------------------------------ T5
    def test_t5_lines_counted_in_months(self):
        policy = self._policy('VN', [{'category': 'unpaid', 'quantity': 2, 'counting': 'months', 'limit_period': 'year',
                                      'pay_treatment': 'unpaid', 'pay_funding': 'none'}])
        person = self._person(policy)
        self._leave(person, 'unpaid', date(2030, 1, 1), date(2030, 2, 28))._pb_validate_policy()   # 59 days
        with self.assertRaisesRegex(UserError, 'exceeds the policy entitlement'):
            self._leave(self._person(policy), 'unpaid', date(2030, 1, 1), date(2030, 3, 1))._pb_validate_policy()
        # Related requests add up in calendar days: 30 approved + 30 asked = 60 of 59.
        other = self._person(policy)
        first = self._leave(other, 'unpaid', date(2030, 1, 1), date(2030, 1, 30))
        first._pb_validate_policy()
        self.env.cr.execute("UPDATE hr_leave SET state = 'validate' WHERE id = %s", [first.id])
        first.invalidate_recordset()
        with self.assertRaisesRegex(UserError, 'exceeds the policy entitlement'), self.env.cr.savepoint():
            self._leave(other, 'unpaid', date(2030, 2, 1), date(2030, 3, 2))._pb_validate_policy()
        self._leave(other, 'unpaid', date(2030, 2, 1), date(2030, 3, 1))._pb_validate_policy()  # 30 + 29 = 59
        part = self._policy('VN', [{'category': 'unpaid', 'quantity': 1.5, 'counting': 'months', 'limit_period': 'event',
                                    'pay_treatment': 'unpaid', 'pay_funding': 'none'}])
        with self.assertRaisesRegex(UserError, r'^This leave is limited in part months\.'):
            self._leave(self._person(part), 'unpaid', date(2030, 1, 7), date(2030, 1, 8))._pb_validate_policy()
        capped = self._policy('VN', [{'category': 'unpaid', 'counting': 'months', 'limit_period': 'event',
                                      'max_request_days': 1, 'pay_treatment': 'unpaid', 'pay_funding': 'none'}])
        self._leave(self._person(capped), 'unpaid', date(2030, 1, 31), date(2030, 2, 27))._pb_validate_policy()  # 28 days
        with self.assertRaisesRegex(UserError, r'at most 1 months;'):
            self._leave(self._person(capped), 'unpaid', date(2030, 1, 31), date(2030, 2, 28))._pb_validate_policy()

    # ------------------------------------------------------------------ T7
    def test_t7_new_words_in_both_languages(self):
        source = (ROOT / 'models/rize_policy.py').read_text()
        messages = [
            'Only an HR manager or a leave administrator can change leave policies.',
            'This leave is limited in part months. HR must decide the days and record an authorised exception.',
            'One request of this kind of leave may be at most %(n)s %(unit)s; record an authorised exception.',
            'working days', 'calendar days', 'months',
            'Advance manager notice is required for annual leave of %s days or more.',
            'This maternity length is a part month. HR must decide the days and record an authorised exception.',
            'Notice days must be zero or more.',
            'Notice needed from (days)',
            'An annual leave request of this many days or more needs the advance notice on record. 0 = never.',
        ]
        for msg in messages:
            self.assertIn(msg, source)
            self.assertNotRegex(msg, BANNED)
        for name in ('vi_VN.po', 'id_ID.po'):
            catalog = polib.pofile(str(ROOT / 'i18n' / name))
            for msg in messages:
                entry = catalog.find(msg)
                self.assertIsNotNone(entry, (name, msg))
                self.assertTrue(entry.msgstr, (name, msg))
                self.assertNotRegex(entry.msgstr, r'(?i)odoo')
                for placeholder in re.findall(r'%\(\w+\)s|%s', msg):
                    self.assertIn(placeholder, entry.msgstr, (name, msg))
        self.assertNotIn('ten working days', source)
        self.assertNotIn('for ten days of annual leave', source)
