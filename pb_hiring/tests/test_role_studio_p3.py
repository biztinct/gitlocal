# -*- coding: utf-8 -*-
"""OPENROLE P3 — step 5 "Interviews" of Open a role and the schedule pre-fill.

The handover's numbered cases 1–18 (docs/handovers/openrole/
OPENROLE_P3_HANDOVER.md §7). `P3Case`'s fresh company gets its Standard
preset and its three starters in `setUpClass` — laid by THIS code, so the
starters carry their interview plan (test 15 covers a company whose starters
were laid before P3 and stay without one).
"""

from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .test_requests_p3 import P3Case


@tagged('post_install', '-at_install', 'openrole_p3')
class TestRoleStudioP3(P3Case):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        Users = env['res.users'].with_context(no_reset_password=True)
        cls.recruiter2 = Users.create({
            'name': 'Or3 Second Recruiter', 'login': 'or3.recruiter2@example.com',
            'email': 'or3.recruiter2@example.com', 'company_id': cls.co.id,
            'company_ids': [(6, 0, [cls.co.id])],
            'group_ids': [(6, 0, [env.ref('base.group_user').id,
                                  env.ref('pb_hiring.group_hiring_user').id])]})
        Preset = env['pb.hiring.stage.preset'].sudo()
        Preset._ensure_standard()
        Preset._ensure_starters(cls.co)
        cls.standard = Preset.search([('company_id', '=', cls.co.id),
                                      ('is_standard', '=', True)])
        named = Preset.search(Preset._named_domain(cls.co))
        cls.tech = named.filtered(lambda p: p.scorecard_family == 'tech')
        cls.functional = named.filtered(lambda p: p.scorecard_family == 'non_tech')
        cls.field = named.filtered(lambda p: p.scorecard_family == 'operations')
        cls.rule = env['pb.hiring.country.rule'].sudo().create({
            'company_id': cls.co.id, 'country_id': cls.country.id,
            'recruiter_id': cls.recruiter.id, 'ta_lead_id': cls.lead.id})
        Emp = env['hr.employee'].sudo()
        cls.panel1 = Emp.create({'name': 'DEMO Panel One', 'company_id': cls.co.id,
                                 'job_title': 'Area lead'})
        cls.panel2 = Emp.create({'name': 'DEMO Panel Two', 'company_id': cls.co.id})
        cls.gone = Emp.create({'name': 'DEMO Panel Gone', 'company_id': cls.co.id})
        cls.gone.active = False
        cls.other_co = env['res.company'].create({'name': 'DEMO OR3 Other Co'})
        cls.foreign = Emp.create({'name': 'DEMO Elsewhere', 'company_id': cls.other_co.id})
        cls.Stage = env['hr.recruitment.stage']
        cls.Card = env['pb.hiring.scorecard'].sudo()
        cls.Card._ensure_seeds()

    # ------------------------------------------------------------ helpers
    def _studio(self, user):
        return self.env['pb.hiring.role.studio'].with_user(user).with_company(self.co)

    def _new(self, user=None, **extra):
        vals = {'title': 'DEMO Interview Role', 'department_id': self.dept.id,
                'country_id': self.country.id, 'headcount': 1,
                'recruiter_id': self.recruiter.id, 'scorecard_family': 'gtm'}
        vals.update(extra)
        res = self._studio(user or self.recruiter).save(False, vals)
        self.assertTrue(res.get('ok'), res)
        return self.env['pb.hiring.requisition'].browse(res['role']['id'])

    def _stage(self, key):
        return self.Stage._pb_stage(key)

    def _rounds(self, req, user=None):
        return self._studio(user or self.recruiter).load(req.id)['interviews']['rounds']

    def _steps(self, req, key):
        return req.sudo().step_ids.filtered(lambda s: s.stage_id == self._stage(key))

    def _card(self):
        return self.Card.search([('company_id', '=', self.co.id)], limit=1)

    def _optional_ids(self, preset):
        return [s.id for s in preset.stage_ids if s.pb_family == 'open' and not s.pb_always_on]

    def _open_with_candidate(self, req):
        req.sudo()._open_for_candidates()
        return self.env['hr.applicant'].sudo().create({
            'partner_name': 'DEMO OR3 Candidate', 'email_from': 'or3.candidate@example.com',
            'job_id': req.job_id.id, 'company_id': self.co.id, 'pb_requisition_id': req.id})

    # ------------------------------------------------------------ cases
    def test_01_rounds_are_the_visible_round_stages_in_order(self):
        req = self._new()       # gtm → Standard: no plan, so no step yet
        rounds = self._rounds(req)
        visible = {s.pb_key for s in req._pb_board_stages()}
        wanted = [k for k in ('phone', 'discussion_1', 'discussion_2', 'discussion_3')
                  if k in visible]
        self.assertEqual([rd['key'] for rd in rounds], wanted)
        self.assertNotIn('discussion_3', visible, 'Standard hides Discussion 3')
        self.assertNotIn('discussion_3', [rd['key'] for rd in rounds])
        self.assertTrue(all(rd['step_id'] is False for rd in rounds))
        self.assertTrue(all(rd['people'] == [] for rd in rounds))
        block = self._studio(self.recruiter).load(req.id)['interviews']
        self.assertEqual(block['lengths'], [30, 45, 60, 90])
        self.assertEqual({m[0] for m in block['modes']}, {'in_person', 'video', 'phone'})
        self.assertTrue(block['can_shape'])

    def test_02_save_makes_one_step_and_updates_it(self):
        req = self._new()
        d1 = self._stage('discussion_1')
        res = self._studio(self.recruiter).interview_save(req.id, d1.id, {
            'people': [self.panel1.id, self.panel2.id], 'mode': 'video',
            'minutes': 60, 'focus': 'Can they plan a harvest week?'})
        self.assertTrue(res['ok'], res)
        steps = self._steps(req, 'discussion_1')
        self.assertEqual(len(steps), 1)
        self.assertEqual(steps.pb_panel_employee_ids, self.panel1 | self.panel2)
        self.assertEqual((steps.pb_mode, steps.pb_minutes, steps.notes),
                         ('video', 60, 'Can they plan a harvest week?'))
        self.assertEqual(steps.kind, 'interview')
        res = self._studio(self.recruiter).interview_save(req.id, d1.id, {
            'people': [self.panel1.id], 'minutes': 0})
        self.assertTrue(res['ok'], res)
        self.assertEqual(self._steps(req, 'discussion_1'), steps, 'the same step')
        self.assertEqual(steps.pb_panel_employee_ids, self.panel1)
        self.assertEqual((steps.pb_mode, steps.pb_minutes), ('video', 0),
                         'only the keys sent are written')
        rd = [r for r in res['interviews']['rounds'] if r['key'] == 'discussion_1'][0]
        self.assertEqual(rd['step_id'], steps.id)
        self.assertEqual([p['id'] for p in rd['people']], [self.panel1.id])

    def test_03_only_its_recruiter_a_stand_in_or_the_talent_lead(self):
        req = self._new()
        d1 = self._stage('discussion_1')
        with self.assertRaises(AccessError):
            self._studio(self.recruiter2).interview_save(req.id, d1.id, {'minutes': 45})
        self.assertFalse(self._studio(self.recruiter2).load(req.id)['interviews']['can_shape'])
        res = self._studio(self.lead).interview_save(req.id, d1.id, {'minutes': 45})
        self.assertTrue(res['ok'], res)
        self.env['pb.hiring.cover'].with_company(self.co).sudo().create({
            'recruiter_id': self.recruiter.id, 'cover_user_id': self.recruiter2.id,
            'company_id': self.co.id, 'state': 'approved',
            'date_from': fields.Date.today() - timedelta(days=1),
            'date_to': fields.Date.today() + timedelta(days=3), 'reason': 'DEMO OR3 leave'})
        res = self._studio(self.recruiter2).interview_save(req.id, d1.id, {'minutes': 30})
        self.assertTrue(res['ok'], res)
        self.assertEqual(self._steps(req, 'discussion_1').pb_minutes, 30)

    def test_04_refusals_in_plain_words(self):
        req = self._new()
        studio = self._studio(self.recruiter)
        d1 = self._stage('discussion_1')
        for vals, field in (({'people': [self.foreign.id]}, 'people'),
                            ({'people': [self.gone.id]}, 'people'),
                            ({'minutes': 5}, 'minutes'), ({'minutes': 500}, 'minutes'),
                            ({'mode': 'carrier_pigeon'}, 'mode')):
            res = studio.interview_save(req.id, d1.id, vals)
            self.assertEqual((res['ok'], res['step'], res['field']), (False, 'interviews', field), vals)
            self.assertEqual(res['stage_id'], d1.id)
            self.assertTrue(res['message'] and 'odoo' not in res['message'].lower())
            self.assertIn('rounds', res['interviews'])
        self.assertIn('another company', studio.interview_save(
            req.id, d1.id, {'people': [self.foreign.id]})['message'])
        res = studio.interview_save(req.id, self._stage('shortlist').id, {'minutes': 45})
        self.assertEqual((res['ok'], res['field']), (False, 'stage'))
        res = studio.interview_save(req.id, self._stage('discussion_3').id, {'minutes': 45})
        self.assertEqual((res['ok'], res['field']), (False, 'stage'), 'not shown on this role')
        self.assertFalse(self._steps(req, 'discussion_1'), 'nothing was written')
        self.assertFalse(self._steps(req, 'discussion_3'))
        req.sudo()._open_for_candidates()
        # OPENROLE P6 (§3.2, test 12): its recruiter changes an open role's
        # interviews here now (edit mode) — no longer sent away ("moved")
        res = studio.interview_save(req.id, d1.id, {'minutes': 45})
        self.assertTrue(res['ok'], res)
        self.assertFalse(res.get('moved'))

    def test_05_the_recruiter_picks_a_scorecard_here_not_on_the_board(self):
        req = self._new()
        card = self._card()
        d2 = self._stage('discussion_2')
        res = self._studio(self.recruiter).interview_save(req.id, d2.id, {'scorecard_id': card.id})
        self.assertTrue(res['ok'], res)
        self.assertEqual(self._steps(req, 'discussion_2').scorecard_id, card)
        other = self.Card.create({'name': 'DEMO Foreign card', 'company_id': self.other_co.id})
        res = self._studio(self.recruiter).interview_save(req.id, d2.id, {'scorecard_id': other.id})
        self.assertEqual((res['ok'], res['field']), (False, 'scorecard_id'))
        with self.assertRaises(AccessError):
            self._facade(self.recruiter).act('round_scorecard', {
                'requisition_id': req.id, 'stage_key': 'discussion_2', 'scorecard_id': card.id})

    def test_06_the_usual_scorecard_is_the_one_the_round_would_use(self):
        req = self._new()
        for rd in self._rounds(req):
            usual = req._pb_scorecard_for(stage_key=rd['key'])
            self.assertEqual(rd['scorecard_usual'] and rd['scorecard_usual']['id'], usual.id or False)
            self.assertFalse(rd['scorecard_id'])

    def test_07_a_removed_round_drops_out_and_comes_back_with_its_step(self):
        req = self._new()
        d2 = self._stage('discussion_2')
        self._studio(self.recruiter).interview_save(req.id, d2.id, {'people': [self.panel1.id]})
        step = self._steps(req, 'discussion_2')
        keep = [s.id for s in req.sudo().pb_visible_stage_ids
                if s.pb_family == 'open' and not s.pb_always_on and s != d2]
        res = self._studio(self.recruiter).stages_save(req.id, keep)
        self.assertTrue(res['ok'], res)
        self.assertNotIn('discussion_2', [rd['key'] for rd in res['interviews']['rounds']])
        self.assertTrue(step.exists(), 'the step is not deleted')
        res = self._studio(self.recruiter).stages_save(req.id, keep + [d2.id])
        rd = [r for r in res['interviews']['rounds'] if r['key'] == 'discussion_2'][0]
        self.assertEqual(rd['step_id'], step.id)
        self.assertEqual([p['id'] for p in rd['people']], [self.panel1.id])

    def test_08_schedule_defaults_carry_the_round(self):
        req = self._new()
        d1, d2 = self._stage('discussion_1'), self._stage('discussion_2')
        studio = self._studio(self.recruiter)
        studio.interview_save(req.id, d1.id, {'people': [self.panel1.id, self.panel2.id],
                                              'mode': 'video', 'minutes': 60})
        studio.interview_save(req.id, d2.id, {'focus': 'Only a focus line'})
        app = self._open_with_candidate(req)
        facade = self._facade(self.recruiter)
        plain = facade.get_schedule_defaults(app.id)
        for key in ('panel_employee_ids', 'mode', 'duration_minutes', 'panel_people'):
            self.assertNotIn(key, plain)
        with_step = facade.get_schedule_defaults(app.id, step_id=self._steps(req, 'discussion_1').id)
        self.assertEqual(set(with_step['panel_employee_ids']), {self.panel1.id, self.panel2.id})
        self.assertEqual((with_step['mode'], with_step['duration_minutes']), ('video', 60))
        empty = facade.get_schedule_defaults(app.id, step_id=self._steps(req, 'discussion_2').id)
        for key in ('panel_employee_ids', 'mode', 'duration_minutes'):
            self.assertNotIn(key, empty)
        self.assertEqual(set(plain) - {'scorecard_id'}, set(empty) - {'scorecard_id'},
                         'a step with nothing set adds nothing')
        # a step of ANOTHER role is never read through this candidate
        other = self._new(title='DEMO Other role')
        studio.interview_save(other.id, d1.id, {'minutes': 90})
        stray = facade.get_schedule_defaults(app.id, step_id=self._steps(other, 'discussion_1').id)
        self.assertNotIn('duration_minutes', stray)

    def test_09_schedule_uses_the_payload_not_the_step(self):
        req = self._new()
        d1 = self._stage('discussion_1')
        self._studio(self.recruiter).interview_save(req.id, d1.id, {
            'people': [self.panel1.id], 'mode': 'video', 'minutes': 90})
        app = self._open_with_candidate(req)
        step = self._steps(req, 'discussion_1')
        start = (fields.Datetime.now() + timedelta(days=2)).replace(microsecond=0)
        iv = self.env['pb.hiring.interview'].with_company(self.co).schedule({
            'requisition_id': req.id, 'applicant_id': app.id, 'step_id': step.id,
            'start': start, 'duration_minutes': 30, 'mode': 'phone', 'location': 'DEMO Room',
            'panel_employee_ids': [self.panel2.id]})
        self.assertEqual((iv.duration_minutes, iv.mode), (30, 'phone'))
        self.assertEqual(iv.panel_employee_ids, self.panel2)
        self.assertEqual(step.pb_panel_employee_ids, self.panel1, 'the round is untouched')

    def test_10_a_template_plan_lands_on_create_without_people(self):
        card = self._card()
        self.tech.round_ids.filtered(lambda r: r.stage_key == 'discussion_1').write(
            {'scorecard_id': card.id})
        req = self._new(scorecard_family='tech')
        self.assertEqual(req.pb_stage_preset_id, self.tech)
        phone, d1, d2 = (self._steps(req, k) for k in ('phone', 'discussion_1', 'discussion_2'))
        self.assertEqual((phone.pb_mode, phone.pb_minutes), ('phone', 30))
        self.assertEqual((d1.pb_mode, d1.pb_minutes, d1.scorecard_id), ('video', 45, card))
        self.assertEqual((d2.pb_mode, d2.pb_minutes), ('video', 45))
        self.assertFalse((phone | d1 | d2).mapped('pb_panel_employee_ids'))
        self.assertFalse(self._steps(req, 'discussion_3'), 'not in the working set')
        # a template with no plan changes nothing
        plain = self._new(title='DEMO No plan')
        self.assertFalse(plain.sudo().step_ids)

    def test_11_another_template_re_applies_its_plan_and_keeps_people(self):
        req = self._new(scorecard_family='tech')
        d1 = self._stage('discussion_1')
        studio = self._studio(self.recruiter)
        studio.interview_save(req.id, d1.id, {'people': [self.panel1.id], 'focus': 'DEMO focus'})
        res = studio.stages_save(req.id, self._optional_ids(self.field), self.field.id)
        self.assertTrue(res['ok'], res)
        step = self._steps(req, 'discussion_1')
        self.assertEqual((step.pb_mode, step.pb_minutes), ('in_person', 60))
        self.assertEqual((step.pb_panel_employee_ids, step.notes), (self.panel1, 'DEMO focus'))
        # removing a stage under the same template does not re-apply
        studio.interview_save(req.id, d1.id, {'mode': 'video'})
        res = studio.stages_save(req.id, [self._stage('discussion_1').id], self.field.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual(step.pb_mode, 'video')
        res = studio.stages_reset(req.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual(step.pb_mode, 'video', 'reset brings stages back, not the plan')

    def test_12_figures_reuse_step_five_and_the_fallback_still_works(self):
        figures = dict(pb_signoff_path='figures', location='Jakarta',
                       reporting_manager_id=self.manager.id, budget_cost=100.0,
                       pb_target_close_date=str(fields.Date.today() + timedelta(days=30)),
                       requirements='Grow the territory.')
        req = self._new(**figures)
        self._studio(self.recruiter).interview_save(
            req.id, self._stage('discussion_1').id, {'people': [self.panel1.id]})
        before = req.sudo().step_ids
        res = self._studio(self.recruiter).open(req.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual(req.sudo().step_ids, before, 'no duplicate step')
        bare = self._new(title='DEMO Fallback', **figures)
        self.assertFalse(bare.sudo().step_ids)
        res = self._studio(self.recruiter).open(bare.id)
        self.assertTrue(res['ok'], res)
        rounds = [s.pb_key for s in bare._pb_board_stages()
                  if s.pb_key in ('phone', 'discussion_1', 'discussion_2', 'discussion_3')]
        steps = bare.sudo().step_ids
        self.assertEqual(sorted(steps.mapped('stage_id.pb_key')), sorted(rounds))
        self.assertEqual(len(steps), len(rounds), 'one step per round, no duplicates')

    def test_13_save_as_a_new_template_copies_the_plan(self):
        req = self._new(scorecard_family='tech')
        self._studio(self.recruiter).interview_save(req.id, self._stage('discussion_1').id, {
            'people': [self.panel1.id], 'mode': 'phone', 'minutes': 60})
        res = self._studio(self.lead).template_from_role(req.id, 'DEMO Planned tech', 'tech')
        self.assertTrue(res['ok'], res)
        made = self.env['pb.hiring.stage.preset'].sudo().browse(res['template']['id'])
        rows = {r.stage_key: (r.mode, r.minutes) for r in made.round_ids}
        self.assertEqual(rows, {'phone': ('phone', 30), 'discussion_1': ('phone', 60),
                                'discussion_2': ('video', 45)})
        self.assertNotIn('people', made.round_ids._fields)
        self.assertFalse(res['interviews']['plan_differs'])

    def test_14_the_talent_lead_saves_the_plan_to_the_template(self):
        req = self._new(scorecard_family='tech')
        d2 = self._stage('discussion_2')
        self._studio(self.recruiter).interview_save(req.id, d2.id, {'minutes': 90})
        self.assertFalse(self._studio(self.recruiter).load(req.id)['interviews']['plan_differs'],
                         'only worked out for the talent lead')
        block = self._studio(self.lead).load(req.id)['interviews']
        self.assertTrue(block['plan_differs'])
        self.assertEqual(block['template_name'], self.tech.name)
        with self.assertRaises(AccessError):
            self._studio(self.recruiter).template_plan_save(req.id)
        res = self._studio(self.lead).template_plan_save(req.id)
        self.assertTrue(res['ok'], res)
        row = self.tech.round_ids.filtered(lambda r: r.stage_key == 'discussion_2')
        self.assertEqual((row.mode, row.minutes), ('video', 90))
        self.assertFalse(res['interviews']['plan_differs'])
        plain = self._new(title='DEMO Standard role')       # gtm → Standard, not named
        res = self._studio(self.lead).template_plan_save(plain.id)
        self.assertEqual((res['ok'], res['field']), (False, 'template'))

    def test_15_starters_carry_a_plan_only_when_this_code_makes_them(self):
        Preset = self.env['pb.hiring.stage.preset'].sudo()
        plans = {p.scorecard_family: {r.stage_key: (r.mode, r.minutes, r.scorecard_id.id)
                                      for r in p.round_ids}
                 for p in (self.tech, self.functional, self.field)}
        self.assertEqual(plans['tech'], {'phone': ('phone', 30, False),
                                         'discussion_1': ('video', 45, False),
                                         'discussion_2': ('video', 45, False)})
        self.assertEqual(plans['non_tech']['discussion_3'], ('video', 45, False))
        self.assertEqual(plans['operations'], {'phone': ('phone', 30, False),
                                               'discussion_1': ('in_person', 60, False)})
        # a company whose starters were laid before (no plan): nothing is added
        old = self.env['res.company'].create({'name': 'DEMO OR3 Old Co'})
        Preset._ensure_standard()
        self.assertEqual(Preset._ensure_starters(old), 3)
        rows = Preset.search(Preset._named_domain(old)).mapped('round_ids')
        self.assertTrue(rows)
        rows.unlink()                       # as the five live databases are
        self.assertEqual(Preset._ensure_starters(old), 0)
        self.assertFalse(Preset.search(Preset._named_domain(old)).mapped('round_ids'))

    def test_16_access_to_the_plan_rows_and_the_block(self):
        Row = self.env['pb.hiring.stage.preset.round']
        row = self.tech.round_ids[:1]
        self.assertTrue(Row.with_user(self.recruiter).browse(row.id).mode, 'a recruiter reads')
        with self.assertRaises(AccessError):
            Row.with_user(self.recruiter).create({'preset_id': self.tech.id,
                                                  'stage_key': 'discussion_3'})
        with self.assertRaises(AccessError):
            Row.with_user(self.recruiter).browse(row.id).write({'minutes': 15})
        with self.assertRaises(AccessError):
            Row.with_user(self.recruiter).browse(row.id).unlink()
        Row.with_user(self.lead).create({'preset_id': self.tech.id, 'stage_key': 'discussion_3'})
        req = self._new()
        with self.assertRaises(AccessError):
            self._studio(self.stranger).load(req.id)
        with self.assertRaises(AccessError):
            self._studio(self.stranger).interview_people(req.id, 'DEMO')
        names = [r['name'] for r in self._studio(self.recruiter).interview_people(req.id, 'demo panel')]
        self.assertIn('DEMO Panel One', names)
        self.assertNotIn('DEMO Panel Gone', names)
        self.assertNotIn('DEMO Elsewhere', [r['name'] for r in self._studio(
            self.recruiter).interview_people(req.id, 'elsewhere')])

    def test_17_check_row_never_blocks_and_open_works_four_ways(self):
        req = self._new(pb_signoff_path='ask', requested_by_id=self.manager.id)
        checks = self._studio(self.recruiter).checks(req.id)
        rows = [r for r in checks['rows'] if r['step'] == 'interviews']
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['kind'], 'ok')
        self.assertIn('Interviews', rows[0]['title'])
        self.assertTrue(checks['can_open'])
        self._studio(self.recruiter).interview_save(
            req.id, self._stage('phone').id, {'people': [self.panel1.id]})
        row = [r for r in self._studio(self.recruiter).checks(req.id)['rows']
               if r['step'] == 'interviews'][0]
        self.assertEqual(row['kind'], 'ok')
        self.assertIn('Nobody yet for', row['line'])
        self.assertTrue(self._studio(self.recruiter).open(req.id)['ok'])
        figures = self._new(title='DEMO Figures', pb_signoff_path='figures', location='Jakarta',
                            reporting_manager_id=self.manager.id, budget_cost=100.0,
                            pb_target_close_date=str(fields.Date.today() + timedelta(days=30)),
                            requirements='Grow the territory.')
        self.assertTrue(self._studio(self.recruiter).open(figures.id)['ok'])
        agreed = self._new(self.lead, title='DEMO Agreed', pb_signoff_path='agreed',
                           pb_outside_agreed_by_id=self.manager.id,
                           pb_outside_agreed_on=str(fields.Date.today()))
        self.assertTrue(self._studio(self.lead).open(agreed.id)['ok'])
        none = self._new(title='DEMO Replacement', role_type='replacement',
                         pb_signoff_path='none')
        self.assertTrue(self._studio(self.recruiter).open(none.id)['ok'])
        for role in (req, figures, agreed, none):
            self.assertEqual(role.state, 'open')

    def test_18_a_copied_role_does_not_carry_the_interviewers(self):
        req = self._new()
        self._studio(self.recruiter).interview_save(
            req.id, self._stage('discussion_1').id, {'people': [self.panel1.id], 'minutes': 60})
        copy = req.sudo().copy({'title': 'DEMO Copied role'})
        step = copy.step_ids.filtered(lambda s: s.stage_id == self._stage('discussion_1'))
        self.assertTrue(step, 'steps are copied')
        self.assertEqual(step.pb_minutes, 60)
        self.assertFalse(step.pb_panel_employee_ids)
