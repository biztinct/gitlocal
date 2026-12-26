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

from .test_requests_p3 import P3Case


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


# =========================================================================
#  B — sign-offs that never hold an offer (tests 11–17)
# =========================================================================
class RfitOfferCase(TransactionCase):
    """A fresh company with the offer route seeded (hiring manager, then the
    Head of HR seat), so the engine path is the one under test."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.co = env['res.company'].create({'name': 'RFIT Offer Company',
                                            'email': 'hiring@rfit-offer.example'})
        Users = env['res.users'].with_context(no_reset_password=True)

        def user(login, groups):
            return Users.create({
                'name': login.split('@')[0].replace('.', ' ').title(),
                'login': login, 'email': login,
                'company_id': cls.co.id, 'company_ids': [(6, 0, [cls.co.id])],
                'group_ids': [(6, 0, [env.ref(g).id for g in groups])]})
        cls.recruiter = user('rfit.offer.rec@example.com',
                             ['base.group_user', 'pb_hiring.group_hiring_user'])
        cls.hr = user('rfit.offer.hr@example.com', ['base.group_user'])
        cls.boss_user = user('rfit.offer.boss@example.com', ['base.group_user'])
        cls.outsider = user('rfit.offer.out@example.com', ['base.group_user'])
        Emp = env['hr.employee'].sudo()
        cls.manager = Emp.create({'name': 'RFIT Hiring Manager', 'company_id': cls.co.id,
                                  'user_id': cls.boss_user.id,
                                  'work_email': 'rfit.offer.boss@example.com'})
        cls.dept = env['hr.department'].sudo().create({'name': 'RFIT Offer Team',
                                                       'company_id': cls.co.id})
        role = env['biz.approval.role'].sudo().search([('key', '=', 'hr_lead')], limit=1)
        Resp = env['biz.approval.responsibility'].sudo().with_context(active_test=False)
        held = Resp.search([('company_id', '=', cls.co.id), ('role_id', '=', role.id),
                            ('scope_key', '=', '')])
        if held:
            held.write({'user_id': cls.hr.id, 'backup_user_id': False, 'active': True})
        else:
            Resp.create({'company_id': cls.co.id, 'role_id': role.id, 'scope_key': '',
                         'scope_label': cls.co.name, 'user_id': cls.hr.id,
                         'date_from': fields.Date.today() - timedelta(days=1)})
        env['pb.hiring.offer']._approval_seed_default(cls.co)

    def setUp(self):
        super().setUp()
        ICP = self.env['ir.config_parameter'].sudo()
        ICP.set_param('pb_hiring.signoff_advisory', '1')
        ICP.set_param('pb_hiring.offer_mail', '1')
        ICP.set_param('pb_hiring.docreq_trigger', 'on_accept')
        ICP.set_param('pb_hiring.interview_lock', '1')
        self.env['hr.recruitment.stage']._ensure_journey_stages()
        self.job = self.env['hr.job'].sudo().create({
            'name': 'RFIT Offer Role', 'company_id': self.co.id,
            'department_id': self.dept.id})
        self.req = self.env['pb.hiring.requisition'].sudo().create({
            'title': 'RFIT Offer Role', 'department_id': self.dept.id,
            'company_id': self.co.id, 'requested_by_id': self.manager.id,
            'recruiter_id': self.recruiter.id, 'headcount': 1,
            'budget_cost': 100.0, 'requirements': 'Able to do the job.',
            'job_id': self.job.id, 'state': 'open', 'request_state': 'writing',
            'opened_on': fields.Date.today() - timedelta(days=10)})
        self.applicant = self.env['hr.applicant'].sudo().create({
            'partner_name': 'RFIT Offer Candidate',
            'email_from': 'rfit.offer.candidate@example.com',
            'job_id': self.job.id, 'company_id': self.co.id,
            'pb_requisition_id': self.req.id})
        self.req.sudo().write({'selected_applicant_id': self.applicant.id})

    def _offer(self):
        bgv = self.env['pb.hiring.bgv'].open_for(self.req.id)
        bgv.item_ids.sudo().write({'result': 'ok'})
        bgv.invalidate_recordset(['state', 'pending_count', 'flag_count'])
        offer = self.env['pb.hiring.offer'].with_company(self.co).draft_for(self.req.id)
        for name, amount in (('Basic pay', 25000000.0), ('Allowance', 2000000.0)):
            offer.action_add_line({'name': name, 'kind': 'earning',
                                   'amount': amount, 'period': 'monthly'})
        offer.invalidate_recordset(['monthly_total', 'annual_total'])
        return offer

    def _facade(self, user=None):
        return self.env['pb.hiring'].with_user(user or self.recruiter).with_company(self.co)

    def _send(self, offer, user=None, force=True):
        return self._facade(user).act('send_offer', {'offer_id': offer.id, 'force': force})

    def _decide_all(self, offer, action='approve', note='RFIT says so'):
        """Every open step, decided by whoever holds its seat."""
        Engine = self.env['biz.approval.engine']
        for _turn in range(6):
            request = offer.sudo().approval_request_id
            if not request or request.state not in ('pending', 'blocked'):
                return request
            step = request.step_ids.filtered(lambda s: s.status == 'active').sorted('sequence')[:1]
            seat = step.seat_ids.filtered(lambda s: s.status == 'open')[:1]
            self.assertTrue(seat, 'a step with nobody to decide it')
            Engine.with_user(seat.acting_user_id).with_company(self.co).decide(
                request.id, step.key, action, note)
            offer.invalidate_recordset()
            if action != 'approve':
                return request
        return offer.sudo().approval_request_id

    def _todos(self, offer, user):
        return self.env['mail.activity'].sudo().search([
            ('res_model', '=', 'pb.hiring.offer'), ('res_id', '=', offer.id),
            ('user_id', '=', user.id)])

    def tearDown(self):
        try:
            self.env['mail.mail'].sudo().search(
                [('state', '=', 'outgoing')]).write({'state': 'cancel'})
        except Exception:               # noqa: BLE001
            pass
        super().tearDown()


@tagged('post_install', '-at_install', 'rfit_f1')
class TestRfitSignoffs(RfitOfferCase):

    def test_11_advisory_off_keeps_the_old_rules(self):
        self.env['ir.config_parameter'].sudo().set_param('pb_hiring.signoff_advisory', '0')
        offer = self._offer()
        with self.assertRaises(UserError):
            offer.action_send_to_candidate()          # request not agreed
        self.req.sudo().write({'request_state': 'agreed'})
        with self.assertRaises(UserError):
            offer.action_send_to_candidate()          # offer not agreed
        self.assertEqual(offer.state, 'draft')
        self.assertTrue(self.req._offer_block_reason() == '')

    def test_12_advisory_send_from_draft_asks_and_sends(self):
        self.assertTrue(self.env['pb.hiring.offer']._fields.get('signoff_state'))
        offer = self._offer()
        self.assertEqual(self.req.request_state, 'writing')
        self._send(offer)
        self.assertEqual(offer.state, 'sent')
        self.assertEqual(offer.signoff_state, 'waiting')
        request = offer.sudo().approval_request_id
        self.assertTrue(request, 'the sign-off was asked')
        self.assertIn(request.state, ('pending', 'blocked'))
        seats = request.step_ids.filtered(lambda s: s.status == 'active').seat_ids
        self.assertIn(self.boss_user, seats.mapped('acting_user_id'))
        chip = offer._pb_signoff_chip()
        self.assertEqual(chip['tone'], 'waiting')
        self.assertIn(self.boss_user.name, chip['label'])

    def test_13_agreed_after_sending_stays_sent(self):
        offer = self._offer()
        self._send(offer)
        letter = offer.attachment_id
        request = self._decide_all(offer)
        self.assertEqual(request.state, 'applied')
        self.assertEqual(offer.state, 'sent')
        self.assertEqual(offer.signoff_state, 'agreed')
        self.assertEqual(offer.signoff_by_id, self.hr)
        self.assertEqual(offer.attachment_id, letter, 'no second letter')
        self.assertFalse(self._todos(offer, self.recruiter).filtered(
            lambda a: (a.summary or '').startswith('Send the offer')))

    def test_14_objected_after_sending_stays_sent(self):
        offer = self._offer()
        self._send(offer)
        request = self._decide_all(offer, action='reject', note='Too high for the band')
        self.assertEqual(request.state, 'rejected')
        self.assertEqual(offer.state, 'sent')
        self.assertEqual(offer.signoff_state, 'objected')
        self.assertIn('Too high', offer.signoff_note)
        todo = self._todos(offer, self.recruiter).filtered(
            lambda a: 'objected' in (a.summary or ''))
        self.assertTrue(todo)
        self.assertIn('Too high', todo.note or '')

    def test_15_esign_prepare_and_send_from_submitted(self):
        import hashlib
        import json
        from unittest.mock import Mock, patch
        from ..services.connection_crypto import encrypt
        offer = self._offer()
        offer.action_submit()
        self.assertEqual(offer.state, 'submitted')
        Conn = self.env['pb.hiring.connection'].with_company(self.co)
        conn = Conn._for_company('docusign', self.co) or Conn.create({'provider': 'docusign'})
        conn.write({'enabled': True, 'check_ok': True,
                    'settings': {'environment': 'demo', 'client_id': 'client',
                                 'user_id': 'sender', 'account_id': 'account'},
                    'credentials': encrypt(self.env, json.dumps({'hmac_key': 'test-hmac'}))})
        raw = b'%PDF-1.4\nRFIT offer\n%%EOF'
        attachment = self.env['ir.attachment'].create({
            'name': 'rfit.pdf', 'raw': raw, 'res_model': offer._name,
            'res_id': offer.id, 'mimetype': 'application/pdf'})
        offer.sudo().write({'attachment_id': attachment.id})
        self.env['ir.config_parameter'].sudo().set_param(
            'web.base.url', 'https://payobook.example.invalid')
        with patch.object(type(conn), '_ds_http', side_effect=[
                Mock(json=lambda: {'envelopes': []}),
                Mock(json=lambda: {'envelopeId': 'envelope'})]):
            offer.action_prepare_esign()
        self.assertEqual(offer.pb_envelope_id, 'envelope')
        self.assertEqual(offer.pb_sign_hash, hashlib.sha256(raw).hexdigest())
        doc = {'envelopeId': 'envelope', 'status': 'created',
               'customFields': {'textCustomFields': [
                   {'name': 'payobook_reference', 'value': offer._sign_reference()},
                   {'name': 'payobook_pdf_sha256', 'value': offer.pb_sign_hash}]},
               'recipients': {'signers': [{
                   'recipientId': '1', 'email': offer.candidate_email, 'routingOrder': '1',
                   'status': 'created',
                   'tabs': {'signHereTabs': [{'documentId': '1', 'optional': 'false'}]}}]},
               'envelopeDocuments': [{'documentId': '1', 'type': 'content'}]}
        offer.pb_sign_reviewed = True
        with patch.object(type(conn), '_ds_http', return_value=Mock(json=lambda: doc)):
            offer.action_send_esign()
        self.assertEqual(offer.state, 'sent')
        self.assertEqual(offer.pb_sign_status, 'pending')
        self.assertIn(offer.sudo().approval_request_id.state, ('pending', 'blocked'),
                      'sending never withdraws the sign-off')

    def test_16_changed_after_agreement_reads_earlier_version_and_reasks(self):
        offer = self._offer()
        offer.action_submit()
        self._decide_all(offer)
        self.assertEqual((offer.state, offer.signoff_state), ('hr_ok', 'agreed'))
        line = offer.line_ids[:1]
        self._facade().act('offer_line', {'offer_id': offer.id, 'line_id': line.id,
                                          'name': line.name, 'amount': 31000000.0})
        offer.invalidate_recordset()
        chip = offer._pb_signoff_chip()
        self.assertTrue(chip['stale'])
        self.assertEqual(chip['label'], 'Sign-off: agreed on an earlier version')
        self.assertIn('asked again', offer._pb_send_question())
        first = offer.sudo().approval_request_id
        self._send(offer)
        self.assertEqual(offer.state, 'sent')
        self.assertEqual(offer.signoff_state, 'waiting')
        self.assertNotEqual(offer.sudo().approval_request_id, first)

    def test_17_who_may_send_and_the_email_rule_stay(self):
        offer = self._offer()
        with self.assertRaises(AccessError):
            self._send(offer, user=self.outsider)
        self.assertEqual(offer.state, 'draft')
        self.applicant.sudo().write({'email_from': False})
        offer.invalidate_recordset()
        with self.assertRaises(UserError):
            self._send(offer)
        self.assertNotEqual(offer.state, 'sent')


# =========================================================================
#  C — the request's one list, and who sent it in for whom (tests 18–19)
# =========================================================================
@tagged('post_install', '-at_install', 'rfit_f1')
class TestRfitRequestList(P3Case):

    def test_18_send_in_names_location_role_type_and_a_round(self):
        req = self._complete(self._role(), location=False)
        req.sudo().step_ids.unlink()
        req._ask(self.manager)
        with self.assertRaises(UserError) as err:
            req.with_user(self.boss_user).sudo()._request_send_in(by_employee=self.manager)
        text = str(err.exception)
        self.assertIn('where the role is based', text)
        self.assertIn('at least one interview round', text)
        # role type: required on the record, so it is proved on a blank one
        blank = self.env['pb.hiring.requisition'].new({'title': 'RFIT blank', 'role_type': False})
        self.assertIn('why the role is needed', blank._missing_for_send_in())
        # the page and the validator read the same list
        keys = [k for k, _ok in req._page_questions()]
        self.assertEqual(keys, [k for k, _ok, _w in req._request_checklist()])
        self.assertIn('rounds', keys)
        answers = dict(req._page_questions())
        self.assertFalse(answers['city'])
        self.assertFalse(answers['rounds'])
        # the page's autosave fills both, and then it goes
        req._page_save({'location': 'Jakarta', 'focus_1': 'Can they sell?',
                        'remarks': 'Must speak Bahasa.'})
        self.assertEqual(req.remarks, 'Must speak Bahasa.')
        self.assertFalse(req._missing_for_send_in())
        req.with_user(self.boss_user).sudo()._request_send_in(by_employee=self.manager)
        self.assertEqual(req.request_state, 'sent_in')
        # the in-app Details payload carries the same list
        self.assertIn('remarks', self.env['pb.hiring'].get_requisition(req.id))

    def test_19_a_recruiter_sending_in_for_the_manager_is_written_down(self):
        req = self._complete(self._role(requested_by_id=self.manager.id))
        req._ask(self.manager)
        self._facade(self.recruiter).act('submit', {'id': req.id})
        self.assertEqual(req.request_state, 'sent_in')
        self.assertEqual(req.sent_in_by_id, self.recruiter)
        self.assertFalse(req.manager_agreed_by_id)
        bodies = ' '.join(req.sudo().message_ids.mapped('body'))
        self.assertIn('%s sent the request in for %s' % (self.recruiter.name, self.manager.name),
                      bodies)


# =========================================================================
#  D — over budget tells the budget people and the manager above (test 20)
# =========================================================================
@tagged('post_install', '-at_install', 'rfit_f1')
class TestRfitBudget(P3Case):

    def _todos(self, req, user):
        return self.env['mail.activity'].sudo().search([
            ('res_model', '=', 'pb.hiring.requisition'), ('res_id', '=', req.id),
            ('user_id', '=', user.id), ('summary', 'like', 'Over budget')])

    def _notes(self, req, words):
        return [b for b in req.sudo().message_ids.mapped('body') if words in (b or '')]

    def test_20_over_budget_tells_the_manager_above_once_per_figure(self):
        self.co.sudo().write({'pb_budget_flag_user_ids': [(6, 0, [self.hr.id])]})
        self.manager.sudo().write({'parent_id': self.head.id})   # head's login: stranger
        req = self._complete(self._role(requested_by_id=self.manager.id), budget_cost=200.0)
        req.sudo().write({'budget_confirmed': 100.0})
        req._refresh_budget()
        self.assertEqual(req.budget_status, 'over')
        self.assertIn(self.stranger, req._budget_people())
        self.assertTrue(req._flag_budget())
        for user in (self.hr, self.stranger):
            todo = self._todos(req, user)
            self.assertEqual(len(todo), 1, user.login)
            self.assertIn('over by', todo.note)
            self.assertIn('confirmed', todo.note)
        self.assertFalse(req._flag_budget(), 'the same figure tells nobody twice')
        self.assertEqual(len(self._todos(req, self.stranger)), 1)
        self.assertFalse(self._notes(req, 'No manager is recorded above'))
        # nobody above the manager: still succeeds, one line on the role
        self.manager.sudo().write({'parent_id': False})
        req.sudo().write({'budget_confirmed': 90.0})
        req._refresh_budget()
        self.assertTrue(req._flag_budget())
        self.assertEqual(len(self._notes(req, 'No manager is recorded above')), 1)


# =========================================================================
#  E — the country's team is told at send-in (test 21)
# =========================================================================
@tagged('post_install', '-at_install', 'rfit_f1')
class TestRfitHandOff(P3Case):

    def _todos(self, req, user, words):
        return self.env['mail.activity'].sudo().search_count([
            ('res_model', '=', 'pb.hiring.requisition'), ('res_id', '=', req.id),
            ('user_id', '=', user.id), ('summary', 'like', words)])

    def test_21_recruiter_and_lead_are_told_once(self):
        self.env['pb.hiring.country.rule'].sudo().create({
            'company_id': self.co.id, 'country_id': self.country.id,
            'recruiter_id': self.recruiter.id, 'ta_lead_id': self.lead.id})
        req = self._complete(self._role())
        self.assertEqual(req.recruiter_id, self.recruiter)
        req._ask(self.manager)
        req.with_user(self.boss_user).sudo()._request_send_in(by_employee=self.manager)
        self.assertEqual(self._todos(req, self.recruiter, 'New hiring request'), 1)
        self.assertEqual(self._todos(req, self.lead, 'New hiring request'), 1)
        self.assertTrue(req.handed_on)
        self.assertFalse(req._hand_to_country_team(), 'a repeated call tells nobody')
        self.assertEqual(self._todos(req, self.recruiter, 'New hiring request'), 1)
        self.assertEqual(self._todos(req, self.lead, 'New hiring request'), 1)

        # the recruiter sends it in themselves: only the lead is told
        mine = self._complete(self._role(title='RFIT Second Role'))
        self._facade(self.recruiter).act('submit', {'id': mine.id})
        self.assertEqual(mine.request_state, 'sent_in')
        self.assertEqual(self._todos(mine, self.recruiter, 'New hiring request'), 0)
        self.assertEqual(self._todos(mine, self.lead, 'New hiring request'), 1)

        # no rule for the country, nobody on the role
        sg = self.env.ref('base.sg')
        orphan = self._complete(self._role(title='RFIT Third Role', country_id=sg.id))
        orphan.sudo().write({'recruiter_id': False})
        orphan._ask(self.manager)
        orphan.with_user(self.boss_user).sudo()._request_send_in(by_employee=self.manager)
        self.assertFalse(orphan.recruiter_id)
        self.assertEqual(self._todos(orphan, self.lead, 'Choose a recruiter for RFIT Third Role'), 1)
        self.assertTrue(self.env['pb.hiring']._row(orphan)['no_recruiter'])
        self.assertFalse(self.env['pb.hiring']._row(req)['no_recruiter'])


# =========================================================================
#  F — referrals open on the final job description (test 22)
# =========================================================================
@tagged('post_install', '-at_install', 'rfit_f1')
class TestRfitReferralsOpen(P3Case):

    def setUp(self):
        super().setUp()
        ICP = self.env['ir.config_parameter'].sudo()
        ICP.set_param('pb_hiring.referral_announce', '1')
        ICP.set_param('pb_hiring.referral_auto', '1')

    def _final(self, req):
        jd = self.env['pb.hiring.jd'].sudo().create({
            'requisition_id': req.id, 'body': '<p>The job, in full.</p>'})
        jd.action_make_final()
        return jd

    def _announced(self, req):
        return self.env['mail.mail'].sudo().search_count(
            [('subject', 'like', 'Know someone for %s' % req.title)])

    def test_22_referrals_open_once_whichever_comes_last(self):
        a = self._role(title='RFIT Ref A')
        a._open_for_candidates()
        self.assertFalse(a.referral_open, 'open but no final advert yet')
        self._final(a)
        self.assertTrue(a.referral_open)
        self.assertTrue(a.referral_announced_on)
        told = self._announced(a)
        self.assertGreater(told, 0)
        self._final(a)                          # a second final version
        self.assertEqual(self._announced(a), told, 'announced once')

        b = self._role(title='RFIT Ref B')
        self._final(b)
        self.assertFalse(b.referral_open, 'final advert, role not open yet')
        b._open_for_candidates()
        self.assertTrue(b.referral_open)
        self.assertGreater(self._announced(b), 0)

        c = self._role(title='RFIT Ref C', is_confidential=True)
        c._open_for_candidates()
        self._final(c)
        self.assertFalse(c.referral_open, 'confidential: never')
        self.assertEqual(self._announced(c), 0)
        with self.assertRaises(UserError):
            self._facade(self.recruiter).act('toggle_referrals', {'id': c.id})

        self._facade(self.recruiter)._act_set_confidential(
            {'requisition_id': a.id, 'on': True})
        self.assertFalse(a.referral_open, 'made confidential later: closed')

        d = self._role(title='RFIT Ref D')
        d._open_for_candidates()
        with self.assertRaises(UserError) as err:
            self._facade(self.recruiter).act('toggle_referrals', {'id': d.id})
        self.assertIn('job description is final', str(err.exception))
        self.assertFalse(d.referral_open)


# =========================================================================
#  G — competing referral claims (tests 23–24)
# =========================================================================
@tagged('post_install', '-at_install', 'rfit_f1')
class TestRfitReferralClaims(P3Case):

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param('pb_hiring.referral_auto', '1')
        self.req = self._role(title='RFIT Claims Role')
        self.req._open_for_candidates()
        self.env['pb.hiring.jd'].sudo().create({
            'requisition_id': self.req.id, 'body': '<p>The job.</p>'}).action_make_final()
        self.assertTrue(self.req.referral_open)
        self.Referral = self.env['pb.hiring.referral']

    def _vals(self, name, email, phone='+6281200000001'):
        return {'name': name, 'email': email, 'phone': phone, 'note': 'Good.',
                'consent': True, 'declaration': True, 'nationality': 'Indonesian',
                'location': 'Jakarta', 'relationship': 'Former colleague',
                'linkedin': 'https://example.invalid/in/rfit',
                'attachment': {'name': 'cv.pdf', 'datas': 'JVBERi0xLjQK',
                               'mimetype': 'application/pdf'}}

    def _people(self, email):
        return self.env['hr.applicant'].sudo().with_context(active_test=False).search_count(
            [('email_normalized', '=', email)])

    def test_23_first_in_keeps_the_credit_and_nobody_is_made_twice(self):
        first = self.Referral.refer(self.req.id, self.manager.id,
                                    self._vals('RFIT Friend', 'rfit.friend@example.com'))
        again = self.Referral.refer(self.req.id, self.head.id,
                                    self._vals('RFIT Friend', 'RFIT.Friend@example.com',
                                               phone='+6281200000002'))
        self.assertEqual(again.applicant_id, first.applicant_id)
        self.assertEqual(self._people('rfit.friend@example.com'), 1)
        self.assertTrue(first.credit)
        self.assertFalse(first.is_later_claim)
        self.assertTrue(again.is_later_claim)
        self.assertFalse(again.credit)
        self.assertEqual(again.state, 'later_claim')
        self.assertEqual(again.state_label, 'Already put forward — recorded')
        notes = ' '.join(first.applicant_id.message_ids.mapped('body'))
        self.assertIn('also referred', notes)
        line = self.env['pb.hiring'].get_candidate(first.applicant_id.id)['referral_line']
        self.assertIn('(credit)', line)
        self.assertIn('also', line)

        # applied through the careers page first, then referred
        walkin = self.env['hr.applicant'].sudo().create({
            'partner_name': 'RFIT Walk-in', 'email_from': 'rfit.walkin@example.com',
            'job_id': self.req.job_id.id, 'company_id': self.co.id,
            'pb_requisition_id': self.req.id})
        source = walkin.source_id
        later = self.Referral.refer(self.req.id, self.manager.id,
                                    self._vals('RFIT Walk-in', 'rfit.walkin@example.com',
                                               phone='+6281200000003'))
        self.assertEqual(later.applicant_id, walkin)
        self.assertTrue(later.is_later_claim)
        self.assertEqual(walkin.source_id, source, 'the source does not change')
        self.assertEqual(self._people('rfit.walkin@example.com'), 1)

        # the same phone, another address: still the same person
        by_phone = self.Referral.refer(self.req.id, self.manager.id,
                                       self._vals('RFIT Phone', 'rfit.phone1@example.com',
                                                  phone='+6281299999999'))
        twin = self.Referral.refer(self.req.id, self.head.id,
                                   self._vals('RFIT Phone', 'rfit.phone2@example.com',
                                              phone='+6281299999999'))
        self.assertEqual(twin.applicant_id, by_phone.applicant_id)

    def test_24_the_talent_lead_moves_the_credit_with_a_reason(self):
        first = self.Referral.refer(self.req.id, self.manager.id,
                                    self._vals('RFIT Credit', 'rfit.credit@example.com'))
        second = self.Referral.refer(self.req.id, self.head.id,
                                     self._vals('RFIT Credit', 'rfit.credit@example.com'))
        with self.assertRaises(AccessError):
            self._facade(self.recruiter).act('referral_credit',
                                             {'referral_id': second.id, 'reason': 'x'})
        with self.assertRaises(UserError):
            self._facade(self.lead).act('referral_credit', {'referral_id': second.id})
        self._facade(self.lead).act('referral_credit', {
            'referral_id': second.id, 'reason': 'Introduced them a month earlier'})
        self.assertTrue(second.credit)
        self.assertFalse(first.credit)
        notes = ' '.join(first.applicant_id.message_ids.mapped('body'))
        self.assertIn('Introduced them a month earlier', notes)


# =========================================================================
#  H — finalist flags (test 25)
# =========================================================================
@tagged('post_install', '-at_install', 'rfit_f1')
class TestRfitFinalists(RfitCase):

    def test_25_choose_flags_the_others_and_every_decision_clears(self):
        b, c = self._candidate('RFIT Finalist B'), self._candidate('RFIT Finalist C')
        for app in (self.applicant, b, c):
            self._put(app, 'discussion_2')
        facade = self.facade.with_user(self.recruiter)
        res = facade.act('finalist_decide', {'applicant_id': self.applicant.id,
                                             'decision': 'choose'})
        self.assertEqual(res['flagged'], 2)
        self.assertIn('2 other finalists are waiting for your decision', res['note'])
        self.assertTrue(b.pb_decide_flag and c.pb_decide_flag)
        self.assertFalse(self.applicant.pb_decide_flag)
        cards = {c_['id']: c_ for c_ in facade.get_finalists(self.req.id)['candidates']}
        self.assertTrue(cards[b.id]['decide'])
        # undo of the choice clears every flag
        facade.act('finalist_undo', {'applicant_id': self.applicant.id, 'decision': 'choose',
                                     'from_key': res['moved'][0]['from_key'],
                                     'prev_selected_id': res['prev_selected_id']})
        self.assertFalse(b.pb_decide_flag or c.pb_decide_flag)
        # choose again; a decision on one clears it for that one only
        facade.act('finalist_decide', {'applicant_id': self.applicant.id, 'decision': 'choose'})
        self.assertTrue(b.pb_decide_flag and c.pb_decide_flag)
        facade.act('finalist_decide', {'applicant_id': b.id, 'decision': 'warm'})
        self.assertFalse(b.pb_decide_flag)
        self.assertTrue(c.pb_decide_flag)
        # any stage move clears it too
        self._put(c, 'reference')
        self.assertFalse(c.pb_decide_flag)


# =========================================================================
#  I — the talent lead hears after the reminder and the delay (test 26)
# =========================================================================
@tagged('post_install', '-at_install', 'rfit_f1')
class TestRfitChaseOrder(RfitCase):

    def test_26_lead_told_only_after_the_reminder_and_the_delay(self):
        ICP = self.env['ir.config_parameter'].sudo()
        ICP.set_param('pb_hiring.lead_late_days', '1')
        ICP.set_param('pb_hiring.auto_chase', '1')
        self._put(self.applicant, 'discussion_1')
        iv = self._schedule()
        rows = iv.feedback_ids
        self.assertTrue(rows)
        Auto = self.env['pb.hiring.automation']
        rows.sudo().write({'due_at': fields.Datetime.now() - timedelta(days=3),
                           'urgent_sent_at': False})
        Auto._tell_lead_late_feedback()
        self.assertFalse(any(rows.mapped('lead_told_at')), 'no reminder has gone yet')
        rows.sudo().write({'urgent_sent_at': fields.Datetime.now() - timedelta(hours=2)})
        Auto._tell_lead_late_feedback()
        self.assertFalse(any(rows.mapped('lead_told_at')), 'the delay counts from the reminder')
        rows.sudo().write({'urgent_sent_at': fields.Datetime.now() - timedelta(days=1, hours=1)})
        Auto._tell_lead_late_feedback()
        self.assertTrue(all(rows.mapped('lead_told_at')))


# =========================================================================
#  J — the private-note sharing switch (test 27)
# =========================================================================
@tagged('post_install', '-at_install', 'rfit_f1')
class TestRfitNoteSharing(P3Case):

    def test_27_sharing_off_hides_old_shares_and_refuses_new_ones(self):
        ICP = self.env['ir.config_parameter'].sudo()
        ICP.set_param('pb_hiring.note_sharing', '1')
        req = self._role(requested_by_id=self.manager.id, recruiter_id=self.recruiter.id)
        req._open_for_candidates()
        app = self.env['hr.applicant'].sudo().create({
            'partner_name': 'RFIT Note Candidate', 'email_from': 'rfit.note@example.com',
            'job_id': req.job_id.id, 'company_id': self.co.id, 'pb_requisition_id': req.id})
        res = self._facade(self.recruiter).act('note_add', {
            'applicant_id': app.id, 'body': 'Would move for 30m.',
            'share_user_ids': [self.boss_user.id]})
        note = self.env['pb.hiring.note'].sudo().browse(res['id'])
        self.assertIn(self.boss_user, note.shared_user_ids)
        seen = self._facade(self.boss_user).get_notes(app.id)['rows']
        self.assertEqual([r['id'] for r in seen], [note.id], 'shared while sharing is on')

        ICP.set_param('pb_hiring.note_sharing', '0')
        self.assertFalse(self._facade(self.boss_user).get_notes(app.id)['rows'],
                         'the shared reader no longer sees it')
        mine = self._facade(self.recruiter).get_notes(app.id)
        self.assertEqual([r['id'] for r in mine['rows']], [note.id])
        self.assertFalse(mine['targets'])
        self.assertFalse(mine['rows'][0]['can_share'])
        self.assertEqual(mine['rows'][0]['shared'], [])
        self.assertTrue(self._facade(self.lead).get_notes(app.id)['rows'])
        with self.assertRaises(UserError):
            self._facade(self.recruiter).act('note_share', {
                'note_id': note.id, 'user_ids': [self.boss_user.id]})
        self.assertIn(self.boss_user, note.shared_user_ids, 'old shares are kept, not deleted')
        res2 = self._facade(self.recruiter).act('note_add', {
            'applicant_id': app.id, 'body': 'Second.', 'share_user_ids': [self.boss_user.id]})
        self.assertFalse(self.env['pb.hiring.note'].sudo().browse(res2['id']).shared_user_ids)


# =========================================================================
#  K — the opening date on any path to open; the migration (test 28)
# =========================================================================
@tagged('post_install', '-at_install', 'rfit_f1')
class TestRfitOpeningDate(P3Case):

    def _migration(self):
        import importlib.util
        from odoo.modules.module import get_module_path
        path = get_module_path('pb_hiring') + '/migrations/19.0.2.24.0/post-10_rfit_f1.py'
        spec = importlib.util.spec_from_file_location('pb_hiring_rfit_f1_mig', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_28_any_path_to_open_stamps_and_the_backfill_is_idempotent(self):
        today = fields.Date.context_today(self.env.user)
        # the plain status write (no _on_opened)
        a = self._role(title='RFIT Open A')
        self.assertFalse(a.opened_on)
        a._chain_state_write('open')
        self.assertEqual(a.opened_on, today)
        # made already open
        b = self._role(title='RFIT Open B', state='open')
        self.assertEqual(b.opened_on, today)
        # an earlier date is never overwritten
        c = self._role(title='RFIT Open C')
        c.sudo().write({'opened_on': today - timedelta(days=9)})
        c._chain_state_write('open')
        self.assertEqual(c.opened_on, today - timedelta(days=9))

        # the migration: an open role with no date gets its creation date
        self.env.cr.execute(
            "UPDATE pb_hiring_requisition SET opened_on = NULL WHERE id = %s", [a.id])
        a.invalidate_recordset(['opened_on'])
        mig = self._migration()
        self.assertGreaterEqual(mig.backfill_opened_on(self.env.cr), 1)
        a.invalidate_recordset(['opened_on'])
        self.assertEqual(a.opened_on, a.create_date.date())
        self.assertEqual(mig.backfill_opened_on(self.env.cr), 0, 'idempotent')
        mig.init_signoff_state(self.env.cr)
        self.assertEqual(mig.init_signoff_state(self.env.cr), 0, 'idempotent')
        # the whole migrate() runs twice without harm on a database that is not rize
        mig.migrate(self.env.cr, '19.0.2.23.9')
        mig.migrate(self.env.cr, '19.0.2.23.9')
