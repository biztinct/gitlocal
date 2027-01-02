# -*- coding: utf-8 -*-
"""GROUPINGS P2 — People & backups split by a grouping (handover §5, 1–11).

The fixture is `MatrixCase` (company "AM Alpha", users boss/officer/hr/fin/
asker) plus a group of its own holding only AM Alpha, one department in one
division, and a Form-builder style choice field `x_pbfs_zq_region` (North /
South / East) so nothing depends on which country modules are installed.
Nobody has East, so the East unit exists only after the value is used once.
"""
import json

from odoo.exceptions import UserError

from odoo.addons.pb_group.models.pb_grouping import FLAG

from .common import MatrixCase

#: get_people's payload with the feature OFF — today's keys, exactly.
TODAY_KEYS = {'company_id', 'company_name', 'scopes', 'roles', 'gaps',
              'delegations', 'can_config'}
TODAY_ROLE_KEYS = {'key', 'name', 'description', 'rule', 'pool', 'cells'}
TODAY_SCOPE_KEYS = {'key', 'label'}


class TestGroupingsPeople(MatrixCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.Param = env['ir.config_parameter'].sudo()
        cls.Param.set_param(FLAG, '1')
        env['pb.group'].sudo().search([]).write({'active': False})
        cls.group = env['pb.group'].sudo().create({
            'name': 'ZQ People group',
            'presentation_currency_id': cls.company.currency_id.id,
        })
        cls.room = env['pb.group.room']
        cls.room.set_members(cls.group.id, [cls.company.id])

        model = env['ir.model']._get('hr.employee')
        env['ir.model.fields'].sudo().create({
            'model_id': model.id, 'name': 'x_pbfs_zq_region',
            'field_description': 'ZQ Region', 'ttype': 'selection',
            'state': 'manual', 'store': True,
            'selection_ids': [
                (0, 0, {'value': 'opt_1', 'name': 'North', 'sequence': 1}),
                (0, 0, {'value': 'opt_2', 'name': 'South', 'sequence': 2}),
                (0, 0, {'value': 'opt_3', 'name': 'East', 'sequence': 3})],
        })
        cls.department = env['hr.department'].sudo().create(
            {'name': 'ZQ People Field', 'company_id': cls.company.id})
        cls.division = env['pb.division'].sudo().create(
            {'name': 'ZQ People Division'})
        env['pb.division.link'].sudo().create(
            {'division_id': cls.division.id,
             'department_id': cls.department.id, 'date_from': '2020-01-01'})
        Employee = env['hr.employee'].sudo()
        Employee.create([
            {'name': 'ZQ Hana', 'company_id': cls.company.id,
             'user_id': cls.hr.id, 'x_pbfs_zq_region': 'opt_1',
             'department_id': cls.department.id},
            {'name': 'ZQ Fred', 'company_id': cls.company.id,
             'user_id': cls.fin.id, 'x_pbfs_zq_region': 'opt_2'},
            {'name': 'ZQ Nell', 'company_id': cls.company.id,
             'x_pbfs_zq_region': 'opt_1'},
            {'name': 'ZQ Nobody', 'company_id': cls.company.id},
        ])
        cls.role_budget = env['biz.approval.role'].sudo().search(
            [('key', '=', 'budget')], limit=1)
        cls.Grouping = env['pb.grouping'].sudo()
        cls.builtin = cls.Grouping._ensure_builtin()

    # ------------------------------------------------------------- helpers
    def matrix(self):
        return self.as_admin('pb.approval.matrix')

    def live_region(self):
        draft = self.room.start_grouping('x_pbfs_zq_region')['grouping_draft']
        self.room.publish_grouping(draft['id'])
        grouping = self.Grouping.browse(draft['id'])
        self.assertEqual(grouping.state, 'live')
        return grouping

    def unit(self, grouping, key):
        return grouping.value_ids.filtered(lambda v: v.key == key).unit_id

    def cell(self, grid, role_key, scope_key):
        return next(c for role in grid['roles'] if role['key'] == role_key
                    for c in role['cells'] if c['scope_key'] == scope_key)

    def route(self, steps):
        """A draft route in AM Alpha whose steps are exactly these."""
        matrix = self.matrix()
        made = matrix.create_workflow('blank', 'generic')
        opened = matrix.get_workflow(made['workflow_id'])
        definition = dict(opened['draft']['definition'], steps=steps)
        matrix.save_draft(opened['draft']['version_id'],
                          opened['draft']['draft_revision'], definition, {})
        return made['workflow_id']

    @staticmethod
    def step(key, role, scope='company', grouping=None, title=None):
        who = {'mode': 'role', 'role': role, 'scope': scope}
        if grouping:
            who['grouping'] = grouping
        return {'key': key, 'kind': 'approve', 'title': title or key,
                'who': who, 'min_amount': 0, 'condition': None}

    def flag(self, on):
        self.Param.set_param(FLAG, '1' if on else '0')

    # ------------------------------------------------------------------ 1
    def test_01_flag_off_payload_is_todays(self):
        self.flag(False)
        self.route([self.step('s1', 'budget', scope='area')])
        matrix = self.matrix()
        grid = matrix.get_people(self.company.id)
        self.assertEqual(set(grid), TODAY_KEYS)
        for role in grid['roles']:
            self.assertEqual(set(role), TODAY_ROLE_KEYS)
        for scope in grid['scopes']:
            self.assertEqual(set(scope), TODAY_SCOPE_KEYS)
        # a grouping argument changes nothing while the feature is off
        again = matrix.get_people(self.company.id,
                                  grouping_id=self.builtin.id)
        self.assertEqual(json.dumps(grid, sort_keys=True, default=str),
                         json.dumps(again, sort_keys=True, default=str))
        # today's divisional rule: a no-fallback role's empty division is a
        # gap for EVERY such role, used or not
        division_key = 'division:%d' % self.division.id
        self.assertIn(division_key, [s['key'] for s in grid['scopes']])
        gap_roles = {g['role_key'] for g in grid['gaps']
                     if g['scope_key'] == division_key}
        self.assertEqual(gap_roles, {'hr_lead', 'budget'})
        # the picker answers exactly as before
        rows = matrix.user_options('', 'finance', self.company.id, False,
                                   division_key)
        self.assertTrue(rows)
        self.assertFalse(any('here' in row for row in rows))
        # and a unit key cannot be given a holder
        with self.assertRaises(UserError):
            matrix.set_responsibility(self.company.id, 'finance', 'unit:1',
                                      self.fin.id)

    # ------------------------------------------------------------------ 2
    def test_02_flag_on_builtin_columns_are_todays(self):
        self.flag(False)
        before = [s['key'] for s in self.matrix().get_people(
            self.company.id)['scopes']]
        self.flag(True)
        grid = self.matrix().get_people(self.company.id)
        self.assertEqual([s['key'] for s in grid['scopes']], before)
        self.assertEqual(grid['grouping_id'], self.builtin.id)
        self.assertTrue(grid['groupings_on'])
        self.assertEqual(grid['groupings'][0]['id'], self.builtin.id)
        self.assertTrue(grid['groupings'][0]['main'])
        # the approvals administrator is not a group administrator here
        self.assertFalse(grid['can_add_grouping'])
        heads = {s['key']: s['people'] for s in grid['scopes']}
        self.assertEqual(heads['division:%d' % self.division.id], 1)
        # an unknown / archived / draft grouping falls back to the built-in
        self.assertEqual(self.matrix().get_people(
            self.company.id, grouping_id=999999)['grouping_id'],
            self.builtin.id)

    # ------------------------------------------------------------------ 3
    def test_03_field_grouping_columns_and_headcounts(self):
        region = self.live_region()
        grid = self.matrix().get_people(self.company.id,
                                        grouping_id=region.id)
        self.assertEqual(grid['grouping_id'], region.id)
        units = region.unit_ids.filtered('active')
        self.assertEqual([s['key'] for s in grid['scopes']],
                         [''] + ['unit:%d' % u.id for u in units])
        heads = {s['label']: s['people'] for s in grid['scopes'][1:]}
        self.assertEqual(heads, {'North': 2, 'South': 1})
        self.assertEqual(grid['no_value'], 1)
        self.assertIn('ZQ Region'.lower(), grid['no_value_text'])
        self.assertIn(region.id, [g['id'] for g in grid['groupings']])
        self.assertEqual(grid['groupings'][0]['id'], self.builtin.id,
                         'the built-in grouping comes first')

    # ------------------------------------------------------------------ 4
    def test_04_hold_and_clear_on_a_unit(self):
        region = self.live_region()
        north = self.unit(region, 'opt_1')
        key = 'unit:%d' % north.id
        matrix = self.matrix()
        matrix.set_responsibility(self.company.id, 'finance', key,
                                  self.fin.id)
        row = self.env['biz.approval.responsibility'].sudo().search([
            ('company_id', '=', self.company.id), ('scope_key', '=', key),
            ('active', '=', True)])
        self.assertEqual(len(row), 1)
        self.assertEqual(row.scope_label, 'North')
        grid = matrix.get_people(self.company.id, grouping_id=region.id)
        self.assertEqual(self.cell(grid, 'finance', key)['state'], 'held')
        matrix.clear_responsibility(self.company.id, 'finance', key)
        grid = matrix.get_people(self.company.id, grouping_id=region.id)
        self.assertEqual(self.cell(grid, 'finance', key)['state'], 'empty')

    # ------------------------------------------------------------------ 5
    def test_05_unit_cell_states(self):
        region = self.live_region()
        north = 'unit:%d' % self.unit(region, 'opt_1').id
        matrix = self.matrix()
        grid = matrix.get_people(self.company.id, grouping_id=region.id)
        # nothing uses it, nobody company-wide: quiet, not a gap
        cell = self.cell(grid, 'budget', north)
        self.assertEqual(cell['state'], 'empty')
        self.assertEqual(cell['text'], 'Nobody · not used yet')
        self.assertNotIn(north, [g['scope_key'] for g in grid['gaps']])
        # a route asks for the budget holder by this grouping: a gap
        self.route([self.step('s1', 'budget', scope='grouping',
                              grouping=region.id)])
        self.assertEqual(matrix._role_groupings_in_use(self.company),
                         {('budget', region.id)})
        grid = matrix.get_people(self.company.id, grouping_id=region.id)
        self.assertEqual(self.cell(grid, 'budget', north)['state'], 'gap')
        self.assertIn(('budget', north),
                      [(g['role_key'], g['scope_key']) for g in grid['gaps']])
        used = next(r for r in grid['roles'] if r['key'] == 'budget')
        self.assertIn({'scope': 'grouping', 'grouping_id': region.id},
                      [{'scope': u['scope'], 'grouping_id': u['grouping_id']}
                       for u in used['used_by']])
        # the other groupings' unit gaps are announced on the built-in view,
        # and a role asked for by country does not stop on an empty division
        builtin = matrix.get_people(self.company.id)
        division_key = 'division:%d' % self.division.id
        self.assertEqual(self.cell(builtin, 'budget', division_key)['state'],
                         'empty')
        self.assertIn(region.id,
                      [o['grouping_id'] for o in builtin['other_gaps']])
        # a whole-company holder covers it, even for a no-fallback role (D4)
        self.assertFalse(self.role_budget.fallback_to_company)
        matrix.set_responsibility(self.company.id, 'budget', '', self.fin.id)
        grid = matrix.get_people(self.company.id, grouping_id=region.id)
        cell = self.cell(grid, 'budget', north)
        self.assertEqual(cell['state'], 'inherited')
        self.assertIn(self.fin.name, cell['text'])
        self.assertNotIn('budget', [g['role_key'] for g in grid['gaps']])

    # ------------------------------------------------------------------ 6
    def test_06_builtin_gaps_only_where_a_route_needs_the_role(self):
        division_key = 'division:%d' % self.division.id
        matrix = self.matrix()
        grid = matrix.get_people(self.company.id)
        gap_roles = {g['role_key'] for g in grid['gaps']
                     if g['scope_key'] == division_key}
        self.assertNotIn('budget', gap_roles,
                         'an unused no-fallback role is not a gap')
        cell = self.cell(grid, 'budget', division_key)
        self.assertEqual(cell['state'], 'empty')
        self.route([self.step('s1', 'budget', scope='area')])
        grid = matrix.get_people(self.company.id)
        gap_roles = {g['role_key'] for g in grid['gaps']
                     if g['scope_key'] == division_key}
        self.assertIn('budget', gap_roles, 'a used one still is')
        self.assertEqual(self.cell(grid, 'budget', division_key)['state'],
                         'gap')
        # a fallback role keeps its "covered by" answer
        self.assertEqual(self.cell(grid, 'finance', division_key)['state'],
                         'inherited')

    # ------------------------------------------------------------------ 7
    def test_07_set_responsibility_refuses_bad_units(self):
        region = self.live_region()
        north = self.unit(region, 'opt_1')
        south = self.unit(region, 'opt_2')
        matrix = self.matrix()
        self.room.merge_units(region.id, [north.id, south.id])
        self.assertFalse(south.active)
        for key in ('unit:%d' % south.id, 'unit:abc', 'unit:999999',
                    'unit:'):
            with self.assertRaises(UserError, msg=key):
                matrix.set_responsibility(self.company.id, 'finance', key,
                                          self.fin.id)
        # a unit of an unfinished grouping
        draft = self.room.start_grouping('company_id')['grouping_draft']
        draft_unit = self.Grouping.browse(draft['id']).unit_ids[:1]
        self.assertTrue(draft_unit)
        with self.assertRaises(UserError):
            matrix.set_responsibility(self.company.id, 'finance',
                                      'unit:%d' % draft_unit.id, self.fin.id)

    # ------------------------------------------------------------------ 8
    def test_08_put_away_refuses_while_people_are_named(self):
        region = self.live_region()
        key = 'unit:%d' % self.unit(region, 'opt_1').id
        matrix = self.matrix()
        matrix.set_responsibility(self.company.id, 'finance', key,
                                  self.fin.id)
        uses = self.Grouping._grouping_in_use(region)
        self.assertEqual(len(uses), 1)
        self.assertIn('North', uses[0])
        with self.assertRaises(UserError):
            self.room.archive_grouping(region.id)
        self.assertTrue(region.active)
        matrix.clear_responsibility(self.company.id, 'finance', key)
        self.assertEqual(self.Grouping._grouping_in_use(region), [])
        self.room.archive_grouping(region.id)
        self.assertFalse(region.active)

    # ------------------------------------------------------------------ 9
    def test_09_merge_moves_holders_and_refuses_a_clash(self):
        region = self.live_region()
        north = self.unit(region, 'opt_1')
        south = self.unit(region, 'opt_2')
        nkey, skey = 'unit:%d' % north.id, 'unit:%d' % south.id
        matrix = self.matrix()
        Resp = self.env['biz.approval.responsibility'].sudo()
        matrix.set_responsibility(self.company.id, 'finance', nkey,
                                  self.fin.id)
        matrix.set_responsibility(self.company.id, 'finance', skey,
                                  self.hr.id)
        before = sorted(Resp.search([('scope_key', 'in', (nkey, skey))])
                        .mapped(lambda r: (r.id, r.scope_key, r.active)))
        with self.assertRaises(UserError):
            self.room.merge_units(region.id, [north.id, south.id])
        self.assertTrue(south.active, 'a refused merge changes nothing')
        self.assertEqual(sorted(
            Resp.search([('scope_key', 'in', (nkey, skey))])
            .mapped(lambda r: (r.id, r.scope_key, r.active))), before)
        self.assertEqual(south.value_ids.mapped('key'), ['opt_2'])
        # with one of them gone the merge goes through and moves the other
        matrix.clear_responsibility(self.company.id, 'finance', nkey)
        moved = Resp.search([('scope_key', '=', skey), ('active', '=', True)])
        self.room.merge_units(region.id, [north.id, south.id])
        self.assertEqual(moved.scope_key, nkey)
        self.assertEqual(moved.scope_label, 'North + South')
        self.assertFalse(Resp.search([('scope_key', '=', skey),
                                      ('active', '=', True)]),
                         'no active holder is left on an archived unit')
        grid = matrix.get_people(self.company.id, grouping_id=region.id)
        self.assertEqual(self.cell(grid, 'finance', nkey)['state'], 'held')
        self.assertNotIn(skey, [s['key'] for s in grid['scopes']])
        # a split leaves the holder on the kept unit, under its first name
        self.room.split_unit(north.id)
        self.assertEqual(moved.scope_key, nkey)
        self.assertEqual(moved.scope_label, 'North')

    # ----------------------------------------------------------------- 10
    def test_10_rename_refreshes_the_label(self):
        region = self.live_region()
        north = self.unit(region, 'opt_1')
        key = 'unit:%d' % north.id
        self.matrix().set_responsibility(self.company.id, 'finance', key,
                                         self.fin.id)
        self.room.rename_unit(north.id, 'ZQ Upper half')
        row = self.env['biz.approval.responsibility'].sudo().search([
            ('scope_key', '=', key), ('active', '=', True)])
        self.assertEqual(row.scope_label, 'ZQ Upper half')

    # ------------------------------------------------- the picker, the banner
    def test_11_picker_lists_people_of_the_unit_first(self):
        region = self.live_region()
        south = 'unit:%d' % self.unit(region, 'opt_2').id
        rows = self.matrix().user_options('', 'finance', self.company.id,
                                          False, south)
        self.assertEqual(rows[0]['id'], self.fin.id)
        self.assertTrue(rows[0]['here'])
        self.assertFalse(any(r['here'] for r in rows[1:]))
        division_key = 'division:%d' % self.division.id
        rows = self.matrix().user_options('', 'finance', self.company.id,
                                          False, division_key)
        self.assertEqual(rows[0]['id'], self.hr.id)
