"""Run the real import and company-filter methods against in-memory stand-ins."""
import ast
import json
import logging
import unittest
from contextlib import contextmanager
from types import SimpleNamespace as Row
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[3]


def methods(path, names, base=object):
    """Keep the production method bodies, without loading the application."""
    tree = ast.parse((ROOT / path).read_text())
    functions = [fn for cls in tree.body if isinstance(cls, ast.ClassDef)
                 for fn in cls.body if isinstance(fn, ast.FunctionDef) and fn.name in names]
    assert sorted(fn.name for fn in functions) == sorted(names)
    for fn in functions:
        fn.decorator_list = []
    harness = ast.parse('class Harness(Base): pass')
    harness.body[0].body = functions
    scope = dict(Base=base, json=json, _=str, _err=str, UserError=ValueError,
                 _logger=Mock(spec=logging.Logger), pay_period=Row(default_standard_work_days=lambda *a: 20))
    exec(compile(harness, path, 'exec'), scope)
    return scope['Harness']


class Env(dict):
    context = {'journal_id': 999}
    company = Row(id=1)
    companies = [company]


class Records(list):
    @property
    def ids(self):
        return [row.id for row in self]

    def filtered(self, predicate):
        return Records(filter(predicate, self))

    def __ior__(self, record):
        return Records([*self, record])

    def write(self, values):
        for row in self:
            vars(row).update(values)


class Journal:
    def __init__(self, privileged=False):
        self.privileged = privileged

    def has_access(self, operation):
        return False

    def sudo(self):
        return Journal(True)

    def with_context(self, **kw):
        return self

    def search(self, domain, **kw):
        if not self.privileged:
            raise PermissionError('Payroll has no journal access')
        assert ('company_id', '=', 1) in domain
        assert kw['limit'] == 1
        return self.browse([] if ('id', '=', 999) in domain else [7])

    def browse(self, ids):
        return Row(id=ids[0], ids=ids, privileged=self.privileged) if ids else False


class PayrollRecords(Records):
    _fields = {'journal_id'}
    pb_count_sourced = staticmethod(lambda values: 0)

    def __init__(self, env, table):
        super().__init__()
        self.env, self.table = env, table

    def with_context(self, context):
        env = Env(self.env)
        env.context = context
        return PayrollRecords(env, self.table)

    def create(self, vals):
        # Both accounting defaults search as the caller. The slip override
        # also lets a journal in context win over the supplied value.
        if self.table == 'slips' and 'journal_id' in self.env.context:
            vals['journal_id'] = self.env.context['journal_id']
        if 'journal_id' not in vals:
            self.env['account.journal'].search([])
        if self.table == 'runs' and self.env['fail']:
            self.env['seen'].extend(self.env['slips'])
            raise ValueError('forced failure')
        row = Row(id=len(self.env[self.table]) + 1, **vals)
        self.env[self.table].append(row)
        return row


class Base:
    def create(self, vals):
        self.payroll_journal_id = self.env['account.journal'].browse([vals[0]['payroll_journal_id']])
        return self


