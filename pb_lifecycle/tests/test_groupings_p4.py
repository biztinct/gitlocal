# -*- coding: utf-8 -*-
"""GROUPINGS P4 — Workflow Studio's start filter looks at a grouping, the
"division" words give way to "grouping"/"unit", and the switch goes on
(handover §5, cases 1–12; addendum §8 items 1–4).

Fixture: a group holding this company, a Form-builder style choice field
`x_pbfs_demo_zone` (North / South / East) on employees, a live grouping on
it, and three DEMO people: one in North, one in South, one with no zone.
"""
import importlib.util
import json
import os
import re
import uuid

import polib

from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase, tagged

from odoo.addons.pb_group.models.pb_grouping import FLAG
from odoo.addons.pb_lifecycle.models import workflow_definition as D
from odoo.addons.pb_lifecycle.models.workflow_models import internal

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDONS = os.path.dirname(HERE)


@tagged('post_install', '-at_install')
class TestGroupingsP4(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        env['pb.workflow'].sudo().search([('enabled', '=', True)]).write({'enabled': False})
        internal(env['pb.workflow.event'].search([('state', '=', 'pending')])).write({'state': 'excluded'})
        internal(env['pb.workflow.run'].search([('state', 'in', ['running', 'waiting', 'failed'])])).write({'state': 'held'})
        cls.Param = env['ir.config_parameter'].sudo()
        cls.Param.set_param(FLAG, '1')
        cls.company = env.company
        cls.admin = env['res.users'].with_context(no_reset_password=True).create({
            'name': 'DEMO P4 publisher', 'login': 'demo-p4-' + str(uuid.uuid4()),
            'company_id': cls.company.id, 'company_ids': [(6, 0, cls.company.ids)],
            'group_ids': [(6, 0, [env.ref('base.group_system').id,
                                  env.ref('pb_lifecycle.group_workflow_publisher').id])]})
        cls.service = env['pb.workflow.studio'].with_user(cls.admin).with_company(cls.company)
        env['pb.group'].sudo().search([]).write({'active': False})
        cls.group = env['pb.group'].sudo().create({
            'name': 'DEMO P4 group', 'presentation_currency_id': cls.company.currency_id.id})
        cls.room = env['pb.group.room']
        cls.room.set_members(cls.group.id, [cls.company.id])
        env['ir.model.fields'].sudo().create({
            'model_id': env['ir.model']._get('hr.employee').id, 'name': 'x_pbfs_demo_zone',
            'field_description': 'DEMO Zone', 'ttype': 'selection', 'state': 'manual', 'store': True,
            'selection_ids': [(0, 0, {'value': 'opt_1', 'name': 'North', 'sequence': 1}),
                              (0, 0, {'value': 'opt_2', 'name': 'South', 'sequence': 2}),
                              (0, 0, {'value': 'opt_3', 'name': 'East', 'sequence': 3})]})
        Employee = env['hr.employee'].sudo()
        cls.north = Employee.create({'name': 'DEMO P4 North', 'company_id': cls.company.id, 'x_pbfs_demo_zone': 'opt_1'})
        cls.south = Employee.create({'name': 'DEMO P4 South', 'company_id': cls.company.id, 'x_pbfs_demo_zone': 'opt_2'})
        cls.blank = Employee.create({'name': 'DEMO P4 Blank', 'company_id': cls.company.id})
        draft = cls.room.start_grouping('x_pbfs_demo_zone')['grouping_draft']
        cls.room.publish_grouping(draft['id'])
        cls.zone = env['pb.grouping'].sudo().browse(draft['id'])
        cls.field = 'grouping:%d' % cls.zone.id

    # ------------------------------------------------------------- helpers
    def unit_key(self, value_key):
        unit = self.zone.value_ids.filtered(lambda v: v.key == value_key).unit_id
        return 'unit:%d' % unit.id

    def rule(self, op, value):
        return {'field': self.field, 'op': op, 'value': value}

    def scope(self, *rules, match='all'):
        return {'match': match, 'rules': list(rules)}

    def hits(self, scope, records):
        svc = self.service.sudo()
        return [r.id for r in records
                if D.matches(scope, svc._scope_facts(r, scope, svc._facts(r)))]

    def workflow(self, scope, model='hr.employee', trigger='created'):
        row = self.service.create_workflow('DEMO P4 workflow', model, 'Test')
        w = self.env['pb.workflow'].browse(row['id'])
        d = D.fresh('DEMO P4 workflow')
        d['trigger']['kind'] = trigger
        d['scope'] = scope
        d['nodes'].append({'id': 'note', 'type': 'task', 'title': 'DEMO look', 'stage': 0,
                           'owner': {'kind': 'user', 'id': self.admin.id}, 'due': 2})
        d['order'].append('note')
        return w, d

    def codes(self, w, d):
        return {i['code'] for i in self.service._validate(w.sudo(), d)}

    # --------------------------------------------------------------- 1
    def test_01_is_is_not_is_one_of(self):
        people = self.north | self.south | self.blank
        north, south = self.unit_key('opt_1'), self.unit_key('opt_2')
        self.assertEqual(self.hits(self.scope(self.rule('eq', north)), people), self.north.ids)
        self.assertEqual(self.hits(self.scope(self.rule('ne', north)), people), (self.south | self.blank).ids)
        self.assertEqual(self.hits(self.scope(self.rule('in', [north, south])), people),
                         (self.north | self.south).ids)
        self.assertEqual(self.hits(self.scope(self.rule('eq', D.NO_UNIT)), people), self.blank.ids)
        # a record that names nobody: false for "is"/"is one of", true for "is not"
        for op, value, expected in (('eq', north, False), ('in', [north], False), ('ne', north, True)):
            self.assertEqual(D.matches(self.scope(self.rule(op, value)), {self.field: None}), expected, op)
        # the screen's Try it out sends the key as a plain value
        self.assertTrue(D.matches(self.scope(self.rule('eq', north)), {self.field: north}))

    # --------------------------------------------------------------- 2
    def test_02_subject_models(self):
        version = self.north.sudo().version_id
        self.assertTrue(self.service._grouping_subject_ok('hr.version'))
        self.assertEqual(self.service._grouping_employee(version), self.north)
        north = self.unit_key('opt_1')
        self.assertEqual(self.hits(self.scope(self.rule('eq', north)), version | self.south.sudo().version_id),
                         version.ids)
        self.assertTrue(self.service._grouping_subject_ok('biz.approval.generic.request'))
        meta = self.service.metadata('hr.employee')
        self.assertEqual([g['key'] for g in meta['groupings']][-1:], [self.field])
        entry = next(g for g in meta['groupings'] if g['key'] == self.field)
        self.assertEqual(entry['label'], 'DEMO Zone')
        self.assertEqual(entry['options'][-1][0], D.NO_UNIT)
        self.assertEqual(entry['people'][north], 1)
        self.assertEqual(meta['groupings'][0]['group'], 'grouping')
        self.assertTrue(meta['groupings'][0]['key'].startswith(D.GROUPING_PREFIX))
        # a record about nobody does not offer it
        self.assertNotIn('groupings', self.service.metadata('res.partner'))
        self.assertFalse(self.service._grouping_subject_ok('res.partner'))

    # --------------------------------------------------------------- 3
    def test_03_native_domain_widens_and_start_filters(self):
        name = {'field': 'name', 'op': 'eq', 'value': 'x'}
        types = {'name': 'char'}
        g = self.rule('eq', self.unit_key('opt_1'))
        self.assertEqual(D.native_domain(self.scope(g, name), types),
                         D.native_domain(self.scope(name), types))
        self.assertEqual(D.native_domain(self.scope(g, name, match='any'), types), [])
        self.assertEqual(D.native_domain(self.scope(g), types), [])
        nested = self.scope(name, self.scope(g, name, match='any'))
        self.assertEqual(D.native_domain(nested, types), D.native_domain(self.scope(name), types))
        # end to end: a workflow that starts when an employee is created, for North only
        w, d = self.workflow(self.scope(g))
        self.assertFalse(self.codes(w, d) & {'bad_filter', 'grouping_gone', 'grouping_unit_gone'})
        self.service.save_draft(w.id, w.revision, d)
        self.service.publish(w.id, w.revision)
        self.service.activate(w.id, True, acknowledge_existing=True)
        self.assertNotIn(self.field, w.automation_id.filter_domain)
        Employee = self.env['hr.employee'].sudo()
        made = Employee.create({'name': 'DEMO P4 New North', 'company_id': self.company.id, 'x_pbfs_demo_zone': 'opt_1'}) \
            | Employee.create({'name': 'DEMO P4 New South', 'company_id': self.company.id, 'x_pbfs_demo_zone': 'opt_2'})
        events = self.env['pb.workflow.event'].search([('workflow_id', '=', w.id)])
        self.assertEqual(sorted(events.mapped('source_id')), sorted(made.ids))
        for event in events:
            event._process()
        started = events.filtered(lambda e: e.state == 'done')
        self.assertEqual(started.mapped('source_id'), [made[0].id])
        self.assertEqual(events.filtered(lambda e: e.state == 'excluded').mapped('source_id'), [made[1].id])
        self.assertEqual(self.service._scope_summary('hr.employee', d['scope']), 'Records where DEMO Zone is North')

    # --------------------------------------------------------------- 4
    def test_04_definitions_without_groupings_are_unchanged(self):
        """The new code paths are entered only for a grouping term; for every
        other filter `native_domain` takes the original branch (the
        cross-commit byte compare is in the report)."""
        rules = [{'field': 'name', 'op': 'ne', 'value': 'x'},
                 {'field': 'amount', 'op': 'gt', 'value': 3},
                 {'field': 'urgent', 'op': 'eq', 'value': True}]
        types = {'name': 'char', 'amount': 'float', 'urgent': 'boolean'}
        scope = self.scope(rules[0], self.scope(rules[1], rules[2], match='any'))
        self.assertEqual(D.native_domain(scope, types),
                         ['&', '&', ('name', '!=', False), ('name', '!=', 'x'), '|', ('amount', '>', 3), ('urgent', '=', True)])
        facts = {'name': 'y', 'amount': 2, 'urgent': True}
        self.assertIs(self.service._scope_facts(self.north, scope, facts), facts)
        self.assertTrue(D.matches(scope, facts))
        self.assertEqual(self.service._scope_extra_fields('hr.employee', {'scope': scope}), set())

    # --------------------------------------------------------------- 5
    def test_05_merged_away_unit_is_flagged_never_everyone(self):
        north, south = self.unit_key('opt_1'), self.unit_key('opt_2')
        w, d = self.workflow(self.scope(self.rule('ne', north)))
        self.room.merge_units(self.zone.id, [int(south.split(':')[1]), int(north.split(':')[1])])
        self.assertIn('grouping_unit_gone', self.codes(w, d))
        self.assertIn('a unit that no longer exists', self.service._scope_summary('hr.employee', d['scope']))
        people = self.north | self.south | self.blank
        self.assertEqual(self.hits(d['scope'], people), [], 'never a silent match-all')
        self.assertEqual(self.hits(self.scope(self.rule('eq', north)), people), [])
        # a unit of ANOTHER grouping is refused too
        other = self.env['pb.grouping'].sudo().search([('kind', '=', 'division')], limit=1)
        if other:
            bad = self.scope({'field': 'grouping:%d' % other.id, 'op': 'eq', 'value': south})
            self.assertIn('grouping_unit_gone', self.codes(*self.workflow(bad)))

    # --------------------------------------------------------------- 6
    def test_06_put_away_refused_while_a_workflow_uses_it(self):
        w, d = self.workflow(self.scope(self.rule('eq', self.unit_key('opt_1'))))
        self.service.save_draft(w.id, w.revision, d)
        with self.assertRaises(UserError) as caught:
            self.room.archive_grouping(self.zone.id)
        self.assertIn('Workflows: DEMO P4 workflow', str(caught.exception))
        d['scope'] = self.scope()
        self.service.save_draft(w.id, w.revision, d)
        self.room.archive_grouping(self.zone.id)
        self.assertFalse(self.zone.active)
        # a put-away grouping in a filter: flagged, false for every comparison
        d['scope'] = self.scope(self.rule('ne', self.unit_key('opt_1')))
        self.assertIn('grouping_gone', self.codes(w, d))
        self.assertEqual(self.hits(d['scope'], self.north | self.south | self.blank), [])

    # --------------------------------------------------------------- 7
    def test_07_switched_off_offers_nothing(self):
        on = self.service.metadata('hr.employee')
        self.Param.set_param(FLAG, '0')
        off = self.service.metadata('hr.employee')
        self.assertNotIn('groupings', off)
        self.assertEqual(off['fields'], on['fields'])
        self.assertFalse([f for f in off['fields'] if f['key'].startswith(D.GROUPING_PREFIX)])
        # a workflow that already has such a filter still shows it by name (only that one)
        w, d = self.workflow(self.scope(self.rule('eq', self.unit_key('opt_1'))))
        self.service.save_draft(w.id, w.revision, d)
        mine = self.service.metadata('hr.employee', workflow_id=w.id)
        self.assertEqual([g['key'] for g in mine['groupings']], [self.field])
        self.assertEqual(mine['fields'], on['fields'])
        # a workflow published while on keeps filtering (runtime ignores the switch)
        self.assertEqual(self.hits(self.scope(self.rule('eq', self.unit_key('opt_1'))), self.north | self.south),
                         self.north.ids)
        # a filter on a grouping is accepted only where it was offered: not on a record about nobody
        w, d = self.workflow(self.scope(self.rule('eq', self.unit_key('opt_1'))), model='res.partner')
        self.assertIn('bad_filter', self.codes(w, d))

    # --------------------------------------------------------------- 8
    def _division_texts_outside_off_branch(self, path):
        from lxml import etree
        tree = etree.parse(path)
        bad = []

        def off_branch(el):
            while el is not None:
                if 't-else' in el.attrib:
                    prev = el.getprevious()
                    if prev is not None and 'groupingsOn' in prev.get('t-if', '') \
                            and not prev.get('t-if', '').startswith('!'):
                        return True
                el = el.getparent()
            return False
        for el in tree.iter():
            if not isinstance(el.tag, str):
                continue
            # (lxml hands out a new string on every read: pair them by place)
            for text, owner in ((el.text, el), (el.tail, el.getparent())):
                if text and re.search(r'(?i)\bdivisions?\b', text) and not off_branch(owner):
                    bad.append(text.strip()[:60])
        return bad

    def test_08_no_division_word_when_on(self):
        self.assertEqual(self._division_texts_outside_off_branch(
            os.path.join(ADDONS, 'pb_group', 'static', 'src', 'xml', 'group_room.xml')), [])
        for rel in ('pb_approval_config/static/src/xml/people.xml', 'pb_approval_config/static/src/xml/builder.xml',
                    'pb_approval_config/static/src/xml/matrix_room.xml'):
            self.assertEqual(self._division_texts_outside_off_branch(os.path.join(ADDONS, rel)), [], rel)
        here = os.path.join(HERE, 'static', 'workflow')
        for name in os.listdir(here):
            if name.endswith('.js'):
                text = open(os.path.join(here, name), encoding='utf-8').read()
                self.assertFalse(re.findall(r"_t\('[^']*[Dd]ivision", text), name)
        # server words with the switch on
        room = self.env['pb.group.room']
        kinds = {k['key']: k['label'] for k in room._visibility_kinds()} if hasattr(room, '_visibility_kinds') else {}
        if kinds:
            self.assertEqual(kinds.get('division'), 'One unit')
        builtin = self.env['pb.grouping'].sudo().search([('kind', '=', 'division')], limit=1)
        if builtin:
            levels = self.env['pb.approval.matrix']._approval_scope_options(None, self.company)
            for level in levels:
                self.assertNotIn('Division', level.get('label', ''))

    # --------------------------------------------------------------- 9
    def test_09_migration_switches_on_once(self):
        from odoo.addons.pb_group.hooks import switch_on_groupings
        Param = self.Param
        Param.search([('key', '=', FLAG)]).unlink()
        self.assertTrue(switch_on_groupings(self.env))
        self.assertEqual(Param.get_param(FLAG), '1')
        self.assertFalse(switch_on_groupings(self.env), 'a second run changes nothing')
        Param.set_param(FLAG, '0')
        path = os.path.join(ADDONS, 'pb_group', 'migrations', '19.0.2.5.0', 'post-switch-on.py')
        spec = importlib.util.spec_from_file_location('pb_group_p4_switch_on', path)
        mig = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mig)
        mig.migrate(self.env.cr, '19.0.2.4.0')
        self.assertEqual(Param.get_param(FLAG), '0', 'an explicit 0 is kept')
        Param.search([('key', '=', FLAG)]).unlink()
        mig.migrate(self.env.cr, '19.0.2.4.0')
        self.assertEqual(Param.get_param(FLAG), '1')

    # -------------------------------------------------------------- 10
    def test_10_translations_present(self):
        wanted = {
            'pb_lifecycle': (('vi_VN.po', 'id_ID.po'), [
                ('python', 'Where the person sits', 'javascript'),
                ('python', 'This record', 'javascript'),
                ('python', '%(n)s of %(total)s people match today.', 'javascript'),
                ('python', 'A filter names a unit that no longer exists. Choose another unit.', 'python'),
                ('python', 'a unit that no longer exists', 'python'),
                ('python', 'Workflows: %s', 'python'),
                ('python', "the %(role)s for the person's %(grouping)s", 'python'),
                ('python', '%(role)s · by %(grouping)s', 'python'),
            ]),
            'pb_group': (('pb_group.pot', 'vi_VN.po'), [
                ('', 'Not in a unit', 'javascript'), ('', 'Add a unit', 'javascript'),
                ('', 'Units we can make from your departments', 'javascript'),
                ('', 'You are seeing the %(what)s unit only.', 'python'),
                ('', 'Groupings', 'javascript'),
            ]),
            'pb_approval_config': (('pb_approval_config.pot', 'vi_VN.po', 'id_ID.po'), [
                ('', 'That grouping was put away. Choose another.', 'python'),
                ('', 'Groupings are not switched on, so this step cannot look at one. Choose another way.', 'python'),
                ('', 'Nobody works here yet.', 'javascript'),
            ]),
        }
        for module, (files, rows) in wanted.items():
            for name in files:
                po = polib.pofile(os.path.join(ADDONS, module, 'i18n', name))
                ids = {e.msgid for e in po}
                self.assertNotIn('Nobody works here yet', ids, 'one msgid, not two')
                for _kind, msgid, marker in rows:
                    entry = po.find(msgid)
                    self.assertTrue(entry, '%s %s %s' % (module, name, msgid))
                    self.assertIn('module: %s' % module, entry.comment)
                    self.assertIn('odoo-%s' % marker, entry.comment, msgid)
                    self.assertTrue(entry.occurrences, msgid)
                    if not name.endswith('.pot'):
                        self.assertTrue(entry.msgstr, '%s %s' % (name, msgid))
                        self.assertNotRegex(entry.msgstr, r'(?i)odoo')
        from odoo.addons.pb_lifecycle.controllers import workbench_words as WW
        vi = WW.workbench_words('vi_VN')
        if vi:
            self.assertIn('Where the person sits', vi)
            self.assertIn('%(n)s of %(total)s people match today.', vi)

    # ------------------------------------------------- addendum 1 and 2
    def test_11_route_words_and_reader_names(self):
        from odoo.addons.biz_approval_workflow.models import definition as AD
        from odoo.addons.pb_lifecycle.models import workflow_route_words as RW
        step = {'key': 's1', 'kind': 'approve', 'who': {'mode': 'role', 'role': 'budget',
                                                         'scope': 'grouping', 'grouping': self.zone.id}}
        definition = {'steps': [step]}
        engine = self.env['biz.approval.engine'].sudo()
        roles, names = engine._naming(definition)
        groups = engine._grouping_names(definition)
        self.assertEqual(RW.route_words(self.env, definition, roles, names, groups),
                         AD.route_labels(definition, roles, names, grouping_names=groups))
        self.assertEqual(RW.sentence_words(self.env, definition, roles, names, grouping_names=groups),
                         AD.sentence(definition, roles, names, grouping_names=groups))
        words = engine.with_context(_pb_wf_route_model='hr.leave').summary(definition)
        self.assertIn("for the person's DEMO Zone", words)
        self.assertNotIn('for this area', ' '.join(
            engine.with_context(_pb_wf_route_model='hr.leave').route_labels(definition)))
        # a grouping still named after its field reads in the reader's language
        lang = self.env['res.lang']._lang_get('vi_VN')
        country = self.env['pb.grouping'].sudo().new({'name': 'Country of work', 'kind': 'field',
                                                        'field_name': 'payroll_country'})
        if lang and 'payroll_country' in self.env['hr.employee']._fields:
            vi = country.with_context(lang='vi_VN')
            self.assertNotEqual(vi._display_name_for_screen(), 'Country of work')
            self.assertEqual(vi._route_phrase(), vi._display_name_for_screen()[:1].lower()
                             + vi._display_name_for_screen()[1:])
        typed = self.env['pb.grouping'].sudo().new({'name': 'DEMO Typed', 'kind': 'field',
                                                      'field_name': 'payroll_country'})
        self.assertEqual(typed.with_context(lang='vi_VN')._display_name_for_screen(), 'DEMO Typed')

    # ------------------------------------------------------- addendum 3
    def test_12_route_messages_in_the_readers_language(self):
        from odoo.addons.pb_approval_config.models.matrix_facade import _route_words
        issues = [{'code': 'unknown_grouping', 'message': 'That grouping was put away. Choose another.'},
                  {'code': 'no_steps', 'message': 'Add a step.'}]
        self.assertEqual(_route_words(self.env, issues), issues)
        if self.env['res.lang']._lang_get('vi_VN'):
            vi = _route_words(self.env(context=dict(self.env.context, lang='vi_VN')), issues)
            self.assertNotEqual(vi[0]['message'], issues[0]['message'])
            self.assertEqual(vi[1], issues[1])
