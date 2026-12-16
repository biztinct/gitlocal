# -*- coding: utf-8 -*-
"""RFIT F2 — the Countries card (tests 1–18 of the handover).

Fixtures: `P3Case` (a fresh company with a recruiter, a talent lead, a Head
of HR seat, a manager with a login) and F1's `RfitCase` (one open role, a
candidate and a panel) for the move answer.
"""

from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.pb_hiring.models.interview_lock import lock_skipped

from .test_requests_p3 import P3Case
from .test_rfit_f1 import RfitCase


class F2Case(P3Case):

    def setUp(self):
        super().setUp()
        self.ICP = self.env['ir.config_parameter'].sudo()
        self.ICP.set_param('pb_hiring.candidate_mail', '1')
        self.ICP.set_param('pb_hiring.interview_lock', '1')
        self.env['hr.recruitment.stage']._ensure_journey_stages()
        self.Rule = self.env['pb.hiring.country.rule'].sudo()
        self.sg = self.env.ref('base.sg')
        self.india = self.env.ref('base.in')
        Users = self.env['res.users'].with_context(no_reset_password=True)
        self.signer = Users.create({
            'name': 'F2 Signer', 'login': 'f2.signer@example.com',
            'email': 'f2.signer@example.com', 'company_id': self.co.id,
            'company_ids': [(6, 0, [self.co.id])],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        self.money = Users.create({
            'name': 'F2 Finance', 'login': 'f2.finance@example.com',
            'email': 'f2.finance@example.com', 'company_id': self.co.id,
            'company_ids': [(6, 0, [self.co.id])],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})

    def _f(self, user=None):
        return self._facade(user or self.lead)

    def _rule(self, country=None, **extra):
        vals = {'company_id': self.co.id,
                'country_id': (country or self.country).id,
                'recruiter_id': self.recruiter.id}
        vals.update(extra)
        return self.Rule.create(vals)

    def _row(self, rule, user=None):
        data = self._f(user).get_countries()
        return [r for r in data['rows'] if r['id'] == rule.id][0]


# =========================================================================
#  1–6: the card's payload and verbs
# =========================================================================
@tagged('post_install', '-at_install', 'rfit_f2')
class TestF2Card(F2Case):

    def test_01_readiness_ready_almost_todo(self):
        full = self._rule(ta_lead_id=self.lead.id, cover_hr_fallback_id=self.hr.id,
                          budget_user_ids=[(6, 0, [self.money.id])],
                          signer_id=self.signer.id)
        almost = self._rule(self.sg, ta_lead_id=self.lead.id,
                            budget_user_ids=[(6, 0, [self.money.id])])
        todo = self._rule(self.india)
        data = self._f().get_countries()
        self.assertEqual(len(data['rows']), 3)
        rows = {r['id']: r for r in data['rows']}
        self.assertEqual(rows[full.id]['status'], 'ready')
        self.assertEqual(rows[almost.id]['status'], 'almost')
        self.assertEqual(rows[almost.id]['missing'], 2)
        self.assertEqual(rows[todo.id]['status'], 'todo')
        self.assertEqual(data['chip'], '1 of 3 ready')
        keys = [r['key'] for r in rows[full.id]['readiness']]
        for key in ('recruiter', 'lead', 'standin', 'budget', 'signer', 'months', 'stages'):
            self.assertIn(key, keys)
        months = [r for r in rows[todo.id]['readiness'] if r['key'] == 'months'][0]
        self.assertEqual(months['state'], 'warn', 'the company default is amber, not red')
        # the company's own budget list counts for every country
        self.co.sudo().write({'pb_budget_flag_user_ids': [(6, 0, [self.money.id])]})
        self.assertTrue([r for r in self._row(todo)['readiness'] if r['key'] == 'budget'][0]['ok'])
        # the card is first on the set-up page, with its chip
        setup = self._f().get_setup()
        self.assertEqual(setup['cards'][0]['key'], 'countries')
        self.assertEqual(setup['cards'][1]['key'], 'money')
        self.assertEqual(setup['cards'][2]['key'], 'visibility')
        self.assertTrue(setup['cards'][0]['chip'])
        self.assertEqual(setup['cards'][3]['key'], 'connections')

    def test_02_every_line_saves_and_undo_restores(self):
        rule = self._rule()
        preset = self.env['pb.hiring.stage.preset'].sudo().create({
            'name': 'F2 Short', 'company_id': self.co.id, 'country_id': self.country.id,
            'stage_ids': [(6, 0, self.env['pb.hiring.stage.preset']._standard_stages()[:3].ids)]})
        f = self._f()
        cases = [
            ('recruiter', self.lead.id, 'recruiter_id'),
            ('lead', self.lead.id, 'ta_lead_id'),
            ('standin', self.hr.id, 'cover_hr_fallback_id'),
            ('signer', self.signer.id, 'signer_id'),
            ('preset', preset.id, 'stage_preset_id'),
        ]
        for field, value, fname in cases:
            was = rule[fname].id or False
            res = f.act('country_save', {'id': rule.id, 'field': field, 'value': value})
            self.assertEqual(rule[fname].id, value, field)
            self.assertEqual(res['before'], was, field)
            f.act('country_save', {'id': rule.id, 'field': field, 'value': res['before']})
            self.assertEqual(rule[fname].id or False, was, 'undo %s' % field)
        res = f.act('country_save', {'id': rule.id, 'field': 'budget',
                                     'value': [self.money.id, self.hr.id]})
        self.assertEqual(set(rule.budget_user_ids.ids), {self.money.id, self.hr.id})
        f.act('country_save', {'id': rule.id, 'field': 'budget', 'value': res['before']})
        self.assertFalse(rule.budget_user_ids)
        day = fields.Date.today()
        res = f.act('country_save', {'id': rule.id, 'field': 'away', 'value': {
            'from': str(day), 'until': str(day + timedelta(days=3))}})
        self.assertEqual(rule.ta_absent_until, day + timedelta(days=3))
        f.act('country_save', {'id': rule.id, 'field': 'away', 'value': False})
        self.assertFalse(rule.ta_absent_from)
        with self.assertRaises(UserError):
            f.act('country_save', {'id': rule.id, 'field': 'away',
                                   'value': {'from': str(day), 'until': ''}})
        self.assertEqual(rule.tz, 'Asia/Jakarta', 'Indonesia starts on Jakarta time')
        res = f.act('country_save', {'id': rule.id, 'field': 'tz', 'value': 'Asia/Makassar'})
        self.assertEqual(rule.tz, 'Asia/Makassar')
        f.act('country_save', {'id': rule.id, 'field': 'tz', 'value': res['before']})
        self.assertEqual(rule.tz, 'Asia/Jakarta')
        res = f.act('country_save', {'id': rule.id, 'field': 'months', 'value': 18})
        self.assertFalse(res['before'])
        f.act('country_save', {'id': rule.id, 'field': 'months', 'value': res['before']})
        self.assertFalse(self.env['pb.hiring.retention.rule']._for(self.co, self.country))
        with self.assertRaises(UserError):
            f.act('country_save', {'id': rule.id, 'field': 'recruiter', 'value': False})

    def test_03_who_may_read_and_change(self):
        rule = self._rule()
        with self.assertRaises(AccessError):
            self._f(self.recruiter).act('country_save', {
                'id': rule.id, 'field': 'lead', 'value': self.lead.id})
        self.assertTrue(self._f(self.recruiter).get_countries()['rows'], 'a recruiter reads')
        self.assertFalse(self._f(self.recruiter).get_countries()['can_edit'])
        with self.assertRaises(AccessError):
            self._f(self.boss_user).get_countries()
        try:
            setup = self._f(self.boss_user).get_setup()
        except AccessError:
            setup = {}
        self.assertNotIn('countries', setup)
        with self.assertRaises(AccessError):
            self._f(self.recruiter).act('country_add', {'country_id': self.sg.id,
                                                        'recruiter_id': self.recruiter.id})

    def test_04_somebody_from_another_company_cannot_be_picked(self):
        rule = self._rule()
        other = self.env['res.company'].create({'name': 'F2 Other Company'})
        outsider = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'F2 Outsider', 'login': 'f2.outsider@example.com',
            'company_id': other.id, 'company_ids': [(6, 0, [other.id])]})
        with self.assertRaises(UserError) as err:
            self._f().act('country_save', {'id': rule.id, 'field': 'signer',
                                           'value': outsider.id})
        self.assertIn('cannot be picked', str(err.exception))
        self.assertFalse(rule.signer_id)
        people = self._f().act('country_people', {'q': 'F2 Outsider'})['rows']
        self.assertFalse(people, 'the picker never offers them')

    def test_05_one_line_per_country_and_one_fallback(self):
        f = self._f()
        res = f.act('country_add', {'country_id': self.sg.id, 'recruiter_id': self.recruiter.id})
        rule = self.Rule.browse(res['id'])
        self.assertEqual(rule.tz, 'Asia/Singapore')
        with self.assertRaises(UserError) as err:
            f.act('country_add', {'country_id': self.sg.id, 'recruiter_id': self.recruiter.id})
        self.assertIn('already has its line', str(err.exception))
        f.act('country_add', {'fallback': True, 'recruiter_id': self.recruiter.id})
        with self.assertRaises(UserError):
            f.act('country_add', {'fallback': True, 'recruiter_id': self.recruiter.id})
        rows = f.get_countries()['rows']
        self.assertTrue(rows[-1]['fallback'], 'all other countries is pinned last')
        with self.assertRaises(UserError):
            f.act('country_add', {'country_id': self.india.id})

    def test_06_remove_archives_restore_brings_back_roles_keep_recruiter(self):
        rule = self._rule()
        req = self._role()
        req._apply_country_rule()
        self.assertEqual(req.recruiter_id, self.recruiter)
        f = self._f()
        f.act('country_save', {'id': rule.id, 'field': 'recruiter', 'value': self.lead.id})
        self.assertEqual(req.recruiter_id, self.recruiter, 'the role keeps its recruiter')
        f.act('country_remove', {'id': rule.id})
        self.assertFalse(rule.active)
        self.assertFalse([r for r in f.get_countries()['rows'] if r['id'] == rule.id])
        self.assertEqual(req.recruiter_id, self.recruiter)
        f.act('country_restore', {'id': rule.id})
        self.assertTrue(rule.active)
        # adding a removed country brings the old line back
        f.act('country_remove', {'id': rule.id})
        res = f.act('country_add', {'country_id': self.country.id})
        self.assertEqual(res['id'], rule.id)
        self.assertTrue(rule.active)


