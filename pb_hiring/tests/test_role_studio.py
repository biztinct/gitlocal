# -*- coding: utf-8 -*-
"""OPENROLE P1 — the guided "Open a role" screen's server side.

The handover's numbered cases 1–21 (docs/handovers/openrole/
OPENROLE_P1_HANDOVER.md §6), on `P3Case`'s fresh company: its own route with
a Head of HR, so the engine path is the same on any database.
"""

from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .test_requests_p3 import P3Case


@tagged('post_install', '-at_install', 'openrole_p1')
class TestRoleStudio(P3Case):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        env['ir.config_parameter'].sudo().set_param('pb_hiring.notify_mail', '1')
        Users = env['res.users'].with_context(no_reset_password=True)
        cls.outsider = Users.create({
            'name': 'Or Outsider', 'login': 'or.outsider@example.com',
            'email': 'or.outsider@example.com', 'company_id': cls.co.id,
            'company_ids': [(6, 0, [cls.co.id])],
            'group_ids': [(6, 0, [env.ref('base.group_user').id])]})
        cls.recruiter2 = Users.create({
            'name': 'Or Second Recruiter', 'login': 'or.recruiter2@example.com',
            'email': 'or.recruiter2@example.com', 'company_id': cls.co.id,
            'company_ids': [(6, 0, [cls.co.id])],
            'group_ids': [(6, 0, [env.ref('base.group_user').id,
                                  env.ref('pb_hiring.group_hiring_user').id])]})
        cls.rule = env['pb.hiring.country.rule'].sudo().create({
            'company_id': cls.co.id, 'country_id': cls.country.id,
            'recruiter_id': cls.recruiter2.id, 'ta_lead_id': cls.lead.id})

    # ------------------------------------------------------------ helpers
    def _studio(self, user):
        return self.env['pb.hiring.role.studio'].with_user(user).with_company(self.co)

    def _base(self, **extra):
        vals = {'title': 'DEMO Field Officer', 'department_id': self.dept.id,
                'country_id': self.country.id, 'headcount': 2}
        vals.update(extra)
        return vals

    def _new(self, user=None, **extra):
        res = self._studio(user or self.recruiter).save(False, self._base(**extra))
        self.assertTrue(res.get('ok'), res)
        return self.env['pb.hiring.requisition'].browse(res['role']['id'])

    def _figures(self, **extra):
        vals = dict(pb_signoff_path='figures', location='Jakarta',
                    reporting_manager_id=self.manager.id, budget_cost=100.0,
                    pb_target_close_date=str(fields.Date.today() + timedelta(days=30)),
                    requirements='Grow the territory.')
        vals.update(extra)
        return vals

    def _counts(self):
        return (self.env['mail.mail'].sudo().search_count([]),
                self.env['mail.activity'].sudo().search_count([]))

    def _budget(self, forecast, actual=0.0, currency=None):
        first, _last, _fy = self.env['pb.hiring.requisition']._fy_window()
        return self.env['pb.budget.line'].sudo().create({
            'company_id': self.co.id, 'department_id': self.dept.id,
            'period_month': first, 'forecast_cost': forecast,
            'actual_cost': actual,
            'pb_currency_id': (currency or self.co.currency_id).id})

    # ------------------------------------------------------------ cases
    def test_01_blank_offers_the_usual_countries_first_and_is_gated(self):
        data = self._studio(self.recruiter).blank()
        self.assertTrue(data['ok'])
        self.assertEqual(data['role']['headcount'], 1)
        self.assertEqual(data['role']['role_type'], 'new_role')
        self.assertEqual(data['role']['currency_id'], self.co.currency_id.id)
        self.assertEqual(data['role']['recruiter_id'], self.recruiter.id)
        self.assertIn(self.dept.id, [d['id'] for d in data['options']['departments']])
        countries = data['options']['countries']
        usual = [c['id'] for c in countries if c['usual']]
        self.assertIn(self.country.id, usual)
        self.assertTrue(all(c['usual'] for c in countries[:len(usual)]),
                        'the usual countries come first')
        self.assertTrue(data['options']['role_types'])
        self.assertTrue(data['options']['kinds'])
        with self.assertRaisesRegex(AccessError, 'Opening a role is for the hiring team'):
            self._studio(self.outsider).blank()

    def test_02_a_role_needs_a_name_and_a_department(self):
        Req = self.env['pb.hiring.requisition'].sudo()
        before = Req.search_count([])
        res = self._studio(self.recruiter).save(False, self._base(title='  '))
        self.assertEqual((res['ok'], res['step'], res['field']), (False, 'role', 'title'))
        res = self._studio(self.recruiter).save(False, self._base(department_id=False))
        self.assertEqual((res['ok'], res['step'], res['field']),
                         (False, 'role', 'department_id'))
        self.assertEqual(Req.search_count([]), before, 'nothing created')

    def test_03_the_first_save_makes_one_draft_role(self):
        Req = self.env['pb.hiring.requisition'].sudo()
        before = Req.search_count([])
        req = self._new()
        self.assertEqual(Req.search_count([]), before + 1)
        self.assertEqual((req.state, req.request_state), ('setup', 'none'))
        self.assertTrue(req.pb_visible_stage_ids, 'stages pre-filled')
        self.assertTrue(req.pb_form_id, 'application form pre-filled')
        self.assertEqual(req.company_id, self.dept.company_id)
        self.assertEqual(req.headcount, 2)

    def test_04_creating_the_draft_tells_nobody(self):
        before = self._counts()
        # the talent lead names another recruiter; the country rule names a third
        self._new(user=self.lead, recruiter_id=self.recruiter.id)
        # and a recruiter leaves it to the country rule
        req = self._new()
        self.assertEqual(req.recruiter_id, self.recruiter2, 'the rule decides')
        self.assertEqual(self._counts(), before, 'no mail, no to-do at create')
        self.assertFalse(req.pb_told)

    def test_05_hiring_manager_defaults_to_the_department_manager(self):
        req = self._new()
        self.assertEqual(req.requested_by_id, self.dept.manager_id)
        self.assertEqual(req.reporting_manager_id, self.dept.manager_id)
        chosen = self._new(requested_by_id=self.manager.id)
        self.assertEqual(chosen.requested_by_id, self.manager)

    def test_06_only_the_whitelist_is_written(self):
        req = self._new(state='open', request_state='agreed', budget_confirmed=999,
                        request_token='forged')
        self.assertEqual((req.state, req.request_state), ('setup', 'none'))
        self.assertFalse(req.budget_confirmed)
        self.assertNotEqual(req.sudo().request_token, 'forged')
        res = self._studio(self.recruiter).save(req.id, {'state': 'closed',
                                                         'request_state': 'agreed',
                                                         'title': 'DEMO Renamed'})
        self.assertTrue(res['ok'], res)
        self.assertEqual((req.state, req.request_state, req.title),
                         ('setup', 'none', 'DEMO Renamed'))

    def test_07_an_open_role_is_not_edited_here(self):
        # OPENROLE P6 (§3.1, test 12): an open role now opens in edit mode and
        # its title changes here; it is no longer sent away ("moved").
        req = self._new()
        req.sudo()._open_for_candidates()
        res = self._studio(self.recruiter).save(req.id, {'title': 'DEMO Changed'})
        self.assertTrue(res['ok'], res)
        self.assertFalse(res.get('moved'))
        self.assertEqual(req.title, 'DEMO Changed')
        load = self._studio(self.recruiter).load(req.id)
        self.assertTrue(load['ok'])
        self.assertEqual(load['mode'], 'live')
        self.assertNotIn('moved', load)

    def test_08_hiring_paused_is_refused_on_step_one(self):
        if 'pb_hiring_pause' not in self.env['hr.department']._fields:
            self.skipTest('pb_org_structure is not installed')
        self.dept.sudo().write({'pb_hiring_pause': True})
        Req = self.env['pb.hiring.requisition'].sudo()
        before = Req.search_count([])
        res = self._studio(self.recruiter).save(False, self._base())
        self.assertEqual((res['ok'], res['step'], res['field']),
                         (False, 'role', 'department_id'))
        self.assertTrue(res['message'])
        self.assertEqual(Req.search_count([]), before)

    def test_09_team_defaults_come_from_the_country_rule(self):
        Req = self.env['pb.hiring.requisition'].sudo()
        before = Req.search_count([])
        team = self._studio(self.recruiter).team_defaults(self.dept.id, self.country.id)
        self.assertEqual(team['recruiter']['id'], self.recruiter2.id)
        self.assertEqual(team['lead_name'], self.lead.name)
        self.assertEqual(team['manager']['id'], self.dept.manager_id.id)
        self.assertEqual(team['paused'], '')
        self.assertEqual(Req.search_count([]), before, 'saves nothing')

    def test_10_the_budget_check_uses_the_products_sums_and_writes_nothing(self):
        self._budget(1000.0, 200.0)
        studio = self._studio(self.recruiter)
        req = self._new(budget_cost=300.0)
        stamp = req.write_date
        for cost, status in ((300.0, 'within'), (900.0, 'over')):
            answer = studio.budget_check({'id': req.id, 'department_id': self.dept.id,
                                          'currency_id': self.co.currency_id.id,
                                          'budget_cost': cost})
            twin = self.env['pb.hiring.requisition'].sudo().new({
                'department_id': self.dept.id, 'company_id': self.co.id,
                'currency_id': self.co.currency_id.id, 'budget_cost': cost})
            expected = twin._read_budget()
            self.assertEqual(answer['status'], status)
            self.assertEqual(answer['status'], expected[0])
            self.assertAlmostEqual(answer['remaining'], expected[1])
            if status == 'over':
                self.assertAlmostEqual(answer['over_by'], cost - 800.0)
        other = self.env['res.currency'].with_context(active_test=False).search(
            [('id', '!=', self.co.currency_id.id)], limit=1)
        other.sudo().active = True
        answer = studio.budget_check({'department_id': self.dept.id,
                                      'currency_id': other.id, 'budget_cost': 10.0})
        self.assertEqual(answer['status'], 'unknown', 'no conversion, ever')
        self.env.flush_all()
        req.invalidate_recordset()
        self.assertEqual(req.write_date, stamp, 'the check wrote nothing')

    def test_11_ask_the_manager(self):
        req = self._new(pb_signoff_path='ask', requested_by_id=self.manager.id,
                        ask_message='Please fill this in.', remind_every_days=3)
        mails = self.env['mail.mail'].sudo()
        before = mails.search_count([('email_to', 'ilike', self.manager.work_email)])
        res = self._studio(self.recruiter).open(req.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual(req.state, 'open')
        self.assertEqual(req.request_state, 'asked')
        self.assertEqual(req.asked_employee_id, self.manager)
        self.assertEqual(req.remind_every_days, 3)
        self.assertEqual(mails.search_count([('email_to', 'ilike', self.manager.work_email)]),
                         before + 1, 'ONE ask mail to the hiring manager')

    def test_12_i_have_the_figures_sends_it_in(self):
        req = self._new(**self._figures())
        self.assertFalse(req.step_ids)
        res = self._studio(self.recruiter).open(req.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual(req.state, 'open')
        self.assertIn(req.request_state, ('sent_in', 'hr_ok', 'agreed'))
        self.assertTrue(req.step_ids, 'at least one interview round')

    def test_13_missing_figures_are_listed_and_nothing_changes(self):
        req = self._new(pb_signoff_path='figures')
        checks = self._studio(self.recruiter).checks(req.id)
        bad = [r for r in checks['rows'] if r['kind'] == 'bad']
        steps = {r['field']: r['step'] for r in bad}
        self.assertEqual(steps.get('location'), 'role')
        self.assertEqual(steps.get('budget_cost'), 'signoff')
        self.assertEqual(steps.get('pb_target_close_date'), 'signoff')
        self.assertEqual(steps.get('requirements'), 'signoff')
        self.assertFalse(checks['can_open'])
        res = self._studio(self.recruiter).open(req.id)
        self.assertFalse(res['ok'])
        self.assertEqual((req.state, req.request_state), ('setup', 'none'))

    def test_14_no_signoff_for_a_replacement(self):
        req = self._new(role_type='replacement', pb_signoff_path='none')
        res = self._studio(self.recruiter).open(req.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual(req.request_state, 'agreed')
        self.assertTrue(req.agreed_on)
        self.assertEqual(req._offer_block_reason(), '')
        notes = req.message_ids.filtered(
            lambda m: 'No sign-off needed: a replacement' in (m.body or ''))
        self.assertEqual(len(notes), 1, 'one timeline note naming the choice')

    def test_15_no_signoff_is_refused_for_a_new_seat(self):
        res = self._studio(self.recruiter).save(False, self._base(pb_signoff_path='none'))
        self.assertEqual((res['ok'], res['step'], res['field']),
                         (False, 'signoff', 'pb_signoff_path'))
        req = self._new()
        res = self._studio(self.recruiter).save(req.id, {'pb_signoff_path': 'none'})
        self.assertEqual((res['ok'], res['step']), (False, 'signoff'))
        req.sudo().write({'pb_signoff_path': 'none'})       # a forged draft
        res = self._studio(self.recruiter).open(req.id)
        self.assertFalse(res['ok'])
        self.assertEqual((req.state, req.request_state), ('setup', 'none'))

    def test_16_already_agreed(self):
        agreed = dict(pb_signoff_path='agreed', pb_outside_agreed_by_id=self.manager.id,
                      pb_outside_agreed_on=str(fields.Date.today()))
        # a talent lead's own press agrees it at once
        req = self._new(user=self.lead, **agreed)
        self.assertTrue(self._studio(self.lead).open(req.id)['ok'])
        self.assertEqual(req.request_state, 'agreed')
        # a recruiter's press: not agreed, one to-do per talent lead
        req = self._new(**agreed)
        self.assertTrue(self._studio(self.recruiter).open(req.id)['ok'])
        self.assertEqual(req.request_state, 'none')
        leads = req._talent_leads()
        self.assertIn(self.lead, leads)
        summary = 'Confirm the sign-off recorded for %s' % req.title
        todos = self.env['mail.activity'].sudo().search([
            ('res_model', '=', req._name), ('res_id', '=', req.id),
            ('summary', '=', summary)])
        self.assertEqual(sorted(todos.mapped('user_id').ids), sorted(leads.ids))
        with self.assertRaises(AccessError):
            self._studio(self.recruiter).confirm_agreed(req.id)
        res = self._studio(self.lead).confirm_agreed(req.id)
        self.assertTrue(res['ok'] and res['changed'], res)
        self.assertEqual(req.request_state, 'agreed')
        self.assertEqual(req._offer_block_reason(), '')
        # a day in the future is refused, on step 2
        draft = self._new()
        res = self._studio(self.recruiter).save(draft.id, {
            'pb_signoff_path': 'agreed',
            'pb_outside_agreed_on': str(fields.Date.today() + timedelta(days=3))})
        self.assertEqual((res['ok'], res['step'], res['field']),
                         (False, 'signoff', 'pb_outside_agreed_on'))

    def test_17_open_runs_once(self):
        req = self._new(pb_signoff_path='ask', requested_by_id=self.manager.id)
        self.assertTrue(self._studio(self.recruiter).open(req.id)['ok'])
        self.env.flush_all()
        before = self._counts() + (len(req.message_ids),)
        res = self._studio(self.recruiter).open(req.id)
        self.assertTrue(res['ok'])
        self.assertTrue(res.get('already'))
        self.env.flush_all()
        req.invalidate_recordset()
        self.assertEqual(self._counts() + (len(req.message_ids),), before)

    def test_18_opening_does_what_opening_does(self):
        req = self._new(role_type='replacement', pb_signoff_path='none')
        self.assertTrue(self._studio(self.recruiter).open(req.id)['ok'])
        self.assertTrue(req.job_id)
        self.assertTrue(req.opened_on)
        told = req.sudo().pb_told or ''
        self.assertIn('r%s' % self.recruiter2.id, told, 'the recruiter was told, once')
        mails = self._counts()[0]
        req._notify_recruiters()                    # told once: nothing more
        self.assertEqual(self._counts()[0], mails)

    def test_19_cancel_a_clean_draft(self):
        req = self._new()
        self.assertTrue(self._studio(self.recruiter).discard(req.id)['ok'])
        self.assertEqual(req.state, 'closed')
        self.assertEqual(req.closing_note, 'Set-up was cancelled.')
        asked = self._new()
        asked.sudo()._ask(self.manager, '', 2)
        res = self._studio(self.recruiter).discard(asked.id)
        self.assertFalse(res['ok'])
        self.assertEqual(asked.state, 'setup')

    def test_20_a_stranger_cannot_read_a_draft(self):
        req = self._new()
        with self.assertRaises(AccessError):
            self._studio(self.outsider).load(req.id)
        with self.assertRaises(AccessError):
            self._studio(self.outsider).save(req.id, {'title': 'DEMO Hijack'})
        self.assertEqual(req.title, 'DEMO Field Officer')

    def test_21_the_old_doors_still_work(self):
        res = self._facade(self.recruiter)._act_new_role({
            'title': 'DEMO Old door', 'department_id': self.dept.id,
            'country_id': self.country.id, 'headcount': 1})
        req = self.env['pb.hiring.requisition'].browse(res['id'])
        self.assertEqual((req.state, req.request_state), ('setup', 'none'))
        self.assertFalse(req.pb_signoff_path)
        # the role page learns about a sign-off waiting for a talent lead
        drafted = self._new(pb_signoff_path='agreed', pb_outside_agreed_by_id=self.manager.id,
                            pb_outside_agreed_on=str(fields.Date.today()))
        row = self._facade(self.lead).get_requisition(drafted.id)
        self.assertTrue(row['pb_signoff_confirm'])
        row = self._facade(self.recruiter).get_requisition(drafted.id)
        self.assertFalse(row['pb_signoff_confirm'])
