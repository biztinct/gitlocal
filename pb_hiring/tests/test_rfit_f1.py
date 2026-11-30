# -*- coding: utf-8 -*-
"""RFIT F1 — the rules that changed (tests 1–28 of the handover).

Fixtures are cloned from `InterviewCase` (test_interviews.py), `OfferCase`
(test_offer.py) and `P3Case` (test_requests_p3.py). A past interview is made
by scheduling it for tomorrow and then moving its hour into the past with a
plain system write (an hour that has gone cannot be ARRANGED, but it can age).
"""

from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.pb_hiring.models.interview_lock import lock_skipped


class RfitCase(TransactionCase):
    """One open role, one recruiter, one candidate, a two-person panel."""

    def setUp(self):
        super().setUp()
        ICP = self.env['ir.config_parameter'].sudo()
        ICP.set_param('pb_hiring.candidate_mail', '1')
        ICP.set_param('pb_hiring.interview_lock', '1')
        ICP.set_param('pb_hiring.signoff_advisory', '0')
        self.env['hr.recruitment.stage']._ensure_journey_stages()
        self.Stage = self.env['hr.recruitment.stage']
        self.company = self.env.company
        Employee = self.env['hr.employee']
        self.boss = Employee.create({
            'name': 'RFIT Boss', 'company_id': self.company.id,
            'work_email': 'rfit.boss@example.com'})
        self.head = Employee.create({
            'name': 'RFIT Head', 'company_id': self.company.id,
            'parent_id': self.boss.id, 'work_email': 'rfit.head@example.com'})
        self.dept = self.env['hr.department'].create({
            'name': 'RFIT Function', 'company_id': self.company.id,
            'manager_id': self.head.id})
        stamp = fields.Datetime.now().timestamp()
        self.recruiter = self.env['res.users'].create({
            'name': 'RFIT Recruiter', 'login': 'rfit.rec.%s' % stamp,
            'email': 'rfit.recruiter@example.com',
            'company_ids': [(4, self.company.id)], 'company_id': self.company.id,
            'group_ids': [(4, self.env.ref('pb_hiring.group_hiring_user').id)]})
        self.panel_one = Employee.create({
            'name': 'RFIT Panel One', 'company_id': self.company.id,
            'work_email': 'rfit.panel1@example.com'})
        self.req = self.env['pb.hiring.requisition'].sudo().create({
            'title': 'RFIT Role', 'department_id': self.dept.id,
            'company_id': self.company.id, 'requested_by_id': self.head.id,
            'recruiter_id': self.recruiter.id, 'headcount': 1,
            'requirements': 'Able to do the job.'})
        self.req._chain_state_write('open')
        self.req._on_opened()
        self.applicant = self._candidate('RFIT Candidate A')
        self.facade = self.env['pb.hiring']

    def _candidate(self, name):
        return self.env['hr.applicant'].sudo().create({
            'partner_name': name,
            'email_from': '%s@example.com' % name.lower().replace(' ', '.'),
            'job_id': self.req.job_id.id, 'company_id': self.company.id,
            'pb_requisition_id': self.req.id})

    def _tomorrow(self, hours=10):
        base = fields.Datetime.now() + timedelta(days=1)
        return base.replace(hour=hours, minute=0, second=0, microsecond=0)

    def _schedule(self, applicant=None, **extra):
        values = {
            'requisition_id': self.req.id,
            'applicant_id': (applicant or self.applicant).id,
            'start': self._tomorrow(), 'duration_minutes': 45,
            'mode': 'in_person', 'location': 'RFIT Room',
            'panel_employee_ids': [self.panel_one.id],
        }
        values.update(extra)
        return self.env['pb.hiring.interview'].schedule(values)

    def _past(self, interview, days=2):
        interview.sudo().write({'start': fields.Datetime.now() - timedelta(days=days)})
        self.assertLess(interview.stop, fields.Datetime.now())
        return interview

    def _put(self, applicant, key):
        with lock_skipped():
            applicant.sudo().write({'stage_id': self.Stage._pb_stage(key).id})

    def _move(self, key, apps=None, user=None):
        apps = apps or self.applicant
        facade = self.facade.with_user(user or self.recruiter)
        return facade.act('journey_stage', {'applicant_ids': apps.ids, 'key': key})

    def _logs(self, applicant=None):
        return self.env['pb.hiring.stage.log'].sudo().search_count(
            [('applicant_id', '=', (applicant or self.applicant).id)])

    def tearDown(self):
        try:
            self.env['mail.mail'].sudo().search(
                [('state', '=', 'outgoing')]).write({'state': 'cancel'})
        except Exception:               # noqa: BLE001
            pass
        super().tearDown()


