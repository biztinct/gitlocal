# -*- coding: utf-8 -*-
"""OPENROLE P6b — a team head's "Raise a hiring request" is the guided screen
in REQUEST MODE (four steps), and the old 4-step pop-up is retired.

The handover's numbered cases 1–16 (docs/handovers/openrole/
OPENROLE_P6B_HANDOVER.md §6). The design built is the handover's second
choice (§3.2): nothing exists on the server until "Send the request", so the
"draft" cases (3, 5, 6, 12) check that nothing is made or reachable before it.
Case 15 (static) is the last class.
"""

import ast
import base64
import json
import re
from datetime import timedelta
from pathlib import Path

from odoo import fields
from odoo.exceptions import AccessError
from odoo.modules.module import get_module_path
from odoo.tests import tagged

from odoo.addons.pb_hiring.models.role_studio import (
    REQUEST_FIELD_STEP, REQUEST_STEPS, STEPS)

from .test_requests_p3 import P3Case

ROOT = Path(get_module_path('pb_hiring'))
PDF = base64.b64encode(b'%PDF-1.4\n% DEMO OR6b job description\n').decode()
DOCX = base64.b64encode(b'PK\x03\x04DEMO OR6b assignment brief').decode()


def _read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding='utf-8')


@tagged('post_install', '-at_install', 'openrole_p6b')
class TestRoleStudioP6b(P3Case):
    """`stranger` runs "P3 Sales" (its manager is `head`): a team head — may
    raise a request, is not on the hiring team."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        Users = env['res.users'].with_context(no_reset_password=True)
        cls.head2_user = Users.create({
            'name': 'Or6b Second Head', 'login': 'or6b.head2@example.com',
            'email': 'or6b.head2@example.com', 'company_id': cls.co.id,
            'company_ids': [(6, 0, [cls.co.id])],
            'group_ids': [(6, 0, [env.ref('base.group_user').id])]})
        Emp = env['hr.employee'].sudo()
        cls.head2 = Emp.create({'name': 'DEMO Or6b Second Head',
                                'company_id': cls.co.id,
                                'user_id': cls.head2_user.id})
        cls.dept2 = env['hr.department'].sudo().create({
            'name': 'DEMO OR6b Field', 'company_id': cls.co.id,
            'manager_id': cls.head2.id})
        cls.no_login = Emp.create({'name': 'DEMO Or6b Interviewer',
                                   'company_id': cls.co.id})
        other = env['res.company'].create({'name': 'DEMO OR6b Other Co'})
        cls.other_dept = env['hr.department'].sudo().create({
            'name': 'DEMO OR6b Elsewhere', 'company_id': other.id})
        cls.other_emp = Emp.create({'name': 'DEMO Or6b Outsider',
                                    'company_id': other.id})
        Rule = env['pb.hiring.country.rule'].sudo()
        rule = Rule.search([('company_id', '=', cls.co.id),
                            ('country_id', '=', cls.country.id)], limit=1)
        vals = {'recruiter_id': cls.recruiter.id, 'ta_lead_id': cls.lead.id}
        if rule:
            rule.write(vals)
        else:
            Rule.create(dict(vals, company_id=cls.co.id,
                             country_id=cls.country.id))
        env['ir.config_parameter'].sudo().set_param('pb_hiring.notify_mail', '1')

    # ------------------------------------------------------------ helpers
    def _studio(self, user=None):
        return self.env['pb.hiring.role.studio'].with_user(
            user or self.stranger).with_company(self.co)

    def _vals(self, **extra):
        vals = {
            'title': 'DEMO Field Lead', 'department_id': self.dept.id,
            'country_id': self.country.id, 'role_type': 'new_role',
            'headcount': 2, 'location': 'DEMO Can Tho',
            'reporting_manager_id': self.manager.id, 'pb_role_level': 'Senior',
            'requirements': 'DEMO run the field team',
            'budget_cost': 120000.0, 'currency_id': self.co.currency_id.id,
            'pb_target_close_date': str(fields.Date.today() + timedelta(days=30)),
            'pb_assignment': False,
            'interviews': [{'employee_id': self.manager.id,
                            'focus': 'DEMO can they lead a team'}],
        }
        vals.update(extra)
        return vals

    def _count(self):
        return self.env['pb.hiring.requisition'].sudo().search_count([])

    def _mails(self):
        return self.env['mail.mail'].sudo().search_count([])

    def _todos(self):
        return self.env['mail.activity'].sudo().search_count([])

    def _send(self, user=None, **extra):
        res = self._studio(user).send_request(self._vals(**extra))
        self.assertTrue(res.get('ok'), res)
        return self.env['pb.hiring.requisition'].browse(res['id'])

    def _stage(self, key):
        return self.env['hr.recruitment.stage'].sudo()._pb_stage(key)

    # ------------------------------------------------------------ 1. blank
    def test_01_request_mode_for_a_team_head_only(self):
        res = self._studio().blank(mode='request')
        self.assertEqual(res['mode'], 'request')
        self.assertEqual(res['steps'], list(REQUEST_STEPS))
        self.assertEqual(set(res['locks']), set(STEPS))
        for step in STEPS:
            self.assertEqual(res['locks'][step]['locked'], step not in REQUEST_STEPS, step)
        # The four lists and company defaults, without the hiring team's rates.
        self.assertEqual(set(res['options']),
                         {'departments', 'countries', 'role_types', 'currencies', 'money'})
        self.assertEqual(res['options']['money'][self.co.id], {'base': self.co.currency_id.id})
        depts = {row['id'] for row in res['options']['departments']}
        self.assertIn(self.dept.id, depts)
        self.assertNotIn(self.other_dept.id, depts, 'another company is not raisable')
        # the part of the business they run is chosen; they are the reports-to
        self.assertEqual(res['role']['department_id'], self.dept.id)
        self.assertEqual(res['role']['reporting_manager_id'], self.head.id)
        # the same answer without asking for request mode (any door)
        self.assertEqual(self._studio().blank()['mode'], 'request')
        # a plain employee is refused in plain words
        with self.assertRaises(AccessError):
            self._studio(self.hr).blank(mode='request')
        # the hiring team asking for request mode gets the full screen
        full = self._studio(self.recruiter).blank(mode='request')
        self.assertNotEqual(full.get('mode'), 'request')
        self.assertEqual(full['steps'], list(STEPS))

    # ------------------------------------------------------------ 2. step 1
    def test_02_step_one_refusals_make_nothing(self):
        before = self._count()
        for key in ('title', 'department_id', 'country_id'):
            with self.subTest(missing=key):
                res = self._studio().request_check(self._vals(**{key: False}), 'role')
                self.assertIs(res['ok'], False)
                self.assertEqual((res['step'], res['field']), ('role', key))
                self.assertTrue(res['message'])
                res = self._studio().send_request(self._vals(**{key: False}))
                self.assertIs(res['ok'], False)
                self.assertEqual(res['step'], 'role')
        # a typed value is refused on its own step
        res = self._studio().request_check(self._vals(headcount=0), 'role')
        self.assertEqual((res['ok'], res['step'], res['field']), (False, 'role', 'headcount'))
        self.assertEqual(self._count(), before)

    # ------------------------------------------------------------ 3. no draft
    def test_03_leaving_step_one_makes_and_sends_nothing(self):
        before = (self._count(), self._mails(), self._todos())
        res = self._studio().request_check(self._vals(), 'role')
        self.assertTrue(res['ok'], res)
        self.assertTrue(res['checks']['can_send'])
        self.assertTrue(res['checks']['next'])
        self.assertEqual((self._count(), self._mails(), self._todos()), before)

    # ------------------------------------------------------------ 4. whitelist
    def test_04_only_the_old_wizard_s_fields_are_written(self):
        preset = self.env['pb.hiring.stage.preset'].sudo().search(
            [('company_id', '=', self.co.id)], limit=1)
        req = self._send(
            recruiter_id=self.lead.id, state='open', request_state='agreed',
            pb_signoff_path='none', is_confidential=True, remarks='DEMO no',
            scorecard_family='gtm', pb_stage_preset_id=preset.id or 1,
            pb_plan_set=True, target_start_date='2030-01-01',
            recruiter_manager_id=self.lead.id, budget_confirmed=5,
            pb_staff_posting='staff', referral_open=True)
        # OPENROLE P8 (D1): Send also sends it in (was 'writing')
        self.assertEqual((req.state, req.request_state), ('setup', 'sent_in'))
        self.assertEqual(req.recruiter_id, self.recruiter, 'the country rule decides')
        self.assertFalse(req.pb_signoff_path)
        self.assertFalse(req.is_confidential)
        self.assertFalse(req.remarks)
        self.assertFalse(req.pb_stage_preset_id)
        self.assertFalse(req.pb_plan_set)
        self.assertFalse(req.target_start_date)
        self.assertFalse(req.budget_confirmed)
        self.assertFalse(req.referral_open)
        self.assertEqual(set(REQUEST_FIELD_STEP), {
            'pb_reach', 'pb_reach_country_ids',
            'title', 'department_id', 'country_id', 'role_type', 'headcount',
            'location', 'reporting_manager_id', 'pb_role_level', 'requirements',
            'budget_cost', 'currency_id', 'pb_target_close_date', 'pb_assignment'})

    # ------------------------------------------------------------ 5. whose
    def test_05_another_team_head_cannot_reach_it_the_owner_reads_it(self):
        req = self._send()
        Studio = self._studio(self.head2_user)
        for call in (lambda: Studio.load(req.id),
                     lambda: Studio.save(req.id, {'title': 'DEMO taken'}),
                     lambda: Studio.discard(req.id),
                     lambda: Studio.checks(req.id)):
            with self.assertRaises(AccessError):
                call()
        with self.assertRaises(AccessError):
            req.with_user(self.head2_user).check_access('read')
        # the owner reads it on the role's page (not in the studio)
        req.with_user(self.stranger).check_access('read')
        # (the round's stage name is read for them: a team head holds no read on
        # recruitment stages — the old wizard's request hit the same wall)
        page = self._facade(self.stranger).get_requisition(req.id)
        self.assertEqual([s['stage'] for s in page['steps']],
                         [self._stage('discussion_1').name])
        self.assertEqual(req.title, 'DEMO Field Lead')

    # ------------------------------------------------------------ 6. invisible
    def test_06_nothing_exists_server_side_before_send(self):
        Req = self.env['pb.hiring.requisition'].with_user(self.recruiter)
        before = Req.search_count([])
        self._studio().blank()
        self._studio().request_check(self._vals(), 'role')
        self._studio().request_check(self._vals(), 'interviews')
        self.assertEqual(Req.search_count([]), before)
        req = self._send()
        self.assertEqual(Req.search_count([]), before + 1)
        self.assertIn(req, Req.search([]), 'the recruiter sees the sent request')

    # ------------------------------------------------------------ 7. checks
    def test_07_checks_list_each_gap_on_its_step_send_refused(self):
        thin = {'title': 'DEMO Thin', 'department_id': self.dept.id,
                'country_id': self.country.id}
        res = self._studio().request_check(thin)
        self.assertTrue(res['ok'])
        bad = {(r['step'], r['field']) for r in res['checks']['rows'] if r['kind'] == 'bad'}
        self.assertEqual(bad, {
            ('role', 'reporting_manager_id'), ('role', 'pb_role_level'),
            ('role', 'requirements'), ('role', 'location'),     # OPENROLE P8 (D1)
            ('signoff', 'budget_cost'),
            ('signoff', 'currency_id'), ('signoff', 'pb_target_close_date'),
            ('interviews', 'iv_person_0')})
        self.assertFalse(res['checks']['can_send'])
        before = self._count()
        res = self._studio().send_request(thin)
        self.assertIs(res['ok'], False)
        self.assertEqual(res['step'], 'role')
        self.assertEqual(self._count(), before)
        # a job description file answers "what they need to be able to do"
        res = self._studio().request_check(self._vals(requirements='', jd_filename='brief.pdf'))
        self.assertNotIn('requirements', {r['field'] for r in res['checks']['rows'] if r['kind'] == 'bad'})

    # ------------------------------------------------------------ 8. interviews
    def test_08_one_discussion_is_enough_and_is_a_round(self):
        before = self._count()
        res = self._studio().send_request(self._vals(interviews=[]))
        self.assertEqual((res['ok'], res['step']), (False, 'interviews'))
        res = self._studio().send_request(self._vals(interviews=[
            {'employee_id': self.manager.id, 'focus': ''}]))
        self.assertEqual((res['ok'], res['step']), (False, 'interviews'))
        res = self._studio().send_request(self._vals(interviews=[
            {'employee_id': self.other_emp.id, 'focus': 'DEMO x'}]))
        self.assertEqual((res['ok'], res['step']), (False, 'interviews'))
        self.assertEqual(self._count(), before)
        req = self._send()
        steps = req.sudo().step_ids
        self.assertEqual(len(steps), 1)
        self.assertEqual(steps.pb_panel_employee_ids, self.manager)
        self.assertEqual(steps.notes, 'DEMO can they lead a team')
        self.assertEqual(steps.stage_id, self._stage('discussion_1'))
        self.assertEqual(steps.owner_id, self.boss_user, 'the interviewer\'s login runs it')
        self.assertEqual(steps.kind, 'interview')
        # the second discussion only, by someone with no login
        req = self._send(title='DEMO Field Lead Two', interviews=[
            {'employee_id': False, 'focus': ''},
            {'employee_id': self.no_login.id, 'focus': 'DEMO hands-on'}])
        step = req.sudo().step_ids
        self.assertEqual(len(step), 1)
        self.assertEqual(step.stage_id, self._stage('discussion_2'))
        self.assertEqual(step.pb_panel_employee_ids, self.no_login)
        self.assertFalse(step.owner_id)

    # ------------------------------------------------------------ 9. parity
    def test_09_parity_with_the_old_wizard(self):
        today = fields.Date.today() + timedelta(days=40)
        answers = self._vals(title='DEMO Parity Seat', pb_target_close_date=str(today),
                             pb_assignment=True, jd_filename='jd.pdf', jd_file=PDF,
                             assignment_filename='task.docx', assignment_file=DOCX)
        mails0, todos0 = self._mails(), self._todos()
        res = self._studio().send_request(answers)
        self.assertTrue(res['ok'], res)
        new = self.env['pb.hiring.requisition'].browse(res['id'])
        mails1, todos1 = self._mails(), self._todos()
        made = self._facade(self.stranger).act('create', {
            'title': 'DEMO Parity Seat', 'department_id': self.dept.id,
            'country_id': self.country.id, 'role_type': 'new_role', 'headcount': 2,
            'location': 'DEMO Can Tho', 'reporting_manager_id': self.manager.id,
            'role_level': 'Senior', 'requirements': 'DEMO run the field team',
            'jd_file': PDF, 'jd_filename': 'jd.pdf',
            'interviews': [{'owner_id': self.boss_user.id, 'focus': 'DEMO can they lead a team'},
                           {'owner_id': '', 'focus': ''}, {'owner_id': '', 'focus': ''}],
            'assignment': True, 'assignment_file': DOCX, 'assignment_filename': 'task.docx',
            'budget_cost': 120000.0, 'currency_id': self.co.currency_id.id,
            'target_close_date': str(today)})
        # OPENROLE P8 (D1): the studio's Send also sends it in, so the old
        # door is compared WITH its own send-in press ("Send it in myself")
        self._facade(self.stranger).act('send_in', {'requisition_id': made['id']})
        old = self.env['pb.hiring.requisition'].browse(made['id'])
        mails2, todos2 = self._mails(), self._todos()
        a, b = new.sudo(), old.sudo()
        for name in ('title', 'department_id', 'company_id', 'country_id', 'role_type',
                     'headcount', 'location', 'requirements', 'requested_by_id',
                     'reporting_manager_id', 'pb_role_level', 'pb_assignment',
                     'pb_target_close_date', 'budget_cost', 'currency_id', 'recruiter_id',
                     'recruiter_manager_id', 'request_state', 'state', 'scorecard_family',
                     'pb_visible_stage_ids', 'target_start_date', 'pb_jd_filename',
                     'pb_jd_file', 'pb_assignment_filename', 'pb_assignment_file',
                     'budget_status', 'is_confidential', 'pb_told', 'pb_signoff_path',
                     'pb_stage_preset_id', 'referral_open', 'published'):
            with self.subTest(field=name):
                self.assertEqual(a[name], b[name])
        self.assertTrue(a.pb_form_id and b.pb_form_id, 'both got their form copy')
        self.assertEqual(a.request_state, 'sent_in')      # OPENROLE P8 (D1)
        self.assertEqual(a.recruiter_id, self.recruiter)

        def rounds(req):
            return [(s.name, s.sequence, s.owner_id, s.notes, s.kind, s.stage_id)
                    for s in req.step_ids.sorted('sequence')]
        self.assertEqual(rounds(a), rounds(b))
        # the notices: the same number to the same people, once each
        self.assertEqual(mails1 - mails0, mails2 - mails1)
        self.assertGreater(mails1 - mails0, 0, 'hiring emails are on: the recruiter is told')
        self.assertEqual(todos1 - todos0, todos2 - todos1)
        Mail = self.env['mail.mail'].sudo()

        def to(req):
            return sorted(str(x or '') for x in Mail.search([
                ('model', '=', req._name), ('res_id', '=', req.id)]).mapped('email_to'))

        def todo(req):
            return sorted(self.env['mail.activity'].sudo().search([
                ('res_model', '=', req._name), ('res_id', '=', req.id)]).mapped('user_id.id'))
        self.assertEqual(to(a), to(b))
        self.assertEqual(todo(a), todo(b))
        # the role's timeline: the same notes and the same tracked changes, once
        # both requests' changes are written out (a request's end does it)
        self.env.cr.flush()
        a.invalidate_recordset(['message_ids'])
        b.invalidate_recordset(['message_ids'])

        def notes(req):
            return [(m.message_type, m.subtype_id.id, str(m.body or ''),
                     sorted((t.field_id.name, t.old_value_char or '', t.new_value_char or '')
                            for t in m.tracking_value_ids))
                    for m in req.message_ids.sorted('id')]
        self.assertEqual(notes(a), notes(b))

    # ------------------------------------------------------------ 10. twice
    def test_10_sending_twice_makes_and_sends_nothing_more(self):
        first = self._studio().send_request(self._vals())
        self.assertTrue(first['ok'])
        counts = (self._count(), self._mails(), self._todos())
        again = self._studio().send_request(self._vals())
        self.assertTrue(again['ok'])
        self.assertTrue(again.get('already'))
        self.assertEqual(again['id'], first['id'])
        self.assertEqual((self._count(), self._mails(), self._todos()), counts)

    # ------------------------------------------------------------ 11. no powers
    def test_11_a_team_head_has_no_recruiter_powers(self):
        req = self._send()
        stage = self._stage('discussion_1')
        Studio = self._studio()
        calls = {
            'open': lambda: Studio.open(req.id),
            'stages_save': lambda: Studio.stages_save(req.id, []),
            'advert_start': lambda: Studio.advert_start(req.id, 1),
            'advert_save': lambda: Studio.advert_save(req.id, {'title': 'x'}),
            'form_pick': lambda: Studio.form_pick(req.id, 1),
            'places_save': lambda: Studio.places_save(req.id, []),
            'close': lambda: Studio.close(req.id, 'DEMO'),
            'interview_save': lambda: Studio.interview_save(req.id, stage.id, {'focus': 'x'}),
            'file_save': lambda: Studio.file_save(req.id, 'jd', 'a.pdf', PDF),
            'confirm_agreed': lambda: Studio.confirm_agreed(req.id),
        }
        for name, call in calls.items():
            with self.subTest(verb=name), self.assertRaises(AccessError):
                call()
        self.assertEqual((req.state, req.request_state), ('setup', 'sent_in'))

    # ------------------------------------------------------------ 12. discard
    def test_12_a_sent_request_cannot_be_discarded_from_here(self):
        req = self._send()
        with self.assertRaises(AccessError):
            self._studio().discard(req.id)
        self.assertEqual(req.state, 'setup')
        # a request still being written has nothing on the server to discard
        before = self._count()
        self._studio().request_check(self._vals(title='DEMO Never Sent'))
        self.assertEqual(self._count(), before)

    # ------------------------------------------------------------ 13. recruiter
    def test_13_the_recruiter_sees_the_answers_on_the_right_steps(self):
        req = self._send(pb_assignment=True, assignment_filename='task.docx',
                         assignment_file=DOCX)
        res = self._studio(self.recruiter).load(req.id)
        self.assertEqual(res['mode'], 'setup')
        role = res['role']
        self.assertEqual(role['budget_cost'], 120000.0)
        self.assertTrue(role['pb_target_close_date'])
        self.assertEqual(role['requirements'], 'DEMO run the field team')
        self.assertEqual(role['reporting_manager_id'], self.manager.id)
        self.assertEqual(role['pb_role_level'], 'Senior')
        self.assertTrue(role['pb_assignment'])
        self.assertEqual(res['files']['assignment']['name'], 'task.docx')
        self.assertEqual(role['request_state'], 'sent_in')     # OPENROLE P8 (D1)
        round1 = [rd for rd in res['interviews']['rounds']
                  if rd['stage_id'] == self._stage('discussion_1').id]
        self.assertTrue(round1, 'Discussion 1 is one of the role\'s rounds')
        self.assertEqual([p['id'] for p in round1[0]['people']], [self.manager.id])
        self.assertEqual(round1[0]['focus'], 'DEMO can they lead a team')
        # it is on step 2 as a request already under way (the studio leaves it as it is)
        signoff = [r for r in res['checks']['rows'] if r['step'] == 'signoff']
        self.assertTrue(signoff)

    # ------------------------------------------------------------ 14. files
    def test_14_files_round_trip_wrong_ones_are_refused(self):
        req = self._send(jd_filename='jd.pdf', jd_file=PDF, pb_assignment=True,
                         assignment_filename='task.docx', assignment_file=DOCX)
        rec = req.sudo()
        self.assertEqual(base64.b64decode(rec.pb_jd_file), base64.b64decode(PDF))
        self.assertEqual(rec.pb_jd_filename, 'jd.pdf')
        self.assertEqual(base64.b64decode(rec.pb_assignment_file), base64.b64decode(DOCX))
        self.assertEqual(rec.pb_assignment_filename, 'task.docx')
        before = self._count()
        fake = base64.b64encode(b'not a pdf at all').decode()
        big = base64.b64encode(b'%PDF' + b'0' * (10 * 1024 * 1024 + 10)).decode()
        for name, data, step in (('jd.txt', PDF, 'role'), ('jd.pdf', fake, 'role'),
                                 ('jd.pdf', big, 'role')):
            with self.subTest(name=name, size=len(data)):
                res = self._studio().send_request(self._vals(
                    title='DEMO File %s' % len(data), jd_filename=name, jd_file=data))
                self.assertEqual((res['ok'], res['step'], res['field']),
                                 (False, step, 'pb_jd_file'))
        res = self._studio().send_request(self._vals(
            title='DEMO Brief', pb_assignment=True, assignment_filename='task.exe',
            assignment_file=DOCX))
        self.assertEqual((res['ok'], res['step']), (False, 'interviews'))
        self.assertEqual(self._count(), before)

    # ------------------------------------------------------------ 16. old verb
    def test_16_the_old_create_verb_is_unchanged(self):
        self.assertTrue(hasattr(self.env['pb.hiring'], '_act_create'))
        res = self._facade(self.stranger).act('create', {
            'title': 'DEMO OR6b Head asks', 'department_id': self.dept.id})
        req = self.env['pb.hiring.requisition'].browse(res['id'])
        self.assertEqual((req.state, req.request_state), ('setup', 'writing'))
        self.assertEqual(req.requested_by_id, self.head)
        # the budget check a team head sees: the verdict, never what is left
        check = self._studio().budget_check({'department_id': self.dept.id,
                                             'budget_cost': 5, 'id': req.id})
        self.assertIsNone(check['remaining'])
        self.assertIsNotNone(self._studio(self.recruiter).budget_check(
            {'department_id': self.dept.id, 'budget_cost': 5})['remaining'])
        # the people search serves a team head (reports to, interviewers)
        names = [r['name'] for r in self._studio().find_people('Budi')]
        self.assertIn('Budi Santoso', names)
        with self.assertRaises(AccessError):
            self._studio(self.hr).find_people('Budi')


# =========================================================================
#  Static (case 15)
# =========================================================================
#: Every user-visible string P6b added (the studio's own files are read whole
#: by the P1 static tests too).
P6B_JS = (
    "What role do you need?", "Tell us the basics. The hiring team takes it from there.",
    "What it will cost", "What will it cost, and by when?", "The figures your sign-off is based on.",
    "Who should interview?", "Up to three discussions, each with what to look for.",
    "Check and send", "Ready to send your request?", "Nothing reaches anyone until you send it.",
    "Continue", "New request", "Not sent yet", "Steps to raise a request", "The request so far",
    "Send the request", "Cancel this request", "Cancel this request?",
    "Your answers are cleared. Nothing was sent.", "Cancel the request", "Keep writing",
    "Your request is with the hiring team", "See the request", "What happens next",
    "Ready to send", "Add the cost", "Name an interviewer", "Add another discussion",
    "Who interviews", "Or attach a job description file",
    "Reports to", "Level", "Cost", "Needed by", "Interviews",
    "Sending…", "Raising a hiring request is for the person who runs that part of the business.",
    "Discussion %s", "1 discussion", "%s discussions", "Remove discussion %s", "Take out %s",
)
P6B_XML = ("About the job", "When you press Send the request", "The request so far",
           "Continue your request", "Raise a hiring request")
P6B_PY = (
    "The hiring team sets this up once your request is in.", "The hiring team sets this.",
    "Choose the country.", "Say who they will report to.", "Add the level.",
    "Say what the person needs to be able to do.", "Or attach a job description file.",
    "Add the expected yearly cost.", "Choose the currency.", "Say when the person is needed by.",
    "Name at least one interviewer and what they look for.",
    "Discussion %s needs an interviewer and what they look for. Until then it is left out.",
    "Expected yearly cost: %s", "Needed by %s", "Interviews: %(n)s %(word)s",
    "discussion", "discussions", "%s recruits it and gets an email and a to-do about it.",
    "%s recruits it.", "You recruit it.",
    "It waits on the Hiring board until the hiring team names a recruiter.",
    "It is agreed as soon as it is sent in.", "Once sent in, it waits for %s to agree.",
    "It is over budget, so %s will be told when you send it in.",
)


@tagged('post_install', '-at_install', 'openrole_p6b')
class TestRoleStudioStaticP6b(P3Case):

    def test_p6b_s1_the_wizard_is_gone_the_door_stays(self):
        board_xml = _read('static', 'src', 'xml', 'hiring_board.xml')
        board_js = _read('static', 'src', 'js', 'hiring_board.js')
        for gone in ('startRaise', 'saveRaise', 'validateRequestStep', 'requestUpload',
                     'state.raising', 'pbhr-wizard', 'data-coach="hi-wizard"',
                     'Let’s shape your next hire'):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, board_xml)
                self.assertNotIn(gone, board_js)
        self.assertNotIn('pbhr-wizard', _read('static', 'src', 'scss', 'hiring.scss'))
        self.assertIn('data-coach="hi-raise"', board_xml)
        self.assertEqual(board_xml.count('this.raiseRequest()'), 2)
        self.assertIn('raiseRequest()', _read('static', 'src', 'js', 'hiring_requests_p3.js'))
        self.assertIn('pb_mode: "request"', _read('static', 'src', 'js', 'hiring_requests_p3.js'))
        # the old verb stays (scripts and tests call it)
        self.assertIn('def _act_create(', _read('models', 'pb_hiring.py'))
        self.assertIn('def _act_create(', _read('models', 'journey.py'))

    def test_p6b_s2_the_anchor_registry_agrees_with_the_templates(self):
        reg = json.loads((ROOT.parent / 'pb_learn' / 'static' / 'src' / 'anchors.json')
                         .read_text(encoding='utf-8'))
        self.assertNotIn('hi-wizard', reg['product'])
        self.assertIn('hi-raise', reg['product'])
        for key, spec in reg['product'].items():
            if not spec['file'].startswith('pb_hiring/') or spec.get('retired'):
                continue
            with self.subTest(anchor=key):
                text = (ROOT.parent / spec['file']).read_text(encoding='utf-8')
                self.assertIn('data-coach="%s"' % key, text)
        learn = ast.literal_eval((ROOT.parent / 'pb_learn' / '__manifest__.py').read_text())
        self.assertGreaterEqual(tuple(map(int, learn['version'].split('.'))), (19, 0, 20, 13, 45))

    def test_p6b_s3_steps_strings_style_version(self):
        words = _read('static', 'src', 'js', 'role_studio_words.js')
        block = words[words.index('export function requestSteps()'):]
        block = block[:block.index('\n}\n')]
        self.assertEqual(tuple(re.findall(r'key: "(\w+)"', block)), REQUEST_STEPS)
        import polib
        wanted = [(m, 'odoo-javascript') for m in P6B_JS + P6B_XML] + \
            [(m, 'odoo-python') for m in P6B_PY]
        for lang in ('vi_VN', 'id_ID'):
            catalog = polib.pofile(str(ROOT / 'i18n' / ('%s.po' % lang)))
            entries = {}
            for entry in catalog:
                entries.setdefault(entry.msgid, []).append(entry)
            for msg, flag in wanted:
                with self.subTest(lang=lang, msg=msg):
                    found = entries.get(msg)
                    self.assertTrue(found, 'no %s entry' % lang)
                    self.assertTrue(any(e.msgstr for e in found))
                    self.assertFalse(any(re.search(r'(?i)\bodoo\b', e.msgstr) for e in found))
                    self.assertIn(flag, '\n'.join(e.comment or '' for e in found))
        for msg, _flag in wanted:
            self.assertNotRegex(msg, r'(?i)\bodoo\b')
        src = re.sub(r'/\*.*?\*/', '', _read('static', 'src', 'scss', 'role_studio.scss'), flags=re.S)
        src = re.sub(r'//[^\n]*', '', src)
        for sel in re.findall(r'([^{};]+)\{', src):
            self.assertNotIn('.pbgs-', sel, 'a pbgs- class is restyled: %s' % sel.strip())
        manifest = ast.literal_eval(_read('__manifest__.py'))
        self.assertGreaterEqual(tuple(map(int, manifest['version'].split('.'))), (19, 0, 2, 38, 0))
