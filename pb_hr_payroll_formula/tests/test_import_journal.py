"""Payroll imports must not require or grant access to Accounting."""
import base64

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestImportJournal(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company, cls.other = cls.env['res.company'].create([
            {'name': 'Import journal payroll'}, {'name': 'Import journal other'},
        ])
        # A lower sequence in the other company must never win the lookup.
        def journal(company, code, sequence):
            return cls.env['account.journal'].with_company(company).create({
                'company_id': company.id, 'name': 'Test ' + code, 'code': code,
                'type': 'general', 'sequence': sequence,
            })

        journal(cls.other, 'OUT', -30)
        cls.expected = journal(cls.company, 'PAY', -20)
        cls.alternate = journal(cls.company, 'ALT', -10)
        cls.scheme = cls.env['hr.formula.config'].with_company(cls.company).create({
            'name': 'Import journal scheme', 'country_code': 'VN',
            'company_id': cls.company.id, 'payroll_journal_id': False,
        })
        cls.payroll = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Payroll without accounting', 'login': 'import_journal_payroll',
            'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)],
            'group_ids': [Command.set([cls.env.ref(xmlid).id for xmlid in (
                'base.group_user', 'om_hr_payroll.group_hr_payroll_manager',
                'pb_hr_payroll_formula.group_formula_manager',
            )])],
        })
        cls.Batch = cls.env['hr.payroll.import.batch'].with_user(cls.payroll).with_context(
            allowed_company_ids=cls.company.ids)
        cls.vals = {
            'name': 'Payroll upload', 'formula_config_id': cls.scheme.id,
            'source_type': 'excel', 'date_from': '2026-12-01', 'date_to': '2026-12-31',
        }

    def test_batch_fallback_is_a_read_only_lookup(self):
        journals = self.Batch.env['account.journal']
        self.assertFalse(journals.env.su)
        self.assertTrue(self.Batch.has_access('create'))
        for group in ('account.group_account_manager', 'account.group_account_invoice',
                      'account.group_account_readonly', 'hr_expense.group_hr_expense_team_approver'):
            if self.env.ref(group, raise_if_not_found=False):
                self.assertFalse(journals.env.user.has_group(group))
        with self.assertRaises(AccessError):
            journals.search([], limit=1)
        default = self.Batch._get_first_general_journal(
            self.Batch.env.company, for_batch_create=True)
        self.assertFalse(default.env.su)
        self.assertEqual(default.id, self.expected.id)
        batch = self.Batch.create(dict(self.vals))
        self.assertEqual(batch.create_uid.id, self.payroll.id)
        self.assertEqual(batch.company_id.id, self.company.id)
        self.assertEqual(batch.payroll_journal_id.id, self.expected.id)
        self.assertFalse(batch.payroll_journal_id.env.su)
        with self.assertRaises(AccessError):
            batch.payroll_journal_id.read(['name'])
        for operation in ('read', 'write', 'create', 'unlink'):
            self.assertFalse(journals.has_access(operation))

    def test_no_privileged_onchange_or_other_company(self):
        with self.assertRaises(AccessError):
            self.Batch._get_first_general_journal(self.Batch.env.company)
        with self.assertRaises(AccessError):
            self.Batch.create(dict(self.vals, company_id=self.other.id))
        with self.assertRaises(AccessError):
            self.Batch.with_context(default_company_id=self.other.id).create(dict(self.vals))

    def test_formula_reader_cannot_resolve_the_default_or_create_a_batch(self):
        reader = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Formula reader', 'login': 'import_journal_reader',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set([self.env.ref('base.group_user').id,
                                       self.env.ref('pb_hr_payroll_formula.group_formula_user').id])],
        })
        batches = self.Batch.with_user(reader)
        with self.assertRaises(AccessError):
            batches._get_first_general_journal(batches.env.company, for_batch_create=True)
        with self.assertRaises(AccessError):
            batches.create(dict(self.vals))

    def test_explicit_and_scheme_journals_keep_priority(self):
        self.scheme.payroll_journal_id = self.alternate
        configured = self.Batch.create(dict(self.vals))
        self.assertEqual(configured.payroll_journal_id.id, self.alternate.id)
        explicit = self.Batch.create(dict(self.vals, payroll_journal_id=self.expected.id))
        self.assertEqual(explicit.payroll_journal_id.id, self.expected.id)

    def test_guided_csv_upload_without_accounting(self):
        if 'pb.import.wizard' not in self.env:
            self.skipTest('The guided import module is optional')
        result = self.Batch.env['pb.import.wizard'].create_and_load(dict(
            self.vals, file_name='pay.csv', file_b64=base64.b64encode(
                b'Employee Code,Employee Name,BASIC\r\nIJ001,Test Employee,18000000'
            ).decode('ascii')))
        self.assertFalse(result['error'])
        self.assertEqual(result['total_lines'], 1)
        self.assertFalse(result['created_payslips'])
        self.assertFalse(result['created_employees'])
        self.assertFalse(any('journal' in key for key in result))
        batch = self.Batch.browse(result['batch_id'])
        self.assertEqual(batch.payroll_journal_id.id, self.expected.id)
        self.assertEqual(batch.create_uid.id, self.payroll.id)
