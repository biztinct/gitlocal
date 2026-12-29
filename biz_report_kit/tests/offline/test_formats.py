import unittest
from biz_report_kit.kit.formats import format_value, short_number, figure_text
from biz_report_kit.kit.demo import demo_report


class Formats(unittest.TestCase):
    def test_money(self):
        for code, prefix in [('AUD', 'A$'), ('USD', '$'), ('SGD', 'S$'), ('IDR', 'Rp'), ('EUR', 'EUR ')]:
            for lang, number in [('en_US', '1,234.56'), ('vi_VN', '1.234,56'), ('id_ID', '1.234,56')]:
                spec = {'format': 'money', 'currency': code}
                self.assertEqual(format_value(-1234.56, spec, lang), '−' + prefix + number)

    def test_vnd(self):
        spec = {'type': 'money', 'currency': 'VND'}
        self.assertEqual(format_value(1234.5, spec, 'vi_VN'), '1.235 ₫')
        self.assertEqual(format_value(1234.5, dict(spec, decimals=1), 'en_US'), '1,234.5 ₫')

    def test_percent(self):
        for lang, expected in [('en_US', '18.2%'), ('vi_VN', '18,2%'), ('id_ID', '18,2%')]:
            self.assertEqual(format_value(.182, {'format': 'percent'}, lang), expected)

    def test_integer(self):
        self.assertEqual(format_value(-2000, {'format': 'integer'}), '−2,000')
        self.assertEqual(format_value(-.001, {'format': 'integer'}), '0')

    def test_short(self):
        for value, expected in [(0, '0'), (0.25, '0.25'), (-340000, '−340K'), (1200000, '1.2M')]:
            self.assertEqual(short_number(value), expected)
        self.assertEqual(short_number(1200000, 'id_ID'), '1,2M')

    def test_figure(self):
        self.assertEqual(figure_text(demo_report(), 'total'), '1,380')

    def test_axis_precision(self):
        for amount, expected in [(1250000, '1.25M'), (999950, '1M'), (-999950, '−1M'),
                                 (999949, '999.95K'), (2500, '2.5K'), (2.5, '2.5'),
                                 (1250, '1.25K'), (999950000, '1B'), (2500000000, '2.5B')]:
            self.assertEqual(short_number(amount), expected)
        self.assertEqual(short_number(1250000, 'vi_VN'), '1,25M')
