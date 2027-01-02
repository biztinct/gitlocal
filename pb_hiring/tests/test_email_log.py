"""RIZECALL P3. Read the advert and check outgoing mail without exposing private links."""
import json
import logging
from datetime import timedelta
from textwrap import dedent
from unittest.mock import MagicMock, patch

import polib
from lxml import etree

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..models.reading import job_description, mail_text
from .test_privacy_p4 import PrivacyCase
from .test_requests_p3 import P3Case
from .test_role_studio_static import ROOT, VENDOR, _js_strings, _py_strings, _xml_texts


@tagged('post_install', '-at_install', 'rizecall_p3')
class TestDescription(P3Case):

    def test_reader_uses_the_role_gate_and_only_one_body(self):
        role = self._role(title='DEMO Editor', recruiter_id=self.recruiter.id,
                          requested_by_id=self.manager.id, requirements='Clear writing.')

        def read(person):
            return self._facade(person).get_requisition(role.id)

        self.assertFalse(read(self.boss_user)['job_description'])
        versions = self.env['pb.hiring.jd'].sudo()
        versions.create({'requisition_id': role.id, 'body': '<p>DEMO First draft</p>'})
        draft = versions.create({
            'requisition_id': role.id, 'title': 'DEMO Copy editor',
            'body': '<h2>DEMO Skills</h2><ul><li style="color:red">Clear <b>writing.</b></li></ul>'
                    '<img src="https://demo.invalid/track"/><a href="https://demo.invalid">More</a>'})
        for person in (self.boss_user, self.stranger, self.recruiter):
            # In P3Case the department head (stranger) can read public roles
            # but holds no read rule on the requester's JD.
            page = read(person)
            jd = page['job_description']
            self.assertEqual((jd['version'], jd['title'], jd['current']), (draft.version, draft.title, False))
            self.assertIn('<li>', jd['body'])
            self.assertNotRegex(jd['body'], 'src|style|track|First draft')
            self.assertIn('href="https://demo.invalid"', jd['body'])
            self.assertFalse(jd['requirements'])
            self.assertTrue(all('body' not in row for row in page['jds']))
        self.assertFalse(jd['final'])
        draft.action_make_final()
        role.write({'jd_current_id': False})
        final = read(self.boss_user)['job_description']
        self.assertTrue(final['final'])
        self.assertFalse(final['current'])
        role.write({'jd_current_id': draft.id})
        versions.create({'requisition_id': role.id, 'body': '<p>DEMO Future words</p>'})
        role.write({'requirements': 'DEMO Proofreading', 'is_confidential': True})
        page = read(self.boss_user)
        self.assertTrue(page['job_description']['current'])
        self.assertTrue(page['job_description']['since'])
        self.assertEqual(page['job_description']['requirements'], 'DEMO Proofreading')
        self.assertNotIn('Future words', json.dumps(page, default=str))
        for person in (self.stranger, self.hr):
            with self.assertRaises(AccessError):
                read(person)
        role.write({'reporting_manager_id': self.head.id})
        self.assertIn('DEMO Skills', read(self.stranger)['job_description']['body'])
        other = self.env['pb.hiring.requisition'].sudo().create({
            'title': 'DEMO Other company', 'company_id': self.env.company.id,
            'department_id': self.env['hr.department'].create({'name': 'DEMO Other team'}).id})
        versions.create({'requisition_id': other.id, 'body': '<p>DEMO Elsewhere</p>'})
        with self.assertRaises(AccessError):
            self._facade(self.recruiter).get_requisition(other.id)


