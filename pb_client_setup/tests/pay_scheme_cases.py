"""Run python3 -m unittest pay_scheme_cases here. No database or server."""
from io import BytesIO
from pathlib import Path
import sys
from types import ModuleType
import unittest

from openpyxl import Workbook

from pay_fit_cases import noisy, pay_fit, suggest_rule
from pay_reader_cases import load, make_sample, read

scheme = load(Path('pb_client_setup/models/pay_scheme.py'))
scheme.monotonic = pay_fit.monotonic
# Load the product's plain modules without initialising the server package.
root = Path(__file__).resolve().parents[2] / 'pb_hr_payroll_formula'
for part in ('', 'models', 'formula_engine'):
    name = ('sample_engine.' + part).rstrip('.')
    package = ModuleType(name)
    package.__path__ = [str(root / part)]
    sys.modules[name] = package

from sample_engine.models.component_code import build_component_code
from sample_engine.formula_engine.validator import FormulaValidator


def source(case='formulas', month='2026-05'):
    data, name = make_sample(case)
    result = read(data, name)
    assert result['state'] == 'read', result['problems']
    return dict(result, raw=lambda: data, month=month, review=result['review']['columns'])


def prepare(*sources):
    data, rows = scheme.prepare(sources, 0, build_component_code, 'Fixed amount')
    return {i['label']: i for i in data.values()}, rows


