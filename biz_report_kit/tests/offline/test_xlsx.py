from io import BytesIO
from time import monotonic
import unittest
import warnings
from zipfile import ZipFile

from openpyxl import load_workbook

from biz_report_kit.kit.contract import ReportError
from biz_report_kit.kit.demo import demo_report, demo_deck
from biz_report_kit.kit.office import number_format
from biz_report_kit.kit.xlsx import to_xlsx
from .make_office import DEMOS
from .test_raster import check_package


def read(data, values=False):
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', message='Sparkline Group extension.*')
        return load_workbook(BytesIO(data), data_only=values)


class Excel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = to_xlsx(demo_report())
        cls.book = read(cls.data)
        cls.summary, cls.figures, cls.monthly = cls.book.worksheets[:3]
        cls.pivot = cls.book.worksheets[-2]

    def test_every_demo(self):
        for demo in DEMOS:
            with self.subTest(name=demo.__name__):
                doc = demo()
                raw = to_xlsx(doc)
                check_package(self, raw, doc['brand']['name'], doc['meta']['title'])
                book = read(raw)
                self.assertEqual(book.sheetnames[:2], ['Summary', 'Figures'])
                self.assertEqual(book.sheetnames[-1], 'About')
                self.assertEqual(book.properties.creator, doc['brand']['name'])
                self.assertEqual(book['Summary']['A1'].value, doc['meta']['title'])
                for row in list(book['Figures'].values)[1:]:
                    self.assertEqual(row[1], doc['figures'][row[0]]['label'])
                    self.assertAlmostEqual(row[2], doc['figures'][row[0]]['value'])
                self.assertEqual(book['Figures'].max_row-1, len(doc['figures']))
                native = {'bar', 'bar_h', 'bar_grouped', 'bar_stacked', 'line', 'area',
                          'combo', 'pie', 'donut', 'scatter'}
                self.assertEqual(len(book['Summary']._charts), sum(b.get('chart') in native for b in doc['blocks']))
                for sheet, ds in zip(book.worksheets[2:], doc['datasets'].values()):
                    self.assertEqual(len(sheet.tables), 1)
                    table = next(iter(sheet.tables.values()))
                    self.assertTrue(table.totalsRowCount)
                    self.assertEqual(table.tableStyleInfo.name, 'TableStyleMedium2')
                    self.assertIsNotNone(table.autoFilter)
                    self.assertEqual(sheet.freeze_panes, 'A2')
                    for i, row in enumerate(ds['rows'], 2):
                        for j, v in enumerate(row, 1):
                            actual = sheet.cell(i, j).value
                            if isinstance(v, float):
                                self.assertAlmostEqual(actual, v, places=14)
                            else:
                                self.assertEqual(actual, v)

    def test_kpi_links(self):
        self.assertEqual(self.summary['A6'].value, '=Figures!C2')
        self.assertEqual(self.summary['B7'].value, '=Figures!C3')
        self.assertEqual(read(self.data, True)['Summary']['A6'].value, 1380)

    def test_token_alone(self):
        doc = demo_report()
        doc['blocks'] = [dict(type='text', text='{{fig:change}}')]
        cell = read(to_xlsx(doc))['Summary']['A5']
        self.assertEqual(cell.value, '=Figures!C3')
        self.assertIn('%', cell.number_format)

    def test_mixed_text(self):
        self.assertIn('The team received 1,380 orders.', [r[0] for r in self.summary.values])

    def test_sources(self):
        self.assertIn('orders', self.figures['D2'].value)
        self.assertIn('Planning team', str(list(self.book['About'].values)))
        self.assertIn('Cancelled orders', str(list(self.book['About'].values)))

    def test_live_totals(self):
        self.assertEqual(self.monthly['B8'].value, '=SUBTOTAL(109,DataTable1[Orders])')
        self.assertEqual(self.monthly['F8'].value, '=SUBTOTAL(101,DataTable1[Capacity used])')
        self.assertEqual(read(self.data, True).worksheets[2]['B8'].value, 1380)

    def test_column_format(self):
        self.assertIn('#,##0', self.monthly['B2'].number_format)
        self.assertIn('0.0%', self.monthly['F2'].number_format)
        self.assertIn('−', self.figures['C3'].number_format)
        self.assertEqual(self.figures['C3'].data_type, 'n')

    def test_money(self):
        for code, symbol in [('USD', '$'), ('AUD', 'A$'), ('SGD', 'S$'), ('VND', '₫'),
                             ('IDR', 'Rp'), ('EUR', 'EUR')]:
            doc = demo_report()
            doc['datasets']['monthly']['columns'][1].update(type='money', currency=code)
            cell = read(to_xlsx(doc)).worksheets[2]['B2']
            self.assertEqual(cell.value, 180)
            self.assertIn(symbol, cell.number_format)
            self.assertEqual('.00' in cell.number_format, code != 'VND')

    def test_decimals(self):
        self.assertIn('.000%', number_format(dict(format='percent', decimals=3)))

    def test_pivot(self):
        self.assertEqual(self.pivot.title, 'Orders by channel (pivot)')
        self.assertIn('Insert > PivotTable', self.pivot['A2'].value)
        self.assertEqual(self.pivot['B5'].value, '=SUMIFS(DataTable2[Orders],DataTable2[Month],$A5,DataTable2[Channel],B$4)')
        for row in self.pivot['B5:D10']:
            for cell in row:
                self.assertTrue(cell.value.startswith('=SUMIFS('))
        self.assertEqual(self.pivot['D11'].value, '=SUM(DataTable2[Orders])')
        self.assertEqual(read(self.data, True).worksheets[-2]['D11'].value, 1380)

    def test_pivot_functions(self):
        for fn, expected in [('avg', 'AVERAGEIFS'), ('min', 'MINIFS'), ('max', 'MAXIFS'), ('count', 'COUNTIFS')]:
            doc = demo_report()
            next(b for b in doc['blocks'] if b['type'] == 'pivot')['agg'] = fn
            sheet = read(to_xlsx(doc)).worksheets[-2]
            self.assertIn(expected + '(', sheet['B5'].value)

    def test_pivot_many_axes(self):
        doc = demo_report()
        b = next(b for b in doc['blocks'] if b['type'] == 'pivot')
        b.update(cols=['month', 'channel'], rows=['month', 'channel'])
        p = read(to_xlsx(doc)).worksheets[-2]
        self.assertIn('$B6', p['C6'].value)
        self.assertIn('C$4', p['C6'].value)
        self.assertIn('C$5', p['C6'].value)

    def test_pivot_without_columns(self):
        doc = demo_report()
        b = next(b for b in doc['blocks'] if b['type'] == 'pivot')
        b.update(cols=[], options={'row_totals': False, 'col_totals': False})
        self.assertEqual(read(to_xlsx(doc)).worksheets[-2]['B5'].value,
                         '=SUMIFS(DataTable2[Orders],DataTable2[Month],$A5)')

    def test_names(self):
        doc = demo_report()
        for b in doc['blocks']:
            if 'dataset' in b:
                b['title'] = "'[]:*?/\\ " + 'Very long title ' * 5 + "'"
        names = read(to_xlsx(doc)).sheetnames
        self.assertEqual(len(names), len(set(n.casefold() for n in names)))
        for name in names:
            self.assertLessEqual(len(name), 31)
            self.assertFalse(set(name).intersection('[]:*?/\\'))
            self.assertNotEqual(name[0], "'")
        self.assertTrue(names[-2].endswith('(pivot)'))

    def test_literal_data(self):
        doc = demo_report()
        rows = doc['datasets']['monthly']['rows']
        rows[0][0], rows[1][0] = '=SUM(A1:A9)', 'https://example.invalid'
        rows[2][0] = '{=SUM(A1:A9)}'
        sheet = read(to_xlsx(doc)).worksheets[2]
        self.assertEqual(sheet['A2'].data_type, 's')
        self.assertEqual(sheet['A4'].data_type, 's')
        self.assertIsNone(sheet['A3'].hyperlink)

    def test_sparkline(self):
        with ZipFile(BytesIO(self.data)) as parts:
            self.assertIn(b'x14:sparkline', parts.read('xl/worksheets/sheet1.xml'))

    def test_picture(self):
        self.assertEqual(len(self.summary._images), 1)

    def test_combo(self):
        with ZipFile(BytesIO(to_xlsx(demo_deck()))) as parts:
            chart = next(parts.read(n) for n in parts.namelist() if n.startswith('xl/charts/')
                         and b'lineChart' in parts.read(n))
            self.assertIn(b'barChart', chart)
            self.assertEqual(chart.count(b'<c:valAx>'), 2)

    def test_translation(self):
        book = read(to_xlsx(demo_report(), lambda s: 'Local ' + s))
        self.assertEqual(book['Local Summary']['A6'].value, "='Local Figures'!C2")
        self.assertIn('Local Total', str(list(book.worksheets[-2].values)))

    def test_empty(self):
        doc = demo_report()
        for ds in doc['datasets'].values():
            ds['rows'] = []
        book = read(to_xlsx(doc))
        self.assertIn('Nothing to show', str(list(book['Summary'].values)))
        self.assertTrue(book.worksheets[2].tables)

    def test_invalid(self):
        with self.assertRaises(ReportError):
            to_xlsx({})

    def test_large(self):
        doc = demo_report()
        ds = doc['datasets']['monthly']
        ds['rows'] = (ds['rows'] * 834)[:5000]
        start = monotonic()
        raw = to_xlsx(doc)
        self.assertLess(monotonic() - start, 20)
        self.assertEqual(read(raw).worksheets[2]['B5001'].value, 210)

    def test_fixed_dates(self):
        self.assertEqual(self.data, to_xlsx(demo_report()))

    def test_duplicate_column_titles(self):
        doc = demo_report()
        doc['datasets']['monthly']['columns'][2]['label'] = 'orders'
        sheet = read(to_xlsx(doc)).worksheets[2]
        self.assertEqual(sheet['C1'].value, 'orders (2)')
        self.assertEqual(sheet['C8'].value, '=SUBTOTAL(109,DataTable1[orders (2)])')

    def test_pie_grouping(self):
        doc = demo_report()
        ds = doc['datasets']['monthly']
        ds['rows'] *= 2
        doc['blocks'] = [dict(doc['blocks'][1], chart='pie', options={'sort': 'desc', 'top': 8})]
        book = read(to_xlsx(doc), True)
        series = book['Summary']._charts[0].series[0]
        values = [p.v for p in series.val.numRef.numCache.pt]
        self.assertEqual(len(values), 6)
        self.assertEqual(sum(values), sum(sorted((r[1] for r in ds['rows']), reverse=True)[:8]))
        self.assertEqual(series.cat.strRef.strCache.pt[-1].v, 'Other')
        self.assertEqual(book.worksheets[2]['B16'].value, values[-1])

    def test_group_names_are_literal(self):
        doc = demo_report()
        doc['datasets']['channels']['rows'][0][1] = 'Branch *'
        sheet = read(to_xlsx(doc)).worksheets[-2]
        self.assertIn('SUBSTITUTE(B$4', sheet['B5'].value)
