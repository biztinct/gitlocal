# -*- coding: utf-8 -*-
"""LEAVEPICK — a leave approval path offers what the Approvals step picker
offers (owner, 2026-12-13): "[a responsibility] [for the whole company / for
the person's <any grouping>]", several named people (any one / everyone),
"only tell them", and a path for one unit of ANY grouping (Settings › Group),
not only of Departments.

On P1's fixture company (`LeaveSetupCase`) plus a grouping split by a
Form-builder style field (`x_pbfs_lp_region`: North / South). Approvals go
through `action_approve` (G16).
"""
from pathlib import Path

import polib

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from odoo.addons.pb_group.models.pb_grouping import FLAG

from .test_leavesetup_p1 import LeaveSetupCase

ROOT = Path(__file__).resolve().parents[1]
#: Every user-visible sentence LEAVEPICK added (test 12).
NEW_WORDS = [
    "Somebody's responsibility", 'Several named people',
    'A path can have at most six steps.',
    'At least one step must approve. For leave nobody approves, use the '
    'ready-made "No approval" path.',
    '%s (everyone)', 'Any one of %s',
    "%(who)s for the person's %(grouping)s",
    'Choose the responsibility.',
    'Use "The HR team" or "The payroll team" for this one.',
    'Choose who is asked at each step.',
    "Only a responsibility or a team can be for the person's part of the "
    "business.",
    'That grouping is no longer in use. Choose another.',
    'Choose at least two people. For one person, use "A named person".',
    'Choose a part of the business.',
    'That part of the business is no longer in use. Choose another.',
    'This kind of leave already has paths for another grouping. One kind '
    'follows one grouping at a time.',
    'None of %(people)s can approve this right now.',
    'Nobody is named as %(role)s for %(units)s.',
    'Nobody holds "%s" yet.',
    '"%(path)s": %(gap)s',
    '"%s" is for a part of the business that no longer exists, so nobody '
    'follows it.',
    '%s The request would wait.',
    'The only person who holds it is the one asking: the request would wait.',
    '%s is the one asking, and everyone must approve: the request would '
    'wait.',
    'Everyone must approve.', 'Any one of them decides.',
    'Told about it. Not asked to approve.',
    '%s (told only)', 'for the whole company', "for the person's %s",
    'Any one of them decides', 'Everyone must approve',
    'If one of them is the person asking, the request waits.',
    'Only tell them, do not ask them to approve',
    'Groupings come from Settings › Group, for example Departments or '
    'Country of work.',
    'The person named for their unit in People & backups. If nobody is '
    'named there, the whole-company person.',
    'Six steps is the most a path can have.',
    '%s (1 person)', '%(unit)s (%(n)s people)', 'Add a person', 'Remove %s',
]


