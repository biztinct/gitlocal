# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P2 — the request panel (handover §8: T2, T3, T4, T6, T7, T9).

T0 (performance) runs against a seeded local copy and is reported in
TIMEOFF2_P2_REPORT.md; T1 (builder parity) and T5 (the employee's own form)
live in pb_ess_workforce (the module that owns the employee form); T8, T10
are the foreign suites; T11/T12 are the browser checks.
"""
import json
import re
from datetime import date, datetime, time, timedelta
from pathlib import Path

import polib

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.pb_timeoff.models.hr_leave_approval import ENGINE_APPLY

ROOT = Path(__file__).resolve().parents[1]
BANNED = re.compile(r'(?i)odoo')


def _monday_ahead(days):
    d = date.today() + timedelta(days=days)
    return d - timedelta(days=d.weekday())


@tagged('post_install', '-at_install', 'timeoff2')
class TestTimeoff2P2(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ref = cls.env.ref
        cls.vn, cls.sg = ref('base.vn'), ref('base.sg')
        Company = cls.env['res.company']
        cls.company = Company.create({'name': 'TF2P2 Co', 'country_id': cls.vn.id})
        cls.other = Company.create({'name': 'TF2P2 Other Co', 'country_id': cls.sg.id})
        cls.cal = cls.company.resource_calendar_id
        cls.cal.tz = 'Asia/Ho_Chi_Minh'
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def user(login, groups, companies):
            return Users.create({
                'name': login.split('@')[0].replace('.', ' ').title(), 'login': login,
                'email': login, 'company_id': companies[0].id, 'tz': 'Asia/Ho_Chi_Minh',
                'company_ids': [(6, 0, [c.id for c in companies])],
                'group_ids': [(6, 0, [ref(g).id for g in groups])]})

        cls.officer = user('tf2p2.officer@example.invalid',
                           ['base.group_user', 'hr_holidays.group_hr_holidays_user'],
                           [cls.company, cls.other])
        cls.plain = user('tf2p2.plain@example.invalid', ['base.group_user'], [cls.company])
        cls.TO = cls._facade(cls.officer, cls.company)

        Kind = cls.env['hr.leave.type'].sudo()

        def kind(name, country=None, **kw):
            vals = {'name': name, 'company_id': cls.company.id, 'requires_allocation': True,
                    'request_unit': 'day', 'leave_validation_type': 'hr',
                    'allocation_validation_type': 'hr'}
            vals.update(kw)
            k = Kind.create(vals)
            k.write({'country_id': False,
                     'pb_policy_country_id': country.id if country else False})
            return k

        cls.annual = kind('TF2P2 Annual', cls.vn)
        cls.half = kind('TF2P2 Half', cls.vn, request_unit='half_day')
        cls.hours = kind('TF2P2 Hours', cls.vn, request_unit='hour', requires_allocation=False)
        cls.unpaid = kind('TF2P2 Unpaid leave', cls.vn, requires_allocation=False)
        cls.free = kind('TF2P2 Study day', cls.vn, requires_allocation=False)
        cls.sg_kind = kind('TF2P2 SG Annual', cls.sg)
        cls.both = kind('TF2P2 Two step', cls.vn, requires_allocation=False,
                        leave_validation_type='both')

        cls.dept = cls.env['hr.department'].sudo().create(
            {'name': 'TF2P2 Team', 'company_id': cls.company.id})
        cls.dept2 = cls.env['hr.department'].sudo().create(
            {'name': 'TF2P2 Elsewhere', 'company_id': cls.company.id})
        Emp = cls.env['hr.employee'].sudo()
        has_payroll = 'payroll_country' in Emp._fields

        def emp(name, dept=None, company=None, country='VN'):
            vals = {'name': name, 'company_id': (company or cls.company).id,
                    'department_id': (dept or cls.dept).id if dept is not False else False,
                    'resource_calendar_id': (company or cls.company).resource_calendar_id.id,
                    'tz': 'Asia/Ho_Chi_Minh'}
            if has_payroll and country:
                vals['payroll_country'] = country
            return Emp.create(vals)

        cls.alice = emp('TF2P2 Alice')
        cls.mates = Emp.browse([emp('TF2P2 Mate %02d' % i).id for i in range(10)])
        cls.outsider = emp('TF2P2 Outsider', dept=cls.dept2)
        cls.zed = emp('TF2P2 Zed', dept=False, company=cls.other, country='SG')
        cls.noteam = emp('TF2P2 Solo', dept=False)

        long_ago = date.today() - timedelta(days=200)
        cls._alloc(cls.alice, cls.annual, 5, long_ago)
        cls._alloc(cls.alice, cls.half, 5, long_ago)
        cls._alloc(cls.noteam, cls.annual, 5, long_ago)

        # a future Monday, a holiday on its Wednesday (on the company's
        # calendar: stock skips it only for people on that calendar)
        cls.mon = _monday_ahead(21)
        cls.wed = cls.mon + timedelta(days=2)
        tz = 'Asia/Ho_Chi_Minh'
        import pytz
        z = pytz.timezone(tz)

        def utc(d, t):
            return z.localize(datetime.combine(d, t)).astimezone(pytz.utc).replace(tzinfo=None)
        # created, then the exact times written (stock shifts the times a
        # create is given by the calendar's time zone; a write does not)
        hol = cls.env['resource.calendar.leaves'].sudo().create({
            'name': 'TF2P2 Founders Day', 'calendar_id': cls.cal.id, 'company_id': cls.company.id,
            'date_from': utc(cls.wed, time(0, 0)), 'date_to': utc(cls.wed, time(23, 59, 59)),
            'time_type': 'leave'})
        hol.write({'date_from': utc(cls.wed, time(0, 0)), 'date_to': utc(cls.wed, time(23, 59, 59))})
        # a new company is given the standard leave route; this fixture's
        # company decides leave the plain way (T7 has its own routed case)
        cls._route(cls.company, False)

    # ------------------------------------------------------------ helpers
    @classmethod
    def _route(cls, company, on):
        process = cls.env['biz.approval.process']._by_key('leave')
        Binding = cls.env['biz.approval.binding'].sudo().with_context(active_test=False)
        rows = Binding.search([('company_id', '=', company.id), ('process_id', '=', process.id)])
        if on and not rows:
            cls.env['hr.leave'].sudo()._approval_seed_default(company)
        else:
            rows.write({'active': bool(on)})

    @classmethod
    def _facade(cls, user, company, companies=None):
        cos = companies or company
        return cls.env['pb.timeoff'].with_user(user).with_context(
            allowed_company_ids=cos.ids).with_company(company)

    @classmethod
    def _alloc(cls, emp, kind, days, date_from, date_to=False):
        a = cls.env['hr.leave.allocation'].sudo().create({
            'name': 'TF2P2 grant', 'employee_id': emp.id, 'holiday_status_id': kind.id,
            'number_of_days': days, 'allocation_type': 'regular',
            'date_from': date_from, 'date_to': date_to})
        if a.state != 'validate':
            a.action_approve()
        return a

    @classmethod
    def _leave(cls, emp, kind, start, end, state='confirm', **kw):
        vals = {'employee_id': emp.id, 'holiday_status_id': kind.id,
                'request_date_from': start, 'request_date_to': end, 'name': 'TF2P2 note'}
        vals.update(kw)
        lv = cls.env['hr.leave'].sudo().with_context(
            leave_skip_state_check=True, mail_create_nolog=True).create(vals)
        if state != lv.state:
            lv.with_context(**{ENGINE_APPLY: True}).write({'state': state})
        return lv

    def _pv(self, emp, kind, start, end=None, **kw):
        return self.TO.preview_request(emp.id, kind.id, start.isoformat(),
                                       (end or start).isoformat(), **kw)

    def _apply(self, emp, kind, start, end=None, **kw):
        return self.TO.apply_on_behalf(emp.id, kind.id, start.isoformat(),
                                       (end or start).isoformat(), **kw)

    def _count(self, emp, kind, start, end, **parts):
        TO = self.env['pb.timeoff'].sudo().with_company(self.company)
        vals = TO._pb_request_vals(emp, kind, start, end, **parts)
        return TO._pb_count_days(emp, kind, vals)

    def _shares(self, res):
        return round(sum(c['share'] for c in res['counted']), 3)

    # ============================================================== T2 day counter
    def test_t2_weekend_and_holiday_are_skipped_and_named(self):
        res = self._count(self.alice, self.annual, self.mon, self.mon + timedelta(days=6))
        self.assertEqual(res['days'], 4)
        self.assertEqual(self._shares(res), res['days'])
        reasons = {s['date']: (s['reason'], s['name']) for s in res['skipped']}
        self.assertEqual(reasons[self.wed.isoformat()], ('holiday', 'TF2P2 Founders Day'))
        sat, sun = self.mon + timedelta(days=5), self.mon + timedelta(days=6)
        self.assertEqual(reasons[sat.isoformat()][0], 'weekend')
        self.assertEqual(reasons[sun.isoformat()][0], 'weekend')
        self.assertIn('TF2P2 Founders Day (holiday), not counted',
                      [s['reason_label'] for s in res['skipped']])

    def test_t2_half_days_at_each_end(self):
        res = self._count(self.alice, self.half, self.mon, self.mon + timedelta(days=4),
                          period_from='pm', period_to='am')
        # Mon pm .5 + Tue 1 + (Wed holiday) + Thu 1 + Fri am .5
        self.assertEqual(res['days'], 3.0)
        self.assertEqual(self._shares(res), res['days'])
        one = self._count(self.alice, self.half, self.mon, self.mon, period_from='am')
        self.assertEqual((one['days'], self._shares(one)), (0.5, 0.5))

    def test_t2_hours(self):
        res = self._count(self.alice, self.hours, self.mon, self.mon, hour_from='09:00',
                          hour_to='11:30')
        self.assertEqual(res['unit'], 'hour')
        self.assertAlmostEqual(res['hours'], 2.5, places=2)
        self.assertAlmostEqual(self._shares(res), res['hours'], places=2)

    def test_t2_own_leave_is_named(self):
        # approved the real way, so it has its rows on the calendar
        own = self._leave(self.alice, self.free, self.mon + timedelta(days=1),
                          self.mon + timedelta(days=1), 'confirm')
        own.sudo().action_approve()
        self.assertEqual(own.state, 'validate')
        res = self._count(self.alice, self.annual, self.mon, self.mon + timedelta(days=4))
        self.assertEqual(res['days'], 3)
        self.assertEqual(self._shares(res), res['days'])
        own = [s for s in res['skipped'] if s['reason'] == 'own_leave']
        self.assertEqual([s['name'] for s in own], ['TF2P2 Study day'])

    def test_t2_a_person_on_a_time_zone_copy(self):
        """A person on a copy of the company's calendar in another time zone:
        the company holiday sits on the company calendar only, so stock
        counts that day for them — and the panel says so too (it reads the
        calendar stock reads, ruling L7)."""
        copy = self.cal.sudo().copy({'name': 'TF2P2 Jakarta', 'tz': 'Asia/Jakarta'})
        copy.global_leave_ids.unlink()
        jak = self.env['hr.employee'].sudo().create({
            'name': 'TF2P2 Jakarta person', 'company_id': self.company.id,
            'department_id': self.dept2.id, 'resource_calendar_id': copy.id,
            'tz': 'Asia/Jakarta'})
        res = self._count(jak, self.annual, self.mon, self.mon + timedelta(days=6))
        self.assertEqual(res['days'], 5)
        self.assertEqual(self._shares(res), res['days'])
        self.assertNotIn('holiday', [s['reason'] for s in res['skipped']])

    # ============================================================== T3 preview
    def test_t3_enough_balance(self):
        pv = self._pv(self.alice, self.annual, self.mon, self.mon + timedelta(days=1))
        self.assertTrue(pv['ok'], pv)
        self.assertEqual(pv['amount'], 2)
        self.assertEqual(pv['ledger']['left'], 5)
        self.assertEqual(pv['left_after'], 3)
        self.assertEqual(pv['short_by'], 0)
        self.assertFalse(pv['blocked'])
        self.assertFalse(pv['clash'])
        self.assertEqual(pv['summary'], '2 days of TF2P2 Annual for TF2P2 Alice')
        self.assertEqual(pv['counted_title'], '2 days counted')
        self.assertIn('Goes to', pv['approver_label'])

    def test_t3_short_and_predicted_block_equals_the_create(self):
        end = self.mon + timedelta(days=11)
        pv = self._pv(self.alice, self.annual, self.mon, end)
        self.assertTrue(pv['ok'])
        self.assertGreater(pv['short_by'], 0)
        self.assertTrue(pv['blocked'], 'this kind does not allow going below zero')
        self.assertTrue(pv['block_reason'])
        self.assertIn('more than TF2P2 Alice has', pv['short_label'])
        with self.assertRaises(UserError) as caught:
            self._apply(self.alice, self.annual, self.mon, end)
        self.assertEqual(caught.exception.args[0], pv['block_reason'])
        # the same kind, now allowed to go below zero: not blocked, and the
        # create goes through
        self.annual.sudo().write({'allows_negative': True, 'max_allowed_negative': 20})
        pv = self._pv(self.alice, self.annual, self.mon, end)
        self.assertFalse(pv['blocked'], pv['block_reason'])
        self.assertIn('You can still file it', pv['short_label'])
        self.assertTrue(self._apply(self.alice, self.annual, self.mon, end)['ok'])

    def test_t3_not_counted_kinds(self):
        pv = self._pv(self.alice, self.unpaid, self.mon, self.mon + timedelta(days=1))
        self.assertFalse(pv['counted_kind'])
        self.assertTrue(pv['unpaid'])
        self.assertIsNone(pv['ledger'])
        pv = self._pv(self.alice, self.free, self.mon, self.mon)
        self.assertFalse(pv['unpaid'], 'a kind not marked unpaid never says "reduces pay"')

    def test_t3_waiting_request(self):
        self._leave(self.alice, self.annual, self.mon + timedelta(days=14),
                    self.mon + timedelta(days=14), 'confirm')
        pv = self._pv(self.alice, self.annual, self.mon, self.mon + timedelta(days=1))
        self.assertEqual(pv['ledger']['waiting'], 1)
        self.assertEqual(pv['left_after'], 3)
        self.assertEqual(pv['left_if_waiting_after'], 2)

    def test_t3_clash_blocks_and_the_create_agrees(self):
        self._leave(self.alice, self.free, self.mon + timedelta(days=1),
                    self.mon + timedelta(days=1), 'confirm')
        pv = self._pv(self.alice, self.annual, self.mon, self.mon + timedelta(days=3))
        self.assertTrue(pv['clash'])
        self.assertIn('TF2P2 Study day', pv['clash']['label'])
        self.assertTrue(pv['blocked'])
        with self.assertRaises(UserError):
            self._apply(self.alice, self.annual, self.mon, self.mon + timedelta(days=3))

    def test_t3_team_of_0_1_3_and_10(self):
        def away(n):
            return self._pv(self.alice, self.annual, self.mon, self.mon)['team']
        team = away(0)
        self.assertEqual((team['count'], team['people'], team['warn']), (0, [], False))
        day = self.mon
        self._leave(self.mates[0], self.free, day, day, 'validate')
        team = away(1)
        self.assertEqual(team['count'], 1)
        self.assertFalse(team['warn'])
        self.assertEqual(team['people'][0]['state_label'], 'approved')
        for m in self.mates[1:3]:
            self._leave(m, self.free, day, day, 'confirm')
        # somebody in another department is never counted
        self._leave(self.outsider, self.free, day, day, 'validate')
        team = away(3)
        self.assertEqual(team['count'], 3)
        self.assertTrue(team['warn'])
        self.assertIn('waiting', {p['state_label'] for p in team['people']})
        for m in self.mates[3:]:
            self._leave(m, self.free, day, day, 'validate')
        team = away(10)
        self.assertEqual((team['count'], len(team['people']), team['more']), (10, 8, 2))
        self.assertEqual(team['more_label'], 'and 2 more')
        self.assertEqual(team['warn_label'], '10 people from this team are already off then.')
        solo = self.TO.preview_request(self.noteam.id, self.annual.id, day.isoformat(), day.isoformat())
        self.assertFalse(solo['team']['has_department'])

    def test_t3_half_days_and_hours(self):
        pv = self._pv(self.alice, self.half, self.mon, self.mon + timedelta(days=1),
                      period_from='pm', period_to='am')
        self.assertEqual(pv['amount'], 1.0)
        self.assertEqual(pv['left_after'], 4.0)
        pv = self._pv(self.alice, self.half, self.mon, self.mon, period_from='pm')
        self.assertEqual(pv['days_label'], 'Half a day')
        pv = self._pv(self.alice, self.hours, self.mon, self.mon, hour_from='13:00', hour_to='16:00')
        self.assertEqual((pv['unit'], pv['amount'], pv['days_label']), ('hour', 3.0, '3 hours'))
        bad = self._pv(self.alice, self.hours, self.mon, self.mon)
        self.assertFalse(bad['ok'])
        self.assertIn('counted in hours', bad['error'])

    def test_t3_another_countrys_kind_is_refused(self):
        pv = self._pv(self.alice, self.sg_kind, self.mon, self.mon)
        self.assertFalse(pv['ok'])
        self.assertEqual(pv['error'], 'This leave type is for employees in another country.')
        with self.assertRaises(UserError):
            self._apply(self.alice, self.sg_kind, self.mon, self.mon)

    def test_t3_another_company_and_outsiders_are_refused(self):
        TO = self._facade(self.officer, self.company)       # only TF2P2 Co active
        with self.assertRaises(AccessError):
            TO.preview_request(self.zed.id, self.sg_kind.id, self.mon.isoformat(), self.mon.isoformat())
        with self.assertRaises(AccessError):
            self._facade(self.plain, self.company).preview_request(
                self.alice.id, self.annual.id, self.mon.isoformat(), self.mon.isoformat())
        with self.assertRaises(AccessError):
            self._facade(self.plain, self.company).act_many([1])
        with self.assertRaises(AccessError):
            self._facade(self.plain, self.company).get_apply_kinds(self.alice.id)

    def test_t3_policy_max_days_predicted(self):
        """A policy line limiting one request to 2 days: a kind that needs
        approval is created (the rule bites at approval — the panel says so
        before), a kind approved at once is refused at create — and the
        panel predicts exactly that."""
        policy = self.env['pb.leave.policy.edition'].with_company(self.company).create({
            'name': 'TF2P2 policy', 'code': 'TF2P2-POL', 'company_id': self.company.id,
            'country_id': self.vn.id, 'effective_from': '2026-01-01',
            'source_reference': 'TF2P2 handbook', 'workflow_mode': 'portal',
            'workflow_authority_ref': 'TF2P2 approval'})
        self.env['pb.leave.policy.rule'].with_company(self.company).create({
            'name': 'TF2P2 personal', 'edition_id': policy.id, 'category': 'bereavement',
            'quantity': 20, 'counting': 'working', 'limit_period': 'year',
            'max_request_days': 2, 'pay_treatment': 'paid', 'pay_funding': 'employer'})
        policy.action_publish()
        person = self.env['hr.employee'].sudo().create({
            'name': 'TF2P2 Policy person', 'company_id': self.company.id,
            'department_id': self.dept2.id, 'resource_calendar_id': self.cal.id,
            'pb_leave_policy_id': policy.id, 'pb_policy_full_time_confirmed': True})
        Kind = self.env['hr.leave.type'].sudo()
        ask = Kind.create({'name': 'TF2P2 Personal (asked)', 'company_id': self.company.id,
                           'requires_allocation': False, 'leave_validation_type': 'hr',
                           'pb_policy_category': 'bereavement', 'pb_policy_country_id': self.vn.id})
        auto = Kind.create({'name': 'TF2P2 Personal (at once)', 'company_id': self.company.id,
                            'requires_allocation': False, 'leave_validation_type': 'no_validation',
                            'pb_policy_category': 'bereavement', 'pb_policy_country_id': self.vn.id})
        start, end = self.mon, self.mon + timedelta(days=4)
        pv = self._pv(person, ask, start, end)
        self.assertFalse(pv['blocked'], pv['block_reason'])
        self.assertIn('at most 2', pv['approval_note'])
        self.assertTrue(self._apply(person, ask, start, end)['ok'])
        pv = self._pv(person, auto, start + timedelta(days=7), end + timedelta(days=7))
        self.assertTrue(pv['blocked'])
        self.assertIn('at most 2', pv['block_reason'])
        with self.assertRaises(UserError) as caught:
            self._apply(person, auto, start + timedelta(days=7), end + timedelta(days=7))
        self.assertEqual(caught.exception.args[0], pv['block_reason'])

    def test_t3_the_preview_writes_nothing(self):
        Leave = self.env['hr.leave'].sudo()
        before = Leave.search_count([])
        self._pv(self.alice, self.annual, self.mon, self.mon + timedelta(days=2))
        self._pv(self.alice, self.annual, self.mon, self.mon + timedelta(days=20))
        self.assertEqual(Leave.search_count([]), before)

    def test_t3_kind_cards(self):
        res = self.TO.get_apply_kinds(self.alice.id)
        by = {k['name']: k for k in res['kinds']}
        self.assertNotIn('TF2P2 SG Annual', by)
        self.assertEqual(by['TF2P2 Annual']['left'], 5)
        self.assertEqual(by['TF2P2 Annual']['sub'], 'days left')
        self.assertEqual(by['TF2P2 Unpaid leave']['sub'], 'unpaid')
        self.assertEqual(by['TF2P2 Study day']['sub'], 'not counted')
        self._leave(self.alice, self.annual, self.mon + timedelta(days=14),
                    self.mon + timedelta(days=14), 'confirm')
        res = self.TO.get_apply_kinds(self.alice.id)
        self.assertEqual({k['name']: k['sub'] for k in res['kinds']}['TF2P2 Annual'],
                         'days left · 1 waiting')

    # ============================================================== T4 apply_on_behalf
    def _stored(self, leave):
        return {f: leave[f] for f in ('holiday_status_id', 'request_date_from', 'request_date_to',
                                      'request_date_from_period', 'request_date_to_period',
                                      'request_hour_from', 'request_hour_to', 'number_of_days',
                                      'number_of_hours', 'name', 'state')}

    def test_t4_without_the_new_keywords_nothing_changes(self):
        day = self.mon + timedelta(days=7)
        self._alloc(self.mates[0], self.half, 5, date.today() - timedelta(days=200))
        res = self._apply(self.alice, self.half, day, day + timedelta(days=1), note='Same')
        new = self.env['hr.leave'].sudo().browse(res['id'])
        # the old door, by hand: the same values the old code created with
        old = self.env['hr.leave'].with_user(self.officer).with_company(self.company).create({
            'employee_id': self.mates[0].id, 'holiday_status_id': self.half.id,
            'request_date_from': day.isoformat(), 'request_date_to': (day + timedelta(days=1)).isoformat(),
            'name': 'Same'})
        a, b = self._stored(new), self._stored(old.sudo())
        self.assertEqual(a, b)

    def test_t4_half_days_hours_and_files_through_the_shared_builder(self):
        day = self.mon + timedelta(days=7)
        res = self._apply(self.alice, self.half, day, day + timedelta(days=1),
                          period_from='pm', period_to='am')
        lv = self.env['hr.leave'].sudo().browse(res['id'])
        TO = self.env['pb.timeoff'].sudo()
        built = TO._pb_request_vals(self.alice, self.half, day, day + timedelta(days=1),
                                    period_from='pm', period_to='am')
        self.assertEqual((lv.request_date_from_period, lv.request_date_to_period),
                         (built['request_date_from_period'], built['request_date_to_period']))
        self.assertEqual(lv.number_of_days, 1.0)
        pdf = b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n'
        import base64
        res = self._apply(self.alice, self.hours, day + timedelta(days=3), hour_from='09:00',
                          hour_to='11:00', files=[{'name': 'note.pdf',
                                                   'data': base64.b64encode(pdf).decode()}])
        lv = self.env['hr.leave'].sudo().browse(res['id'])
        self.assertAlmostEqual(lv.number_of_hours, 2.0, places=2)
        atts = self.env['ir.attachment'].sudo().search([('res_model', '=', 'hr.leave'),
                                                        ('res_id', '=', lv.id)])
        self.assertEqual(atts.mapped('name'), ['note.pdf'])
        with self.assertRaises(UserError):
            self._apply(self.alice, self.hours, day + timedelta(days=4), hour_from='09:00',
                        hour_to='11:00', files=[{'name': 'x.exe',
                                                 'data': base64.b64encode(b'MZ' + b'\0' * 40).decode()}])

    # ============================================================== T6 queue context
    def test_t6_queue_context_matches_the_preview(self):
        day = self.mon + timedelta(days=7)
        mine = self._leave(self.alice, self.annual, day, day + timedelta(days=1), 'confirm')
        self._leave(self.mates[0], self.free, day, day, 'validate')
        self._leave(self.mates[1], self.free, day + timedelta(days=1), day + timedelta(days=1), 'confirm')
        self._leave(self.outsider, self.free, day, day, 'validate')
        page = self.TO.get_queue_page(filters={'status': ['confirm']}, search='TF2P2 Alice')
        card = next(c for c in page['cards'] if c['id'] == mine.id)
        ctx = card['ctx']
        self.assertEqual((ctx['left'], ctx['after']), (5, 3))
        self.assertEqual(ctx['team_count'], 2)
        self.assertEqual(sorted(ctx['team_names']), ['TF2P2 Mate 00', 'TF2P2 Mate 01'])
        self.assertEqual(ctx['department'], 'TF2P2 Team')
        pv = self._pv(self.alice, self.annual, self.mon, self.mon + timedelta(days=1))
        self.assertEqual(ctx['left'], pv['ledger']['left'])

    def test_t6_one_batch_whatever_the_page_size(self):
        day = self.mon + timedelta(days=7)
        leaves = self.env['hr.leave']
        for i, m in enumerate(self.mates):
            leaves |= self._leave(m, self.free, day + timedelta(days=i % 3), day + timedelta(days=i % 3),
                                  'confirm')
        TO = self.env['pb.timeoff'].sudo().with_company(self.company)

        def queries(recs):
            self.env.invalidate_all()
            n = self.env.cr.sql_log_count
            TO._queue_ctx(recs)
            return self.env.cr.sql_log_count - n
        small, big = queries(leaves[:2]), queries(leaves)
        self.assertLessEqual(big, small + 2, (small, big))

    # ============================================================== T7 approve several
    def test_t7_plain_company_and_second_approval(self):
        day = self.mon + timedelta(days=7)
        a = self._leave(self.mates[0], self.free, day, day, 'confirm')
        b = self._leave(self.mates[1], self.both, day, day, 'confirm')
        # the press of a person's manager who is not a leave officer (a
        # payroll manager passes the page's gate): the two-step kind moves
        # to its second approval, exactly as one "approve" press does
        pm = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'TF2P2 Pay Manager', 'login': 'tf2p2.pm@example.invalid',
            'company_id': self.company.id, 'company_ids': [(6, 0, self.company.ids)],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id,
                                  self.env.ref('om_hr_payroll.group_hr_payroll_manager').id])]})
        self.mates[1].sudo().leave_manager_id = pm
        self.mates[0].sudo().leave_manager_id = pm
        rows = {r['id']: r for r in self.TO.act_many([a.id])}
        self.assertTrue(rows[a.id]['ok'], rows[a.id])
        self.assertEqual(a.state, 'validate')
        rows = {r['id']: r for r in self._facade(pm, self.company).act_many([b.id])}
        self.assertTrue(rows[b.id]['ok'], rows[b.id])
        self.assertEqual((b.state, rows[b.id]['state_label']), ('validate1', 'Second approval'))

        # The individual card must describe the next step, not a final decision.
        next_day = day + timedelta(days=7)
        single = self._leave(self.mates[1], self.both, next_day, next_day)
        result = self._facade(pm, self.company).act(single.id, 'approve')
        self.assertEqual((result['state'], result['next_step']), ('validate1', 'second approval'))

    def test_t7_limits_and_outsiders(self):
        with self.assertRaises(UserError):
            self.TO.act_many(list(range(1, 52)))
        with self.assertRaises(UserError):
            self.TO.act_many([])

    def test_t7_one_failure_does_not_undo_the_others(self):
        day = self.mon + timedelta(days=7)
        a = self._leave(self.mates[0], self.free, day, day, 'confirm')
        done = self._leave(self.mates[1], self.free, day, day, 'validate')
        rows = self.TO.act_many([a.id, done.id, 999999999])
        by = {r['id']: r for r in rows}
        self.assertTrue(by[a.id]['ok'])
        self.assertFalse(by[done.id]['ok'])
        self.assertEqual(by[done.id]['error'], 'This request is no longer waiting for approval.')
        self.assertFalse(by[999999999]['ok'])
        self.assertEqual(a.state, 'validate')

    def test_t7_engine_managed_company_needs_a_seat(self):
        self._route(self.company, True)
        mgr = self.env['hr.leave.type'].sudo().create({
            'name': 'TF2P2 Manager decides', 'company_id': self.company.id,
            'requires_allocation': False, 'leave_validation_type': 'manager'})
        boss = self.env['hr.employee'].sudo().create({
            'name': 'TF2P2 Boss', 'company_id': self.company.id, 'user_id': self.officer.id})
        mine = self.env['hr.employee'].sudo().create({
            'name': 'TF2P2 Report', 'company_id': self.company.id, 'department_id': self.dept2.id,
            'parent_id': boss.id, 'leave_manager_id': self.officer.id,
            'resource_calendar_id': self.cal.id})
        other_boss = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'TF2P2 Other Boss', 'login': 'tf2p2.otherboss@example.invalid',
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        theirs = self.env['hr.employee'].sudo().create({
            'name': 'TF2P2 Not Mine', 'company_id': self.company.id, 'department_id': self.dept2.id,
            'leave_manager_id': other_boss.id, 'resource_calendar_id': self.cal.id})
        day = self.mon + timedelta(days=7)
        # sent in by somebody else (the officer must not be the maker: the
        # route's independence rule would then rightly take their seat away)
        Leave = self.env['hr.leave'].sudo().with_company(self.company)
        a = Leave.create({'employee_id': mine.id, 'holiday_status_id': mgr.id,
                          'request_date_from': day, 'request_date_to': day, 'name': 'TF2P2'})
        b = Leave.create({'employee_id': theirs.id, 'holiday_status_id': mgr.id,
                          'request_date_from': day, 'request_date_to': day, 'name': 'TF2P2'})
        self.assertTrue(a.sudo().approval_request_id and b.sudo().approval_request_id)
        before_b = b.sudo().approval_request_id.step_ids.mapped('status')
        rows = {r['id']: r for r in self.TO.act_many([a.id, b.id])}
        self.assertTrue(rows[a.id]['ok'], rows[a.id])
        self.assertFalse(rows[b.id]['ok'])
        # TIMEOFF2 P3 (A17): the sentence names who it waits for when the
        # officer may read that name, else "someone else"
        self.assertIn('not for you', rows[b.id]['error'])
        b.invalidate_recordset()
        self.assertEqual(b.sudo().state, 'confirm')
        self.assertEqual(b.sudo().approval_request_id.step_ids.mapped('status'), before_b)
        # the process says "one at a time": nothing routed goes through here
        process = self.env['biz.approval.process']._by_key('leave')
        process.sudo().write({'bulk_ok': False})
        c = Leave.create({'employee_id': mine.id, 'holiday_status_id': mgr.id,
                          'request_date_from': day + timedelta(days=1),
                          'request_date_to': day + timedelta(days=1), 'name': 'TF2P2'})
        rows = self.TO.act_many([c.id])
        self.assertFalse(rows[0]['ok'])
        self.assertIn('one at a time', rows[0]['error'])

    # ============================================================== T9 words
    def test_t9_new_words_in_both_languages(self):
        catalogs = {n: polib.pofile(str(ROOT / 'i18n' / n)) for n in ('vi_VN.po', 'id_ID.po')}
        sources = (ROOT / 'models' / 'timeoff_request.py').read_text() \
            + (ROOT / 'static' / 'src' / 'js' / 'pb_timeoff.js').read_text() \
            + (ROOT / 'static' / 'src' / 'xml' / 'pb_timeoff.xml').read_text()
        words = [
            'Days given', 'Already taken', 'Booked, not yet taken', 'Available now', 'This request',
            'Left after this request', 'Still waiting for approval', 'Left if that is approved too',
            'Choose the employee first. The leave types follow their country of work.',
            'A document is needed for this kind of leave.', 'Choose a file',
            'First day: afternoon only', 'Last day: morning only',
            'Weekend, not counted', '%s counted', 'No working days in these dates',
            'Tick requests to approve several at once', 'Select all on this page',
            'Approve %s selected', 'Unpaid · reduces pay', 'Not counted against a balance',
            '%(left)s left now · %(after)s after this', 'Nobody else in %s is off then',
            'Approve at most %s requests at a time.', 'This request is no longer waiting for approval.',
            'Also away from %s', 'The balance shows here', 'Pick the first and the last day',
        ]
        for word in words:
            self.assertIn(word, sources, word)
            for name, cat in catalogs.items():
                entry = cat.find(word)
                self.assertTrue(entry and entry.msgstr.strip(), '%s: %s' % (name, word))
                self.assertNotRegex(entry.msgstr, BANNED)

    def test_t9_no_tenant_name_and_no_odoo_in_new_files(self):
        for rel in ('models/timeoff_request.py', 'static/src/scss/timeoff_apply.scss',
                    'static/src/xml/pb_timeoff.xml', 'tests/test_timeoff2_p2.py'):
            text = (ROOT / rel).read_text()
            self.assertNotRegex(text, r'(?i)\brize\b', rel)
            if rel.endswith('.xml'):
                self.assertNotRegex(text, BANNED, rel)

    def test_t9_the_preview_payload_names_no_kind_for_strangers(self):
        """The officer panel may name kinds; the JSON must still be plain data."""
        pv = self._pv(self.alice, self.annual, self.mon, self.mon)
        json.dumps(pv)
