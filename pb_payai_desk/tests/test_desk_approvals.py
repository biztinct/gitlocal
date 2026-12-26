# -*- coding: utf-8 -*-
"""One real situation per check, built with the engine."""
from datetime import timedelta

from odoo import fields
from odoo.tests import tagged

from odoo.addons.biz_approval_workflow.tests.common import (
    build, people_step, role_step, team_step,
)

from ..desk.registry import weekdays_since
from .common import REQUEST, DeskCase, manager_step, strings


@tagged('post_install', '-at_install', 'payai_desk')
class TestDeskApprovals(DeskCase):

    def values(self, finding):
        return {f['label']: f['value'] for f in finding['facts']}

    # ---------------------------------------------------------------- state
    def test_state_waiting_and_decided(self):
        request = self.waiting()
        found = self.findings(self.preparer, request)
        self.assertEqual(self.values(found['waiting_for'])['Waiting for'], 'Bob Approver')
        self.decide(request, self.bob, 'ok')
        found = self.findings(self.preparer, request)
        self.assertIn('Bob Approver approved this on', found['decided']['verdict']['reason'])
        self.assertNotIn('waiting_for', found)

    # ---------------------------------------------------------------- stuck
    def test_stuck_without_a_manager(self):
        self.route([manager_step()])
        request = self.sent()
        self.assertEqual(request.state, 'blocked')
        for user in (self.hr, self.preparer):           # D9: the same for everybody
            answer = self.ask_desk(user, request, 'Why is this stuck?')
            self.assertEqual(answer['state'], 'setup')
            self.assertEqual(answer['headline'],
                             'This is stuck because there is nobody to ask yet.')
            note = self.note(user, answer['case_id'])
            self.assertEqual(note['reason'], 'Nobody is set as the manager of Preparer Pat, so '
                                             'nobody can be asked.')
            self.assertIn({'label': "Manager on Preparer Pat's record", 'value': 'Empty'},
                          note['facts'])
            self.assertEqual(note['fix_steps'][0], "Choose a manager on Preparer Pat's record.")
            self.assertEqual(note['where'], ["Preparer Pat's record: Manager"])

    def test_stuck_manager_who_cannot_be_asked(self):
        self.e_staff.parent_id = self.e_boss
        self.route([manager_step()])
        request = self.sent()
        found = self.findings(self.hr, request)['stuck_no_login']
        self.assertEqual(self.values(found)["Marta Lindqvist's login"], 'None')
        self.assertIn('Marta Lindqvist (Manager of Preparer Pat) has no login',
                      found['verdict']['reason'])
        self.e_boss.user_id = self.alice
        self.alice.active = False
        found = self.findings(self.hr, request)['stuck_login_off']
        self.assertEqual(self.values(found)["Marta Lindqvist's login"], 'Switched off')

    def test_stuck_but_ready_to_try_again(self):
        self.route([manager_step()])
        request = self.sent()
        self.e_boss.user_id = self.alice
        self.e_staff.parent_id = self.e_boss
        found = self.findings(self.preparer, request)
        self.assertIn('stuck_ready_now', found)
        self.assertNotIn('stuck_none', found)

    def test_stuck_when_the_record_is_closed_to_me(self):
        """The approvals screen shows the request; the record behind it does
        not open. The answer says what the screen says, and nothing more."""
        self.route([manager_step()])
        request = self.sent()
        self.env['ir.rule'].create({
            'name': 'closed', 'domain_force': "[(0, '=', 1)]",
            'model_id': self.env['ir.model']._get_id('biz.approval.generic.request')})
        answer = self.ask_desk(self.hr, request, 'Why is this stuck?')
        self.assertEqual(answer['state'], 'setup')
        self.assertFalse([t for t in strings([answer, self.note(self.hr, answer['case_id'])])
                          if "Preparer Pat's record" in t])

    def test_stuck_for_another_reason(self):
        self.route([role_step('ok', 'approver', scope='company')])
        request = self.sent()
        self.assertEqual(request.state, 'blocked')
        found = self.findings(self.preparer, request)
        self.assertIn('stuck', found)
        self.assertEqual(found['stuck']['verdict']['reason'],
                         self.desk(self.preparer).env['pb.approval.inbox'].get_request(
                             request.id, 'me')['block_reason'])

    # ---------------------------------------------------- manager not asked
    def test_manager_not_asked_no_manager(self):
        request = self.skipped_manager()
        self.assertEqual(request.state, 'pending')
        found = self.findings(self.hr, request)['manager_none']
        self.assertTrue(found['verdict']['problem'])
        self.assertEqual(self.values(found)['Waiting for'], 'Bob Approver')

    def test_manager_not_asked_no_login(self):
        self.e_staff.parent_id = self.e_boss
        request = self.skipped_manager()
        for user in (self.hr, self.preparer):
            answer = self.ask_desk(user, request, 'Why was the manager not asked?')
            self.assertEqual(answer['headline'], 'This went to somebody else because the '
                                                 'manager cannot approve yet.')
            note = self.note(user, answer['case_id'])
            self.assertIn('Marta Lindqvist (Manager of Preparer Pat) has no login',
                          note['reason'])
            self.assertIn({'label': "Marta Lindqvist's login", 'value': 'None'}, note['facts'])

    def test_manager_ready_now_is_not_a_problem(self):
        request = self.skipped_manager()
        self.e_boss.user_id = self.alice
        self.e_staff.parent_id = self.e_boss
        found = self.findings(self.hr, request)
        self.assertFalse(found['manager_ready_now']['verdict']['problem'])

    def test_path_without_a_manager(self):
        found = self.findings(self.preparer, self.waiting())
        self.assertFalse(found['path_without_manager']['verdict']['problem'])

    def test_manager_who_was_asked_gives_nothing(self):
        self.e_boss.user_id = self.alice
        self.e_staff.parent_id = self.e_boss
        self.route([manager_step()])
        found = self.findings(self.preparer, self.sent())
        self.assertFalse([c for c in found if c.startswith('manager') or c.startswith('path')])

    def test_manager_who_has_it_now_is_not_asked_about(self):
        """The path reaches them by role: no step says "their manager"."""
        self.e_boss.user_id = self.alice
        self.e_staff.parent_id = self.e_boss
        request = self.waiting(self.alice)
        for user in (self.hr, self.preparer):
            self.assertNotIn('path_without_manager', self.findings(user, request))
            self.assertNotIn('Why was the manager not asked?', self.look(user, request)['questions'])
        # with somebody else now: the question is a fair one again
        self.decide(request, self.alice, 'ok')
        self.assertIn('path_without_manager', self.findings(self.hr, request))

    # -------------------------------------------------- words of the approvals
    def test_times_and_status_read_like_the_inbox(self):
        self.preparer.tz = 'UTC'
        request = self.waiting()
        self.env.flush_all()
        self.env.cr.execute("UPDATE biz_approval_request SET submitted_at = %s WHERE id = %s",
                            ('2026-12-19 18:00:00', request.id))
        self.env.invalidate_all()

        def facts(lang):
            self.preparer.lang = lang
            desk = self.desk(self.preparer).with_context(lang=lang)
            look = desk.rpc_look(REQUEST, request.id)
            answer = desk.rpc_ask(look['case_id'], look['questions'][0])
            return look['subject']['facts_line'], strings(answer)
        line, said = facts('en_US')
        self.assertIn('Sat 19 Dec, 18:00', ' '.join(said))
        self.env['res.lang']._activate_lang('vi_VN')
        self.env['ir.module.module'].search([
            ('name', 'in', ('biz_approval_workflow', 'pb_payai_desk'))])._update_translations(['vi_VN'])
        line, said = facts('vi_VN')
        self.assertIn('18:00', ' '.join(said))
        self.assertNotIn('Waiting for', line + ' '.join(said))
        self.assertNotIn('Sat', ' '.join(said))

    # ------------------------------------------------------------- stand-in
    def test_stand_in(self):
        today = fields.Date.context_today(self.env['res.users'])
        self.env['biz.approval.delegation'].create({
            'company_id': self.company.id, 'principal_user_id': self.alice.id,
            'delegate_user_id': self.carol.id, 'date_from': today - timedelta(days=1),
            'date_to': today + timedelta(days=7), 'reason': 'Annual leave'})
        found = self.findings(self.preparer, self.waiting(self.alice))['stand_in']
        self.assertEqual(found['verdict']['reason'],
                         'Carol Backup is standing in for Alice Reviewer, so Carol Backup is '
                         'asked.')

    # ----------------------------------------------------------- older path
    def test_older_path(self):
        self.hold(self.role_approver, self.bob)
        flow, _version = self.route([role_step('ok', 'approver', scope='company')])
        request = self.sent()
        self.assertNotIn('older_path', self.findings(self.preparer, request))
        newer = self.env['biz.approval.workflow.version'].create({
            'workflow_id': flow.id, 'revision': 2, 'status': 'draft',
            'definition': build([role_step('new', 'approver', scope='company')])})
        self.publish(newer)
        self.env.flush_all()
        self.env.cr.execute(
            "UPDATE biz_approval_request SET submitted_at = %s WHERE id = %s",
            (fields.Datetime.now() - timedelta(days=2), request.id))
        self.env.invalidate_all()
        found = self.findings(self.preparer, request)['older_path']
        self.assertEqual(self.values(found)['Path used'], 'v1')
        self.assertEqual(self.values(found)['Path in use now'], 'v2')

    # ------------------------------------------------------- cannot approve
    def test_own_request(self):
        self.hold(self.role_approver, self.bob)
        self.route([role_step('ok', 'approver', scope='company')])
        request = self.sent(user=self.bob)
        self.assertEqual(request.state, 'pending')
        found = self.findings(self.bob, request)
        self.assertEqual(found['own_request']['verdict']['reason_user'],
                         'You sent this in, so somebody else has to approve it.')

    def test_not_your_turn(self):
        request = self.waiting()
        self.assertIn('not_your_turn', self.findings(self.preparer, request))
        self.assertNotIn('not_your_turn', self.findings(self.bob, request))

    # --------------------------------------------------------- waiting long
    def test_waiting_long(self):
        request = self.waiting()
        self.assertNotIn('waiting_long', self.findings(self.preparer, request))
        self.age(request, 14)
        found = self.findings(self.preparer, request)['waiting_long']
        self.assertTrue(found['verdict']['problem'])
        self.assertEqual(self.values(found)['Weekdays waited'], '10')

    def test_waiting_long_when_the_company_is_not_ticked(self):
        """Which companies are ticked in the top bar changes nothing; whether
        the person works in the company does."""
        request = self.waiting()
        self.age(request, 14)
        self.hr.company_ids = [(4, self.other_company.id)]
        desk = self.env['payai.desk'].with_user(self.hr).with_context(
            allowed_company_ids=[self.other_company.id])
        self.assertEqual(desk.rpc_spot(REQUEST, [request.id]),
                         {request.id: 'Waiting for 10 weekdays.'})
        look = desk.rpc_look(REQUEST, request.id)
        self.assertIn('Why is this still waiting?', look['questions'])
        answer = desk.rpc_ask(look['case_id'], 'Why is this still waiting?')
        self.assertEqual(answer['state'], 'answer')
        self.assertIn('10 weekdays', answer['headline'])

    # ------------------------------------------------ nobody left to decide
    HOLDER = 'This is waiting because the person it went to cannot approve yet.'

    def assertHolderSetup(self, request, code, user=None):
        user = user or self.preparer
        self.env.invalidate_all()
        found = self.findings(user, request)
        self.assertIn(code, found)
        for safe in ('waiting_for', 'waiting_long', 'not_your_turn', 'stand_in', 'moved'):
            self.assertNotIn(safe, found)
        for question in ('Why is this still waiting?', 'Who is this waiting for?', 'Hm?'):
            answer = self.ask_desk(user, request, question)
            self.assertEqual((answer['state'], answer['headline']), ('setup', self.HOLDER))
            self.assertNotIn('facts', answer)
        note = self.note(user, answer['case_id'])
        self.assertNothingOf(note, answer)
        self.assertEqual(self.desk(user).rpc_spot(REQUEST, [request.id]),
                         {request.id: 'The person asked cannot approve yet.'})
        return note

    def test_the_holders_login_is_switched_off(self):
        request = self.waiting()
        self.bob.active = False
        for days in (0, 19):                            # from the first day on
            self.age(request, days)
            note = self.assertHolderSetup(request, 'holder_login_off')
        self.assertEqual(note['reason'], 'The login of Bob Approver is switched off, so this '
                                         'step cannot be decided.')
        self.assertIn({'label': "Bob Approver's login", 'value': 'Switched off'}, note['facts'])
        self.assertIn('Weekdays waited', [f['label'] for f in note['facts']])
        self.assertEqual(note['fix_steps'][0], 'If they should still approve, switch the login '
                                               'of Bob Approver on. If not, do the next steps.')
        self.assertEqual(note['where'], ["Bob Approver's login", 'Approvals: this request',
                                         'Approvals: the approval path'])
        self.bob.active = True
        self.assertIn('waiting_long', self.findings(self.preparer, request))

    def test_the_holder_has_no_login(self):
        request = self.waiting()
        self.env.flush_all()
        self.env.cr.execute('UPDATE biz_approval_request_seat SET user_id = NULL, '
                            'acting_user_id = NULL WHERE request_id = %s', [request.id])
        note = self.assertHolderSetup(request, 'holder_no_login')
        self.assertEqual(note['reason'],
                         'Nobody with a login holds this step, so it cannot be decided.')

    def test_a_stand_in_whose_login_is_switched_off(self):
        today = fields.Date.context_today(self.env['res.users'])
        self.env['biz.approval.delegation'].create({
            'company_id': self.company.id, 'principal_user_id': self.alice.id,
            'delegate_user_id': self.carol.id, 'date_from': today - timedelta(days=1),
            'date_to': today + timedelta(days=7), 'reason': 'Annual leave'})
        request = self.waiting(self.alice)
        self.carol.active = False
        self.assertIn('Carol Backup', self.assertHolderSetup(request, 'holder_login_off')['reason'])

    def test_one_of_several_holders_is_switched_off(self):
        """One yes is enough: the others can still decide. All must say yes: no."""
        both = [self.bob.id, self.carol.id]
        for name, step, dead in (('one', team_step('ok', both), False),
                                 ('all', people_step('ok', both, kind='joint'), True)):
            self.bob.active = True
            self.env['biz.approval.binding'].search(
                [('company_id', '=', self.company.id)]).write({'active': False})
            self.route([step])
            request = self.sent(name=name)
            self.assertEqual(len(request.seat_ids), 2)
            self.bob.active = False
            self.env.invalidate_all()
            found = self.findings(self.preparer, request)
            self.assertEqual(('holder_login_off' in found, 'waiting_for' in found),
                             (dead, not dead), name)

    def test_weekdays(self):
        friday = fields.Datetime.to_datetime('2031-01-03 10:00:00')
        for day, want in (('03', 0), ('05', 0), ('06', 1), ('10', 5), ('13', 6), ('17', 10)):
            self.assertEqual(weekdays_since(
                friday, fields.Datetime.to_datetime('2031-01-%s 09:00:00' % day)), want)

    # ----------------------------------------------------------------- dots
    def test_dots_match_the_checks(self):
        fresh = self.waiting()
        old = self.sent(name='Another one')
        self.age(old, 14)
        desk = self.desk(self.preparer)
        notes = desk.rpc_spot(REQUEST, [fresh.id, old.id, old.id + 5000])
        self.assertEqual(notes, {old.id: 'Waiting for 10 weekdays.'})

    def test_dots_for_stuck_and_skipped(self):
        self.e_staff.parent_id = self.e_boss
        skipped = self.skipped_manager()
        self.assertEqual(self.desk(self.hr).rpc_spot(REQUEST, [skipped.id]),
                         {skipped.id: 'The manager was not asked.'})
        self.env['biz.approval.responsibility'].search(
            [('company_id', '=', self.company.id)]).write({'active': False})
        stuck = self.sent(name='No approver')
        self.assertEqual(stuck.state, 'blocked')
        self.assertIn('Stuck', self.desk(self.hr).rpc_spot(REQUEST, [stuck.id])[stuck.id])

    def test_dots_do_not_ask_once_per_row(self):
        self.e_staff.parent_id = self.e_boss
        ids = [self.skipped_manager().id]
        for i in range(9):                  # another person, another manager
            user = self._user('desk_row_%s' % i, 'Row Person %s' % i)
            boss = self.e_boss.create({'name': 'Row Boss %s' % i,
                                       'company_id': self.company.id})
            self.e_boss.create({'name': user.name, 'company_id': self.company.id,
                                'user_id': user.id, 'parent_id': boss.id})
            ids.append(self.sent(user=user, name='Row %s' % i).id)
        desk = self.desk(self.hr)

        def cost(wanted):
            self.env.flush_all()
            self.env.invalidate_all()
            before = self.env.cr.sql_log_count
            self.assertEqual(len(desk.rpc_spot(REQUEST, wanted)), len(wanted))
            return self.env.cr.sql_log_count - before

        cost(ids)
        few, many = cost(ids[:2]), cost(ids)
        self.assertLessEqual(many, few + 5)
        self.assertEqual(len(desk.rpc_spot(REQUEST, ids + list(range(10 ** 6, 10 ** 6 + 200)))),
                         len(ids))