@tagged('post_install', '-at_install', 'rizecall_p3')
class TestCandidateEmails(PrivacyCase):

    def setUp(self):
        super().setUp()
        self.reader = self.facade.with_user(self.recruiter).with_context(lang='en_US')
        self.mail = self.env['mail.mail'].sudo()
        self.address = 'demo.person@example.org'
        self.app.email_from = self.address
        # The records stay in this transaction. Allow only this fixture to
        # demonstrate retry regardless of the clone's demo-domain policy.
        params = self.env['ir.config_parameter'].sudo()
        params.set_param('biz_mail_debrand.blocked_domains', 'blocked.example')
        params.set_param('pb_hiring.offer_mail', '1')

    def _values(self, target=None, **values):
        target = target or self.app
        return dict({'model': target._name, 'res_id': target.id, 'email_to': self.address,
                     'subject': 'DEMO Hello', 'body_html': '<p>DEMO Words</p>',
                     'auto_delete': False, 'state': 'exception'}, **values)

    def _send_row(self, target=None, **values):
        return self.mail.create(self._values(target, **values))

    def _page(self, cursor=None):
        return self.reader.get_candidate_emails(self.app.id, cursor)

    def _rows(self):
        return {row['id']: row for row in self._page()['rows']}

    def _retry(self, mail):
        return self.reader.retry_candidate_email(self.app.id, mail.id)

    def test_addresses_and_documents_are_both_required(self):
        self.assertFalse(self._rows())
        interview = self._schedule(location='DEMO Room')
        offer = self.offer()
        doc = self.env['pb.hiring.docreq'].open_for(offer)
        targets = [self.app, interview, offer, doc]
        expected = [self._send_row(r, email_to='DEMO Person <DEMO.Person@Example.ORG>') for r in targets]
        staff = [self._send_row(r, email_to=self.recruiter.email) for r in targets]
        mixed = self._send_row(email_to=self.recruiter.email, email_cc=self.address)
        person = self.env['res.partner'].create({'name': 'DEMO Person', 'email': self.address})
        partner = self._send_row(email_to=False, recipient_ids=[(4, person.id)])
        other = self.env['hr.applicant'].sudo().create({
            'partner_name': 'DEMO Same address', 'email_from': self.address,
            'company_id': self.company.id, 'job_id': self.req.job_id.id,
            'pb_requisition_id': self.req.id})
        elsewhere = self.env['res.company'].create({'name': 'DEMO Elsewhere'})
        foreign = self.env['hr.applicant'].sudo().with_company(elsewhere).create({
            'partner_name': 'DEMO Another person', 'email_from': self.address,
            'company_id': elsewhere.id})
        hidden = staff + [self._send_row(other), self._send_row(foreign),
                          self._send_row(record_company_id=elsewhere.id)]
        rows = self._rows()
        for mail in expected + [mixed, partner]:
            self.assertEqual(rows[mail.id]['to'], self.address)
        self.assertFalse(rows[mixed.id]['retry'])
        self.assertNotIn(self.recruiter.email, json.dumps(rows))
        for mail in hidden:
            self.assertNotIn(mail.id, rows)
            with self.assertRaises(AccessError):
                self._retry(mail)
        with self.assertRaises(AccessError):
            self.reader.get_candidate_emails(foreign.id)

    def test_blocked_address_without_diagnostic(self):
        if not hasattr(self.mail, '_biz_all_recipients_blocked'):
            self.skipTest('The demo domain filter is not installed.')
        address = 'demo@sub.blocked.example'
        self.app.email_from = address
        for state in ('exception', 'cancel'):
            mail = self._send_row(state=state, email_to=address, failure_reason=False)
            row = self._rows()[mail.id]
            self.assertEqual(row['reason'], 'Address blocked')
            self.assertFalse(row['retry'] or row['correct'])

    def test_status_and_safe_reasons(self):
        expected = {}
        for failure, detail, label in (
                ('mail_email_invalid', '', 'Wrong address'), ('mail_bl', '', 'Address blocked'),
                ('mail_smtp', '', 'The mail server did not answer'),
                ('unknown', '550 mailbox rejected', 'Mailbox refused it'),
                ('unknown', '', 'Ask your administrator')):
            mail = self._send_row(failure_type=failure, failure_reason='DEMO RAW SMTP ' + detail)
            expected[mail.id] = ('Did not go', label)
        expected[self._send_row(state='sent').id] = ('Sent', '')
        expected[self._send_row(state='cancel').id] = ('Stopped', '')
        stop = self._send_row(state='cancel', failure_reason='Not sent: test or demo address.')
        expected[stop.id] = ('Stopped', 'Address blocked')
        wait = self._send_row(state='outgoing')
        self._age(wait, hours=2)
        expected[wait.id] = ('Waiting to go', 'Waiting: email may be switched off. Ask your administrator.')
        rows = self._rows()
        for key, pair in expected.items():
            self.assertEqual((rows[key]['label'], rows[key]['reason']), pair)
            self.assertTrue(rows[key]['when'])
        self.assertNotIn('RAW SMTP', json.dumps(rows))
        fresh = self._send_row(state='outgoing')
        with patch.object(type(self.env['ir.mail_server']), 'search_count', return_value=0):
            self.assertFalse(self._rows()[fresh.id]['reason'])
        self.app.date_last_stage_update = fields.Datetime.now() - timedelta(days=2)
        requeued = self._send_row()
        self._age(requeued, hours=2)
        self.assertTrue(self._retry(requeued))
        self.assertFalse(self._rows()[requeued.id]['reason'])
        wait.write({'subject': 'DEMO An edit does not restart the clock'})
        self.assertEqual(self._rows()[wait.id]['reason'], expected[wait.id][1])

    def _age(self, mail, **delta):
        self.env.cr.execute('UPDATE mail_mail SET create_date = %s WHERE id = %s',
                            [fields.Datetime.now() - timedelta(**delta), mail.id])
        mail.invalidate_recordset()

    def test_plain_text_and_no_secrets(self):
        mail = self._send_row(
            subject='DEMO Code: 973156 https://demo.invalid/join/shortKey',
            body_html='<p>DEMO <a href="/hiring/o/oldKey">Read it</a></p>'
                      '<p>Paste: https://demo.invalid/hiring/d/paperKey?x=y</p>'
                      '<script>trackMe()</script><img src="https://demo.invalid/pixel"/>'
                      '<style>tracker</style><p>Code: SAFE4</p><p>Code: 91<b>35</b>64</p>'
                      '<p>https%3A%2F%2Fdemo.invalid%2Fjoin%2FnewKey</p>'
                      '<p>Code: <code>DEMO-HIDDEN</code></p>')
        rows = self._rows()
        self.assertIn('Read it (private link)', rows[mail.id]['body'])
        self.assertNotRegex(json.dumps(rows), '973156|913564|SAFE4|HIDDEN|oldKey|paperKey|shortKey|'
                            'newKey|demo.invalid|https|track|pixel|script|href|<p>')
        self.assertFalse(rows[mail.id]['retry'])

    def test_shared_and_unshared_readers_never_receive_mail(self):
        mail = self._send_row()
        self.share(['profile'], user=self.panel_user)
        for person in (self.lm, self.panel_user):
            view = self.facade.with_user(person).with_context(can_recruit=True)
            candidate = view.get_candidate(self.app.id)
            self.assertFalse(candidate['can_recruit'])
            self.assertFalse({'emails', 'email_log', 'candidate_emails'} & candidate.keys())
            with self.assertRaises(AccessError):
                view.get_candidate_emails(self.app.id)
            with self.assertRaises(AccessError):
                view.retry_candidate_email(self.app.id, mail.id)
            with self.assertRaises(AccessError):
                view.correct_candidate_email(self.app.id, mail.id, 'demo.new@example.org')
        self.assertNotIn('emails', self.reader.get_candidate(self.app.id))

    def test_retry_reuses_the_mail_and_checks_again(self):
        mail = self._send_row(failure_type='mail_smtp', failure_reason='DEMO RAW')
        self.assertTrue(self._rows()[mail.id]['retry'])
        self.assertTrue(self._retry(mail))
        self.assertFalse(self._retry(mail))
        self.assertEqual(mail.state, 'outgoing')
        self.assertFalse(mail.failure_reason or mail.failure_type)
        self.assertEqual(list(self._rows()), [mail.id])
        notes = [i for i in self.reader.get_timeline(self.app.id) if 'Email queued again.' in i['text']]
        self.assertEqual(len(notes), 1)
        old = self._send_row()
        self._age(old, days=31)
        offer = self.offer()
        failed = self._send_row(offer, body_html='<a href="/hiring/o/%s">DEMO Open</a>' % offer.token)
        booking = self.env['pb.hiring.booking'].sudo().create({
            'applicant_id': self.app.id, 'panel_ids': [(4, self.panel_one.id)], 'state': 'ready',
            'expires_at': fields.Datetime.now() - timedelta(days=1)})
        expired = self._send_row(body_html='<a href="/hiring/book/%s">DEMO Time</a>' % booking.token)
        blocked = self._send_row(failure_type='mail_bl')
        stopped = self._send_row(state='cancel')
        sent = self._send_row(state='sent')
        for refused in (old, failed, expired, blocked, stopped, sent):
            self.assertFalse(self._rows()[refused.id]['retry'])
            with self.assertRaises(UserError):
                self._retry(refused)
        offer._chain_state_write('sent')
        self.assertTrue(self._rows()[failed.id]['retry'])
        offer.sudo().write({'token': 'DEMO-rotated-token'})
        with self.assertRaises(UserError):
            self._retry(failed)
        fresh = self._send_row()
        self.env['mail.blacklist'].sudo().create({'email': self.address})
        self.assertFalse(self._rows()[fresh.id]['retry'])
        with self.assertRaises(UserError):
            self._retry(fresh)

    def test_same_transaction_stage_move_and_later_move(self):
        stage = self.env['hr.recruitment.stage']._pb_stage
        self.app.write({'stage_id': stage('shortlist').id})
        # Emulate a slow request crossing a second after the transaction began.
        self.app.date_last_stage_update = self.env.cr.now() + timedelta(seconds=2)
        failed = self._send_row()
        self.assertTrue(self._rows()[failed.id]['retry'])
        self.app.write({'stage_id': stage('phone').id})
        self.assertFalse(self._rows()[failed.id]['retry'])
        with self.assertRaises(UserError):
            self._retry(failed)
        new = self._send_row()
        self.assertTrue(self._rows()[new.id]['retry'])
        self.assertTrue(self._retry(new))

    def test_default_and_disabled_candidate_mail(self):
        params = self.env['ir.config_parameter'].sudo()
        key = 'pb_hiring.candidate_mail'
        params.set_param(key, False)
        self.assertFalse(params.search([('key', '=', key)]))
        failed = self._send_row(failure_type='mail_smtp')
        self.assertTrue(self._page()['candidate_mail'])
        self.assertTrue(self._rows()[failed.id]['retry'])
        params.set_param(key, '0')
        self.assertFalse(self._page()['candidate_mail'])
        self.assertFalse(self._page()['can_setup'])
        self.assertTrue(self.reader.with_user(self.lead).get_candidate_emails(self.app.id)['can_setup'])
        self.assertFalse(self._rows()[failed.id]['retry'])
        with self.assertRaises(UserError):
            self._retry(failed)
        params.set_param(key, False)
        self.assertTrue(self._retry(failed))

    def test_interview_retry_checks_the_saved_invitation(self):
        url = 'https://demo.invalid/meet?a=1&b=2'
        iv = self._schedule(mode='video', location=url)
        failed = self._send_row(iv, body_html='<a href="https://demo.invalid/meet?a=1&amp;b=2">DEMO Join</a>')
        self.assertTrue(self._rows()[failed.id]['retry'])
        iv.write({'video_link_sent_at': fields.Datetime.now()})
        self.assertTrue(self._rows()[failed.id]['retry'])
        iv.write({'videocall_url': 'https://demo.invalid/replacement'})
        row = self._rows()[failed.id]
        self.assertFalse(row['retry'])
        self.assertEqual(row['reason'], 'The interview details have changed. Send a new invitation.')
        with self.assertRaisesRegex(UserError, 'interview details have changed'):
            self._retry(failed)
        self.assertEqual(failed.state, 'exception')
        room = self._schedule(location='DEMO North & East', start=self._tomorrow(15))
        printed = self._send_row(room, body_html='<p>DEMO North &amp; East</p>')
        omitted = self._send_row(room, body_html='<p>DEMO See your calendar</p>')
        self.assertTrue(self._rows()[printed.id]['retry'])
        room.write({'location': 'DEMO North'})
        self.assertFalse(self._rows()[printed.id]['retry'])
        self.assertTrue(self._rows()[omitted.id]['retry'])
        room.write({'start': room.start + timedelta(hours=1)})
        self.assertFalse(self._rows()[omitted.id]['retry'])
        with self.assertRaises(UserError):
            self._retry(omitted)
        room.write({'location': False})
        pending = self._send_row(room, body_html='<p>We will confirm the place separately.</p>')
        self.assertTrue(self._rows()[pending.id]['retry'])
        room.write({'location': 'DEMO West'})
        self.assertFalse(self._rows()[pending.id]['retry'])

    def test_no_retry_after_a_move_even_if_the_stage_is_restored(self):
        stage = self.env['hr.recruitment.stage']._pb_stage
        mails = [self._send_row(subject='DEMO ' + kind)
                 for kind in ('Stage update', 'Shortlisted', 'Schedule your interview')]
        self.assertTrue(all(self._rows()[m.id]['retry'] for m in mails))
        for key in ('shortlist', 'screening'):
            self.app.write({'stage_id': stage(key).id})
            # Even a same-timestamp move must invalidate the older mail.
            self.app.date_last_stage_update = mails[0].create_date
            for mail in mails:
                self.assertFalse(self._rows()[mail.id]['retry'])
                with self.assertRaises(UserError):
                    self._retry(mail)
                self.assertEqual(mail.state, 'exception')

    def test_no_retry_for_closed_outcomes(self):
        stage = self.env['hr.recruitment.stage']._pb_stage
        for key in ('cv_reject', 'interview_reject', 'drop_out', 'offer_drop_out', 'joined'):
            self.app.write({'stage_id': stage(key).id})
            self._assert_unavailable()
        self.app.write({'stage_id': stage('screening').id, 'pb_screen': 'rejected'})
        self._assert_unavailable()
        self.app.write({'pb_screen': False, 'active': False})
        self._assert_unavailable()
        self.app.write({'active': True, 'employee_id': self.head.id})
        self._assert_unavailable()
        self.app.write({'employee_id': False})
        self.req._chain_state_write('closed')
        self._assert_unavailable()
        self.req._chain_state_write('open')
        failed = self._send_row()
        self.app.write({'pb_anonymised_on': fields.Datetime.now()})
        self.assertFalse(self._rows())
        self.assertFalse(self.app.pb_mail_history)
        with self.assertRaises(AccessError):
            self._retry(failed)

    def _assert_unavailable(self):
        mail = self._send_row()
        self.assertFalse(self._rows()[mail.id]['retry'])
        with self.assertRaises(UserError):
            self._retry(mail)

    def test_correct_address_confirm_destination_and_keep_the_same_row(self):
        new = 'demo.new@example.org'
        staff_before = self._send_row(email_to=new)
        wrong = self._send_row(failure_type='mail_email_invalid')
        original = self.app.partner_id
        row = self._rows()[wrong.id]
        self.assertTrue(row['correct'])
        self.assertFalse(row['retry'])
        with self.assertRaises(UserError):
            self._retry(wrong)
        for bad in ('', self.address, 'demo', new + ',demo.other@example.org'):
            with self.assertRaises(UserError):
                self.reader.correct_candidate_email(self.app.id, wrong.id, bad)
        result = self.reader.correct_candidate_email(self.app.id, wrong.id, new)
        self.assertEqual(self.app.email_from, new)
        self.assertEqual(original.email, self.address)
        self.assertEqual(wrong.state, 'exception')
        self.assertTrue(result['row']['retry'])
        self.assertEqual(result['row']['new_to'], new)
        staff_after = self._send_row(email_to=self.address)
        rows = self._rows()
        self.assertEqual(rows[wrong.id]['to'], self.address)
        self.assertNotIn(staff_before.id, rows)
        self.assertNotIn(staff_after.id, rows)
        with self.assertRaises(UserError):
            self._retry(wrong)
        self.app.write({'email_from': 'demo.final@example.org', 'partner_id': False})
        with self.assertRaises(UserError):
            self.reader.retry_candidate_email(self.app.id, wrong.id, new)
        self.assertTrue(self.reader.retry_candidate_email(self.app.id, wrong.id, self.app.email_from))
        self.assertEqual(wrong.email_to, 'demo.final@example.org')
        self.assertEqual(self._rows()[wrong.id]['state'], 'outgoing')
        self.assertFalse(self.reader.retry_candidate_email(self.app.id, wrong.id, self.app.email_from))

    def test_queued_note_in_the_readers_language(self):
        self.app.write({'pb_cv_state': 'queued', 'pb_cv_note': 'CV changed; extraction is queued.'})
        for lang in ('vi_VN', 'id_ID'):
            self.env['res.lang']._activate_lang(lang)
            view = self.reader.with_context(lang=lang)
            note = view.get_candidate(self.app.id)['cv_profile']['note']
            self.assertEqual(note, view.env._('CV changed; extraction is queued.'))
            self.assertNotEqual(note, self.app.pb_cv_note)

    def test_history_subject_preserves_numbers_and_hides_known_tokens(self):
        offer = self.offer()
        offer.write({'token': 'DEMO-private-key'})
        subject = 'DEMO 25000000 2026-12-17 20%daily'
        self.reader._pb_note_sent(self.app, MagicMock(key='stage'), subject + ' ' + offer.token,
                                   'en_US', 'en_US')
        notes = self.reader.get_timeline(self.app.id)
        matching = [n['text'] for n in notes if subject in n['text']]
        self.assertTrue(matching)
        self.assertNotIn(offer.token, str(matching))

    def test_joining_retry_only_uses_sign_in_address(self):
        if 'pb.joining' not in self.env:
            self.skipTest('Joining is optional')
        original = 'demo.join@example.org'
        joining = self.env['pb.joining'].sudo().create({
            'name': 'DEMO Joining', 'job_title': 'DEMO Role', 'offer_id': self.offer().id,
            'company_id': self.company.id, 'payroll_country': self.company.country_id.code or 'XX',
            'first_day': fields.Date.today(), 'email': original, 'link_mode': 'email'})
        body = '<a href="/join/%s">DEMO Join</a>' % joining.token
        wrong = self._send_row(joining, email_to=original, body_html=body, failure_type='mail_email_invalid')
        staff = self._send_row(joining, email_to=self.address, body_html=body)
        misplaced = self._send_row(body_html=body)
        rows = self._rows()
        self.assertNotIn(staff.id, rows)
        self.assertFalse(rows[misplaced.id]['retry'])
        self.assertTrue(rows[wrong.id]['correct'])
        self.assertFalse(rows[wrong.id]['retry'] or rows[wrong.id]['new_to'])
        with self.assertRaises(UserError):
            self.reader.retry_candidate_email(self.app.id, wrong.id, self.address)
        changed = 'demo.signin@example.org'
        joining.code_hash = 'DEMO old digest'
        result = self.reader.correct_candidate_email(self.app.id, wrong.id, changed)
        self.assertFalse(result['address'])
        self.assertEqual(joining.email, changed)
        self.assertFalse(joining.code_hash)
        self.assertEqual(self.app.email_from, self.address)
        self.assertEqual(self._rows()[wrong.id]['to'], original)
        self.assertEqual(self._rows()[wrong.id]['new_to'], changed)
        joining.email = 'demo.final@example.org'
        with self.assertRaises(UserError):
            self.reader.retry_candidate_email(self.app.id, wrong.id, changed)
        self.assertEqual(self._rows()[wrong.id]['new_to'], joining.email)
        self.assertTrue(self.reader.retry_candidate_email(self.app.id, wrong.id, joining.email))
        self.assertEqual(wrong.email_to, joining.email)
        self.assertEqual(self._rows()[wrong.id]['to'], joining.email)
        pending_staff = self._send_row(joining, email_to=self.address, body_html=body, state='outgoing')
        joining.email = 'demo.updated@example.org'
        self.assertEqual(wrong.state, 'cancel')
        self.assertEqual(pending_staff.state, 'outgoing')
        self.assertEqual(self._rows()[wrong.id]['to'], 'demo.final@example.org')

    def test_joining_date_without_mail_and_retained_invitation(self):
        if 'pb.joining' not in self.env:
            self.skipTest('Joining is optional')
        offer = self.offer()
        joining = self.env['pb.joining'].sudo().create({
            'name': 'DEMO Joining', 'job_title': 'DEMO Role', 'offer_id': offer.id,
            'company_id': self.company.id, 'payroll_country': self.env.company.country_id.code or 'XX',
            'first_day': fields.Date.today(), 'email': 'demo.join@example.org',
            'link_sent_at': self.env.cr.now().replace(microsecond=0), 'link_mode': 'email'})
        rows = self._rows()
        self.assertEqual(rows[-joining.id]['subject'], 'Joining invitation')
        unrelated = self._send_row(email_to=joining.email)
        self.assertNotIn(unrelated.id, self._rows())
        self.assertFalse(rows[-joining.id]['retry'])
        retained = self._send_row(joining, email_to=joining.email, state='sent',
                                  body_html='<a href="/join/%s">DEMO Join</a>' % joining.token)
        rows = self._rows()
        self.assertEqual(list(rows), [retained.id])
        self.assertEqual(rows[retained.id]['to'], joining.email)
        self.assertNotIn(joining.token, json.dumps(rows))

    def test_twenty_at_a_time_and_batched_queries(self):
        mails = self.mail.create([self._values(subject='DEMO %s' % n, state='sent') for n in range(200)])
        self._send_row(email_to=self.recruiter.email)
        self.env.flush_all()
        self.env.invalidate_all()
        before = self.env.cr.sql_log_count
        first = self._page()
        count = self.env.cr.sql_log_count - before
        self.assertLess(count, 45, 'Mail content and recipients must be read in batches')
        self.assertTrue(first['more'])
        self.assertEqual([r['id'] for r in first['rows']], mails.ids[::-1][:20])
        self._send_row(subject='DEMO Arrived between pages')
        page = first
        for start in range(20, 200, 20):
            self.assertTrue(page['cursor'])
            page = self._page(page['cursor'])
            self.assertEqual([r['id'] for r in page['rows']], mails.ids[::-1][start:start + 20])
        self.assertFalse(page['more'] or page['cursor'])
        with self.assertRaises(UserError):
            self._page({'at': 'bad', 'id': 2})

    def test_five_thousand_staff_mails_filtered_in_one_page_query(self):
        for _ in range(10):
            self.mail.create([self._values(email_to=self.recruiter.email, state='sent') for _ in range(500)])
        self.env.flush_all()
        self.env.invalidate_all()
        before = self.env.cr.sql_log_count
        log = self.reader._candidate_mail(self.app.id)
        ready = self.env.cr.sql_log_count
        self.assertFalse(log.page(None)['rows'])
        count = self.env.cr.sql_log_count
        logging.getLogger(__name__).info('5000 staff emails: %d page queries, %d including access and scope',
                                         count - ready, count - before)
        self.assertEqual(count - ready, 1)
        self.assertLess(count - before, 45)


