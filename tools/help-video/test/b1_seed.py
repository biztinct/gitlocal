"""Exercise the seed helpers offline, without importing the shell entry point."""
import ast
import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace as Row
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'pb_hr_payroll_formula'))
from formula_engine import FormulaConverter, FormulaEvaluator, FormulaValidator


def helpers():
    path = ROOT / 'tools/help-video/seed/seed.py'
    tree = ast.parse(path.read_text())
    tree.body = [node for node in tree.body if (
        isinstance(node, ast.FunctionDef) and (node.name.startswith('b1_') or node.name == 'expect')
        or isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') in ('EARNINGS', 'GROSS', 'LINES'))]
    scope = {'json': json}
    exec(compile(tree, str(path), 'exec'), scope)
    return scope


class Rows(list):
    def mapped(self, name):
        return [getattr(row, name) for row in self]


class Seed(unittest.TestCase):
    def setUp(self):
        self.seed = helpers()

    def test_draft_copy_and_pay(self):
        for language, label in [('en', 'Bonus'), ('vi', 'Thưởng')]:
            lines = self.seed['LINES']
            original = Rows(Row(id=i + 1, code=code, column_letter=chr(65 + i)) for i, (code, *_) in enumerate(lines))
            original[3].excel_formula = '=A5+B5+C5'
            original[8].excel_formula = '=D5-E5-F5-G5-H5'
            rules = deepcopy(original)
            draft = Row(id=22, state='draft', rule_ids=rules)
            draft.action_validate = lambda: setattr(draft, 'state', 'validated')
            source = Row(id=11, state='active', copy=Mock(return_value=draft))

            def create(vals):
                self.assertEqual((vals['config_id'], draft.state, vals['column_type']), (22, 'draft', 'input'))
                rules.append(Row(id=len(rules) + 1, **vals, column_letter=chr(65 + len(rules))))
                return rules[-1]

            def find(model, **key):
                if model == 'category':
                    return Row(id=1)
                self.assertEqual(key['config_id'], draft.id)
                return next(r for r in rules if r.code == key['code'])

            db = Mock()
            db.company.id = 1
            def set_loan_item(config_id, rule_id):
                self.assertEqual((config_id, draft.state), (22, 'draft'))
                draft.pb_loan_rule_id = next(rule for rule in rules if rule.id == rule_id)
                return {'ok': True}
            draft._pb_loan_rule = lambda: draft.pb_loan_rule_id
            models = {'pb.loans': Row(set_loan_item=set_loan_item),
                      'pb.oneoff.feed': Row(_incentive_code=lambda: 'INCENTV',
                                            _code_rule=lambda cfg, code: find(None, config_id=cfg.id, code=code)),
                      'hr.salary.rule.category': 'category', 'hr.salary.rule': 'salary',
                      'hr.formula.rule': Row(create=create)}
            db.__getitem__ = Mock(side_effect=models.__getitem__)
            self.seed.update(SCREEN=language, find=find, ensure=Mock(return_value=Row(id=2)))
            self.seed['b1_build_draft'](db, source, {'code': 'HV_SUNRISE_B1'}, 'Sunrise')
            self.assertEqual(source.copy.call_args.args[0]['state'], 'draft')
            self.assertEqual((original[3].excel_formula, original[8].excel_formula), ('=A5+B5+C5', '=D5-E5-F5-G5-H5'))
            self.assertEqual((rules[9].name, draft.pb_loan_rule_id.code), (label, 'LOAN'))
            mapping = {r.column_letter: r.code for r in rules}
            for bonus, loan, net in [(0, 0, 16718500), (500000, 0, 17218500), (0, 1000000, 15718500)]:
                values = {code: abs(amount) for code, _, _, amount in lines}
                values.update(INCENTV=bonus, LOAN=loan)
                for rule in (rules[3], rules[8]):
                    self.assertTrue(FormulaValidator().validate_formula(rule.excel_formula, mapping)[0])
                    expression = FormulaConverter(mapping).convert(rule.excel_formula)
                    values[rule.code] = FormulaEvaluator().evaluate_single(expression, values)
                self.assertEqual((values['BASIC'], values['GROSS'], values['NET']), (18000000, 19030000 + bonus, net))
            draft.state = 'active'
            with self.assertRaisesRegex(ValueError, 'new draft'):
                self.seed['b1_build_draft'](db, source, {}, 'Sunrise')

    def test_only_basic_gross_and_net_change(self):
        previous = {c: n for c, _, _, n in self.seed['b1_previous_lines']()}
        self.assertEqual(previous['NET'], 16218500)
        for code, _, _, amount in self.seed['LINES']:
            delta = 500000 if code in ('BASIC', 'GROSS', 'NET') else 0
            self.assertEqual(amount - previous[code], delta, code)

    def test_retirement_uses_the_approval_once(self):
        db = Mock()
        db.company.id = 1
        db.__getitem__ = Mock(return_value=Mock())
        source = Row(id=10, code='HV_SUNRISE_VN', company_id=db.company, state='active',
                     active=True, with_env=Mock(), _content_hash=lambda: 'same')
        scheme = Row(code='HV_SUNRISE_B1', name='New monthly pay')
        office = Mock()
        proposal = Mock(id=4)
        propose = Mock(return_value=proposal)
        office.__getitem__ = Mock(return_value=Row(propose=propose))
        def approve(*args):
            self.assertEqual(args[-1], [1, 2, 3])
            source.state, source.active = 'archived', False
        self.seed.update(b1_approve=approve, find=lambda model, **kw: (
            Row(id=1 if kw['login'].startswith('hr_lead') else 3) if 'login' in kw
            else Row(id=4, sealed_hash='same')))
        for _ in range(2):
            self.assertEqual(self.seed['b1_retire_original'](db, office, source, scheme, 2), 4)
        propose.assert_called_once_with(source.with_env.return_value, 'archive', note=scheme.name)
        proposal.action_submit.assert_called_once()

    def test_existing_scheme_only_reuses_the_approved_copy(self):
        db = Mock()
        db.company.id = 1
        db.__getitem__ = Mock(side_effect=lambda key: key)
        scheme = Row(id=9, state='active', _content_hash=lambda: 'approved')
        proposal = Row(id=10, sealed_hash='approved')
        self.seed['find'] = lambda model, **key: scheme if model == 'hr.formula.config' else proposal
        source = Mock()
        self.assertEqual(self.seed['b1_scheme'](db, None, source, 3), (scheme, 10))
        proposal.sealed_hash = 'different'
        with self.assertRaisesRegex(ValueError, 'approved monthly terms'):
            self.seed['b1_scheme'](db, None, source, 3)
        source.copy.assert_not_called()

    def test_locked_or_pending_pay_is_never_written(self):
        scheme = Row(id=2, code='HV_SUNRISE_B1')
        slip = Row(state='draft', formula_config_id=scheme, date_from=1, date_to=31,
                   calculation_method='standard', formula_input_values=None)
        def write(data):
            self.assertEqual(data['formula_config_id'], scheme.id)
            vars(slip).update(data, formula_config_id=scheme)
        slip.write = Mock(side_effect=write)
        run = Row(pb_formula_config_id=scheme, date_start=1, date_end=31, slip_ids=[slip])
        for run.state, run.approval_request_id, slip.state in [
                ('done', 4, 'done'), ('approval_pending', 4, 'verify'), ('draft', 4, 'draft'),
                ('draft', False, 'done'), ('draft', False, 'verify')]:
            with self.assertRaises(ValueError):
                self.seed['b1_inputs'](None, None, run, scheme, 3)
        slip.write.assert_not_called()
        slip.state = 'draft'
        for _ in range(2):
            self.seed['b1_inputs'](None, None, run, scheme, 3)
        slip.write.assert_called_once()
        self.assertEqual(json.loads(slip.formula_input_values), dict(BASIC=18000000, LOAN=0, INCENTV=0))

    def test_bank_approval_runs_once(self):
        staff = [Row(vietnam_bank_account_number='example', vietnam_bank_account_name='Employee',
                     vietnam_bank_name='Vietcombank') for _ in range(3)]
        slips = Rows(Row(state='draft') for _ in staff)
        slips.employee_id = staff
        run = Row(id=15, state='draft', pb_formula_config_id=Row(id=22), slip_ids=slips)
        run.action_approval_submit = Mock(side_effect=lambda: setattr(run, 'state', 'approval_pending'))
        office = Mock(uid=1)
        delivery = dict(run={'approved': True, 'bank_ready_net': 50155500}, bank_file={'exists': False, 'fast_lane': True},
                        validation={'eligible': 3, 'excluded_count': 0}, banks=[{'key': 'vietcombank'}])
        office.__getitem__ = Mock(side_effect={
            'hr.payslip.run': Row(browse=lambda rid: run),
            'pb.pay.delivery': Row(get_delivery_data=lambda rid: delivery)}.__getitem__)
        db = Mock()
        db.__getitem__ = Mock(return_value=Row(set_no_approval_needed=lambda *a: Row(id=20)))

        def approve(env, record, maker, reviewers):
            self.assertEqual((record.state, maker, reviewers), ('approval_pending', office.user, [3]))
            record.approval_request_id = Row(id=30, state='applied', submitter_uid=Row(id=1))
            record.state = 'done'
            for slip in record.slip_ids:
                slip.state = 'done'

        self.seed.update(b1_inputs=Mock(), b1_approve=Mock(side_effect=approve))
        for _ in range(2):
            result = self.seed['b1_bank'](db, office, run, 3)
            self.assertEqual(result, dict(bank_route=20, approval=30))
        run.action_approval_submit.assert_called_once()
        self.seed['b1_approve'].assert_called_once()
        self.seed['b1_inputs'].assert_called_once()

    def test_only_assigned_independent_people_can_decide(self):
        hoa = Row(id=1)
        step = Row(key='s1', seat_ids=Row(filtered=lambda f: Row(acting_user_id=Row(ids=[3]))))
        request = Row(id=8, submitter_uid=hoa, maker_uids=[2], subject_uids=[4], lock_revision=7,
                      step_ids=Row(filtered=lambda f: step), invalidate_recordset=Mock(), block_reason='')
        record = Row(approval_request_id=request, invalidate_recordset=Mock())
        engine = Mock()
        db = Mock(return_value={'biz.approval.engine': engine})
        for people in ([1], [2], [4], [3, 3], [5]):
            with self.assertRaises(ValueError):
                self.seed['b1_approve'](db, record, hoa, people)
        db.assert_not_called()
        engine.decide.side_effect = lambda *args: setattr(request, 'state', 'applied')
        self.seed['b1_approve'](db, record, hoa, [3])
        db.assert_called_once_with(user=3, su=False)
        engine.decide.assert_called_once_with(8, 's1', 'approve', 'Sunrise', 7)


if __name__ == '__main__':
    unittest.main()