class PaySchemeCases(unittest.TestCase):
    def test_newest_typed_bonus_stays_an_input(self):
        for count, expression in [(2, '=B*5%'), (14, '=IF(A="x",0,B*5%)'), (14, '=B*5%')]:
            with self.subTest(count=count, expression=expression):
                months = []
                for month in ('2026-12','2026-10'):
                    cols = [dict(column='B',label='Salary',kind='typed',use='pay'),
                            dict(column='C',label='Bonus',kind='typed',use='pay')]
                    rows = [dict(row=n,key=str(n),values={'B':100*n,'C':5*n}) for n in range(2,16)]
                    if month == '2026-10':
                        cols[1].update(kind='mixed' if count < 14 else 'formula', relative=expression,
                                       formula_rows=list(range(2,count+2)),typed_rows=list(range(count+2,16)))
                    months.append(dict(month=month,columns=cols,review=cols,rows=rows,totals={}))
                items, _ = prepare(*months)
                bonus = scheme.for_month(items,'2026-10')['Bonus']
                self.assertEqual(bonus['state'],'converted')
                self.assertFalse(bonus['changed'] or bonus.get('unavailable') or bonus.get('formula'))
                self.assertFalse(bonus['typed_rows'])

    def test_mostly_pasted_month_ignores_a_leftover_formula(self):
        newer, older = source('pay_check'), source('pay_check','2026-01')
        tax = older['columns'][4]
        tax.update(kind='mixed',formula_rows=[2],typed_rows=list(range(3,14)),relative='=C*9%')
        items, _ = prepare(newer,older)
        item = scheme.for_month(items,'2026-01')['Tax']
        self.assertEqual(item['state'],'converted')
        self.assertEqual(item['typed_months'],['2026-01'])
        self.assertFalse(item['typed_rows'])
        self.assertEqual(item['formula'],items['Tax']['formula'])
        # In the newest month the reviewer decides. Typed-over pay must not
        # silently become an input that always equals itself.
        latest, _ = prepare(older)
        self.assertEqual(latest['Tax']['kind'],'mixed')
        self.assertEqual((latest['Tax']['state'],latest['Tax']['reason']),('needs','minority'))
        self.assertTrue(latest['Tax']['typed_rows'])
        tax.update(formula_rows=list(range(2,8)),typed_rows=list(range(8,14)))
        items, _ = prepare(newer,older)
        self.assertEqual(scheme.for_month(items,'2026-01')['Tax']['state'],'needs')

    def test_rates_require_fractional_values(self):
        for label in ('Hourly rate','Daily rate','Exchange rate','Tax rate','Insurance rate',
                      'Tỷ lệ bảo hiểm','Tarif pajak'):
            for amounts, expected in [([0,.08,1],'percentage'),([.08,30000,1],'currency'),
                                      ([-.1,.08,1],'currency')]:
                with self.subTest(label=label,amounts=amounts):
                    cols = [dict(column='B', label=label, kind='typed', use='pay')]
                    rows = [dict(row=n,key=str(n),values={'B':v}) for n,v in enumerate(amounts,2)]
                    items,_ = prepare(dict(month='2026-12',columns=cols,review=cols,rows=rows,totals={}))
                    scheme.arithmetic_roles(items)
                    self.assertEqual(items[label]['number_format'],expected)
        for amount,expected in [(30000,'currency'),(.25,'percentage')]:
            fixed = dict(label='Meal rate',kind='fixed',value=amount,role='info')
            self.assertEqual(scheme.value_kind(fixed),expected)

    def test_time_headings_and_money_headings(self):
        for label in ('Overtime hours','Overtime hours (150%)','OT 200% hours','Overtime days','Salary days',
                      'Insurance days','Jam lembur','Giờ làm thêm 150%','Ngày công','Jumlah hari'):
            with self.subTest(label=label):
                col = dict(label=label,kind='typed')
                self.assertEqual((scheme.heading_role(label),scheme.value_kind(col)),('info','hours'))
        for label in ('Tiền làm thêm giờ ngày thường','Pay for weekday hours','Jumlah uang makan',
                      'Salary for 26 days','Deduction for unpaid days','Insurance 8%','Overtime 150%'):
            with self.subTest(label=label):
                self.assertEqual(scheme.value_kind(dict(label=label,kind='typed')),'currency')
        self.assertEqual(scheme.value_kind(dict(label='KPI rate',kind='typed',cell_format='percentage',
                                                rate_fraction=False)),'percentage')

    def test_fix_for_an_old_month_leaves_pasted_months_alone(self):
        item = dict(month='2026-12',typed_months=['2026-10'],formula='=C*10%',deps=['C'],bands=None)
        self.assertEqual(scheme.fix_months(item,['2026-08']),{'2026-08'})
        self.assertEqual(scheme.fix_months(item,['2026-12']),{'2026-10','2026-12'})

    def test_unit_headings_keep_the_right_role(self):
        for label in ('Tax rate','Insurance rate','Tỷ lệ bảo hiểm','Tarif pajak','Jam lembur'):
            with self.subTest(label=label):
                self.assertEqual(scheme.heading_role(label),'info')
        self.assertEqual(scheme.value_kind(dict(label='Jam lembur')),'hours')
        self.assertEqual(scheme.heading_role('Deduction for unpaid days'),'deduction')
        self.assertEqual(scheme.heading_role('Salary for 26 days'),'earning')

    def test_money_role_beats_units_unless_the_reviewer_chose_them(self):
        for label in ('Insurance 8%', 'Overtime 150%', 'Overtime rate', 'Lương làm thêm giờ',
                      'Jumlah gaji', 'Jumlah potongan'):
            with self.subTest(label=label):
                self.assertEqual(scheme.value_kind(dict(label=label, number_format='percentage')), 'currency')
                for role in ('earning','deduction','net','employer_cost'):
                    item = dict(label=label, role=role, cell_format='hours')
                    self.assertEqual(scheme.value_kind(item), 'currency')
                    for choice in ('hours','percentage'):
                        self.assertEqual(scheme.value_kind(dict(item,manual_format=choice)),choice)
                self.assertEqual(scheme.value_kind(dict(label=label,role='info',is_sum=True)), 'currency')
        for label, kind in [('Overtime hours','hours'),('Tax rate %','percentage')]:
            self.assertEqual(scheme.heading_role(label),'info')
            self.assertEqual(scheme.value_kind(dict(label=label)),kind)

    def test_money_formats_and_majority_of_person_cells(self):
        for ordinary, odd in [('0','0'),('#,##0','0'),('#,##0','0%')]:
            book = Workbook()
            tab = book.active
            tab.append(['Staff number','Basic pay','Tax','Other','Share'])
            for i in range(2,14):
                tab.append(['P%d' % i, i*100, i*10, i*2, i/100])
                for j in (2,3,4):
                    tab.cell(i,j).number_format = odd if i == 2 else ordinary
                tab.cell(i,5).number_format = '0%' if i < 9 else 'General'
            raw = BytesIO()
            book.save(raw)
            result = read(raw.getvalue(), 'Money.xlsx')
            kinds = {c['label']:scheme.value_kind(c) for c in result['columns']}
            self.assertEqual([kinds[k] for k in ('Basic pay','Tax','Other','Share')],
                             ['currency','currency','currency','percentage'])
        self.assertEqual(scheme.value_kind(dict(label='Tax',number_format='percentage')), 'currency')

    def test_invented_paysheet_through_reader_and_engine_checker(self):
        items, rows = prepare(source())
        self.assertEqual(len(rows), 10)
        self.assertEqual(items['Staff no']['state'], 'detail')
        self.assertEqual(items['Basic']['kind'], 'typed')
        self.assertEqual(items['Meal']['kind'], 'typed')
        self.assertNotIn('value', items['Meal'])
        self.assertEqual(items['Rate']['value'], 0.08)
        self.assertEqual(items['Cap']['value'], 36000)
        expected = {'Insurance': '=MIN(A,K)*L', 'Tax': '=IF(A<20000,0,IF(A<40000,A*10%,A*20%))',
                    'Allowances': '=SUM(B,C)', 'Rounded': '=ROUND(A,-3)', 'Bonus': '=A*L'}
        mapping = {i['letter']: i['code'] for i in items.values() if 'letter' in i}
        for label, formula in expected.items():
            self.assertEqual(items[label]['formula'], formula)
            self.assertEqual(FormulaValidator().validate_formula(formula, mapping), (True, ''))
        for label in ('Rate from table', 'Memo'):
            self.assertEqual(items[label]['state'], 'needs')
            self.assertEqual(items[label]['reason'], 'lookup')

    def test_month_difference_and_manual_rows(self):
        newest, older = source('mixed'), source(month='2026-03')
        older['columns'][5]['relative'] = '=B*0.11'
        items, rows = prepare(newest, older)
        self.assertEqual(len(rows), 20)
        self.assertEqual(items['Insurance']['changed'], ['2026-03'])
        self.assertEqual(items['Insurance']['formula'], '=MIN(A,K)*L')
        self.assertEqual(items['Tax']['typed_rows'], {'2026-05': [4, 7, 12]})
        self.assertEqual(items['Tax']['reason'], 'minority')
        self.assertNotIn('formula', items['Tax'])

    def test_frozen_letters_reordered_columns_and_duplicate_vietnamese_codes(self):
        new, old = source(), source(month='2026-04')
        for d in (new, old):
            for col in d['columns'][2:4]:
                col['label'] = 'Phụ cấp đi lại'
        old['columns'][1]['column'] = old['review'][1]['column'] = 'X'
        for col in old['columns']:
            if col.get('relative') == '=B*FIXED_B1':
                col['relative'] = '=X*FIXED_B1'
        data, _ = scheme.prepare([new, old], 26, build_component_code, 'Fixed')
        codes = [i['code'] for i in data.values() if 'letter' in i]
        self.assertEqual(len(codes), len(set(codes)))
        for code in codes:
            self.assertRegex(code, '^[A-Z][A-Z0-9]{2,11}$')
        self.assertTrue(any(c.startswith('PHUCAP') for c in codes))
        bonus = next(i for i in data.values() if i['label'] == 'Bonus')
        self.assertFalse(bonus['changed'])
        self.assertEqual(bonus['formula'], '=AA*AL')

    def test_unavailable_keys_text_and_cycles(self):
        for expression in ('=B&"x"', '=A[-1]', '=VLOOKUP(B,Tab,2,1)', '=SUM(A:D)', '=Book!F'):
            with self.assertRaises(scheme.NeedsRule):
                scheme.translate(expression, {'B': 'A'}, {})
        d = source()
        d['columns'][4]['relative'] = '=F'
        d['columns'][5]['relative'] = '=E'
        items, _ = prepare(d)
        self.assertEqual(items['Allowances']['reason'], 'cycle')
        self.assertEqual(items['Insurance']['reason'], 'cycle')

    def test_inputs_on_another_sheet(self):
        items, _ = prepare(source('linked_ten'))
        self.assertEqual(items['Amount']['formula'], '=A*E')
        self.assertEqual(items['Hours']['sources'], {'2026-05': 'Work hours!B'})

    def test_arithmetic_roles_and_groups(self):
        items = {k: dict(letter=k, role='info', kind='typed') for k in 'ABCDE'}
        items['A'].update(label='Rate %',number_format='percentage')
        items['C'].update(total='gross', formula='=SUM(A,B)', role='earning')
        items['E'].update(total='net', formula='=C-D', role='net')
        scheme.arithmetic_roles(items)
        self.assertEqual([i['role'] for i in items.values()], ['earning']*2 + ['info', 'deduction', 'net'])
        self.assertEqual(items['A']['number_format'], 'currency')
        self.assertEqual(items['B']['counted_in'], 'C')
        self.assertEqual(scheme.heading_role('Employer cost / Insurance'), 'employer_cost')
        self.assertEqual(scheme.heading_role('Potongan / Lain'), 'deduction')
        self.assertEqual(scheme.heading_role('Phụ cấp / Đi lại'), 'earning')
        self.assertEqual(scheme.heading_role('Other'), 'info')

    def test_only_proven_progressive_lookups(self):
        def table(lower, offset):
            b = Workbook()
            b.active.title = 'Rates'
            b.active.append(['From', 'Rate', 'Less'])
            b.active.append([0, .1, 0])
            b.active.append([lower, .2, offset])
            stream = BytesIO()
            b.save(stream)
            return stream.getvalue()
        expression = '=B*VLOOKUP(B,Rates!$A$2:$C$3,2,TRUE)-VLOOKUP(B,Rates!$A$2:$C$3,3,TRUE)'
        d = source()
        d['columns'][8]['relative'] = expression
        d['raw'] = lambda: table(100, 10)
        items, _ = prepare(d)
        rate = items['Rate from table']
        self.assertTrue(rate['formula'].startswith('=BRACKET('))
        self.assertEqual(rate['bands'], [(0, .1), (100, .2)])
        older = source(month='2026-04')
        older['columns'][8]['relative'] = expression
        older['raw'] = lambda: table(200, 20)
        items, _ = prepare(d, older)
        old = scheme.for_month(items, '2026-04')
        self.assertEqual(old['Rate from table']['bands'], [(0,.1),(200,.2)])
        self.assertEqual(items['Rate from table']['bands'], [(0,.1),(100,.2)])
        for raw in (table(100, 11), table(0, 0), table(-1, 0)):
            with self.assertRaises(scheme.NeedsRule):
                scheme.brackets(expression, raw, {'B': 'A'}, [1, 20])

    def test_number_suggestions_write_only_checked_syntax(self):
        for fn, expected in [(lambda x: 51, '=51'), (lambda x: x, '=A'),
                             (lambda x: x*.08, '=(0.08)*A'),
                             (lambda x: min(x, 36000)*.08, '=(0.08)*MIN(A,36000)'),
                             (lambda x: max(x-14000, 0)*.1, '=(0.1)*MAX(0,A-(14000))')]:
            s = suggest_rule(noisy(fn), 'Y')['suggestion']
            formula = scheme.suggestion_formula(s, {'B': 'A'})
            self.assertEqual(formula, expected)
            self.assertTrue(FormulaValidator().validate_formula(formula, {'A': 'BASICPAY'})[0])
        for mode, name in [('nearest', 'ROUND'), ('down', 'ROUNDDOWN'), ('up', 'ROUNDUP')]:
            s = dict(kind='sum', columns=['x','y'], signs=[1,-1], rounding=dict(mode=mode, unit=100))
            self.assertEqual(scheme.suggestion_formula(s, {'x': 'A', 'y': 'B'}), '='+name+'(A-B,-2)')

    def _proposals(self, months):
        sources = []
        for index, amounts in enumerate(months):
            data = 'Staff number,Basic pay,Tax,Meal\n'
            for n, meal in enumerate(amounts):
                pay = 12500 + (n + 40*index)*2500
                data += f'OW{n},{pay},{pay//10},{meal}\n'
            r = read(data.encode(), 'pay.csv')
            self.assertEqual(r['state'], 'read')
            sources.append(dict(r, month=str(index), review=r['review']['columns']))
        items, rows = scheme.prepare(sources, 0, build_component_code, 'Fixed')
        scheme.suggest(items, rows, pay_fit)
        return {i['label']: i for i in items.values()}

    def test_ten_distinct_people_in_one_month_for_every_suggestion(self):
        for sizes in ((1,), (2,), (9,), (6, 6), (9, 9, 9, 9)):
            items = self._proposals([[5137]*n for n in sizes])
            self.assertEqual(items['Meal']['too_few'], max(sizes))
            self.assertEqual(items['Meal']['kind'], 'typed')
            self.assertNotIn('5137', str(items))
            self.assertFalse(any('suggestion' in i for i in items.values()))

    def test_shared_amount_needs_acceptance_and_evidence_counts_people_once(self):
        for n in (10, 12):
            items = self._proposals([[5137]*n, [5137]*n])
            for name, kind in [('Tax', 'rate'), ('Meal', 'constant')]:
                item = items[name]
                self.assertEqual(item['state'], 'waiting')
                self.assertNotIn('value', item)
                suggestion = item['suggestion']
                self.assertEqual(suggestion['kind'], kind)
                self.assertEqual((suggestion['matched_people'], suggestion['people'], suggestion['months']),
                                 (n, n, 2))

    def test_constant_refused_even_if_95_percent_agree(self):
        for months in ([[5137]*19+[6123]], [[5137]*20, [5234]], [[5137]*12, [5141]*12]):
            meal = self._proposals(months)['Meal']
            self.assertNotIn('value', meal)
            self.assertNotEqual(meal.get('suggestion', {}).get('kind'), 'constant')

    def test_person_row_cannot_be_a_fixed_rate_or_a_literal_rule(self):
        d = source()
        c = d['columns'][5]
        c.update(relative='=B*FIXED_B3', fixed={'FIXED_B3': {'value': 5137, 'cell': 'B3'}})
        d['columns'][6]['relative'] = '=5813'
        items, _ = prepare(d)
        for key in ('Insurance', 'Tax'):
            self.assertEqual(items[key]['state'], 'needs')
            self.assertNotIn('formula', items[key])
        self.assertNotIn('5137', str(items))
        self.assertNotIn('5813', str(items))

    def test_fixed_cell_alone_needs_the_same_evidence_as_a_typed_amount(self):
        d = source()
        d['rows'] = d['rows'][:1]
        d['columns'][5].update(relative='=FIXED_D1', fixed={
            'FIXED_D1': {'value': 5137, 'cell': 'D1', 'label': 'One amount'}})
        items, rows = scheme.prepare([d], 0, build_component_code, 'Fixed amount')
        scheme.suggest(items, rows, pay_fit)
        insurance = next(i for i in items.values() if i['label'] == 'Insurance')
        self.assertNotIn('formula', insurance)
        self.assertNotIn('suggestion', insurance)
        self.assertNotIn('5137', str(items))

    def test_individual_topups_and_other_sheet_names_are_rejected(self):
        for case in ('own_topups', 'own_links', 'half'):
            items, _ = prepare(source(case))
            self.assertEqual(items['Gross pay']['reason'], 'minority')
            self.assertNotIn('123456', str(items))
            self.assertNotIn('Private name', str(items))
            self.assertNotIn('formula', items['Gross pay'])
        d = source('one_topup')
        d['person_rows'] = [p['row'] for p in d['rows']]
        d['rows'] = d['rows'][:1]
        items, _ = prepare(d)
        self.assertNotIn('formula', items['Gross pay'])
        self.assertNotIn('123456', str(items))
        items, _ = prepare(source('most'))
        self.assertIn('formula', items['Gross pay'])
        self.assertEqual(len(items['Gross pay']['different_rows']['2026-05']), 9)
        items, _ = prepare(source('shared_link'))
        self.assertNotIn('Private name', str(items))
        self.assertEqual(items['B2']['address'], 'B2')

    def test_deduction_total_and_rule_words(self):
        d = source('pay_check')
        self.assertEqual(d['totals']['deductions'], 'G')
        items, _ = prepare(d)
        self.assertEqual(scheme.rule_words(items['Tax'], items, str), '10% of Gross pay')
        self.assertEqual(scheme.rule_words(items['Insurance'], items, str), '8% of Basic pay')
        self.assertEqual(scheme.rule_words(items['Net pay'], items, str), 'Gross pay − Taken')
        self.assertEqual(scheme.rule_words(items['Taken'], items, str), 'Tax + Insurance')
        self.assertEqual(scheme.rule_words(dict(formula='=ROUND(A,0)'), items, str), 'Basic pay, rounded to whole numbers')
        self.assertEqual(scheme.rule_words(dict(formula='=ROUND(B*0.1,0)'), items, str),
                         '10% of Gross pay, rounded to whole numbers')
        self.assertEqual(scheme.rule_words(dict(formula='=A*1.5'), items, str), '1.5 times Basic pay')
        self.assertEqual(items['Tax']['evidence'], dict(people=12, matched_people=12, months=1))