# =========================================================================
#  7–13: what a country line changes
# =========================================================================
@tagged('post_install', '-at_install', 'rfit_f2')
class TestF2Wiring(F2Case):

    def test_07_over_budget_tells_the_country_people_not_another_country(self):
        self._rule(budget_user_ids=[(6, 0, [self.money.id])])
        self._rule(self.sg, budget_user_ids=[(6, 0, [self.signer.id])])
        self.co.sudo().write({'pb_budget_flag_user_ids': [(6, 0, [self.hr.id])]})
        self.manager.sudo().write({'parent_id': self.head.id})   # head's login: stranger
        req = self._complete(self._role(requested_by_id=self.manager.id), budget_cost=200.0)
        req.sudo().write({'budget_confirmed': 100.0})
        req._refresh_budget()
        people = req._budget_people()
        self.assertIn(self.money, people)
        self.assertIn(self.hr, people)
        self.assertIn(self.stranger, people)
        self.assertNotIn(self.signer, people)
        self.assertTrue(req._flag_budget())
        todos = self.env['mail.activity'].sudo().search([
            ('res_model', '=', 'pb.hiring.requisition'), ('res_id', '=', req.id),
            ('summary', 'like', 'Over budget')])
        self.assertIn(self.money, todos.user_id)
        self.assertNotIn(self.signer, todos.user_id)

    def _selected(self, req, name):
        req._open_for_candidates()
        app = self.env['hr.applicant'].sudo().create({
            'partner_name': name, 'email_from': '%s@example.com' % name.lower().replace(' ', '.'),
            'job_id': req.job_id.id, 'company_id': self.co.id, 'pb_requisition_id': req.id})
        req.sudo().write({'selected_applicant_id': app.id})
        return app

    def test_08_offer_starts_with_the_country_signer(self):
        self._rule(signer_id=self.signer.id)
        req = self._complete(self._role())
        self._selected(req, 'F2 Signed Candidate')
        offer = self.env['pb.hiring.offer'].with_company(self.co).draft_for(req.id)
        self.assertEqual(offer.pb_company_signer_id, self.signer)
        signers = offer._sign_recipients()
        self.assertEqual([s['signingOrder'] for s in signers], [1, 2])
        self.assertEqual(signers[1]['email'], self.signer.email)
        row = self.env['pb.hiring'].with_company(self.co)._offer_row(offer)
        self.assertEqual(row['signer']['name'], self.signer.name)
        # a country with no signer: the candidate signs alone
        other = self._complete(self._role(title='F2 Alone', country_id=self.sg.id))
        self._rule(self.sg)
        self._selected(other, 'F2 Alone Candidate')
        alone = self.env['pb.hiring.offer'].with_company(self.co).draft_for(other.id)
        self.assertFalse(alone.pb_company_signer_id)
        self.assertEqual(len(alone._sign_recipients()), 1)

    def test_09_a_country_offer_setup_signer_still_wins(self):
        vn = self.env.ref('base.vn')
        self.co.sudo().write({'country_id': vn.id})
        self._rule(vn, signer_id=self.signer.id)
        config = self.env['hr.formula.config'].create({
            'name': 'F2 cost test', 'code': 'F2_COST_TEST', 'company_id': self.co.id,
            'country_code': 'VN'})
        gross = self.env['hr.formula.rule'].create({
            'config_id': config.id, 'name': 'Monthly gross', 'code': 'FTWOGROSS',
            'column_type': 'input', 'sequence': 1})
        self.env['pb.hiring.cost.profile'].create({
            'name': 'F2 profile', 'company_id': self.co.id,
            'country_id': config.country_id.id, 'config_id': config.id,
            'gross_input_id': gross.id, 'company_signer_id': self.money.id,
            'effective_from': fields.Date.today() - timedelta(days=1)})
        req = self._complete(self._role(country_id=vn.id))
        self._selected(req, 'F2 Profile Candidate')
        offer = self.env['pb.hiring.offer'].with_company(self.co).draft_for(req.id)
        self.assertEqual(offer.pb_company_signer_id, self.signer)
        offer.with_company(self.co).action_country_offer_setup()
        self.assertEqual(offer.pb_company_signer_id, self.money)

    def test_10_a_new_role_starts_with_the_country_stage_set(self):
        some = self.env['pb.hiring.stage.preset']._standard_stages()[:2]
        preset = self.env['pb.hiring.stage.preset'].sudo().create({
            'name': 'F2 Two columns', 'company_id': self.co.id,
            'stage_ids': [(6, 0, some.ids)]})
        old = self._role(title='F2 Old Role')
        before = old.pb_visible_stage_ids.ids
        self._rule(stage_preset_id=preset.id)
        new = self._role(title='F2 New Role')
        self.assertEqual(set(new.pb_visible_stage_ids.ids), set(some.ids))
        self.assertEqual(old.pb_visible_stage_ids.ids, before, 'existing roles are untouched')
        elsewhere = self._role(title='F2 Elsewhere', country_id=self.sg.id)
        self.assertNotEqual(set(elsewhere.pb_visible_stage_ids.ids), set(some.ids))

    def test_11_keep_data_months_live_on_the_retention_rule(self):
        rule = self._rule()
        Ret = self.env['pb.hiring.retention.rule']
        self._f().act('country_save', {'id': rule.id, 'field': 'months', 'value': 24})
        self.assertEqual(Ret._months_for(self.co, self.country), 24)
        self._f().act('country_save', {'id': rule.id, 'field': 'months', 'value': 6})
        self.assertEqual(Ret._months_for(self.co, self.country), 6)
        self.assertEqual(Ret.search_count([('company_id', '=', self.co.id),
                                           ('country_id', '=', self.country.id)]), 1)
        self.assertTrue(self._row(rule)['months_own'])
        # the all-other-countries line is the company's own number
        fb = self.Rule.create({'company_id': self.co.id, 'recruiter_id': self.recruiter.id})
        self._f().act('country_save', {'id': fb.id, 'field': 'months', 'value': 9})
        self.assertEqual(self.co.pb_retention_months, 9)
        self.assertEqual(Ret._months_for(self.co, self.sg), 9)

    def test_12_cover_with_nobody_to_approve_says_where_to_fix_it(self):
        self.co.sudo().write({'country_id': self.country.id})
        rule = self._rule()
        cover = self.env['pb.hiring.cover'].with_company(self.co).sudo().create({
            'recruiter_id': self.recruiter.id, 'cover_user_id': self.lead.id,
            'company_id': self.co.id,
            'date_from': fields.Date.today(), 'date_to': fields.Date.today() + timedelta(days=2),
            'reason': 'F2 test'})
        with self.assertRaises(UserError) as err:
            cover.action_submit()
        self.assertIn('Nobody is set to approve cover for Indonesia', str(err.exception))
        self.assertIn('Hiring set-up › Countries', str(err.exception))
        rule.write({'ta_lead_id': self.lead.id, 'cover_hr_fallback_id': self.hr.id})
        self.assertEqual(cover._resolve_approver(), (self.lead, 'ta_lead'))

    def test_13_candidate_interview_email_uses_the_office_clock(self):
        self._rule(self.india)
        req = self._complete(self._role(title='F2 India Role', country_id=self.india.id,
                                        recruiter_id=self.recruiter.id))
        req._open_for_candidates()
        app = self.env['hr.applicant'].sudo().create({
            'partner_name': 'F2 India Candidate', 'email_from': 'f2.india@example.com',
            'job_id': req.job_id.id, 'company_id': self.co.id, 'pb_requisition_id': req.id})
        self.recruiter.sudo().write({'tz': 'Asia/Jakarta'})
        base = fields.Datetime.now() + timedelta(days=2)
        iv = self.env['pb.hiring.interview'].with_company(self.co).schedule({
            'requisition_id': req.id, 'applicant_id': app.id,
            'start': base.replace(hour=4, minute=30, second=0, microsecond=0),
            'duration_minutes': 45, 'mode': 'in_person', 'location': 'F2 Room',
            'panel_employee_ids': [self.manager.id]})
        self.assertEqual(iv._pb_tz(), 'Asia/Kolkata', 'the office clock beats the recruiter')
        words = iv._pb_values('interview_invite')['when']('en_US')
        self.assertIn('(Kolkata)', words)
        self.assertIn('10:00', words, '04:30 UTC is 10:00 in India')
        # a candidate with a clock of their own keeps it
        if 'partner_id' in app._fields and app.partner_id:
            app.partner_id.sudo().write({'tz': 'Europe/London'})
            iv.invalidate_recordset()
            self.assertEqual(iv._pb_tz(), 'Europe/London')
        # the scheduling sheet hears the office clock
        defaults = self.env['pb.hiring'].with_user(self.recruiter).with_company(
            self.co).get_schedule_defaults(app.id)
        self.assertEqual(defaults['office']['tz'], 'Asia/Kolkata')
        self.assertEqual(defaults['office']['country'], 'India')


