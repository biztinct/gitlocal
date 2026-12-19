# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""PORTAL3 P3 — the rules: limits, working days, time differences, the lock,
forged answers. Every check is the server's (`pb.remote.rules.evaluate`)."""

from datetime import date

import psycopg2

from odoo import api, SUPERUSER_ID
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.sql_db import db_connect
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger

from .common import RemoteFixtures


def codes(check):
    return [p['code'] for p in check['problems']]


@tagged('post_install', '-at_install')
class TestRemoteRules(RemoteFixtures, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._rw_setup('rules')

    def setUp(self):
        super().setUp()
        self._rw_today()

    # ------------------------------------------------------------ the place
    def test_r01_a_clean_request_is_allowed(self):
        check = self.evaluate(self.vals())
        self.assertTrue(check['ok'], check['problems'])
        self.assertEqual(check['working_days'], 5)
        self.assertEqual(check['split'], {'2027': 5})

    def test_r02_place_is_mandatory_and_home_city_needs_no_request(self):
        self.assertIn('place', codes(self.evaluate(self.vals(place_kind=''))))
        self.assertIn('city', codes(self.evaluate(self.vals(city=''))))
        check = self.evaluate(self.vals(city='  demo city '))
        self.assertFalse(check['ok'])
        self.assertIn('home_city', codes(check))
        self.assertFalse(check['offer_leave'], 'home days are normal, not a refusal')

    def test_r03_abroad_needs_contact_and_is_off_when_the_rules_say_so(self):
        za = self.env.ref('base.za')
        check = self.evaluate(self.abroad(za, contact_phone='', contact_address=''))
        self.assertIn('phone', codes(check))
        self.assertIn('address', codes(check))
        self.assertIn('country_home', codes(self.evaluate(self.abroad(self.vn))))
        self.policy.allow_abroad = False
        check = self.evaluate(self.abroad(za))
        self.assertIn('abroad_off', codes(check))
        self.assertTrue(check['offer_leave'])

    def test_r04_cost_and_purpose_are_asked(self):
        check = self.evaluate(self.vals(cost_ack=False, purpose=' '))
        self.assertIn('cost_ack', codes(check))
        self.assertIn('purpose', codes(check))

    # ------------------------------------------------------------ the dates
    def test_r05_past_start_zero_days_and_order(self):
        self.assertIn('past', codes(self.evaluate(self.vals('2027-01-01', '2027-01-05'))))
        # today itself is fine (Monday 4 January)
        self.assertTrue(self.evaluate(self.vals('2027-01-04', '2027-01-04'))['ok'])
        self.assertIn('no_working_days', codes(self.evaluate(self.vals('2027-03-06', '2027-03-07'))))
        self.assertIn('dates_order', codes(self.evaluate(self.vals('2027-03-05', '2027-03-01'))))

    def test_r06_ten_days_yes_eleven_no(self):
        ten = self.evaluate(self.vals('2027-03-01', '2027-03-12'))
        self.assertTrue(ten['ok'], ten['problems'])
        self.assertEqual(ten['working_days'], 10)
        eleven = self.evaluate(self.vals('2027-03-01', '2027-03-15'))
        self.assertEqual(eleven['working_days'], 11)
        self.assertIn('per_request', codes(eleven))
        self.assertTrue(eleven['offer_leave'])
        self.assertIn('at most 10', eleven['reason'])

    def test_r07_a_holiday_inside_is_not_counted(self):
        self.holiday(date(2027, 3, 3))
        check = self.evaluate(self.vals('2027-03-01', '2027-03-05'))
        self.assertEqual(check['working_days'], 4, check.get('days'))
        self.assertNotIn(date(2027, 3, 3), check['days'])

    def test_r08_twenty_days_yes_twenty_one_no(self):
        self.policy.requests_per_year = 5
        self.send(self.vals('2027-03-01', '2027-03-12'))
        self.send(self.vals('2027-04-05', '2027-04-16'))
        check = self.evaluate(self.vals('2027-05-03', '2027-05-03'))
        self.assertIn('per_year', codes(check))
        self.assertTrue(check['offer_leave'])
        self.assertEqual(check['left'][0]['left_after'], -1)

    def test_r09_the_third_request_is_refused(self):
        self.send(self.vals('2027-03-01', '2027-03-02'))
        self.send(self.vals('2027-04-05', '2027-04-06'))
        check = self.evaluate(self.vals('2027-05-03', '2027-05-03'))
        self.assertIn('requests', codes(check))
        with self.assertRaises(UserError):
            self.send(self.vals('2027-05-03', '2027-05-03'))

    def test_r10_overlap_is_refused(self):
        self.send(self.vals('2027-03-01', '2027-03-05'))
        self.assertIn('overlap', codes(self.evaluate(self.vals('2027-03-05', '2027-03-08'))))

    def test_r11_refused_withdrawn_cancelled_give_days_back(self):
        self.policy.requests_per_year = 5
        Rules = self.env['pb.remote.rules']
        a = self.send(self.vals('2027-03-01', '2027-03-05'))
        b = self.send(self.vals('2027-04-05', '2027-04-09'))
        self.assertEqual(Rules.held(self.emp, 2027), (10, 2))
        # refused by the manager
        self.decide(a, self.mgr_user, 'reject')
        self.assertEqual(a.state, 'refused')
        self.assertEqual(Rules.held(self.emp, 2027), (5, 1))
        # withdrawn by the person
        self.env['pb.me.remote'].with_user(self.emp_user).withdraw(self.emp, b)
        self.assertEqual((b.state, b.cancel_kind), ('cancelled', 'withdrawn'))
        self.assertEqual(Rules.held(self.emp, 2027), (0, 0))
        # approved, then cancelled before it starts
        c = self.send(self.vals('2027-05-03', '2027-05-07'))
        self.decide(c, self.mgr_user)
        self.decide(c, self.head_user)
        self.assertEqual(c.state, 'approved')
        self.assertEqual(Rules.held(self.emp, 2027), (5, 1))
        self.env['pb.me.remote'].with_user(self.emp_user).cancel(self.emp, c)
        self.assertEqual((c.state, c.cancel_kind), ('cancelled', 'cancelled'))
        self.assertEqual(Rules.held(self.emp, 2027), (0, 0))

    def test_r12_a_started_request_cannot_be_cancelled(self):
        rec = self.send(self.vals('2027-01-04', '2027-01-05'))
        self.decide(rec, self.mgr_user)
        self.decide(rec, self.head_user)
        with self.assertRaises(UserError):
            self.env['pb.me.remote'].with_user(self.emp_user).cancel(self.emp, rec)

    def test_r13_new_year_uses_each_years_days(self):
        rec = self.send(self.vals('2027-12-27', '2028-01-07'))
        self.assertEqual(rec.working_days, 10)
        self.assertEqual(rec.day_split, {'2027': 5, '2028': 5})
        Rules = self.env['pb.remote.rules']
        self.assertEqual(Rules.held(self.emp, 2027), (5, 1))
        self.assertEqual(Rules.held(self.emp, 2028), (5, 0), 'counted as a request where it starts')
        # 2028's own days are checked against 2028's limit
        self.policy.days_per_year = 14
        self.policy.days_per_request = 10
        check = self.evaluate(self.vals('2028-02-07', '2028-02-18'))   # 10 days in 2028
        self.assertIn('per_year', codes(check))
        self.assertIn('2028', check['reason'])

    # -------------------------------------------------------- time difference
    def test_r14_exactly_five_hours_yes_five_and_a_half_no(self):
        za = self.env.ref('base.za')                       # UTC+2, one zone
        check = self.evaluate(self.abroad(za))
        self.assertTrue(check['ok'], check['problems'])
        self.assertAlmostEqual(check['time_diff'], 5.0)
        self.assertEqual(check['tz'], 'Africa/Johannesburg')
        # home at UTC+5:30, London in winter at UTC+0
        self.policy.home_tz = 'Asia/Kolkata'
        check = self.evaluate(self.abroad(self.env.ref('base.uk'), '2027-02-01', '2027-02-05'))
        self.assertAlmostEqual(check['time_diff'], 5.5)
        self.assertIn('time_diff', codes(check))
        self.assertTrue(check['offer_leave'])

    def test_r15_a_change_of_clocks_inside_the_request_counts(self):
        nz = self.env.ref('base.nz')
        # Auckland is UTC+13 until 4 April 2027, then UTC+12: 6 h, then 5 h
        after = self.evaluate(self.abroad(nz, '2027-04-05', '2027-04-09', tz='Pacific/Auckland'))
        self.assertTrue(after['ok'], after['problems'])
        self.assertAlmostEqual(after['time_diff'], 5.0)
        across = self.evaluate(self.abroad(nz, '2027-03-29', '2027-04-09', tz='Pacific/Auckland'))
        self.assertAlmostEqual(across['time_diff'], 6.0)
        self.assertIn('time_diff', codes(across))

    def test_r16_a_country_with_several_zones_asks_for_one(self):
        au = self.env.ref('base.au')
        check = self.evaluate(self.abroad(au))
        self.assertIn('tz', codes(check))
        self.assertIn('Australia/Perth', check['tz_choices'])
        ok = self.evaluate(self.abroad(au, tz='Australia/Perth'))
        self.assertTrue(ok['ok'], ok['problems'])
        self.assertAlmostEqual(ok['time_diff'], 1.0)
        forged = self.evaluate(self.abroad(au, tz='Europe/Paris'))
        self.assertIn('tz', codes(forged), 'a zone of another country is not accepted')
        # one zone: nothing to ask
        self.assertEqual(self.env['pb.remote.rules'].zone_choices(self.env.ref('base.za')), [])

    # ------------------------------------------------------------- the lock
    def test_r17_two_sends_at_once(self):
        # the first send holds the person's lock until it commits ...
        Me = self.env['pb.me.remote']
        target = self.env['hr.employee'].sudo().search([], order='id', limit=1)
        Me._rw_lock(target)
        # ... so a second send on another connection waits, then gets a lock
        # error that Odoo's request loop retries (never a refusal in words).
        # The real race, threads and all, is tests/test_race.py.
        cr2 = db_connect(self.env.cr.dbname).cursor()
        try:
            env2 = api.Environment(cr2, SUPERUSER_ID, {})
            with self.assertRaises(psycopg2.errors.LockNotAvailable), mute_logger('odoo.sql_db'):
                env2['pb.me.remote']._rw_lock(env2['hr.employee'].browse(target.id))
        finally:
            cr2.rollback()
            cr2.close()
        # and inside one transaction the second send sees the first one's days
        self.send(self.vals('2027-03-01', '2027-03-12'))
        self.send(self.vals('2027-04-05', '2027-04-16'))
        with self.assertRaises(UserError):
            self.send(self.vals('2027-05-03', '2027-05-03'))

    # ------------------------------------------------------------- forgery
    def test_r18_forged_employee_policy_and_equipment(self):
        Me = self.env['pb.me.remote'].with_user(self.emp_user)
        with self.assertRaises(AccessError):
            Me.send(self.other, self.vals())
        # the form never reads an employee, a rules record or a state
        posted = Me.form_values({'employee_id': str(self.other.id), 'policy_id': '999',
                                 'state': 'approved', 'place_kind': 'country',
                                 'city': 'DEMO Town'})
        for key in ('employee_id', 'policy_id', 'state'):
            self.assertNotIn(key, posted)
        rec = Me.send(self.emp, self.vals())
        self.assertEqual(rec.employee_id, self.emp)
        self.assertEqual(rec.policy_id, self.policy)
        self.assertEqual(rec.state, 'submitted')
        # someone else's request is not reachable by id
        self.assertFalse(self.env['pb.me.remote'].with_user(self.other_user).own_request(self.other, rec.id))

    def test_r19_equipment_must_be_ones_own(self):
        if 'pb.asset.assignment' not in self.env:
            self.skipTest('the equipment module is not installed')
        cat = self.env['pb.asset.category'].create({'name': 'DEMO laptops', 'code': 'RWLP'})
        def give(emp, name):
            asset = self.env['pb.asset'].create({'name': name, 'category_id': cat.id,
                                                 'country_id': self.vn.id,
                                                 'company_id': self.company.id})
            return self.env['pb.asset.assignment'].create({'asset_id': asset.id,
                                                           'employee_id': emp.id,
                                                           'company_id': self.company.id})
        mine = give(self.emp, 'DEMO laptop A')
        theirs = give(self.other, 'DEMO laptop B')
        za = self.env.ref('base.za')
        ok = self.evaluate(self.abroad(za, asset_ids=[str(mine.id)]))
        self.assertTrue(ok['ok'], ok['problems'])
        forged = self.evaluate(self.abroad(za, asset_ids=[str(mine.id), str(theirs.id)]))
        self.assertIn('equipment', codes(forged))
        rec = self.send(self.abroad(za, asset_ids=[str(mine.id)], other_item='DEMO charger'))
        self.assertEqual(sorted(rec.item_ids.mapped('assignment_ref')), [0, mine.id])

    # --------------------------------------------------------- the rules record
    def test_r20_rules_record_is_validated(self):
        with self.assertRaises(ValidationError):
            self.policy.days_per_request = 30
        with self.assertRaises(ValidationError):
            self.policy.max_time_difference = -1
        with self.assertRaises(ValidationError):
            self.env['pb.remote.policy'].create({
                'company_id': self.company.id, 'country_id': self.vn.id,
                'home_city': 'DEMO Two', 'home_tz': 'Asia/Ho_Chi_Minh'})
        with self.assertRaises(ValidationError):
            self.policy.write({'office_days_on': True, 'office_first_date': False})

    def test_r21_only_covered_people(self):
        Rules = self.env['pb.remote.policy']
        self.assertEqual(Rules._rw_for_employee(self.emp), self.policy)
        if 'payroll_country' in self.emp._fields:
            self.emp.payroll_country = 'ID'
            self.assertFalse(Rules._rw_for_employee(self.emp), 'another country sees nothing')
            # no country of work: not covered, even in a company of the
            # policy's country (no fallback to the company's country)
            self.emp.payroll_country = False
            self.assertEqual(self.company.country_id, self.policy.country_id)
            self.assertFalse(Rules._rw_for_employee(self.emp), 'no country of work sees nothing')
            self.assertFalse(self.env['pb.me.remote'].with_user(self.emp_user).visible_for_user())
            self.emp.payroll_country = 'VN'
        self.policy.active = False
        self.assertFalse(Rules._rw_for_employee(self.emp))
        self.assertFalse(self.env['pb.me.remote'].with_user(self.emp_user).visible_for_user())

    def test_r22_other_names_for_the_home_city(self):
        from odoo.addons.pb_remote_work.models.remote_rules import city_key
        Rules = self.env['pb.remote.rules']
        self.policy.write({'home_city': 'Thành phố Hồ Chí Minh',
                           'home_city_aliases': 'HCMC, HCM, Sài Gòn'})
        for name in ('Ho Chi Minh', 'ho-chi-minh', 'HCMC', 'TP. HCM', 'tp hcm',
                     'Sai Gon', 'SÀI GÒN', 'saigon', 'Thanh pho Ho Chi Minh'):
            self.assertTrue(Rules.is_home_city(self.policy, name), name)
            self.assertIn('home_city', codes(self.evaluate(self.vals(city=name))), name)
        for name in ('Hà Nội', 'Ho Chi', 'City', ''):
            self.assertFalse(Rules.is_home_city(self.policy, name), name)
        # đ / Đ fold to d; generic first words only as whole words
        self.assertEqual(city_key('Đà Nẵng'), city_key('da nang'))
        self.assertEqual(city_key('City of DEMO'), city_key('demo'))
        self.assertEqual(city_key('Kota DEMO'), 'demo')
        self.assertEqual(city_key('Kotamobagu'), 'kotamobagu')
        self.assertEqual(city_key('City'), 'city')
