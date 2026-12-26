# -*- coding: utf-8 -*-
"""LEAVESETUP P2 — tests 1–16, 18, 20 and 21 (17 and 19 live with the Matrix,
`pb_approval_config/tests/test_leavesetup_managed.py`).

Everything goes through the page's server half (`pb.leave.setup`), as the
person the test names, on P1's fixture company (`LeaveSetupCase`). Approvals
go through `action_approve` (G16); leaves fall on worked days from next week
on (AM99).
"""
import ast
import json
import re
from datetime import date, timedelta
from pathlib import Path

import polib
from lxml import etree

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.biz_approval_workflow.models import definition as D

from .test_leavesetup_p1 import LeaveSetupCase

ROOT = Path(__file__).resolve().parents[1]
ADDONS = ROOT.parent
#: Words that never reach a screen (handover §0, white-label rule).
BANNED = re.compile(r'(?i)\b(?:odoo|workflows?|bindings?|routes?|adopt\w*)\b')
LS5 = ('Other companies use this kind of leave too. "No approval" would apply '
       'to them as well, so it cannot be set from here. Make a kind of leave '
       'for this company only instead.')


@tagged('post_install', '-at_install', 'leavesetup')
class TestLeaveSetupP2(LeaveSetupCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        ref = cls.env.ref

        def user(login, name, groups=('base.group_user',)):
            return Users.create({
                'name': name, 'login': login, 'email': '%s@example.com' % login,
                'company_id': cls.company.id,
                'company_ids': [(6, 0, cls.company.ids)],
                'group_ids': [(6, 0, [ref(g).id for g in groups])]})

        # may change kinds of leave, may NOT switch leave to approval paths
        cls.hrman = user('ls_hrman', 'DEMO Hugo HR manager',
                         ('base.group_user', 'hr.group_hr_manager'))
        cls.selfie = user('ls_selfie', 'DEMO Sol Self')
        cls.e_selfie = cls.env['hr.employee'].create({
            'name': 'DEMO Sol Self', 'company_id': cls.company.id,
            'user_id': cls.selfie.id, 'leave_manager_id': cls.selfie.id})

    # ============================================================ helpers
    def fac(self, user=None):
        return self.env['pb.leave.setup'].with_user(
            user or self.admin).with_company(self.company)

    def board(self, user=None):
        return self.fac(user).get_set_up()

    def path_row(self, data, path):
        return next(p for p in data['paths'] if p['id'] == path.id)

    def kind_row(self, data, kind):
        return next(k for k in data['kinds'] if k['id'] == kind.id)

    def check_keys(self, data=None):
        return {c['key'] for c in (data or self.board())['checks']}

    def save(self, name, steps, division=None, path_id=0, user=None):
        return self.fac(user).save_path(path_id, {
            'name': name, 'division_id': division.id if division else False,
            'steps': steps})

    def north(self, linked=True):
        division = self.env['pb.division'].create({'name': 'DEMO LS P2 North'})
        if linked:
            self.env['pb.division.link'].create({
                'division_id': division.id, 'department_id': self.dept.id,
                'date_from': '2020-01-01'})
        return division

    def example(self, kind, employee, days=1, start=None, user=None):
        return self.fac(user).try_example(
            kind.id, employee.id, days,
            str(start or self.monday(1)))

    def publish(self, workflow, definition):
        Version = self.env['biz.approval.workflow.version']
        engine = self.env['biz.approval.engine']
        draft = Version.create({
            'workflow_id': workflow.id,
            'revision': max(workflow.version_ids.mapped('revision')) + 1,
            'status': 'draft', 'definition': definition})
        checks = engine.with_context(
            approval_skip_coverage=True).validate_for_publish(draft.id)
        self.assertFalse(checks['errors'], checks['errors'])
        engine.publish(draft.id, draft.draft_revision, None, 'DEMO',
                       [w['code'] for w in checks['warnings']])
        workflow.invalidate_recordset()

    # ================================================================== 1
    def test_01_one_call_paints_the_page(self):
        kind = self.kind('both')
        data = self.board()
        for key in ('company', 'adopted', 'can_write', 'can_adopt', 'steps',
                    'paths', 'kinds', 'divisions', 'division_word', 'extras',
                    'seats', 'legacy', 'checks'):
            self.assertIn(key, data)
        self.assertEqual(data['company']['id'], self.company.id)
        self.assertEqual([p['ready_key'] for p in data['paths'][:4]],
                         ['manager', 'both', 'hr', 'none'])
        self.assertEqual(set(data['steps']),
                         {'kinds', 'approve', 'rules', 'allowance', 'holidays',
                          'check'})
        row = self.kind_row(data, kind)
        self.assertEqual(row['main_path_id'], self.ready('both').id)
        self.assertIn(kind.id, self.path_row(data, self.ready('both'))['kinds'])
        self.assertEqual(self.path_row(data, self.ready('both'))['steps'][0]
                         ['kind'], 'manager')
        self.assertEqual(data['legacy']['state'], 'default')
        self.assertEqual(data['seats']['hr'], [self.hr.name])
        self.assertEqual(set(data['extras']),
                         {'long_on', 'long_days', 'unpaid_on', 'payrun_on'})
        self.assertTrue(data['can_adopt'])
        self.assertFalse(self.board(self.hrman)['can_adopt'])
        # somebody outside the time-off team is refused
        with self.assertRaises(AccessError):
            self.board(self.staff)
        # the number of queries does not grow with the kinds of leave
        self.board()
        self.env.invalidate_all()
        cr = self.env.cr
        before = cr.sql_log_count
        self.board()
        few = cr.sql_log_count - before
        for _n in range(20):
            self.kind('manager')
        self.board()
        self.env.invalidate_all()
        before = cr.sql_log_count
        self.board()
        many = cr.sql_log_count - before
        self.assertLessEqual(many, few + 2, (few, many))
        self.assertLessEqual(many, 60, many)

    # ================================================================== 2
    def test_02_the_row_writes_the_path_and_the_mirror_follows(self):
        kind = self.kind('manager')
        mine = self.save('DEMO P2 two managers',
                         [{'kind': 'manager'}, {'kind': 'manager2'}])['path']
        out = self.fac().set_kind_path(kind.id, mine['id'])
        self.assertEqual(out['main_path_id'], mine['id'])
        self.assertEqual(self.main(kind).path_id.id, mine['id'])
        self.assertEqual(kind.leave_validation_type, 'hr')
        self.fac().set_kind_path(kind.id, self.ready('both').id)
        self.assertEqual(kind.leave_validation_type, 'both')
        # an officer may look, not change
        with self.assertRaises(AccessError):
            self.fac(self.hr).set_kind_path(kind.id, self.ready('hr').id)
        self.assertEqual(self.main(kind).path_id, self.ready('both'))

    # ================================================================== 3
    def test_03_a_path_for_one_part_adds_an_exception(self):
        kind = self.kind('manager')
        north = self.north()
        first = self.save('DEMO P2 North one', [{'kind': 'hr'}],
                          division=north)['path']
        second = self.save('DEMO P2 North two',
                           [{'kind': 'manager'}, {'kind': 'hr'}],
                           division=north)['path']
        self.fac().set_kind_path(kind.id, first['id'])
        rows = self.Use.search([('company_id', '=', self.company.id),
                                ('leave_type_id', '=', kind.id)])
        self.assertEqual(len(rows), 2)
        self.assertEqual(self.main(kind).path_id, self.ready('manager'))
        exception = rows.filtered('division_id')
        self.assertEqual(exception.path_id.id, first['id'])
        out = self.fac().set_kind_path(kind.id, second['id'])
        self.assertEqual(out['exceptions'], 1)
        exception.invalidate_recordset()
        self.assertEqual(exception.path_id.id, second['id'],
                         'the second call replaces the exception')
        self.assertEqual(self.main(kind).path_id, self.ready('manager'))
        self.fac().remove_exception(exception.id)
        self.assertFalse(exception.exists())
        self.assertEqual(self.main(kind).path_id, self.ready('manager'))

    # ================================================================== 4
    def test_04_no_approval_on_a_shared_kind_is_refused(self):
        self.env['res.company'].create({'name': 'DEMO LS P2 Other'})
        shared = self.kind('manager', shared=True)
        with self.assertRaises(UserError) as caught:
            self.fac().set_kind_path(shared.id, self.ready('none').id)
        self.assertEqual(caught.exception.args[0], LS5)
        self.assertEqual(self.main(shared).path_id, self.ready('manager'))
        self.assertEqual(shared.leave_validation_type, 'manager')
        # a kind of this company only may be approved at once
        own = self.kind('manager')
        self.fac().set_kind_path(own.id, self.ready('none').id)
        self.assertEqual(own.leave_validation_type, 'no_validation')

    # ================================================================== 5
    def test_05_a_path_of_your_own(self):
        made = self.save('DEMO P2 manager then Nia', [
            {'kind': 'manager'},
            {'kind': 'person', 'user_id': self.named.id,
             'standin_user_id': self.standin.id}])
        self.assertTrue(made['ok'], made)
        path = self.Path.browse(made['path']['id'])
        self.assertEqual(path.step_ids.sorted('sequence').mapped('kind'),
                         ['manager', 'person'])
        self.assertEqual(path.step_ids.filtered('user_id').standin_user_id,
                         self.standin)
        no_standin = self.save('DEMO P2 no stand-in', [
            {'kind': 'manager'},
            {'kind': 'person', 'user_id': self.named.id}])
        self.assertFalse(no_standin['ok'])
        self.assertEqual(no_standin['field'], 'step:1:standin_user_id')
        self.assertEqual(no_standin['message'],
                         'Choose the person and a stand-in.')
        # LEAVEPICK: six steps at most (was four)
        five = self.save('DEMO P2 seven', [
            {'kind': k} for k in ('manager', 'manager2', 'head', 'hr',
                                  'payroll', 'role', 'people')])
        self.assertEqual((five['ok'], five['field']), (False, 'steps'))
        self.assertEqual(five['message'], 'A path can have at most six steps.')
        twin = self.save('DEMO P2 twin', [{'kind': 'manager'},
                                          {'kind': 'hr'}])
        self.assertEqual((twin['ok'], twin['field']), (False, 'steps'))
        self.assertIn('Manager, then HR', twin['message'])
        named = self.save('DEMO P2 manager then Nia', [{'kind': 'head'}])
        self.assertEqual((named['ok'], named['field']), (False, 'name'))
        with self.assertRaises(UserError):
            self.save('DEMO renamed', [{'kind': 'hr'}],
                      path_id=self.ready('hr').id)
        self.assertFalse(self.Path.search([('name', 'like', 'DEMO P2 no')]))

    # ================================================================== 6
    def test_06_copy_and_remove(self):
        draft = self.fac().copy_path(self.ready('both').id)
        self.assertEqual(draft['id'], 0)
        self.assertTrue(draft['own'])
        self.assertEqual(draft['name'], 'Copy of Manager, then HR')
        self.assertEqual([s['kind'] for s in draft['steps']],
                         ['manager', 'hr'])
        steps = [{'kind': s['kind']} for s in draft['steps']]
        steps.append({'kind': 'payroll'})
        made = self.save(draft['name'], steps)
        self.assertTrue(made['ok'], made)
        path = self.Path.browse(made['path']['id'])
        self.assertFalse(path.ready_key)
        kinds = self.kind('manager') | self.kind('manager')
        for kind in kinds:
            self.fac().set_kind_path(kind.id, path.id)
        with self.assertRaises(UserError):
            self.fac().delete_path(path.id)
        self.assertTrue(path.exists())
        self.fac().delete_path(path.id, move_to=self.ready('hr').id)
        self.assertFalse(path.exists())
        for kind in kinds:
            self.assertEqual(self.main(kind).path_id, self.ready('hr'))
        with self.assertRaises(UserError):
            self.fac().delete_path(self.ready('hr').id)

    # ================================================================== 7
    def test_07_extras_write_four_fields_only(self):
        name = self.company.name
        out = self.fac().set_extras({
            'long_on': True, 'long_days': 12, 'unpaid_on': True,
            'payrun_on': True, 'pb_lp_adopted': True, 'name': 'DEMO hacked',
            'adopted': True})
        self.assertEqual(out, {'long_on': True, 'long_days': 12,
                               'unpaid_on': True, 'payrun_on': True})
        self.company.invalidate_recordset()
        self.assertEqual(self.company.name, name)
        self.assertFalse(self.company.pb_lp_adopted)
        with self.assertRaises(UserError):
            self.fac().set_extras({'long_days': 0})
        with self.assertRaises(AccessError):
            self.fac(self.hr).set_extras({'long_on': False})

    # ================================================================== 8
    def test_08_the_example_creates_nothing(self):
        self.adopt()
        kind = self.kind('both')

        def counts():
            return (self.env['hr.leave'].sudo().search_count([]),
                    self.env['biz.approval.request'].sudo().search_count([]),
                    self.env['mail.message'].sudo().search_count([]),
                    self.env['mail.activity'].sudo().search_count([]))

        before = counts()
        self.example(kind, self.e_staff)
        self.example(kind, self.e_loner, days=12)
        self.example(self.kind('no_validation'), self.e_staff)
        self.assertEqual(counts(), before)

    # ================================================================== 9
    def test_09_the_example_names_who_is_asked(self):
        self.adopt()
        both = self.kind('both')
        answer = self.example(both, self.e_staff)
        self.assertEqual(answer['path']['id'], self.ready('both').id)
        self.assertEqual([(a['state'], a['names']) for a in answer['asked']],
                         [('asked', [self.boss.name]),
                          ('asked', [self.hr.name])])
        self.assertFalse(answer['at_once'])
        # nobody above them: the manager step drops, with the reason
        lonely = self.example(both, self.e_loner)
        self.assertEqual(lonely['asked'][0]['state'], 'dropped')
        self.assertEqual(lonely['asked'][0]['why'],
                         'No manager on the employee record, so HR is asked.')
        self.assertEqual(lonely['asked'][1]['names'], [self.hr.name])
        manager = self.kind('manager')
        added = self.example(manager, self.e_loner)
        self.assertEqual([a['state'] for a in added['asked']],
                         ['dropped', 'added'])
        self.assertEqual(added['asked'][1]['names'], [self.hr.name])
        # the person asking is their own leave manager: never asked
        own = self.example(manager, self.e_selfie)
        self.assertEqual(own['asked'][0]['state'], 'dropped')
        self.assertIn('is the one asking', own['asked'][0]['why'])
        self.assertEqual(own['asked'][1]['state'], 'added')

    # ================================================================= 10
    def test_10_long_leave_adds_hr_only_when_switched_on(self):
        self.adopt()
        kind = self.kind('manager')
        self.fac().set_extras({'long_on': True, 'long_days': 10})
        long_one = self.example(kind, self.e_staff, days=12)
        self.assertEqual(long_one['asked'][-1]['state'], 'added')
        self.assertEqual(long_one['asked'][-1]['why'],
                         'Over 10 days, so HR is also asked.')
        short = self.example(kind, self.e_staff, days=3)
        self.assertEqual([a['state'] for a in short['asked']], ['asked'])
        self.fac().set_extras({'long_on': False})
        off = self.example(kind, self.e_staff, days=12)
        self.assertEqual([a['state'] for a in off['asked']], ['asked'])

    # ================================================================= 11
    def test_11_no_approval_in_a_month_being_paid_tells_payroll(self):
        self.adopt()
        kind = self.kind('no_validation')
        start = self.monday(1)
        quiet = self.example(kind, self.e_staff, start=start)
        self.assertTrue(quiet['at_once'])
        self.assertFalse(quiet['tell_payroll'])
        self._run(start, self.e_staff, 'done')
        told = self.example(kind, self.e_staff, start=start)
        self.assertTrue(told['at_once'])
        self.assertTrue(told['tell_payroll'])
        self.assertFalse(told['asked'])
        self.assertTrue(any('Payroll is told' in n for n in told['notes']))

    # ================================================================= 12
    def test_12_a_stand_in_and_a_part_of_the_business(self):
        self.adopt()
        kind = self.kind('hr')
        made = self.save('DEMO P2 Nia', [
            {'kind': 'person', 'user_id': self.named.id,
             'standin_user_id': self.standin.id}])['path']
        self.fac().set_kind_path(kind.id, made['id'])
        here = self.example(kind, self.e_staff)
        self.assertEqual(here['asked'][0]['names'], [self.named.name])
        # the named person is on approved leave today
        away = self.env['hr.leave'].sudo().with_context(
            leave_fast_create=True, leave_skip_state_check=True).create({
                'holiday_status_id': self.kind('hr').id,
                'employee_id': self.e_named.id,
                'request_date_from': date.today() - timedelta(days=3),
                'request_date_to': date.today() + timedelta(days=3),
                'name': 'DEMO away'})
        self.env.cr.execute("UPDATE hr_leave SET state = 'validate' "
                            "WHERE id = %s", (away.id,))
        self.env.invalidate_all()
        gone = self.example(kind, self.e_staff)
        self.assertEqual(gone['asked'][0]['names'], [self.standin.name])
        self.assertIn('is away today', gone['asked'][0]['why'])
        self.assertIn(self.standin.name, gone['asked'][0]['why'])
        # a path for the people of one part of the business
        north = self.north()
        two = self.save('DEMO P2 North', [{'kind': 'manager'},
                                          {'kind': 'manager2'}],
                        division=north)['path']
        manager = self.kind('manager')
        self.fac().set_kind_path(manager.id, two['id'])
        inside = self.example(manager, self.e_staff)
        self.assertEqual(inside['path']['id'], two['id'])
        self.assertTrue(inside['path']['exception'])
        self.assertEqual([a['names'] for a in inside['asked']],
                         [[self.boss.name], [self.boss2.name]])
        outside = self.example(manager, self.e_out)
        self.assertEqual(outside['path']['id'], self.ready('manager').id)
        self.assertFalse(outside['path']['exception'])

    # ================================================================= 13
    def test_13_the_migration_adopts_only_the_seeded_route(self):
        custom = self.env['res.company'].with_context(
            pb_lp_keep_legacy=True).create({'name': 'DEMO LS P2 Custom'})
        if not custom._lp_legacy_workflow():
            self.env['hr.leave']._approval_seed_default(custom)
        legacy = custom._lp_legacy_workflow()
        seeded = D.normalise(legacy.published_version_id.definition)
        self.publish(legacy, dict(seeded, steps=seeded['steps'][:1]))
        self.assertFalse(custom._lp_legacy_is_default())
        both = self.company | custom
        with self.assertLogs('odoo.addons.pb_leave_setup.models.leave_set_up',
                             level='INFO') as logs:
            first = both._lp_auto_adopt()
        self.assertEqual({c.id: o for c, o, _r in first},
                         {self.company.id: 'adopted', custom.id: 'left'})
        self.assertTrue(any('customised leave route' in line
                            for line in logs.output))
        self.company.invalidate_recordset()
        self.assertTrue(self.company.pb_lp_adopted)
        self.assertEqual(len(self.lp_bindings()), 3)
        self.assertFalse(custom.pb_lp_adopted)
        flows = self.Workflow.search_count([('managed_by', '=', 'leave_path'),
                                            ('company_id', 'in', both.ids)])
        bindings = self.Binding.search_count([('kind_key', '=like', 'lp:%'),
                                              ('company_id', 'in', both.ids)])
        again = both._lp_auto_adopt()
        self.assertEqual({c.id: o for c, o, _r in again},
                         {self.company.id: 'already', custom.id: 'left'})
        self.assertEqual(self.Workflow.search_count([
            ('managed_by', '=', 'leave_path'),
            ('company_id', 'in', both.ids)]), flows)
        self.assertEqual(self.Binding.search_count([
            ('kind_key', '=like', 'lp:%'),
            ('company_id', 'in', both.ids)]), bindings)

    # ================================================================= 14
    def test_safeguards_match_the_leave_example_and_keep_old_requests(self):
        if 'pb.approval.matrix' not in self.env:
            self.skipTest('Requires the approval editor')
        self.adopt()
        kind = self.kind('manager')
        old = self.request(self.leave(kind))
        original = old.version_id
        matrix = self.env['pb.approval.matrix'].sudo().with_company(self.company)
        matrix.publish_other_decision(self.company.id, 'leave_paths', '', 'flexible',
                                      'Check self approval on guided paths', True)
        self.assertEqual(old.version_id, original)
        self.assertNotEqual(original, self.ready('manager').workflow_id.published_version_id)
        self.assertEqual(self.example(kind, self.e_selfie)['asked'][0]['names'], [self.selfie.name])
        leave = self.leave(kind, user=self.selfie, employee=self.e_selfie)
        request = self.request(leave)
        self.assertEqual(self.included(request)[:1].seat_ids.acting_user_id, self.selfie)
        leave.with_user(self.selfie).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate', request.block_reason)

    def test_14_a_waiting_request_finishes_the_old_way(self):
        kind = self.kind('both')
        before = self.leave(kind)
        old = self.request(before)
        self.assertEqual(old.kind_key, 'both')
        self.fac().adopt_paths()
        self.company.invalidate_recordset()
        self.assertTrue(self.company.pb_lp_adopted)
        before.with_user(self.boss).action_approve()
        before.with_user(self.hr).action_approve()
        before.invalidate_recordset()
        self.assertEqual(before.state, 'validate')
        self.assertEqual(old.version_id.workflow_id, self.legacy)
        after = self.request(self.leave(kind, weeks=2))
        self.assertEqual(after.kind_key, 'lp:%d' % self.ready('both').id)
        self.assertEqual(after.version_id.workflow_id,
                         self.ready('both').workflow_id)

    # ================================================================= 15
    def test_15_switching_over_by_hand(self):
        seeded = D.normalise(self.legacy.published_version_id.definition)
        never = dict(seeded['steps'][0], condition={
            'fact': 'validation_type', 'op': 'eq', 'value': ''})
        # LEAVEUNIFY: such a rule can no longer be published; a route that was
        # published with one before (the live defect) is written in place
        version = self.legacy.published_version_id
        self.env.cr.execute(
            'UPDATE biz_approval_workflow_version SET definition = %s '
            'WHERE id = %s',
            [json.dumps(dict(seeded, steps=[never])), version.id])
        version.invalidate_recordset()
        preview = self.fac().adoption_preview()
        self.assertEqual(preview['state'], 'custom')
        self.assertTrue(any("can never be true" in line
                            for line in preview['today']), preview['today'])
        self.assertTrue(any('So every request is approved at once' in line
                            for line in preview['today']))
        self.assertTrue(preview['after'])
        self.assertFalse(self.board()['adopted'])
        with self.assertRaises(AccessError):
            self.fac(self.hrman).adopt_paths()
        with self.assertRaises(AccessError):
            self.fac(self.hr).adopt_paths()
        data = self.fac().adopt_paths()
        self.assertTrue(data['adopted'])
        self.assertEqual(len(self.lp_bindings()), 3)
        self.assertNotIn('adopt', self.check_keys(data))
        data = self.fac().unadopt()
        self.assertFalse(data['adopted'])
        self.assertFalse(self.lp_bindings())
        self.assertEqual(self.company._lp_legacy_workflow(), self.legacy)
        request = self.request(self.leave(self.kind('both')))
        self.assertEqual(request.version_id.workflow_id, self.legacy)

    # ================================================================= 16
    def test_16_end_to_end_through_the_page(self):
        self.fac().adopt_paths()
        made = self.save('DEMO P2 Manager then payroll',
                         [{'kind': 'manager'}, {'kind': 'payroll'}])
        self.assertTrue(made['ok'], made)
        kind = self.fac().save_kind(0, {
            'name': 'DEMO P2 study leave', 'company_id': self.company.id,
            'unit': 'day', 'counted': False, 'pay': 'paid',
            'funding': 'employer', 'path_id': made['path']['id']},
            switch_on=True)
        self.assertEqual(kind['path_id'], made['path']['id'])
        leave = self.leave(self.Kind.browse(kind['id']))
        request = self.request(leave)
        self.assertEqual(request.kind_key, 'lp:%d' % made['path']['id'])
        self.assertEqual([s.seat_ids.acting_user_id
                          for s in self.included(request)],
                         [self.boss, self.pay])
        leave.with_user(self.boss).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'confirm')
        leave.with_user(self.pay).action_approve()
        leave.invalidate_recordset()
        request.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')
        self.assertEqual(request.state, 'applied')
        # the trail names the last approver (the P1 seam records as them) and
        # the request keeps both decisions, by name
        tracked = self.env['mail.message'].search([
            ('model', '=', 'hr.leave'), ('res_id', '=', leave.id),
            ('tracking_value_ids', '!=', False)], order='id desc', limit=1)
        self.assertEqual(tracked.author_id, self.pay.partner_id)
        decided = request.step_ids.seat_ids.filtered(
            lambda s: s.status == 'approved').acting_user_id
        self.assertEqual(decided, self.boss | self.pay)

    # ================================================================= 18
    def test_18_every_door_opens_the_page(self):
        old = self.env.ref('pb_leave_setup.action_pb_leave_kinds')
        new = self.env.ref('pb_leave_setup.action_pb_leave_set_up')
        self.assertEqual(old.tag, 'pb_leave_set_up')
        self.assertIn("'pb_ls_step': 'kinds'", old.context)
        self.assertEqual((new.tag, new.path), ('pb_leave_set_up',
                                               'leave-set-up'))
        palette = (ROOT / 'static/src/js/leave_setup_palette.js').read_text()
        gate = re.search(r'LEAVE_SETUP_GATE = \[(.*?)\]', palette, re.S)
        for row, sequence in (('wf_leave_set_up', 3825),
                              ('wf_leave_who_approves', 3826)):
            block = palette.split('palette.add("%s"' % row, 1)[1].split(
                'palette.add(', 1)[0]
            self.assertIn('groups: LEAVE_SETUP_GATE', block)
            self.assertIn('sequence: %d' % sequence, block)
            self.assertIn('xmlid: SET_UP', block)
        self.assertIn('pb_ls_step', palette.split(
            'palette.add("wf_leave_who_approves"', 1)[1])
        self.assertTrue(gate)
        self.assertIn('const SET_UP = "pb_leave_setup.action_pb_leave_set_up";',
                      palette)
        card = palette.split('registry.category("pb_settings_category")', 1)[1]
        self.assertIn('label: _t("Leave set-up")', card.split('cards:', 1)[0])
        script = (ROOT / 'static/src/js/leave_set_up.js').read_text()
        self.assertIn('registry.category("actions").add("pb_leave_set_up"',
                      script)
        self.assertIn('pb_leave_setup.action_pb_leave_set_up',
                      (ROOT / 'static/src/js/policy_home.js').read_text())
        self.assertIn('Leave set-up</button>',
                      (ROOT / 'static/src/xml/policy_home.xml').read_text())

    # ================================================================= 20
    def _visible_words(self):
        """Every user-visible string the P2 files carry."""
        words = set()
        for name in ('leave_set_up.js', 'leave_set_up_board.js'):
            source = (ROOT / 'static/src/js' / name).read_text()
            source = re.sub(r'/\*.*?\*/', '', source, flags=re.S)
            source = re.sub(r'^\s*//.*$', '', source, flags=re.M)
            self.assertNotRegex(source, r'\b_t\(\s*[^"\s]')
            self.assertIn('import { _t } from "@web/core/l10n/translation";',
                          source)
            words |= set(re.findall(r'\b_t\(\s*"((?:\\.|[^"\\])*)"', source))
        tree = etree.parse(str(ROOT / 'static/src/xml/leave_set_up.xml'))
        for text in tree.xpath('//text()[not(ancestor::*[@t-translation="off"])]'):
            text = ' '.join(text.split())
            if re.search(r'[A-Za-z]', text):
                words.add(text)
        # plain attributes of HTML elements (a component's props are code)
        for attr in ('title', 'aria-label', 'placeholder'):
            words |= {node.get(attr) for node in tree.xpath('//*[@%s]' % attr)
                      if node.tag[:1].islower()}
        model = ast.parse((ROOT / 'models/leave_set_up.py').read_text())
        for node in ast.walk(model):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == '_' and node.args \
                    and isinstance(node.args[0], ast.Constant):
                words.add(node.args[0].value)
        return {w for w in words if not w.startswith(('{', '('))}

    def test_20_plain_words_in_three_languages(self):
        words = self._visible_words()
        self.assertGreater(len(words), 60)
        for word in words:
            self.assertNotRegex(word, BANNED, word)
        catalogues = {name: polib.pofile(str(ROOT / 'i18n' / name))
                      for name in ('pb_leave_setup.pot', 'vi_VN.po',
                                   'id_ID.po')}
        for word in sorted(words):
            for name, catalogue in catalogues.items():
                entry = catalogue.find(word)
                self.assertIsNotNone(entry, (name, word))
                if name.endswith('.po'):
                    self.assertTrue(entry.msgstr, (name, word))
                    self.assertNotRegex(entry.msgstr, r'(?i)odoo')
                    self.assertTrue(entry.comment or entry.occurrences,
                                    (name, word))
        matrix = ADDONS / 'pb_approval_config' / 'i18n'
        for word in MATRIX_WORDS:
            self.assertNotRegex(word, BANNED, word)
            for name in ('pb_approval_config.pot', 'vi_VN.po', 'id_ID.po'):
                entry = polib.pofile(str(matrix / name)).find(word)
                self.assertIsNotNone(entry, (name, word))
                if name.endswith('.po'):
                    self.assertTrue(entry.msgstr, (name, word))

    # ================================================================= 21
    def test_21_each_check_comes_and_goes(self):
        def keys():
            return self.check_keys()

        self.assertIn('adopt', keys())
        self.fac().adopt_paths()
        self.assertNotIn('adopt', keys())
        # a team nobody holds
        payroll = self.save('DEMO P2 payroll', [{'kind': 'manager'},
                                                {'kind': 'payroll'}])['path']
        self.fac().set_kind_path(self.kind('manager').id, payroll['id'])
        seat = self.env['biz.approval.responsibility'].search([
            ('company_id', '=', self.company.id),
            ('role_id', '=', self.role_pay.id)])
        seat.write({'active': False})
        team = 'team:payroll:%d' % payroll['id']
        self.assertIn(team, keys())
        seat.write({'active': True})
        self.assertNotIn(team, keys())
        # a named person who has left
        named = self.save('DEMO P2 Nia', [
            {'kind': 'person', 'user_id': self.named.id,
             'standin_user_id': self.standin.id}])['path']
        self.fac().set_kind_path(self.kind('hr').id, named['id'])
        step = self.Path.browse(named['id']).step_ids
        left = 'person:%d:%d' % (step.id, self.named.id)
        self.named.active = False
        self.assertIn(left, keys())
        self.named.active = True
        self.assertNotIn(left, keys())
        # a path for a part of the business nobody is in
        empty = self.north(linked=False)
        lonely = self.save('DEMO P2 empty part', [{'kind': 'hr'}],
                           division=empty)['path']
        self.fac().set_kind_path(self.kind('manager').id, lonely['id'])
        self.assertIn('empty:%d' % lonely['id'], keys())
        self.env['pb.division.link'].create({
            'division_id': empty.id, 'department_id': self.dept.id,
            'date_from': '2020-01-01'})
        self.assertNotIn('empty:%d' % lonely['id'], keys())
        # a path of your own that nothing uses: one press removes it
        unused = self.save('DEMO P2 unused', [{'kind': 'head'}])['path']
        found = next(c for c in self.board()['checks']
                     if c['key'] == 'unused:%d' % unused['id'])
        self.assertEqual(found['level'], 'look')
        getattr(self.fac(), found['fix']['call'])(*found['fix']['args'])
        self.assertNotIn('unused:%d' % unused['id'], keys())
        # an exception under "No approval" (an older case: the page refuses
        # to make one, so it is laid here by hand)
        kind = self.kind('manager')
        two = self.save('DEMO P2 North two', [{'kind': 'manager'},
                                              {'kind': 'manager2'}],
                        division=empty)['path']
        self.fac().set_kind_path(kind.id, two['id'])
        with self.assertRaises(UserError):
            self.fac().set_kind_path(kind.id, self.ready('none').id)
        self.main(kind).path_id = self.ready('none')
        exception = self.Use.search([('leave_type_id', '=', kind.id),
                                     ('division_id', '!=', False)])
        found = next(c for c in self.board()['checks']
                     if c['key'] == 'none:%d' % exception.id)
        getattr(self.fac(), found['fix']['call'])(*found['fix']['args'])
        self.assertNotIn('none:%d' % exception.id, keys())
        # a kind with no pay answer
        before = self.board()['allowance']['pay_open']
        undecided = self.kind('manager', pb_pay_treatment='unconfigured',
                              pb_pay_funding='unconfigured')
        data = self.board()
        self.assertEqual(data['allowance']['pay_open'], before + 1)
        self.assertIn('pay', {c['key'] for c in data['checks']})
        undecided.write({'pb_pay_treatment': 'paid',
                         'pb_pay_funding': 'employer'})
        self.assertEqual(self.board()['allowance']['pay_open'], before)
        if not before:
            self.assertNotIn('pay', keys())


#: The words LEAVESETUP P2 added to the Approvals page (test 20).
MATRIX_WORDS = [
    'Set on Leave set-up · 1 approval path in use',
    'Set on Leave set-up · %s approval paths in use',
    'Open Leave set-up',
    'Kinds of leave and approval paths',
    'Set on Leave set-up',
    'only when the kind of leave says so',
    'only when %s matches what was set',
]
