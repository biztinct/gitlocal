# -*- coding: utf-8 -*-
"""GROUPINGS P1 — the handover's numbered test cases 1–12 (13 is the static
contract and the Vietnamese catalogue tests, which run beside these).

The fixture is a group of its own (every other group is put away inside the
test transaction), two companies with five people, and two Form-builder style
fields made in the test (`x_pbfs_zq_crop` a choice, `x_pbfs_zq_site` text),
so nothing depends on which country modules the database carries.
"""
import importlib.util
import os
import re

import psycopg2

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests.common import TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger

from odoo.addons.pb_group.models.pb_grouping import FLAG

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)


def _migration():
    path = os.path.join(HERE, 'migrations', '19.0.2.2.0', 'post-groupings.py')
    spec = importlib.util.spec_from_file_location('pb_group_p1_mig', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@tagged('post_install', '-at_install')
class TestGroupings(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        env['ir.config_parameter'].sudo().set_param(FLAG, '1')
        # One group, ours: the scope is its two companies.
        env['pb.group'].sudo().search([]).write({'active': False})
        Company = env['res.company'].sudo()
        cls.one = Company.create({'name': 'ZQ Grp One'})
        cls.two = Company.create({'name': 'ZQ Grp Two'})
        cls.group = env['pb.group'].sudo().create({
            'name': 'ZQ Grouping group',
            'presentation_currency_id': env.company.currency_id.id,
        })
        env['pb.group.room'].set_members(cls.group.id,
                                         [cls.one.id, cls.two.id])
        # Two Form-builder style fields: real stored columns, state manual.
        model = env['ir.model']._get('hr.employee')
        Fields = env['ir.model.fields'].sudo()
        Fields.create({
            'model_id': model.id, 'name': 'x_pbfs_zq_crop',
            'field_description': 'ZQ Crop line', 'ttype': 'selection',
            'state': 'manual', 'store': True,
            'selection_ids': [(0, 0, {'value': 'opt_1', 'name': 'Rice',
                                      'sequence': 1}),
                              (0, 0, {'value': 'opt_2', 'name': 'Coffee',
                                      'sequence': 2}),
                              (0, 0, {'value': 'opt_3', 'name': 'Tea',
                                      'sequence': 3})],
        })
        Fields.create({
            'model_id': model.id, 'name': 'x_pbfs_zq_site',
            'field_description': 'ZQ Site', 'ttype': 'char',
            'state': 'manual', 'store': True,
        })
        Fields.create({
            'model_id': model.id, 'name': 'x_pbfs_zq_notes',
            'field_description': 'ZQ Notes', 'ttype': 'text',
            'state': 'manual', 'store': True,
        })
        Employee = env['hr.employee'].sudo()
        cls.people = Employee.create([
            {'name': 'ZQ Ana', 'company_id': cls.one.id,
             'x_pbfs_zq_crop': 'opt_1', 'x_pbfs_zq_site': 'Hà Nội'},
            {'name': 'ZQ Binh', 'company_id': cls.one.id,
             'x_pbfs_zq_crop': 'opt_1', 'x_pbfs_zq_site': 'Đà Nẵng'},
            {'name': 'ZQ Chi', 'company_id': cls.one.id,
             'x_pbfs_zq_crop': 'opt_2'},
            {'name': 'ZQ Dewi', 'company_id': cls.two.id,
             'x_pbfs_zq_crop': 'opt_3', 'x_pbfs_zq_site': 'Jakarta'},
            {'name': 'ZQ Eko', 'company_id': cls.two.id},
        ])
        cls.ana, cls.binh, cls.chi, cls.dewi, cls.eko = cls.people
        cls.room = env['pb.group.room']
        cls.Grouping = env['pb.grouping'].sudo()

    # ------------------------------------------------------------- helpers
    def _draft(self, field_name):
        room = self.room.start_grouping(field_name)
        draft = room['grouping_draft']
        self.assertTrue(draft, 'starting a grouping leaves a draft')
        self.assertEqual(draft['field'], field_name)
        return self.Grouping.browse(draft['id']), room

    def _live(self, field_name):
        grouping, _room = self._draft(field_name)
        self.room.publish_grouping(grouping.id)
        self.assertEqual(grouping.state, 'live')
        return grouping

    def _unit_of(self, grouping, key):
        value = grouping.value_ids.filtered(lambda v: v.key == key)
        self.assertEqual(len(value), 1, 'one value row for %s' % key)
        return value.unit_id

    # ------------------------------------------------------------------ 1
    def test_01_the_builtin_exists_once_and_is_protected(self):
        Grouping = self.Grouping.with_context(active_test=False)
        mig = _migration()
        divisions = self.env['pb.division'].sudo().with_context(
            active_test=False).search_count([])
        links = self.env['pb.division.link'].sudo().with_context(
            active_test=False).search_count([])
        mig.migrate(self.env.cr, '19.0.2.1.5')
        mig.migrate(self.env.cr, '19.0.2.1.5')
        Grouping._ensure_builtin()
        builtin = Grouping.search([('kind', '=', 'division')])
        self.assertEqual(len(builtin), 1, 'exactly one built-in grouping')
        self.assertEqual(builtin.state, 'live')
        # the upgrade writes the built-in row and nothing else
        self.assertEqual(self.env['pb.division'].sudo().with_context(
            active_test=False).search_count([]), divisions)
        self.assertEqual(self.env['pb.division.link'].sudo().with_context(
            active_test=False).search_count([]), links)
        with self.assertRaises(UserError):
            builtin.write({'active': False})
        with self.assertRaises(UserError):
            builtin.write({'kind': 'field', 'field_name': 'company_id'})
        with self.assertRaises(UserError):
            builtin.unlink()
        with self.assertRaises(ValidationError):
            Grouping.create({'name': 'ZQ second builtin', 'kind': 'division',
                             'state': 'live'})
        other, _room = self._draft('company_id')
        with self.assertRaises(UserError):
            other.write({'kind': 'division'})
        self.room.rename_grouping(builtin.id, 'ZQ Business lines')
        self.assertEqual(builtin.name, 'ZQ Business lines')
        with self.assertRaises(UserError):
            self.room.archive_grouping(builtin.id)

    # ------------------------------------------------------------------ 2
    def test_02_the_catalogue_lists_present_allowed_fields_only(self):
        catalogue = self.Grouping._field_catalogue()
        names = [row['field'] for row in catalogue]
        Employee = self.env['hr.employee']
        self.assertNotIn('department_id', names,
                         'the built-in grouping is the department one')
        self.assertIn('company_id', names)
        self.assertIn('x_pbfs_zq_crop', names, 'a Form-builder choice field')
        self.assertIn('x_pbfs_zq_site', names, 'a Form-builder text field')
        self.assertNotIn('x_pbfs_zq_notes', names, 'long text is not allowed')
        for row in catalogue:
            field = Employee._fields[row['field']]
            self.assertIn(field.type, ('many2one', 'selection', 'char'))
            self.assertTrue(row['label'] and row['hint'] and row['icon'])
        crop = next(r for r in catalogue if r['field'] == 'x_pbfs_zq_crop')
        self.assertTrue(crop['custom'])
        self.assertEqual(crop['label'], 'ZQ Crop line')
        self.assertFalse(next(r for r in catalogue
                              if r['field'] == 'company_id')['custom'])
        # the built-in order, for the ones this database has
        order = [n for n in ('payroll_country', 'company_id',
                             'work_location_id', 'employee_type', 'job_id')
                 if n in names]
        self.assertEqual(names[:len(order)], order)
        # every icon exists in the shared registry
        with open(os.path.join(ROOT, 'pb_import_kit', 'static', 'src', 'js',
                               'import_icons.js'), encoding='utf-8') as fh:
            kit = fh.read()
        block = re.search(r'export const IC = \{(.*?)\n\};', kit, re.S)
        known = set(re.findall(r"^\s*'?([A-Za-z][\w]*)'?:\s*'",
                               block.group(1), re.M))
        self.assertFalse({r['icon'] for r in catalogue} - known)
        self.assertIn('layers', known)
        self.assertIn('tag', known)

    # ------------------------------------------------------------------ 3
    def test_03_start_grouping_on_company_counts_like_search_count(self):
        grouping, room = self._draft('company_id')
        draft = room['grouping_draft']
        self.assertEqual(draft['state'], 'draft')
        Employee = self.env['hr.employee'].sudo()
        expected = {}
        for company in (self.one, self.two):
            count = Employee.search_count([('company_id', '=', company.id),
                                           ('active', '=', True)])
            if count:
                expected[company.name] = count
        got = {u['name']: u['people'] for u in draft['units']}
        self.assertEqual(got, expected)
        self.assertEqual(len(draft['units']), 2, 'one unit per company')
        self.assertEqual(draft['no_value'], 0)
        fields = {f['field']: f for f in room['grouping_fields']}
        self.assertEqual(fields['x_pbfs_zq_crop']['values'], 3)
        self.assertEqual(fields['x_pbfs_zq_crop']['blank'], 1)
        self.assertFalse(fields['company_id']['taken'], 'a draft takes nothing')
        # re-aiming the draft keeps ONE draft per reader
        self.room.start_grouping('x_pbfs_zq_crop')
        self.assertFalse(grouping.exists() and grouping.field_name
                         == 'company_id')
        drafts = self.Grouping.search([('state', '=', 'draft'),
                                       ('create_uid', '=', self.env.uid)])
        self.assertEqual(len(drafts), 1)
        self.assertEqual(len(drafts.unit_ids), 3)
        with self.assertRaises(UserError):
            self.room.start_grouping('department_id')
        with self.assertRaises(UserError):
            self.room.start_grouping('x_pbfs_zq_notes')

    # ------------------------------------------------------------------ 4
    def test_04_value_keys(self):
        Grouping = self.Grouping
        Employee = self.env['hr.employee']
        company = Employee._fields['company_id']
        crop = Employee._fields['x_pbfs_zq_crop']
        site = Employee._fields['x_pbfs_zq_site']
        self.assertEqual(Grouping._value_key(company, self.one),
                         str(self.one.id))
        self.assertEqual(Grouping._value_key(company, self.one.id),
                         str(self.one.id))
        self.assertEqual(Grouping._value_key(company,
                                             self.env['res.company']), '')
        self.assertEqual(Grouping._value_key(crop, 'opt_2'), 'opt_2')
        self.assertEqual(Grouping._value_key(site, ' Hà Nội '),
                         Grouping._value_key(site, 'HA NOI'))
        self.assertEqual(Grouping._value_key(site, 'Hà Nội'), 'ha noi')
        for empty in (False, '', None):
            self.assertEqual(Grouping._value_key(site, empty), '')
            self.assertEqual(Grouping._value_key(crop, empty), '')
        self.assertEqual(Grouping._value_label(crop, 'opt_2'), 'Coffee')
        # the first spelling seen is the label; a second spelling joins it
        grouping = self._live('x_pbfs_zq_site')
        hanoi = grouping.value_ids.filtered(lambda v: v.key == 'ha noi')
        self.assertEqual(hanoi.label, 'Hà Nội')
        self.env['hr.employee'].sudo().create({
            'name': 'ZQ Fang', 'company_id': self.one.id,
            'x_pbfs_zq_site': 'HA NOI'})
        grouping.sync_units()
        hanoi = grouping.value_ids.filtered(lambda v: v.key == 'ha noi')
        self.assertEqual(len(hanoi), 1)
        self.assertEqual(hanoi.label, 'Hà Nội')
        options = {o['label']: o['people'] for o in grouping.scope_options()}
        self.assertEqual(options['Hà Nội'], 2)

    # ------------------------------------------------------------------ 5
    def test_05_sync_is_idempotent_and_never_deletes(self):
        grouping = self._live('x_pbfs_zq_crop')
        units = grouping.with_context(active_test=False).unit_ids
        values = grouping.value_ids
        self.assertEqual(len(units), 3)
        grouping.sync_units()
        grouping.sync_units()
        self.assertEqual(grouping.with_context(active_test=False).unit_ids,
                         units)
        self.assertEqual(grouping.value_ids, values)
        # a merge survives a sync
        rice = self._unit_of(grouping, 'opt_1')
        coffee = self._unit_of(grouping, 'opt_2')
        self.room.merge_units(grouping.id, [rice.id, coffee.id])
        grouping.sync_units()
        self.assertEqual(self._unit_of(grouping, 'opt_2'), rice)
        # a value nobody has yet appears later and gets a unit of its own
        self.env['ir.model.fields.selection'].sudo().create({
            'field_id': self.env['ir.model.fields']._get(
                'hr.employee', 'x_pbfs_zq_crop').id,
            'value': 'opt_4', 'name': 'Cocoa', 'sequence': 4})
        self.eko.x_pbfs_zq_crop = 'opt_4'
        grouping.sync_units()
        cocoa = self._unit_of(grouping, 'opt_4')
        self.assertEqual(cocoa.name, 'Cocoa')
        self.assertNotIn(cocoa, units)
        # the last person leaving a value deletes nothing
        self.dewi.write({'active': False})
        grouping.sync_units()
        tea = self._unit_of(grouping, 'opt_3')
        self.assertTrue(tea.active)
        self.assertEqual(self._unit_of(grouping, 'opt_1'), rice)

    # ------------------------------------------------------------------ 6
    def test_06_merge_and_split(self):
        grouping = self._live('x_pbfs_zq_crop')
        rice = self._unit_of(grouping, 'opt_1')
        coffee = self._unit_of(grouping, 'opt_2')
        tea = self._unit_of(grouping, 'opt_3')
        with self.assertRaises(UserError):
            self.room.merge_units(grouping.id, [rice.id])
        self.room.merge_units(grouping.id, [rice.id, coffee.id])
        self.assertEqual(coffee.value_ids.ids, [])
        self.assertFalse(coffee.active, 'an emptied unit is archived')
        self.assertTrue(coffee.exists(), 'never deleted')
        self.assertEqual(rice.name, 'Rice + Coffee', 'auto name joins')
        self.assertEqual(set(rice.value_ids.mapped('key')), {'opt_1', 'opt_2'})
        # a unit a person named keeps its name through a merge
        self.room.rename_unit(rice.id, 'ZQ Grains')
        self.room.merge_units(grouping.id, [rice.id, tea.id])
        self.assertEqual(rice.name, 'ZQ Grains')
        self.assertEqual(len(rice.value_ids), 3)
        # split puts every value but the first back in a unit of its own
        self.room.split_unit(rice.id)
        self.assertEqual(rice.value_ids.mapped('key'), ['opt_1'])
        coffee_now = self._unit_of(grouping, 'opt_2')
        tea_now = self._unit_of(grouping, 'opt_3')
        self.assertNotEqual(coffee_now, rice)
        self.assertNotEqual(tea_now, rice)
        self.assertEqual(coffee_now.name, 'Coffee')
        self.assertEqual(tea_now.name, 'Tea')
        self.assertEqual(rice.name, 'ZQ Grains', 'named by hand stays')
        with self.assertRaises(UserError):
            self.room.split_unit(rice.id)
        # units of another grouping cannot be merged in
        other = self._live('company_id')
        foreign = other.unit_ids[:1]
        with self.assertRaises(UserError):
            self.room.merge_units(grouping.id, [rice.id, foreign.id])
        # an auto-named unit is renamed back on a split
        self.room.merge_units(grouping.id, [coffee_now.id, tea_now.id])
        self.assertEqual(coffee_now.name, 'Coffee + Tea')
        self.room.split_unit(coffee_now.id)
        self.assertEqual(coffee_now.name, 'Coffee')

    # ------------------------------------------------------------------ 7
    def test_07_scope_key_for(self):
        grouping = self._live('x_pbfs_zq_crop')
        rice = self._unit_of(grouping, 'opt_1')
        coffee = self._unit_of(grouping, 'opt_2')
        self.assertEqual(grouping.scope_key_for(self.ana), 'unit:%d' % rice.id)
        self.assertEqual(grouping.scope_key_for(self.ana.id),
                         'unit:%d' % rice.id)
        self.assertNotEqual(grouping.scope_key_for(self.chi),
                            grouping.scope_key_for(self.ana))
        self.room.merge_units(grouping.id, [rice.id, coffee.id])
        self.assertEqual(grouping.scope_key_for(self.chi),
                         grouping.scope_key_for(self.ana),
                         'merged values share one key')
        self.assertEqual(grouping.scope_key_for(self.eko), '', 'no value')
        self.assertEqual(grouping.scope_key_for(self.env['hr.employee']), '')
        self.assertEqual(grouping.scope_key_for(False), '')
        self.assertEqual(self.Grouping.unit_label('unit:%d' % rice.id),
                         rice.name)
        self.assertEqual(self.Grouping.unit_label('unit:0'), '')
        self.assertEqual(self.Grouping.unit_label('nonsense'), '')
        # the built-in answers with the division `division_for` gives
        builtin = self.Grouping._ensure_builtin()
        department = self.env['hr.department'].sudo().create(
            {'name': 'ZQ Grp Field', 'company_id': self.one.id})
        division = self.env['pb.division'].sudo().create(
            {'name': 'ZQ Grp Division'})
        self.env['pb.division.link'].sudo().create(
            {'division_id': division.id, 'department_id': department.id,
             'date_from': '2020-01-01'})
        self.binh.department_id = department
        expected = self.env['pb.division'].division_for(department)
        self.assertEqual(expected, division)
        self.assertEqual(builtin.scope_key_for(self.binh),
                         'division:%d' % division.id)
        self.assertEqual(builtin.scope_key_for(self.dewi), '')
        self.assertEqual(self.Grouping.unit_label('division:%d' % division.id),
                         'ZQ Grp Division')
        keys = [o['key'] for o in builtin.scope_options()]
        self.assertIn('division:%d' % division.id, keys)

    # ------------------------------------------------------------------ 8
    def test_08_unit_for_makes_the_unit_for_a_new_value(self):
        grouping = self._live('x_pbfs_zq_site')
        self.ana.x_pbfs_zq_site = 'ZQ Brand new place'
        before = len(grouping.value_ids)
        unit = grouping.unit_for(self.ana)
        self.assertTrue(unit)
        self.assertEqual(unit.name, 'ZQ Brand new place')
        self.assertEqual(len(grouping.value_ids), before + 1)
        self.assertEqual(grouping.unit_for(self.ana), unit)
        self.assertEqual(len(grouping.value_ids), before + 1)
        self.assertFalse(grouping.unit_for(self.eko))
        # the race path: a second writer finds the first one's row
        Value = self.env['pb.grouping.value'].sudo()
        found = grouping._make_value('zq brand new place', 'x')
        self.assertEqual(found.unit_id, unit)
        self.assertEqual(Value.search_count([('grouping_id', '=', grouping.id),
                                             ('key', '=', 'zq brand new place')]),
                         1)

    # ------------------------------------------------------------------ 9
    def test_09_one_live_grouping_per_field(self):
        first = self._live('x_pbfs_zq_crop')
        with self.assertRaises(UserError):
            self.room.start_grouping('x_pbfs_zq_crop')
        second = self.Grouping.create({
            'name': 'ZQ Crop again', 'kind': 'field',
            'field_name': 'x_pbfs_zq_crop', 'state': 'draft'})
        second.sync_units()
        with self.assertRaises(UserError) as caught:
            self.room.publish_grouping(second.id)
        self.assertIn(first.name, str(caught.exception))
        # the model refuses too (its constraint, or the unique index behind it)
        with self.assertRaises(Exception) as refused, \
                mute_logger('odoo.sql_db'), self.env.cr.savepoint():
            second.write({'state': 'live'})
            second.flush_recordset()
        self.assertIsInstance(refused.exception,
                              (ValidationError, psycopg2.IntegrityError))
        # put the first away and the field is free again
        self.room.archive_grouping(first.id)
        self.assertFalse(first.active)
        self.room.publish_grouping(second.id)
        self.assertEqual(second.state, 'live')
        # a field nobody has a value in cannot be published (zero units)
        empty = self.Grouping.create({
            'name': 'ZQ Empty', 'kind': 'field',
            'field_name': 'x_pbfs_zq_site', 'state': 'draft'})
        self.env['hr.employee'].sudo().search(
            [('x_pbfs_zq_site', '!=', False)]).write({'x_pbfs_zq_site': False})
        with self.assertRaises(UserError):
            self.room.publish_grouping(empty.id)

    # ------------------------------------------------------------------ 10
    def test_10_flag_off_changes_nothing_and_refuses(self):
        self.env['ir.config_parameter'].sudo().set_param(FLAG, '0')
        room = self.room.get_room()
        self.assertFalse(room['groupings_on'])
        self.assertEqual(room['groupings'], [])
        self.assertEqual(room['grouping_fields'], [])
        self.assertIsNone(room['grouping_draft'])
        for method, args in (('start_grouping', ['company_id']),
                             ('rename_grouping', [1, 'x']),
                             ('rename_unit', [1, 'x']),
                             ('merge_units', [1, [1, 2]]),
                             ('split_unit', [1]),
                             ('publish_grouping', [1]),
                             ('archive_grouping', [1]),
                             ('discard_grouping_draft', [1]),
                             ('try_grouping_person', [1, 1]),
                             ('grouping_people', ['ZQ'])):
            with self.assertRaises(UserError, msg=method):
                getattr(self.room, method)(*args)
        # the daily job does nothing while the feature is off
        before = self.env['pb.grouping.unit'].sudo().with_context(
            active_test=False).search_count([])
        self.Grouping._cron_sync_units()
        self.assertEqual(self.env['pb.grouping.unit'].sudo().with_context(
            active_test=False).search_count([]), before)
        # an absent flag is off too
        self.env['ir.config_parameter'].sudo().search(
            [('key', '=', FLAG)]).unlink()
        self.assertFalse(self.room.get_room()['groupings_on'])

    # ------------------------------------------------------------------ 11
    def test_11_access(self):
        grouping = self._live('x_pbfs_zq_crop')
        hr_user = new_test_user(self.env, login='zq_grp_hr',
                                groups='base.group_user,hr.group_hr_user',
                                company_ids=[(6, 0, [self.one.id, self.two.id,
                                                     self.env.company.id])])
        plain = new_test_user(self.env, login='zq_grp_plain',
                              groups='base.group_user')
        as_hr = self.room.with_user(hr_user)
        room = as_hr.get_room()
        self.assertTrue(room['allowed'])
        self.assertFalse(room['can_edit'])
        self.assertTrue(room['groupings_on'], 'a reader sees the card')
        for method, args in (('start_grouping', ['company_id']),
                             ('rename_grouping', [grouping.id, 'x']),
                             ('merge_units', [grouping.id, [1, 2]]),
                             ('split_unit', [1]),
                             ('publish_grouping', [grouping.id]),
                             ('archive_grouping', [grouping.id]),
                             ('discard_grouping_draft', [grouping.id])):
            with self.assertRaises(AccessError, msg=method):
                getattr(as_hr, method)(*args)
        # reading through the read gate works for a reader
        answer = as_hr.try_grouping_person(grouping.id, self.ana.id)
        self.assertEqual(answer['employee'], 'ZQ Ana')
        self.assertEqual(answer['unit'], 'Rice')
        people = as_hr.grouping_people('ZQ')
        self.assertTrue(people)
        self.assertLessEqual(len(people), 8)
        self.assertEqual(set(people[0]), {'id', 'name', 'sub'})
        # somebody with no read access gets nothing new and cannot try
        as_plain = self.room.with_user(plain)
        room = as_plain.get_room()
        self.assertFalse(room['allowed'])
        self.assertFalse(room['groupings_on'])
        self.assertEqual(room['groupings'], [])
        with self.assertRaises(AccessError):
            as_plain.try_grouping_person(grouping.id, self.ana.id)
        with self.assertRaises(AccessError):
            as_plain.grouping_people('ZQ')

    # ------------------------------------------------------------------ 12
    def test_12_a_removed_field_never_raises(self):
        gone = self.Grouping.create({
            'name': 'ZQ Gone', 'kind': 'field',
            'field_name': 'x_pbfs_zq_removed', 'state': 'live'})
        self.assertTrue(gone._field_missing())
        gone.sync_units()
        self.assertEqual(gone.scope_key_for(self.ana), '')
        self.assertFalse(gone.unit_for(self.ana))
        self.assertEqual(gone.scope_options(), [])
        room = self.room.get_room()
        row = next(g for g in room['groupings'] if g['id'] == gone.id)
        self.assertTrue(row['field_missing'])
        self.assertEqual(row['units'], [])
        self.assertGreaterEqual(row['no_value'], 5)
        # it can be put away
        self.room.archive_grouping(gone.id)
        self.assertFalse(gone.active)

    # ------------------------------------------------------- the payload
    def test_payload_builtin_first_and_publish_round_trip(self):
        grouping, _room = self._draft('x_pbfs_zq_crop')
        self.room.rename_grouping(grouping.id, 'ZQ Crops')
        room = self.room.publish_grouping(grouping.id)
        self.assertEqual(room['published_id'], grouping.id)
        self.assertIsNone(room['grouping_draft'])
        rows = room['groupings']
        self.assertTrue(rows[0]['main'], 'the built-in comes first')
        mine = next(g for g in rows if g['id'] == grouping.id)
        self.assertEqual(mine['name'], 'ZQ Crops')
        self.assertEqual(mine['field_label'], 'ZQ Crop line')
        self.assertTrue(mine['custom'])
        self.assertEqual(sorted(u['people'] for u in mine['units']), [1, 1, 2])
        self.assertEqual(mine['no_value'], 1)
        self.assertEqual(set(mine['units'][0]),
                         {'id', 'key', 'name', 'people', 'values'})
        fields = {f['field']: f for f in room['grouping_fields']}
        self.assertTrue(fields['x_pbfs_zq_crop']['taken'])
        # discarding a draft deletes it, and only a draft
        draft, _room = self._draft('x_pbfs_zq_site')
        with self.assertRaises(UserError):
            self.room.discard_grouping_draft(grouping.id)
        self.room.discard_grouping_draft(draft.id)
        self.assertFalse(draft.exists())
