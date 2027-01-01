from datetime import timedelta
from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.addons.biz_access.models.studio_models import STUDIO
from odoo.addons.biz_access.models.role_assignments import INTERNAL


@tagged('post_install', '-at_install', 'access_studio')
class TestAccessStudio(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.group = cls.env['res.groups'].create({'name': 'Studio test resource access'})
        cls.env['ir.model.access'].create({'name': 'Studio test employee permissions',
            'model_id': cls.env['ir.model']._get_id('hr.employee'), 'group_id': cls.group.id,
            'perm_read': True, 'perm_create': True, 'perm_write': True, 'perm_unlink': True})
        cls.ability = cls.env['pb.role.ability'].create({'name': 'Studio test capability', 'technical_key': 'studio-test',
            'area': 'people', 'group_ids': [(6, 0, cls.group.ids)]})
        cls.role = cls.env['pb.role.profile'].create({'name': 'Studio test role', 'area': 'people', 'ability_ids': [(6, 0, cls.ability.ids)]})
        base = cls.env.ref('base.group_user')
        manager = cls.env.ref('biz_access.group_access_manager')
        cls.owner, cls.reviewer, cls.person, cls.other = cls.env['res.users'].with_context(no_reset_password=True).create([
            {'name': 'Studio test ' + n, 'login': 'studio-regression-' + n,
             'company_id': cls.company.id, 'company_ids': [(6, 0, cls.company.ids)],
             'group_ids': [(6, 0, (base | manager if n in ('owner', 'reviewer') else base).ids)]}
            for n in ('owner', 'reviewer', 'person', 'other')])
        cls.access = cls.env['pb.access'].with_user(cls.owner)
        cls.review = cls.env['pb.access'].with_user(cls.reviewer)
        cls.department = cls.env['hr.department'].create({'name': 'Studio test team', 'company_id': cls.company.id})
        cls.employee = cls.env['hr.employee'].create({'name': 'Studio owned employee', 'user_id': cls.person.id,
            'company_id': cls.company.id, 'department_id': cls.department.id, 'work_email': 'private@example.invalid'})
        cls.other_employee = cls.env['hr.employee'].create({'name': 'Studio other employee', 'user_id': cls.other.id, 'company_id': cls.company.id})

    def publish_profile(self, roles=None, auto=False):
        result = self.access.studio_submit_profile('people', {'name': 'Studio profile', 'role_ids': (roles or self.role).ids,
            'owner_id': self.owner.id, 'review_date': str(fields.Date.today() + timedelta(days=90)),
            'auto_department_id': self.department.id if auto else False}, 'Approved team package')
        self.review.studio_decide('people', result['id'], True, 'Independent owner checked the package')
        return self.env['pb.access.profile'].search([('name', '=', 'Studio profile')], order='id desc', limit=1)

    def assign(self, profile, user=None):
        result = self.access.studio_submit_assignment('people', profile.id, (user or self.person).ids, False, 'Team responsibilities')
        self.review.studio_decide('people', result['id'], True, 'Reviewed assignment')
        return self.env['pb.access.membership'].search([('profile_id', '=', profile.id), ('user_id', '=', (user or self.person).id)])

    def policy(self, **updates):
        policy = {'read': 'own', 'create': 'own', 'write': 'own', 'unlink': 'none', 'fields': {'name': 'edit', 'work_email': 'hidden'},
            'create_fields': ['name', 'work_email'], 'export': False, 'archive': False, 'reassign': False,
            'approve': False, 'download': False, 'reveal': False, 'department_ids': [], 'states': [], 'write_states': [], 'match': 'all'}
        policy.update(updates)
        result = self.access.studio_submit_policy('people', self.role.id, self.role.studio_policy_revision,
                                                {'hr.employee': policy}, 'Limit access to assigned work')
        self.review.studio_decide('people', result['id'], True, 'Verified record and field restrictions')
        return policy

    def grant(self):
        self.access.with_context(biz_access_engine_apply=True).grant(self.role.id, self.person.id, 'Test role assignment')

    def test_unified_passport_assignments_survive_directory_filters(self):
        profile = self.publish_profile()
        membership = self.assign(profile)
        filtered = self.access.studio_data('people', self.other.login, 'all')
        self.assertNotIn(self.person.id, [p['id'] for p in filtered['people']])
        selected = self.access.studio_person('people', self.person.id)
        self.assertEqual([a['id'] for a in selected['assignments']], membership.ids)
        self.assertEqual(selected['kind'], 'staff')
        module = self.access.studio_data('people', self.person.login, 'module')
        self.assertEqual([p['id'] for p in module['people']], self.person.ids)
        due = self.access.studio_data('people', self.person.login, 'due')
        self.assertFalse(due['people'])
        membership.with_context(_pb_studio=STUDIO).write({'review_date': fields.Date.today()})
        self.assertEqual([p['id'] for p in self.access.studio_data('people', self.person.login, 'due')['people']], self.person.ids)
        hidden = self.access.studio_data('people', 'no-matching-login', 'module')
        self.assertFalse(hidden['people'])
        self.assertIn(self.owner.id, [p['id'] for p in hidden['owner_people']])
        self.assertIn(membership.id, [r['id'] for r in hidden['due_reviews']])
        regular = self.env['pb.access'].with_user(self.other).studio_data('people', '', 'all')
        self.assertFalse(regular['owner_people'])
        self.assertFalse(regular['due_reviews'])

    def test_business_focus_keeps_shared_profiles_whole(self):
        def role(key):
            ability = self.env['pb.role.ability'].create({'name': key, 'technical_key': key,
                'area': 'money', 'group_ids': [(6, 0, self.group.ids)]})
            return self.env['pb.role.profile'].create({'name': 'Renamed ' + key, 'area': 'money',
                'ability_ids': [(6, 0, ability.ids)]})
        budget = role('budget-studio-regression')
        planning = role('decision-room-studio-regression')
        mixed = self.env['pb.role.profile'].create({'name': 'Custom shared bundle', 'area': 'money',
            'ability_ids': [(6, 0, (budget | planning).ability_ids.ids)]})
        Profile = self.env['pb.access.profile'].with_context(_pb_studio=STUDIO)
        shared = Profile.create({'name': 'Shared business package', 'workspace': 'money',
            'company_id': self.company.id, 'owner_id': self.owner.id,
            'review_date': fields.Date.today(),
            'role_ids': [(6, 0, (budget | planning).ids)]})
        unrelated = Profile.create({'name': 'Planning only', 'workspace': 'money',
            'company_id': self.company.id, 'owner_id': self.owner.id, 'review_date': fields.Date.today(),
            'role_ids': [(6, 0, planning.ids)]})
        members = self.env['pb.access.membership'].with_context(_pb_studio=STUDIO).create([
            {'profile_id': p.id, 'user_id': self.person.id, 'review_date': fields.Date.today(),
             'reason': 'Focus regression fixture'} for p in (shared, unrelated)])
        focused = self.access.studio_data('money', '', 'module', 'payroll.budget')
        self.assertIn(budget.id, focused['role_ids'])
        self.assertIn(mixed.id, focused['role_ids'])
        self.assertNotIn(planning.id, focused['role_ids'])
        package = next(p for p in focused['profiles'] if p['id'] == shared.id)
        self.assertEqual(set(package['role_ids']), set((budget | planning).ids))
        self.assertNotIn(unrelated.id, [p['id'] for p in focused['profiles']])
        person = self.access.studio_person('money', self.person.id, 'payroll.budget')
        self.assertEqual([p['id'] for p in person['assignments']], members.filtered(lambda m: m.profile_id == shared).ids)
        central = self.access.studio_data('money')
        self.assertIn(planning.id, central['role_ids'])
        self.assertIn(unrelated.id, [p['id'] for p in central['profiles']])
        self.assertIn(mixed.id, self.access.studio_data('money', '', 'all', 'people.planning')['role_ids'])
        self.assertFalse(central['focuses'])
        with self.assertRaises(UserError): self.access.studio_data('payroll', '', 'all', 'payroll.budget')
        with self.assertRaises(UserError): self.access.studio_person('money', self.person.id, 'invented.focus')

    def test_business_focus_does_not_expand_category_ownership(self):
        self.env['pb.access.owner'].with_context(_pb_studio=STUDIO).create({
            'user_id': self.other.id, 'company_id': self.company.id, 'workspace': 'payroll',
            'role_ids': [(6, 0, self.role.ids)]})
        scoped = self.env['pb.access'].with_user(self.other)
        self.assertTrue(scoped.studio_data('payroll', '', 'all', 'payroll.operations')['can_manage'])
        budget = scoped.studio_data('money', '', 'all', 'payroll.budget')
        self.assertFalse(budget['can_manage'])
        self.assertEqual([p['id'] for p in budget['people']], self.other.ids)
        self.assertFalse(budget['owners'])
        with self.assertRaises(AccessError): scoped.studio_person('money', self.person.id, 'payroll.budget')
        with self.assertRaises(AccessError): scoped.studio_submit_profile('money', {}, 'Payroll ownership is not budget ownership')

    def test_unified_passport_preserves_scoped_read_boundaries(self):
        self.assign(self.publish_profile())
        regular = self.env['pb.access'].with_user(self.person)
        self.assertEqual(regular.studio_person('people', self.person.id)['id'], self.person.id)
        with self.assertRaises(AccessError):
            regular.studio_person('people', self.other.id)
        self.env['pb.access.owner'].with_context(_pb_studio=STUDIO).create({
            'user_id': self.other.id, 'company_id': self.company.id, 'workspace': 'people',
            'role_ids': [(6, 0, self.role.ids)]})
        scoped = self.env['pb.access'].with_user(self.other)
        self.assertTrue(scoped.studio_person('people', self.person.id)['assignments'])
        with self.assertRaises(AccessError):
            scoped.passport(self.person.id)
        company = self.env['res.company'].create({'name': 'Studio outside company'})
        outsider = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Outside person', 'login': 'studio-outside-passport',
            'company_id': company.id, 'company_ids': [(6, 0, company.ids)],
            'group_ids': [(6, 0, self.env.ref('base.group_user').ids)]})
        with self.assertRaises(AccessError):
            scoped.studio_person('people', outsider.id)
        self.assertFalse(self.access.studio_person('people', outsider.id)['in_company'])

    def test_unified_directory_retains_employee_login_passports(self):
        portal = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Studio employee passport', 'login': 'studio-employee-passport',
            'company_id': self.company.id, 'company_ids': [(6, 0, self.company.ids)],
            'group_ids': [(6, 0, self.env.ref('base.group_portal').ids)]})
        self.env['hr.employee'].create({'name': portal.name, 'user_id': portal.id, 'company_id': self.company.id})
        rows = self.access.studio_data('people', portal.login, 'all')['people']
        self.assertEqual([r['id'] for r in rows], portal.ids)
        self.assertEqual(rows[0]['kind'], 'employee')
        self.assertFalse(self.access.studio_data('people', portal.login, 'module')['people'])
        self.assertEqual(self.access.studio_person('people', portal.id)['kind'], 'employee')

    def test_access_choice_is_frozen_and_requires_a_publisher(self):
        if 'pb.approval.matrix' not in self.env:
            self.skipTest('Requires the approval editor')
        matrix = self.env['pb.approval.matrix'].sudo()
        args = (self.company.id, 'access_profile', '', 'balanced', 'Test profile review', True)
        with self.assertRaises(AccessError):
            matrix.with_user(self.person).publish_other_decision(*args)
        values = {'name': 'New', 'role_ids': self.role.ids, 'owner_id': self.owner.id,
                  'review_date': str(fields.Date.today())}
        old = self.access.studio_submit_profile('people', values, 'Reason')
        matrix.publish_other_decision(*args)
        with self.assertRaises(AccessError):
            self.access.studio_decide('people', old['id'], True, 'Self')
        new = self.access.studio_submit_profile('people', values, 'Reason')
        matrix.publish_other_decision(self.company.id, 'access_profile', 'balanced',
                                      'strict', 'Require another owner', True)
        self.access.studio_decide('people', new['id'], True, 'Self')
        self.assertEqual(self.env['pb.access.studio.request'].browse(new['id']).state, 'approved')

    def test_self_approval_refused(self):
        result = self.access.studio_submit_profile('people', {'name': 'New', 'role_ids': self.role.ids,
            'owner_id': self.owner.id, 'review_date': str(fields.Date.today())}, 'Reason')
        with self.assertRaises(AccessError): self.access.studio_decide('people', result['id'], True, 'Self')
        self.assertEqual(self.env['pb.access.studio.request'].browse(result['id']).state, 'pending')

    def test_existing_access_adoption_is_idempotent_and_removable(self):
        self.person.write({'group_ids': [(4, self.group.id)]})
        before = set(self.person.all_group_ids.ids)
        access = self.env['pb.access'].with_user(1)
        profile = access._studio_adopt_existing('test_studio_adoption', 'Existing team', 'people',
            self.role, self.person, self.owner, 'Owner-authorized test setup')
        again = access._studio_adopt_existing('test_studio_adoption', 'Existing team', 'people',
            self.role, self.person, self.owner, 'Repeat setup')
        self.assertEqual(profile, again)
        member = self.env['pb.access.membership'].search([('profile_id', '=', profile.id)])
        self.assertEqual(len(member), 1)
        self.assertEqual(set(self.person.all_group_ids.ids) - set(self.role.membership_group_id.ids), before)
        self.access.studio_review_assignment('people', member.id, member.revision, False, 'No longer needed')
        self.assertNotIn(self.group, self.person.all_group_ids)
        # Re-running setup after an explicit removal cannot recreate access.
        self.person.write({'group_ids': [(4, self.group.id)]})
        access._studio_adopt_existing('test_studio_adoption', 'Existing team', 'people',
            self.role, self.person, self.owner, 'Repeat after removal')
        self.assertFalse(member.active)

    def test_existing_access_adoption_never_grants_or_accepts_rpc_owner(self):
        with self.assertRaises(UserError):
            self.env['pb.access'].with_user(1)._studio_adopt_existing('test_studio_adoption', 'New access', 'people',
                self.role, self.person, self.owner, 'Not already held')
        with self.assertRaises(AccessError):
            self.access._studio_adopt_existing('test_studio_adoption', 'New access', 'people',
                self.role, self.person, self.owner, 'Not maintenance')

    def test_role_editor_impact_includes_profile_members_once(self):
        profile = self.publish_profile()
        member = self.assign(profile)
        self.grant()  # Same person has two independent sources of this role.
        editor = self.access.role_editor(self.role.id)
        self.assertEqual(editor['assigned'], 1)
        unchanged = self.access.preview_role_change(self.role.id, self.role.ability_ids.ids)
        self.assertEqual(unchanged['assigned'], 1)
        self.assertEqual(unchanged['temporary'], 0, 'A profile is not a hand-over')
        self.assertEqual(unchanged['rows'][0]['added'], 0)
        self.assertEqual(unchanged['rows'][0]['removed'], 0)
        # Removing the direct source must leave the profile in the impact set.
        self.access._assignments(self.role, self.person).with_context(_pb_access_internal=INTERNAL).write({'active': False})
        replacement_group = self.env['res.groups'].create({'name': 'Studio impact replacement'})
        replacement = self.env['pb.role.ability'].create({'name': 'Replacement capability',
            'technical_key': 'studio-impact-replacement', 'area': 'people',
            'group_ids': [(6, 0, replacement_group.ids)]})
        impact = self.access.preview_role_change(self.role.id, replacement.ids)
        self.assertEqual(impact['assigned'], 1)
        self.assertEqual(impact['rows'][0]['id'], self.person.id)
        self.assertEqual(impact['rows'][0]['added'], 1)
        self.assertEqual(impact['rows'][0]['removed'], 1)
        self.access.update_role(self.role.id, self.role.revision, self.role.name,
            self.role.description, self.role.area, replacement.ids, 'Reviewed profile role change')
        self.assertIn(replacement_group, self.person.all_group_ids)
        self.assertNotIn(self.group, self.person.all_group_ids)
        member.with_context(_pb_studio=STUDIO).write({'date_end': fields.Date.today() - timedelta(days=1)})
        self.assertEqual(self.access.role_editor(self.role.id)['assigned'], 0)

    def test_policy_defaults_follow_native_role_acl_and_field_readonly(self):
        defaults = self.access.studio_role_policy('people', self.role.id)['defaults']
        self.assertEqual(defaults['hr.employee']['write'], 'all')
        self.assertEqual(defaults['hr.employee']['fields']['work_email'], 'edit')
        self.assertEqual(defaults['hr.contract']['write'], 'none')
        self.assertEqual(defaults['hr.contract']['fields']['wage'], 'view')
        self.assertFalse(self.role.studio_policy, 'Reading defaults must never publish a policy')

    def test_people_can_be_found_by_matrix_login(self):
        result = self.access.studio_data('people', 'studio-regression-person')
        self.assertEqual([p['id'] for p in result['people']], self.person.ids)

    def test_role_preview_cannot_open_child_of_hidden_parent(self):
        self.env['pb.access']._studio_sync_navigation()
        sections, _ = self.access._rail_states(self.env['res.groups'])
        for section in sections:
            for item in section['items']:
                if item['state'] != 'on':
                    for child in item['children']:
                        self.assertEqual(child['state'], item['state'])
                        self.assertFalse(child['newly_lit'])

    def test_approval_required_before_grant(self):
        profile = self.publish_profile()
        result = self.access.studio_submit_assignment('people', profile.id, self.person.ids, False, 'Test')
        self.assertNotIn(self.group, self.person.all_group_ids)
        self.review.studio_decide('people', result['id'], True, 'Independent')
        self.assertIn(self.group, self.person.all_group_ids)
        with self.assertRaises(UserError): self.review.studio_decide('people', result['id'], True, 'Replay')

    def test_profile_removal_preserves_independent_role(self):
        self.grant()
        membership = self.assign(self.publish_profile())
        self.access.studio_review_assignment('people', membership.id, membership.revision, False, 'No longer needed')
        self.assertIn(self.group, self.person.all_group_ids)

    def test_profile_only_removal_revokes_its_groups(self):
        membership = self.assign(self.publish_profile())
        self.access.studio_review_assignment('people', membership.id, membership.revision, False, 'No longer needed')
        self.assertNotIn(self.group, self.person.all_group_ids)

    def test_assigned_profile_cannot_retire(self):
        profile = self.publish_profile(); self.assign(profile)
        with self.assertRaises(UserError): self.access.studio_retire_profile('people', profile.id, profile.revision, 'Retire')

    def test_stale_profile_assignment_refused(self):
        profile = self.publish_profile()
        result = self.access.studio_submit_assignment('people', profile.id, self.person.ids, False, 'Test')
        profile.with_context(_pb_studio=STUDIO).write({'revision': profile.revision + 1})
        with self.assertRaises(UserError): self.review.studio_decide('people', result['id'], True, 'Stale')
        self.assertNotIn(self.group, self.person.all_group_ids)

    def test_stale_policy_refused(self):
        result = self.access.studio_submit_policy('people', self.role.id, self.role.studio_policy_revision, {}, 'First')
        self.policy()
        with self.assertRaises(UserError): self.review.studio_decide('people', result['id'], True, 'Stale')

    def test_rpc_cannot_write_service_storage(self):
        with self.assertRaises(AccessError): self.env['pb.access.profile'].sudo().create({'name': 'Forged'})
        with self.assertRaises(AccessError): self.role.sudo().write({'studio_policy': {}})
        with self.assertRaises(AccessError): self.role.with_context(_pb_studio=True).write({'studio_policy': {}})

    def test_module_owner_ceiling_and_other_module_refused(self):
        self.access.studio_set_owner('people', self.other.id, [], True, 'Limited owner')
        scoped = self.env['pb.access'].with_user(self.other)
        with self.assertRaises(AccessError): scoped.studio_role_policy('people', self.role.id)
        with self.assertRaises(AccessError): scoped.studio_submit_profile('hiring', {}, 'Wrong module')
        self.access.studio_set_owner('people', self.other.id, self.role.ids, True, 'Approved ceiling')
        self.assertEqual(scoped.studio_role_policy('people', self.role.id)['id'], self.role.id)
        # A platform-wide role stays in System even if it includes hiring.
        from odoo.addons.biz_access.models.studio_catalogue import workspace_of
        self.role.area = 'system'
        self.ability.technical_key = 'hiring-test'
        self.assertEqual(workspace_of(self.role), 'system')

    def test_nonowner_only_sees_self(self):
        data = self.env['pb.access'].with_user(self.person).studio_data('people')
        self.assertEqual([r['id'] for r in data['people']], self.person.ids)
        with self.assertRaises(AccessError): self.env['pb.access'].with_user(self.person).studio_explain('people', self.other.id, 'hr.employee')

    def test_self_access_is_available_beyond_first_company_page(self):
        self.env['res.users'].with_context(no_reset_password=True).create([
            {'name': 'AAA Studio page %03d' % index, 'login': 'studio-page-%s' % index,
             'company_id': self.company.id, 'company_ids': [(6, 0, self.company.ids)],
             'group_ids': [(6, 0, self.env.ref('base.group_user').ids)]}
            for index in range(201)])
        data = self.env['pb.access'].with_user(self.person).studio_data('people')
        self.assertEqual([person['id'] for person in data['people']], self.person.ids)

    def test_module_doors_use_current_workspaces(self):
        self.env['pb.access']._studio_sync_navigation()
        for workspace, xmlid in [('hiring', 'pb_hiring.item_hiring'),
                                  ('people', 'pb_people_hub.item_people'),
                                  ('payroll', 'pb_payhub.item_pay_run')]:
            parent = self.env.ref(xmlid, raise_if_not_found=False)
            if parent:
                item = self.env.ref('biz_access.item_studio_' + workspace, raise_if_not_found=False)
                self.assertFalse(item and item.active)
                self.env['pb.access']._studio_sync_navigation()
                self.assertFalse(self.env['pb.sidebar.item'].search_count([
                    ('action_xmlid', '=', 'biz_access.action_studio_' + workspace)]))
        _sections, items = self.env['pb.access']._rail_all()
        self.assertFalse(items.filtered(lambda i: (i.action_xmlid or '').startswith('biz_access.action_studio_')))

    def test_scope_filters_search_and_direct_read(self):
        self.grant(); self.policy()
        Employee = self.env['hr.employee'].with_user(self.person)
        self.assertIn(self.employee, Employee.search([('id', 'in', (self.employee | self.other_employee).ids)]))
        self.assertNotIn(self.other_employee, Employee.search([('id', 'in', (self.employee | self.other_employee).ids)]))
        with self.assertRaises(AccessError): Employee.browse(self.other_employee.id).read(['name'])
        with self.assertRaises(AccessError): Employee.browse(self.other_employee.id).write({'name': 'Forbidden'})

    def test_hidden_field_read_and_export_refused(self):
        self.grant(); self.policy()
        record = self.employee.with_user(self.person)
        with self.assertRaises(AccessError): record.read(['work_email'])
        with self.assertRaises(AccessError): record.export_data(['name'])
        with self.assertRaises(AccessError): record.write({'work_email': 'forbidden@example.invalid'})

    def test_unlisted_field_follows_record_scope(self):
        # Fields outside the catalogue skip the per-field check on a normal
        # read; the record scope must still decide, and sudo keeps the check.
        self.grant(); self.policy()
        self.other_employee.write({'color': 7})
        Employee = self.env['hr.employee'].with_user(self.person)
        self.assertEqual(Employee.browse(self.employee.id).read(['color'])[0]['color'], 0)
        with self.assertRaises(AccessError): Employee.browse(self.other_employee.id).read(['color'])
        self.assertFalse(Employee.search([('color', '=', 7)]))
        self.assertEqual(Employee.search([('id', 'in', (self.employee | self.other_employee).ids)]).mapped('color'), [0])
        self.env.invalidate_all()
        with self.assertRaises(AccessError): _ = self.other_employee.with_user(self.person).sudo().color

    def test_application_acl_change_applies_at_once(self):
        acl = self.env['ir.model.access'].search([('group_id', '=', self.group.id)])
        Access = self.env['pb.access']
        self.assertIn(self.group.id, Access._studio_acl_groups('hr.employee', 'write'))
        acl.write({'perm_write': False})
        self.assertNotIn(self.group.id, Access._studio_acl_groups('hr.employee', 'write'))
        acl.write({'perm_write': True})
        self.assertIn(self.group.id, Access._studio_acl_groups('hr.employee', 'write'))

    def test_facade_sudo_retains_policy(self):
        self.grant(); self.policy()
        record = self.employee.with_user(self.person).sudo()
        self.assertTrue(record.env.su)
        with self.assertRaises(AccessError): _ = record.work_email
        self.assertNotIn(self.other_employee, self.env['hr.employee'].with_user(self.person).sudo().search([('id', 'in', (self.employee | self.other_employee).ids)]))

    def test_archive_and_delete_are_separate(self):
        self.grant(); self.policy()
        with self.assertRaises(AccessError): self.employee.with_user(self.person).write({'active': False})
        with self.assertRaises(AccessError): self.employee.with_user(self.person).unlink()

    def test_field_and_scope_validation(self):
        with self.assertRaises(UserError): self.access.studio_submit_policy('people', self.role.id, 1, {'res.users': {}}, 'Unsafe model')
        with self.assertRaises(UserError): self.policy(fields={'name': 'hidden'})
        with self.assertRaises(UserError): self.policy(read='invented')

    def test_independent_native_grant_is_explained(self):
        self.grant(); self.policy()
        self.person.write({'group_ids': [(4, self.group.id)]})
        self.assertTrue(self.other_employee.with_user(self.person).has_access('read'))
        result = self.access.studio_explain('people', self.person.id, 'hr.employee', self.other_employee.id)
        self.assertTrue(result['allowed'])
        self.assertTrue(any(r['source'] == 'baseline' for r in result['sources']))

    def test_temporary_grant_expiry_preserves_profile(self):
        profile = self.publish_profile(); self.assign(profile)
        result = self.access.studio_submit_extra('people', self.person.id, self.role.id, str(fields.Date.today() + timedelta(days=1)), 'Cover')
        self.review.studio_decide('people', result['id'], True, 'Reviewed cover')
        extra = self.env['pb.access.extra'].search([('user_id', '=', self.person.id)])
        extra.with_context(_pb_studio=STUDIO).write({'date_end': fields.Date.today() - timedelta(days=1)})
        self.env['pb.access']._studio_expire()
        self.assertFalse(extra.active)
        self.assertIn(self.group, self.person.all_group_ids)

    def test_expired_profile_revokes_owned_access(self):
        membership = self.assign(self.publish_profile())
        membership.with_context(_pb_studio=STUDIO).write({'date_end': fields.Date.today() - timedelta(days=1)})
        self.env['pb.access']._studio_expire()
        self.assertFalse(membership.active)
        self.assertNotIn(self.group, self.person.all_group_ids)

    def test_lifecycle_move_removes_only_automatic(self):
        profile = self.publish_profile(auto=True)
        self.employee.write({'department_id': False})
        self.employee.write({'department_id': self.department.id})
        membership = self.env['pb.access.membership'].search([('user_id', '=', self.person.id), ('profile_id', '=', profile.id)])
        self.assertTrue(membership.active)
        self.assertEqual(membership.origin, 'automatic')
        self.employee.write({'department_id': False})
        self.assertFalse(membership.active)
        self.assertNotIn(self.group, self.person.all_group_ids)

    def test_history_immutable(self):
        self.publish_profile()
        event = self.env['pb.access.event'].search([], limit=1)
        with self.assertRaises(UserError): event.sudo().write({'reason': 'Rewrite'})
        with self.assertRaises(UserError): event.sudo().unlink()

    def test_assignment_reason_required(self):
        profile = self.publish_profile()
        with self.assertRaises(UserError): self.access.studio_submit_assignment('people', profile.id, self.person.ids, False, '  ')

    def test_profile_assignment_visible_in_passport(self):
        self.assign(self.publish_profile())
        passport = self.access.passport(self.person.id)
        self.assertIn(self.role.id, [r['profile_id'] for r in passport['roles']])
        self.assertIn(self.person, self.role._holder_users())

    def test_field_permission_is_bound_to_matching_records(self):
        second_department = self.env['hr.department'].create({'name': 'Studio second team', 'company_id': self.company.id})
        self.other_employee.write({'department_id': second_department.id, 'work_email': 'second@example.invalid'})
        second = self.env['pb.role.profile'].create({'name': 'Second scoped role', 'area': 'people', 'ability_ids': [(6, 0, self.ability.ids)]})
        self.grant(); self.policy(read='all', department_ids=self.department.ids)
        rule = {'read': 'all', 'create': 'none', 'write': 'none', 'unlink': 'none',
                'fields': {'work_email': 'view'}, 'department_ids': second_department.ids}
        request = self.access.studio_submit_policy('people', second.id, second.studio_policy_revision, {'hr.employee': rule}, 'Separate department')
        self.review.studio_decide('people', request['id'], True, 'Separate scope checked')
        self.access.with_context(biz_access_engine_apply=True).grant(second.id, self.person.id, 'Second responsibility')
        with self.assertRaises(AccessError): self.employee.with_user(self.person).read(['work_email'])
        self.assertEqual(self.other_employee.with_user(self.person).read(['work_email'])[0]['work_email'], 'second@example.invalid')
        with self.assertRaises(AccessError): _ = self.employee.with_user(self.person).sudo().work_email
        self.assertFalse(self.access.studio_explain('people', self.person.id, 'hr.employee', self.employee.id, field_name='work_email')['allowed'])
        self.assertTrue(self.access.studio_explain('people', self.person.id, 'hr.employee', self.other_employee.id, field_name='work_email')['allowed'])

    def test_team_scope_uses_reporting_hierarchy(self):
        self.other_employee.write({'parent_id': self.employee.id})
        self.grant(); self.policy(read='team')
        records = self.env['hr.employee'].with_user(self.person).search([('id', 'in', (self.employee | self.other_employee).ids)])
        self.assertEqual(set(records.ids), set((self.employee | self.other_employee).ids))

    def test_company_boundary_survives_all_scope(self):
        company = self.env['res.company'].create({'name': 'Studio second company'})
        employee = self.env['hr.employee'].create({'name': 'Outside company', 'company_id': company.id})
        self.grant(); self.policy(read='all')
        with self.assertRaises(AccessError): employee.with_user(self.person).read(['name'])
        with self.assertRaises(AccessError): _ = employee.with_user(self.person).sudo().name
        self.assertFalse(self.env['hr.employee'].with_user(self.person).search([('id', '=', employee.id)]))

    def test_reasoned_reveal_is_for_signed_in_user_and_audited(self):
        self.ability.write({'group_ids': [(4, self.env.ref('hr.group_hr_user').id)]})
        self.employee.write({'private_email': 'sensitive@example.invalid'})
        self.grant(); self.policy(fields={'name': 'edit', 'private_email': 'masked'}, reveal=True)
        record = self.employee.with_user(self.person)
        with self.assertRaises(AccessError): record.read(['private_email'])
        with self.assertRaises(AccessError): _ = record.sudo().private_email
        with self.assertRaises(UserError): self.env['pb.access'].with_user(self.person).studio_reveal('hr.employee', record.id, 'private_email', '')
        result = self.env['pb.access'].with_user(self.person).studio_reveal('hr.employee', record.id, 'private_email', 'Verify contact with employee')
        self.assertEqual(result['value'], 'sensitive@example.invalid')
        event = self.env['pb.access.event'].browse(result['receipt'])
        self.assertEqual(event.actor_id, self.person)
        self.assertNotIn('sensitive@example.invalid', str(event.details))
        with self.assertRaises(AccessError): record.read(['private_email'])

    def test_create_input_is_separate_from_edit_permission(self):
        self.ability.write({'group_ids': [(4, self.env.ref('hr.group_hr_user').id)]})
        self.employee.write({'user_id': False})
        self.grant(); self.policy(fields={'name': 'edit', 'mobile_phone': 'view'}, create_fields=['name', 'mobile_phone'])
        record = self.env['hr.employee'].with_user(self.person).create({'name': 'Created by profile', 'user_id': self.person.id,
            'company_id': self.company.id, 'mobile_phone': '0123456789'})
        self.assertEqual(record.mobile_phone, '0123456789')
        with self.assertRaises(AccessError): record.write({'mobile_phone': '999'})

    def test_attachment_download_has_its_own_control(self):
        attachment = self.env['ir.attachment'].create({'name': 'Studio evidence.txt', 'res_model': 'hr.employee',
            'res_id': self.employee.id, 'raw': b'private evidence', 'mimetype': 'text/plain'})
        self.grant(); self.policy(download=False)
        with self.assertRaises(AccessError): attachment.with_user(self.person).read(['raw'])
        self.policy(download=True)
        attachment.with_user(self.person)._studio_download_check()

    def test_owner_revoked_after_submission_cannot_apply(self):
        self.access.studio_set_owner('people', self.other.id, self.role.ids, True, 'Module owner')
        scoped = self.env['pb.access'].with_user(self.other)
        profile = self.publish_profile()
        request = scoped.studio_submit_assignment('people', profile.id, self.person.ids, False, 'Assignment')
        self.access.studio_set_owner('people', self.other.id, [], False, 'Owner removed')
        with self.assertRaises(AccessError): self.review.studio_decide('people', request['id'], True, 'No longer authorized')
        self.assertNotIn(self.group, self.person.all_group_ids)

    def test_referenced_role_change_invalidates_assignment_review(self):
        profile = self.publish_profile()
        request = self.access.studio_submit_assignment('people', profile.id, self.person.ids, False, 'Assign latest package')
        self.policy()
        with self.assertRaises(UserError): self.review.studio_decide('people', request['id'], True, 'Role changed')
        self.assertNotIn(self.group, self.person.all_group_ids)

    def test_payroll_conflict_includes_direct_baseline_grants(self):
        officer = self.env.ref('pb_hr_payroll_base.group_payroll_base_officer', raise_if_not_found=False)
        final = self.env['pb.role.profile'].search([('ability_ids.technical_key', '=', 'payroll-final-approver')], limit=1)
        if not officer or not final:
            self.skipTest('Payroll catalogue is not installed')
        self.person.write({'group_ids': [(4, officer.id)]})
        self.assertTrue(self.access._studio_conflicts(self.person, final))

    def test_no_signed_in_person_has_no_policy(self):
        """Sign-in runs on auth='none' routes, where the environment has no user.
        Guarded models must answer there instead of failing on the empty user."""
        from odoo import api
        env = api.Environment(self.env.cr, None, {})
        self.assertFalse(env.user)
        self.assertEqual(env['pb.access']._studio_policy_sources('hr.employee'), [])
        env['hr.employee'].sudo().search_count([('user_id', '=', self.person.id)], limit=1)

