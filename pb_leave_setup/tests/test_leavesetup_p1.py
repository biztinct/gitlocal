# -*- coding: utf-8 -*-
"""LEAVESETUP P1 — tests 7–34 (1–6 live with the engine and the Matrix).

One fresh company (so the seeds' own work is what is tested), the people a
leave route can name, and kinds of leave made per test. Approvals go through
`action_approve` (G16), never by writing a state; leaves fall on worked days
from next week on (AM99); the approvers never create the leave (G15).
"""
import re
from datetime import date, timedelta
from pathlib import Path

import polib

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tools.translate import PoFileReader

from odoo.addons.biz_approval_workflow.models import definition as D
from odoo.addons.pb_leave_setup.models.leave_path import (
    _LP_INTERNAL, VALIDATION_TO_READY,
)
from odoo.addons.pb_timeoff.models.hr_leave_approval import (
    ENGINE_APPLY, kind_is_unpaid,
)
from odoo.addons.biz_approval_workflow.models.guard import engine_writes

ADDONS = Path(__file__).resolve().parents[2]
BANNED = re.compile(r'(?i)odoo')
WAITING = ('This request is waiting for an approver to be set. Ask whoever '
           'looks after approvals.')

#: Every user-visible string LEAVESETUP P1 added, by the module whose
#: translation files carry it (test 34).
NEW_WORDS = {
    'pb_leave_setup': [
        'Manager only', 'Manager, then HR', 'HR only', 'No approval',
        'Their manager', "Their manager's manager", 'Department head',
        'The HR team', 'The payroll team', 'A named person',
        'Another path already has this name.',
        'The ready-made paths cannot be changed or removed.',
        'Add at least one step. For leave nobody approves, use the '
        'ready-made "No approval" path.',
        'A path can have at most four steps.',
        'The same step cannot be asked twice.',
        'The same person cannot be asked twice.',
        'This asks the same people as "%s". Use that path instead.',
        'Kinds are using this path. Move them off it first.',
        'Choose the person and a stand-in.',
        'The stand-in must be someone else.',
        'Choose people who work in this company and can sign in.',
        'This kind of leave already has a path here.',
        'This path belongs to another company.',
        'This kind of leave belongs to another company.',
        'That path is no longer in use.',
        "A path for one part of the business cannot be a kind's main path.",
        'Choose a path made for this part of the business.',
        "Choose the kind's main path first.",
        'The number of days must be at least 1.',
        'Time off approvals are not set up yet.',
        'The approval path "%(name)s" could not be set up: %(why)s',
        'Time off approvals could not be switched on for %s.',
        'The person has a manager who can approve',
        'The person has a manager above their manager who can approve',
        'The person has a department head who can approve',
        'An extra HR check applies', 'An extra payroll check applies',
        '%(person)s has no department, so no department head can be asked.',
        'Nobody who can approve is recorded as the head of '
        '%(department)s.',
        'This step was removed from the approval path.',
        'Neither %(person)s nor their stand-in %(standin)s can approve this '
        'right now.',
    ],
    'pb_timeoff': [
        'This time off is approved, but it could not be recorded: %(why)s '
        'Fix that and try again, or ask somebody who looks after time off.',
        WAITING,
        'Time off in a month whose pay is being worked out',
        '%(who)s is taking %(what)s, %(dates)s, in a month whose pay is '
        'already being worked out. Nobody needed to approve it.',
    ],
    'pb_approval_config': ['This route is set from Leave set-up.'],
    'biz_approval_workflow': [
        'Nobody can be found to decide this step yet.',
        'Named for this request',
    ],
}


def _workdays_end(start, days):
    """The last day of a leave of `days` working days from `start` (Mon)."""
    day, left = start, days
    while True:
        if day.weekday() < 5:
            left -= 1
            if left == 0:
                return day
        day += timedelta(days=1)


