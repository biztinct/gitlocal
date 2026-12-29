from io import BytesIO
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic
from xml.etree import ElementTree as ET
import unittest
from unittest.mock import patch
import warnings
from zipfile import ZipFile

from openpyxl import load_workbook

from biz_report_kit.kit.contract import ReportError
from biz_report_kit.kit.demo import demo_report, demo_deck
from biz_report_kit.kit.office import number_format
from biz_report_kit.kit.xlsx import to_xlsx
from .make_office import DEMOS
from .test_raster import check_package, sample_png


def read(data, values=False):
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', message='Sparkline Group extension.*')
        return load_workbook(BytesIO(data), data_only=values)


def evaluate_groups(raw):
    """Evaluate the text-group test workbooks from their saved formulas and table extent."""
    book = read(raw)
    source = book.worksheets[3]
    headers, *body = source[source.tables['DataTable2'].ref]
    rows = [dict(zip((c.value for c in headers), (c.value for c in row))) for row in body]

    def position(cell, direction, offset):
        return (cell.row if direction == 'ROW' else cell.column) - int(offset)

    # Recompute the calculated columns by matching each source value to the
    # label range named in its formula. An unfilled cell stays blank.
    for row in rows:
        for name, formula in row.items():
            if not isinstance(formula, str) or not formula.startswith('=SUMPRODUCT('):
                continue
            sheet, area, key = re.search(
                r"""EXACT\('([^']+)'!([^&]+)&"",INDEX\(DataTable2\[([^]]+)\],ROW\(\)-1\)""",
                formula).groups()
            direction, offset = re.search(r'\),(ROW|COLUMN)\(.+\)-(\d+)\)$', formula).groups()
            row[name] = sum(position(c, direction, offset) for line in book[sheet][area] for c in line
                            if (c.value or '') == (row[key] or ''))

    functions = {'SUM': sum, 'AVERAGE': lambda a: sum(a)/len(a), 'MIN': min, 'MAX': max,
                 'COUNT': len, 'ROWS': len}
    for sheet in book:
        if not sheet.title.endswith(' (pivot)'):
            continue
        for line in sheet.iter_rows(min_row=5, min_col=2):
            for cell in line:
                formula = cell.value
                keys = re.findall(r'COUNTBLANK\(DataTable2\[([^]]+)\]\)', formula)
                if any(row[key] is None for key in keys for row in rows):
                    matches = re.findall(r'EXACT\(DataTable2\[([^]]+)\]&"",([\w$]+)&""\)', formula)
                    criteria = {k: sheet[ref].value or '' for k, ref in matches}
                else:
                    matches = re.findall(r'DataTable2\[([^]]+)\],(ROW|COLUMN)\(([\w$]+)\)-(\d+)', formula)
                    criteria = {k: position(sheet[ref], direction, offset)
                                for k, direction, ref, offset in matches}
                if len(criteria) != len(keys):
                    raise AssertionError(formula)
                values = [r['Orders'] for r in rows if all((r[k] or '') == v for k, v in criteria.items())]
                fn = re.findall(r'(SUM|AVERAGE|MIN|MAX|COUNT|ROWS)(?:IFS)?\(', formula)[-1]
                cell.value = functions[fn](values) if values else None
    return book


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
                    self.assertEqual(bool(table.totalsRowCount), bool(ds.get('totals')))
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
        self.assertEqual(self.figures['D2'].value, 'Number of rows — 6')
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
        self.assertIn('ROW($A5)', self.pivot['B5'].value)
        self.assertIn('COLUMN(B$4)', self.pivot['B5'].value)
        for row in self.pivot['B5:D10']:
            for cell in row:
                self.assertIn('SUMIFS(DataTable2[Orders]', cell.value)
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
        b.update(cols=['channel', 'month'], rows=['month', 'channel'])
        book = read(to_xlsx(doc))
        p = book.worksheets[-2]
        self.assertIn('ROW($A6)', p['C6'].value)
        self.assertIn('COLUMN(C$5)', p['C6'].value)
        helpers = book.worksheets[3]
        self.assertIn('$B$6:$B$17', helpers['D2'].value)
        self.assertIn('$C$4:$N$4', helpers['E2'].value)
        self.assertIn('$C$5:$N$5', helpers['E2'].value)

    def test_same_group_on_both_axes(self):
        doc = demo_report()
        b = next(b for b in doc['blocks'] if b['type'] == 'pivot')
        b.update(cols=['month', 'channel'], rows=['month', 'channel'])
        book = read(to_xlsx(doc))
        self.assertEqual(book.worksheets[3].tables['DataTable2'].ref, 'A1:D13')
        formula = book.worksheets[-2]['C6'].value
        self.assertIn('DataTable2[Group],ROW($A6)-5,DataTable2[Group],COLUMN(C$5)-2', formula)

    def test_pivot_without_columns(self):
        doc = demo_report()
        b = next(b for b in doc['blocks'] if b['type'] == 'pivot')
        b.update(cols=[], options={'row_totals': False, 'col_totals': False})
        formula = read(to_xlsx(doc)).worksheets[-2]['B5'].value
        self.assertIn('SUMIFS(DataTable2[Orders]', formula)
        self.assertNotIn('COLUMN(', formula)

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
        with patch('biz_report_kit.kit.xlsx.svg_to_png', sample_png):
            self.assertEqual(len(read(to_xlsx(demo_report()))['Summary']._images), 1)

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

    def test_large_cross_tables(self):
        doc = demo_report()
        block = next(b for b in doc['blocks'] if b['type'] == 'pivot')
        doc['datasets']['channels']['rows'] = [
            [f'Group {i%20}', f'Period {i//20%12}', i] for i in range(5000)]
        # Leave headroom over the 3s / 10s targets for busy test machines.
        for count, limit in ((1, 4.5), (5, 13)):
            with self.subTest(pivots=count):
                doc['blocks'] = [block] * count
                start = monotonic()
                raw = to_xlsx(doc, lambda s: 'Groupe' if s == 'Group' else s)
                self.assertLess(monotonic() - start, limit)
                with ZipFile(BytesIO(raw)) as parts:
                    table = ET.fromstring(parts.read('xl/tables/table2.xml'))
                    keys = [c.get('name') for c in table.findall('.//{*}tableColumn')
                            if c.find('{*}calculatedColumnFormula') is not None]
                    self.assertEqual(keys, ['Groupe', 'Groupe (2)'])
                    self.assertEqual(table.get('ref'), 'A1:E5001')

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
        sheet = read(to_xlsx(doc)).worksheets[3]
        self.assertIn('EXACT(', sheet['E2'].value)

    def test_no_empty_total(self):
        self.assertEqual(self.book.worksheets[3].max_row, 13)
        self.assertFalse(next(iter(self.book.worksheets[3].tables.values())).totalsRowCount)
        self.assertTrue(next(iter(self.monthly.tables.values())).totalsRowCount)

    def test_sorted_long_chart(self):
        doc = demo_deck()
        doc['blocks'] = doc['blocks'][:1]
        ds = doc['datasets']['monthly']
        ds['rows'] = [[str(i), i, 1, 1, 1, .1] for i in range(5000)]
        raw = to_xlsx(doc)
        with ZipFile(BytesIO(raw)) as parts:
            chart = ET.fromstring(parts.read('xl/charts/chart1.xml'))
            for ref in chart.findall('.//{*}f'):
                self.assertLess(len(ref.text), 8192)
                self.assertIn('$5001', ref.text)
        sheet = read(raw).worksheets[2]
        self.assertTrue(sheet.column_dimensions['H'].hidden)
        self.assertEqual(sheet['I2'].value, '=B5001')
        self.assertEqual(read(raw, True).worksheets[2]['I5001'].value, 0)

    def test_recalculated_groups(self):
        doc = demo_report()
        block = next(b for b in doc['blocks'] if b['type'] == 'pivot')
        doc['blocks'] = [dict(block, title=agg, agg=agg) for agg in ('sum', 'avg', 'min', 'max', 'count')]
        labels = ['', 'Sales', 'SALES', '012', '12', 'A'*300+'a', 'A'*300+'b', '*', '0']
        ds = doc['datasets']['channels']
        ds['rows'] = [[name, name, 10000+1000*i] for i, name in enumerate(labels)]
        ds['rows'] += [['Sales', 'Sales', -1000], ['Sales', '012', 0]]
        raw = to_xlsx(doc)
        cached = read(raw, True)
        recalculated = self.recalculate([raw])[0]
        for block in doc['blocks']:
            name = block['agg'] + ' (pivot)'
            with self.subTest(sheet=name):
                self.assertIsNone(cached[name]['C5'].value)
                self.assertEqual(cached[name]['E6'].value, 1 if block['agg'] == 'count' else 0)
                for row in cached[name].iter_rows(min_row=5, min_col=2, max_col=len(labels)+2):
                    for cell in row:
                        actual = recalculated[name][cell.coordinate].value
                        if isinstance(cell.value, float):
                            self.assertAlmostEqual(actual, cell.value, places=9, msg=cell.coordinate)
                        else:
                            self.assertEqual(actual if actual != '' else None, cell.value, cell.coordinate)

    def test_source_and_dates(self):
        doc = demo_report()
        source = {'measure': 'order_value', 'group_by': ['store_type'], 'rows': 412,
                  'filters': {'region': 'fixed_term', 'company': 39, 'area': [7, 9]},
                  'display': [['Selected shops', 'East 23'], ['Region', 'West']]}
        doc['figures']['total']['source'] = doc['datasets']['monthly']['source'] = source
        labels = {'Generated at': 'Created on', 'July': 'Juillet', 'Number of rows — %s': 'Entries — %s'}
        translations = []

        def translate(s):
            translations.append(s)
            return labels.get(s, s)

        book = read(to_xlsx(doc, translate))
        expected = 'Selected shops — East 23 · Region — West'
        self.assertEqual(book['Figures']['D2'].value, expected)
        self.assertIn(expected, [row[1] for row in book['About'].values])
        self.assertEqual(book['About']['A3'].value, 'Created on')
        self.assertEqual(book['About']['B3'].value, '1 Juillet 2026 at 08:00 UTC')
        self.assertFalse(set(translations) & {'Selected shops', 'East 23', 'Region', 'West', 'fixed term'})
        source.pop('display')
        raw = to_xlsx(doc, translate)
        book = read(raw)
        self.assertEqual(book['Figures']['D2'].value, 'Entries — 412')
        self.assertIn('Entries — 412', [row[1] for row in book['About'].values])
        self.assertIn('Entries — 12', [row[1] for row in book['About'].values])
        with ZipFile(BytesIO(raw)) as parts:
            words = parts.read('xl/sharedStrings.xml')
            for private in (b'order_value', b'store_type', b'fixed_term', b'fixed term', b'Company'):
                self.assertNotIn(private, words)

    def test_opaque_source_never_becomes_a_row_count(self):
        doc = demo_report()
        doc['figures']['total']['source'] = {'rows': 'internal_code', 'display': []}
        doc['datasets']['monthly']['source'] = {'rows': True}
        book = read(to_xlsx(doc))
        self.assertFalse(book['Figures']['D2'].value)
        self.assertIn('Number of rows — 6', [row[1] for row in book['About'].values])

    def test_picture_failure_note(self):
        with patch('biz_report_kit.kit.xlsx.svg_to_png', return_value=(b'', False)) as convert:
            book = read(to_xlsx(demo_deck(), lambda s: 'Local ' + s))
        convert.assert_called_once()
        self.assertEqual(str(list(book['Local Summary'].values)).count('Local Chart unavailable'), 3)
        self.assertIn('Local 3 charts could not be drawn.', str(list(book['Local About'].values)))

    @staticmethod
    def recalculate(files):
        if not shutil.which('soffice'):
            return [evaluate_groups(raw) for raw in files]
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            target = root / 'out'
            target.mkdir()
            paths = []
            for index, raw in enumerate(files):
                path = root / f'check{index}.xlsx'
                paths.append(path)
                # No cached answers, including those of the calculated columns.
                with ZipFile(BytesIO(raw)) as src, ZipFile(path, 'w') as dest:
                    for name in src.namelist():
                        content = src.read(name)
                        if name.startswith('xl/worksheets/sheet') and name.endswith('.xml'):
                            tree = ET.fromstring(content)
                            for cell in tree.findall('.//{*}c'):
                                if cell.find('{*}f') is not None and cell.find('{*}v') is not None:
                                    cell.remove(cell.find('{*}v'))
                            content = ET.tostring(tree)
                        dest.writestr(name, content)
            subprocess.run([shutil.which('soffice'), '-env:UserInstallation=' + (root/'profile').as_uri(),
                            '--headless', '--convert-to', 'xlsx', '--outdir', str(target), *map(str, paths)],
                           capture_output=True, check=True, timeout=90)
            return [read((target/path.name).read_bytes(), True) for path in paths]

    def test_at_sign_in_title_and_heading(self):
        doc = demo_report()
        block = next(b for b in doc['blocks'] if b['type'] == 'pivot')
        doc['blocks'] = [dict(block, title='Orders @ store')]
        ds = doc['datasets']['channels']
        for column in ds['columns']:
            if column['type'] == 'text':
                column['label'] = column['label'] + ' @ site'
        raw = to_xlsx(doc)
        with ZipFile(BytesIO(raw)) as package:
            inside = ''.join(package.read(n).decode('utf8', 'ignore') for n in package.namelist()
                             if n.endswith('.xml'))
        self.assertNotIn('This Row', inside)
        self.assertNotIn('ROW()-1)', inside)
        self.assertIn('ROW()-ROW(INDEX(', inside)
        cached = read(raw, True)
        name = next(n for n in cached.sheetnames if n.endswith('(pivot)'))
        recalculated = self.recalculate([raw])[0]
        seen = 0
        for row in cached[name].iter_rows(min_row=5, min_col=2):
            for cell in row:
                if isinstance(cell.value, (int, float)):
                    seen += 1
                    self.assertAlmostEqual(recalculated[name][cell.coordinate].value, cell.value,
                                           places=9, msg=cell.coordinate)
        self.assertTrue(seen)

    def test_growing_table(self):
        doc = demo_report()
        block = next(b for b in doc['blocks'] if b['type'] == 'pivot')
        doc['blocks'] = [dict(block, title=agg, agg=agg) for agg in ('sum', 'avg', 'min', 'max', 'count')]
        labels = ['', 'Sales', 'SALES', '012', '12', 'A'*300+'a', 'A'*300+'b']
        rows = [[name, name, 10+i] for i, name in enumerate(labels)]
        doc['datasets']['channels']['rows'] = rows
        raw = to_xlsx(doc)
        files = []
        for fill in (True, False):
            book = read(raw)
            sheet = book.worksheets[3]
            table = next(iter(sheet.tables.values()))
            self.assertEqual(len(table.tableColumns), 5)
            self.assertEqual(table.ref, 'A1:E8')
            # Insert in the middle, then append. Excel fills calculated columns
            # from the table definition. Other editors may leave them empty.
            sheet.insert_rows(4)
            for at, values in [(4, ['Sales', 'Sales', -7]), (10, ['', '', 20])]:
                for j, value in enumerate(values, 1):
                    sheet.cell(at, j, value)
                if fill:
                    for j in (4, 5):
                        formula = table.tableColumns[j-1].calculatedColumnFormula.text
                        sheet.cell(at, j, '=' + formula)
            table.ref = table.autoFilter.ref = 'A1:E10'
            output = BytesIO()
            book.save(output)
            files.append(output.getvalue())
        books = self.recalculate(files)
        for filled, book in zip((True, False), books):
            for agg, expected in [('sum', (30, 4)), ('avg', (15, 2)), ('min', (10, -7)),
                                  ('max', (20, 11)), ('count', (2, 2))]:
                with self.subTest(filled=filled, agg=agg):
                    sheet = book[agg + ' (pivot)']
                    self.assertEqual(sheet['B5'].value, expected[0])
                    self.assertEqual(sheet['C6'].value, expected[1])
                    self.assertEqual(sheet['D7'].value, 1 if agg == 'count' else 12)
                    self.assertIn(sheet['B6'].value, ('', None))
                    self.assertFalse(any(c.data_type == 'e' for row in sheet for c in row))
