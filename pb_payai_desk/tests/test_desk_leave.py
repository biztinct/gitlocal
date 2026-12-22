# -*- coding: utf-8 -*-
"""Time off, on the leave paths the product ships."""
from unittest import SkipTest

from odoo.tests import tagged

from odoo.addons.pb_leave_setup.tests.test_leavesetup_p1 import LeaveSetupCase

from ..desk import registry as R
from .common import DeskHelp


@tagged('post_install', '-at_install', 'payai_desk')
class TestDeskLeave(DeskHelp, LeaveSetupCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if 'pb.leave.path' not in cls.env:
            raise SkipTest('Leave set-up is not installed')
        cls.hr_manager = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'DEMO Hope HR-manager', 'login': 'desk_ls_hrm',
            'company_id': cls.company.id, 'company_ids': [(6, 0, cls.company.ids)],
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id,
                                  cls.env.ref('hr.group_hr_manager').id,
                                  cls.env.ref('hr_holidays.group_hr_holidays_manager').id])]})

    def setUp(self):
        super().setUp()
        self.no_provider()

    def desk(self, user):
        return self.env['payai.desk'].with_user(user).with_company(self.company)

    def asked(self, user, leave, question):
        look = self.desk(user).rpc_look('hr.leave', leave.id)
        self.assertTrue(look['ok'], look)
        return look, self.desk(user).rpc_ask(look['case_id'], question)

    def no_login_leave(self):
        """The manager has no login, so the HR team is asked instead."""
        self.adopt()
        kind = self.kind('manager')
        self.e_staff.write({'parent_id': self.e_nologin.id, 'leave_manager_id': False})
        leave = self.leave(kind)
        request = self.request(leave)
        self.assertEqual(request.state, 'pending')
        self.assertEqual(self.included(request).seat_ids.user_id, self.hr)
        return leave

    def test_manager_without_a_login(self):
        leave = self.no_login_leave()
        question = 'Why was the manager not asked?'
        for user in (self.hr_manager, self.staff):
            look, answer = self.asked(user, leave, question)
            self.assertEqual(look['subject']['model'], 'hr.leave')
            self.assertIn(question, look['questions'])
            self.assertEqual((answer['state'], answer['headline']), (
                'setup', 'This went to somebody else because the manager cannot approve yet.'))
            note = self.note(user, answer['case_id'])
            self.assertIn('DEMO Nell No-login (Manager of DEMO', note['reason'])
            self.assertIn({'label': "DEMO Nell No-login's login", 'value': 'None'},
                          note['facts'])
            self.assertNothingOf(note, answer, self.desk(user).rpc_case(answer['case_id']))
        self.assertEqual(self.desk(self.hr_manager).rpc_spot('hr.leave', [leave.id]),
                         {leave.id: 'The manager was not asked.'})

    def test_the_time_off_approver_is_the_one_who_is_asked(self):
        """Manager Bea can sign in; Time Off Approver Nia cannot. Leave asks
        Nia, so every part of the note is about Nia and that box."""
        self.adopt()
        kind = self.kind('manager')
        self.assertEqual(self.e_staff.parent_id.user_id, self.boss)
        self.e_staff.leave_manager_id = self.named
        self.named.active = False
        leave = self.leave(kind)
        self.assertEqual(self.included(self.request(leave)).seat_ids.user_id, self.hr)
        for user in (self.hr_manager, self.staff):
            _look, answer = self.asked(user, leave, 'Why was the manager not asked?')
            note = self.note(user, answer['case_id'])
            self.assertEqual(note['reason'], 'The login of DEMO Nia Named (Time Off Approver of '
                                             '%s) is switched off.' % self.e_staff.name)
            self.assertIn({'label': "Time Off Approver on %s's record" % self.e_staff.name,
                           'value': 'DEMO Nia Named'}, note['facts'])
            self.assertIn({'label': "DEMO Nia Named's login", 'value': 'Switched off'},
                          note['facts'])
            self.assertIn('as Time Off Approver on', note['fix_steps'][0])
            self.assertEqual(note['where'], [
                "DEMO Nia Named's login", "%s's record: Time Off Approver" % self.e_staff.name])
            self.assertNotIn('Bea', str(note))
            self.assertNothingOf(note, answer)

    def test_every_reason_is_about_the_time_off_approver(self):
        """The other reasons read the same box: an approver who is the person
        asking, and one who does not work in this company."""
        self.adopt()
        kind = self.kind('manager')
        beta = self.env['res.company'].create({'name': 'DEMO LS Beta'})
        away = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'DEMO Abe Away', 'login': 'desk_ls_away', 'company_id': beta.id,
            'company_ids': [(6, 0, beta.ids)],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        rows = ((self.staff, 'manager_asking', 'The manager is part of this request, so '
                                               'somebody else has to approve it.'),
                (away, 'manager_other_company', 'This went to somebody else because the '
                                                'manager cannot approve yet.'))
        for week, (approver, code, soft) in enumerate(rows, 1):
            self.e_staff.leave_manager_id = approver
            leave = self.leave(kind, weeks=week)
            self.assertEqual(self.included(self.request(leave)).seat_ids.user_id, self.hr)
            state, ctx = R.open_subject(self.desk(self.hr_manager).env, self.hr_manager.id,
                                        'hr.leave', leave.id)
            self.assertEqual(state, 'ok')
            self.assertIn(code, [f['verdict']['code'] for f in R.run_checks(ctx)
                                 if f['verdict']])
            for user in (self.hr_manager, self.staff):
                _look, answer = self.asked(user, leave, 'Why was the manager not asked?')
                self.assertEqual((answer['state'], answer['headline']), ('setup', soft))
                note = self.note(user, answer['case_id'])
                self.assertIn('%s (Time Off Approver of' % approver.name, note['reason'])
                self.assertEqual(note['where'],
                                 ["%s's record: Time Off Approver" % self.e_staff.name])
                self.assertIn('as Time Off Approver on', note['fix_steps'][0])
                self.assertNotIn('Bea', str(note))

    def test_a_manager_without_a_login_does_not_matter_when_the_approver_has_one(self):
        self.adopt()
        kind = self.kind('manager')
        self.e_staff.write({'parent_id': self.e_nologin.id, 'leave_manager_id': self.named.id})
        leave = self.leave(kind)
        self.assertEqual(self.included(self.request(leave)).seat_ids.user_id, self.named)
        look, _answer = self.asked(self.staff, leave, 'Why?')
        self.assertNotIn('Why was the manager not asked?', look['questions'])
        self.assertEqual(self.desk(self.hr_manager).rpc_spot('hr.leave', [leave.id]), {})

    def test_somebody_else_sees_nothing(self):
        leave = self.no_login_leave()
        look = self.desk(self.out).rpc_look('hr.leave', leave.id)
        self.assertEqual((look['ok'], look['state']), (False, 'no_access'))
        self.assertNotIn('DEMO', str(look))
        self.assertEqual(self.desk(self.out).rpc_spot('hr.leave', [leave.id]), {})

    def test_a_readable_leave_does_not_open_its_request(self):
        """The leave may be readable while its approval is not: the answer is
        no access, never the approval's people."""
        leave = self.no_login_leave()
        look = self.desk(self.officer).rpc_look('hr.leave', leave.id)
        self.assertEqual(look, {
            'ok': False, 'state': 'no_access',
            'text': 'I can only explain approvals you can see on the Approvals screen.'})
        opened = [u for u in (self.boss, self.named, self.officer)
                  if leave.with_user(u).has_access('read')]
        self.assertIn(self.officer, opened)
        for user in opened:
            env = self.desk(user).env
            state, ctx = R.open_subject(env, user.id, 'hr.leave', leave.id)
            shown = R.SUBJECTS['biz.approval.request']['gate'](
                env, env['biz.approval.request'].browse(self.request(leave).id),
                R.DeskContext(env, user.id))
            self.assertEqual(state, 'ok' if shown else 'no_access')
            if not shown:
                self.assertFalse(ctx.payload)

    def test_no_manager_in_the_ready_made_path(self):
        self.adopt()
        kind = self.kind('hr')
        _look, answer = self.asked(self.staff, self.leave(kind),
                                   'Why was the manager not asked?')
        self.assertEqual((answer['state'], answer['headline']), (
            'setup', 'This kind of request does not go to the manager at the moment.'))

    def test_leave_nobody_approves(self):
        self.adopt()
        leave = self.leave(self.kind('no_validation'))
        look, answer = self.asked(self.staff, leave, 'Where is this request now?')
        self.assertTrue(look['questions'])
        self.assertIn('This request did not go through the Approvals screen.', answer['headline'])
        self.assertEqual(answer['state'], 'answer')
