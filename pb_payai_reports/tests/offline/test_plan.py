from copy import deepcopy
from datetime import date
import unittest

from ...reports.catalogue import describe, MEASURES, DIMENSIONS
from ...reports.plan import validate_plan, PlanError, grouping

TODAY = date(2024, 3, 31)
KPI = dict(type='kpi', measure='headcount')
BASE = dict(version=1, period=dict(preset='last_month'), items=[KPI])
CHART = dict(type='chart', measure='payroll_gross', group_by=['month'])
PIVOT = dict(type='pivot', measure='payroll_gross', rows=['department'], cols=['month'])


class Plans(unittest.TestCase):
    def test_closed_catalogue(self):
        self.assertEqual(len(MEASURES), 18)
        for key, spec in describe().items():
            self.assertEqual(key, spec['key'])
            self.assertTrue(set(spec['dimensions']) <= DIMENSIONS.keys())
            self.assertIn(spec['format'], ['money', 'integer', 'decimal', 'number'])
            self.assertIsInstance(spec['is_pay'], bool)
            self.assertIn(spec['tone'], ['up_bad', 'up_good', 'neutral'])

    def test_catalogue_is_independent(self):
        catalogue = describe()
        catalogue['headcount']['dimensions'].remove('gender')
        self.assertIn('gender', MEASURES['headcount']['dimensions'])
        self.assertEqual(describe({}), {})

    def test_missing_module(self):
        with self.assertRaises(PlanError) as error:
            validate_plan(BASE, {'joiners': MEASURES['joiners']}, TODAY)
        self.assertEqual(error.exception.suggestions, ['People who joined'])

    def test_dimension_suggestions(self):
        with self.assertRaises(PlanError) as error:
            validate_plan(dict(BASE, items=[dict(CHART, group_by=['job'])]), MEASURES, TODAY)
        self.assertIn('Pay scheme', error.exception.suggestions)
        self.assertNotIn('Job title', error.exception.suggestions)

    def test_twelve_items(self):
        self.assertEqual(len(validate_plan(dict(BASE, items=[KPI]*12), MEASURES, TODAY)['items']), 12)

    def test_filters(self):
        filters = dict(company=[1, 1], scheme=[3], department=[4, 9], country=['VN'])
        out = validate_plan(dict(BASE, filters=filters), MEASURES, TODAY)
        self.assertEqual(out['filters'], dict(filters, company=[1]))
        self.assertEqual(filters['company'], [1, 1])

    def test_hint_is_discarded(self):
        for hint in ('Gross 9', '{{fig:fake}}', {'arbitrary': 34}, None, 'a'*5000):
            out = validate_plan(dict(BASE, title_hint=hint), MEASURES, TODAY)
            self.assertEqual(out, validate_plan(BASE, MEASURES, TODAY))

    def test_chart_repair(self):
        raw = dict(BASE, items=[dict(CHART, chart='pie')])
        original = deepcopy(raw)
        result = validate_plan(raw, MEASURES, TODAY)
        self.assertEqual(result['items'][0]['chart'], 'line')
        self.assertTrue(result['notes'])
        self.assertEqual(raw, original)

    def test_top_limits(self):
        for n in (3, 50):
            out = validate_plan(dict(BASE, items=[dict(CHART, group_by=["company"], top=n)]), MEASURES, TODAY)
            self.assertEqual(out['items'][0]['top'], n)

    def test_pivot_groups(self):
        out = validate_plan(dict(BASE, items=[PIVOT]), MEASURES, TODAY)
        self.assertEqual(grouping(out['items'][0]), ['department', 'month'])

    def test_every_measure(self):
        for key, spec in MEASURES.items():
            for dimension in spec['dimensions']:
                item = dict(CHART, measure=key, group_by=[dimension])
                self.assertEqual(validate_plan(dict(BASE, items=[item]), MEASURES, TODAY)
                                 ['items'][0]['measure'], key)


def refusal(plan):
    def test(self):
        with self.assertRaises(PlanError) as caught:
            validate_plan(plan, MEASURES, TODAY)
        self.assertTrue(all(isinstance(x, str) and x for x in caught.exception.messages))
        self.assertTrue(caught.exception.suggestions)
    return test


BAD_PLANS = {
    'empty': {}, 'list': [], 'boolean_version': dict(BASE, version=True),
    'unknown_version': dict(BASE, version=2), 'kind': dict(BASE, kind='video'),
    'free_text': dict(BASE, notes=['made up']),
    'no_items': dict(BASE, items=[]),
    'too_many': dict(BASE, items=[KPI]*13), 'not_list': dict(BASE, items='kpi'),
    'preset': dict(BASE, period={'preset': 'later'}), 'period_type': dict(BASE, period=[]),
    'date_order': dict(BASE, period={'from': '2025-02-01', 'to': '2025-01-31'}),
    'date_invalid': dict(BASE, period={'from': '2025-02-29', 'to': '2025-03-01'}),
    'date_long': dict(BASE, period={'from': '2022-01-01', 'to': '2025-01-01'}),
    'date_compact': dict(BASE, period={'from': '20250101', 'to': '2025-03-01'}),
    'filter_type': dict(BASE, filters=[]), 'filter_extra': dict(BASE, filters={'name': [1]}),
    'company_boolean': dict(BASE, filters={'company': [True]}),
    'company_negative': dict(BASE, filters={'company': [-1]}),
    'scheme_string': dict(BASE, filters={'scheme': ['1']}),
    'country_name': dict(BASE, filters={'country': ['Anywhere']}),
    'department': dict(BASE, filters={'department': 1}),
}
BAD_ITEMS = {
    'invalid_item': None, 'measure': dict(KPI, measure='made_up'), 'shape': dict(KPI, type='plot'),
    'list_measure': dict(KPI, measure=[]), 'compare': dict(KPI, compare='week'),
    'kpi_group': dict(KPI, group_by=['employee']), 'value': dict(KPI, value=100),
    'caption': dict(CHART, title='Fake'), 'chart': dict(CHART, chart='radar'),
    'missing_group': dict(CHART, group_by=[]), 'unknown_group': dict(CHART, group_by=['abc']),
    'unavailable_group': dict(CHART, group_by=['gender']),
    'string_group': dict(CHART, group_by='month'), 'list_group': dict(CHART, group_by=[[]]),
    'duplicate': dict(CHART, group_by=['month', 'month']),
    'three': dict(CHART, group_by=['month', 'company', 'scheme']),
    'pivot_three': dict(PIVOT, rows=['department', 'company']), 'pivot_empty': dict(PIVOT, cols=[]),
    'pivot_duplicate': dict(PIVOT, cols=['department']), 'small_top': dict(CHART, top=2),
    'big_top': dict(CHART, top=51), 'boolean_top': dict(CHART, top=False),
    'float_top': dict(CHART, top=5.0), 'negative_ref': dict(type='findings', about=[-1]),
    'future_ref': dict(type='findings', about=[1]), 'bool_ref': dict(type='findings', about=[False]),
    'empty_ref': dict(type='findings', about=[]),
}
BAD_PLANS.update({k: dict(BASE, items=[KPI, v]) for k, v in BAD_ITEMS.items()})
for name, plan in BAD_PLANS.items():
    setattr(Plans, 'test_reject_' + name, refusal(plan))
