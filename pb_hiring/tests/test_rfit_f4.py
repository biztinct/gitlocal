# -*- coding: utf-8 -*-
"""RFIT F4 — the defects the four-country walk found (tests 1-4).

1. A role's three moments (named at creation, sent in, opened) each mailed
   the recruiter "a role is yours to recruit" and the talent lead "a new role
   for your team to fill": the lead had the same email three times per role,
   the recruiter twice. Now each person is told once per role; "not approved"
   forgets the lead, so a request sent in again tells them again (RF-D5).
2. "A new role for your team" and "<role> is filled" were English-only
   templates outside the staff catalogue (REC-032): a Vietnamese or Bahasa
   reader got English. Both are catalogue rows now, in the reader's language.

Fixture: F3's `F3Case` (P3Case's company with the approval route, a
recruiter, a talent lead, the staff catalogue seeded, hiring emails on).
Mails stay in the queue; nothing leaves the box.
"""

from odoo.tests import tagged

from ..models.staff_i18n_f3 import STAFF_I18N, STAFF_KEYS
from .test_rfit_f3 import F3Case

NEW_KEYS = ('mail_template_requisition_recruiter_manager', 'mail_template_requisition_filled')


@tagged('post_install', '-at_install', 'rfit_f4')
class TestF4ToldOnce(F3Case):

    def _to(self, before, req, user):
        return self._mails(before, model='pb.hiring.requisition', res_id=req.id,
                           email_to=user.email)

    def test_01_recruiter_and_lead_hear_once_per_role(self):
        self.env['pb.hiring.country.rule'].sudo().create({
            'company_id': self.co.id, 'country_id': self.country.id,
            'recruiter_id': self.recruiter.id, 'ta_lead_id': self.lead.id})
        self.recruiter.sudo().write({'lang': 'vi_VN'})
        self.lead.sudo().write({'lang': 'en_US'})
        before = self._before()
        req = self._complete(self._role(title='F4 Told Role'))       # named at creation
        self.assertEqual(req.recruiter_id, self.recruiter)
        req._ask(self.manager)
        req.with_user(self.boss_user).sudo()._request_send_in(by_employee=self.manager)
        self.assertTrue(req.handed_on)
        req._open_for_candidates()                                   # opened
        yours = self._to(before, req, self.recruiter).filtered(
            lambda m: 'được giao cho bạn tuyển dụng' in (m.subject or ''))
        self.assertEqual(len(yours), 1, 'the recruiter is told the role is theirs once')
        new_role = self._to(before, req, self.lead).filtered(
            lambda m: (m.subject or '').startswith('A new role for your team to fill'))
        self.assertEqual(len(new_role), 1, 'the talent lead is told once, not three times')
        self.assertEqual(new_role.subject, 'A new role for your team to fill: F4 Told Role')
        # the to-do at send-in is unchanged (RF-D5)
        todos = self.env['mail.activity'].sudo().search_count([
            ('res_model', '=', 'pb.hiring.requisition'), ('res_id', '=', req.id),
            ('user_id', '=', self.lead.id), ('summary', 'like', 'New hiring request')])
        self.assertEqual(todos, 1)
        # "not approved", then sent in again: the lead hears again
        req._on_request_declined()
        self.assertFalse(req._pb_was_told('l', self.lead))
        self.assertTrue(req._pb_was_told('r', self.recruiter), 'the recruiter is not re-told')
        req.sudo().write({'handed_on': False})
        req._hand_to_country_team()
        again = self._to(before, req, self.lead).filtered(
            lambda m: (m.subject or '').startswith('A new role for your team to fill'))
        self.assertEqual(len(again), 2, 'a request sent in again tells the lead again')

    def test_02_the_two_notices_are_catalogue_rows_in_three_languages(self):
        for key in NEW_KEYS:
            self.assertIn(key, STAFF_KEYS)
            self.assertEqual(set(STAFF_I18N[key]), {'vi_VN', 'id_ID'})
            row = self._row(key)
            self.assertTrue(row, key)
            self.assertEqual(row.audience, 'staff')
        rows = self._f(self.lead).get_emails()['staff']
        self.assertTrue({r['id'] for r in rows} >= {self._row(k).id for k in NEW_KEYS},
                        'both are on the Emails screen for the talent lead to reword')

    def test_03_the_lead_copy_and_filled_go_in_the_readers_language(self):
        self.lead.sudo().write({'lang': 'vi_VN'})
        self.hr.sudo().write({'lang': 'id_ID'})
        req = self.req
        req.sudo().write({'title': 'F4 Filled Role'})
        before = self._before()
        from ..models.requests_p3 import _mail
        _mail(req, 'pb_hiring.mail_template_requisition_recruiter_manager', self.lead.email)
        _mail(req, 'pb_hiring.mail_template_requisition_recruiter_manager', self.hr.email)
        self.assertEqual(self._to(before, req, self.lead).subject,
                         'Vị trí mới cho nhóm của bạn: F4 Filled Role')
        self.assertEqual(self._to(before, req, self.hr).subject,
                         'Posisi baru untuk diisi tim Anda: F4 Filled Role')
        before = self._before()
        self.assertGreaterEqual(req._tell_them_it_is_filled(), 1)
        mail = self._to(before, req, self.lead)
        self.assertEqual(len(mail), 1)
        self.assertEqual(mail.subject, 'Vị trí F4 Filled Role đã tuyển đủ')
        self.assertIn('Số lượng cần tuyển: 1', mail.body_html)
        self.assertNotIn('{{', mail.body_html)
        self.assertNotIn('odoo', (mail.subject + mail.body_html).lower())


