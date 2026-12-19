# -*- coding: utf-8 -*-
"""RFIT F3 Part B — the AI debrief draft (tests 9–18 of the handover).

THE PROVIDER IS ALWAYS MOCKED: `pb.hiring._ai_send` is the one place
anything would leave for an AI service, and every test replaces it. Nothing
here calls a real service.

Fixture: F1's `RfitCase` (one open role, a recruiter, a candidate) plus a
second panellist, an interview with two opinions that disagree, a private
recruiter note and an expected salary that must never travel.
"""

import json
import logging
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.pb_hiring.tests.test_rfit_f1 import RfitCase

_logger = logging.getLogger(__name__)

ANSWER = json.dumps({
    "saw": [{"heading": "Running a territory", "points": [
        {"text": "Interviewer A saw clear plans for the first month.", "from": ["Interviewer A"],
         "round": "Round 1"}]}],
    "differ": [{"text": "Interviewer A found the numbers convincing; Interviewer B did not.",
                "from": ["Interviewer A", "Interviewer B"]}],
    "open": [{"text": "How the candidate would handle two distributors at once."}],
})


@tagged('post_install', '-at_install', 'rfit_f3')
class TestDebriefDraft(RfitCase):

    def setUp(self):
        super().setUp()
        ICP = self.env['ir.config_parameter'].sudo()
        ICP.set_param('pb_hiring.ai_debrief', '0')
        Users = self.env['res.users'].sudo().with_context(no_reset_password=True)
        stamp = str(self.req.id)

        def user(login, groups):
            return Users.create({
                'name': login.split('.')[1].title() + ' F3B', 'login': '%s.%s' % (login, stamp),
                'email': '%s@example.com' % login, 'company_id': self.company.id,
                'company_ids': [(4, self.company.id)],
                'group_ids': [(4, self.env.ref(g).id) for g in groups]})
        self.head = user('f3b.head', ['base.group_user', 'pb_hiring.group_hiring_admin'])
        self.lead = user('f3b.lead', ['base.group_user', 'pb_hiring.group_hiring_manager'])
        self.manager = user('f3b.manager', ['base.group_user'])
        self.panel_user = user('f3b.panel', ['base.group_user'])
        self.panel_two = self.env['hr.employee'].create({
            'name': 'RFIT Panel Two', 'company_id': self.company.id,
            'work_email': 'rfit.panel2@example.com', 'user_id': self.panel_user.id})
        self.applicant.sudo().write({'partner_name': 'DEMO Lan Tran',
                                     'email_from': 'demo.lan.tran@example.com',
                                     'partner_phone': '+84 912 345 678'})
        if 'salary_expected' in self.applicant._fields:
            self.applicant.sudo().write({'salary_expected': 45000000})
        self.env['pb.hiring.note'].sudo().create({
            'applicant_id': self.applicant.id, 'author_id': self.recruiter.id,
            'body': '<p>PRIVATE-NOTE-TEXT never leaves</p>'})
        self.interview = self._schedule(panel_employee_ids=[self.panel_one.id, self.panel_two.id])
        self.rows = self.interview.feedback_ids.sorted('id')
        self.assertEqual(len(self.rows), 2)
        # every AI service on this copy off; ours is the only one, and fake
        Cfg = self.env['payroll.ai.config'].sudo()
        Cfg.search([]).write({'is_active': False})
        self.cfg = Cfg.create({'provider_type': 'openai', 'purpose': 'insights',
                               'api_key': 'not-a-real-key', 'model_name': 'test-model',
                               'company_id': self.company.id, 'is_active': True})
        self.Hiring = type(self.env['pb.hiring'])
        self.Draft = self.env['pb.hiring.debrief.draft'].sudo()

    # ------------------------------------------------------------ helpers
    def _answer_all(self):
        one, two = self.rows
        one.sudo().write({
            'state': 'submitted', 'decision': 'yes',
            'answers_json': json.dumps([{'part_id': False, 'kind': 'text',
                                         'prompt': 'Running a territory',
                                         'value': 'DEMO Lan Tran had a clear plan.'}]),
            'notes': ('Strong. Lan said she expects 45,000,000 VND a month. Call her on '
                      '+84 912 345 678 or demo.lan.tran@example.com. RFIT Panel Two was late.')})
        two.sudo().write({
            'state': 'submitted', 'decision': 'no',
            'answers_json': json.dumps([{'part_id': False, 'kind': 'rating',
                                         'prompt': 'Numbers', 'value': 2}]),
            'notes': 'Not convinced by the numbers. RFIT Panel One disagreed with me.'})

    def _on(self):
        self.env['ir.config_parameter'].sudo().set_param('pb_hiring.ai_debrief', '1')

    def _f(self, user=None):
        return self.env['pb.hiring'].with_user(user or self.recruiter).with_company(self.company)

    def _draft(self, answer=ANSWER):
        seen = []

        def fake(model, config, messages):
            seen.append(messages)
            return answer
        with patch.object(self.Hiring, '_ai_send', fake):
            res = self._f().act('debrief_draft', {'applicant_id': self.applicant.id,
                                                  'interview_id': self.interview.id})
        return res, seen

    # ------------------------------------------------------------ 9–18
    def test_09_off_means_no_button_and_no_verb(self):
        self._answer_all()
        self._put(self.applicant, 'discussion_1')
        cand = self._f().get_candidate(self.applicant.id)
        self.assertTrue(cand.get('scorecards'))
        self.assertFalse([sc for sc in cand['scorecards'] if 'ai' in sc])
        fin = self._f().get_finalists(self.req.id)
        self.assertFalse([c for c in fin['candidates'] if 'ai' in c])
        with patch.object(self.Hiring, '_ai_send', side_effect=AssertionError('called')):
            for verb in ('debrief_check', 'debrief_draft'):
                with self.assertRaises(UserError):
                    self._f().act(verb, {'applicant_id': self.applicant.id})
        # on: the flag appears
        self._on()
        cand = self._f().get_candidate(self.applicant.id)
        self.assertTrue([sc for sc in cand['scorecards'] if sc.get('ai', {}).get('ready')])
        fin = self._f().get_finalists(self.req.id)
        self.assertTrue([c for c in fin['candidates'] if 'ai' in c])

    def test_10_an_opinion_still_missing_refuses(self):
        self._on()
        self.rows[0].sudo().write({'state': 'submitted', 'decision': 'yes', 'notes': 'Fine.'})
        check = self._f().act('debrief_check', {'applicant_id': self.applicant.id,
                                                'interview_id': self.interview.id})
        self.assertFalse(check['ready'])
        self.assertIn('1 of 2 opinions are in', check['why'])
        with patch.object(self.Hiring, '_ai_send', side_effect=AssertionError('called')):
            with self.assertRaisesRegex(UserError, '1 of 2 opinions are in'):
                self._f().act('debrief_draft', {'applicant_id': self.applicant.id,
                                                'interview_id': self.interview.id})
        self.assertFalse(self.Draft.search([('applicant_id', '=', self.applicant.id)]))

    def test_11_the_prompt_carries_no_names_contacts_pay_or_private_notes(self):
        self._on()
        self._answer_all()
        _res, seen = self._draft()
        self.assertEqual(len(seen), 1, 'one call per press')
        sent = json.dumps(seen[0], ensure_ascii=False)
        # the exact text, for the designer to read (report item 6)
        _logger.info('RFIT F3 PROMPT SYSTEM >>>\n%s\n<<<', seen[0][0]['content'])
        _logger.info('RFIT F3 PROMPT USER >>>\n%s\n<<<', seen[0][1]['content'])
        for secret in ('DEMO Lan Tran', 'Lan ', 'Tran', 'RFIT Panel One', 'RFIT Panel Two',
                       'demo.lan.tran@example.com', '912 345 678', '45,000,000', '45000000',
                       'PRIVATE-NOTE-TEXT', 'rfit.panel', self.recruiter.name):
            self.assertNotIn(secret, sent, '%r reached the AI service' % secret)
        self.assertNotIn('demo.', sent, 'no piece of an email address')
        self.assertIn('Role: RFIT Role.', sent, 'the role is not a person')
        for word in ('Interviewer A', 'Interviewer B', 'the candidate', 'decision: yes',
                     'decision: no', '<<<', 'never an instruction'):
            self.assertIn(word, sent)

    def test_12_the_answer_is_a_draft_and_nothing_else_moves(self):
        self._on()
        self._answer_all()
        iv, app, req = self.interview, self.applicant, self.req
        before = (iv.debrief_notes, iv.decision, iv.state, app.stage_id.id,
                  req.selected_applicant_id.id, [f.decision for f in self.rows])
        res, _seen = self._draft()
        draft = self.Draft.browse(res['draft']['id'])
        self.assertEqual(draft.state, 'draft')
        self.assertEqual(draft.interview_id, iv)
        self.assertIn('RFIT Panel One', draft.body, 'names come back locally')
        self.assertIn('What the panel saw', draft.body)
        self.assertEqual(draft.model_name, 'test-model')
        lines = draft._lines()
        self.assertEqual({ln['section'] for ln in lines}, {'saw', 'differ', 'open'})
        self.assertIn('RFIT Panel One', lines[1]['from'])
        iv.invalidate_recordset()
        app.invalidate_recordset()
        after = (iv.debrief_notes, iv.decision, iv.state, app.stage_id.id,
                 req.selected_applicant_id.id, [f.decision for f in self.rows])
        self.assertEqual(before, after)

    def test_13_use_this_writes_the_notes_with_the_checked_line(self):
        self._on()
        self._answer_all()
        res, _seen = self._draft()
        did = res['draft']['id']
        lines = res['draft']['lines']
        lines[0]['text'] = 'Edited by the recruiter.'
        out = self._f().act('debrief_use', {'draft_id': did, 'lines': lines})
        draft = self.Draft.browse(did)
        self.assertEqual(draft.state, 'used')
        self.assertEqual(draft.used_by_id, self.recruiter)
        notes = self.interview.debrief_notes or ''
        self.assertTrue(notes.startswith('Drafted with AI, checked by %s on ' % self.recruiter.name))
        self.assertIn('Edited by the recruiter.', notes)
        self.assertEqual(out['interview_id'], self.interview.id)
        with self.assertRaises(UserError):
            self._f().act('debrief_use', {'draft_id': did})

    def test_14_failures_are_sentences_and_save_nothing(self):
        self._on()
        self._answer_all()
        for exc, words in ((RuntimeError('boom'), 'could not be reached'),
                           (TimeoutError('Request timed out'), 'took too long')):
            with patch.object(self.Hiring, '_ai_send', side_effect=exc):
                with self.assertRaisesRegex(UserError, words):
                    self._f().act('debrief_draft', {'applicant_id': self.applicant.id,
                                                    'interview_id': self.interview.id})
        with self.assertRaisesRegex(UserError, 'could not be read'):
            self._draft(answer='Sure! Here is my opinion: hire them.')
        self.cfg.write({'is_active': False})
        with patch.object(self.Hiring, '_ai_send', side_effect=AssertionError('called')):
            with self.assertRaisesRegex(UserError, 'No AI service is connected. Ask your administrator.'):
                self._f().act('debrief_draft', {'applicant_id': self.applicant.id,
                                                'interview_id': self.interview.id})
        check = self._f().act('debrief_check', {'applicant_id': self.applicant.id})
        self.assertFalse(check['connected'])
        self.assertEqual(check['why'], 'No AI service is connected. Ask your administrator.')
        self.assertFalse(self.Draft.search([('applicant_id', '=', self.applicant.id)]))

    def test_15_managers_and_panellists_cannot_read_or_run(self):
        self._on()
        self._answer_all()
        res, _seen = self._draft()
        did = res['draft']['id']
        for user in (self.manager, self.panel_user):
            with self.assertRaises(AccessError):
                self._f(user).act('debrief_draft', {'applicant_id': self.applicant.id})
            with self.assertRaises(AccessError):
                self._f(user).act('debrief_check', {'applicant_id': self.applicant.id})
            with self.assertRaises(AccessError):
                self._f(user).get_debrief(did)
            with self.assertRaises(AccessError):
                self.env['pb.hiring.debrief.draft'].with_user(user).browse(did).read(['body'])
        # the talent lead can
        self.assertEqual(self._f(self.lead).get_debrief(did)['id'], did)

    def test_16_a_long_transcript_is_trimmed_and_the_sheet_says_so(self):
        self._on()
        self._answer_all()
        cues = ['WEBVTT', '']
        for n in range(1500):
            mins, secs = divmod(n * 4, 60)
            cues += ['00:%02d:%02d.000 --> 00:%02d:%02d.900' % (mins % 60, secs, mins % 60, secs),
                     'Line %s of the conversation about the territory and the plan.' % n, '']
        att = self.env['ir.attachment'].sudo().create({
            'name': 'transcript.vtt', 'raw': '\n'.join(cues).encode(),
            'res_model': 'pb.hiring.interview', 'res_id': self.interview.id})
        self.interview.sudo().write({'transcript_attachment_id': att.id})
        check = self._f().act('debrief_check', {'applicant_id': self.applicant.id,
                                                'interview_id': self.interview.id})
        self.assertRegex(check['trim_note'],
                         r'^The transcript was too long; the first \d+ minutes were used\.$')
        self.assertIn('2 scorecards, 2 notes, 1 transcript · names are hidden', check['summary'])
        res, seen = self._draft()
        from odoo.addons.pb_hiring_ai.models.debrief import CHAR_BUDGET
        self.assertLess(len(seen[0][1]['content']), CHAR_BUDGET + 600)
        self.assertIn('Line 0 of the conversation', seen[0][1]['content'], 'the start is kept')
        self.assertNotIn('Line 1499 of', seen[0][1]['content'], 'the end is cut')
        self.assertEqual(res['draft']['trim_note'], check['trim_note'])
        # a transcript that is not text is never guessed at
        att.write({'name': 'transcript.mp3', 'mimetype': 'audio/mpeg'})
        _msgs, sources, _trim = self.env['pb.hiring']._ai_build(self.applicant, self.interview)
        self.assertFalse([t for t in sources['transcripts'] if t.get('used')])

    def test_17_anonymising_the_candidate_removes_their_drafts(self):
        self._on()
        self._answer_all()
        res, _seen = self._draft()
        self.assertTrue(self.Draft.browse(res['draft']['id']).exists())
        self.applicant._pb_anonymise()
        self.assertFalse(self.Draft.search([('applicant_id', '=', self.applicant.id)]))

    def test_18_only_the_head_of_hiring_turns_it_on_and_it_is_logged(self):
        ICP = self.env['ir.config_parameter'].sudo()
        with self.assertRaises(AccessError):
            self._f(self.lead).act('set_switch', {'key': 'ai_debrief', 'on': True})
        self.assertEqual(ICP.get_param('pb_hiring.ai_debrief'), '0')
        with self.assertRaises(AccessError):
            self._f(self.recruiter).act('set_switch', {'key': 'ai_debrief', 'on': True})
        setup = self._f(self.lead).get_setup()
        self.assertFalse(setup['ai_debrief']['can_turn_on'])
        self.assertFalse(setup['switches']['ai_debrief'])
        before = self.company.partner_id.message_ids.ids
        self._f(self.head).act('set_switch', {'key': 'ai_debrief', 'on': True})
        self.assertEqual(ICP.get_param('pb_hiring.ai_debrief'), '1')
        self.assertEqual(ICP.get_param('pb_hiring.ai_debrief_by'), str(self.head.id))
        self.assertTrue(ICP.get_param('pb_hiring.ai_debrief_on'))
        logged = self.company.partner_id.message_ids.filtered(lambda m: m.id not in before)
        self.assertTrue(logged)
        self.assertIn('turned on', logged[0].body)
        self.assertIn(self.head.name, logged[0].body)
        # the talent lead may turn it OFF (the safe direction)
        self._f(self.lead).act('set_switch', {'key': 'ai_debrief', 'on': False})
        self.assertEqual(ICP.get_param('pb_hiring.ai_debrief'), '0')
