# -*- coding: utf-8 -*-
"""PORTAL3 P4 — the independent check's findings on the employee side:
the meter's year, the Vietnamese-only upgrade step, approval refused once the
rules are off (send back and turn down still work), the abroad yes written
only when the decision goes through, the short card of an ended request, the
decision page without the route's switches, and counts that read right at 1."""

import importlib.util
import os

from odoo.exceptions import UserError
from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged

from .common import RemoteFixtures


@tagged('post_install', '-at_install')
class TestRemoteCheckerFixes(RemoteFixtures, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._rw_setup('fix')

    def setUp(self):
        super().setUp()
        self._rw_today()

    def page(self, vals):
        return self.env['pb.me.remote'].with_user(self.emp_user).page(self.emp, vals)

    # ------------------------------------------------ 2. the meter's year
    def test_f01_the_meter_follows_the_year_of_the_dates(self):
        self.policy.requests_per_year = 1
        self.send(self.vals('2028-02-01', '2028-02-02'))
        this = self.page(self.vals('', ''))['meter']
        self.assertEqual(this['year'], 2027, 'no dates: this year')
        self.assertTrue(this['this_year'])
        self.assertIn('1 of 1 left', this['reqs_left_label'])
        later = self.page(self.vals('2028-03-01', '2028-03-01'))
        self.assertEqual(later['meter']['year'], 2028)
        self.assertFalse(later['meter']['this_year'])
        self.assertEqual(later['meter']['title_other_year'], 'Left in 2028')
        self.assertIn('0 of 1 left', later['meter']['reqs_left_label'])
        # the meter and the refusal speak of the same year
        self.assertIn('2028', later['check']['reason'])

    # ------------------------------------------- 3. Vietnamese switched off
    def test_f02_the_leave_pill_step_needs_an_active_vietnamese(self):
        path = os.path.join(get_module_path('pb_ess_workforce'), 'migrations', '19.0.1.7.2', 'post-migrate.py')
        spec = importlib.util.spec_from_file_location('pbew_mig_1_7_2', path)
        mig = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mig)
        view = self.env.ref('pb_ess_workforce.work_nav')
        Lang = self.env['res.lang'].with_context(active_test=False)
        vi = Lang.search([('code', '=', 'vi_VN')])
        if not vi:
            vi = Lang.create({'name': 'DEMO Vietnamese', 'code': 'vi_VN', 'iso_code': 'vi', 'active': False})

        def stored():
            self.env.flush_all()
            self.env.cr.execute("SELECT arch_db->>'vi_VN' FROM ir_ui_view WHERE id = %s", [view.id])
            return self.env.cr.fetchone()[0] or ''

        self.env.cr.execute("UPDATE res_lang SET active = FALSE WHERE id = %s", [vi.id])
        self.env.registry.clear_cache()
        self.env.invalidate_all()
        before = stored()
        mig.migrate(self.env.cr, '19.0.1.7.1')
        self.assertEqual(stored(), before, 'Vietnamese switched off: nothing written')
        self.env.cr.execute("UPDATE res_lang SET active = TRUE WHERE id = %s", [vi.id])
        self.env.registry.clear_cache()
        self.env.invalidate_all()
        mig.migrate(self.env.cr, '19.0.1.7.1')
        mig.migrate(self.env.cr, '19.0.1.7.1')   # twice is safe
        self.assertIn('Nghỉ phép', stored())

    # ------------------------------------ 4. approval once the rules are off
    def _waiting_on_head(self):
        rec = self.send(self.vals())
        self.decide(rec, self.mgr_user)
        self.assertEqual(self.active_step(rec).key, 'head')
        return rec

    def test_f03_rules_switched_off_refuse_approval_only(self):
        rec = self._waiting_on_head()
        self.policy.in_use = False
        with self.assertRaisesRegex(UserError, 'no longer cover this person'):
            self.decide(rec, self.head_user)
        self.assertEqual(rec.state, 'submitted')
        self.decide(rec, self.head_user, 'return')
        self.assertEqual(rec.state, 'draft', 'send back still works')

    def test_f04_rules_archived_or_person_moved_refuse_approval(self):
        rec = self._waiting_on_head()
        self.policy.active = False
        with self.assertRaisesRegex(UserError, 'no longer cover this person'):
            self.decide(rec, self.head_user)
        self.policy.active = True
        if 'payroll_country' in self.emp._fields:
            self.emp.payroll_country = 'SG'
            with self.assertRaisesRegex(UserError, 'no longer cover this person'):
                self.decide(rec, self.head_user)
        self.decide(rec, self.head_user, 'reject')
        self.assertEqual(rec.state, 'refused', 'turn down still works')

    # ------------------------------ 5a. the abroad yes only when it goes through
    def test_f05_the_check_writes_nothing(self):
        rec = self.send(self.abroad(self.env.ref('base.za')))
        self.decide(rec, self.mgr_user)
        request, step = self.request_of(rec), self.active_step(rec)
        rec.with_user(self.head_user)._approval_decision_check(request, step, 'approve', {'abroad_ok': '1'})
        self.assertFalse(rec.abroad_approved_by, 'the check alone writes nothing')
        # a refusal after the check (any later "no") leaves nothing behind either
        with self.assertRaises(UserError):
            with self.env.cr.savepoint():
                self.env['biz.approval.engine'].with_user(self.head_user).with_context(
                    approval_inputs={'abroad_ok': '1'}).decide(request.id, 'no-such-step', 'approve')
        self.assertFalse(rec.abroad_approved_by)
        self.decide(rec, self.head_user, abroad_ok='1')
        self.assertEqual(rec.state, 'approved')
        self.assertEqual(rec.abroad_approved_by, self.head_user)
        self.assertTrue(rec.abroad_approved_at)

    # ----------------------------------------- 5b. the ended request's card
    def test_f06_a_withdrawn_request_is_a_short_card(self):
        rec = self.send(self.vals())
        self.env['pb.me.remote'].with_user(self.emp_user).withdraw(self.emp, rec)
        row = [r for r in self.env['pb.me.remote'].with_user(self.emp_user).rows(self.emp) if r['id'] == rec.id][0]
        self.assertEqual(row['steps'], [])
        self.assertTrue(row['compact'])

    # ------------------------------ 5c/5d. what the person deciding reads
    def test_f07_the_decision_page_shows_what_a_decider_needs(self):
        rec = self.send(self.abroad(self.env.ref('base.za'), purpose='DEMO family visit',
                                    contact_address='DEMO street 1'))
        self.decide(rec, self.mgr_user)
        data = self.env['pb.approval.inbox'].with_user(self.head_user).get_request(self.request_of(rec).id)
        keys = {f['key'] for f in data['facts']}
        self.assertFalse(keys & {'needs_manager', 'manager_is_head', 'ceo_route', 'abroad',
                                 'equipment_abroad', 'working_days', 'time_difference'}, keys)
        reasons = ' '.join(st.get('reason') or '' for st in data.get('steps') or [])
        self.assertIn('Their manager decides first.', reasons)
        self.assertNotIn('ceo_route', reasons)
        self.assertNotIn('is yes', reasons)
        rows = {r['head']: r['sub'] for r in data['detail']['rows']}
        self.assertEqual(rows.get('Why'), 'DEMO family visit')
        self.assertEqual(rows.get('Address while away'), 'DEMO street 1')
        self.assertFalse(data['detail']['note'])

    # --------------------------------------------- 5e. counts read right at 1
    def test_f08_one_request_a_year_reads_right(self):
        self.policy.requests_per_year = 1
        self.send(self.vals('2027-03-01', '2027-03-01'))
        check = self.evaluate(self.vals('2027-04-01', '2027-04-01'))
        self.assertIn('The limit is 1 a year.', check['reason'])
        self.assertNotIn('1 requests', check['reason'])
