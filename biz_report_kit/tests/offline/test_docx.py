from io import BytesIO
import sys
import unittest
from time import monotonic
from unittest.mock import Mock, patch

from biz_report_kit.kit.contract import ReportError
from biz_report_kit.kit.demo import demo_report
from biz_report_kit.kit.docx import to_docx
from .make_office import DEMOS
from .test_raster import check_package, sample_png

try:
    from docx import Document
    from docx.shared import Cm
except ImportError:
    Document = None


class WordAvailability(unittest.TestCase):
    def test_not_installed(self):
        with patch.dict(sys.modules, docx=None), self.assertRaisesRegex(ReportError, 'Word files are not set up'):
            to_docx(demo_report())

    def test_validate_first(self):
        with patch.dict(sys.modules, docx=None), self.assertRaisesRegex(ReportError, 'missing or incorrect'):
            to_docx({})


@unittest.skipUnless(Document, 'Word library unavailable')
class Word(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.file = Document(BytesIO(to_docx(demo_report())))

    def test_every_demo(self):
        for demo in DEMOS:
            with self.subTest(name=demo.__name__):
                doc = demo()
                data = to_docx(doc, png=sample_png)
                check_package(self, data, doc['brand']['name'], doc['meta']['title'])
                file = Document(BytesIO(data))
                self.assertEqual(file.core_properties.author, doc['brand']['name'])
                blocks = doc['blocks']
                self.assertEqual(sum(p.style.name.startswith('Heading') for p in file.paragraphs),
                                 sum(b['type'] == 'heading' for b in blocks))
                self.assertEqual(len(file.tables), sum(b['type'] in ('table', 'pivot', 'kpis') for b in blocks))
                mini = sum('sparkline' in i for b in blocks if b['type'] == 'kpis' for i in b['items'])
                self.assertEqual(len(file.inline_shapes), mini + sum(b['type'] == 'chart' for b in blocks))
                self.assertIn(doc['meta']['as_at'], file.sections[0].footer.paragraphs[0].text)

    def test_paper(self):
        s = self.file.sections[0]
        for actual, expected in [(s.page_width, 21), (s.page_height, 29.7), (s.left_margin, 2),
                                 (s.right_margin, 2), (s.top_margin, 2), (s.bottom_margin, 2)]:
            self.assertAlmostEqual(actual.cm, expected, places=2)

    def test_fonts(self):
        self.assertIn('w:eastAsia=', self.file.styles['Normal'].element.xml)
        self.assertIn(self.file.styles['Title'].font.name, ('Inter', 'Calibri'))
        self.assertEqual(str(self.file.styles['Title'].font.color.rgb), '4F46E5')

    def test_kpi(self):
        strip = self.file.tables[0]
        self.assertEqual(len(strip.columns), 4)
        self.assertIn('1,380', strip.cell(0, 0).text)
        self.assertIn('15.4%', strip.cell(0, 1).text)

    def test_header_and_totals(self):
        for table in self.file.tables[1:]:
            self.assertIn('w:tblHeader', table.rows[0]._tr.xml)
            self.assertIn('w:shd', table.cell(0, 0)._tc.xml)
            self.assertTrue(table.rows[-1].cells[0].paragraphs[0].runs[0].bold)
            self.assertEqual(table.rows[-1].cells[0].text, 'Total')
        self.assertEqual(self.file.tables[1].cell(7, 5).text, '57.5%')
        self.assertEqual(self.file.tables[2].cell(7, 3).text, '1,380')
        self.assertEqual(self.file.tables[1].cell(1, 1).paragraphs[0].alignment, 2)

    def test_findings(self):
        p = next(p for p in self.file.paragraphs if 'The team received' in p.text)
        self.assertIn('w:shd', p._p.xml)
        self.assertEqual(p.runs[1].text, '1,380')
        self.assertTrue(p.runs[1].bold)

    def test_notes(self):
        self.assertEqual(sum(p.style.name == 'List Bullet' for p in self.file.paragraphs), 2)

    def test_footer(self):
        p = self.file.sections[0].footer.paragraphs[0]
        self.assertIn('Confidential', p.text)
        self.assertIn('w:instr="PAGE"', p._p.xml)

    def test_localized(self):
        doc = demo_report()
        doc['meta']['lang'] = 'vi_VN'
        file = Document(BytesIO(to_docx(doc, lambda s: 'Local ' + s)))
        self.assertIn('1.380', file.tables[0].cell(0, 0).text)
        self.assertIn('Local Page', file.sections[0].footer.paragraphs[0].text)
        self.assertTrue(any('Local Commentary' in p.text for p in file.paragraphs))

    def test_image_width(self):
        file = Document(BytesIO(to_docx(demo_report(), png=sample_png)))
        self.assertEqual(file.inline_shapes[1].width, Cm(17))

    def test_empty_table(self):
        doc = demo_report()
        doc['datasets']['channels']['rows'] = []
        file = Document(BytesIO(to_docx(doc)))
        self.assertTrue(any('Nothing to show' in p.text for p in file.paragraphs))

    def test_picture_failures(self):
        convert = Mock(return_value=(b'', False))
        file = Document(BytesIO(to_docx(demo_report(), lambda s: 'Local ' + s, png=convert)))
        convert.assert_called_once()
        self.assertEqual(len(file.inline_shapes), 0)
        words = [p.text for p in file.paragraphs]
        self.assertEqual(sum('Local Chart unavailable' in line for line in words), 3)
        self.assertIn('Local 3 charts could not be drawn.', words)
        self.assertNotIn('unavailable', file.tables[0].cell(0, 0).text)

    def test_large_table(self):
        doc = demo_report()
        doc['blocks'] = [b for b in doc['blocks'] if b['type'] == 'table']
        doc['datasets']['monthly'] = dict(
            columns=[dict(key=str(i), type='integer') for i in range(8)],
            rows=[[r+i for i in range(8)] for r in range(5000)], totals={'0': 'sum'})
        start = monotonic()
        data = to_docx(doc, lambda s: 'Local ' + s)
        self.assertLess(monotonic()-start, 5)
        file = Document(BytesIO(data))
        self.assertEqual(len(file.tables[0].rows), 501)
        self.assertEqual(file.tables[0].rows[-1].cells[-1].text, '506')
        self.assertIn('Local The full table is in the Excel file.', [p.text for p in file.paragraphs])

    def test_page_number_size(self):
        footer = self.file.sections[0].footer.paragraphs[0]
        self.assertEqual(footer.style.font.size.pt, footer.runs[0].font.size.pt)
        sizes = footer._p.xpath('./w:fldSimple/w:r/w:rPr/w:sz/@w:val')
        self.assertEqual(sizes, [str(int(footer.runs[0].font.size.pt*2))])

    def test_no_unrequested_totals(self):
        doc = demo_report()
        doc['blocks'] = [b for b in doc['blocks'] if b['type'] == 'table']
        doc['datasets']['monthly']['totals'] = {'orders': 'none'}
        table = Document(BytesIO(to_docx(doc))).tables[0]
        self.assertEqual(len(table.rows), 7)
        self.assertEqual(table.rows[-1].cells[0].text, 'June')
