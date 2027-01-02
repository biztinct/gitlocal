# -*- coding: utf-8 -*-
"""GROUPINGS P3 — a route step looks at one grouping (handover §5, 1–12).

"The Budget holder for the person's DEMO region": the step is stored as
``who = {'mode': 'role', 'role': 'budget', 'scope': 'grouping', 'grouping':
<id>}``, the engine finds the person's unit through the registered provider,
looks for the unit's own holder and then ALWAYS for the whole-company one
(owner decision D4 — `budget` has `fallback_to_company = False` on purpose,
so the cover is proved to come from the step and not from the role).

Fixture: `MatrixCase` (company "AM Alpha"; boss/officer/hr/fin/asker) plus a
group holding only AM Alpha, a Form-builder style choice field
`x_pbfs_demo_region` (North / South / East) and one department in one
division. The asker's own employee record is the person every request is
about; its region is changed per case.
"""
import os
import re

from odoo.exceptions import UserError
from odoo.tools.misc import file_path

from odoo.addons.biz_approval_workflow.models import definition as D
from odoo.addons.pb_group.models.pb_grouping import FLAG

from .common import MatrixCase


class TestGroupingsRoute(MatrixCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.Param = env['ir.config_parameter'].sudo()
        cls.Param.set_param(FLAG, '1')
        env['pb.group'].sudo().search([]).write({'active': False})
        cls.group = env['pb.group'].sudo().create({
            'name': 'DEMO Route group',
            'presentation_currency_id': cls.company.currency_id.id,
        })
        cls.room = env['pb.group.room']
        cls.room.set_members(cls.group.id, [cls.company.id])

        model = env['ir.model']._get('hr.employee')
        env['ir.model.fields'].sudo().create({
            'model_id': model.id, 'name': 'x_pbfs_demo_region',
            'field_description': 'DEMO Region', 'ttype': 'selection',
            'state': 'manual', 'store': True,
            'selection_ids': [
                (0, 0, {'value': 'opt_1', 'name': 'North', 'sequence': 1}),
                (0, 0, {'value': 'opt_2', 'name': 'South', 'sequence': 2}),
                (0, 0, {'value': 'opt_3', 'name': 'East', 'sequence': 3})],
        })
        cls.department = env['hr.department'].sudo().create(
            {'name': 'DEMO Route Field', 'company_id': cls.company.id})
        cls.division = env['pb.division'].sudo().create(
            {'name': 'DEMO Route Division'})
        env['pb.division.link'].sudo().create(
            {'division_id': cls.division.id,
             'department_id': cls.department.id, 'date_from': '2020-01-01'})
        Employee = env['hr.employee'].sudo()
        cls.me = Employee.create({
            'name': 'DEMO Asker', 'company_id': cls.company.id,
            'user_id': cls.asker.id, 'x_pbfs_demo_region': 'opt_1',
            'department_id': cls.department.id})
        Employee.create([
            {'name': 'DEMO Hana', 'company_id': cls.company.id,
             'user_id': cls.hr.id, 'x_pbfs_demo_region': 'opt_1'},
            {'name': 'DEMO Fred', 'company_id': cls.company.id,
             'user_id': cls.fin.id, 'x_pbfs_demo_region': 'opt_2'},
            {'name': 'DEMO Nobody', 'company_id': cls.company.id},
        ])
        cls.role_budget = env['biz.approval.role'].sudo().search(
            [('key', '=', 'budget')], limit=1)
        assert not cls.role_budget.fallback_to_company
        cls.Grouping = env['pb.grouping'].sudo()
        cls.builtin = cls.Grouping._ensure_builtin()

    # ------------------------------------------------------------- helpers
    def matrix(self):
        return self.as_admin('pb.approval.matrix')

    def flag(self, on):
        self.Param.set_param(FLAG, '1' if on else '0')

    def live_region(self):
        draft = self.room.start_grouping('x_pbfs_demo_region')['grouping_draft']
        self.room.publish_grouping(draft['id'])
        return self.Grouping.browse(draft['id'])

    def unit(self, grouping, key):
        return grouping.value_ids.filtered(lambda v: v.key == key).unit_id

    @staticmethod
    def step(grouping, role='budget', key='s1', title='Budget check'):
        return {'key': key, 'kind': 'approve', 'title': title,
                'who': {'mode': 'role', 'role': role, 'scope': 'grouping',
                        'grouping': grouping},
                'min_amount': 0, 'condition': None}

    def publish(self, steps):
        """The company's default route, re-published with these steps."""
        matrix = self.matrix()
        draft = matrix.get_workflow(self.seeded_workflow().id)['draft']
        definition = dict(draft['definition'], steps=steps)
        saved = matrix.save_draft(draft['version_id'], draft['draft_revision'],
                                  definition)
        self.assertFalse(saved['errors'], saved['errors'])
        preview = matrix.publication_preview(draft['version_id'])
        matrix.publish(draft['version_id'], saved['draft_revision'], None,
                       'DEMO grouping route',
                       [w['code'] for w in preview['warnings']])
        return self.env['biz.approval.workflow.version'].browse(
            draft['version_id'])

    def request(self):
        return self.env['biz.approval.request'].browse(self.ask()['request_id'])

    def codes(self, definition):
        return {e['code'] for e in D.validate(
            definition, {}, env=self.env)['errors']}

    # ------------------------------------------------------------------ 1
    def test_01_validation(self):
        region = self.live_region()
        bare = self.step(None)
        del bare['who']['grouping']
        self.assertIn('no_grouping', self.codes({'steps': [bare]}))
        self.assertIn('no_grouping', self.codes({'steps': [self.step('7')]}))
        self.assertIn('unknown_grouping',
                      self.codes({'steps': [self.step(999999)]}))
        self.assertFalse(self.codes({'steps': [self.step(region.id)]}))
        # a draft grouping is not choosable
        other = self.room.start_grouping('company_id')['grouping_draft']
        self.assertIn('unknown_grouping',
                      self.codes({'steps': [self.step(other['id'])]}))
        # two steps of one role on two groupings are two deciders
        warnings = D.validate({'steps': [
            self.step(region.id), self.step(self.builtin.id, key='s2',
                                            title='Second')]}, {},
            env=self.env)['warnings']
        self.assertNotIn('single_person', {w['code'] for w in warnings})
        # put away → refused
        self.room.archive_grouping(region.id)
        self.assertIn('unknown_grouping',
                      self.codes({'steps': [self.step(region.id)]}))
        # flag off: refused, and a draft carrying such a step cannot be saved
        self.flag(False)
        self.assertIn('groupings_off',
                      self.codes({'steps': [self.step(self.builtin.id)]}))
        matrix = self.matrix()
        draft = matrix.get_workflow(self.seeded_workflow().id)['draft']
        self.assertNotIn('groupings', matrix.get_workflow(
            self.seeded_workflow().id))
        with self.assertRaises(UserError):
            matrix.save_draft(draft['version_id'], draft['draft_revision'],
                              dict(draft['definition'],
                                   steps=[self.step(self.builtin.id)]))

    # ------------------------------------------------------------------ 2
    def test_02_sentence_and_its_mirror(self):
        region = self.live_region()
        engine = self.engine.with_user(self.boss)
        definition = {'steps': [self.step(region.id)]}
        names = engine._grouping_names(definition)
        self.assertEqual(names, {region.id: 'DEMO Region'})
        line = engine.summary(definition)
        self.assertEqual(
            line, "After it is sent in, the Budget holder for the person's "
                  "DEMO Region gives final approval.")
        self.assertEqual(engine.route_labels(definition),
                         ['Budget holder · by DEMO Region'])
        # a plain name is lower-cased; the built-in reads "department"
        region.name = 'Country of work'
        self.assertEqual(engine._grouping_names(definition),
                         {region.id: 'country of work'})
        self.assertEqual(engine._grouping_names(
            {'steps': [self.step(self.builtin.id)]}),
            {self.builtin.id: 'department'})
        # a grouping still carrying its field's English label speaks the
        # reader's language (found on the local walk, GQ19)
        if 'payroll_country' in self.env['hr.employee']._fields \
                and self.env['res.lang']._lang_get('vi_VN'):
            country = self.Grouping.create({
                'name': 'Country of work', 'kind': 'field',
                'field_name': 'payroll_country'})
            self.assertEqual(country._route_phrase(), 'country of work')
            self.assertEqual(
                country.with_context(lang='vi_VN')._route_phrase(),
                'quốc gia làm việc')
            country.name = 'DEMO Where they work'
            self.assertEqual(
                country.with_context(lang='vi_VN')._route_phrase(),
                'DEMO Where they work')
        # existing phrases untouched
        company = {'steps': [dict(self.step(0), who={
            'mode': 'role', 'role': 'budget', 'scope': 'company'})]}
        self.assertEqual(engine.route_labels(company),
                         ['Budget holder · whole company'])
        # the JS mirror carries the very same two templates
        path = file_path('pb_approval_config/static/src/js/sentence.js')
        with open(path, encoding='utf-8') as handle:
            js = handle.read()
        self.assertIn('_t("%s"' % D.GROUPING_LABEL, js)
        self.assertIn('_t("%s"' % D.GROUPING_PHRASE, js)
        self.assertIn('_t("%s")' % D.GROUPING_FALLBACK, js)

    # ------------------------------------------------------------------ 3
    def test_03_unit_holder_then_whole_company_then_stop(self):
        region = self.live_region()
        north = self.unit(region, 'opt_1')
        south = self.unit(region, 'opt_2')
        self.hold(self.role_budget, self.hr, 'unit:%d' % north.id)
        self.hold(self.role_budget, self.fin, '')
        self.publish([self.step(region.id)])

        self.me.x_pbfs_demo_region = 'opt_1'
        seat = self.request().step_ids.seat_ids
        self.assertEqual(seat.acting_user_id, self.hr)

        # South has nobody: the whole-company person covers it although the
        # role says each part needs its own person
        self.me.x_pbfs_demo_region = 'opt_2'
        seat = self.request().step_ids.seat_ids
        self.assertEqual(seat.acting_user_id, self.fin)
        self.assertIn('whole-company cover', seat.resolved_via)

        # nobody anywhere: the request STOPS and names the unit
        self.env['biz.approval.responsibility'].sudo().search([
            ('company_id', '=', self.company.id),
            ('role_id', '=', self.role_budget.id),
            ('scope_key', '=', '')]).write({'active': False})
        stuck = self.request()
        self.assertEqual(stuck.state, 'blocked')
        self.assertIn('South', stuck.block_reason)
        self.assertFalse(stuck.step_ids.seat_ids)
        # naming somebody for South lets the hourly re-try seat them
        self.hold(self.role_budget, self.fin, 'unit:%d' % south.id)
        self.assertEqual(self.engine._cron_retry_stuck(), 1)
        self.assertEqual(stuck.state, 'pending')
        self.assertEqual(stuck.step_ids.seat_ids.acting_user_id, self.fin)

    # ------------------------------------------------------------------ 4
    def test_04_no_value_goes_to_the_whole_company(self):
        region = self.live_region()
        self.hold(self.role_budget, self.hr,
                  'unit:%d' % self.unit(region, 'opt_1').id)
        self.hold(self.role_budget, self.fin, '')
        self.publish([self.step(region.id)])
        self.me.x_pbfs_demo_region = False
        request = self.request()
        frozen = request.facts['approval_unit_keys']['value'][str(region.id)]
        self.assertEqual(frozen, {'key': '', 'label': ''})
        self.assertEqual(request.step_ids.seat_ids.acting_user_id, self.fin)

    # ------------------------------------------------------------------ 5
    def test_05_frozen_unit_survives_a_merge(self):
        region = self.live_region()
        north = self.unit(region, 'opt_1')
        south = self.unit(region, 'opt_2')
        self.publish([self.step(region.id)])
        self.me.x_pbfs_demo_region = 'opt_1'
        stuck = self.request()
        self.assertEqual(stuck.state, 'blocked')
        self.assertEqual(
            stuck.facts['approval_unit_keys']['value'][str(region.id)],
            {'key': 'unit:%d' % north.id, 'label': 'North'})
        self.assertEqual(stuck.facts['approval_unit_employee']['value'],
                         self.me.id)
        # North is merged INTO South after it was sent in
        self.room.merge_units(region.id, [south.id, north.id])
        self.assertFalse(north.active)
        self.hold(self.role_budget, self.hr, 'unit:%d' % south.id)
        # the frozen key is gone: the person's current unit is asked once
        self.assertEqual(self.engine._cron_retry_stuck(), 1)
        self.assertEqual(stuck.step_ids.seat_ids.acting_user_id, self.hr)
        # a frozen fact naming somebody who no longer exists never crashes
        ctx = {'facts': {
            'approval_unit_keys': {'value': {str(region.id): {
                'key': 'unit:%d' % north.id, 'label': 'North'}}},
            'approval_unit_employee': {'value': 987654321}}}
        self.assertEqual(self.engine._frozen_unit(
            self.step(region.id)['who'], ctx), ('', ''))
        # and a malformed one is just "no unit"
        self.assertEqual(self.engine._frozen_unit(
            self.step(region.id)['who'],
            {'facts': {'approval_unit_keys': {'value': 'junk'}}}), ('', ''))

    # ------------------------------------------------------------------ 6
    def test_06_batch_uses_the_preparer(self):
        region = self.live_region()
        record = self.env['biz.approval.generic.request'].sudo().create({
            'name': 'DEMO batch', 'company_id': self.company.id,
            'requester_user_id': self.asker.id})
        definition = {'steps': [self.step(region.id)]}
        # several people → the person who sent it in (the country rule)
        employee = self.engine._country_route_employee(
            record, {'subject_uids': [self.hr.id, self.fin.id],
                     'submitter_uid': self.asker.id}, self.company)
        self.assertEqual(employee, self.me)
        facts = self.engine._grouping_unit_facts(definition, employee)
        self.assertEqual(
            facts['approval_unit_keys']['value'][str(region.id)]['label'],
            'North')
        # one subject → that subject
        employee = self.engine._country_route_employee(
            record, {'subject_uids': [self.fin.id],
                     'submitter_uid': self.asker.id}, self.company)
        facts = self.engine._grouping_unit_facts(definition, employee)
        self.assertEqual(
            facts['approval_unit_keys']['value'][str(region.id)]['label'],
            'South')
        # a route with no grouping step freezes nothing
        self.assertEqual(self.engine._grouping_unit_facts(
            {'steps': [dict(self.step(0), who={'mode': 'manager'})]},
            employee), {})

    # ------------------------------------------------------------------ 7
    def test_07_builtin_grouping_resolves_on_divisions(self):
        division_key = 'division:%d' % self.division.id
        self.hold(self.role_budget, self.hr, division_key)
        self.hold(self.role_budget, self.fin, '')
        version = self.publish([self.step(self.builtin.id)])
        self.assertIn("the person's department", version.summary)
        request = self.request()
        self.assertEqual(
            request.facts['approval_unit_keys']['value'][str(self.builtin.id)],
            {'key': division_key, 'label': self.division.name})
        self.assertEqual(request.step_ids.seat_ids.acting_user_id, self.hr)
        # out of the division → whole-company cover (D4)
        self.me.department_id = False
        self.assertEqual(self.request().step_ids.seat_ids.acting_user_id,
                         self.fin)

    # ------------------------------------------------------------------ 8
    def test_08_preview_rows_and_coverage(self):
        region = self.live_region()
        region._make_value('opt_3', 'East')      # a unit nobody works in
        north = self.unit(region, 'opt_1')
        south = self.unit(region, 'opt_2')
        east = self.unit(region, 'opt_3')
        self.hold(self.role_budget, self.hr, 'unit:%d' % north.id)
        self.hold(self.role_budget, self.fin, '')
        matrix = self.matrix()
        who = self.step(region.id)['who']
        answer = matrix.grouping_step_preview(self.company.id, who,
                                              self.me.id)
        rows = {r['key']: r for r in answer['rows']}
        self.assertEqual(rows['unit:%d' % north.id]['via'], 'unit')
        self.assertEqual(rows['unit:%d' % north.id]['who'], self.hr.name)
        self.assertEqual(rows['unit:%d' % north.id]['people'], 2)
        self.assertEqual(rows['unit:%d' % south.id]['via'], 'company')
        self.assertEqual(rows['unit:%d' % east.id]['via'], 'company')
        self.assertEqual(rows['']['via'], 'company')
        self.assertEqual(rows['']['people'], 1)
        self.assertEqual(answer['person']['to'], self.hr.name)
        self.assertFalse(answer['person']['stops'])

        # nobody for the whole company: South (people) is a gap, East
        # (nobody works there) is quiet, the people in no unit stop too
        self.env['biz.approval.responsibility'].sudo().search([
            ('company_id', '=', self.company.id),
            ('role_id', '=', self.role_budget.id),
            ('scope_key', '=', '')]).write({'active': False})
        rows = {r['key']: r for r in matrix.grouping_step_preview(
            self.company.id, who)['rows']}
        self.assertEqual(rows['unit:%d' % south.id]['via'], 'gap')
        self.assertEqual(rows['unit:%d' % east.id]['via'], 'empty')
        self.assertEqual(rows['']['via'], 'gap')
        fred = self.env['hr.employee'].sudo().search(
            [('user_id', '=', self.fin.id)])
        person = matrix.grouping_step_preview(self.company.id, who,
                                              fred.id)['person']
        self.assertTrue(person['stops'])
        self.assertIn('South', person['msg'])

        # coverage: only real gaps are issues, each unit row says its grouping
        made = matrix.create_workflow('blank', 'generic')
        opened = matrix.get_workflow(made['workflow_id'])
        self.assertIn(region.id, [g['id'] for g in opened['groupings']])
        version_id = opened['draft']['version_id']
        matrix.save_draft(version_id, opened['draft']['draft_revision'],
                          dict(opened['draft']['definition'],
                               steps=[self.step(region.id)]))
        scan = matrix.check_coverage(version_id)
        unit_rows = {r['scope_key']: r for r in scan['rows']
                     if r.get('grouping_id') == region.id}
        self.assertTrue(unit_rows['unit:%d' % south.id]['issues'])
        self.assertEqual(unit_rows['unit:%d' % south.id]['issues'][0]['fix'],
                         {'kind': 'assign', 'role_key': 'budget',
                          'scope_key': 'unit:%d' % south.id,
                          'grouping_id': region.id})
        self.assertFalse(unit_rows['unit:%d' % north.id]['issues'])
        self.assertFalse(unit_rows['unit:%d' % east.id]['issues'])
        self.assertTrue(unit_rows['unit:%d' % east.id]['note'])
        # rows that are not a grouping's carry exactly today's keys
        for row in scan['rows']:
            if not row.get('grouping_id'):
                self.assertEqual(set(row) - {'group'},
                                 {'scope_key', 'label', 'headcount', 'issues'})
        # every unit row names its grouping; a division row names the
        # built-in one; the whole company names none
        for row in unit_rows.values():
            self.assertEqual(row['group'], region.name)
        for row in scan['rows']:
            if row.get('grouping_id'):
                continue
            if row['scope_key'].startswith('division:'):
                self.assertEqual(row['group'], 'Departments')
            else:
                self.assertNotIn('group', row)

        # the builder's example follows "Try a person"
        result = matrix.preview(version_id, {'employee_id': self.me.id})
        step = next(s for s in result['steps'] if s['key'] == 's1')
        self.assertEqual([p['user_id'] for p in step['people']], [self.hr.id])
        result = matrix.preview(version_id, {'employee_id': fred.id})
        step = next(s for s in result['steps'] if s['key'] == 's1')
        self.assertEqual(step['issue']['code'], 'person_missing')
        self.assertEqual(step['issue']['fixes'][0]['arg'],
                         'budget|unit:%d' % south.id)
        self.assertEqual(step['issue']['fixes'][0]['grouping_id'], region.id)

    # ------------------------------------------------------------------ 9
    def test_09_people_gap_only_once_a_route_asks(self):
        region = self.live_region()
        south = 'unit:%d' % self.unit(region, 'opt_2').id
        matrix = self.matrix()

        def cell():
            grid = matrix.get_people(self.company.id, grouping_id=region.id)
            return next(c for role in grid['roles'] if role['key'] == 'budget'
                        for c in role['cells'] if c['scope_key'] == south), grid

        before, _grid = cell()
        self.assertEqual(before['state'], 'empty')
        made = matrix.create_workflow('blank', 'generic')
        opened = matrix.get_workflow(made['workflow_id'])
        matrix.save_draft(opened['draft']['version_id'],
                          opened['draft']['draft_revision'],
                          dict(opened['draft']['definition'],
                               steps=[self.step(region.id)]),
                          {'name': 'DEMO Time off'})
        after, grid = cell()
        self.assertEqual(after['state'], 'gap')
        budget = next(r for r in grid['roles'] if r['key'] == 'budget')
        self.assertIn({'name': 'DEMO Time off', 'scope': 'grouping',
                       'grouping_id': region.id}, budget['used_by'])

    # ----------------------------------------------------------------- 10
    def test_10_put_away_refuses_while_a_route_asks(self):
        region = self.live_region()
        matrix = self.matrix()
        made = matrix.create_workflow('blank', 'generic')
        opened = matrix.get_workflow(made['workflow_id'])
        version_id = opened['draft']['version_id']
        saved = matrix.save_draft(version_id,
                                  opened['draft']['draft_revision'],
                                  dict(opened['draft']['definition'],
                                       steps=[self.step(region.id)]),
                                  {'name': 'DEMO Expenses'})
        with self.assertRaises(UserError) as caught:
            self.room.archive_grouping(region.id)
        self.assertIn('DEMO Expenses', str(caught.exception))
        self.assertIn('Approval routes', str(caught.exception))
        # once the step looks at the whole company again, it can go
        step = self.step(region.id)
        step['who'] = {'mode': 'role', 'role': 'budget', 'scope': 'company'}
        matrix.save_draft(version_id, saved['draft_revision'],
                          dict(opened['draft']['definition'], steps=[step]))
        self.room.archive_grouping(region.id)
        self.assertFalse(region.active)

    # ----------------------------------------------------------------- 11
    def test_11_area_and_company_steps_unchanged(self):
        """An existing `area` / `company` step resolves as before (the full
        legacy suites run untouched; this pins the branch is not entered)."""
        self.hold(self.role_budget, self.fin, '')
        area = {'mode': 'role', 'role': 'budget', 'scope': 'area'}
        division_key = 'division:%d' % self.division.id
        people, issue = self.engine._resolve_step_people(
            {'who': area}, {'scope_keys': [division_key, '']},
            self.company, None)
        self.assertEqual(issue['code'], 'person_missing')
        self.assertEqual(issue['fixes'][0]['arg'], 'budget|' + division_key)
        self.assertNotIn('grouping_id', issue['fixes'][0])
        people, issue = self.engine._resolve_step_people(
            {'who': dict(area, scope='company')}, {}, self.company, None)
        self.assertFalse(issue)
        self.assertEqual([p['user_id'] for p in people], [self.fin.id])

    # ----------------------------------------------------------------- 12
    def test_12_new_words_are_in_every_catalogue(self):
        """Every new user-visible msgid of P3 is in the module's .pot and in
        vi_VN.po / id_ID.po, carrying all three markers (GQ2, GQ10)."""
        wanted = {
            'pb_approval_config': [
                "%(role)s · by %(grouping)s",
                "the %(role)s for the person's %(grouping)s",
                "unit",
                "for the person's %s",
                "for the whole company",
                "for its part of the business (as set up before)",
                "The right person for each unit.",
                "%s — whole-company cover",
                "Nobody — requests would stop",
                "Nobody works here yet.",
                "Nobody is named for %s. The request would stop.",
                "%(name)s's request goes to %(to)s (%(via)s).",
                "This could not be worked out.",
                "Name the people",
                "Try a person",
                "Search by name",
                "Which people",
                "Where a unit has nobody, the whole-company person covers it.",
                "Choose which grouping this step looks at.",
            ],
            'biz_approval_workflow': [
                "Nobody is the %(role)s for %(unit)s, and nobody is named "
                "for the whole company.",
                "%(role)s · whole-company cover for %(unit)s",
                "their unit",
                "Nobody works here yet.",
            ],
            'pb_group': [
                "department",
                "In no unit",
                "No %s",
                "Approval routes: %s",
            ],
        }
        for module, ids in wanted.items():
            folder = os.path.dirname(file_path('%s/__manifest__.py' % module))
            files = ['i18n/vi_VN.po']
            if os.path.exists(os.path.join(folder, 'i18n', '%s.pot' % module)):
                files.append('i18n/%s.pot' % module)
            if os.path.exists(os.path.join(folder, 'i18n', 'id_ID.po')):
                files.append('i18n/id_ID.po')
            for name in files:
                with open(os.path.join(folder, name), encoding='utf-8') as fh:
                    text = fh.read()
                blocks = text.split('\n\n')
                for msgid in ids:
                    quoted = 'msgid "%s"' % msgid.replace('"', '\\"')
                    block = next((b for b in blocks if re.search(
                        r'^%s$' % re.escape(quoted), b, re.M)), None)
                    self.assertTrue(block, '%s missing from %s/%s'
                                    % (msgid, module, name))
                    self.assertIn('#. module: %s' % module, block)
                    self.assertTrue('#. odoo-javascript' in block
                                    or '#. odoo-python' in block, block)
                    self.assertIn('#: code:addons/%s/' % module, block)
                    if name.endswith('.po'):
                        translated = re.search(r'^msgstr "(.+)"$', block, re.M)
                        self.assertTrue(translated, '%s untranslated in %s/%s'
                                        % (msgid, module, name))
                        self.assertNotIn('odoo', translated.group(1).lower())