class LeaveSetupCase(TransactionCase):
    """The P1 fixture, shared with the P2 tests (`test_leavesetup_p2.py`)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # P3 (C2) switches a new company onto its paths at creation; this
        # fixture is the story of a company still on its leave route
        cls.company = cls.env['res.company'].with_context(
            pb_lp_keep_legacy=True).create({'name': 'DEMO LS Alpha'})
        cls.env.user.write({'company_ids': [(4, cls.company.id)]})
        cls.Path = cls.env['pb.leave.path']
        cls.Use = cls.env['pb.leave.path.use']
        cls.Kind = cls.env['hr.leave.type']
        cls.Workflow = cls.env['biz.approval.workflow'].with_context(
            active_test=False)
        cls.Binding = cls.env['biz.approval.binding'].with_context(
            active_test=False)
        cls.leave_process = cls.env['biz.approval.process']._by_key('leave')
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        ref = cls.env.ref

        def user(login, name, groups=('base.group_user',)):
            return Users.create({
                'name': name, 'login': login, 'email': '%s@example.com' % login,
                'company_id': cls.company.id,
                'company_ids': [(6, 0, cls.company.ids)],
                'group_ids': [(6, 0, [ref(g).id for g in groups])]})

        officer = ('base.group_user', 'hr_holidays.group_hr_holidays_user')
        cls.boss = user('ls_boss', 'DEMO Bea Boss')
        cls.boss2 = user('ls_boss2', 'DEMO Bob Boss')
        cls.head = user('ls_head', 'DEMO Hal Head')
        cls.hr = user('ls_hr', 'DEMO Hana HR', officer)
        cls.pay = user('ls_pay', 'DEMO Pat Payroll')
        cls.named = user('ls_named', 'DEMO Nia Named')
        cls.standin = user('ls_standin', 'DEMO Sid Standin')
        cls.staff = user('ls_staff', 'DEMO Sam Staff')
        cls.out = user('ls_out', 'DEMO Oli Outside')
        cls.loner = user('ls_loner', 'DEMO Lou Loner')
        cls.officer = user('ls_officer', 'DEMO Ola Officer', officer)
        cls.admin = user('ls_admin', 'DEMO Ada Admin', (
            'base.group_user', 'hr_holidays.group_hr_holidays_manager'))

        Emp = cls.env['hr.employee']

        def emp(name, login=None, **kw):
            return Emp.create(dict({'name': name, 'company_id': cls.company.id,
                                    'user_id': login.id if login else False},
                                   **kw))

        cls.e_boss2 = emp('DEMO Bob Boss', cls.boss2)
        cls.e_boss = emp('DEMO Bea Boss', cls.boss, parent_id=cls.e_boss2.id)
        cls.e_head = emp('DEMO Hal Head', cls.head)
        cls.dept = cls.env['hr.department'].create({
            'name': 'DEMO LS Team', 'company_id': cls.company.id,
            'manager_id': cls.e_head.id})
        cls.e_staff = emp('DEMO Sam Staff', cls.staff, parent_id=cls.e_boss.id,
                          department_id=cls.dept.id,
                          leave_manager_id=cls.boss.id)
        cls.e_out = emp('DEMO Oli Outside', cls.out, parent_id=cls.e_boss.id,
                        leave_manager_id=cls.boss.id)
        cls.e_named = emp('DEMO Nia Named', cls.named)
        cls.e_standin = emp('DEMO Sid Standin', cls.standin)
        cls.e_loner = emp('DEMO Lou Loner', cls.loner)
        cls.e_nologin = emp('DEMO Nell No-login', None,
                            parent_id=cls.e_boss.id)

        # the company's own leave route (G15: a new company gets it)
        if not cls.company._lp_legacy_workflow():
            cls.env['hr.leave']._approval_seed_default(cls.company)
        cls.legacy = cls.company._lp_legacy_workflow()
        Role = cls.env['biz.approval.role']
        Resp = cls.env['biz.approval.responsibility']
        cls.role_hr = Role.search([('key', '=', 'hr_lead')], limit=1)
        cls.role_pay = Role.search([('key', '=', 'payroll_mgr')], limit=1)
        Resp.search([('company_id', '=', cls.company.id),
                     ('role_id', 'in', (cls.role_hr | cls.role_pay).ids)]
                    ).write({'active': False})
        for role, holder in ((cls.role_hr, cls.hr), (cls.role_pay, cls.pay)):
            Resp.create({'company_id': cls.company.id, 'role_id': role.id,
                         'scope_key': '', 'scope_label': cls.company.name,
                         'user_id': holder.id})
        cls.serial = 0

    # ============================================================ helpers
    def ready(self, key, company=None):
        return self.Path.with_context(active_test=False).search([
            ('company_id', '=', (company or self.company).id),
            ('ready_key', '=', key)])

    def kind(self, validation='hr', company=None, shared=False, **vals):
        self.__class__.serial += 1
        base = {'name': 'DEMO LS kind %s' % self.serial,
                'requires_allocation': False,
                'leave_validation_type': validation,
                'company_id': False if shared else (company or self.company).id,
                'pb_pay_treatment': 'paid', 'pb_pay_funding': 'employer'}
        base.update(vals)
        return self.Kind.create(base)

    def main(self, kind, company=None):
        return self.Use.search([
            ('company_id', '=', (company or self.company).id),
            ('leave_type_id', '=', kind.id), ('division_id', '=', False)])

    def own(self, kinds, name=None, division=None, person=None, standin=None,
            company=None):
        self.__class__.serial += 1
        steps = []
        for index, k in enumerate(kinds):
            step = {'kind': k, 'sequence': index}
            if k == 'person':
                step.update(user_id=(person or self.named).id,
                            standin_user_id=(standin or self.standin).id)
            steps.append((0, 0, step))
        return self.Path.create({
            'name': name or 'DEMO own path %s' % self.serial,
            'company_id': (company or self.company).id,
            'division_id': division.id if division else False,
            'step_ids': steps})

    def monday(self, weeks=1):
        anchor = date.today() + timedelta(days=7 * weeks)
        return anchor - timedelta(days=anchor.weekday())

    def leave(self, kind, user=None, employee=None, weeks=1, days=1):
        start = self.monday(weeks)
        user = user or self.staff
        employee = employee or self.e_staff
        return self.env['hr.leave'].with_user(user).with_company(
            self.company).create({
                'holiday_status_id': kind.id,
                'employee_id': employee.id,
                'request_date_from': start,
                'request_date_to': _workdays_end(start, days),
                'name': 'DEMO LS time off',
            })

    def request(self, leave):
        leave.invalidate_recordset()
        return leave.sudo().approval_request_id

    def included(self, request):
        return request.step_ids.filtered('included').sorted('sequence')

    def adopt(self):
        self.company._lp_adopt()
        self.company.invalidate_recordset()

    def lp_bindings(self, active=True):
        domain = [('company_id', '=', self.company.id),
                  ('kind_key', '=like', 'lp:%')]
        if active is not None:
            domain.append(('active', '=', active))
        return self.Binding.search(domain)

    def _run(self, start, employee, state, company=None):
        run = self.env['hr.payslip.run'].sudo().create({
            'name': 'DEMO LS run', 'date_start': start,
            'date_end': start + timedelta(days=4)})
        self.env['hr.payslip'].sudo().create({
            'name': 'DEMO LS slip', 'employee_id': employee.id,
            'date_from': start, 'date_to': start + timedelta(days=4),
            'payslip_run_id': run.id,
            'company_id': (company or self.company).id})
        self.env.cr.execute('UPDATE hr_payslip_run SET state = %s '
                            'WHERE id = %s', (state, run.id))
        self.env.invalidate_all()
        return run


@tagged('post_install', '-at_install', 'leavesetup')
class TestLeaveSetupP1(LeaveSetupCase):

    # ================================================================= 7
    def test_07_ensure_company_twice(self):
        self.company._lp_ensure_company()
        self.company._lp_ensure_company()
        ready = self.Path.with_context(active_test=False).search([
            ('company_id', '=', self.company.id), ('ready_key', '!=', False)])
        self.assertEqual(sorted(ready.mapped('ready_key')),
                         ['both', 'hr', 'manager', 'none'])
        self.assertEqual(
            {p.ready_key: p.with_context(lang='en_US').name for p in ready},
            {'manager': 'Manager only', 'both': 'Manager, then HR',
             'hr': 'HR only', 'none': 'No approval'})
        self.assertEqual(
            {p.ready_key: p.step_ids.sorted('sequence').mapped('kind')
             for p in ready},
            {'manager': ['manager'], 'both': ['manager', 'hr'],
             'hr': ['hr'], 'none': []})
        visible = self.Kind.with_context(active_test=False).search([
            '|', ('company_id', '=', False),
            ('company_id', '=', self.company.id)])
        mains = self.Use.search([('company_id', '=', self.company.id),
                                 ('division_id', '=', False)])
        self.assertEqual(len(mains), len(visible))
        self.assertEqual(set(mains.leave_type_id.ids), set(visible.ids))
        for use in mains:
            self.assertEqual(use.path_id.ready_key, VALIDATION_TO_READY[
                use.leave_type_id.leave_validation_type or 'hr'])
        self.assertFalse(self.Workflow.search([
            ('company_id', '=', self.company.id),
            ('managed_by', '!=', False)]))
        self.assertFalse(self.lp_bindings(active=None))
        self.assertFalse(self.company.pb_lp_adopted)
        self.assertEqual(self.company.pb_lp_long_days, 10)
        self.assertFalse(self.company.pb_lp_long_on
                         or self.company.pb_lp_unpaid_on
                         or self.company.pb_lp_payrun_on)

    # ================================================================= 8
    def test_08_every_constraint_refuses(self):
        manager = self.ready('manager')
        kind = self.kind('manager')
        other_co = self.env['res.company'].create({'name': 'DEMO LS Beta'})
        division = self.env['pb.division'].create({'name': 'DEMO LS North'})
        with self.subTest('C1 ready-made paths are fixed'):
            with self.assertRaises(ValidationError):
                manager.write({'name': 'DEMO renamed'})
            with self.assertRaises(ValidationError):
                manager.write({'active': False})
            with self.assertRaises(ValidationError):
                manager.unlink()
            with self.assertRaises(ValidationError):
                manager.step_ids.write({'kind': 'hr'})
            with self.assertRaises(ValidationError):
                manager.step_ids.unlink()
            with self.assertRaises(ValidationError):
                self.env['pb.leave.path.step'].create({
                    'path_id': manager.id, 'kind': 'hr'})
            with self.assertRaises(ValidationError):
                self.Path.create({'name': 'DEMO second', 'ready_key': 'hr',
                                  'company_id': self.company.id})
            with self.assertRaises(ValidationError):
                self.Path.with_context(pb_lp_internal=_LP_INTERNAL).create({
                    'name': 'DEMO second', 'ready_key': 'hr',
                    'company_id': self.company.id,
                    'step_ids': [(0, 0, {'kind': 'hr'})]})
            with self.assertRaises(ValidationError):
                # a look-alike marker is not the marker
                self.Path.with_context(pb_lp_internal=True).create({
                    'name': 'DEMO third', 'ready_key': 'hr',
                    'company_id': self.company.id})
        with self.subTest('C2 one to six steps (LEAVEPICK: was four)'):
            with self.assertRaisesRegex(ValidationError, 'at least one step'):
                self.Path.create({'name': 'DEMO empty',
                                  'company_id': self.company.id})
            with self.assertRaisesRegex(ValidationError, 'at most six'):
                self.own(['manager', 'manager2', 'head', 'hr', 'payroll',
                          'person', 'person'])
        with self.subTest('C3 nothing twice'):
            with self.assertRaisesRegex(ValidationError, 'same step'):
                self.own(['manager', 'manager'])
            with self.assertRaisesRegex(ValidationError, 'same person'):
                self.Path.create({
                    'name': 'DEMO twice', 'company_id': self.company.id,
                    'step_ids': [
                        (0, 0, {'kind': 'person', 'sequence': 1,
                                'user_id': self.named.id,
                                'standin_user_id': self.standin.id}),
                        (0, 0, {'kind': 'person', 'sequence': 2,
                                'user_id': self.named.id,
                                'standin_user_id': self.pay.id})]})
        with self.subTest('C4 a name once per company'):
            with self.assertRaisesRegex(ValidationError, 'already has this'):
                self.own(['manager2'], name='mANAGER ONLY')
            self.own(['manager2'], name='DEMO same name',
                     company=other_co)  # another company may
        with self.subTest('C5 the same people once'):
            with self.assertRaisesRegex(ValidationError,
                                        'same people as "Manager only"'):
                self.own(['manager'])
            self.own(['manager'], division=division)  # one part: allowed
        with self.subTest('C6 division only on own paths, fixed while used'):
            with self.assertRaises(ValidationError):
                manager.write({'division_id': division.id})
            mine = self.own(['manager', 'manager2'],
                            division=self.env['pb.division'].create(
                                {'name': 'DEMO LS South'}))
            self.Use.create({'company_id': self.company.id,
                             'leave_type_id': kind.id,
                             'division_id': mine.division_id.id,
                             'path_id': mine.id})
            with self.assertRaisesRegex(ValidationError, 'Kinds are using'):
                mine.write({'division_id': division.id})
            with self.assertRaisesRegex(ValidationError, 'Kinds are using'):
                mine.write({'active': False})
            with self.assertRaisesRegex(ValidationError, 'Kinds are using'):
                mine.unlink()
        with self.subTest('C7 a named person comes with a stand-in'):
            with self.assertRaisesRegex(ValidationError, 'and a stand-in'):
                self.Path.create({
                    'name': 'DEMO nobody', 'company_id': self.company.id,
                    'step_ids': [(0, 0, {'kind': 'person',
                                         'user_id': self.named.id})]})
            with self.assertRaisesRegex(ValidationError, 'someone else'):
                self.own(['person'], person=self.named, standin=self.named)
            self.pay.active = False
            with self.assertRaisesRegex(ValidationError, 'can sign in'):
                self.own(['person'], person=self.named, standin=self.pay)
            self.pay.active = True
            with self.assertRaisesRegex(ValidationError, 'someone else'):
                self.Path.create({
                    'name': 'DEMO swap', 'company_id': self.company.id,
                    'step_ids': [
                        (0, 0, {'kind': 'person', 'sequence': 1,
                                'user_id': self.named.id,
                                'standin_user_id': self.standin.id}),
                        (0, 0, {'kind': 'person', 'sequence': 2,
                                'user_id': self.standin.id,
                                'standin_user_id': self.named.id})]})
        with self.subTest('C8 one company'):
            theirs = self.ready('hr', other_co)
            with self.assertRaisesRegex(ValidationError, 'another company'):
                self.main(kind).write({'path_id': theirs.id})
            foreign = self.kind('hr', company=other_co)
            with self.assertRaisesRegex(ValidationError, 'another company'):
                self.Use.create({'company_id': self.company.id,
                                 'leave_type_id': foreign.id,
                                 'path_id': self.ready('hr').id})
        with self.subTest('C9 main and exceptions'):
            north = self.Path.search([('division_id', '=', division.id),
                                      ('company_id', '=', self.company.id)],
                                     limit=1)
            with self.assertRaisesRegex(ValidationError, "main path"):
                self.main(kind).write({'path_id': north.id})
            with self.assertRaisesRegex(ValidationError,
                                        'made for this part'):
                self.Use.create({'company_id': self.company.id,
                                 'leave_type_id': kind.id,
                                 'division_id': division.id,
                                 'path_id': self.ready('hr').id})
            lone = self.kind('hr')
            self.main(lone).unlink()
            with self.assertRaisesRegex(ValidationError, 'main path first'):
                self.Use.create({'company_id': self.company.id,
                                 'leave_type_id': lone.id,
                                 'division_id': division.id,
                                 'path_id': north.id})
            with self.assertRaisesRegex(ValidationError, 'already has a path'):
                self.Use.create({'company_id': self.company.id,
                                 'leave_type_id': kind.id,
                                 'path_id': self.ready('hr').id})
        with self.subTest('the long-leave number is at least one'):
            with self.assertRaises(ValidationError):
                self.company.pb_lp_long_days = 0

    # ================================================================= 9
    def test_09_the_main_path_tells_the_kind(self):
        kind = self.kind('both')
        use = self.main(kind)
        self.assertEqual(use.path_id, self.ready('both'))
        mine = self.own(['manager2', 'hr'])
        use.path_id = mine
        self.assertEqual(kind.leave_validation_type, 'hr')
        use.path_id = self.ready('none')
        self.assertEqual(kind.leave_validation_type, 'no_validation')
        use.path_id = self.ready('both')
        self.assertEqual(kind.leave_validation_type, 'both')

    # ================================================================ 10
    def test_10_the_kind_moves_every_main_path(self):
        other = self.env['res.company'].create({'name': 'DEMO LS Gamma'})
        shared = self.kind('hr', shared=True)
        self.assertEqual(self.main(shared, other).path_id,
                         self.ready('hr', other))
        shared.leave_validation_type = 'manager'
        self.assertEqual(self.main(shared).path_id, self.ready('manager'))
        self.assertEqual(self.main(shared, other).path_id,
                         self.ready('manager', other))
        # the old form writing it through a leave of the kind (related field)
        mine = self.own(['manager2', 'payroll'])
        self.main(shared).path_id = mine
        self.assertEqual(shared.leave_validation_type, 'hr')
        shared.leave_validation_type = 'hr'
        self.assertEqual(self.main(shared).path_id, mine,
                         '"hr" is what an own path already says')
        self.assertEqual(self.main(shared, other).path_id,
                         self.ready('hr', other))
        shared.leave_validation_type = 'both'
        self.assertEqual(self.main(shared).path_id, self.ready('both'))

    # ================================================================ 11
    def test_11_no_approval_is_type_wide(self):
        other = self.env['res.company'].create({'name': 'DEMO LS Delta'})
        shared = self.kind('manager', shared=True)
        self.main(shared).path_id = self.ready('none')
        self.assertEqual(shared.leave_validation_type, 'no_validation')
        self.assertEqual(self.main(shared, other).path_id,
                         self.ready('none', other))
        self.main(shared).path_id = self.ready('manager')
        self.assertEqual(shared.leave_validation_type, 'manager')
        self.assertEqual(self.main(shared, other).path_id,
                         self.ready('hr', other))

    # ================================================================ 12
    def test_12_new_companies_and_kinds_get_their_rows(self):
        shared = self.kind('both', shared=True)
        fresh = self.env['res.company'].create({'name': 'DEMO LS Epsilon'})
        self.assertEqual(len(self.Path.with_context(active_test=False).search(
            [('company_id', '=', fresh.id)])), 4)
        self.assertEqual(self.main(shared, fresh).path_id,
                         self.ready('both', fresh))
        own_kind = self.kind('no_validation', company=fresh)
        self.assertEqual(self.main(own_kind, fresh).path_id,
                         self.ready('none', fresh))
        self.assertFalse(self.main(own_kind), 'not in another company')
        late = self.kind('manager', shared=True)
        for company in (self.company, fresh):
            self.assertEqual(self.main(late, company).path_id,
                             self.ready('manager', company))

    # ================================================================ 13
    def test_13_the_compiled_routes(self):
        safeguards = D.normalise(
            self.legacy.published_version_id.definition)['safeguards']
        tail_hr = {'key': 'x_hr', 'kind': 'approve', 'title': 'The HR team',
                   'who': {'mode': 'role', 'role': 'hr_lead',
                           'scope': 'company'},
                   'min_amount': 0,
                   'condition': {'fact': 'lp_extra_hr', 'op': 'eq',
                                 'value': True}}
        tail_pay = {'key': 'x_pay', 'kind': 'approve',
                    'title': 'The payroll team',
                    'who': {'mode': 'role', 'role': 'payroll_mgr',
                            'scope': 'company'},
                    'min_amount': 0,
                    'condition': {'fact': 'lp_extra_payroll', 'op': 'eq',
                                  'value': True}}

        def manager(step):
            return {'key': 's%d' % step.id, 'kind': 'approve',
                    'title': 'Their manager', 'who': {'mode': 'manager'},
                    'min_amount': 0,
                    'condition': {'fact': 'lp_has_manager', 'op': 'eq',
                                  'value': True}}

        def hr(step):
            return {'key': 's%d' % step.id, 'kind': 'approve',
                    'title': 'The HR team',
                    'who': {'mode': 'role', 'role': 'hr_lead',
                            'scope': 'company'},
                    'min_amount': 0, 'condition': None}

        def doc(steps):
            return {'schema_version': 1, 'steps': steps,
                    'tiers': {'enabled': False, 'fact': None},
                    'safeguards': safeguards}

        m, b, h = self.ready('manager'), self.ready('both'), self.ready('hr')
        bs = b.step_ids.sorted('sequence')
        mine = self.own(['manager', 'head', 'person'])
        ms = mine.step_ids.sorted('sequence')
        expected = {
            m: doc([manager(m.step_ids), tail_hr, tail_pay]),
            b: doc([manager(bs[0]), hr(bs[1]), tail_pay]),
            h: doc([hr(h.step_ids), tail_pay]),
            mine: doc([
                manager(ms[0]),
                {'key': 's%d' % ms[1].id, 'kind': 'approve',
                 'title': 'Department head',
                 'who': {'mode': 'adapter', 'slot': 'head',
                         'label': 'Department head'},
                 'min_amount': 0,
                 'condition': {'fact': 'lp_has_head', 'op': 'eq',
                               'value': True}},
                {'key': 's%d' % ms[2].id, 'kind': 'approve',
                 'title': self.named.name,
                 'who': {'mode': 'adapter', 'slot': 'person:%d' % ms[2].id,
                         'label': self.named.name},
                 'min_amount': 0, 'condition': None},
                tail_hr, tail_pay]),
        }
        caps = self.env['hr.leave']._approval_capabilities()
        for path, want in expected.items():
            got = path._lp_definition()
            self.assertEqual(got, want, path.name)
            self.assertFalse(D.validate(got, caps, env=self.env)['errors'],
                             path.name)
        self.assertIsNone(self.ready('none')._lp_definition())

    # ================================================================ 14
    def test_14_adopting_twice_makes_one_of_everything(self):
        self.adopt()
        self.adopt()
        self.assertTrue(self.company.pb_lp_adopted)
        paths = (self.ready('manager') | self.ready('both')
                 | self.ready('hr'))
        flows = self.Workflow.search([('company_id', '=', self.company.id),
                                      ('managed_by', '=', 'leave_path')])
        self.assertEqual(flows, paths.workflow_id)
        self.assertEqual(len(flows), 3)
        self.assertFalse(self.ready('none').workflow_id)
        for path in paths:
            versions = path.workflow_id.version_ids
            self.assertEqual(len(versions), 1, path.name)
            self.assertEqual(versions.status, 'published')
            bindings = self.Binding.search([
                ('kind_key', '=', 'lp:%d' % path.id)])
            self.assertEqual(len(bindings), 1)
            self.assertTrue(bindings.active)
            self.assertEqual(bindings.workflow_id, path.workflow_id)
            self.assertEqual(bindings.scope_key, '')
        # the company's own route is untouched and still bound
        self.assertEqual(self.company._lp_legacy_workflow(), self.legacy)
        # back again: the bindings end, the legacy route answers
        self.company._lp_unadopt()
        self.assertFalse(self.company.pb_lp_adopted)
        self.assertFalse(self.lp_bindings())
        self.assertEqual(len(self.lp_bindings(active=False)), 3)
        leave = self.leave(self.kind('both'))
        request = self.request(leave)
        self.assertEqual(request.kind_key, 'both')
        self.assertEqual(request.version_id.workflow_id, self.legacy)
        # and adopting again re-uses what is there
        self.adopt()
        self.assertEqual(len(self.lp_bindings(active=None)), 3)
        self.assertEqual(len(self.lp_bindings()), 3)
        self.assertEqual(len(self.Workflow.search([
            ('company_id', '=', self.company.id),
            ('managed_by', '=', 'leave_path')]).version_ids), 3)

    # ================================================================ 15
    def test_15_an_edit_publishes_once(self):
        self.adopt()
        mine = self.own(['manager', 'manager2'])
        flow = mine.workflow_id
        self.assertEqual(flow.managed_by, 'leave_path')
        self.assertEqual(len(flow.version_ids), 1)
        self.assertEqual(self.Binding.search([
            ('kind_key', '=', 'lp:%d' % mine.id)]).active, True)
        second = mine.step_ids.sorted('sequence')[1]
        second.kind = 'head'
        flow.invalidate_recordset()
        self.assertEqual(len(flow.version_ids), 2)
        self.assertEqual(flow.published_version_id.revision, 2)
        self.assertEqual(D.normalise(flow.published_version_id.definition)[
            'steps'][1]['who']['slot'], 'head')
        # an identical save publishes nothing; a new name renames the route
        second.write({'sequence': second.sequence})
        mine.write({'name': 'DEMO renamed path'})
        flow.invalidate_recordset()
        self.assertEqual(len(flow.version_ids), 2)
        self.assertEqual(flow.name, 'Time off · DEMO renamed path')
        # an unused own path that is removed puts its route away
        mine.unlink()
        self.assertFalse(flow.active)
        self.assertFalse(self.lp_bindings().filtered(
            lambda b: b.workflow_id == flow))

    # ================================================================ 16
    def test_16_is_the_legacy_route_still_the_default(self):
        self.assertTrue(self.company._lp_legacy_is_default())
        Version = self.env['biz.approval.workflow.version']
        engine = self.env['biz.approval.engine']

        def publish(definition):
            draft = Version.create({
                'workflow_id': self.legacy.id,
                'revision': max(self.legacy.version_ids.mapped('revision'))
                + 1, 'status': 'draft', 'definition': definition})
            checks = engine.with_context(
                approval_skip_coverage=True).validate_for_publish(draft.id)
            engine.publish(draft.id, draft.draft_revision, None, 'DEMO',
                           [w['code'] for w in checks['warnings']])
            self.legacy.invalidate_recordset()

        seeded = D.normalise(self.legacy.published_version_id.definition)
        retitled = dict(seeded, steps=[dict(s, title='DEMO %s' % s['title'])
                                       for s in seeded['steps']])
        publish(retitled)
        self.assertTrue(self.company._lp_legacy_is_default(),
                        'titles do not count')
        publish(dict(seeded, steps=seeded['steps'][:1]))
        self.assertFalse(self.company._lp_legacy_is_default())
        changed = [dict(s) for s in seeded['steps']]
        changed[1]['condition'] = {'fact': 'validation_type', 'op': 'in',
                                   'value': ['hr']}
        publish(dict(seeded, steps=changed))
        self.assertFalse(self.company._lp_legacy_is_default())

    # ================================================================ 17
    def test_17_a_company_that_is_not_adopted_is_untouched(self):
        kind = self.kind('both')
        request = self.request(self.leave(kind))
        self.assertEqual(request.kind_key, 'both')
        self.assertEqual(request.version_id.workflow_id, self.legacy)
        self.assertFalse([k for k in request.facts if k.startswith('lp_')])
        steps = self.included(request)
        legacy = [s['title'] for s in D.decision_steps(
            self.legacy.published_version_id.definition)]
        self.assertEqual(len(steps), 2)
        self.assertEqual(steps.mapped('title'), legacy)
        self.assertEqual(steps[0].seat_ids.acting_user_id, self.boss)
        self.assertEqual(steps[1].seat_ids.acting_user_id, self.hr)

    # ================================================================ 18
    def test_18_manager_only_the_manager_records_it(self):
        self.adopt()
        self.assertFalse(self.boss.has_group(
            'hr_holidays.group_hr_holidays_user'))
        leave = self.leave(self.kind('manager'))
        request = self.request(leave)
        self.assertEqual(request.kind_key, 'lp:%d' % self.ready('manager').id)
        steps = self.included(request)
        self.assertEqual(len(steps), 1)
        self.assertEqual(steps.seat_ids.acting_user_id, self.boss)
        leave.with_user(self.boss).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')
        self.assertEqual(request.state, 'applied')
        # the trail names the person who approved, not a background account
        tracked = self.env['mail.message'].search([
            ('model', '=', 'hr.leave'), ('res_id', '=', leave.id),
            ('tracking_value_ids', '!=', False)], order='id desc', limit=1)
        self.assertEqual(tracked.author_id, self.boss.partner_id)

    # ================================================================ 19
    def test_19_manager_then_hr(self):
        self.adopt()
        leave = self.leave(self.kind('both'))
        request = self.request(leave)
        steps = self.included(request)
        self.assertEqual([s.seat_ids.acting_user_id for s in steps],
                         [self.boss, self.hr])
        leave.with_user(self.boss).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'confirm')
        leave.with_user(self.hr).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')

    # ================================================================ 20
    def test_20_hr_only_and_no_approval(self):
        self.adopt()
        leave = self.leave(self.kind('hr'))
        steps = self.included(self.request(leave))
        self.assertEqual(steps.seat_ids.acting_user_id, self.hr)
        leave.with_user(self.hr).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')
        nobody = self.leave(self.kind('no_validation'), weeks=2)
        nobody.invalidate_recordset()
        self.assertEqual(nobody.state, 'validate')
        self.assertFalse(nobody.sudo().approval_request_id)

    # ================================================================ 21
    def test_21_no_manager_means_hr_decides(self):
        self.adopt()
        leave = self.leave(self.kind('manager'), user=self.loner,
                           employee=self.e_loner)
        request = self.request(leave)
        self.assertEqual(request.facts['lp_has_manager']['value'], False)
        self.assertEqual(request.facts['lp_extra_hr']['value'], True)
        steps = self.included(request)
        self.assertEqual(steps.mapped('key'), ['x_hr'])
        self.assertEqual(steps.seat_ids.acting_user_id, self.hr)

    # ================================================================ 22
    def test_22_two_managers_for_somebody_with_no_login(self):
        self.adopt()
        kind = self.kind('hr')
        self.main(kind).path_id = self.own(['manager', 'manager2'])
        leave = self.leave(kind, user=self.hr, employee=self.e_nologin)
        steps = self.included(self.request(leave))
        self.assertEqual([s.seat_ids.acting_user_id for s in steps],
                         [self.boss, self.boss2])
        leave.with_user(self.boss).action_approve()
        leave.with_user(self.boss2).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')

    # ================================================================ 23
    def test_23_the_department_head(self):
        self.adopt()
        kind = self.kind('hr')
        self.main(kind).path_id = self.own(['manager', 'head'])
        steps = self.included(self.request(self.leave(kind)))
        self.assertEqual([s.seat_ids.acting_user_id for s in steps],
                         [self.boss, self.head])
        # the head IS the manager: asked once, and no HR check is added
        self.dept.manager_id = self.e_boss
        request = self.request(self.leave(kind, weeks=2))
        self.assertEqual(request.facts['lp_has_head']['value'], False)
        self.assertEqual(request.facts['lp_extra_hr']['value'], False)
        steps = self.included(request)
        self.assertEqual(len(steps), 1)
        self.assertEqual(steps.seat_ids.acting_user_id, self.boss)

    # ================================================================ 24
    def test_24_a_named_person_and_their_stand_in(self):
        self.adopt()
        kind = self.kind('hr')
        self.main(kind).path_id = self.own(['person'])
        self.assertFalse(self.named.has_group(
            'hr_holidays.group_hr_holidays_user'))
        leave = self.leave(kind)
        steps = self.included(self.request(leave))
        self.assertEqual(steps.seat_ids.acting_user_id, self.named)
        leave.with_user(self.named).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')

        # the named person asks for their own leave: the stand-in is asked
        theirs = self.leave(kind, user=self.named, employee=self.e_named,
                            weeks=2)
        self.assertEqual(self.included(self.request(theirs))
                         .seat_ids.acting_user_id, self.standin)

        # the named person is on approved leave today: the stand-in
        away_kind = self.kind('hr')
        away = self.env['hr.leave'].sudo().with_context(
            leave_fast_create=True, leave_skip_state_check=True).create({
                'holiday_status_id': away_kind.id,
                'employee_id': self.e_named.id,
                'request_date_from': date.today() - timedelta(days=3),
                'request_date_to': date.today() + timedelta(days=3),
                'name': 'DEMO away'})
        self.env.cr.execute("UPDATE hr_leave SET state = 'validate' "
                            "WHERE id = %s", (away.id,))
        self.env.invalidate_all()
        while_away = self.leave(kind, weeks=3)
        self.assertEqual(self.included(self.request(while_away))
                         .seat_ids.acting_user_id, self.standin)
        self.env.cr.execute("UPDATE hr_leave SET state = 'cancel' "
                            "WHERE id = %s", (away.id,))
        self.env.invalidate_all()

        # the named person has left: the stand-in
        self.named.active = False
        gone = self.leave(kind, weeks=4)
        self.assertEqual(self.included(self.request(gone))
                         .seat_ids.acting_user_id, self.standin)

        # neither can: the request stops and says so
        self.standin.active = False
        stuck = self.leave(kind, weeks=5)
        request = self.request(stuck)
        self.assertEqual(request.state, 'blocked')
        self.assertEqual(
            request.block_reason,
            'Neither %s nor their stand-in %s can approve this right now.'
            % (self.named.name, self.standin.name))
        self.assertNotEqual(stuck.state, 'validate')

    # ================================================================ 25
    def test_25_an_exception_for_one_part_of_the_business(self):
        self.adopt()
        north = self.env['pb.division'].create({'name': 'DEMO LS North'})
        self.env['pb.division.link'].create({
            'division_id': north.id, 'department_id': self.dept.id,
            'date_from': '2020-01-01'})
        kind = self.kind('manager')
        two = self.own(['manager', 'manager2'], division=north)
        self.Use.create({'company_id': self.company.id,
                         'leave_type_id': kind.id,
                         'division_id': north.id, 'path_id': two.id})
        inside = self.request(self.leave(kind))
        self.assertEqual(inside.kind_key, 'lp:%d' % two.id)
        self.assertEqual([s.seat_ids.acting_user_id
                          for s in self.included(inside)],
                         [self.boss, self.boss2])
        outside = self.request(self.leave(kind, user=self.out,
                                          employee=self.e_out))
        self.assertEqual(outside.kind_key,
                         'lp:%d' % self.ready('manager').id)
        self.assertEqual(self.included(outside).seat_ids.acting_user_id,
                         self.boss)

    # ================================================================ 26
    def test_26_the_long_leave_switch(self):
        self.adopt()
        self.company.write({'pb_lp_long_on': True, 'pb_lp_long_days': 10})
        manager = self.kind('manager')
        long_one = self.request(self.leave(manager, days=11))
        self.assertEqual(self.included(long_one).mapped('key')[-1], 'x_hr')
        short = self.request(self.leave(manager, weeks=5, days=10))
        self.assertNotIn('x_hr', self.included(short).mapped('key'))
        both = self.kind('both')
        twice = self.request(self.leave(both, user=self.out,
                                        employee=self.e_out, days=11))
        steps = self.included(twice)
        self.assertEqual(len(steps), 2, 'HR is not asked twice')
        self.assertEqual(steps[1].seat_ids.acting_user_id, self.hr)

    # ================================================================ 27
    def test_27_the_unpaid_switch_reads_the_pay_setting(self):
        self.adopt()
        self.company.pb_lp_unpaid_on = True
        quiet = self.kind('manager', name='DEMO LS Special leave',
                          pb_pay_treatment='unpaid', pb_pay_funding='none')
        loud = self.kind('manager', name='DEMO LS Unpaid trip',
                         pb_pay_treatment='paid')
        undecided = self.kind('manager', name='DEMO LS unpaid study',
                              pb_pay_treatment='unconfigured',
                              pb_pay_funding='unconfigured')
        self.assertTrue(kind_is_unpaid(quiet))
        self.assertFalse(kind_is_unpaid(loud))
        self.assertTrue(kind_is_unpaid(undecided), 'the words, undecided')
        self.assertEqual(self.env['pb.timeoff']._kind_unpaid(loud), False)
        added = self.request(self.leave(quiet))
        self.assertIn('x_hr', self.included(added).mapped('key'))
        not_added = self.request(self.leave(loud, weeks=2))
        self.assertNotIn('x_hr', self.included(not_added).mapped('key'))

    # ================================================================ 28
    def test_28_the_payroll_switch_counts_this_companys_runs(self):
        self.adopt()
        self.company.pb_lp_payrun_on = True
        kind = self.kind('manager')
        self._run(self.monday(1), self.e_staff, 'done')
        paid = self.request(self.leave(kind))
        self.assertIn('x_pay', self.included(paid).mapped('key'))
        self.assertEqual(self.included(paid)[-1].seat_ids.acting_user_id,
                         self.pay)
        other = self.env['res.company'].create({'name': 'DEMO LS Zeta'})
        stranger = self.env['hr.employee'].create({
            'name': 'DEMO LS stranger', 'company_id': other.id})
        self._run(self.monday(2), stranger, 'done', company=other)
        theirs = self.request(self.leave(kind, weeks=2))
        self.assertNotIn('x_pay', self.included(theirs).mapped('key'))
        self._run(self.monday(3), self.e_staff, 'cancel')
        cancelled = self.request(self.leave(kind, weeks=3))
        self.assertNotIn('x_pay', self.included(cancelled).mapped('key'))
        self._run(self.monday(4), self.e_staff, 'draft')
        draft = self.request(self.leave(kind, weeks=4))
        self.assertNotIn('x_pay', self.included(draft).mapped('key'))

    # ================================================================ 29
    def test_29_somebody_with_nobody_above_them_is_never_waved_through(self):
        self.adopt()
        paths = [self.ready('manager'), self.ready('both'), self.ready('hr'),
                 self.own(['manager2']), self.own(['head']),
                 self.own(['manager', 'manager2', 'head'])]
        for week, path in enumerate(paths, start=1):
            kind = self.kind('hr')
            self.main(kind).path_id = path
            leave = self.leave(kind, user=self.loner, employee=self.e_loner,
                               weeks=week)
            request = self.request(leave)
            self.assertEqual(request.state, 'pending', path.name)
            self.assertTrue(self.included(request), path.name)
            self.assertNotEqual(leave.state, 'validate', path.name)

    # ================================================================ 30
    def test_30_only_the_last_approver_records_it(self):
        self.adopt()
        kind = self.kind('hr')
        self.main(kind).path_id = self.own(['person', 'hr'])
        leave = self.leave(kind)
        request = self.request(leave)
        Leave = self.env['hr.leave']
        # nobody with a seat, while it is still waiting: nothing happens
        with self.assertRaises(UserError):
            Leave.with_user(self.pay).browse(leave.id)._approval_apply(request)
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'confirm')
        # the named person decides the first step
        leave.with_user(self.named).action_approve()
        first, last = self.included(request)
        self.assertEqual(first.status, 'done')
        # make the request look finished; the named person sits on step 1
        with engine_writes():   # a fixture, made directly
            last.sudo().write({'status': 'done'})
            last.seat_ids.sudo().write({'status': 'approved'})
            request.sudo().write({'state': 'approved'})
        as_named = Leave.with_user(self.named).browse(leave.id)
        with self.assertRaisesRegex(UserError, 'not allowed to record'):
            as_named._approval_apply(request)
        # a look-alike marker does not open the door
        with self.assertRaisesRegex(UserError, 'not allowed to record'):
            as_named.with_context(
                _pb_completed_leave_route=('x', leave.id))._approval_apply(
                request)
        with self.assertRaises(AccessError):
            as_named.with_context(
                _pb_completed_leave_route=(object(), leave.id)
            )._check_double_validation_rules(leave.employee_id, 'validate')
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'confirm')
        # the person on the LAST step records it
        Leave.with_user(self.hr).browse(leave.id)._approval_apply(request)
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')

    # ================================================================ 31
    def _stuck(self, kind, weeks):
        leave = self.leave(kind, weeks=weeks)
        request = self.request(leave)
        self.assertEqual(request.state, 'blocked')
        return leave

    def test_31_a_stuck_route_is_mended_not_walked_past(self):
        self.adopt()
        kind = self.kind('hr')
        self.main(kind).path_id = self.own(['person'])
        self.named.active = False
        self.standin.active = False
        stuck = self._stuck(kind, 1)
        with self.assertRaisesRegex(UserError, re.escape(WAITING)):
            stuck.with_user(self.officer).action_approve()
        stuck.with_user(self.admin).action_approve()
        stuck.invalidate_recordset()
        self.assertEqual(stuck.state, 'validate')
        refused = self._stuck(kind, 2)
        with self.assertRaisesRegex(UserError, re.escape(WAITING)):
            refused.with_user(self.officer).action_refuse()
        refused.with_user(self.admin).action_refuse()
        refused.invalidate_recordset()
        self.assertEqual(refused.state, 'refuse')

    # ================================================================ 32
    def _payroll_notes(self, leave):
        return self.env['mail.activity'].search([
            ('res_model', '=', 'hr.leave'), ('res_id', '=', leave.id),
            ('summary', '=',
             'Time off in a month whose pay is being worked out')])

    def test_32_payroll_is_told_about_leave_nobody_approves(self):
        kind = self.kind('no_validation')
        self._run(self.monday(1), self.e_staff, 'done')
        told = self.leave(kind)
        told.invalidate_recordset()
        self.assertEqual(told.state, 'validate')
        notes = self._payroll_notes(told)
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes.user_id, self.pay)
        self.assertIn('Nobody needed to approve it.', notes.note)
        self.assertFalse(self._payroll_notes(self.leave(kind, weeks=3)),
                         'not a month being paid')
        self.env['biz.approval.responsibility'].search([
            ('company_id', '=', self.company.id),
            ('role_id', '=', self.role_pay.id)]).write({'active': False})
        self._run(self.monday(5), self.e_staff, 'done')
        nobody = self.leave(kind, weeks=5)
        self.assertEqual(nobody.state, 'validate')
        self.assertFalse(self._payroll_notes(nobody))

    # ================================================================ 33
    def test_33_a_leave_policy_refusal_still_refuses(self):
        self.adopt()
        vn = self.env.ref('base.vn')
        policy = self.env['pb.leave.policy.edition'].with_company(
            self.company).create({
                'name': 'DEMO LS policy', 'code': 'DEMO-LS-1',
                'company_id': self.company.id, 'country_id': vn.id,
                'effective_from': '2026-01-01',
                'source_reference': 'DEMO Handbook',
                'workflow_mode': 'email_form',
                'workflow_authority_ref': 'DEMO owner approval'})
        self.env['pb.leave.policy.rule'].with_company(self.company).create({
            'name': 'DEMO annual', 'edition_id': policy.id,
            'category': 'annual', 'quantity': 20, 'counting': 'working',
            'limit_period': 'year', 'pay_treatment': 'paid',
            'pay_funding': 'employer'})
        policy.action_publish()
        self.e_staff.write({'pb_leave_policy_id': policy.id,
                            'pb_policy_full_time_confirmed': True})
        kind = self.kind('hr', pb_policy_category='annual',
                         pb_policy_country_id=vn.id)
        self.main(kind).path_id = self.own(['person'])
        leave = self.leave(kind)
        self.assertTrue(leave.sudo().pb_policy_rule_id)
        request = self.request(leave)
        leave.with_user(self.named).action_approve()
        request.invalidate_recordset()
        leave.invalidate_recordset()
        self.assertEqual(request.state, 'approved')
        self.assertNotEqual(leave.state, 'validate')
        self.assertIn('could not be recorded', request.block_reason)
        self.assertIn("asks for the manager's email and the signed leave form",
                      request.block_reason)
        self.assertNotIn('not allowed', request.block_reason)

    # ================================================================ 34
    def test_34_every_new_word_in_both_languages(self):
        for module, words in NEW_WORDS.items():
            folder = ADDONS / module / 'i18n'
            for lang in ('vi_VN', 'id_ID'):
                path = folder / ('%s.po' % lang)
                catalog = polib.pofile(str(path))
                # the server's own reader takes the whole file (AM146)
                with open(path, 'rb') as handle:
                    entries = list(PoFileReader(handle))
                self.assertTrue(entries, path)
                for word in words:
                    entry = catalog.find(word)
                    self.assertTrue(entry and entry.msgstr.strip(),
                                    '%s %s: %s' % (module, lang, word))
                    self.assertNotRegex(entry.msgstr, BANNED)
                    self.assertTrue(any(c.startswith('module')
                                        for c in [entry.comment or '']),
                                    '%s %s: %s' % (module, lang, word))
            pot = folder / ('%s.pot' % module)
            if pot.exists():
                template = polib.pofile(str(pot))
                for word in words:
                    self.assertTrue(template.find(word),
                                    '%s.pot: %s' % (module, word))
            for word in words:
                self.assertNotRegex(word, BANNED)
        for rel in ('pb_leave_setup/models/leave_path.py',
                    'pb_leave_setup/models/leave_path_adapter.py'):
            text = (ADDONS / rel).read_text()
            for literal in re.findall(r"_\(\s*['\"](.+?)['\"]", text):
                self.assertNotRegex(literal, BANNED, rel)
