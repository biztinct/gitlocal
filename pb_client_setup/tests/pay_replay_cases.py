"""Invented checks of the plain comparison and grouping code."""
from pathlib import Path
import unittest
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

    def line(self, index=0, gap=0, error=False):
        p = self.file['rows'][index]
        month = self.file['month']
        saved = check.source_values(self.items, month, p)
        engine = {self.items[k]['code']:v for k,v in saved.items()}
        for label, amount in [('Tax',gap), ('Taken',gap), ('Net pay',-gap)]:
            engine[self.items[self.labels[label]]['code']] += amount
        result = check.compare(self.items, month, p['row'], saved, engine,
                               [self.labels['Tax']] if error else [], comparison)
        return dict(result, id=index, employee=index, row=p['row'], partial=False, month=month, source=saved)

    def test_sample_month_and_engine_tolerance(self):
        self.assertTrue(all(self.line(i)['matched'] for i in range(12)))
        self.assertTrue(self.line(gap=1)['matched'])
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

    def test_checklist_at_least_one_month_and_every_gate(self):
        rows = [(1,'match',False),(1,'differs',False),(2,'exception',True)]
        good = check.checklist(rows,2,0,[],True)
        self.assertTrue(good['ready'])
        self.assertEqual((good['people'],good['matched'],good['exceptions']), (2,1,1))
        for args in [(rows,0,0,[],True),(rows,1,1,[],True),(rows,1,0,['A'],True),
                     (rows,1,0,[],False),(rows+[(3,'exception',False)],1,0,[],True),
                     (rows+[(3,'differs',False)],1,0,[],True),([],1,0,[],True)]:
            self.assertFalse(check.checklist(*args)['ready'])
