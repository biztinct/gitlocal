# -*- coding: utf-8 -*-
"""RFIT F3 Part A + C — staff emails in the reader's language (tests 1–8)
and the carry-over fixes C1–C6 (tests 19–24). Part B (the AI debrief draft,
tests 9–18) lives in `pb_hiring_ai/tests/test_debrief.py`.

Fixtures: `P3Case` (a fresh company with a recruiter, a talent lead, a Head
of HR seat, a manager with a login) and F1's `RfitCase` (one open role, a
candidate and a panel). Mails stay in the queue; nothing leaves the box.
"""

import re
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged

from ..models.comms_p8 import INTERNAL, TOKEN_RE
from ..models.requests_p3 import _mail
from ..models.staff_i18n_f3 import STAFF_EMAILS, STAFF_I18N, STAFF_KEYS
from ..models.staff_mail_f3 import LEGACY_INTERNAL, seed_staff
from .test_requests_p3 import P3Case
from .test_rfit_f1 import RfitCase

LANGS = ('en_US', 'vi_VN', 'id_ID')


def _activate(env):
    for code in ('vi_VN', 'id_ID'):
        lang = env['res.lang'].with_context(active_test=False).search([('code', '=', code)])
        if lang and not lang.active:
            env['res.lang']._activate_lang(code)


class F3Case(P3Case):

    def setUp(self):
        super().setUp()
        _activate(self.env)
        self.ICP = self.env['ir.config_parameter'].sudo()
        self.ICP.set_param('pb_hiring.notify_mail', '1')
        self.ICP.set_param('pb_hiring.candidate_mail', '1')
        self.Tpl = self.env['pb.hiring.message.template'].sudo()
        seed_staff(self.env, companies=self.co)
        self.req = self._role(recruiter_id=self.recruiter.id)

    def _row(self, key):
        return self.Tpl.search([('company_id', '=', self.co.id), ('key', '=', key)], limit=1)

    def _mails(self, before, **dom):
        domain = [('id', 'not in', before)] + [(k, '=', v) for k, v in dom.items()]
        return self.env['mail.mail'].sudo().search(domain)

    def _before(self):
        return self.env['mail.mail'].sudo().search([]).ids

    def _f(self, user):
        return self.env['pb.hiring'].with_user(user).with_company(self.co)


