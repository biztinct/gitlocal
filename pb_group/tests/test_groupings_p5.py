# -*- coding: utf-8 -*-
"""GROUPINGS P5 — "Another field": the handover's numbered cases 1–7 and 9
(8 is the three existing suites compared with the base commit; 10 is the
browser walk — both in `GROUPINGS_P5_REPORT.md`).

The fixture is a group of its own with two companies and five people, as in
`test_groupings.py`, plus custom fields made in the test whose names do NOT
start with `x_pbfs_` (so they are "other" fields, not Form-builder tiles):
`x_zq_band` (a choice), `x_zq_post` (text) and `x_zq_tier` (a choice only
system administrators may read in test 2).
"""
import os
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests.common import TransactionCase, new_test_user, tagged

from odoo.addons.pb_group.models import pb_grouping as grouping_module
from odoo.addons.pb_group.models.pb_grouping import FLAG, other_field_denied

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: Every user-visible string P5 added (case 9).
P5_STRINGS = {
    'odoo-python': [
        "Another employee field",
        "A choice list",
        "A link to another record",
        "Short text",
    ],
    'odoo-javascript': [
        "Another field",
        "Any other field on the employee record",
        "Find a field",
        "No field matches. You can add your own in Form builder.",
        "Counting…",
        "This would make %(count)s units. That is a lot to name people for.",
        "Nearly everyone has a different value, so this would not group people.",
        "Nobody has a value in this field yet.",
        "Pick a field from the list first.",
        "For example: %(values)s",
    ],
}


