from datetime import date
import unittest

from ...reports.periods import (bounds, buckets, bucket_label, parse_period, previous_period,
                                same_period_last_year, period_of)


class Periods(unittest.TestCase):
    def test_maximum(self):
        period = {'from': '2024-01-01', 'to': '2026-12-31'}
        self.assertEqual(len(list(buckets(parse_period(period, date.today())))), 36)

    def test_clipped_months(self):
        span = period_of(date(2024, 1, 31), date(2024, 3, 3))
        parts = list(buckets(span))
        self.assertEqual(parts[1], (date(2024, 2, 1), date(2024, 2, 29)))
        self.assertEqual(parts[0][0], parts[0][1])
        self.assertEqual(parts[-1][1], date(2024, 3, 3))

    def test_quarter_year(self):
        span = period_of(date(2023, 12, 31), date(2024, 4, 2))
        self.assertEqual(len(list(buckets(span, 'quarter'))), 3)
        self.assertEqual(len(list(buckets(span, 'year'))), 2)

    def test_labels(self):
        day = date(2024, 10, 31)
        self.assertEqual(bucket_label(day), 'October 2024')
        self.assertEqual(bucket_label(day, 'quarter'), 'Q4 2024')
        self.assertEqual(bucket_label(day, 'year'), '2024')

    def test_previous_quarter(self):
        span = period_of(date(2024, 1, 1), date(2024, 3, 31))
        self.assertEqual(bounds(previous_period(span)), (date(2023, 10, 1), date(2023, 12, 31)))

    def test_previous_partial(self):
        span = period_of(date(2024, 3, 1), date(2024, 3, 2))
        self.assertEqual(bounds(previous_period(span)), (date(2024, 2, 28), date(2024, 2, 29)))

    def test_prior_leap_day(self):
        day = date(2024, 2, 29)
        self.assertEqual(bounds(same_period_last_year(period_of(day, day)))[0], date(2023, 2, 28))

    def test_prior_leap_month(self):
        span = period_of(date(2025, 2, 1), date(2025, 2, 28))
        self.assertEqual(bounds(same_period_last_year(span))[1], date(2024, 2, 29))


def preset_test(preset, start, end):
    def test(self):
        self.assertEqual(parse_period(dict(preset=preset), date(2024, 3, 31)), {'from': start, 'to': end})
    return test


for key, lo, hi in [
        ('this_month', '2024-03-01', '2024-03-31'), ('last_month', '2024-02-01', '2024-02-29'),
        ('last_3_months', '2023-12-01', '2024-02-29'), ('last_6_months', '2023-09-01', '2024-02-29'),
        ('last_12_months', '2023-03-01', '2024-02-29'), ('this_quarter', '2024-01-01', '2024-03-31'),
        ('last_quarter', '2023-10-01', '2023-12-31'), ('this_year', '2024-01-01', '2024-03-31'),
        ('last_year', '2023-01-01', '2023-12-31')]:
    setattr(Periods, 'test_' + key, preset_test(key, lo, hi))
