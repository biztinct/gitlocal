# -*- coding: utf-8 -*-
"""OPENROLE P2 — stage templates and step 4 "Stages" of Open a role.

The handover's numbered cases 1–18 (docs/handovers/openrole/
OPENROLE_P2_HANDOVER.md §6, with the addendum §8: the country rule's Stage
set wins over a starter). `P3Case`'s fresh company gets its Standard preset
and its three starters in `setUpClass`, the way an upgrade lays them.
"""

from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .test_requests_p3 import P3Case

STARTER_KEYS = {
    'tech': {'phone', 'assignment', 'discussion_1', 'discussion_2'},
    'non_tech': {'phone', 'discussion_1', 'discussion_2', 'discussion_3',
                 'reference'},
    'operations': {'phone', 'discussion_1'},
}


@tagged('post_install', '-at_install', 'openrole_p2')
class TestRoleStudioP2(P3Case):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        Users = env['res.users'].with_context(no_reset_password=True)
        cls.recruiter2 = Users.create({
            'name': 'Or Second Recruiter', 'login': 'or2.recruiter2@example.com',
            'email': 'or2.recruiter2@example.com', 'company_id': cls.co.id,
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
        # a country line with NO Stage set (test 5); test 6 gives it one
        cls.rule = env['pb.hiring.country.rule'].sudo().create({
            'company_id': cls.co.id, 'country_id': cls.country.id,
            'recruiter_id': cls.recruiter.id, 'ta_lead_id': cls.lead.id})
        cls.Stage = env['hr.recruitment.stage']

    # ------------------------------------------------------------ helpers
    def _studio(self, user):
        return self.env['pb.hiring.role.studio'].with_user(user).with_company(self.co)

    def _new(self, user=None, **extra):
        vals = {'title': 'DEMO Stage Role', 'department_id': self.dept.id,
                'country_id': self.country.id, 'headcount': 1,
                'recruiter_id': self.recruiter.id}
        vals.update(extra)
        res = self._studio(user or self.recruiter).save(False, vals)
        self.assertTrue(res.get('ok'), res)
        return self.env['pb.hiring.requisition'].browse(res['role']['id'])

    def _keys(self, stages):
        return {s.pb_key for s in stages
                if s.pb_family == 'open' and not s.pb_always_on}

    def _optional_ids(self, req):
        return {s.id for s in req.sudo().pb_visible_stage_ids
                if s.pb_family == 'open' and not s.pb_always_on}

    def _stage(self, key):
        return self.Stage._pb_stage(key)

    def _lead_facade(self):
        return self.env['pb.hiring'].with_user(self.lead).with_company(self.co)

    # ------------------------------------------------------------ cases
    def test_01_starters_are_laid_once(self):
        Preset = self.env['pb.hiring.stage.preset'].sudo()
        self.assertEqual(len(self.tech), 1)
        self.assertEqual(len(self.functional), 1)
        self.assertEqual(len(self.field), 1)
        self.assertEqual(self.tech.with_context(lang='en_US').name, 'Technical roles')
        for preset, kind in ((self.tech, 'tech'), (self.functional, 'non_tech'),
                             (self.field, 'operations')):
            self.assertEqual(self._keys(preset.stage_ids), STARTER_KEYS[kind])
            self.assertTrue(preset._is_named())
        # Technical is a short loop, Functional the longest, Field the shortest
        self.assertGreater(len(self.functional.stage_ids), len(self.tech.stage_ids))
        self.assertGreater(len(self.tech.stage_ids), len(self.field.stage_ids))
        self.assertEqual(Preset._ensure_starters(self.co), 0, 'a second call makes none')
        self.field.unlink()
        self.assertEqual(Preset._ensure_starters(self.co), 0, 'a removed one is not re-made')
        self.assertFalse(Preset.search(Preset._named_domain(self.co)
                                       + [('scorecard_family', '=', 'operations')]))
        # a company that already has a named template of its own gets none
        other = self.env['res.company'].create({'name': 'DEMO OR2 Other Co'})
        Preset._ensure_standard()
        Preset.create({'name': 'DEMO Our own', 'company_id': other.id})
        self.assertEqual(Preset._ensure_starters(other), 0)
        self.assertEqual(Preset.search_count(Preset._named_domain(other)), 1)
        # ...and a new company with only Standard gets three
        fresh = self.env['res.company'].create({'name': 'DEMO OR2 Fresh Co'})
        Preset._ensure_standard()
        self.assertEqual(Preset._ensure_starters(fresh), 3)

    def test_02_the_talent_lead_makes_a_named_template(self):
        facade = self._lead_facade()
        res = facade.act('preset_save', {'name': 'DEMO Sales roles'})
        preset = self.env['pb.hiring.stage.preset'].sudo().browse(res['id'])
        self.assertTrue(preset._is_named())
        self.assertEqual(preset.company_id, self.co)
        self.assertTrue(preset.stage_ids, 'a name only starts from Standard')
        with self.assertRaisesRegex(UserError, 'already a template called'):
            facade.act('preset_save', {'name': 'demo sales ROLES'})
        with self.assertRaises(AccessError):
            self.env['pb.hiring'].with_user(self.recruiter).with_company(self.co).act(
                'preset_save', {'name': 'DEMO Recruiter template'})

    def test_03_rename_kind_and_undo_round_trip(self):
        facade = self._lead_facade()
        res = facade.act('preset_save', {'name': 'DEMO Desk roles',
                                         'stage_ids': self._stage('phone').ids})
        preset = self.env['pb.hiring.stage.preset'].sudo().browse(res['id'])
        before = preset.stage_ids.ids
        facade.act('preset_save', {'id': preset.id, 'name': 'DEMO Office roles',
                                   'scorecard_family': 'gtm'})
        self.assertEqual(preset.name, 'DEMO Office roles')
        self.assertEqual(preset.scorecard_family, 'gtm')
        self.assertEqual(preset.stage_ids.ids, before, 'a rename keeps the stages')
        with self.assertRaisesRegex(UserError, 'already a template called'):
            facade.act('preset_save', {'id': preset.id, 'name': 'Technical roles'})
        gone = facade.act('preset_delete', {'id': preset.id})
        self.assertFalse(preset.exists())
        back = facade.act('preset_save', dict(gone['saved']))
        again = self.env['pb.hiring.stage.preset'].sudo().browse(back['id'])
        self.assertEqual((again.name, again.scorecard_family, again.stage_ids.ids),
                         ('DEMO Office roles', 'gtm', before))
        self.assertTrue(again._is_named())

    def test_04_a_preset_with_no_name_and_no_place_is_still_refused(self):
        with self.assertRaisesRegex(UserError, 'Pick a department, a country, or both'):
            self._lead_facade().act('preset_save', {'stage_ids': self._stage('phone').ids})

    def test_05_a_studio_role_of_kind_tech_starts_from_technical(self):
        self.assertFalse(self.rule.stage_preset_id)
        req = self._new(scorecard_family='tech')
        self.assertEqual(req.pb_stage_preset_id, self.tech)
        self.assertEqual(req.scorecard_family, 'tech')
        self.assertEqual(self._keys(req.pb_visible_stage_ids), STARTER_KEYS['tech'])
        board = {s.pb_key for s in req._pb_board_stages()}
        self.assertTrue({'screening', 'shortlist', 'offer'} <= board)

    def test_06_no_named_template_of_the_kind_uses_the_old_chain(self):
        # no named template for "Sales and marketing" (gtm): Standard
        req = self._new(scorecard_family='gtm')
        self.assertEqual(req.pb_stage_preset_id, self.standard)
        self.assertEqual(self._optional_ids(req),
                         {s.id for s in self.standard.stage_ids if not s.pb_always_on})
        # a department preset beats Standard
        dept_preset = self.env['pb.hiring.stage.preset'].sudo().create({
            'name': 'DEMO P3 Sales', 'company_id': self.co.id,
            'department_id': self.dept.id,
            'stage_ids': [(6, 0, self._stage('assignment').ids)]})
        req = self._new(scorecard_family='gtm')
        self.assertEqual(req.pb_stage_preset_id, dept_preset)
        # addendum 2: the country rule's Stage set wins even over a named
        # template of the chosen kind
        self.rule.write({'stage_preset_id': self.field.id})
        req = self._new(scorecard_family='tech')
        self.assertEqual(req.pb_stage_preset_id, self.field)
        self.assertEqual(self._keys(req.pb_visible_stage_ids), STARTER_KEYS['operations'])
        self.assertEqual(req.scorecard_family, 'tech', 'the kind stays the chosen one')

    def test_07_roles_from_the_other_doors_are_unchanged(self):
        res = self._facade(self.recruiter)._act_new_role({
            'title': 'DEMO Old door P2', 'department_id': self.dept.id,
            'country_id': self.country.id, 'headcount': 1,
            'scorecard_family': 'tech'})
        req = self.env['pb.hiring.requisition'].browse(res['id'])
        self.assertFalse(req.pb_stage_preset_id)
        self.assertEqual(set(req.sudo().pb_visible_stage_ids.ids),
                         set(self.standard.stage_ids.ids),
                         'the old chain: no named template, Standard as before')
        made = self._role(title='DEMO Direct create')
        self.assertEqual(set(made.pb_visible_stage_ids.ids), set(self.standard.stage_ids.ids))
        self.assertFalse(made.pb_stage_preset_id)

    def test_08_load_draws_the_templates_and_the_library(self):
        req = self._new(scorecard_family='tech')
        block = self._studio(self.recruiter).load(req.id)['stages']
        usual = [t for t in block['templates'] if t['usual']]
        self.assertEqual(len(usual), 1)
        self.assertEqual(usual[0]['id'], self.tech.id)
        names = {t['id']: t for t in block['templates']}
        for preset in (self.tech, self.functional, self.field, self.standard):
            self.assertIn(preset.id, names)
        self.assertEqual(names[self.standard.id]['scope'], 'standard')
        self.assertEqual(names[self.tech.id]['scope'], 'named')
        always = self.Stage.sudo().search([('pb_family', '=', 'open'),
                                           ('pb_always_on', '=', True),
                                           ('pb_key', '!=', False)])
        self.assertEqual(names[self.tech.id]['count'], len(always) + 4)
        lib = {row['key']: row for row in block['library']}
        self.assertTrue(lib['shortlist']['always_on'] and lib['shortlist']['on'])
        self.assertFalse(lib['shortlist']['optional'])
        self.assertTrue(lib['assignment']['optional'] and lib['assignment']['on'])
        self.assertTrue(lib['reference']['optional'])
        self.assertFalse(lib['reference']['on'])
        self.assertFalse(block['changed'])
        self.assertTrue(block['can_shape'])
        self.assertEqual(block['preset_id'], self.tech.id)

    def test_09_the_roles_recruiter_removes_a_stage(self):
        req = self._new(scorecard_family='tech')
        other = self._new(scorecard_family='tech', title='DEMO Other role')
        template_before = set(self.tech.stage_ids.ids)
        keep = self._optional_ids(req) - set(self._stage('assignment').ids)
        res = self._studio(self.recruiter).stages_save(req.id, list(keep))
        self.assertTrue(res['ok'], res)
        self.assertNotIn('assignment', {s.pb_key for s in req._pb_board_stages()})
        self.assertIn('assignment', {s.pb_key for s in other._pb_board_stages()})
        self.assertEqual(set(self.tech.stage_ids.ids), template_before)
        self.assertTrue(res['stages']['changed'])
        self.assertTrue(self._studio(self.recruiter).load(req.id)['stages']['changed'])

    def test_10_only_its_recruiter_or_the_talent_lead_shape_it(self):
        req = self._new(scorecard_family='tech')
        keep = list(self._optional_ids(req) - set(self._stage('assignment').ids))
        with self.assertRaises(AccessError):
            self._studio(self.recruiter2).stages_save(req.id, keep)
        block = self._studio(self.recruiter2).load(req.id)['stages']
        self.assertFalse(block['can_shape'])
        res = self._studio(self.lead).stages_save(req.id, keep)
        self.assertTrue(res['ok'], res)

    def test_11_always_on_stays_and_an_empty_set_is_refused(self):
        req = self._new(scorecard_family='tech')
        shortlist = self._stage('shortlist')
        keep = list(self._optional_ids(req))
        res = self._studio(self.recruiter).stages_save(req.id, keep)
        self.assertTrue(res['ok'])
        self.assertIn(shortlist, req._pb_board_stages(), 'always-on cannot be removed')
        res = self._studio(self.recruiter).stages_save(req.id, shortlist.ids)
        self.assertEqual((res['ok'], res['step']), (False, 'stages'))
        res = self._studio(self.recruiter).stages_save(req.id, [])
        self.assertEqual((res['ok'], res['step']), (False, 'stages'))
        self.assertEqual(self._keys(req.pb_visible_stage_ids), STARTER_KEYS['tech'])

    def test_12_a_stage_where_a_candidate_sits_is_not_removed(self):
        req = self._new(scorecard_family='tech')
        person = self.env['hr.applicant'].sudo().create({
            'partner_name': 'DEMO OR2 Person', 'email_from': 'or2.person@example.com',
            'company_id': self.co.id, 'pb_requisition_id': req.id})
        person.write({'stage_id': self._stage('assignment').id})
        keep = list(self._optional_ids(req) - set(self._stage('assignment').ids))
        res = self._studio(self.recruiter).stages_save(req.id, keep)
        self.assertEqual((res['ok'], res['step']), (False, 'stages'))
        self.assertIn(self._stage('assignment').name, res['message'])
        self.assertIn('assignment', self._keys(req.pb_visible_stage_ids))

    def test_13_reset_goes_back_to_the_template(self):
        req = self._new(scorecard_family='tech')
        keep = list(self._optional_ids(req) - set(self._stage('assignment').ids))
        self._studio(self.recruiter).stages_save(req.id, keep)
        res = self._studio(self.recruiter).stages_reset(req.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual(self._keys(req.pb_visible_stage_ids), STARTER_KEYS['tech'])
        self.assertFalse(res['stages']['changed'])

    def test_14_save_the_roles_stages_as_a_template(self):
        req = self._new(scorecard_family='tech')
        keep = list(self._optional_ids(req) - set(self._stage('assignment').ids))
        self._studio(self.recruiter).stages_save(req.id, keep)
        with self.assertRaises(AccessError):
            self._studio(self.recruiter).template_from_role(req.id, 'DEMO Lean tech')
        res = self._studio(self.lead).template_from_role(req.id, 'DEMO Lean tech', 'tech')
        self.assertTrue(res['ok'], res)
        made = self.env['pb.hiring.stage.preset'].sudo().browse(res['template']['id'])
        self.assertTrue(made._is_named())
        self.assertEqual(set(made.stage_ids.ids), self._optional_ids(req))
        self.assertEqual(made.scorecard_family, 'tech')
        self.assertEqual(req.pb_stage_preset_id, made)
        self.assertFalse(res['stages']['changed'])
        dup = self._studio(self.lead).template_from_role(req.id, 'demo lean TECH')
        self.assertEqual((dup['ok'], dup['field']), (False, 'template_name'))

    def test_15_a_new_kind_follows_only_an_unchanged_draft(self):
        req = self._new(scorecard_family='tech')
        res = self._studio(self.recruiter).save(req.id, {'scorecard_family': 'operations'})
        self.assertTrue(res['ok'], res)
        self.assertEqual(req.pb_stage_preset_id, self.field)
        self.assertEqual(self._keys(req.pb_visible_stage_ids), STARTER_KEYS['operations'])
        # changed for the role: a new kind keeps the stages and says so
        changed = self._new(scorecard_family='tech', title='DEMO Changed one')
        keep = list(self._optional_ids(changed) - set(self._stage('assignment').ids))
        self._studio(self.recruiter).stages_save(changed.id, keep)
        res = self._studio(self.recruiter).save(changed.id, {'scorecard_family': 'non_tech'})
        self.assertTrue(res['ok'], res)
        self.assertEqual(self._optional_ids(changed), set(keep))
        self.assertEqual(changed.pb_stage_preset_id, self.tech)
        self.assertTrue(res['stages']['kind_moved'])
        self.assertEqual(res['stages']['usual_id'], self.functional.id)

    def test_16_stage_plan_writes_nothing(self):
        Req = self.env['pb.hiring.requisition'].sudo()
        Preset = self.env['pb.hiring.stage.preset'].sudo()
        before = (Req.search_count([]), Preset.search_count([]))
        plan = self._studio(self.recruiter).stage_plan({
            'department_id': self.dept.id, 'country_id': self.country.id,
            'scorecard_family': 'non_tech'})
        self.assertEqual(plan['usual_id'], self.functional.id)
        on = {row['key'] for row in plan['library'] if row['on'] and row['optional']}
        self.assertEqual(on, STARTER_KEYS['non_tech'])
        self.assertEqual((Req.search_count([]), Preset.search_count([])), before)

    def test_17_an_open_role_is_not_shaped_here(self):
        req = self._new(scorecard_family='tech')
        req.sudo()._open_for_candidates()
        keep = list(self._optional_ids(req) - set(self._stage('assignment').ids))
        res = self._studio(self.recruiter).stages_save(req.id, keep)
        self.assertFalse(res['ok'])
        # OPENROLE P6: refused because on an open role only the talent lead
        # changes the stages (locked) — no longer sent away ("moved")
        self.assertTrue(res.get('locked'))
        self.assertIn('assignment', self._keys(req.pb_visible_stage_ids))
        res = self._studio(self.recruiter).stages_reset(req.id)
        self.assertFalse(res['ok'])

    def test_missing_talent_lead_points_to_the_country_setup(self):
        req = self._new(title='DEMO shop assistant')
        studio = self._studio(self.recruiter)
        with patch.object(type(studio), '_lead_of', return_value=False):
            rows = studio.checks(req.id)['rows']
        warning = next(row for row in rows if row.get('setup') == 'countries')
        self.assertEqual(warning['country_id'], req.country_id.id)
        self.assertEqual(warning['kind'], 'warn')

    def test_18_check_has_a_stages_row_and_open_still_works(self):
        req = self._new(scorecard_family='tech', pb_signoff_path='ask',
                        requested_by_id=self.manager.id)
        checks = self._studio(self.recruiter).checks(req.id)
        rows = [r for r in checks['rows'] if r['step'] == 'stages']
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['kind'], 'ok')
        self.assertIn(self.tech.name, rows[0]['title'])
        res = self._studio(self.recruiter).open(req.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual(req.state, 'open')
        self.assertEqual(self._keys(req.pb_visible_stage_ids), STARTER_KEYS['tech'])
