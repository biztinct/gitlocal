from datetime import date, datetime
import json
import unittest

from biz_report_kit.kit.contract import validate
from biz_report_kit.kit.html import to_html
from ...reports.assemble import aggregate, assemble, detail_page
from ...reports.catalogue import MEASURES
from ...reports.periods import local_time, parse_period
from ...reports.plan import grouping, PlanError, validate_plan

TODAY = date(2026, 12, 29)
PERIOD = {'from': '2024-01-01', 'to': '2024-03-31'}


def build(item, rows, **extra):
    plan = validate_plan(dict(version=1, items=[item], period=PERIOD, **extra), MEASURES, TODAY)
    data = aggregate(rows, grouping(item))
    doc = validate(assemble(plan, {0: (data, {})}, today=TODAY))
    html = to_html(doc)['html']
    return plan, doc, html


def chart(measure='payroll_gross', groups=('month',), **extra):
    return dict(type='chart', measure=measure, group_by=list(groups), **extra)


def amount(month, value, dept='Sales', **kw):
    return dict(month='2024-0' + str(month), value=value, department=dept, currency='USD', **kw)


class RoundOne(unittest.TestCase):
    def test_identity(self):
        for key in ('department', 'job', 'employee'):
            rows = [{key: (i, 'Same'), '_context': {key: parent}, 'value': v, 'currency': 'USD'}
                    for i, parent, v in [(10, 'North', 1), (11, 'South', 2), (10, 'North', 3)]]
            _, doc, _html = build(dict(type='table', measure='contract_wage', group_by=[key]), rows)
            self.assertEqual(doc['datasets']['a_USD']['rows'], [['Same (North)', 4], ['Same (South)', 2]])
            self.assertEqual(detail_page(rows, [key])['rows'][0][key], 'Same (North)')

    def test_same_department_and_name(self):
        rows = [dict(employee=(i, 'Same'), _context={'employee': 'Sales'}, value=1) for i in (4, 5)]
        self.assertEqual(len(aggregate(rows, ['employee'])[''][2]), 2)

    def test_overtime_catalogue(self):
        self.assertEqual(MEASURES['overtime_pay']['help'], 'Pay for extra hours.')
        _, doc, _html = build(dict(type='kpi', measure='overtime_hours'), [dict(value=2.25)])
        figure = doc['figures']['a_total']
        self.assertNotIn('currency', figure)
        self.assertEqual((figure['format'], figure['decimals'], figure['value']), ('number', 2, 2.25))

    def test_time(self):
        plan, doc, _html = build(chart(top=3), [amount(3, 20), amount(1, 10)])
        self.assertNotIn('top', plan['items'][0])
        self.assertEqual(doc['datasets']['a_USD']['rows'],
                         [['January 2024', 10], ['February 2024', 0], ['March 2024', 20]])

    def test_empty_counts(self):
        _, doc, _html = build(chart('joiners'), [])
        self.assertEqual([row[1] for row in doc['datasets']['a']['rows']], [0, 0, 0])

    def test_gaps(self):
        _, doc, html = build(chart('average_gross'), [amount(3, 90), amount(1, 40)])
        self.assertEqual([b['type'] for b in doc['blocks']], ['chart', 'table', 'chart'])
        self.assertEqual([row for d in doc['datasets'].values() for row in d['rows']],
                         [['January 2024', 40], ['February 2024'], ['March 2024', 90]])
        self.assertIn('no payslips', html)

    def test_series(self):
        for groups in [('month', 'department'), ('department', 'month')]:
            rows = [amount(1, n, 'Team ' + str(n)) for n in range(1, 9)] + [amount(3, 1, 'Team 8')]
            plan, doc, html = build(chart(groups=groups, chart='bar', top=3), rows)
            self.assertNotIn('top', plan['items'][0])
            self.assertEqual(doc['blocks'][0]['chart'], 'bar_stacked')
            self.assertEqual(len(doc['blocks'][0]['series']), 7)
            ds = doc['datasets']['a_USD']
            self.assertEqual(ds['columns'][-1]['label'], 'Other')
            self.assertEqual(ds['rows'][0][1:], [8, 7, 6, 5, 4, 3, 3])
            self.assertEqual(ds['rows'][1][1:], [0]*7)
            self.assertIn('Team 8', html)

    def test_average_other(self):
        rows = [amount(1, n, str(n)) for n in range(1, 9)] + [amount(1, 0, '1')]
        _, doc, _html = build(chart('average_gross', ('month', 'department')), rows)
        self.assertEqual(doc['datasets']['a_USD']['rows'][0][-1], 1)

    def test_chart_words(self):
        for kind in ('pie', 'donut'):
            for measure, groups in [('average_gross', ('department',)), ('payroll_gross', ('month',))]:
                plan, doc, _html = build(chart(measure, groups, chart=kind), [amount(2, 10)])
                self.assertTrue(plan['notes'])
                self.assertNotIn(doc['blocks'][0].get('chart'), ('pie', 'donut'))
        with self.assertRaises(PlanError) as exc:
            build(chart(chart='unknown'), [])
        self.assertIn('Stacked bar chart', exc.exception.suggestions)
        self.assertNotIn('_', str(exc.exception.suggestions))

    def test_running(self):
        for unit in ('month', 'quarter', 'year'):
            self.assertEqual(parse_period({'preset': 'this_' + unit}, TODAY)['to'], '2026-12-29')

    def test_current_pay(self):
        item = dict(type='kpi', measure='contract_wage', compare='previous_period')
        plan, doc, html = build(item, [amount(1, 123)])
        self.assertTrue(plan['notes'])
        self.assertNotIn('compare', plan['items'][0])
        self.assertIn('29 December 2026', html)
        self.assertNotIn('2024', html)
        self.assertEqual(doc['figures']['a_USD_total']['source']['period']['from'], TODAY.isoformat())

    def test_dates(self):
        self.assertEqual(local_time(datetime(2026, 12, 29, 19, 30)), '29 December 2026, 7:30 pm')
        self.assertIn('12:00 am', local_time(datetime(2026, 12, 29)))
        self.assertIn('12:00 pm', local_time(datetime(2026, 12, 29, 12)))
        _, doc, _html = build(chart(), [amount(1, 10)])
        self.assertEqual(doc['meta']['subtitle'], '1 January 2024 to 31 March 2024')

    def test_more(self):
        for count in (0, 199, 200, 201, 1000):
            page = detail_page((dict(value=i) for i in range(count)), [])
            self.assertEqual(page['more'], count > 200)
            self.assertEqual(len(page['rows']), min(count, 200))

    def test_reopen(self):
        raw = dict(version=1, period=PERIOD, items=[
            chart(chart='pie'), dict(type='kpi', measure='contract_wage', compare='previous_period')])
        plan = validate_plan(raw, MEASURES, TODAY)
        self.assertEqual(len(plan['notes']), 2)
        self.assertEqual(validate_plan(json.loads(json.dumps(plan)), MEASURES, TODAY), plan)
        with self.assertRaises(PlanError):
            validate_plan(dict(plan, notes=['Unverified text']), MEASURES, TODAY)