# =========================================================================
#  14–15: who sees what; the rize seed
# =========================================================================
@tagged('post_install', '-at_install', 'rfit_f2')
class TestF2Visibility(F2Case):

    def test_14_recommended_set_once_and_undo_takes_exactly_it_back(self):
        Policy = self.env['pb.hiring.visibility.policy'].sudo()
        stage = self.env['hr.recruitment.stage']._pb_stage
        own = Policy.create({'company_id': self.co.id, 'stage_id': stage('offer').id,
                             'audience': 'manager', 'profile': True})
        f = self._f()
        res = f.act('visibility_recommended', {})
        made = Policy.browse(res['ids'])
        self.assertTrue(made)
        self.assertNotIn(own, made)
        self.assertFalse(own.cv, 'an existing rule is not rewritten')
        self.assertFalse(f.act('visibility_recommended', {})['ids'], 'a second press adds none')
        # a hiring manager at Hiring manager review: CV and expected pay
        req = self._complete(self._role(requested_by_id=self.manager.id))
        req._open_for_candidates()
        app = self.env['hr.applicant'].sudo().create({
            'partner_name': 'F2 Seen Candidate', 'email_from': 'f2.seen@example.com',
            'job_id': req.job_id.id, 'company_id': self.co.id, 'pb_requisition_id': req.id})
        with lock_skipped():
            app.write({'stage_id': stage('panel_review').id})
        parts = self.env['pb.hiring.share'].parts_for(app, self.boss_user)
        self.assertIn('cv', parts)
        self.assertIn('expected_pay', parts)
        # a panellist at Discussion 1: no expected pay
        with lock_skipped():
            app.write({'stage_id': stage('discussion_1').id})
        self.env['pb.hiring.interview'].with_company(self.co).schedule({
            'requisition_id': req.id, 'applicant_id': app.id,
            'start': (fields.Datetime.now() + timedelta(days=1)).replace(microsecond=0),
            'duration_minutes': 45, 'mode': 'in_person', 'location': 'F2 Room',
            'panel_employee_ids': [self.head.id]})
        panel = self.env['pb.hiring.share'].parts_for(app, self.stranger)
        self.assertIn('cv', panel)
        self.assertNotIn('expected_pay', panel)
        self.assertNotIn('scorecards', panel)
        grid = f.get_setup()['visibility']
        self.assertFalse(grid['empty'])
        f.act('visibility_undo', {'ids': res['ids']})
        self.assertFalse(made.exists())
        self.assertTrue(own.exists(), 'undo removes exactly what it made')

    def _migration(self):
        import importlib.util
        from odoo.modules.module import get_module_path
        path = get_module_path('pb_hiring') + '/migrations/19.0.2.25.0/post-10_rfit_f2.py'
        spec = importlib.util.spec_from_file_location('pb_hiring_rfit_f2_mig', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_15_the_seed_makes_four_lines_once_and_only_on_rize(self):
        mig = self._migration()
        count = self.Rule.search_count([])
        mig.migrate(self.env.cr, '19.0.2.24.0')
        self.assertEqual(self.Rule.search_count([]), count, 'not rize: nothing')
        made, policies = mig.seed(self.env, company_id=self.co.id, login=self.lead.login)
        self.assertEqual(made, 4)
        self.assertTrue(policies)
        rules = self.Rule.search([('company_id', '=', self.co.id)])
        self.assertEqual(set(rules.mapped('country_id.code')), {'IN', 'VN', 'ID', 'SG'})
        for rule in rules:
            self.assertEqual(rule.recruiter_id, self.lead)
            self.assertEqual(rule.ta_lead_id, self.lead)
            self.assertFalse(rule.signer_id or rule.budget_user_ids or rule.cover_hr_fallback_id)
        self.assertEqual(rules.filtered(lambda r: r.country_id.code == 'IN').tz, 'Asia/Kolkata')
        again = mig.seed(self.env, company_id=self.co.id, login=self.lead.login)
        self.assertEqual(again, (0, 0), 'a second run changes nothing')
        self.assertEqual(mig.seed(self.env, company_id=self.co.id, login='nobody@example.invalid'),
                         (None, None))


# =========================================================================
#  16–18: the three F1 leftovers
# =========================================================================
@tagged('post_install', '-at_install', 'rfit_f2')
class TestF2Leftovers(F2Case):

    def test_16_the_credit_sheet_moves_the_credit_for_a_talent_lead_only(self):
        self.ICP.set_param('pb_hiring.referral_auto', '1')
        req = self._role(title='F2 Credit Role')
        req._open_for_candidates()
        self.env['pb.hiring.jd'].sudo().create({
            'requisition_id': req.id, 'body': '<p>The job.</p>'}).action_make_final()
        Referral = self.env['pb.hiring.referral']

        def vals(phone):
            return {'name': 'F2 Friend', 'email': 'f2.friend@example.com', 'phone': phone,
                    'note': 'Good.', 'consent': True, 'declaration': True,
                    'nationality': 'Indonesian', 'location': 'Jakarta',
                    'relationship': 'Former colleague', 'linkedin': 'https://example.invalid/in/f2',
                    'attachment': {'name': 'cv.pdf', 'datas': 'JVBERi0xLjQK',
                                   'mimetype': 'application/pdf'}}
        first = Referral.refer(req.id, self.manager.id, vals('+6281200000011'))
        second = Referral.refer(req.id, self.head.id, vals('+6281200000012'))
        app = first.applicant_id
        lead_view = self._f(self.lead).get_candidate(app.id)
        self.assertTrue(lead_view['can_move_credit'])
        self.assertEqual(len(lead_view['referral_claims']), 2)
        self.assertFalse(self._f(self.recruiter).get_candidate(app.id)['can_move_credit'],
                         'a recruiter reads the line only')
        with self.assertRaises(AccessError):
            self._f(self.recruiter).act('referral_credit', {'referral_id': second.id,
                                                            'reason': 'x'})
        res = self._f(self.lead).act('referral_credit', {
            'referral_id': second.id, 'reason': 'Introduced them first'})
        self.assertTrue(second.credit)
        self.assertFalse(first.credit)
        self.assertIn('has the referral credit', res['note'])
        # the sheet's Undo is the same verb back to the first claim
        self._f(self.lead).act('referral_credit', {'referral_id': first.id,
                                                    'reason': 'Undone straight away'})
        self.assertTrue(first.credit)

    def test_17_steps_from_the_details_tab_then_send_in_passes(self):
        req = self._role(title='F2 Steps Role')
        req.sudo().write({
            'reporting_manager_id': self.manager.id, 'budget_cost': 100.0,
            'pb_target_close_date': fields.Date.today() + timedelta(days=30),
            'requirements': 'Grow the territory.', 'location': 'Jakarta',
            'pb_role_level': 'Senior'})
        req._request_write('writing')
        self.assertFalse(req.step_ids)
        block = self._f(self.recruiter)._request_block(req)
        self.assertTrue(block['missing_steps'])
        self.assertTrue(block['can_steps'])
        with self.assertRaises(UserError):
            self._f(self.recruiter).act('submit', {'id': req.id})
        with self.assertRaises(UserError):
            self._f(self.recruiter).act('request_steps', {'requisition_id': req.id,
                                                          'focus_1': '  '})
        with self.assertRaises(AccessError):
            # somebody outside the hiring team who is not this request's
            # manager (the department's head may write them: `_may_send_in`)
            self._f(self.money).act('request_steps', {'requisition_id': req.id,
                                                      'focus_1': 'x'})
        res = self._f(self.recruiter).act('request_steps', {
            'requisition_id': req.id, 'focus_1': 'Can they run a territory?',
            'focus_2': 'Do they fit the team?'})
        self.assertFalse(res['missing'])
        self.assertEqual(len(req.step_ids), 2)
        self.assertFalse(self._f(self.recruiter)._request_block(req)['missing_steps'])
        self._f(self.recruiter).act('submit', {'id': req.id})
        self.assertEqual(req.request_state, 'sent_in')


@tagged('post_install', '-at_install', 'rfit_f2')
class TestF2FreshCard(RfitCase):

    def test_18_the_move_answer_carries_the_card_without_outcome_to_log(self):
        self._put(self.applicant, 'discussion_1')
        iv = self._past(self._schedule())
        cards = self.facade.with_user(self.recruiter)._candidates(self.req)
        mine = [c for c in cards if c['id'] == self.applicant.id][0]
        self.assertIn('Outcome to log', [c['label'] for c in mine.get('chips', [])])
        locked = self._move('discussion_2')
        self.assertTrue(locked.get('locked'))
        self.assertNotIn('cards', locked)
        self.facade.with_user(self.recruiter).act('mark_done', {'interview_id': iv.id})
        res = self._move('discussion_2')
        self.assertFalse(res.get('locked'))
        card = res['cards'][self.applicant.id]
        self.assertEqual(card['stage_key'], 'discussion_2')
        self.assertNotIn('Outcome to log', [c['label'] for c in card.get('chips', [])])