class Import(unittest.TestCase):
    def setUp(self):
        env = self.env = Env(slips=[], runs=[], fail=False, seen=[])
        Batch = methods('pb_hr_payroll_formula/models/payroll_import_batch.py',
                        ['create', 'action_process', '_get_first_general_journal',
                         '_get_payroll_journal', '_create_payslip'], Base)
        Wizard = methods('pb_import_wizard/models/pb_import_wizard.py',
                         ['create_and_load', 'do_validate', 'do_process'])
        b = self.batch = Batch()
        wizard = self.wizard = Wizard()
        b.env = wizard.env = env
        b.id, b.name, b.state, b.company_id = 1, 'Import', 'draft', env.company
        b.ensure_one = b._log = Mock()
        b.check_access = Mock()
        b.formula_config_id = Row(id=3, structure_id=False, use_proration=False, use_auto_retro=False,
                                  cycle_type='regular', payroll_journal_id=False)
        b.payslip_state, b.create_payslips, b.one_time = 'draft', True, False
        b.payslip_run_id = b.approval_request_id = b.date_from = b.date_to = b.pb_std_work_days = False
        b.with_context = lambda **kw: b
        b._get_latest_contract = lambda emp: Row(id=1)
        b._sync_contract_components = lambda line, contract: contract
        b._pb_advance_kept_out = lambda employee: False
        b._transform_data_to_formula_inputs = lambda *a, **kw: {'BASIC': 18000000}
        for name in ('_stamp_source_ref', '_update_employee_from_raw_data', '_sync_employee_bank_account',
                     '_update_contract_from_raw_data', '_compute_and_create_payslip_lines'):
            setattr(b, name, Mock())
        line = Row(state='draft', employee_id=False, get_raw_data=lambda: {}, get_topup_data=lambda: {})
        b.import_line_ids = Records([line])

        def load():
            b.state = 'loaded'

        def match():
            self.assertEqual(b.state, 'loaded')
            b.state = line.state = 'matched'
            line.employee_id = Row(id=2, name='Test employee')

        def validate():
            self.assertEqual(b.state, 'matched')
            b.state = line.state = 'validated'

        @contextmanager
        def savepoint():
            rows, fields = [len(env[k]) for k in ('slips', 'runs')], [vars(x).copy() for x in (b, line)]
            try:
                yield
            except Exception:
                for key, length in zip(('slips', 'runs'), rows):
                    del env[key][length:]
                for obj, values in zip((b, line), fields):
                    vars(obj).clear()
                    vars(obj).update(values)
                raise

        b.action_load_file, b.action_match_employees, b.action_validate = load, match, validate
        env.cr, env.invalidate_all = Row(savepoint=savepoint), Mock()
        env['hr.payroll.import.batch'] = Row(create=lambda values: b.create([values]), browse=lambda _: b)
        env['hr.formula.config'] = Row(browse=lambda _: b.formula_config_id)
        env['res.company'] = Row(browse=lambda _: env.company)
        env['account.journal'] = Journal()
        env['hr.employee'], env['hr.contract'] = Records(), Records()
        env['hr.payslip'], env['hr.payslip.run'] = PayrollRecords(env, 'slips'), PayrollRecords(env, 'runs')
        wizard.get_summary = lambda _: {'state': b.state}
        self.assertEqual(wizard.create_and_load(dict(name='Test', file_b64='YQ==', formula_config_id=3)),
                         {'state': 'matched', 'error': None})
        self.assertEqual(wizard.do_validate(1), {'state': 'validated', 'error': None})

    def test_both_defaults_are_bypassed_without_granting_access(self):
        for model in ('hr.payslip', 'hr.payslip.run'):
            with self.assertRaises(PermissionError):
                self.env[model].with_context({}).create({})
        self.assertEqual(self.wizard.do_process(1), {'state': 'done', 'error': None})
        slip, = self.env['slips']
        run, = self.env['runs']
        self.assertEqual((slip.journal_id, run.journal_id, slip.payslip_run_id), (7, 7, run.id))
        self.assertFalse(self.batch._get_payroll_journal().privileged)
        self.assertFalse(self.env['account.journal'].privileged)
        self.batch.check_access.assert_called_once_with('create')

    def test_failed_run_creation_undoes_slip_and_restores_validated_batch(self):
        self.env['fail'] = True
        result = self.wizard.do_process(1)
        self.assertIn('forced failure', result['error'])
        self.assertEqual(len(self.env['seen']), 1)
        self.assertEqual((result['state'], self.env['slips'], self.env['runs']), ('validated', [], []))
        self.assertEqual(self.batch.import_line_ids[0].state, 'validated')
        self.env['fail'] = False
        self.assertFalse(self.wizard.do_process(1)['error'])
        self.assertEqual(len(self.env['slips']), 1)

    def test_blocked_application_is_not_a_success(self):
        self.batch.approval_request_id = Row(state='approved', block_reason='Check your file')
        self.batch.action_process = Mock()
        self.assertEqual(self.wizard.do_process(1)['error'], 'Check your file')

    def test_saved_choices_precede_the_restricted_default_lookup(self):
        b = self.batch
        # B1 fix 2 kept saved batch and scheme choices. Only a search for
        # the default journal needs import creation rights in an enabled company.
        b.check_access.reset_mock()
        b.payroll_journal_id = Row(id=999, company_id=Row(id=99))
        b.formula_config_id.payroll_journal_id = Row(id=8)
        self.assertIs(b._get_payroll_journal(), b.payroll_journal_id)
        b.payroll_journal_id = False
        self.assertIs(b._get_payroll_journal(), b.formula_config_id.payroll_journal_id)
        b.check_access.assert_not_called()
        b.formula_config_id.payroll_journal_id = False
        self.assertEqual(b._get_payroll_journal().id, 7)
        b.check_access.assert_called_once_with('create')
        b.check_access.side_effect = PermissionError
        with self.assertRaises(PermissionError):
            b._get_payroll_journal()
        b.check_access.side_effect = None
        b.company_id = Row(id=99)
        with self.assertRaisesRegex(PermissionError, 'Payroll has no journal access'):
            b._get_payroll_journal()


class Awards(unittest.TestCase):
    def test_unassigned_slips_and_company_fallback(self):
        Runs = methods('pb_payruns/models/pb_payruns.py', ['_pbf_base_domain'])
        Feed = methods('pb_comp_ben/models/oneoff_feed.py', ['_run_domain'])
        runs, feed = Runs(), Feed()
        config = Mock()
        config.with_context.return_value = config
        config._search.return_value = [10]
        runs.env = feed.env = Env({
            'pb.payruns': runs, 'hr.payslip.run': Row(_fields={'pb_formula_config_id'}),
            'hr.formula.config': config,
        })
        runs.env.companies = Row(ids=[1])
        domain = feed._run_domain()
        self.assertNotIn(('company_id', '!=', False), runs._pbf_base_domain()[1][2])

        def visible(companies, scheme):
            # Evaluate the run domain using the framework's "not in" rule:
            # a missing company is outside [1] unless explicitly excluded.
            def match(clause):
                field, op, values = clause
                if field == 'pb_formula_config_id':
                    return scheme in values if op == 'in' else scheme == values

                def accepts(company):
                    for field, operator, value in values:
                        item = company if field == 'company_id' else 'draft'
                        if operator == '!=' and item == value:
                            return False
                        if operator == 'not in' and item in value:
                            return False
                        if operator == 'in' and item not in value:
                            return False
                    return True
                return any(map(accepts, companies)) == (op == 'any')

            stack = []
            for term in reversed(domain):
                if term in ('|', '&'):
                    a, b = stack.pop(), stack.pop()
                    stack.append(a or b if term == '|' else a and b)
                else:
                    stack.append(match(term))
            return all(stack)

        for companies in ([], [False], [1], [1, False]):
            self.assertTrue(visible(companies, 10))
        self.assertTrue(visible([False], False))
        for companies in ([1, 2], [False, 2], [1, False, 2]):
            self.assertFalse(visible(companies, 10))
        self.assertFalse(visible([False], 20))


if __name__ == '__main__':
    unittest.main()
