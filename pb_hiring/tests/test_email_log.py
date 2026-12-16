"""RIZECALL P3. Read the advert and check outgoing mail without exposing private links."""
import json
from datetime import timedelta
from textwrap import dedent
from unittest.mock import patch

import polib
from lxml import etree

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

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
            self.assertNotRegex(jd['body'], 'href|src|style|demo.invalid|First draft')
            self.assertFalse(jd['requirements'])
            self.assertTrue(all('body' not in row for row in page['jds']))
        draft.action_make_final()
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

    def _page(self, offset=0):
        return self.reader.get_candidate_emails(self.app.id, offset)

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
            self.assertEqual(self._rows()[fresh.id]['reason'], expected[wait.id][1])

    def _age(self, mail, **delta):
        self.env.cr.execute('UPDATE mail_mail SET create_date = %s WHERE id = %s',
                            [fields.Datetime.now() - timedelta(**delta), mail.id])
        mail.invalidate_recordset()

    def test_plain_text_and_no_secrets(self):
        mail = self._send_row(
            subject='DEMO 973156 is your code https://demo.invalid/join/shortKey',
            body_html='<p>DEMO <a href="/hiring/o/oldKey">Read it</a></p>'
                      '<p>Paste: https://demo.invalid/hiring/d/paperKey?x=y</p>'
                      '<script>trackMe()</script><img src="https://demo.invalid/pixel"/>'
                      '<style>tracker</style><p>Code: SAFE-WORD</p><p>91<b>35</b>64</p>'
                      '<p>https%3A%2F%2Fdemo.invalid%2Fjoin%2FnewKey</p>'
                      '<p>Code: <code>DEMO-HIDDEN</code></p>')
        rows = self._rows()
        self.assertIn('Read it (private link)', rows[mail.id]['body'])
        self.assertNotRegex(json.dumps(rows), '973156|913564|SAFE-WORD|HIDDEN|oldKey|paperKey|shortKey|'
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

    def test_joining_date_without_mail_and_retained_invitation(self):
        if 'pb.joining' not in self.env:
            self.skipTest('Joining is optional')
        offer = self.offer()
        joining = self.env['pb.joining'].sudo().create({
            'name': 'DEMO Joining', 'job_title': 'DEMO Role', 'offer_id': offer.id,
            'company_id': self.company.id, 'payroll_country': self.env.company.country_id.code or 'XX',
            'first_day': fields.Date.today(), 'email': 'demo.join@example.org',
            'link_sent_at': fields.Datetime.now(), 'link_mode': 'email'})
        rows = self._rows()
        self.assertEqual(rows[-joining.id]['subject'], 'Joining invitation')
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
        last = self._page(180)
        self.assertFalse(last['more'])
        self.assertEqual([r['id'] for r in last['rows']], mails.ids[:20][::-1])
        self.assertFalse(self._page(200)['rows'])


@tagged('post_install', '-at_install', 'rizecall_p3')
class TestEmailLogWords(TransactionCase):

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
            for source, words in sources.items():
                self.assertTrue(words)
                for word in words:
                    entry = entries.get(word)
                    self.assertTrue(entry and entry.msgstr, (lang, word))
                    self.assertNotRegex(word + ' ' + entry.msgstr, VENDOR)
                    self.assertIn('module: pb_hiring', entry.comment)
                    self.assertIn('odoo-python' if source.endswith('.py') else 'odoo-javascript', entry.comment)
                    self.assertIn(('code:addons/pb_hiring/' + source, '0'), entry.occurrences, (lang, word))