@tagged('post_install', '-at_install', 'rfit_f4')
class TestF4Brand(F3Case):
    """REC-005: the talent lead saves the company story; nobody else gains anything."""

    def test_04_the_talent_lead_saves_the_company_story_and_nothing_more(self):
        from odoo.exceptions import AccessError, UserError
        co = self.co.with_user(self.lead)
        co.write({'pb_hiring_why': 'F4: farms that pay on time.', 'pb_hiring_brand': 'F4 Brand'})
        self.assertEqual(self.co.pb_hiring_why, 'F4: farms that pay on time.')
        # any other company field still follows the ordinary rights
        with self.assertRaises(AccessError):
            co.write({'pb_hiring_why': 'x', 'name': 'F4 renamed'})
        # a recruiter and a manager gain nothing
        for user in (self.recruiter, self.boss_user):
            with self.assertRaises(AccessError):
                self.co.with_user(user).write({'pb_hiring_why': 'not theirs'})
        # another company is never written
        other = self.env['res.company'].create({'name': 'F4 Other'})
        with self.assertRaises(AccessError):
            other.with_user(self.lead).write({'pb_hiring_why': 'x'})
        # the approver must work here
        outsider = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'F4 Outsider', 'login': 'f4.outsider@example.com',
            'company_id': other.id, 'company_ids': [(6, 0, [other.id])]})
        with self.assertRaises(UserError):
            co.write({'pb_mr_approver_id': outsider.id})


@tagged('post_install', '-at_install', 'rfit_f4')
class TestF4ExpectedPayCurrency(F3Case):
    """RF38: expected pay is labelled with the currency the candidate answered
    in — never the company's by default, never converted."""

    def test_05_expected_pay_keeps_the_roles_currency_on_a_vnd_company(self):
        Cur = self.env['res.currency'].with_context(active_test=False)
        for code in ('VND', 'INR', 'IDR', 'SGD', 'USD'):
            Cur.search([('name', '=', code)]).write({'active': True})
        self.co.sudo().write({'currency_id': self.env.ref('base.VND').id})
        Applicant = self.env['hr.applicant'].sudo()
        f = self._f(self.recruiter)
        apps = {}
        for code, cur in (('in', 'INR'), ('id', 'IDR'), ('sg', 'SGD')):
            req = self._role(title='F4 Pay %s' % code.upper(), recruiter_id=self.recruiter.id,
                             country_id=self.env.ref('base.%s' % code).id)
            req._open_for_candidates()
            app = Applicant.create({
                'partner_name': 'F4 Pay %s' % code.upper(),
                'email_from': 'f4.pay.%s@example.com' % code, 'job_id': req.job_id.id,
                'company_id': self.co.id, 'pb_requisition_id': req.id,
                'salary_expected': 1000.0})
            money = f.get_candidate(app.id)['money']
            self.assertEqual(money['currency'], cur, code)
            self.assertEqual(money['expected'], 1000.0, 'the number is never converted')
            self.assertEqual(f._pb_expected_currency(app), cur)
            apps[code] = app
        # the currency the form recorded with the answer wins
        apps['sg'].write({'pb_form_answers': {'expected_pay': {'amount': 1000, 'currency': 'USD'}}})
        self.assertEqual(f.get_candidate(apps['sg'].id)['money']['currency'], 'USD')
        # a role with no country: its request currency, else the company's
        none = self._role(title='F4 Pay none', recruiter_id=self.recruiter.id, country_id=False)
        none._open_for_candidates()
        app = Applicant.create({'partner_name': 'F4 Pay none', 'email_from': 'f4.pay.none@example.com',
                                'job_id': none.job_id.id, 'company_id': self.co.id,
                                'pb_requisition_id': none.id, 'salary_expected': 1000.0})
        self.assertEqual(f.get_candidate(app.id)['money']['currency'],
                         (none.currency_id or self.co.currency_id).name)