# =========================================================================
#  A — the interview lock (tests 1–10)
# =========================================================================
@tagged('post_install', '-at_install', 'rfit_f1')
class TestRfitLock(RfitCase):

    def setUp(self):
        super().setUp()
        self._put(self.applicant, 'shortlist')
        self.iv = self._past(self._schedule())

    def test_01_board_move_forward_is_locked(self):
        logs, mails = self._logs(), self.env['mail.mail'].sudo().search_count([])
        res = self._move('phone')
        self.assertFalse(res.get('moved'))
        self.assertFalse(res.get('ok', True))
        self.assertEqual(len(res['locked']), 1)
        row = res['locked'][0]
        self.assertEqual(row['interview_id'], self.iv.id)
        self.assertEqual(row['applicant_id'], self.applicant.id)
        self.assertTrue(row['round'] and row['when'])
        self.assertIn('has no result yet', res['message'])
        self.assertEqual(self.applicant.stage_id.pb_key, 'shortlist')
        self.assertEqual(self._logs(), logs)
        self.assertEqual(self.env['mail.mail'].sudo().search_count([]), mails)
        self.assertNotIn('interview_prompt', res)

    def test_02_direct_write_and_next_round_raise(self):
        with self.assertRaises(UserError) as caught:
            self.applicant.with_user(self.recruiter).write(
                {'stage_id': self.Stage._pb_stage('phone').id})
        self.assertIn('RFIT Candidate A', str(caught.exception))
        with self.assertRaises(UserError):
            self.applicant.sudo().write({'stage_id': self.Stage._pb_stage('discussion_1').id})
        with self.assertRaises(UserError):
            self.applicant.action_pb_next_round()
        self.assertEqual(self.applicant.stage_id.pb_key, 'shortlist')

    def _answered_then_moves(self, answer):
        if answer == 'attended':
            self.facade.with_user(self.recruiter).act('mark_done', {'interview_id': self.iv.id})
        else:
            self.facade.with_user(self.recruiter).act(
                'no_show', {'interview_id': self.iv.id, 'by': answer})
        res = self._move('phone')
        self.assertEqual([m['id'] for m in res['moved']], [self.applicant.id])
        self.assertEqual(self.applicant.stage_id.pb_key, 'phone')

    def test_03a_after_attended(self):
        self._answered_then_moves('attended')
        self.assertEqual(self.iv.state, 'done')

    def test_03b_after_candidate_no_show(self):
        self._answered_then_moves('candidate')
        self.assertEqual((self.iv.state, self.iv.no_show_by), ('no_show', 'candidate'))

    def test_03c_after_interviewer_no_show(self):
        self._answered_then_moves('interviewer')
        self.assertEqual((self.iv.state, self.iv.no_show_by), ('no_show', 'interviewer'))

    def test_04_closed_and_backward_moves_are_never_locked(self):
        res = self._move('screening')
        self.assertEqual(self.applicant.stage_id.pb_key, 'screening', res)
        res = self._move('interview_reject')
        self.assertEqual(self.applicant.stage_id.pb_key, 'interview_reject', res)
        # ...and back into the pipeline from a closed stage IS forward.
        res = self._move('shortlist')
        self.assertTrue(res.get('locked'))
        self.assertEqual(self.applicant.stage_id.pb_key, 'interview_reject')

    def test_05_future_cancelled_and_moved_away_do_not_lock(self):
        other = self._candidate('RFIT Candidate F')
        self._put(other, 'shortlist')
        self._schedule(applicant=other)          # tomorrow
        self.assertTrue(self._move('phone', apps=other).get('moved'))
        # cancelled
        self.iv.action_cancel(note='RFIT')
        self.assertTrue(self._move('phone').get('moved'))
        # rescheduled away: a fresh past interview, moved to tomorrow
        third = self._candidate('RFIT Candidate R')
        self._put(third, 'shortlist')
        iv3 = self._past(self._schedule(applicant=third))
        self.assertTrue(self._move('phone', apps=third).get('locked'))
        iv3.reschedule({'start': self._tomorrow(14), 'reason': 'RFIT',
                        'delay_kind': 'internal'})
        self.assertEqual(iv3.state, 'rescheduled')
        self.assertTrue(self._move('phone', apps=third).get('moved'))

    def test_06_bulk_with_one_locked_moves_nobody(self):
        b, c = self._candidate('RFIT Candidate B'), self._candidate('RFIT Candidate C')
        for app in (b, c):
            self._put(app, 'shortlist')
        res = self._move('phone', apps=self.applicant | b | c)
        self.assertFalse(res['moved'])
        self.assertEqual([r['applicant_id'] for r in res['locked']], [self.applicant.id])
        self.assertIn('RFIT Candidate A', res['message'])
        self.assertNotIn('RFIT Candidate B', res['message'])
        self.assertEqual({a.stage_id.pb_key for a in self.applicant | b | c}, {'shortlist'})
        with self.assertRaises(UserError):
            (self.applicant | b | c).sudo().write({'stage_id': self.Stage._pb_stage('phone').id})
        self.assertEqual({a.stage_id.pb_key for a in self.applicant | b | c}, {'shortlist'})

    def test_07_switch_off_no_lock_anywhere(self):
        self.env['ir.config_parameter'].sudo().set_param('pb_hiring.interview_lock', '0')
        self.assertTrue(self._move('phone').get('moved'))
        self.applicant.sudo().write({'stage_id': self.Stage._pb_stage('assignment').id})
        self.assertEqual(self.applicant.stage_id.pb_key, 'assignment')

    def test_08_booking_the_next_round_refuses_before_anything_is_made(self):
        step = self.env['pb.hiring.step'].sudo().create({
            'requisition_id': self.req.id, 'name': 'Discussion 1', 'sequence': 10,
            'kind': 'interview', 'stage_id': self.Stage._pb_stage('discussion_1').id})
        before = self.env['pb.hiring.interview'].sudo().search_count([])
        events = self.env['calendar.event'].sudo().search_count([])
        with self.assertRaises(UserError):
            self._schedule(step_id=step.id, start=self._tomorrow(15))
        self.assertEqual(self.env['pb.hiring.interview'].sudo().search_count([]), before)
        self.assertEqual(self.env['calendar.event'].sudo().search_count([]), events)
        self.assertEqual(self.applicant.stage_id.pb_key, 'shortlist')

    def test_09_a_signed_offer_still_moves_to_post_offer(self):
        offer = self.env['pb.hiring.offer'].sudo().create({
            'requisition_id': self.req.id, 'applicant_id': self.applicant.id,
            'job_title': 'RFIT Role', 'start_date': fields.Date.today() + timedelta(days=30)})
        offer._move_to_post_offer()
        self.assertEqual(self.applicant.stage_id.pb_key, 'post_offer')
        offer._mark_applicant_hired()
        self.assertEqual(self.applicant.stage_id.pb_key, 'joined')

    def test_10_automation_move_stage_logs_the_sentence(self):
        rule = self.env['pb.hiring.automation.rule'].sudo().create({
            'company_id': self.company.id, 'event': 'interview_scheduled',
            'action': 'move_stage', 'once_per_candidate': False,
            'target_stage_id': self.Stage._pb_stage('discussion_1').id})
        res = rule._run_for(self.applicant, self.req, None, 'interview_scheduled')
        self.assertEqual(res['status'], 'failed')
        run = self.env['pb.hiring.automation.run'].sudo().search(
            [('rule_id', '=', rule.id)], order='id desc', limit=1)
        self.assertIn('has no result yet', run.result)
        self.assertEqual(self.applicant.stage_id.pb_key, 'shortlist')