# =========================================================================
#  1–8: Part A — the staff emails
# =========================================================================
@tagged('post_install', '-at_install', 'rfit_f3')
class TestF3StaffEmails(F3Case):

    def test_01_every_staff_key_has_three_languages(self):
        legacy = {k for k, _w in LEGACY_INTERNAL}
        listed = {k for k, _w in INTERNAL} - legacy
        self.assertTrue(listed <= set(STAFF_KEYS), listed - set(STAFF_KEYS))
        self.assertIn('mail_template_feedback_no_email', STAFF_KEYS, 'C5 adds one')
        for key in STAFF_KEYS:
            row = self._row(key)
            self.assertTrue(row, key)
            self.assertEqual(row.audience, 'staff', key)
            for lg in LANGS:
                self.assertTrue(row._pb_has_lang(lg), '%s has no %s' % (key, lg))
            en = row._pb_text('en_US')
            want = set(TOKEN_RE.findall(en['subject'] + en['body']))
            for lg in ('vi_VN', 'id_ID'):
                t = row._pb_text(lg)
                self.assertEqual(set(TOKEN_RE.findall(t['subject'] + t['body'])), want,
                                 '%s %s placeholders' % (key, lg))
                self.assertNotEqual(t['body'], en['body'], '%s %s is English' % (key, lg))
        # the candidate side is untouched: no staff row is a candidate email
        self.assertFalse(self.Tpl.search([('company_id', '=', self.co.id),
                                          ('key', 'in', STAFF_KEYS),
                                          ('audience', '=', 'candidate')]))

    def test_02_the_readers_language(self):
        before = self._before()
        self.recruiter.sudo().write({'lang': 'vi_VN'})
        _mail(self.req, 'pb_hiring.mail_template_request_agreed', self.recruiter.email)
        mail = self._mails(before, email_to=self.recruiter.email)
        self.assertEqual(len(mail), 1)
        self.assertIn('đã được duyệt', mail.subject)
        self.assertIn('Territory Manager', mail.subject)
        # an English login: English
        before = self._before()
        self.lead.sudo().write({'lang': 'en_US'})
        _mail(self.req, 'pb_hiring.mail_template_request_agreed', self.lead.email)
        mail = self._mails(before, email_to=self.lead.email)
        self.assertEqual(mail.subject, 'The request for Territory Manager is agreed')
        # a language this database does not have on: the role's country
        # (P3Case's role is in Indonesia)
        off = self.env['res.lang'].with_context(active_test=False).search(
            [('active', '=', False)], limit=1)
        self.assertTrue(off)
        self.env.cr.execute('UPDATE res_partner SET lang = %s WHERE id = %s',
                            (off.code, self.hr.partner_id.id))
        self.hr.invalidate_recordset()
        self.hr.partner_id.invalidate_recordset()
        before = self._before()
        _mail(self.req, 'pb_hiring.mail_template_request_agreed', self.hr.email)
        mail = self._mails(before, email_to=self.hr.email)
        self.assertIn('sudah disetujui', mail.subject)
        # an address with no login at all, a Vietnamese role: Vietnamese
        self.req.sudo().write({'country_id': self.env.ref('base.vn').id})
        before = self._before()
        _mail(self.req, 'pb_hiring.mail_template_request_agreed', 'nobody.f3@example.com')
        mail = self._mails(before, email_to='nobody.f3@example.com')
        self.assertIn('đã được duyệt', mail.subject)
        # the sender is the template's, the mail is filed on the role
        self.assertEqual((mail.model, mail.res_id), ('pb.hiring.requisition', self.req.id))
        self.assertTrue(mail.email_from)

    def test_03_lead_edits_vietnamese_restore_brings_seed_back(self):
        row = self._row('mail_template_request_agreed')
        en_before = row._pb_text('en_US')
        f = self._f(self.lead)
        f.act('email_save', {'id': row.id, 'lang': 'vi_VN',
                             'subject': 'F3 đã duyệt: {{role}}',
                             'body': 'Chào {{reader}},\n\nVị trí {{role}} đã duyệt — F3.'})
        self.recruiter.sudo().write({'lang': 'vi_VN'})
        before = self._before()
        _mail(self.req, 'pb_hiring.mail_template_request_agreed', self.recruiter.email)
        mail = self._mails(before, email_to=self.recruiter.email)
        self.assertEqual(mail.subject, 'F3 đã duyệt: Territory Manager')
        self.assertIn('đã duyệt — F3', mail.body_html)
        self.assertEqual(row._pb_text('en_US'), en_before, 'English was touched')
        rows = f.get_emails()['staff']
        self.assertTrue([r for r in rows if r['id'] == row.id][0]['changed'])
        f.act('email_reset', {'id': row.id})
        self.assertEqual(row._pb_text('vi_VN')['subject'],
                         STAFF_I18N['mail_template_request_agreed']['vi_VN']['subject'])
        self.assertFalse([r for r in f.get_emails()['staff'] if r['id'] == row.id][0]['changed'])

    def test_04_who_may_edit_and_open(self):
        row = self._row('mail_template_request_agreed')
        with self.assertRaises(AccessError):
            self._f(self.recruiter).act('email_save', {
                'id': row.id, 'lang': 'en_US', 'subject': 'x {{role}}', 'body': 'x'})
        # the recruiter can read the screen, not change it
        data = self._f(self.recruiter).get_emails()
        self.assertFalse(data['can_edit'])
        self.assertTrue(data['staff'])
        # a hiring manager (a line manager who can raise a request) cannot open it
        with self.assertRaises(AccessError):
            self._f(self.boss_user).get_emails()
        # a token the email cannot fill is refused with its reason
        from odoo.exceptions import UserError
        with self.assertRaises(UserError):
            self._f(self.lead).act('email_save', {
                'id': row.id, 'lang': 'en_US', 'subject': '{{salary}}', 'body': 'x'})

    def test_05_the_gate_is_unchanged(self):
        self.ICP.set_param('pb_hiring.notify_mail', '0')
        before = self._before()
        self.req._on_request_agreed()
        self.assertFalse(self._mails(before, model='pb.hiring.requisition', res_id=self.req.id,
                                     email_to=self.recruiter.email))
        self.ICP.set_param('pb_hiring.notify_mail', '1')
        before = self._before()
        self.req._on_request_agreed()
        mails = self._mails(before, model='pb.hiring.requisition', res_id=self.req.id,
                            email_to=self.recruiter.email)
        self.assertEqual(len(mails), 1)
        self.assertEqual(mails.email_to, self.recruiter.email)

    def test_06_a_second_seed_never_overwrites(self):
        row = self._row('mail_template_request_sent_in')
        f = self._f(self.lead)
        f.act('email_save', {'id': row.id, 'lang': 'en_US', 'subject': 'Ours {{role}}',
                             'body': 'Our own words for {{role}}.'})
        f.act('email_save', {'id': row.id, 'lang': 'id_ID', 'subject': 'Milik kami {{role}}',
                             'body': 'Kata-kata kami.'})
        out = seed_staff(self.env)
        self.assertEqual(out['made'], 0)
        self.assertEqual(row._pb_text('en_US')['subject'], 'Ours {{role}}')
        self.assertEqual(row._pb_text('id_ID')['subject'], 'Milik kami {{role}}')
        self.assertEqual(self.Tpl.search_count([('company_id', '=', self.co.id),
                                                ('key', '=', row.key)]), 1)

    def test_07_rec021_not_this_time_in_vietnamese(self):
        self.env['pb.hiring']._seed_p8()
        tpl = self.Tpl.search([('company_id', '=', self.co.id),
                               ('key', '=', 'interview_reject')], limit=1)
        self.assertTrue(tpl)
        f = self._f(self.lead)
        f.act('email_save', {'id': tpl.id, 'lang': 'vi_VN',
                             'subject': 'Về vị trí {{role}} — F3',
                             'body': 'Chào {{name}},\n\nLời từ chối F3 đã sửa.\n\n{{brand}}'})
        with self.assertRaises(AccessError):
            self._f(self.recruiter).act('email_save', {
                'id': tpl.id, 'lang': 'vi_VN', 'subject': 'x', 'body': 'x'})
        app = self.env['hr.applicant'].sudo().create({
            'partner_name': 'DEMO Nguyễn F3', 'email_from': 'demo.nguyen.f3@example.com',
            'company_id': self.co.id, 'pb_requisition_id': self.req.id,
            'job_id': self.req.job_id.id, 'pb_lang': 'vi_VN'})
        before = self._before()
        self.assertTrue(app._pb_tell_candidate('pb_hiring.mail_template_candidate_rejected'))
        mail = self._mails(before, email_to='demo.nguyen.f3@example.com')
        self.assertEqual(len(mail), 1)
        self.assertEqual(mail.subject, 'Về vị trí Territory Manager — F3')
        self.assertIn('Lời từ chối F3 đã sửa', mail.body_html)

    def test_08_no_staff_email_names_the_platform(self):
        f = self._f(self.lead)
        for key in STAFF_KEYS:
            row = self._row(key)
            for lg in LANGS:
                prev = f.get_email_preview(row.id, lg)
                self.assertTrue(prev['ok'], '%s %s: %s' % (key, lg, prev.get('error')))
                words = (prev['subject'] + prev['html']).lower()
                self.assertNotIn('odoo', words, '%s %s' % (key, lg))
                self.assertNotIn('{{', words, '%s %s left a token' % (key, lg))
        for key, en in STAFF_EMAILS.items():
            self.assertNotIn('odoo', (en['subject'] + en['body'] + en['button']).lower())
        # a real one, drawn from a real role, in each language
        for lg, user in (('en_US', self.lead), ('vi_VN', self.recruiter), ('id_ID', self.hr)):
            user.sudo().write({'lang': lg})
            before = self._before()
            _mail(self.req, 'pb_hiring.mail_template_request_sent_in', user.email)
            mail = self._mails(before, email_to=user.email)
            self.assertEqual(len(mail), 1, lg)
            self.assertNotIn('odoo', (mail.subject + mail.body_html).lower(), lg)
            self.assertNotIn('{{', mail.body_html, lg)