@tagged('post_install', '-at_install', 'leavesetup', 'leavepick')
class TestLeavePick(LeaveSetupCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        env['ir.config_parameter'].sudo().set_param(FLAG, '1')
        env['pb.group'].sudo().search([]).write({'active': False})
        group = env['pb.group'].sudo().create({
            'name': 'DEMO LP group',
            'presentation_currency_id': cls.company.currency_id.id})
        room = env['pb.group.room']
        room.set_members(group.id, [cls.company.id])
        model = env['ir.model']._get('hr.employee')
        env['ir.model.fields'].sudo().create({
            'model_id': model.id, 'name': 'x_pbfs_lp_region',
            'field_description': 'DEMO LP Region', 'ttype': 'selection',
            'state': 'manual', 'store': True,
            'selection_ids': [
                (0, 0, {'value': 'opt_1', 'name': 'North', 'sequence': 1}),
                (0, 0, {'value': 'opt_2', 'name': 'South', 'sequence': 2})],
        })
        # Sam (the usual asker) works in the North, Oli in the South
        cls.e_staff.sudo().write({'x_pbfs_lp_region': 'opt_1'})
        cls.e_out.sudo().write({'x_pbfs_lp_region': 'opt_2'})
        cls.e_named.sudo().write({'x_pbfs_lp_region': 'opt_1'})
        draft = room.start_grouping('x_pbfs_lp_region')['grouping_draft']
        room.publish_grouping(draft['id'])
        cls.region = env['pb.grouping'].sudo().browse(draft['id'])
        cls.north = cls.region.value_ids.filtered(
            lambda v: v.key == 'opt_1').unit_id
        cls.south = cls.region.value_ids.filtered(
            lambda v: v.key == 'opt_2').unit_id
        cls.Role = env['biz.approval.role']
        cls.role_fin = cls.Role.search([('key', '=', 'finance')], limit=1)

    # ============================================================ helpers
    def fac(self, user=None):
        return self.env['pb.leave.setup'].with_user(
            user or self.admin).with_company(self.company)

    def hold(self, role, user, scope_key=''):
        Resp = self.env['biz.approval.responsibility'].sudo()
        Resp.search([('company_id', '=', self.company.id),
                     ('role_id', '=', role.id),
                     ('scope_key', '=', scope_key)]).write({'active': False})
        return Resp.create({
            'company_id': self.company.id, 'role_id': role.id,
            'scope_key': scope_key,
            'scope_label': scope_key or self.company.name,
            'user_id': user.id})

    def save(self, name, steps, unit_key=False):
        answer = self.fac().save_path(0, {'name': name, 'unit_key': unit_key,
                                          'steps': steps})
        self.assertTrue(answer.get('ok'), answer)
        return self.Path.browse(answer['path']['id'])

    def on(self, kind, path):
        answer = self.fac().set_kind_path(kind.id, path.id)
        self.assertNotIn('confirm', answer or {})

    def seats(self, leave):
        steps = self.included(self.request(leave))
        return [s.seat_ids.acting_user_id for s in steps
                if s.status not in ('done', 'skipped')]

    # ================================================================== 1
    def test_01_path_for_a_unit_of_any_grouping(self):
        """A path for one unit of a field grouping: only that unit's people
        follow it; everyone else keeps the kind's main path."""
        kind = self.kind('manager')
        north = 'unit:%d' % self.north.id
        path = self.save('DEMO LP North head', [{'kind': 'head'}], north)
        self.assertEqual((path.unit_key, path.grouping_id), (north,
                                                             self.region))
        self.assertFalse(path.division_id)
        self.on(kind, path)
        use = self.Use.search([('leave_type_id', '=', kind.id),
                               ('unit_key', '!=', False)])
        self.assertEqual((use.unit_key, use.grouping_id, use.path_id),
                         (north, self.region, path))
        Use = self.env['pb.leave.path.use']
        self.assertEqual(Use.effective_path(kind, self.company,
                                            employee=self.e_staff), path)
        self.assertEqual(Use.effective_path(kind, self.company,
                                            employee=self.e_out),
                         self.ready('manager'))
        self.adopt()
        north_leave = self.leave(kind)                      # Sam, North
        self.assertEqual(self.seats(north_leave)[0], self.head)
        south_leave = self.leave(kind, user=self.out, employee=self.e_out)
        self.assertEqual(self.seats(south_leave)[0], self.boss)
        # the page shows the unit by name, with its grouping
        row = next(p for p in self.fac().get_set_up()['paths']
                   if p['id'] == path.id)
        self.assertEqual((row['division']['key'], row['division']['name'],
                          row['division']['grouping_id']),
                         (north, 'North', self.region.id))

    # ================================================================== 2
    def test_02_departments_still_work_and_keep_division(self):
        division = self.env['pb.division'].create({'name': 'DEMO LP East'})
        self.env['pb.division.link'].create({
            'division_id': division.id, 'department_id': self.dept.id,
            'date_from': '2020-01-01'})
        path = self.save('DEMO LP East', [{'kind': 'head'}],
                         'division:%d' % division.id)
        self.assertEqual(path.division_id, division)
        self.assertEqual(path.grouping_id.kind, 'division')
        # the older call (`division_id`) means the same unit
        same = self.fac().save_path(0, {'name': 'DEMO LP East two',
                                        'division_id': division.id,
                                        'steps': [{'kind': 'manager2'}]})
        self.assertEqual(self.Path.browse(same['path']['id']).unit_key,
                         'division:%d' % division.id)

    # ================================================================== 3
    def test_03_one_grouping_per_kind(self):
        kind = self.kind('manager')
        division = self.env['pb.division'].create({'name': 'DEMO LP West'})
        north = self.save('DEMO LP N', [{'kind': 'head'}],
                          'unit:%d' % self.north.id)
        west = self.save('DEMO LP W', [{'kind': 'head'}],
                         'division:%d' % division.id)
        self.on(kind, north)
        with self.assertRaisesRegex(Exception, 'another grouping'):
            self.fac().set_kind_path(kind.id, west.id)
        # a second unit of the SAME grouping is fine
        south = self.save('DEMO LP S', [{'kind': 'manager2'}],
                          'unit:%d' % self.south.id)
        self.on(kind, south)
        self.assertEqual(len(self.Use.search([('leave_type_id', '=', kind.id),
                                              ('unit_key', '!=', False)])), 2)

    # ================================================================== 4
    def test_04_hr_team_for_the_persons_unit(self):
        """"The HR team for the person's DEMO LP Region": the unit's own
        holder, else the whole company's."""
        kind = self.kind('manager')
        self.hold(self.role_hr, self.officer, 'unit:%d' % self.north.id)
        path = self.save('DEMO LP HR by region', [
            {'kind': 'hr', 'grouping_id': self.region.id}])
        step = path.step_ids
        self.assertEqual(step.grouping_id, self.region)
        who = path._lp_definition()['steps'][0]['who']
        self.assertEqual(who, {'mode': 'role', 'role': 'hr_lead',
                               'scope': 'grouping',
                               'grouping': self.region.id})
        self.on(kind, path)
        self.adopt()
        self.assertEqual(self.seats(self.leave(kind))[0], self.officer)
        south = self.leave(kind, user=self.out, employee=self.e_out)
        self.assertEqual(self.seats(south)[0], self.hr)       # company cover
        # the HR team already decides: no extra HR step is added at the end
        self.assertFalse([s for s in path._lp_definition()['steps']
                          if s['key'] == 'x_hr'])
        # Try an example names the right person
        asked = self.fac().try_example(kind.id, self.e_staff.id, 1,
                                       str(self.monday(1)))['asked']
        self.assertEqual(asked[0]['names'], [self.officer.name])

    # ================================================================== 5
    def test_05_somebodys_responsibility(self):
        kind = self.kind('manager')
        self.hold(self.role_fin, self.pay)
        with self.subTest('the two teams have their own step'):
            refused = self.fac().save_path(0, {'name': 'DEMO LP bad', 'steps': [
                {'kind': 'role', 'role_id': self.role_hr.id}]})
            self.assertEqual((refused['ok'], refused['field']),
                             (False, 'step:0:role_id'))
            with self.assertRaises(ValidationError):
                self.Path.create({'name': 'DEMO LP bad2',
                                  'company_id': self.company.id,
                                  'step_ids': [(0, 0, {
                                      'kind': 'role',
                                      'role_id': self.role_hr.id})]})
        path = self.save('DEMO LP finance', [
            {'kind': 'manager'}, {'kind': 'role', 'role_id': self.role_fin.id}])
        compiled = path._lp_definition()['steps']
        self.assertEqual(compiled[1]['who'], {'mode': 'role',
                                              'role': 'finance',
                                              'scope': 'company'})
        # no HR step in the path: the extra HR check is still there
        self.assertIn('x_hr', [s['key'] for s in compiled])
        self.on(kind, path)
        self.adopt()
        leave = self.leave(kind)
        self.assertEqual(self.seats(leave)[0], self.boss)
        leave.with_user(self.boss).action_approve()
        self.assertEqual(self.seats(leave)[0], self.pay)
        leave.with_user(self.pay).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')
        roles = {r['key'] for r in self.fac().get_set_up()['roles']}
        self.assertIn('finance', roles)
        self.assertFalse(roles & {'hr_lead', 'payroll_mgr'})

    # ================================================================== 6
    def test_06_any_one_of_several_people(self):
        kind = self.kind('manager')
        path = self.save('DEMO LP pair', [{
            'kind': 'people', 'user_ids': [self.named.id, self.staff.id]}])
        self.assertEqual(path.step_ids._lp_title(lang='en_US'),
                         'Any one of DEMO Nia Named, DEMO Sam Staff')
        self.on(kind, path)
        self.adopt()
        # Sam asks: Sam is one of the two, so only Nia is asked
        leave = self.leave(kind)
        self.assertEqual(self.seats(leave)[0], self.named)
        leave.with_user(self.named).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')
        # Oli asks: both are asked, the first to decide decides
        other = self.leave(kind, user=self.out, employee=self.e_out)
        self.assertEqual(self.seats(other)[0], self.named | self.staff)
        other.with_user(self.staff).action_approve()
        other.invalidate_recordset()
        self.assertEqual(other.state, 'validate')
        with self.subTest('one person is "A named person"'):
            short = self.fac().save_path(0, {'name': 'DEMO LP one', 'steps': [
                {'kind': 'people', 'user_ids': [self.named.id]}]})
            self.assertEqual((short['ok'], short['field']),
                             (False, 'step:0:user_ids'))

    # ================================================================== 7
    def test_07_everyone_must_approve(self):
        kind = self.kind('manager')
        path = self.save('DEMO LP both of them', [{
            'kind': 'people', 'all_must': True,
            'user_ids': [self.named.id, self.standin.id]}])
        step = path._lp_definition()['steps'][0]
        self.assertEqual((step['kind'], step['who']['mode'],
                          step['who']['all']), ('joint', 'people', True))
        self.on(kind, path)
        self.adopt()
        leave = self.leave(kind)
        leave.with_user(self.named).action_approve()
        leave.invalidate_recordset()
        self.assertNotEqual(leave.state, 'validate')
        leave.with_user(self.standin).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')

    # ================================================================== 8
    def test_08_only_tell_them(self):
        kind = self.kind('manager')
        path = self.save('DEMO LP tell the head', [
            {'kind': 'head', 'tell_only': True}, {'kind': 'manager'}])
        compiled = path._lp_definition()['steps']
        self.assertEqual([s['kind'] for s in compiled[:2]],
                         ['notify', 'approve'])
        self.on(kind, path)
        self.adopt()
        leave = self.leave(kind)
        request = self.request(leave)
        told = self.env['biz.approval.outbox'].sudo().search([
            ('request_id', '=', request.id), ('kind', '=', 'notified')])
        self.assertIn(self.head, told.mapped('user_id'))
        self.assertEqual(self.seats(leave)[0], self.boss)
        leave.with_user(self.boss).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')
        with self.subTest('somebody must approve'):
            only = self.fac().save_path(0, {'name': 'DEMO LP told', 'steps': [
                {'kind': 'manager', 'tell_only': True}]})
            self.assertFalse(only['ok'])
            self.assertIn('At least one step must approve', only['message'])
        with self.subTest('a missing person only told adds no HR check'):
            example = self.fac().try_example(kind.id, self.e_nologin.id, 1,
                                             str(self.monday(1)))
            self.assertEqual(example['asked'][0]['state'], 'told')

    # ================================================================== 9
    def test_09_ready_made_routes_unchanged(self):
        """The four ready-made paths compile to exactly what they did."""
        both = self.ready('both')._lp_definition()['steps']
        self.assertEqual(both[1], {
            'key': 's%d' % self.ready('both').step_ids.sorted(
                'sequence')[1].id,
            'kind': 'approve', 'title': 'The HR team',
            'who': {'mode': 'role', 'role': 'hr_lead', 'scope': 'company'},
            'min_amount': 0, 'condition': None})
        self.assertEqual(both[0]['who'], {'mode': 'manager'})
        self.assertEqual(both[0]['kind'], 'approve')

    # ================================================================= 10
    def test_10_page_offers_every_grouping_and_unit(self):
        data = self.fac().get_set_up()
        region = next(g for g in data['groupings']
                      if g['id'] == self.region.id)
        self.assertTrue(region['for_steps'])
        self.assertEqual({u['key'] for u in region['units']},
                         {'unit:%d' % self.north.id,
                          'unit:%d' % self.south.id})
        self.assertTrue(any(g['builtin'] for g in data['groupings']))
        # with groupings switched off: Departments only, no step choice
        self.env['ir.config_parameter'].sudo().set_param(FLAG, '0')
        off = self.fac().get_set_up()['groupings']
        self.assertTrue(all(g['builtin'] and not g['for_steps'] for g in off))
        refused = self.fac().save_path(0, {'name': 'DEMO LP off', 'steps': [
            {'kind': 'hr', 'grouping_id': self.region.id}]})
        self.assertEqual(refused['field'], 'step:0:grouping_id')

    # ================================================================= 11
    def test_11_check_and_finish_names_a_gap(self):
        """A responsibility by grouping where a unit with people has nobody,
        and nobody covers the whole company: said on the lane and in Check
        and finish, before anybody's request stops."""
        kind = self.kind('manager')
        path = self.save('DEMO LP finance by region', [
            {'kind': 'role', 'role_id': self.role_fin.id,
             'grouping_id': self.region.id}])
        self.on(kind, path)
        self.env['biz.approval.responsibility'].sudo().search([
            ('company_id', '=', self.company.id),
            ('role_id', '=', self.role_fin.id)]).write({'active': False})
        self.hold(self.role_fin, self.pay, 'unit:%d' % self.north.id)
        data = self.fac().get_set_up()
        lane = next(p for p in data['paths'] if p['id'] == path.id)
        self.assertTrue(any('South' in w for w in lane['warn']), lane['warn'])
        self.assertIn('role:%d' % path.step_ids.id,
                      {c['key'] for c in data['checks']})

    # ================================================================= 12
    def test_12_words_in_both_languages_and_never_the_brand(self):
        po = {lang: {e.msgid for e in polib.pofile(
            str(ROOT / 'i18n' / ('%s.po' % lang))) if e.msgstr}
              for lang in ('vi_VN', 'id_ID')}
        for word in NEW_WORDS:
            self.assertNotIn('odoo', word.lower())
            for lang, ids in po.items():
                self.assertIn(word, ids, '%s missing in %s' % (word, lang))
