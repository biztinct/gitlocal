"""Payroll imports must not require or grant access to Accounting."""
import base64
from unittest import SkipTest
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..models.payroll_import_approval import apply_context


@tagged('post_install', '-at_install')
class TestImportJournal(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if not cls.env['ir.module.module'].search_count([
                ('name', '=', 'om_hr_payroll_account'), ('state', '=', 'installed')]):
            raise SkipTest('Import journal tests require the payroll accounting extension')
        cls.company, cls.other = cls.env['res.company'].create([
            {'name': 'Import journal payroll'}, {'name': 'Import journal other'},
        ])
        # A lower sequence in the other company must never win the lookup.
        def journal(company, code, sequence):
            return cls.env['account.journal'].with_company(company).create({
                'company_id': company.id, 'name': 'Test ' + code, 'code': code,
                'type': 'general', 'sequence': sequence,
            })

        cls.outside = journal(cls.other, 'OUT', -30)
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

    def test_chosen_journal_can_belong_to_another_company(self):
        batch = self.Batch.create(dict(self.vals, payroll_journal_id=self.outside.id))
        self.assertEqual(batch._get_payroll_journal().id, self.outside.id)
        self.scheme.payroll_journal_id = self.outside
        batch.payroll_journal_id = False
        self.assertEqual(batch._get_payroll_journal().id, self.outside.id)
        self.assertFalse(batch.env['account.journal'].has_access('read'))

    def _operator(self, login, *groups):
        return self.env['res.users'].with_context(no_reset_password=True).create({
            'name': login, 'login': login, 'company_id': self.company.id,
            'company_ids': [Command.set((self.company | self.other).ids)],
            'group_ids': [Command.set(self.payroll.group_ids.ids + [self.env.ref(g).id for g in groups])],
        })

    def test_second_operator_can_process_with_only_the_other_company_selected(self):
        employee = self._employee_with_contract()
        # The preparer sees both companies. The processor has only the
        # employee's company selected, not the batch's company.
        self.payroll.write({'company_ids': [Command.link(self.other.id)]})
        batch = self.Batch.with_context(allowed_company_ids=(self.company | self.other).ids).create(dict(
            self.vals, company_id=self.other.id, payroll_journal_id=self.outside.id,
            state='validated', one_time=True, import_line_ids=[Command.create({
                'employee_id': employee.id, 'state': 'validated', 'raw_data_json': '{"BASIC":18000000}',
            })]))
        second = self._operator('journal_processor', 'hr.group_hr_user', 'hr_contract.group_hr_contract_manager')
        batch = batch.with_user(second).with_context(allowed_company_ids=self.company.ids)
        self.assertNotIn(batch.company_id, batch.env.companies)
        self.assertFalse(batch.env['account.journal'].has_access('read'))
        apply_context(batch).action_process()
        self.assertEqual(batch.state, 'done')
        self.assertEqual(batch.created_payslip_ids.employee_id.id, employee.id)
        self.assertEqual(batch.created_payslip_ids.journal_id.id, self.outside.id)
        self.assertEqual(batch.payslip_run_id.journal_id.id, self.outside.id)

    def _archive_general_journals(self):
        self.env['account.journal'].with_company(self.company).search([
            ('company_id', '=', self.company.id), ('type', '=', 'general'),
        ]).write({'active': False})

    def test_accounting_user_keeps_lookup_and_default_creation(self):
        accountant = self._operator('journal_accountant', 'account.group_account_manager')
        batch = self.Batch.with_user(accountant).create(dict(self.vals))
        self.assertTrue(batch.env['account.journal'].has_access('read'))
        batch.payroll_journal_id = False
        self.assertEqual(batch._get_payroll_journal().id, self.expected.id)
        self._archive_general_journals()
        journal_id = batch._get_payroll_journal().id
        self.assertEqual(batch.payroll_journal_id.id, journal_id)
        self.assertEqual(batch.payroll_journal_id.create_uid.id, accountant.id)
        self.assertEqual(batch.payroll_journal_id.company_id.id, self.company.id)

    def test_missing_journal_stops_before_processing_any_row(self):
        self._archive_general_journals()
        batch = self.Batch.with_context(lang='en_US').create(dict(
            self.vals, state='validated', create_payslips=True,
            import_line_ids=[Command.create({'state': 'validated'}) for _ in range(2)]))
        self.assertFalse(batch.payroll_journal_id)
        with self.assertRaisesRegex(UserError, 'Ask your payroll manager to choose a payroll journal'):
            apply_context(batch).action_process()
        self.assertEqual(batch.state, 'validated')
        self.assertEqual(batch.import_line_ids.mapped('state'), ['validated', 'validated'])
        self.assertFalse(batch.created_payslip_ids)
        self.assertFalse(batch.payslip_run_id)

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

    def _employee_with_contract(self):
        env = self.env['hr.employee'].with_company(self.company).env
        employee = env['hr.employee'].create({
            'name': 'Test Employee', 'barcode': 'IJ001', 'company_id': self.company.id,
        })
        env['hr.contract'].create({
            'name': 'Test monthly contract', 'employee_id': employee.id,
            'company_id': self.company.id, 'date_start': '2026-01-01',
            'state': 'open', 'wage': 18000000,
            'resource_calendar_id': self.company.resource_calendar_id.id,
        })
        env['hr.formula.rule'].create({
            'name': 'Basic pay', 'config_id': self.scheme.id, 'code': 'BASIC',
            'column_type': 'input', 'data_source': 'manual', 'net_role': 'earning',
        })
        return employee

    def _validated_upload(self):
        if 'pb.import.wizard' not in self.env:
            self.skipTest('The guided import module is optional')
        employee = self._employee_with_contract()
        env = self.env['hr.employee'].with_company(self.company).env
        env['hr.payroll.import.batch']._approval_seed_default(self.company)
        env['biz.approval.seed'].set_no_approval_needed(self.company, 'loads')
        self.payroll.write({'group_ids': [Command.link(self.env.ref(group).id) for group in
                                         ('hr.group_hr_user', 'hr_contract.group_hr_contract_manager')]})
        wizard = self.Batch.env['pb.import.wizard']
        self.assertFalse(wizard.env.su)
        self.assertFalse(wizard.env['account.journal'].has_access('read'))
        self.assertFalse(wizard.env['account.move'].has_access('read'))
        loaded = wizard.create_and_load(dict(
            self.vals, file_name='pay.csv', file_b64=base64.b64encode(
                b'Employee Code,Employee Name,BASIC\r\nIJ001,Test Employee,18000000'
            ).decode('ascii')))
        self.assertFalse(loaded['error'])
        self.assertEqual(loaded['matched'], 1)
        result = wizard.do_validate(loaded['batch_id'])
        self.assertFalse(result['error'])
        self.assertEqual(result['state'], 'validated')
        return wizard, self.Batch.browse(loaded['batch_id']), employee

    def test_guided_upload_through_run_without_accounting(self):
        wizard, batch, employee = self._validated_upload()
        result = wizard.with_context(journal_id=self.alternate.id).do_process(batch.id)
        self.assertFalse(result['error'])
        self.assertEqual(result['state'], 'done')
        self.assertEqual(result['created_payslips'], 1)
        run = batch.payslip_run_id
        self.assertTrue(run)
        self.assertEqual(run.slip_ids, batch.created_payslip_ids)
        self.assertEqual(run.slip_ids.employee_id.id, employee.id)
        for record in (run, run.slip_ids):
            self.assertEqual(record.journal_id.id, self.expected.id)
            with self.assertRaises(AccessError):
                record.journal_id.read(['name'])
        self.assertFalse(wizard.env['account.move'].has_access('read'))

    def _fail_run_creation(self, direct):
        wizard, batch, employee = self._validated_upload()
        if direct:
            wizard = apply_context(wizard)
        created = []
        slips = self.env['hr.payslip'].sudo()

        def fail_after_slip(model, vals):
            created.extend(slips.search([('employee_id', '=', employee.id)]).ids)
            raise UserError('Forced failure at run creation')

        with patch.object(type(self.env['hr.payslip.run']), 'create', fail_after_slip):
            result = wizard.do_process(batch.id)
        self.assertEqual(len(created), 1, 'Failure must occur after a slip was saved')
        self.assertFalse(slips.browse(created).exists())
        self.assertTrue(result['error'])
        self.assertEqual(result['state'], 'validated')
        self.assertFalse(result['created_payslips'])
        self.assertFalse(result['payslip_run_id'])
        self.assertFalse(batch.import_line_ids.payslip_id)
        self.assertEqual(batch.import_line_ids.state, 'validated')

    def test_failed_immediate_approval_leaves_no_slips(self):
        self._fail_run_creation(direct=False)

    def test_failed_direct_processing_leaves_no_slips(self):
        self._fail_run_creation(direct=True)