@tagged('post_install', '-at_install', 'rizecall_p3')
class TestEmailLogWords(TransactionCase):

    def test_tail_table_and_safe_links(self):
        role = MagicMock()
        role.sudo.return_value = role
        role.jd_ids.__and__.return_value = False
        draft = role.jd_ids.sorted.return_value.__getitem__.return_value
        draft.body = (
            '<p>A<!--comment-->B<script>bad()</script>C<style>bad</style>D</p>'
            '<table width="1"><thead><tr onclick="bad()"><th>Role</th></tr></thead>'
            '<tbody><tr><td style="color:red">DEMO Editor</td></tr></tbody></table>After'
            '<a href="http://demo.invalid">Site</a><a href="https://demo.invalid/path">More</a>'
            '<a href="mailto:demo@example.org">Write</a><a href="javascript:bad()">Unsafe</a>'
            '<a href="data:text/plain,secret">Data</a><a href="//demo.invalid">Relative</a>')
        body = job_description(role)['body']
        tree = etree.HTML(body)
        self.assertIn('ABCD', body)
        self.assertIn('After', body)
        self.assertNotRegex(body, 'bad|comment|javascript|data:|onclick|width=|style=')
        self.assertTrue(tree.xpath('//div[@class="pbhr-description-table"]/table/thead/tr/th'))
        self.assertEqual(tree.xpath('//table/tbody/tr/td/text()'), ['DEMO Editor'])
        self.assertEqual(tree.xpath('//a/@href'), ['http://demo.invalid', 'https://demo.invalid/path',
                                                 'mailto:demo@example.org'])
        for link in tree.xpath('//a'):
            self.assertEqual(link.get('target'), '_blank')
            self.assertEqual(link.get('rel'), 'noopener noreferrer')
        self.assertIn('ABCD', mail_text('', draft.body, '(private link)')[1])

    def test_ordinary_text_is_unchanged_in_subject_and_body(self):
        for value in ('25000000', '2026-12-17', '0912 345 678', '+84 28 3822 1234',
                      '700000', 'The code is below.', 'Dress code: smart', 'Mã là mới',
                      '--------------------------------', '20%daily', '12:30', '20%20daily'):
            with self.subTest(value=value):
                self.assertEqual(mail_text(value, '<p>%s</p>' % value, '(private link)')[:2],
                                 (value, value))
        body = ('<a href="https://demo.invalid/about">About</a> '
                '<a href="mailto:demo@example.org">Email</a> <a href="tel:1234">Phone</a>')
        self.assertEqual(mail_text('', body, '(private link)')[1], 'About Email Phone')

    def test_split_codes_and_nonbreaking_spaces(self):
        for word in ('code', 'OTP', 'PIN', 'mã', 'kode'):
            for digits in ('482 913', '48-29-13', '482&nbsp;913', '482\u00a0913'):
                for gap in (': ', '&nbsp;', '\u00a0: '):
                    value = word + gap + digits
                    subject, body, _ = mail_text(value, '<p>%s</p>' % value, '(private link)')
                    self.assertNotRegex(subject + body, r'[0-9]', value)
        for value in ('2026-12-17', '17-12-2026', '14:35', '0912 345 678', '+84 28 3822 1234',
                      '25 000 000', '25000000 VND', '25,000,000'):
            value = 'Code: ' + value
            self.assertEqual(mail_text(value, value, '(private link)')[:2], (value, value))
        self.assertEqual(mail_text('Postal code 700000', '', '')[0], 'Postal code 700000')
        self.assertNotIn('482', mail_text('OTP: 482 913 FOR DEMO', '', '')[0])
        self.assertNotIn('482', mail_text('', '<p>482 913</p>', '', code_email=True)[1])

    def test_drawer_refresh_switch_and_reader_layout(self):
        board = (ROOT / 'static/src/js/hiring_board.js').read_text()
        child = board[board.index('class CandidateEmails'):board.index('export class PbHiringBoard')]
        self.assertIn('onWillUpdateProps', child)
        self.assertIn('next.candidate !== this.props.candidate', child)
        self.assertIn('if (loadId !== this.loadId)', child)
        drawer = etree.parse(str(ROOT / 'static/src/xml/hiring_board_p1.xml'))
        self.assertEqual(drawer.xpath('//CandidateEmails/@candidate'), ['cand'])
        self.assertTrue(drawer.xpath('//p[@t-if="state.switchedOff"]/button[@t-if="state.canSetup"]'))
        self.assertTrue(drawer.xpath('//p[@class="pbhr-email-help"]'))
        details = etree.parse(str(ROOT / 'static/src/xml/hiring_board.xml'))
        self.assertEqual(len(details.xpath('//div[@class="pbhr-description-buttons"]/button')), 2)
        self.assertTrue(details.xpath('//t[@t-if="jd.final"]'))
        style = (ROOT / 'static/src/scss/hiring_board_p1.scss').read_text()
        self.assertIn('.pbhr-workspace-nav button:focus-visible', style)
        self.assertIn('.pbhr-email-help { padding-inline: 8px;', style)
        self.assertRegex(style, r'pbhr-draft [^}]*text-transform: none')
        self.assertRegex(style, r'pbhr-description-buttons [^}]*@media \(max-width: 540px\)')

    def test_secret_values_only(self):
        marker = '(private link)'
        for phrase in ('Code: 1234', 'Your code is 12345678', 'OTP: A1BC', 'Mã là 123456',
                       'Mã xác nhận: 1AZ', 'Kode verifikasi Anda adalah 123456',
                       'Kode: A12B', 'PIN: 4815'):
            subject, body, _ = mail_text(phrase, '<p>%s</p>' % phrase, marker)
            self.assertNotRegex(subject + body, r'[0-9]')
        body = ('<p>DEMO</p><div>ABC12</div><p>123456</p><code>SECRET</code>'
                '<p><a href="https://demo.invalid/path?access_token=hidden">Read</a></p>'
                '<p>https%3A%2F%2Fdemo.invalid%2Fjoin%2FsecretKey</p><p>knownKey</p>')
        visible = mail_text('DEMO', body, marker, ['knownKey'])[1]
        self.assertIn('123456', visible)
        self.assertIn('ABC12', visible)
        self.assertIn('Read (private link)', visible)
        self.assertNotRegex(visible, 'hidden|SECRET|secretKey|knownKey')
        self.assertNotRegex(mail_text('', body, marker, code_email=True)[1], 'ABC12|123456')
        for subject in ('123456 is your code', 'Mã của bạn là 123456', 'Kode Anda adalah 123456'):
            self.assertNotIn('123456', str(mail_text(subject, '<p>123456</p>', marker)[:2]))

    def test_role_refresh_keeps_the_requested_section(self):
        board = (ROOT / 'static/src/js/hiring_board.js').read_text()
        requests = (ROOT / 'static/src/js/hiring_requests_p3.js').read_text()
        signoff = requests[requests.index('    async confirmSignoff'):requests.index('    startAsk(')]
        self.assertIn('await this.refresh()', signoff)
        self.assertNotIn('openRole(', signoff)
        opening = board[board.index('    async openRole(id'):board.index('    async reloadRole()')]
        self.assertIn('if (changed)', opening)
        self.assertNotIn('drawerSection =', opening[opening.index('await this.orm.call'):])
        self.assertNotIn('drawerSection =', board[board.index('    async reloadRole()'):board.index('    backHome()')])
        self.assertIn('Send it to the new address %s?', board)

    def test_every_word_and_source(self):
        board = (ROOT / 'static/src/js/hiring_board.js').read_text()
        comms = (ROOT / 'models/comms_p8.py').read_text()
        note = comms[comms.index('    def _pb_note_sent'):comms.index('    # ---------------------------------------------------- dates and money')]
        sources = {
            'models/comms_p8.py': _py_strings(dedent(note)) - {'English', 'Vietnamese', 'Bahasa Indonesia'},
            'models/email_log.py': _py_strings((ROOT / 'models/email_log.py').read_text()),
            'static/src/js/hiring_board.js': (
                _js_strings(board[board.index('class CandidateEmails'):board.index('export class PbHiringBoard')])
                | _js_strings(board[board.index('    get descriptionBody'):board.index('    get filteredCards')])
                - {'Request', 'Advert and publishing'}),
        }
        for name, query in (
                ('hiring_board.xml', '//section[@class="pbhr-description"]'),
                ('hiring_board_p1.xml', '//t[@t-name="pb_hiring.CandidateEmails"]')):
            path = 'static/src/xml/' + name
            section, = etree.parse(str(ROOT / path)).xpath(query)
            sources[path] = _xml_texts(etree.tostring(section, encoding='unicode'))
        for lang in ('vi_VN', 'id_ID'):
            entries = {e.msgid: e for e in polib.pofile(str(ROOT / 'i18n' / (lang + '.po')))}
            for word, field in [('Email history limits', 'hr_applicant__pb_mail_history'),
                                ('Queued again on', 'mail_mail__pb_requeued_at'),
                                ('Interview details when emailed', 'mail_mail__pb_interview_facts')]:
                entry = entries[word]
                self.assertTrue(entry.msgstr)
                self.assertIn('module: pb_hiring', entry.comment)
                self.assertIn(('model:ir.model.fields,field_description:pb_hiring.field_' + field, ''),
                              entry.occurrences)
            for source, words in sources.items():
                self.assertTrue(words)
                for word in words:
                    entry = entries.get(word)
                    self.assertTrue(entry and entry.msgstr, (lang, word))
                    self.assertNotRegex(word + ' ' + entry.msgstr, VENDOR)
                    self.assertIn('module: pb_hiring', entry.comment)
                    self.assertIn('odoo-python' if source.endswith('.py') else 'odoo-javascript', entry.comment)
                    self.assertIn(('code:addons/pb_hiring/' + source, '0'), entry.occurrences, (lang, word))