@tagged('post_install', '-at_install')
class TestGroupingsOtherField(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        env['ir.config_parameter'].sudo().set_param(FLAG, '1')
        env['pb.group'].sudo().search([]).write({'active': False})
        Company = env['res.company'].sudo()
        cls.one = Company.create({'name': 'ZQ P5 One'})
        cls.two = Company.create({'name': 'ZQ P5 Two'})
        cls.group = env['pb.group'].sudo().create({
            'name': 'ZQ P5 group',
            'presentation_currency_id': env.company.currency_id.id,
        })
        env['pb.group.room'].set_members(cls.group.id,
                                         [cls.one.id, cls.two.id])
        model = env['ir.model']._get('hr.employee')
        Fields = env['ir.model.fields'].sudo()
        cls.band_field = Fields.create({
            'model_id': model.id, 'name': 'x_zq_band',
            'field_description': 'ZQ Band', 'ttype': 'selection',
            'state': 'manual', 'store': True,
            'selection_ids': [(0, 0, {'value': 'a', 'name': 'Alpha',
                                      'sequence': 1}),
                              (0, 0, {'value': 'b', 'name': 'Bravo',
                                      'sequence': 2}),
                              (0, 0, {'value': 'c', 'name': 'Charlie',
                                      'sequence': 3})],
        })
        Fields.create({
            'model_id': model.id, 'name': 'x_zq_post',
            'field_description': 'ZQ Post', 'ttype': 'char',
            'state': 'manual', 'store': True,
        })
        # Restricted to system administrators in test 2 (a custom field's
        # `groups` is not implemented by the platform, so the test sets the
        # field object's attribute while it runs).
        Fields.create({
            'model_id': model.id, 'name': 'x_zq_tier',
            'field_description': 'ZQ Tier', 'ttype': 'selection',
            'state': 'manual', 'store': True,
            'selection_ids': [(0, 0, {'value': 'x', 'name': 'X',
                                      'sequence': 1})],
        })
        # A Form-builder field keeps its tile and is never in the list.
        Fields.create({
            'model_id': model.id, 'name': 'x_pbfs_zq_p5tile',
            'field_description': 'ZQ Tile field', 'ttype': 'char',
            'state': 'manual', 'store': True,
        })
        Employee = env['hr.employee'].sudo()
        cls.people = Employee.create([
            {'name': 'ZQ P5 Ana', 'company_id': cls.one.id,
             'x_zq_band': 'a', 'x_zq_post': 'North'},
            {'name': 'ZQ P5 Binh', 'company_id': cls.one.id,
             'x_zq_band': 'a', 'x_zq_post': 'North'},
            {'name': 'ZQ P5 Chi', 'company_id': cls.one.id,
             'x_zq_band': 'b'},
            {'name': 'ZQ P5 Dewi', 'company_id': cls.two.id,
             'x_zq_band': 'c', 'x_zq_post': 'South'},
            {'name': 'ZQ P5 Eko', 'company_id': cls.two.id},
        ])
        cls.ana, cls.binh, cls.chi, cls.dewi, cls.eko = cls.people
        cls.ana.parent_id = cls.dewi
        cls.binh.parent_id = cls.dewi
        cls.room = env['pb.group.room']
        cls.Grouping = env['pb.grouping'].sudo()
        cls.group_admin = new_test_user(
            env, login='zq_p5_group_admin',
            groups='base.group_user,pb_group.group_group_admin',
            company_ids=[(6, 0, [cls.one.id, cls.two.id, env.company.id])])

    # ------------------------------------------------------------- helpers
    def _names(self, env=None):
        Grouping = (env or self.env)['pb.grouping']
        return [row['field'] for row in Grouping._other_fields()]

    # ------------------------------------------------------------------ 1
    def test_01_the_list_leaves_out_tiles_and_every_deny_family(self):
        names = self._names()
        Employee = self.env['hr.employee']
        tiles = {'payroll_country', 'company_id', 'work_location_id',
                 'employee_type', 'job_id', 'department_id'}
        self.assertFalse(tiles & set(names), 'the five tiles and departments')
        self.assertFalse([n for n in names if n.startswith('x_pbfs_')],
                         'Form-builder fields keep their own tile')
        # in: a choice and a link
        self.assertIn('x_zq_band', names, 'a choice field')
        self.assertIn('parent_id', names, 'a link (Manager)')
        self.assertIn('x_zq_post', names, 'a short text field')
        # only allowed types, each a real column
        for name in names:
            field = Employee._fields[name]
            self.assertIn(field.type, ('many2one', 'selection', 'char'))
            self.assertTrue(grouping_module._real_column(field), name)
        # named examples of every deny family that this database carries
        families = {
            'bookkeeping': ['create_uid', 'write_uid', 'user_id',
                            'work_contact_id', 'resource_id',
                            'resource_calendar_id', 'message_main_attachment_id',
                            'lang', 'tz', 'version_id', 'current_version_id',
                            'contract_template_id', 'last_attendance_id',
                            'hr_presence_state_display'],
            'identifiers and names': ['name', 'legal_name', 'barcode', 'pin',
                                      'identification_id', 'passport_id',
                                      'ssnid', 'permit_no', 'visa_no',
                                      'employee_id'],
            'contact and private': ['private_email', 'private_phone',
                                    'work_email', 'work_phone', 'mobile_phone',
                                    'private_street', 'private_city',
                                    'private_country_id', 'private_state_id',
                                    'emergency_contact', 'emergency_phone',
                                    'spouse_complete_name', 'place_of_birth',
                                    'country_of_birth', 'country_id', 'sex',
                                    'marital', 'certificate', 'study_field',
                                    'study_school', 'distance_home_work_unit',
                                    'private_car_plate', 'address_id'],
            'money': ['bank_account_id', 'account_number', 'bank_name'],
            'judgements': ['departure_reason_id'],
            'accounts': ['hr_responsible_id', 'leave_manager_id',
                         'expense_manager_id', 'attendance_manager_id'],
        }
        present = 0
        for family, examples in families.items():
            for name in examples:
                if name in Employee._fields:
                    present += 1
                    self.assertNotIn(name, names, '%s: %s' % (family, name))
        self.assertGreater(present, 20, 'the examples exist in this database')

    def test_01b_the_deny_rule_by_words_models_and_label(self):
        denied = [
            ('pb_in_pan_number', 'char', 'India PAN', ''),
            ('pb_npwp_number', 'char', 'Indonesia NPWP number', ''),
            ('vietnam_tax_code', 'char', 'Vietnam Tax Code', ''),
            ('vietnam_citizen_id', 'char', 'Citizen ID Number', ''),
            ('pb_bpjs_health_number', 'char', 'BPJS health member number', ''),
            ('pb_religion', 'char', 'Religion', ''),
            ('pb_blood_type', 'char', 'Blood type', ''),
            ('female_excluding_pregnant', 'char', 'Female Excluding Pregnant', ''),
            ('trade_union_participation', 'char', 'Trade Union Participation', ''),
            ('pb_sg_shg_fund', 'selection', 'Singapore self-help group fund', ''),
            ('pb_sg_pr_plan', 'selection', 'Singapore PR contribution rates', ''),
            ('vn_si_enrollment_status', 'selection', 'SI Enrollment Status', ''),
            ('pb_id_ptkp_status', 'selection', 'Indonesia PTKP status', ''),
            ('vietnam_district', 'char', 'District', ''),
            ('pb_performance_rating', 'selection', 'Performance Rating', ''),
            ('pb_rehire', 'selection', 'Would rehire', ''),
            ('vietnam_university_name', 'char', 'University/School Name', ''),
            ('pb_zoho_status', 'char', 'Status in the connected system', ''),
            ('pb_paid_by_rung', 'char', 'How that was worked out', ''),
            ('monday_location_id', 'many2one', 'Monday', 'hr.work.location'),
            ('hrbp_user_id', 'many2one', 'HR business partner', 'res.users'),
            ('pb_person_id', 'many2one', 'Person', 'pb.person'),
            ('x_zq_odd', 'selection', 'Odoo plan', ''),
            ('x_zq_note', 'text', 'Team', ''),
            ('x_zq_when', 'date', 'Team', ''),
        ]
        for name, ftype, label, comodel in denied:
            self.assertTrue(other_field_denied(name, ftype, label, comodel),
                            name)
        allowed = [
            ('parent_id', 'many2one', 'Manager', 'hr.employee'),
            ('coach_id', 'many2one', 'Coach', 'hr.employee'),
            ('division', 'char', 'Division', ''),
            ('pb_leave_policy_id', 'many2one', 'Absence policy family',
             'pb.leave.policy.edition'),
            ('contract_type_id', 'many2one', 'Contract Type',
             'hr.contract.type'),
            ('vn_work_region', 'selection', 'Work Region', ''),
            # whole words: "company" holds "pan", "shipping" holds "pin"
            ('x_zq_company_shipping', 'char', 'Company shipping zone', ''),
        ]
        for name, ftype, label, comodel in allowed:
            self.assertFalse(other_field_denied(name, ftype, label, comodel),
                             name)

    # ------------------------------------------------------------------ 2
    def test_02_a_field_the_reader_may_not_read_is_not_offered(self):
        field = self.env['hr.employee']._fields['x_zq_tier']
        with patch.object(field, 'groups', 'base.group_system'):
            self._check_restricted()

    def _check_restricted(self):
        self.assertIn('x_zq_tier', self._names(), 'the system admin sees it')
        as_admin = self.env(user=self.group_admin)
        self.assertNotIn('x_zq_tier', self._names(as_admin))
        self.assertIn('x_zq_band', self._names(as_admin))
        room = self.room.with_user(self.group_admin)
        listed = [f['field'] for f in room.get_room()['grouping_other_fields']]
        self.assertNotIn('x_zq_tier', listed)
        self.assertIn('x_zq_band', listed)
        with self.assertRaises(UserError):
            room.start_grouping('x_zq_tier')
        with self.assertRaises(UserError):
            room.grouping_field_peek('x_zq_tier')

    # ------------------------------------------------------------------ 3
    def test_03_peek_counts_and_refuses(self):
        peek = self.room.grouping_field_peek('x_zq_band')
        self.assertEqual(peek['field'], 'x_zq_band')
        self.assertEqual(peek['values'], 3)
        self.assertEqual(peek['blank'], 1)
        self.assertEqual(peek['people'], 5)
        self.assertEqual(peek['sample'][0], 'Alpha', 'largest value first')
        self.assertEqual(set(peek['sample']), {'Alpha', 'Bravo', 'Charlie'})
        self.assertFalse(peek['many'])
        self.assertFalse(peek['scattered'])
        # a link: labels only, never an employee record
        manager = self.room.grouping_field_peek('parent_id')
        self.assertEqual(manager['values'], 1)
        self.assertEqual(manager['sample'], ['ZQ P5 Dewi'])
        self.assertEqual(set(manager), {'field', 'values', 'blank', 'people',
                                        'sample', 'many', 'scattered'})
        # a tile can be peeked too (same gate as start_grouping)
        self.assertEqual(self.room.grouping_field_peek('company_id')['values'], 2)
        for bad in ('private_email', 'barcode', 'name', 'department_id',
                    'x_zq_nothing', '', 'create_uid'):
            with self.assertRaises(UserError, msg=bad):
                self.room.grouping_field_peek(bad)
        hr_user = new_test_user(self.env, login='zq_p5_hr',
                                groups='base.group_user,hr.group_hr_user')
        with self.assertRaises(AccessError):
            self.room.with_user(hr_user).grouping_field_peek('x_zq_band')
        # switched off: refused in plain words
        self.env['ir.config_parameter'].sudo().set_param(FLAG, '0')
        with self.assertRaises(UserError):
            self.room.grouping_field_peek('x_zq_band')

    def test_03b_peek_guidance(self):
        Employee = self.env['hr.employee'].sudo()
        Employee.create([{'name': 'ZQ P5 Post %02d' % n,
                          'company_id': self.one.id,
                          'x_zq_post': 'ZQ post %02d' % n}
                         for n in range(52)])
        peek = self.room.grouping_field_peek('x_zq_post')
        self.assertGreater(peek['values'], 50)
        self.assertTrue(peek['many'], 'more than 50 units')
        self.assertTrue(peek['scattered'], 'nearly everyone differs')
        self.assertEqual(len(peek['sample']), 6)
        self.assertFalse(self.room.grouping_field_peek('x_zq_band')['scattered'],
                         'a choice field is never "scattered"')

    # ------------------------------------------------------------------ 4
    def test_04_an_other_field_grouping_works_end_to_end(self):
        room = self.room.start_grouping('x_zq_band')
        draft = room['grouping_draft']
        self.assertEqual(draft['field'], 'x_zq_band')
        self.assertEqual(draft['state'], 'draft')
        self.assertTrue(draft['other'])
        self.assertEqual(draft['field_label'], 'ZQ Band')
        self.assertEqual(draft['name'], 'ZQ Band')
        self.assertEqual(sorted(u['name'] for u in draft['units']),
                         ['Alpha', 'Bravo', 'Charlie'])
        self.assertEqual(draft['no_value'], 1)
        grouping = self.Grouping.browse(draft['id'])
        room = self.room.publish_grouping(grouping.id)
        self.assertEqual(grouping.state, 'live')
        listed = {f['field']: f for f in room['grouping_other_fields']}
        self.assertTrue(listed['x_zq_band']['taken'], 'Already a grouping')
        with self.assertRaises(UserError):
            self.room.start_grouping('x_zq_band')
        alpha = grouping.value_ids.filtered(lambda v: v.key == 'a').unit_id
        self.assertEqual(grouping.scope_key_for(self.ana), 'unit:%d' % alpha.id)
        self.assertEqual(grouping.scope_key_for(self.binh), 'unit:%d' % alpha.id)
        self.assertEqual(grouping.scope_key_for(self.eko), '')
        answer = self.room.try_grouping_person(grouping.id, self.ana.id)
        self.assertEqual(answer, {'employee': 'ZQ P5 Ana', 'unit': 'Alpha'})
        options = {o['label']: o['people'] for o in grouping.scope_options()}
        self.assertEqual(options, {'Alpha': 2, 'Bravo': 1, 'Charlie': 1})
        # a link field works the same way
        room = self.room.start_grouping('parent_id')
        units = room['grouping_draft']['units']
        self.assertEqual([(u['name'], u['people']) for u in units],
                         [('ZQ P5 Dewi', 2)])
        # a field that later lands on the deny list follows the "removed"
        # path: no crash, nobody placed, it can be put away
        with patch.object(grouping_module, 'other_field_denied',
                          lambda *a, **k: True):
            self.assertTrue(grouping._field_missing())
            self.assertEqual(grouping.scope_key_for(self.ana), '')
            row = next(g for g in self.room.get_room()['groupings']
                       if g['id'] == grouping.id)
            self.assertTrue(row['field_missing'])
            self.assertEqual(row['field_label'], '')
            self.room.archive_grouping(grouping.id)
        self.assertFalse(grouping.active)

    # ------------------------------------------------------------------ 5
    def test_05_a_denied_field_is_refused_in_plain_words(self):
        for bad in ('private_email', 'name', 'barcode', 'user_id',
                    'create_uid', 'x_zq_nothing'):
            with self.assertRaises(UserError, msg=bad) as caught:
                self.room.start_grouping(bad)
            self.assertEqual(str(caught.exception),
                             'Pick one of the fields on the list.')
        self.assertFalse(self.Grouping.search(
            [('field_name', 'in', ['private_email', 'name', 'barcode'])]))

    # ------------------------------------------------------------------ 6
    def test_06_labels_in_the_readers_language(self):
        self.env['res.lang']._activate_lang('vi_VN')
        self.band_field.update_field_translations(
            'field_description', {'vi_VN': 'ZQ Dải'})
        self.env.registry.clear_cache('stable')
        Grouping = self.env['pb.grouping']
        en = Grouping.with_context(lang='en_US')._other_entry('x_zq_band')
        vi = Grouping.with_context(lang='vi_VN')._other_entry('x_zq_band')
        self.assertEqual(en['label'], 'ZQ Band')
        self.assertEqual(vi['label'], 'ZQ Dải')
        self.assertEqual(vi['type_hint'], Grouping.with_context(
            lang='vi_VN')._type_hint('selection'))
        vi_list = {f['field']: f for f in Grouping.with_context(
            lang='vi_VN')._other_fields()}
        self.assertEqual(vi_list['x_zq_band']['label'], 'ZQ Dải')
        # GQ19: made in English, read in Vietnamese while the name is the
        # field's own label; a typed name is kept
        room = self.room.with_context(lang='en_US').start_grouping('x_zq_band')
        grouping = self.Grouping.browse(room['grouping_draft']['id'])
        self.assertEqual(grouping.name, 'ZQ Band')
        self.assertEqual(grouping.with_context(
            lang='vi_VN')._display_name_for_screen(), 'ZQ Dải')
        self.assertEqual(grouping.with_context(lang='vi_VN')._route_phrase(),
                         'ZQ Dải')
        self.room.rename_grouping(grouping.id, 'ZQ Bands we use')
        self.assertEqual(grouping.with_context(
            lang='vi_VN')._display_name_for_screen(), 'ZQ Bands we use')

    # ------------------------------------------------------------------ 7
    def test_07_opening_the_room_counts_no_other_field(self):
        self.room.publish_grouping(
            self.room.start_grouping('company_id')['grouping_draft']['id'])
        counted = []
        Model = type(self.env['pb.grouping'])
        original = Model._value_counts_for

        def spy(model, field_name):
            counted.append(field_name)
            return original(model, field_name)

        with patch.object(Model, '_value_counts_for', spy):
            room = self.room.get_room()
        others = {f['field'] for f in room['grouping_other_fields']}
        self.assertTrue(others, 'the list is in the payload')
        for row in room['grouping_other_fields']:
            self.assertEqual(set(row), {'field', 'label', 'type_hint',
                                        'taken'})
        self.assertTrue(counted, 'the tiles are still counted')
        self.assertFalse(others & set(counted),
                         'no "other" field is counted on open: %s'
                         % sorted(others & set(counted)))
        tiles = {f['field'] for f in room['grouping_fields']}
        self.assertLessEqual(set(counted), tiles | {'company_id'})

    # ------------------------------------------------------------------ 9
    def test_09_every_new_string_is_in_both_catalogues(self):
        import polib
        pot = polib.pofile(os.path.join(HERE, 'i18n', 'pb_group.pot'))
        vi = polib.pofile(os.path.join(HERE, 'i18n', 'vi_VN.po'))
        pot_ids = {e.msgid: e for e in pot}
        vi_ids = {e.msgid: e for e in vi if not e.obsolete}
        missing = []
        for kind, strings in P5_STRINGS.items():
            for msgid in strings:
                for name, catalogue in (('pot', pot_ids), ('vi', vi_ids)):
                    entry = catalogue.get(msgid)
                    if entry is None:
                        missing.append('%s: %s' % (name, msgid))
                        continue
                    comment = entry.comment or ''
                    if 'module: pb_group' not in comment \
                            or kind not in comment:
                        missing.append('%s markers: %s' % (name, msgid))
                    if not entry.occurrences:
                        missing.append('%s occurrence: %s' % (name, msgid))
                vi_entry = vi_ids.get(msgid)
                if vi_entry is not None:
                    if not vi_entry.msgstr:
                        missing.append('vi untranslated: %s' % msgid)
                    if 'odoo' in vi_entry.msgstr.lower():
                        missing.append('vi says Odoo: %s' % msgid)
        self.assertFalse(missing, '\n'.join(missing))
        for strings in P5_STRINGS.values():
            for msgid in strings:
                self.assertNotIn('odoo', msgid.lower())
