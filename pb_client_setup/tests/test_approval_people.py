"""Real Matrix saves from the administrator's review. No demo data."""
from datetime import timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

from odoo import Command, SUPERUSER_ID, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tools.misc import format_date

from ..models.setting_adapters import adapter_for


def rows(*items):
    return dict(rows=list(items))


@tagged('post_install', '-at_install')
class TestApprovalPeople(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.company = cls.env['res.company'].create({'name': 'Sample workshop'})
        cls.env.user.write({'company_ids': [Command.link(cls.company.id)]})
        cls.service = cls.env['pb.cs.plan'].with_company(cls.company).with_context(lang='en_US')
        cls.plan = cls.service._admin_plan()
        cls.plan.area_ids.write({'enabled': True})
        cls.holders = cls.service.env.ref('pb_client_setup.q_ar_03')._pack()
        cls.cover = cls.service.env.ref('pb_client_setup.q_ar_04')._pack()
        cls.route = cls.service.env.ref('pb_client_setup.q_ap_17')
        cls.first = cls.person('first')
        cls.second = cls.person('second')
        cls.third = cls.person('third')

    @classmethod
    def person(cls, key, company=None):
        company = company or cls.company
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Sample reviewer ' + key, 'login': key + '-people@example.invalid',
            'company_id': company.id, 'company_ids': [Command.set(company.ids)],
            'group_ids': [Command.set(cls.env.ref('base.group_user').ids)]})

    def setUp(self):
        super().setUp()
        if self.holders.model not in self.env:
            self.skipTest('Approval Matrix is optional.')
        self.matrix = self.service.env[self.holders.model]
        self.matrix.clear_responsibility(self.company.id, 'finance', '')
        self.matrix.clear_responsibility(self.company.id, 'hr_lead', '')
        self.draft = self.service._save_answer(self.route.id, 0, 'save', dict(
            mode='steps', steps=[dict(who='role', role='finance')],
            limit=dict(fact='amount', value=50, step=dict(who='role', role='hr_lead'))))
        self.single = dict(role='finance', holder=self.first.id, backup=self.second.id)
        self.pool = dict(role='hr_lead', people=[self.third.id, self.first.id])
        today = fields.Date.context_today(self.plan)
        self.away = dict(principal=self.first.id, delegate=self.second.id, roles=['finance'],
                         date_from=str(today), date_to=str(today + timedelta(days=5)), reason='Annual leave')

    def confirm(self, pack, value):
        return self.service._save_answer(pack.question.id, 0, 'confirm', value)

    def review(self):
        row, = self.service.review_settings()['rows']
        return row

    def change(self, action='apply', ticks=None):
        review = self.service.review_settings()
        row, = review['rows']
        if ticks is None:
            ticks = [warning['code'] for warning in row.get('confirmations', [])]
        return self.service.change_review(review['token'], action, row['id'], {'confirm': ticks})['rows'][0]

    def saved(self, answer):
        return self.env['pb.cs.requirement'].search([
            ('answer_id', '=', answer.id), ('revision', '=', answer.revision)])

    def seat(self, role='finance'):
        return self.env['biz.approval.responsibility'].search([
            ('company_id', '=', self.company.id), ('role_key', '=', role), ('scope_key', '=', '')])

    def test_choices_include_published_routes_and_draft_limits(self):
        options = self.holders.choices(self.company)['roles']
        self.assertIn('approver', options)
        self.assertNotIn('platform_owner', options)
        for role in ('finance', 'hr_lead'):
            self.assertIn(self.route.name, options[role]['needed_for'])
        self.assertTrue(options['hr_lead']['pool'])
        unused = self.env['biz.approval.role'].create(dict(name='Sample checker', key='sample_checker'))
        options = self.holders.choices(self.company)['roles']
        self.assertFalse(options[unused.key]['needed_for'])
        self.assertLess(list(options).index('finance'), list(options).index(unused.key))
        self.service._save_answer(self.route.id, self.draft.revision, 'save', dict(
            mode='steps', steps=[dict(who='role', role=unused.key)]))
        self.assertIn(self.route.name, self.holders.choices(self.company)['roles'][unused.key]['note'])
        self.assertNotIn('finance', [k for k, r in self.holders.choices(self.company)['roles'].items()
                                     if self.route.name in r['needed_for']])

    def change_one(self, answer, action='apply'):
        review = self.service.review_settings()
        row = next(item for item in review['rows'] if item['id'] == answer.id)
        ticks = [w['code'] for w in row.get('confirmations', [])]
        result = self.service.change_review(review['token'], action, answer.id, {'confirm': ticks})
        return next(item for item in result['rows'] if item['id'] == answer.id)

    def test_holder_prerequisite_follows_the_corrected_route(self):
        role = self.env['biz.approval.role'].create(dict(name='Extra check', key='sample_extra'))
        corrected = dict(mode='steps', steps=[dict(who='role', role=role.key)])
        decision = self.env['pb.cs.requirement'].create(dict(answer_id=self.draft.id, revision=self.draft.revision,
            decision='accepted', reviewed=corrected, accepted_correction=corrected))
        self.assertIn(self.route.name, self.holders._needed(self.company)[role.key])
        decision.released_reviewed = True
        self.assertNotIn(role.key, self.holders._needed(self.company))

    def test_draft_role_removed_before_saving_holders(self):
        role = self.env['biz.approval.role'].create(dict(name='Extra check', key='sample_extra'))
        prior = self.env['biz.approval.role'].create(dict(name='Earlier check', key='sample_earlier'))
        correction = dict(mode='steps', steps=[dict(who='role', role=prior.key)])
        self.service._save_answer(self.route.id, self.draft.revision, 'save', dict(
            mode='steps', steps=[dict(who='role', role='finance')]))
        self.env['pb.cs.requirement'].create(dict(answer_id=self.draft.id, revision=self.draft.revision,
            decision='accepted', reviewed=correction, accepted_correction=correction,
            correction_base=dict(value=self.draft.value)))
        self.assertIn(self.route.name, self.holders._needed(self.company)[prior.key])
        self.service._save_answer(self.route.id, self.draft.revision, 'save', dict(
            mode='steps', steps=[dict(who='role', role=role.key)]))
        self.assertEqual(self.draft._current_requirement().accepted_correction, correction)
        needed = self.holders._needed(self.company)
        self.assertNotIn(prior.key, needed)
        self.assertIn(self.route.name, needed[role.key])
        answer = self.confirm(self.holders, rows(dict(role=role.key, holder=self.first.id)))
        self.service._save_answer(self.route.id, self.draft.revision, 'save', dict(mode='keep'))
        self.assertFalse(self.holders.choices(self.company)['roles'][role.key]['needed_for'])
        self.assertTrue(self.plan._pack_confirmed(answer, self.holders))
        self.assertTrue(self.change_one(answer)['can_undo'])
        self.assertEqual(self.seat(role.key).user_id, self.first)

    def test_later_route_publication_does_not_remove_holders_undo(self):
        role = self.env['biz.approval.role'].create(dict(name='Extra check', key='sample_extra'))
        route = self.service._save_answer(self.route.id, self.draft.revision, 'confirm', dict(
            mode='steps', steps=[dict(who='role', role=role.key)]))
        answer = self.confirm(self.holders, rows(dict(role=role.key, holder=self.first.id)))
        self.assertTrue(self.change_one(answer)['can_undo'])
        self.assertTrue(self.change_one(route)['can_undo'])
        self.assertTrue(self.holders.choices(self.company)['roles'][role.key]['needed_for'])
        route = self.service._save_answer(self.route.id, route.revision, 'confirm', dict(
            mode='steps', steps=[dict(who='manager')]))
        self.assertTrue(self.change_one(route)['can_undo'])
        self.assertFalse(self.holders.choices(self.company)['roles'][role.key]['needed_for'])
        self.assertTrue(self.plan._pack_confirmed(answer, self.holders))
        self.assertEqual(self.change_one(answer, 'undo')['kind'], 'draft')
        self.assertFalse(self.seat(role.key))

    def test_administrator_can_save_and_undo_people_cover_and_route(self):
        admin = self.person('admin')
        admin.write({'group_ids': [Command.link(self.env.ref(xmlid).id) for xmlid in (
            'base.group_system', 'biz_approval_workflow.group_approval_admin')]})
        holder = self.confirm(self.holders, rows(self.single))
        cover = self.confirm(self.cover, rows(self.away))
        route = self.service._save_answer(self.route.id, self.draft.revision, 'confirm', dict(
            mode='steps', steps=[dict(who='role', role='finance')]))
        self.service = self.service.with_user(admin).with_context(allowed_company_ids=self.company.ids)
        self.assertFalse(self.service.env.su)
        for answer in (holder, cover, route):
            result = self.change_one(answer)
            self.assertTrue(result['can_undo'], result)
        self.assertEqual(self.seat().user_id, self.first)
        self.assertEqual(self.cover._active(self.company).set_by_uid, admin)
        self.assertTrue(self.route._pack().equal(self.route._pack().current(self.company), route.value))
        for answer in (route, cover, holder):
            self.assertEqual(self.change_one(answer, 'undo')['kind'], 'draft')
        self.assertFalse(self.seat())
        self.assertFalse(self.cover._active(self.company))

    def test_clear_seeded_appointment_and_restore_its_start_and_note(self):
        start = fields.Date.context_today(self.plan) - timedelta(days=2)
        note = 'Taken from whoever did this job before approvals were switched on.'
        self.matrix.set_responsibility(self.company.id, 'finance', '', self.third.id,
                                       date_from=start, note=note, backup_user_id=self.second.id)
        self.confirm(self.holders, rows(dict(role='finance', clear=True)))
        self.assertTrue(self.change()['can_undo'])
        self.assertFalse(self.seat())
        self.change('undo')
        self.assertEqual((self.seat().user_id, self.seat().backup_user_id), (self.third, self.second))
        self.assertEqual((self.seat().date_from, self.seat().note), (start, note))

    def test_earlier_backup_does_not_become_a_group_member(self):
        roles = self.holders.choices(self.company)['roles']
        names = ', '.join([self.first.name, self.second.name])
        row = {'0': self.company.name, '1': '', '2': roles['finance']['label'], '3': names}
        converted = self.holders.from_answer(rows(row))['rows'][0]
        self.assertEqual((converted['holder'], converted['backup']), (self.first.id, self.second.id))
        with self.assertRaises(UserError):
            self.holders.from_answer(rows(dict(row, **{'4': 'Unexpected'})))
        row['2'] = roles['hr_lead']['label']
        with self.assertRaises(UserError):
            self.holders.from_answer(rows(row))
        self.assertEqual(self.holders.from_sheet(rows(row))['rows'][0]['people'], [self.first.id, self.second.id])

    def test_clear_seeded_group_warns_when_old_backup_cannot_be_restored(self):
        role = self.env['biz.approval.role'].search([('key', '=', 'hr_lead')])
        self.env['biz.approval.responsibility'].create(dict(
            company_id=self.company.id, role_id=role.id, scope_key='', scope_label=self.company.name,
            user_id=self.first.id, backup_user_id=self.second.id,
            date_from=fields.Date.context_today(self.plan), note='Previous group'))
        self.confirm(self.holders, rows(dict(role='hr_lead', clear=True)))
        card = self.review()
        self.assertIn('old backup', str(card['change_notes']))
        self.assertIn('old backup', str(card['after_lines']))
        saved = self.change()
        self.assertFalse(self.seat('hr_lead'))
        self.assertFalse(saved['can_undo'])
        self.assertIn('old backup', saved['undo_blocked'])
        with self.assertRaisesRegex(UserError, 'old backup'):
            self.change('undo')

    def test_division_save_is_scoped_and_undo_leaves_company_holder_alone(self):
        def division(company):
            area = self.env['pb.division'].create(dict(name=company.name))
            department = self.env['hr.department'].create(dict(name='Sample department', company_id=company.id))
            self.env['pb.division.link'].create(dict(division_id=area.id, department_id=department.id))
            return 'division:%s' % area.id

        local = division(self.company)
        foreign = division(self.env['res.company'].create(dict(name='Another employer')))
        scopes = self.holders.choices(self.company)['scopes']
        self.assertIn(local, scopes)
        self.assertNotIn(foreign, scopes)
        with self.assertRaises(UserError):
            self.holders.clean(rows(dict(self.single, scope=foreign)))
        self.matrix.set_responsibility(self.company.id, 'finance', '', self.third.id)
        self.confirm(self.holders, rows(dict(self.single, scope=local)))
        self.assertTrue(self.change()['can_undo'])
        self.assertEqual(self.seat().user_id, self.third)
        local_seat = self.env['biz.approval.responsibility'].search([
            ('company_id', '=', self.company.id), ('role_key', '=', 'finance'), ('scope_key', '=', local)])
        self.assertEqual(local_seat.user_id, self.first)
        self.change('undo')
        self.assertFalse(local_seat.active)
        self.assertEqual(self.seat().user_id, self.third)

    def test_grouping_by_employer_shows_only_this_company(self):
        self.env['ir.config_parameter'].sudo().set_param('pb_group.groupings', '1')
        other = self.env['res.company'].create(dict(name='Other grouping employer'))
        grouping = self.env['pb.grouping'].search([('field_name', '=', 'company_id'), ('state', '=', 'live')])
        if not grouping:
            grouping = self.env['pb.grouping'].create(dict(name='Employer', field_name='company_id', state='live'))
        for company in (self.company, other):
            self.env['hr.employee'].create(dict(name='Sample employee', company_id=company.id))
            unit = grouping._make_value(str(company.id), company.name).unit_id
            key = 'unit:%s' % unit.id
            scopes = self.holders._scopes(self.company)
            self.assertEqual(key in scopes, company == self.company)
            if company == other:
                with self.assertRaises(UserError):
                    self.holders.clean(rows(dict(self.single, scope=key)))

    def test_restricted_users_are_not_choices_or_name_matches(self):
        support = self.person('private-support')
        self.env['ir.config_parameter'].sudo().set_param('pb_tenancy.recovery_login', support.login)
        former = self.person('former')
        former.active = False
        portal = self.person('portal')
        portal.write({'group_ids': [Command.set(self.env.ref('base.group_portal').ids)]})
        self.assertTrue(portal.share)
        pack = self.route._pack()
        for user in (support, former, portal, self.env['res.users'].browse(SUPERUSER_ID)):
            self.assertNotIn(user.id, [r['id'] for r in pack.person_choices(user.name)])
            for value in (user.id, user.name):
                for target, item in [
                        (self.holders, dict(self.single, holder=value)),
                        (self.holders, dict(self.single, backup=value)),
                        (self.holders, dict(self.pool, people=[value])),
                        (self.cover, dict(self.away, delegate=value)),
                        (self.cover, dict(self.away, principal=value))]:
                    with self.subTest(user=user.id, item=item), self.assertRaises(UserError):
                        target.clean(rows(item))
            with self.assertRaises(UserError):
                pack.clean(dict(mode='steps', steps=[dict(who='person', person=user.id)]))
            route = dict(mode='steps', steps=[dict(who='person', person=user.name)])
            if user == portal:
                with self.assertRaisesRegex(UserError, 'has an employee sign-in only'):
                    pack.clean(route)
            else:
                self.assertTrue(pack.unresolved(pack.clean(route)))
        self.matrix.set_responsibility(self.company.id, 'finance', '', support.id)
        answer = self.confirm(self.holders, rows(self.single))
        view = self.plan._pack_client_view(self.holders.question, answer)
        self.assertNotIn(support.name, str(view))
        self.assertNotIn('Platform support', str(view))
        self.assertIn('Nobody yet', str(view['before_lines']))
        self.assertEqual(view['steps'][0]['choices']['roles']['finance']['today'][''], ['Nobody yet'])
        self.assertFalse(pack.choices(self.company)['roles']['finance']['held'])
        self.assertIn('Held by Payobook support for now', str(self.review()['before_lines']))
        self.assertTrue(self.change()['can_undo'])
        self.change('undo')
        self.assertEqual(self.seat().user_id, support)
        self.assertFalse(self.seat().backup_user_id)

    def test_previous_members_do_not_bypass_permission_or_staff_checks(self):
        ordinary = self.matrix.with_user(self.first).with_company(self.company)
        with self.assertRaises(AccessError):
            ordinary._set_responsibility(self.company.id, 'finance', '', SUPERUSER_ID,
                                         previous_members=[SUPERUSER_ID])
        self.second.active = False
        with self.assertRaises(UserError):
            self.matrix._set_responsibility(self.company.id, 'finance', '', self.second.id,
                                            previous_members=self.second.ids)
        self.assertFalse(self.seat())

    def test_undo_restores_the_system_placeholder_without_offering_it(self):
        role = self.env.ref('pb_approval_config.role_finance')
        self.env['biz.approval.responsibility'].create(dict(
            role_id=role.id, company_id=self.company.id, user_id=SUPERUSER_ID, note='Original seat'))
        with self.assertRaises(UserError):
            self.holders.clean(rows(dict(self.single, holder=SUPERUSER_ID)))
        self.confirm(self.holders, rows(self.single))
        self.assertTrue(self.change()['can_undo'])
        self.change('undo')
        self.assertEqual((self.seat().user_id.id, self.seat().note), (SUPERUSER_ID, 'Original seat'))

    def test_support_alone_is_missing_even_on_two_money_steps(self):
        support = self.person('recovery-only')
        self.env['ir.config_parameter'].sudo().set_param('pb_tenancy.recovery_login', support.login)
        for role in ('finance', 'hr_lead'):
            self.matrix.set_responsibility(self.company.id, role, '', support.id)
        pack = self.route._pack()
        pack.process.write(dict(bulk_ok=False, money=True))
        value = dict(mode='steps', steps=[dict(who='role', role=key) for key in ('finance', 'hr_lead')])
        self.assertIn('Nobody holds', pack.blocked(self.company, value))
        pack.administrator = True
        self.assertIn('Held by Payobook support for now', pack.blocked(self.company, value))
        self.matrix.set_responsibility(self.company.id, 'finance', '', self.first.id)
        self.matrix.set_responsibility(self.company.id, 'hr_lead', '', support.id,
                                       pool_user_ids=[support.id, self.first.id])
        self.assertIn('same person', pack.blocked(self.company, value))
        today = self.holders.client_steps({})[0]['choices']['roles']['hr_lead']['today']['']
        self.assertEqual(today, [self.first.name])

    def test_employee_and_login_names_match_in_all_person_boxes(self):
        staff = self.service.env['hr.employee'].create(dict(
            name='Workshop staff alias', company_id=self.company.id, user_id=self.first.id))
        name = '  ' + staff.name.upper() + '  '
        route = self.route._pack()
        self.assertEqual(route.clean(dict(mode='steps', steps=[dict(who='person', person=name)]))[
            'steps'][0]['person'], self.first.id)
        self.assertEqual(self.holders.clean(rows(dict(self.single, holder=name))),
                         rows(dict(self.single, scope='')))
        self.assertEqual(self.cover.clean(rows(dict(self.away, principal=name))), rows(self.away))
        self.assertEqual(self.cover.clean(rows(dict(self.away, principal=self.first.name))), rows(self.away))
        self.assertEqual(self.holders.clean(rows(dict(self.pool, people=[self.third.id, name]))),
                         rows(dict(self.pool, scope='')))

    def test_unlinked_employee_does_not_hide_a_staff_sign_in(self):
        self.first.email = 'approval-team@example.invalid'
        self.service.env['hr.employee'].create(dict(name=self.first.name, company_id=self.company.id))
        for value in (self.first.name.upper(), self.first.email.upper(), self.first.login):
            with self.subTest(value=value):
                step = self.route._pack().clean(dict(mode='steps', steps=[dict(who='person', person=value)]))
                self.assertEqual(step['steps'][0]['person'], self.first.id)
                self.assertEqual(self.holders.clean(rows(dict(self.single, holder=value))),
                                 rows(dict(self.single, scope='')))
                self.assertEqual(self.cover.clean(rows(dict(self.away, principal=value))), rows(self.away))

    def test_employee_sign_in_explained_and_supervisor_shown_consistently(self):
        portal = self.person('supervisor')
        portal.write({'group_ids': [Command.set(self.env.ref('base.group_portal').ids)],
                      'approval_supervisor_company_ids': [Command.set(self.company.ids)]})
        self.service.env['hr.employee'].create(dict(
            name=portal.name, company_id=self.company.id, user_id=portal.id))
        route = self.route._pack()
        for value in (portal.name, portal.login, portal.id):
            for pack, payload in [
                    (route, dict(mode='steps', steps=[dict(who='person', person=value)])),
                    (self.holders, rows(dict(self.single, holder=value))),
                    (self.holders, rows(dict(self.single, backup=value))),
                    (self.holders, rows(dict(self.pool, people=[value]))),
                    (self.cover, rows(dict(self.away, principal=value))),
                    (self.cover, rows(dict(self.away, delegate=value)))]:
                with self.subTest(value=value, payload=payload), self.assertRaises(UserError) as refusal:
                    pack.clean(payload)
                self.assertIn(portal.name + ' has an employee sign-in only. Approvers need a staff sign-in.',
                              str(refusal.exception))
        self.matrix.set_responsibility(self.company.id, 'finance', '', portal.id)
        today = self.holders.client_steps({})[0]['choices']['roles']['finance']['today']['']
        self.assertEqual(today, ['Nobody yet'])
        self.assertEqual(route.choices(self.company)['roles']['finance']['note'], today[0])
        pool = rows(dict(self.pool, scope='', people=[portal.id, self.first.id]))
        self.assertEqual(self.holders.lines(pool, self.company)[0][1], self.first.name)

    def test_employee_without_login_refusal_identifies_line_and_box(self):
        name = 'Sample worker without access'
        self.service.env['hr.employee'].create(dict(name=name, company_id=self.company.id))
        for pack, payload, address in [
                (self.cover, rows(self.away, dict(self.away, principal=name)), dict(row=1, field='principal')),
                (self.cover, rows(dict(self.away, delegate=name)), dict(row=0, field='delegate')),
                (self.holders, rows(dict(self.single, backup=name)), dict(row=0, field='backup')),
                (self.holders, rows(dict(self.pool, people=[self.first.id, name])), dict(row=0, field='member-1')),
                (self.route._pack(), dict(mode='steps', steps=[dict(who='person', person=name)]),
                 dict(route=self.route.id, field='step-0'))]:
            with self.subTest(field=address), self.assertRaises(UserError) as refusal:
                pack.clean(payload)
            self.assertIn(name + ' has no sign-in yet. Approvers need a sign-in.', str(refusal.exception))
            self.assertEqual(refusal.exception.approval_box, address)

    def test_holder_and_pool_need_acknowledgement_even_on_undo(self):
        value = self.holders.clean(rows(self.single, self.pool))
        before = self.holders.current(self.company, value)
        answer = self.confirm(self.holders, value)
        review = self.service.review_settings()
        self.assertIn('already waiting', review['rows'][0]['confirmations'][0]['message'])
        batch = self.service.change_review(review['token'], 'update', value=[answer.id])
        self.assertEqual(batch['batch_summary']['saved'], 0)
        for ticks in ([], ['different'], ['waiting', 'extra']):
            self.assertTrue(self.change(ticks=ticks)['issue'])
            self.assertEqual(self.holders.current(self.company, value), before)
        result = self.change()
        self.assertTrue(result['can_undo'], result)
        self.assertEqual(self.saved(answer).before['value'], before)
        self.assertEqual(self.saved(answer).reviewed, value)
        self.assertEqual(self.holders.current(self.company, value), value)
        self.assertEqual(self.seat().backup_user_id, self.second)
        self.assertEqual(set(self.seat('hr_lead')._members().ids), set(self.pool['people']))
        self.assertFalse(self.seat('hr_lead').backup_user_id)
        with self.assertRaises(UserError):
            self.change('undo', ticks=[])
        self.assertEqual(self.holders.current(self.company, value), value)
        self.change('undo')
        self.assertEqual(self.holders.current(self.company, value), before)
        self.assertFalse(self.seat() | self.seat('hr_lead'))

    def test_preserve_dated_holder_and_restore_backup_and_pool(self):
        start = fields.Date.context_today(self.plan) - timedelta(days=1)
        self.matrix.set_responsibility(self.company.id, 'finance', '', self.third.id,
                                       backup_user_id=self.first.id, date_from=start, note='Original')
        self.matrix.set_responsibility(self.company.id, 'hr_lead', '', self.second.id,
                                       pool_user_ids=[self.second.id, self.first.id])
        value = self.holders.clean(rows(self.single, self.pool))
        before = self.holders.current(self.company, value)
        self.confirm(self.holders, value)
        self.assertTrue(self.change()['can_undo'])
        self.assertEqual(self.seat().date_from, start)
        self.assertFalse(self.seat().note)
        self.change('undo')
        self.assertEqual(self.holders.current(self.company, value), before)
        self.assertEqual(self.seat().date_from, start)
        self.assertEqual(self.seat().note, 'Original')

    def test_explicit_clear_and_already_set(self):
        self.matrix.set_responsibility(self.company.id, 'finance', '', self.first.id)
        answer = self.confirm(self.holders, rows(dict(role='finance', clear=True)))
        result = self.change()
        self.assertTrue(result['can_undo'], result)
        self.assertFalse(self.saved(answer).records)
        self.assertTrue(self.review()['can_undo'])
        self.assertFalse(self.seat())
        self.change('undo')
        self.assertEqual(self.seat().user_id, self.first)
        self.service._save_answer(self.holders.question.id, answer.revision, 'confirm',
                                  rows(dict(role='finance', holder=self.first.id)))
        self.assertTrue(self.review()['already'])
        self.assertFalse(self.review()['can_undo'])

    def test_holder_changed_or_replaced_blocks_undo(self):
        self.confirm(self.holders, rows(self.single))
        self.assertTrue(self.change()['can_undo'])
        self.matrix.set_responsibility(self.company.id, 'finance', '', self.third.id)
        self.assertFalse(self.review()['can_undo'])
        self.assertIn('changed this responsibility', self.review()['undo_blocked'])
        with self.assertRaisesRegex(UserError, 'changed this responsibility'):
            self.change('undo')
        self.matrix.clear_responsibility(self.company.id, 'finance', '')
        self.matrix.set_responsibility(self.company.id, 'finance', '', self.first.id, backup_user_id=self.second.id)
        self.assertFalse(self.review()['can_undo'])
        with self.assertRaises(UserError):
            self.change('undo')

    def test_dated_appointments_are_not_overwritten(self):
        today = fields.Date.context_today(self.plan)
        self.matrix.set_responsibility(self.company.id, 'finance', '', self.first.id, date_from=today)
        earlier = self.seat().copy(dict(date_from=today - timedelta(days=3), date_to=today - timedelta(days=1)))
        self.confirm(self.holders, rows(self.single))
        self.assertIn('dates', self.review()['blocked'])
        with self.assertRaises(UserError):
            self.change()
        self.assertEqual(len(self.seat()), 2)
        self.assertEqual(earlier.date_to, today - timedelta(days=1))

    def test_old_review_token_cannot_overwrite_another_holder(self):
        answer = self.confirm(self.holders, rows(self.single))
        previous = self.service.review_settings()
        self.matrix.set_responsibility(self.company.id, 'finance', '', self.third.id)
        with self.assertRaises(UserError):
            self.service.change_review(previous['token'], 'apply', answer.id, {'confirm': ['waiting']})
        self.assertEqual(self.seat().user_id, self.third)

    def test_translated_role_labels_do_not_change_the_targets(self):
        self.env['res.lang']._activate_lang('vi_VN')
        role = self.env.ref('pb_approval_config.role_finance')
        role.with_context(lang='vi_VN').write({'name': 'Người duyệt tài chính'})
        translated = self.holders.question.with_context(lang='vi_VN')._pack()
        self.assertEqual(translated.clean(rows(self.single)), self.holders.clean(rows(self.single)))
        self.assertIn('Người duyệt tài chính', translated.preview(rows(self.single)))
        self.confirm(self.holders, rows(self.single))
        self.assertTrue(self.change()['can_undo'])
        self.assertEqual(translated.current(self.company, translated.clean(rows(self.single))),
                         self.holders.clean(rows(self.single)))

    def test_reject_wrong_shape_scope_and_duplicate_people(self):
        for bad in [rows(self.single, self.single), rows(dict(self.single, scope='division:0')),
                    rows(dict(self.single, date_to='2027-01-01')), rows(dict(self.single, backup=self.first.id)),
                    rows(dict(self.single, role='platform_owner')), rows(dict(self.single, holder=True)),
                    rows(dict(self.pool, backup=self.first.id)), rows(dict(self.pool, people=[])),
                    rows(dict(self.pool, people=[self.first.id, self.first.name])),
                    rows(dict(self.single, role='hr_lead')), rows(dict(self.single, clear=True))]:
            with self.subTest(bad=bad), self.assertRaises(UserError):
                self.holders.clean(bad)

    def test_wrong_holder_rolls_back_all_rows(self):
        original = type(self.matrix).set_responsibility

        def wrong(service, company_id, role_key, scope_key, user_id, **kw):
            if role_key == 'hr_lead':
                user_id = self.second.id
                kw['pool_user_ids'] = [user_id]
            return original(service, company_id, role_key, scope_key, user_id, **kw)

        self.confirm(self.holders, rows(self.single, self.pool))
        with patch.object(type(self.matrix), 'set_responsibility', wrong):
            self.assertTrue(self.change()['issue'])
        self.assertFalse(self.seat() | self.seat('hr_lead'))

    def test_cover_read_back_and_stop_only_new_cover(self):
        existing = self.matrix.set_delegation(dict(
            company_id=self.company.id, principal_user_id=self.first.id, delegate_user_id=self.second.id,
            date_from=self.away['date_from'], date_to=self.away['date_to'], reason=self.away['reason'],
            role_ids=self.env.ref('pb_approval_config.role_finance').ids))
        extra = dict(self.away, principal=self.third.id, roles='all')
        value = self.cover.clean(rows(self.away, extra))
        answer = self.confirm(self.cover, value)
        row = self.review()
        self.assertIn('only ended early', str(row['change_notes']))
        self.assertIn('only ended early', str(row['after_lines']))
        self.assertNotIn('only ended early', str(self.plan._pack_client_view(self.cover.question, answer)))
        self.assertEqual(len(self.cover._active(self.company)), 1)
        self.assertTrue(self.change()['can_undo'])
        self.assertEqual(self.cover.current(self.company, value), value)
        created = self.env['biz.approval.delegation'].browse(self.saved(answer).records)
        self.assertEqual(len(created), 1)
        self.assertEqual(created.principal_user_id, self.third)
        self.assertEqual(created.set_by_uid, self.env.user)
        self.change('undo')
        self.assertEqual(created.state, 'revoked')
        self.assertEqual(self.cover._active(self.company).ids, [existing['id']])

    def test_cover_requires_a_choice_and_cannot_already_have_ended(self):
        yesterday = str(fields.Date.context_today(self.plan) - timedelta(days=1))
        for bad in [dict(self.away, roles=[]), dict(self.away, roles=None),
                    dict(self.away, date_from=yesterday, date_to=yesterday)]:
            with self.subTest(bad=bad), self.assertRaises(UserError):
                self.confirm(self.cover, rows(bad))
        self.assertFalse(self.cover._active(self.company))
        self.confirm(self.cover, rows(dict(self.away, roles='all')))
        self.assertTrue(self.change()['can_undo'])
        self.assertFalse(self.cover._active(self.company).role_ids)

    def test_cover_rejects_chains_dates_and_missing_reason(self):
        for bad in [rows(dict(self.away, delegate=self.first.id)), rows(dict(self.away, reason='  ')),
                    rows(dict(self.away, date_from=False)), rows(dict(self.away, date_to='not a date')),
                    rows(dict(self.away, date_from=self.away['date_to'], date_to=self.away['date_from'])),
                    rows(dict(self.away, roles=['unknown'])), rows(self.away, self.away),
                    rows(self.away, dict(self.away, principal=self.second.id, delegate=self.third.id))]:
            with self.subTest(bad=bad), self.assertRaises(UserError):
                self.cover.clean(bad)
        self.confirm(self.cover, rows(self.away))
        self.matrix.set_delegation(dict(company_id=self.company.id, principal_user_id=self.second.id,
                                        delegate_user_id=self.third.id, date_from=self.away['date_to'],
                                        date_to=self.away['date_to'], reason='Training'))
        self.assertIn('pass it on', self.review()['blocked'])
        with self.assertRaises(UserError):
            self.change()

    def test_ended_or_changed_cover_refuses_undo(self):
        answer = self.confirm(self.cover, rows(self.away))
        self.assertTrue(self.change()['can_undo'])
        ident, = self.saved(answer).records
        record = self.env['biz.approval.delegation'].browse(ident)
        record.write({'reason': 'Changed in settings'})
        self.assertFalse(self.review()['can_undo'])
        with self.assertRaises(UserError):
            self.change('undo')
        self.matrix.end_delegation(ident)
        with self.assertRaises(UserError):
            self.change('undo')
        self.assertEqual(record.state, 'revoked')

    def test_matching_cover_never_grants_undo_of_someone_elses_work(self):
        existing = self.matrix.set_delegation(dict(
            company_id=self.company.id, principal_user_id=self.first.id, delegate_user_id=self.second.id,
            date_from=self.away['date_from'], date_to=self.away['date_to'], reason=self.away['reason']))
        self.confirm(self.cover, rows(dict(self.away, roles='all')))
        self.assertTrue(self.review()['already'])
        self.assertFalse(self.review()['can_undo'])
        with self.assertRaises(UserError):
            self.change('undo')
        self.assertEqual(self.cover._active(self.company).ids, [existing['id']])

    def test_mismatch_rolls_back_cover_and_refuses_failed_stop(self):
        original = type(self.matrix).set_delegation

        def wrong(service, vals):
            return original(service, dict(vals, reason='Different reason'))

        self.confirm(self.cover, rows(self.away))
        with patch.object(type(self.matrix), 'set_delegation', wrong):
            self.assertTrue(self.change()['issue'])
        self.assertFalse(self.cover._active(self.company))
        self.assertTrue(self.change()['can_undo'])
        with patch.object(type(self.matrix), 'end_delegation', return_value={}):
            with self.assertRaises(UserError):
                self.change('undo')
        self.assertEqual(len(self.cover._active(self.company)), 1)

    def test_both_packs_enforce_permission_company_and_live_guard(self):
        other = self.env['res.company'].create({'name': 'Second workshop'})
        self.env.user.write({'company_ids': [Command.link(other.id)]})
        foreign = self.person('elsewhere', other)
        for pack, bad in [
            (self.holders, dict(self.single, holder=foreign.id)),
            (self.holders, dict(self.single, backup=foreign.id)),
            (self.holders, dict(self.pool, people=[self.first.id, foreign.id])),
            (self.cover, dict(self.away, delegate=foreign.id)),
            (self.cover, dict(self.away, principal=foreign.name)),
            (self.cover, dict(self.away, company_id=other.id)),
        ]:
            with self.subTest(bad=bad), self.assertRaises(UserError):
                pack.clean(rows(bad))
        self.plan.write(dict(mode='analyst', analyst_id=self.third.id))
        analyst = self.service.with_user(self.third).with_company(self.company)
        for pack, item in [(self.holders, self.single), (self.cover, self.away)]:
            with self.assertRaises(AccessError):
                pack.apply(rows(item), other)
            with self.assertRaises(AccessError):
                adapter_for(analyst.env, pack.question).apply(rows(item), self.company)
        answer = self.confirm(self.cover, rows(self.away))
        with self.assertRaises(AccessError):
            analyst.change_review(analyst.review_settings()['token'], 'apply', answer.id)
        with patch.object(type(self.matrix), '_can_config', return_value=False):
            self.assertTrue(self.review()['blocked'])
            with self.assertRaises(UserError):
                self.change()
        self.assertTrue(self.change()['can_undo'])
        self.assertFalse(self.cover._active(other))
        with self.assertRaises(AccessError):
            analyst.change_review(analyst.review_settings()['token'], 'undo', answer.id)
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', '1')
        with self.assertRaises(UserError):
            self.change('undo')
        self.assertTrue(self.cover._active(self.company))

    def test_company_and_scope_are_part_of_the_target(self):
        other = self.env['res.company'].create({'name': 'Second workshop'})
        self.env.user.write({'company_ids': [Command.link(other.id)]})
        foreign = self.person('another', other)
        self.matrix.set_responsibility(other.id, 'finance', '', foreign.id)
        self.matrix.set_responsibility(self.company.id, 'finance', 'division:42', self.third.id)
        self.confirm(self.holders, rows(self.single))
        self.assertTrue(self.change()['can_undo'])
        self.assertEqual(self.seat().user_id, self.first)
        self.change('undo')
        untouched = self.env['biz.approval.responsibility'].search([
            ('company_id', 'in', [self.company.id, other.id]), ('role_key', '=', 'finance')])
        self.assertEqual(set(untouched.user_id.ids), {foreign.id, self.third.id})

    def test_workbook_names_and_explicit_cover_reason(self):
        options = self.holders.choices(self.company)['roles']
        text = ' | '.join([self.company.name, '', options['hr_lead']['label'],
                           self.third.name + ', ' + self.first.name])
        self.assertEqual(self.plan._sheet_value(self.holders.question, text), self.holders.clean(rows(self.pool)))
        text = ' | '.join([self.first.name, self.second.name, options['finance']['label'],
                           self.away['date_from'], self.away['date_to'], self.away['reason']])
        self.assertEqual(self.plan._sheet_value(self.cover.question, text), self.cover.clean(rows(self.away)))
        with self.assertRaises(UserError):
            self.cover.from_answer({'rows': [{'0': self.first.name, '1': self.second.name,
                '2': options['finance']['label'], '3': self.away['date_from'], '4': self.away['date_to']}]})

    def test_no_people_or_reasons_in_focused_ai_request(self):
        with patch.object(type(self.plan), '_connection', return_value=True), patch.object(
                type(self.plan), '_remaining_reads', return_value=10), patch.object(
                type(self.plan), '_request_reading', return_value=None) as request:
            self.plan._read_pack_words(self.route, self.route._pack(), dict(mode='keep'), 'keep it')
            request.assert_called_once()
            request.reset_mock()
            for pack, item in [(self.holders, self.single), (self.cover, self.away)]:
                self.assertEqual(self.plan._read_pack_words(pack.question, pack, rows(item), self.first.name),
                                 (rows(item), False))
                answer = self.service._save_answer(pack.question.id, 0, 'clarify', {'words': self.first.name})
                answer = self.service._attach_answer_file(pack.question.id, answer.revision, 'sample.txt', b'private')
                self.assertTrue(answer._explanation())
                self.assertIn(answer.file_ids, self.plan._topic_files(False))
                self.assertFalse(self.plan._inventory(False, pack.question))
            request.assert_not_called()

    def test_retirement_replaces_later_and_keeps_earlier_answers(self):
        old = self.service.env.ref('pb_client_setup.q_ap_20')
        hiring = self.service.env.ref('pb_client_setup.q_hi_01')
        self.assertEqual(old.retired_into, hiring)
        self.assertFalse(adapter_for(self.service.env, old))
        self.assertNotIn(old, self.plan._question_scope(False))
        self.assertIn(hiring, self.plan._question_scope(False))
        history = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=old.id,
            value=rows(dict(kind='manager')), revision=3, state='answered'))
        legacy = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=self.cover.question.id,
            value=rows({'0': self.first.name, '1': self.second.name}), revision=2, state='answered'))
        prior = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=self.holders.question.id,
            value=rows({'0': self.company.name, '3': self.first.name}), revision=1, state='answered'))
        saved = self.env['pb.cs.requirement'].create(dict(answer_id=prior.id, revision=1, decision='updated'))
        path = Path(__file__).parents[1] / 'migrations/19.0.13.1.0/post-migrate.py'
        spec = spec_from_file_location('people_migration', path)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        before = (prior | history).read(['value', 'revision', 'state', 'answered_by'])
        module.migrate(self.env.cr, '19.0.13.0.0')
        module.migrate(self.env.cr, '19.0.13.0.0')
        self.assertEqual((prior | history).read(['value', 'revision', 'state', 'answered_by']), before)
        self.assertEqual(saved.decision, 'updated')
        self.assertEqual(legacy.state, 'open')
        self.assertEqual(legacy.value['rows'][0]['1'], self.second.name)
        self.assertEqual(legacy.revision, 2)
        notice, = [x for x in self.service.review_settings()['later'] if x['id'] == old.id]
        self.assertIn(hiring.name, notice['reason'])
        with self.assertRaises(AccessError):
            self.service._save_answer(old.id, history.revision, 'confirm', rows(dict(kind='manager')))

    def test_hiring_alone_creates_first_country_and_saves_cover(self):
        if 'pb.hiring' not in self.env:
            self.skipTest('Hiring is optional.')
        self.env.user.write({'group_ids': [Command.link(self.env.ref('pb_hiring.group_hiring_admin').id)]})
        hiring = self.service.env.ref('pb_client_setup.q_hi_01')
        old = self.service.env.ref('pb_client_setup.q_ap_20')
        country = self.env.ref('base.sg')
        rules = self.env['pb.hiring.country.rule'].search([('company_id', '=', self.company.id)])
        self.assertFalse(rules)
        self.assertNotIn(old.id, self.plan._later_questions(old))
        self.assertIn(hiring, self.plan._question_scope(False))
        payload = rows(dict(country=country.id, recruiter=self.first.name, lead=self.second.name,
                            standin=self.third.name, start=self.away['date_from'], end=self.away['date_to']))
        answer = self.service._save_answer(hiring.id, 0, 'confirm', payload)
        review = self.service.review_settings()
        self.assertFalse(rules.search([('company_id', '=', self.company.id)]))
        ticks = [w['code'] for row in review['rows'] if row['id'] == answer.id for w in row['confirmations']]
        self.service.change_review(review['token'], 'apply', answer.id, {'confirm': ticks})
        rule = rules.browse(self.saved(answer).records)
        self.assertEqual(rule.company_id, self.company)
        self.assertEqual(rule.country_id, country)
        self.assertEqual(rule.ta_lead_id, self.second)
        self.assertEqual(rule.cover_hr_fallback_id, self.third)
        self.assertEqual(str(rule.ta_absent_from), self.away['date_from'])
        self.assertEqual(str(rule.ta_absent_until), self.away['date_to'])
        self.assertNotIn(old, self.plan._question_scope(False))

    def test_today_includes_holder_backup_and_pool_and_keep_changes_nothing(self):
        self.matrix.set_responsibility(self.company.id, 'finance', '', self.first.id,
                                       backup_user_id=self.second.id, note='Private appointment note')
        self.matrix.set_responsibility(self.company.id, 'hr_lead', '', self.third.id,
                                       pool_user_ids=[self.third.id, self.first.id])
        roles = self.holders.client_steps({})[0]['choices']['roles']
        for key, people in [('finance', [self.first, self.second]), ('hr_lead', [self.first, self.third])]:
            today = roles[key]['today']['']
            for person in people:
                self.assertIn(person.name, str(today))
            self.assertNotIn('Private appointment note', str(roles[key]))
        before = self.holders.current(self.company)
        answer = self.confirm(self.holders, rows())
        self.assertTrue(self.plan._pack_confirmed(answer, self.holders))
        self.assertFalse(self.saved(answer))
        review = self.service.review_settings()
        self.assertFalse(review['rows'])
        self.assertIn(self.holders.question.id, [r['id'] for r in review['later'] if r['reason'] == 'No change'])
        self.assertEqual(self.holders.current(self.company), before)
        for bad in [{}, rows({}), {'rows': False}]:
            with self.assertRaises(UserError):
                self.holders.clean(bad)
        with self.assertRaises(UserError):
            self.cover.clean(rows())

    def test_cover_and_holder_summaries_have_one_localised_line(self):
        period = rows(dict(self.away, date_from='2026-12-28', date_to='2027-01-05'))
        self.assertIn('28 Dec 2026 – 5 Jan 2027', self.cover.client_lines(period, self.company)[0][1])
        self.assertFalse(self.cover.client_example(period, self.company))
        value = rows(dict(role='finance', scope='', holder=self.first.id))
        self.assertEqual(self.holders.client_lines(value, self.company),
                         [('', 'Finance approver: ' + self.first.name)])
        self.assertFalse(self.holders.client_example(value, self.company))

    def test_confirmed_cover_stays_answered_after_end_date(self):
        answer = self.confirm(self.cover, rows(self.away))
        self.second.active = False
        self.assertFalse(self.plan._pack_confirmed(answer, self.cover))
        future = fields.Date.to_date(self.away['date_to']) + timedelta(days=1)
        with patch.object(fields.Date, 'context_today', return_value=future):
            view = self.plan._pack_client_view(self.cover.question, answer)
            self.assertTrue(view['complete'] and view['confirmed'])
            self.assertFalse(view['step'])
            self.assertNotIn(self.away['date_to'], str(view['lines']))
            self.assertIn(format_date(self.service.env, future - timedelta(days=1), date_format='d MMM y'),
                          str(view['lines']))
            with self.assertRaisesRegex(UserError, 'today or later') as refusal:
                self.cover.clean(answer.value)
            self.assertEqual(refusal.exception.approval_box, dict(row=0, field='date_to'))
