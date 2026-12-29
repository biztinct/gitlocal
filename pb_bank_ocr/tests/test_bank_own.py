# -*- coding: utf-8 -*-
"""BANKOWN — a bank change request is read and changed by the person it is
about (and the people who check it), whichever way it is asked for."""
import base64
from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.service.model import get_public_method
from odoo.tests import TransactionCase, tagged

from .test_bank_ocr import _GP, _FakeProvider

_PDF = b'%PDF-1.4 a bank letter for a test'
NUMBER = '998877665544'


@tagged('post_install', '-at_install', 'bankown')
class TestBankOwn(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.env['payroll.ai.config'].search([]).write({'is_active': False})
        cls.Bank = cls.env['pb.bank.change.request']
        portal, user = cls.env.ref('base.group_portal'), cls.env.ref('base.group_user')
        cls.owner = cls._login('owner', portal)
        cls.stranger = cls._login('stranger', portal)
        cls.staff = cls._login('staff', user)
        cls.colleague = cls._login('colleague', user)
        cls.hr = cls._login('hr', cls.env.ref('om_hr_payroll.group_hr_payroll_user')
                            | cls.env.ref('hr.group_hr_user'))
        Emp = cls.env['hr.employee']
        cls.emp = Emp.create({'name': 'Own Person', 'company_id': cls.company.id,
                              'user_id': cls.owner.id})
        cls.emp_stranger = Emp.create({'name': 'Other Person', 'company_id': cls.company.id,
                                       'user_id': cls.stranger.id})
        cls.emp_staff = Emp.create({'name': 'Staff Person', 'company_id': cls.company.id,
                                    'user_id': cls.staff.id})
        cls.emp_nologin = Emp.create({'name': 'No Login', 'company_id': cls.company.id})

    @classmethod
    def _login(cls, key, group):
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'BankOwn %s' % key, 'login': 'bankown.%s@test.invalid' % key,
            'company_id': cls.company.id, 'company_ids': [(6, 0, cls.company.ids)],
            'group_ids': [(6, 0, group.ids)]})

    def _attachment(self, user=None, **vals):
        Att = self.env['ir.attachment']
        return (Att.with_user(user) if user else Att).create(dict({
            'name': 'l.pdf', 'datas': base64.b64encode(_PDF),
            'mimetype': 'application/pdf'}, **vals))

    def _draft(self, emp=None):
        req = self.Bank.sudo().create({
            'employee_id': (emp or self.emp).id, 'attachment_id': self._attachment().id,
            'company_id': self.company.id, 'x_bank_name': 'Vietcombank',
            'x_account_name': 'OWN PERSON', 'x_account_number': NUMBER})
        self.env.flush_all()
        self.env.invalidate_all()
        return req

    def _doors(self, req):
        return {
            'view': lambda: req.pb_portal_view(),
            'update': lambda: req.pb_portal_update({'x_account_number': '111122223333'}),
            'set_format': lambda: req.pb_portal_set_format('AU'),
            'send': lambda: req.pb_portal_send(),
            'withdraw': lambda: req.pb_portal_withdraw(),
        }

    def test_01_a_browser_cannot_call_the_employee_page_methods(self):
        for name in ('pb_portal_start', 'pb_portal_view', 'pb_portal_update',
                     'pb_portal_send', 'pb_portal_withdraw', 'pb_portal_set_format'):
            with self.subTest(name), self.assertRaises(AccessError):
                get_public_method(self.Bank, name)
        for model, name in (('hr.employee', 'pb_bank_store_check'),
                            ('biz.doc.ocr.job', 'run'), ('biz.doc.ocr.job', 'cron_retry')):
            with self.subTest(name), self.assertRaises(AccessError):
                get_public_method(self.env[model], name)
        # what the staff bank screen calls stays open to it
        for name in ('get_queue_data', 'get_request', 'save_fields', 'run_ocr'):
            self.assertTrue(get_public_method(self.env['pb.bank.ocr'], name))

    def test_02_nobody_opens_or_changes_another_persons_request(self):
        req = self._draft()
        for user in (self.stranger, self.colleague, self.hr):
            for name, door in self._doors(req.with_user(user)).items():
                with self.subTest(name, user=user.login), self.assertRaises(AccessError):
                    door()
        self.assertEqual((req.state, req.x_account_number), ('draft', NUMBER))

    def test_03_a_request_of_a_person_without_a_login_belongs_to_nobody(self):
        req = self._draft(self.emp_nologin)
        for user in (self.stranger, self.colleague):
            with self.assertRaises(AccessError):
                req.with_user(user).pb_portal_view()

    def test_04_the_person_still_uses_their_own(self):
        req = self._draft()
        for mine in (req.with_user(self.owner), req.with_user(self.owner).sudo()):
            self.assertEqual(mine.pb_portal_view()['number'], NUMBER)
        mine = req.with_user(self.owner)
        mine.pb_portal_update({'x_account_number': '123456789012'})
        self.assertEqual(req.x_account_number, '123456789012')
        mine.pb_portal_send()
        self.assertEqual(req.state, 'hr_review')
        self.assertTrue(mine.pb_portal_withdraw())
        self.assertEqual(req.state, 'draft')

    def test_05_the_ordinary_ways_in_stay_closed_too(self):
        req = self._draft(self.emp_staff)
        theirs = req.with_user(self.colleague)
        with self.assertRaises(AccessError):
            theirs.read(['x_account_number'])
        Desk = self.env['pb.bank.ocr'].with_user(self.colleague)
        for call in (lambda: Desk.get_request(req.id),
                     lambda: Desk.run_ocr(req.id),
                     lambda: Desk.validate(req.id),
                     lambda: Desk.save_fields(req.id, {'x_account_number': '1'}),
                     lambda: Desk.do_action(req.id, 'submit'),
                     lambda: Desk.do_action(req.id, 'refuse')):
            self.env.flush_all()
            self.env.invalidate_all()
            with self.assertRaises(AccessError):
                call()
        self.assertEqual(req.state, 'draft')
        self.assertFalse(self.Bank.with_user(self.colleague).search([('id', '=', req.id)]))

    def test_06_a_reader_job_cannot_be_made_up(self):
        """The retry job runs as superuser and keeps what it read on the job
        row, which its maker may read."""
        req = self._draft()
        Job = self.env['biz.doc.ocr.job'].with_user(self.colleague)
        with self.assertRaises(AccessError):
            Job.create({'res_model': req._name, 'res_id': req.id})
        own = Job.sudo().create({'res_model': req._name, 'res_id': 0, 'state': 'done'})
        self.assertTrue(own.with_user(self.colleague).read(['state']))
        with self.assertRaises(AccessError):
            own.with_user(self.colleague).write({'res_id': req.id, 'state': 'pending'})

    def test_07_only_a_file_the_person_can_open_is_attached(self):
        secret = self._attachment(res_model='hr.employee', res_id=self.emp_stranger.id)
        self.env.flush_all()
        self.env.invalidate_all()
        Mine = self.Bank.with_user(self.staff)
        with self.assertRaises(AccessError):
            Mine.create({'employee_id': self.emp_staff.id, 'attachment_id': secret.id})
        with self.assertRaises(AccessError):
            Mine.with_context(default_attachment_id=secret.id).create(
                {'employee_id': self.emp_staff.id})
        own = Mine.create({'employee_id': self.emp_staff.id,
                           'attachment_id': self._attachment(self.staff).id})
        with self.assertRaises(AccessError):
            own.write({'attachment_id': secret.id})

    def test_08_the_staff_screen_still_reads_a_document(self):
        self.env['payroll.ai.config'].create({
            'provider_type': 'openai', 'purpose': 'doc_ocr', 'api_key': 'x',
            'is_active': True, 'company_id': self.company.id})
        raw = ('{"fields": {"x_account_number": {"value": "123456789012", "confidence": 0.9}}}')
        Desk = self.env['pb.bank.ocr']
        rid = Desk.with_user(self.staff).create_from_upload({
            'name': 'l.pdf', 'mime': 'application/pdf',
            'data': base64.b64encode(_PDF).decode()})
        self.env.flush_all()
        self.env.invalidate_all()
        with patch(_GP, return_value=_FakeProvider(raw=raw)):
            out = Desk.with_user(self.hr).run_ocr(rid)
        self.assertEqual(out['ocr_state'], 'done')
        self.assertEqual(out['fields']['x_account_number']['value'], '123456789012')
        job = self.env['biz.doc.ocr.job'].search([('res_id', '=', rid)], limit=1)
        self.assertEqual(job.create_uid, self.hr)

    def test_09_system_values_are_not_sent_as_defaults(self):
        rec = self.Bank.with_user(self.staff).with_context(
            default_pb_origin='import', default_pb_import_key='batch,1',
            default_name_match_band='green', default_duplicate_ack=True,
            default_state='approved').create({
                'employee_id': self.emp_staff.id,
                'attachment_id': self._attachment(self.staff).id})
        self.assertEqual((rec.pb_origin, rec.state), ('staff', 'draft'))
        self.assertFalse(rec.pb_import_key or rec.name_match_band or rec.duplicate_ack)
        with self.assertRaises(AccessError):
            rec.write({'pb_import_key': 'batch,1'})

    def test_10_a_person_asked_to_decide_reads_but_never_scans(self):
        req = self._draft()
        req.write({'seat_user_ids': [(4, self.colleague.id)]})
        self.env.flush_all()
        self.env.invalidate_all()
        theirs = req.with_user(self.colleague)
        self.assertEqual(theirs.x_account_number, NUMBER)
        before = self.env['biz.doc.ocr.job'].search_count([])
        with patch.object(type(self.env['biz.doc.ocr.job']), 'run') as run, \
                self.assertRaises(AccessError):
            theirs.action_run_ocr()
        run.assert_not_called()
        self.assertEqual(self.env['biz.doc.ocr.job'].search_count([]), before)

    def test_11_no_login_changes_a_bank_account_on_its_own_user(self):
        partner = self.env['res.partner'].create({'name': 'Own Person'})
        account = self.env['res.partner.bank'].create(
            {'acc_number': '5550001112', 'partner_id': partner.id})
        self.emp.bank_account_ids = [(4, account.id)]
        loose = self._login('loose', self.env.ref('base.group_user'))
        loose_portal = self._login('looseportal', self.env.ref('base.group_portal'))
        for user in (loose, loose_portal, self.staff, self.stranger, self.owner):
            self.env.flush_all()
            self.env.invalidate_all()
            with self.subTest(user=user.login), self.assertRaises(AccessError):
                user.with_user(user).write({'employee_bank_account_ids': [
                    (1, account.id, {'acc_number': '6660001112'})]})
        self.env.invalidate_all()
        self.assertEqual(account.acc_number, '5550001112')
        # the rest of their own details stays theirs to change
        loose.with_user(loose).write({'tz': 'Asia/Ho_Chi_Minh'})

    def test_12_history_stays_inside_the_company(self):
        other = self.env['res.company'].create({'name': 'BankOwn Other'})
        far = self.env['hr.employee'].create({'name': 'Far Person', 'company_id': other.id})
        History = self.env['pb.employee.bank.history']
        # stamped with the reader's company, as an approved change can be
        rows = History.create([{'employee_id': e.id, 'new_account_number': NUMBER,
                                'company_id': self.company.id} for e in (far, self.emp)])
        seen = History.with_user(self.hr).search([('id', 'in', rows.ids)])
        self.assertEqual(seen.employee_id.ids, self.emp.ids)

    def test_13_the_company_is_the_employees(self):
        other = self.env['res.company'].create({'name': 'BankOwn Second'})
        self.staff.write({'company_ids': [(4, other.id)]})
        Mine = self.Bank.with_user(self.staff).with_context(
            allowed_company_ids=[other.id, self.company.id])
        file = self._attachment(self.staff)
        for ctx, vals in (({}, {}), ({}, {'company_id': other.id}),
                          ({'default_company_id': other.id}, {})):
            rec = Mine.with_context(**ctx).create(dict(
                vals, employee_id=self.emp_staff.id, attachment_id=file.id))
            self.assertEqual(rec.company_id, self.company)
        with self.assertRaises(AccessError):
            rec.write({'company_id': other.id})

    def test_14_a_watching_manager_sees_the_last_four_digits(self):
        req = self._draft()
        req.cur_account_number = '123400007777'

        def number(user):
            rows = req.with_user(user).sudo()._approval_detail(None)['rows']
            return next(r['cells'] for r in rows if NUMBER[-4:] in r['cells'][1])
        self.assertEqual(number(self.colleague), ['•••• 7777', '•••• 5544'])
        for user in (self.hr, self.owner):
            self.assertEqual(number(user), ['123400007777', NUMBER])
        req.write({'seat_user_ids': [(4, self.colleague.id)]})
        self.assertEqual(number(self.colleague), ['123400007777', NUMBER])

    def test_15_saved_defaults_do_not_set_system_values(self):
        Default = self.env['ir.default'].with_user(self.staff)
        for name, value in (('pb_origin', 'import'), ('pb_import_key', 'batch,1'),
                            ('name_match_band', 'green'), ('v_format_ok', True),
                            ('state', 'approved'), ('duplicate_ack', True)):
            Default.set('pb.bank.change.request', name, value, user_id=True)
        rec = self.Bank.with_user(self.staff).create({
            'employee_id': self.emp_staff.id,
            'attachment_id': self._attachment(self.staff).id})
        self.assertEqual((rec.pb_origin, rec.state), ('staff', 'draft'))
        self.assertEqual(rec.proposed_by_id, self.staff)
        self.assertFalse(rec.pb_import_key or rec.name_match_band
                         or rec.v_format_ok or rec.duplicate_ack)

    def test_16_the_company_follows_an_employee_named_as_a_default(self):
        other = self.env['res.company'].create({'name': 'BankOwn Third'})
        self.staff.write({'company_ids': [(4, other.id)]})
        rec = self.Bank.with_user(self.staff).with_company(other).with_context(
            allowed_company_ids=[other.id, self.company.id],
            default_employee_id=self.emp_staff.id).create({
                'attachment_id': self._attachment(self.staff).id})
        self.assertEqual(rec.company_id, self.company)

    def test_17_an_own_record_change_carries_no_change_to_another_person(self):
        loose = self._login('loose2', self.env.ref('base.group_user'))
        loose_portal = self._login('looseportal2', self.env.ref('base.group_portal'))
        self.emp.vietnam_bank_account_number = NUMBER
        for user in (loose, loose_portal, self.staff):
            self.env.flush_all()
            self.env.invalidate_all()
            with self.subTest(user=user.login), self.assertRaises(AccessError):
                user.with_user(user).write({'category_ids': [(0, 0, {
                    'name': 'x', 'employee_ids': [
                        (1, self.emp.id, {'vietnam_bank_account_number': '999'})]})]})
            self.assertEqual(self.emp.vietnam_bank_account_number, NUMBER)
