import unittest
from biz_report_kit.kit.pivot import pivot
from biz_report_kit.kit.contract import ReportError


class Pivot(unittest.TestCase):
    def setUp(self):
        self.data = {'columns': [{'key': 'region', 'type': 'text'}, {'key': 'team', 'type': 'text'},
                                 {'key': 'units', 'type': 'integer'}],
                     'rows': [['West', 'Sales', 4], ['East', 'Sales', 8], ['West', 'Sales', 2], ['West', 'Service', 12]]}

    def calc(self, agg='sum', **options):
        return pivot(self.data, ['region'], ['team'], 'units', agg, options)

    def test_sum(self):
        self.assertEqual(self.calc()['rows'], [['West', 6, 12, 18], ['East', 8, None, 8]])
        self.assertEqual(self.calc()['totals'], ['Total', 14, 12, 26])

    def test_avg_weighted(self):
        result = self.calc('avg')
        self.assertEqual(result['rows'][0], ['West', 3, 12, 6])
        self.assertEqual(result['totals'][-1], 6.5)
        self.assertAlmostEqual(result['totals'][1], 14 / 3)

    def test_min_max(self):
        self.assertEqual(self.calc('min')['totals'], ['Total', 2, 12, 2])
        self.assertEqual(self.calc('max')['totals'], ['Total', 8, 12, 12])

    def test_count(self):
        self.assertEqual(self.calc('count')['rows'][1], ['East', 1, 0, 1])
        self.assertEqual(self.calc('count')['totals'], ['Total', 3, 1, 4])

    def test_no_totals(self):
        result = self.calc(row_totals=False, col_totals=False)
        self.assertEqual(result['totals'], [])
        self.assertEqual(len(result['columns']), 3)

    def test_empty(self):
        self.data['rows'] = []
        self.assertFalse(self.calc()['rows'])

    def test_invalid(self):
        with self.assertRaises(ReportError):
            self.calc('median')
