from datetime import date
import json
import unittest

from biz_report_kit.kit.contract import validate
from biz_report_kit.kit.html import to_html
from biz_report_kit.kit.pivot import aggregate as kit_total, pivot
from ...reports.assemble import aggregate, assemble
from ...reports.catalogue import MEASURES
from ...reports.plan import validate_plan, grouping

GROSS = dict(type='kpi', measure='payroll_gross')
CHART = dict(type='chart', measure='payroll_gross', group_by=['department'])
TABLE = dict(CHART, type='table')
PIVOT = dict(type='pivot', measure='payroll_gross', rows=['department'], cols=['month'])
FIND = dict(type='findings', about=[0])


def pay(value, name='Sales', currency='USD', **extra):
    return dict(value=value, department=name, currency=currency, **extra)


def report(item, rows, prior=(), findings=False, **kw):
    items = [item, FIND] if findings else [item]
    raw = dict(version=1, period={'preset': 'last_month'}, items=items,
               filters=dict(company=[1]), title_hint='Never print me', **kw)
    plan = validate_plan(raw, MEASURES, date(2024, 3, 1))
    data = aggregate(rows, grouping(item)), aggregate(prior, grouping(item))
    return validate(assemble(plan, {0: data}))


class Assemble(unittest.TestCase):
    def test_rendered_html(self):
        rows = [pay(10, month='2024-02'), pay(20, month='2024-01', currency='EUR')]
        for item in (GROSS, CHART, PIVOT, TABLE):
            html = to_html(report(item, rows, findings=True))['html']
            for text in ('USD', 'EUR', '10.00', '20.00'):
                self.assertIn(text, html)
            self.assertNotIn('{{fig:', html)
            if item == CHART:
                self.assertEqual(html.count('<svg'), 2)

    def test_decimal_sum(self):
        doc = report(GROSS, [pay(0.1), pay(0.2)])
        self.assertEqual(doc['figures']['a_USD_total']['value'], 0.3)

    def test_half_up(self):
        doc = report(GROSS, [pay(2.675)])
        self.assertEqual(doc['figures']['a_USD_total']['value'], 2.68)

    def test_zero_places(self):
        doc = report(GROSS, [pay(4.5, currency='VND')])
        self.assertEqual(doc['figures']['a_VND_total']['value'], 5)

    def test_three_places(self):
        doc = report(GROSS, [pay(0.0005, currency='KWD', decimals=3)])
        self.assertEqual(doc['figures']['a_KWD_total']['value'], 0.001)

    def test_total_unrounded(self):
        doc = report(TABLE, [pay(.004), pay(.004, 'Support')])
        ds = doc['datasets']['a_USD']
        self.assertEqual(kit_total([r[-1] for r in ds['rows']], ds['totals']['value']), .008)
        self.assertEqual(doc['figures']['a_USD_total']['value'], .01)

    def test_weighted_average(self):
        doc = report(dict(TABLE, measure='average_gross'),
                     [pay(6, count=2), pay(9, 'Support')], findings=True)
        self.assertEqual(doc['figures']['a_USD_total']['value'], 5)
        self.assertEqual(doc['datasets']['a_USD']['rows'], [['Sales', 3], ['Support', 9]])
        self.assertFalse(doc['blocks'][0]['options']['total_row'])
        self.assertNotIn('a_USD_share', doc['figures'])

    def test_change_uses_full_precision(self):
        doc = report(dict(GROSS, compare='previous_period'), [pay(.014)], [pay(.007)], findings=True)
        self.assertEqual(doc['figures']['a_USD_change']['value'], 1)
        self.assertEqual(doc['blocks'][0]['items'][0]['tone'], 'up_bad')
        self.assertIn('{{fig:a_USD_change}}', doc['blocks'][1]['text'])

    def test_people_change(self):
        item = dict(type='kpi', measure='headcount', compare='same_period_last_year')
        doc = report(item, [dict(value=3)], [dict(value=4)])
        self.assertEqual(doc['figures']['a_change']['value'], -.25)
        self.assertEqual(doc['blocks'][0]['items'][0]['tone'], 'up_good')

    def test_no_comparison(self):
        for previous in ([], [pay(0)], [pay(10, currency='VND')]):
            doc = report(dict(GROSS, compare='previous_period'), [pay(12)], previous)
            self.assertNotIn('delta', doc['blocks'][0]['items'][0])
            self.assertEqual(len(doc['figures']), 1)

    def test_currency_split(self):
        doc = report(CHART, [pay(10), pay(20, currency='VND')])
        self.assertEqual(len(doc['blocks']), 2)
        self.assertEqual(len(doc['datasets']), 2)
        self.assertEqual({f['value'] for f in doc['figures'].values()}, {10, 20})
        for block in doc['blocks']:
            ds = doc['datasets'][block['dataset']]
            self.assertIn(ds['source']['currency'], block['title'])

    def test_currency_averages(self):
        doc = report(dict(GROSS, measure='average_gross'),
                     [pay(9), pay(13), pay(34, currency='VND')])
        self.assertEqual({f['value'] for f in doc['figures'].values()}, {11, 34})

    def test_share_before_rounding(self):
        doc = report(CHART, [pay(.004), pay(.001, 'Support'), pay(100, currency='VND')], findings=True)
        self.assertEqual(doc['figures']['a_USD_share']['value'], .8)
        self.assertEqual(doc['figures']['a_VND_share']['value'], 1)

    def test_rank(self):
        rows = [pay(v, name) for v, name in enumerate('ABCDE', 1)]
        doc = report(dict(CHART, top=3), rows, findings=True)
        self.assertEqual(doc['datasets']['a_USD']['rows'], [['E', 5], ['D', 4], ['C', 3], ['Other', 3]])
        self.assertEqual(doc['figures']['a_USD_total']['value'], 15)
        self.assertEqual(doc['figures']['a_USD_share']['value'], 5/15)

    def test_rank_weighted_remainder(self):
        rows = [pay(v, name) for v, name in enumerate('ABCDE', 1)] + [pay(0, 'A')]
        doc = report(dict(CHART, top=3, measure='average_gross'), rows)
        self.assertEqual(doc['datasets']['a_USD']['rows'][-1], ['Other', 1])

    def test_label_fallback(self):
        for name in ('Team 2', 'Team ²', 'Team 二', '{{fig:fake}}'):
            doc = report(CHART, [pay(3, name)], findings=True)
            self.assertNotIn(name, doc['blocks'][-1]['text'])
            self.assertEqual(doc['datasets']['a_USD']['rows'][0][0], name)

    def test_titles_and_findings(self):
        doc = report(CHART, [pay(5)], findings=True)
        self.assertIn('Sales', doc['blocks'][-1]['text'])
        self.assertNotRegex(json.dumps(doc['blocks']), r'\d')
        self.assertNotIn('Never print me', json.dumps(doc))
        self.assertEqual(doc['meta']['allowed_literals'], [doc['meta']['subtitle']])

    def test_pivot(self):
        doc = report(PIVOT, [pay(10, month='2024-02'), pay(5, month='2024-01')])
        ds = doc['datasets']['a_USD']
        self.assertEqual(pivot(ds, ['department'], ['month'], 'value')['rows'], [['Sales', 5, 10, 15]])
        self.assertEqual(ds['rows'][0][1], 'January 2024')

    def test_two_group_chart(self):
        doc = report(dict(CHART, group_by=['department', 'month']), [pay(1, month='2024-02')])
        self.assertEqual(doc['blocks'][0]['x'], 'month')
        self.assertEqual(doc['datasets']['a_USD']['columns'][1]['label'], 'Sales')
        self.assertEqual(doc['datasets']['a_USD']['rows'], [['February 2024', 1]])

    def test_empty(self):
        doc = report(GROSS, [], findings=True)
        self.assertFalse(doc['figures'])
        self.assertEqual(doc['blocks'][0]['role'], 'note')

    def test_provenance(self):
        doc = report(CHART, [pay(1), pay(3)], findings=True)
        for container in ('figures', 'datasets'):
            for record in doc[container].values():
                source = dict(record['source'])
                display = source.pop('display')
                self.assertEqual([pair[0] for pair in display], ['What', 'Period', 'Grouped by', 'Limited to'])
                self.assertNotIn('[1]', str(display))    # no record ids in what a reader is told
                self.assertEqual(source, {
                    'measure': 'payroll_gross', 'group_by': ['department'], 'currency': 'USD',
                    'period': {'from': '2024-02-01', 'to': '2024-02-29'}, 'filters': {'company': [1]},
                    'rows': 2})

    def test_skipped_item_does_not_renumber(self):
        plan = validate_plan(dict(version=1, period={'preset': 'this_year'},
                                  items=[GROSS, CHART, FIND]), MEASURES, date.today())
        doc = validate(assemble(plan, {1: (aggregate([pay(3)], ['department']), {})}))
        self.assertEqual([b['type'] for b in doc['blocks']], ['chart'])

    def test_all_item_ids_are_digit_free(self):
        plan = validate_plan(dict(version=1, kind='deck', period={'preset': 'last_quarter'},
                                  items=[CHART]*12), MEASURES, date.today())
        doc = validate(assemble(plan, {i: (aggregate([pay(3)], ['department']), {}) for i in range(12)}))
        self.assertEqual(len(doc['datasets']), 12)
