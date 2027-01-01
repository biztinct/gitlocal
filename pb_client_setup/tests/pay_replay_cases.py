"""Invented checks of the plain comparison and grouping code."""
from pathlib import Path
import unittest
import ast
import re


# The product helper is pure, but the rest of its module loads the server.
money = Path(__file__).resolve().parents[2] / 'pb_payruns/models/payslip_money.py'
fn = next(n for n in ast.parse(money.read_text()).body if isinstance(n, ast.FunctionDef)
          and n.name == 'uses_signed_deductions')
exec(compile(ast.Module([fn], []), str(money), 'exec'))

from pay_scheme_cases import source, scheme, build_component_code, load, pay_fit
from sample_engine.formula_engine import comparison

check = load(Path('pb_client_setup/models/pay_compare.py'))


class ReplayCases(unittest.TestCase):
    def setUp(self):
        self.file = source('pay_check')
        self.items, _ = scheme.prepare([self.file], 0, build_component_code, 'Fixed')
        scheme.arithmetic_roles(self.items)
        self.labels = {i['label']: k for k,i in self.items.items()}
        for i in self.items.values():
            i['column_type'] = 'formula' if 'formula' in i else 'input'

    def line(self, index=0, gap=0, error=False, rounding=1):
        p = self.file['rows'][index]
        month = self.file['month']
        saved = check.source_values(self.items, month, p)
        engine = {self.items[k]['code']:v for k,v in saved.items()}
        for label, amount in [('Tax',gap), ('Taken',gap), ('Net pay',-gap)]:
            engine[self.items[self.labels[label]]['code']] += amount
        result = check.compare(self.items, month, p['row'], saved, engine,
                               [self.labels['Tax']] if error else [], comparison,
                               {self.labels[label]:saved[self.labels[label]] for label in ('Taken','Net pay')},
                               uses_signed_deductions, rounding)
        return dict(result, id=index, employee=index, row=p['row'], partial=False, month=month, source=saved)

    def test_signed_roles_count_each_band_once(self):
        month = self.file['month']
        local = scheme.for_month(self.items,month)
        check.payslip_roles(local,month)
        for role,labels in [('earning',{'Gross pay'}), ('deduction',{'Tax','Insurance'}), ('net',{'Net pay'})]:
            self.assertEqual({i['label'] for i in local.values() if i['role']==role and not i['detail']},labels)
        self.assertEqual(self.items[self.labels['Gross pay']]['role'],'info')

    def test_sample_month_and_engine_tolerance(self):
        self.assertTrue(all(self.line(i)['matched'] for i in range(12)))
        self.assertTrue(self.line(gap=.5)['matched'])
        self.assertFalse(self.line(gap=1)['matched'])
        self.assertFalse(self.line(gap=2)['matched'])

    def test_missing_file_net_cannot_be_its_own_proof(self):
        self.items[self.labels['Net pay']]['total'] = None
        self.assertFalse(self.line()['complete'])
        self.assertFalse(self.line()['matched'])

    def test_failure_is_not_counted_as_missing_money(self):
        line = self.line(gap=-146, error=True)
        self.assertFalse(line['matched'])
        self.assertEqual(line['roots'], [])
        self.assertNotIn('net', line['pairs'])
        self.assertNotIn('deductions', line['pairs'])

    def test_downstream_folding_and_largest_first(self):
        lines = [self.line(i, i*17+25) for i in range(3)]
        key = self.labels['Tax']
        self.assertTrue(all(l['roots'] == [key] for l in lines))
        cause, = check.causes(key, lines, self.items, pay_fit, scheme)
        self.assertEqual(cause['members'], [2,1,0])
        self.assertEqual(cause['kind'], 'unknown')

    def test_hand_entries_and_starters(self):
        lines = [self.line(i, 13) for i in range(2)]
        key = self.labels['Tax']
        self.items[key]['typed_rows'] = {lines[0]['month']:[2]}
        lines[1]['partial'] = True
        typed, part = check.causes(key, lines, self.items, pay_fit, scheme)
        self.assertEqual((typed['kind'],part['kind']), ('typed','partial'))
        self.assertIsNone(typed['typical'])

    def test_rounding_has_to_close_every_gap(self):
        key = self.labels['Tax']
        lines = [self.line(i, 3) for i in range(10)]
        for i,l in enumerate(lines):
            l['pairs'][key] = [100*i, 100*i+3]
        cause, = check.causes(key, lines, self.items, pay_fit, scheme)
        self.assertEqual(cause['kind'], 'round')
        self.assertEqual(cause['fix']['formula'], '=ROUND(B*10%,-1)')

    def test_pasted_cells_are_checked_against_the_formula(self):
        old = source('pay_check', month='2026-01')
        tax = next(c for c in old['columns'] if c['label'] == 'Tax')
        tax.update(kind='typed',formula_rows=[],relative=None)
        self.items, _ = scheme.prepare([self.file,old], 0, build_component_code, 'Fixed')
        scheme.arithmetic_roles(self.items)
        self.file = old
        self.items = scheme.for_month(self.items,old['month'])
        for item in self.items.values():
            item['column_type'] = 'formula' if 'formula' in item else 'input'
        key = self.labels['Tax']
        self.assertEqual(self.items[key]['state'],'converted')
        self.assertIn(key,self.line()['typed_matches'])
        changed = self.line(gap=30)
        self.assertNotIn(key,changed['typed_matches'])
        self.assertFalse(changed['errors'])
        cause, = check.causes(key,[changed],self.items,pay_fit,scheme)
        self.assertEqual(cause['kind'],'pasted')

    def test_rounding_only_in_later_months(self):
        key = self.labels['Tax']
        item = self.items[key]
        item['sources']['2026-01'] = 'E'
        older = [dict(self.line(i),month='2026-01') for i in range(12)]
        latest = [self.line(i,3) for i in range(12)]
        for i,l in enumerate(older):
            l['pairs'][key] = [100*i+3,100*i+3]
            latest[i]['pairs'][key] = [100*i,100*i+3]
        cause, = check.causes(key,older+latest,self.items,pay_fit,scheme)
        self.assertEqual(cause['fix']['from_month'],item['month'])
        scheme.apply_fix(item,cause['fix'])
        self.assertEqual(scheme.for_month(self.items,'2026-01')[key]['formula'],'=B*10%')
        self.assertEqual(item['formula'],'=ROUND(B*10%,-1)')

    def test_rounding_only_in_earlier_months(self):
        key = self.labels['Tax']
        item = self.items[key]
        item['sources']['2026-01'] = 'E'
        older = [dict(self.line(i,3), month='2026-01') for i in range(12)]
        latest = [self.line(i) for i in range(12)]
        for i, line in enumerate(older):
            line['pairs'][key] = [100*i,100*i+3]
            latest[i]['pairs'][key] = [100*i+3,100*i+3]
        cause, = check.causes(key,older+latest,self.items,pay_fit,scheme)
        self.assertEqual(cause['fix']['until_month'],'2026-01')
        scheme.apply_fix(item,cause['fix'])
        self.assertEqual(scheme.for_month(self.items,'2026-01')[key]['formula'],'=ROUND(B*10%,-1)')
        self.assertEqual(item['formula'],'=B*10%')

    def test_note_follows_the_signed_difference(self):
        item = {'number_format':'currency'}
        old = check.difference({'pairs':{'tax':[2000000,2400000]}}, 'tax')
        new = check.difference({'pairs':{'tax':[2000000,1600000]}}, 'tax')
        self.assertFalse(check.same_difference(old,new,item,1))
        self.assertFalse(check.same_difference(old,old+1,item,1))
        self.assertTrue(check.same_difference(old,old+.99,item,1))

    def test_limit_needs_full_evidence(self):
        key, gross = self.labels['Tax'], self.labels['Gross pay']
        lines = [self.line(i%12, 0) for i in range(40)]
        for n,l in enumerate(lines):
            l['employee'] = n
            x = 5000+n*3000
            a,b = min(60000,x)*.1, x*.1
            l['source'].update({gross:x,key:a})
            l['pairs'][key] = [a,b]
            l['roots'] = [key] if a != b else []
        cause, = check.causes(key, lines, self.items, pay_fit, scheme)
        self.assertEqual(cause['kind'], 'limit')
        self.assertIn('MIN(', cause['fix']['formula'])

    def test_checklist_every_person_month_and_every_gate(self):
        rows = [(1,'match',False),(1,'differs',False),(2,'exception',True)]
        wrong = check.checklist(rows,2,0,[],True)
        self.assertFalse(wrong['ready'])
        self.assertEqual(wrong['left'],1)
        rows[1] = (1,'match',False)
        good = check.checklist(rows,2,0,[],True)
        self.assertTrue(good['ready'])
        self.assertEqual((good['people'],good['matched'],good['exceptions']), (3,2,1))
        for args in [(rows,0,0,[],True),(rows,1,1,[],True),(rows,1,0,['A'],True),
                     (rows,1,0,[],False),(rows+[(3,'exception',False)],1,0,[],True),
                     (rows+[(3,'differs',False)],1,0,[],True),([],1,0,[],True)]:
            self.assertFalse(check.checklist(*args)['ready'])

    def test_mixed_rounding_and_outliers(self):
        key = self.labels['Tax']
        for count in (12,40):
            for unit in (10,100,1000):
                lines = [self.line(i%12, 3) for i in range(count)]
                for i,l in enumerate(lines):
                    l.update(employee=i,row=i+2)
                    l['pairs'][key] = [unit*(i+1), unit*(i+1)+(-1)**i*.3*unit]
                self.items[key]['different_rows'] = {lines[0]['month']:[2]}
                self.items[key]['typed_rows'] = {lines[0]['month']:[3]}
                for l in lines[:2]:
                    l['pairs'][key] = [1,10530]
                separate, typed, regular = check.causes(key,lines,self.items,pay_fit,scheme)
                self.assertEqual((separate['kind'],typed['kind']),('different','typed'))
                self.assertEqual(regular['fix']['unit'],unit)
                self.assertEqual(regular['fix']['mode'],'nearest')

    def test_refund_and_independent_net(self):
        keys = self.labels
        def compare(tax,net,own_net):
            target = self.line()['source']
            target.update({keys['Gross pay']:400,keys['Tax']:-50,keys['Taken']:-50,keys['Net pay']:450})
            for k,i in self.items.items():
                if i['role']=='deduction' and k != keys['Tax']:
                    target[k]=0
            actual = {self.items[k]['code']:v for k,v in target.items()}
            for label,value in [('Tax',tax),('Taken',tax),('Net pay',net)]:
                actual[self.items[keys[label]]['code']] = value
            return check.compare(self.items,self.file['month'],2,target,actual,[],comparison,
                {keys['Taken']:-50,keys['Net pay']:own_net},uses_signed_deductions)
        self.assertTrue(compare(-50,450,450)['matched'])
        self.assertEqual(set(compare(20150,859250,879450)['roots']),{keys['Tax'],keys['Net pay']})

    def test_tolerances(self):
        for fmt,limit in [('currency',.005),('integer',.5),('hours',.00015),('percentage',.00015)]:
            self.assertAlmostEqual(check.tolerance({'number_format':fmt},comparison,.01),limit)

        self.assertTrue(self.line(gap=1e-12)['matched'])
        self.assertAlmostEqual(check.tolerance({}, comparison, .01, 1e9, 1e9), .005)
        self.assertEqual(check.tolerance({}, comparison, 1000, 1197200, 1195700), 1)
        self.assertFalse(self.line(gap=1500, rounding=1000)['matched'])

    def test_styles_keep_css_units_away_from_sass_math(self):
        css = (Path(__file__).resolve().parents[1]/'static/src/setup.scss').read_text()
        css = re.sub(r'unquote\("[^"]*"\)', '', css)
        self.assertNotRegex(css,r'(?<![\w-])(?:min|max|clamp)\(')

    def test_a_cent_currency_and_a_percentage_never_use_a_whole_unit(self):
        month = self.file['month']
        source = self.line()['source']
        key = self.labels['Tax']
        expected = {self.items[k]['code']:v for k,v in source.items()}
        for kind, gap in [('currency',.95),('percentage',.001),('hours',.01),('integer',1)]:
            self.items[key]['number_format'] = kind
            values = dict(expected)
            values[self.items[key]['code']] += gap
            result = check.compare(self.items,month,2,source,values,[],comparison,{},uses_signed_deductions,.01)
            self.assertFalse(result['matched'])
            self.assertEqual(result['roots'],[key])

    def test_tighter_limit_for_a_proposed_fix(self):
        answer = dict(kind='rate', columns=['basic'], rate=.1)
        rows = [dict(values={'basic':20000,'tax':2000.95})]
        self.assertEqual(list(pay_fit.matching_rows(answer, rows, 'tax',limit=.01)), [False])