# =========================================================================
#  19–24: Part C — the carry-over fixes
# =========================================================================
@tagged('post_install', '-at_install', 'rfit_f3')
class TestF3CarryOver(F3Case):

    def test_19_c1_check_file_count_as_a_talent_lead(self):
        app = self.env['hr.applicant'].sudo().create({
            'partner_name': 'DEMO C1 Candidate', 'email_from': 'demo.c1@example.com',
            'company_id': self.co.id, 'pb_requisition_id': self.req.id,
            'job_id': self.req.job_id.id})
        bgv = self.env['pb.hiring.bgv'].sudo().open_for(self.req.id, app.id)
        item = bgv.item_ids[:1] or self.env['pb.hiring.bgv.item'].sudo().create(
            {'bgv_id': bgv.id, 'name': 'C1 line'})
        att = self.env['ir.attachment'].sudo().create({
            'name': 'c1.txt', 'raw': b'c1', 'res_model': 'hr.applicant', 'res_id': app.id})
        item.sudo().write({'attachment_ids': [(4, att.id)]})
        Attachment = type(self.env['ir.attachment'])
        real = Attachment._search

        def refuse(model, *args, **kwargs):
            # what a field-access rule on the candidate does to a talent lead
            if not model.env.su:
                raise AccessError('not enough rights to access the field company_id on Applicant')
            return real(model, *args, **kwargs)

        Hiring = self.env['pb.hiring'].with_user(self.lead).with_company(self.co)
        # nothing in memory: the files must be READ, as somebody, to be counted
        self.env.invalidate_all()
        with patch.object(Attachment, '_search', refuse):
            payload = Hiring._bgv_payload(bgv.with_user(self.lead))
        files = {i['id']: i['files'] for i in payload['items']}
        self.assertEqual(files[item.id], 1)
        self.assertTrue(all(isinstance(v, int) for v in files.values()))
        self.assertNotIn('attachment_ids', payload['items'][0], 'only the count leaves')

    def test_20_c2_budget_email_states_the_figures(self):
        cur = self.co.currency_id
        self.req.sudo().write({'budget_cost': 150.0, 'currency_id': cur.id})
        self.req.sudo().write({'budget_status': 'over', 'budget_remaining': 100.0,
                               'budget_over_by': 50.0, 'budget_currency_id': cur.id})
        money = self.env['res.users'].sudo().create({
            'name': 'F3 Money', 'login': 'f3.money@example.com', 'email': 'f3.money@example.com',
            'company_id': self.co.id, 'company_ids': [(6, 0, [self.co.id])],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        self.co.sudo().write({'pb_budget_flag_user_ids': [(6, 0, [money.id, self.hr.id])]})
        money.sudo().write({'lang': 'en_US'})
        before = self._before()
        _mail(self.req, 'pb_hiring.mail_template_budget_flag', money.email)
        mail = self._mails(before, email_to=money.email)
        self.assertEqual(len(mail), 1)
        body = re.sub(r'<[^>]+>', ' ', mail.body_html)
        Hiring = self.env['pb.hiring']
        for amount in (150.0, 100.0, 50.0):
            self.assertIn(Hiring._pb_money(amount, cur, 'en_US'), body)
        self.assertIn('Currency: %s' % cur.name, body)
        self.assertIn('Also told:', body)
        self.assertIn(self.hr.name, body)
        self.assertNotIn('Also told: %s' % money.name, body, 'the reader is not "also told"')
        # two currencies: no difference is worked out across them
        other = self.env['res.currency'].with_context(active_test=False).search(
            [('id', '!=', cur.id)], limit=1)
        self.req.sudo().write({'budget_currency_id': other.id})
        before = self._before()
        _mail(self.req, 'pb_hiring.mail_template_budget_flag', money.email)
        body = re.sub(r'<[^>]+>', ' ', self._mails(before, email_to=money.email).body_html)
        self.assertIn('cannot be worked out', body)
        self.assertIn('%s / %s' % (cur.name, other.name), body)

    def test_21_c3_office_clock_filled_never_overwritten(self):
        from ..models.countries_f2 import fill_office_clocks
        Rule = self.env['pb.hiring.country.rule'].sudo()
        empty = Rule.create({'company_id': self.co.id, 'country_id': self.env.ref('base.vn').id,
                             'recruiter_id': self.recruiter.id})
        empty.write({'tz': False})
        own = Rule.create({'company_id': self.co.id, 'country_id': self.env.ref('base.sg').id,
                           'recruiter_id': self.recruiter.id})
        own.write({'tz': 'Asia/Tokyo'})
        given, _left = fill_office_clocks(self.env)
        self.assertGreaterEqual(given, 1)
        self.assertEqual(empty.tz, 'Asia/Ho_Chi_Minh')
        self.assertEqual(own.tz, 'Asia/Tokyo', 'a set clock was overwritten')
        self.assertEqual(fill_office_clocks(self.env)[0], 0, 'not idempotent')

    def test_22_c4_countries_card_never_jumps(self):
        """C4 is a screen fix (proved in Chrome); this pins the three
        changes so a later edit cannot quietly undo them."""
        root = Path(__file__).resolve().parent.parent / 'static' / 'src'
        xml = (root / 'xml' / 'hiring_f2.xml').read_text()
        self.assertNotIn('!f2Picking(cr, fk)', xml, '(b) the Change word must stay in place')
        self.assertIn("'is-held': f2Picking(cr, fk)", xml)
        js = (root / 'js' / 'hiring_f2.js').read_text()
        self.assertIn('this.f2Patch(row, p.field, shown);', js, '(a) the optimistic patch')
        scss = (root / 'scss' / 'hiring_f2.scss').read_text()
        self.assertIn('.pbhr-f2-row:last-child .pbhr-f2-edit { padding-bottom: 84px; }', scss,
                      '(c) room for the assistant button')
        # the save it waits on answers the line's own words
        rule = self.env['pb.hiring.country.rule'].sudo().create({
            'company_id': self.co.id, 'country_id': self.env.ref('base.vn').id,
            'recruiter_id': self.recruiter.id})
        res = self._f(self.lead).act('country_save', {'id': rule.id, 'field': 'lead',
                                                      'value': self.lead.id})
        self.assertIn('before', res)
        self.assertEqual(rule.ta_lead_id, self.lead)

    def test_24_c6_selection_labels_translated(self):
        from odoo.tools.translate import PoFileReader
        root = Path(__file__).resolve().parent.parent / 'i18n'
        wanted = ['selection__pb_hiring_offer__signoff_state__%s' % k
                  for k in ('none', 'waiting', 'agreed', 'objected')] + \
                 ['selection__pb_hiring_referral__state__later_claim',
                  'selection__pb_hiring_message_template__audience__staff']
        for lang in ('vi_VN', 'id_ID'):
            with open(root / ('%s.po' % lang), 'rb') as fh:
                rows = list(PoFileReader(fh))
            got = {r['imd_name']: r['value'] for r in rows
                   if r['type'] == 'model' and r.get('imd_name')}
            for name in wanted:
                self.assertTrue(got.get(name), '%s has no %s' % (lang, name))
            code = {r['src'] for r in rows if r['type'] == 'code' and r['value']
                    and 'odoo-python' in r['comments']}
            self.assertIn('Nobody can remind %s', code, lang)
            self.assertIn('A panellist cannot be reminded', code, lang)
            for r in rows:
                self.assertNotIn('odoo', (r['value'] or '').lower().replace('odoo-', ''),
                                 '%s: %s' % (lang, r['src'][:40]))


@tagged('post_install', '-at_install', 'rfit_f3')
class TestF3NoEmailPanellist(RfitCase):

    def test_23_c5_lead_told_once_when_nobody_can_remind(self):
        _activate(self.env)
        seed_staff(self.env, companies=self.company)
        self.env['res.users'].sudo().create({
            'name': 'RFIT F3 Lead', 'login': 'rfit.f3.lead.%s' % fields.Datetime.now().timestamp(),
            'email': 'rfit.f3.lead@example.com', 'company_id': self.company.id,
            'company_ids': [(4, self.company.id)],
            'group_ids': [(4, self.env.ref('base.group_user').id),
                          (4, self.env.ref('pb_hiring.group_hiring_manager').id)]})
        ghost = self.env['hr.employee'].create({'name': 'RFIT No Mail', 'company_id': self.company.id})
        interview = self._schedule(panel_employee_ids=[ghost.id])
        row = interview.feedback_ids.filtered(lambda f: f.panel_employee_id == ghost)
        self.assertTrue(row)
        self.assertFalse(row._address())
        leads = row._lead_uids()[:5]
        self.assertTrue(leads, 'the company has a talent lead to tell')
        before = self.env['mail.mail'].sudo().search([]).ids
        self.assertTrue(row._chase(manual=True))
        todos = self.env['mail.activity'].sudo().search([
            ('res_model', '=', 'pb.hiring.interview'), ('res_id', '=', interview.id),
            ('summary', 'ilike', 'Nobody can remind')])
        self.assertEqual(len(todos), len(leads))
        mails = self.env['mail.mail'].sudo().search([
            ('id', 'not in', before), ('model', '=', 'pb.hiring.feedback'),
            ('res_id', '=', row.id)])
        with_email = leads.filtered(lambda u: u.email)
        self.assertEqual(len(mails), len(with_email))
        for mail in mails:
            self.assertIn('RFIT No Mail', mail.subject + mail.body_html)
        self.assertTrue(interview.pb_noemail_told_at)
        # a second reminder round tells nobody again
        before = self.env['mail.mail'].sudo().search([]).ids
        row.sudo().write({'last_reminded_at': fields.Datetime.now() - timedelta(days=2)})
        row._chase()
        self.assertEqual(self.env['mail.activity'].sudo().search_count([
            ('res_model', '=', 'pb.hiring.interview'), ('res_id', '=', interview.id),
            ('summary', 'ilike', 'Nobody can remind')]), len(leads))
        self.assertFalse(self.env['mail.mail'].sudo().search([
            ('id', 'not in', before), ('model', '=', 'pb.hiring.feedback'),
            ('res_id', '=', row.id)]))
        # a panellist WITH an email is never reported
        other = interview.feedback_ids.filtered(lambda f: f.panel_employee_id != ghost)
        self.assertFalse(other)
