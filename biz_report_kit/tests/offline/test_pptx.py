from base64 import b64encode
from io import BytesIO
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image
from openpyxl import load_workbook

from biz_report_kit.kit.contract import ReportError
from biz_report_kit.kit.demo import demo_deck, demo_one_page, demo_report
from biz_report_kit.kit.pptx import to_pptx
from .make_office import DEMOS
from .test_raster import check_package

try:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
except ImportError:
    Presentation = None


def text(slide):
    return [s.text for s in slide.shapes if s.has_text_frame]


def charts(deck):
    return [s.chart for slide in deck.slides for s in slide.shapes if s.has_chart]


def pictures(slide):
    return [s for s in slide.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]


class SlidesAvailability(unittest.TestCase):
    def test_not_installed(self):
        with patch.dict(sys.modules, pptx=None), self.assertRaisesRegex(ReportError, 'PowerPoint files are not set up'):
            to_pptx(demo_report())

    def test_validate_first(self):
        with patch.dict(sys.modules, pptx=None), self.assertRaisesRegex(ReportError, 'missing or incorrect'):
            to_pptx({})


@unittest.skipUnless(Presentation, 'Slides library unavailable')
class Slides(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.deck = Presentation(BytesIO(to_pptx(demo_report())))

    def test_every_demo(self):
        for demo, count, native in zip(DEMOS, [8, 1, 14, 47], [2, 2, 7, 27]):
            with self.subTest(name=demo.__name__):
                doc = demo()
                data = to_pptx(doc)
                check_package(self, data, doc['brand']['name'], doc['meta']['title'])
                deck = Presentation(BytesIO(data))
                self.assertEqual(deck.core_properties.author, doc['brand']['name'])
                self.assertEqual(len(deck.slides), count)
                self.assertEqual(len(charts(deck)), native)
                for i, slide in enumerate(deck.slides, 1):
                    self.assertIn(str(i), text(slide))
                    self.assertIn('Confidential', text(slide))
                    self.assertFalse(slide.placeholders)

    def test_wide(self):
        self.assertAlmostEqual(self.deck.slide_width.inches, 13.333, places=3)
        self.assertEqual(self.deck.slide_height.inches, 7.5)

    def test_cover(self):
        self.assertIn('Orders at a glance', text(self.deck.slides[0]))
        self.assertIn('January to June 2026', text(self.deck.slides[0]))

    def test_logo(self):
        buf = BytesIO()
        Image.new('RGB', (30, 10), 'green').save(buf, 'PNG')
        doc = demo_report()
        doc['brand']['logo_png_b64'] = b64encode(buf.getvalue()).decode()
        slide = Presentation(BytesIO(to_pptx(doc))).slides[0]
        self.assertEqual(len(pictures(slide)), 1)

    def test_kpi(self):
        self.assertIn('1,380', text(self.deck.slides[1]))
        self.assertIn('15.4%', text(self.deck.slides[1]))
        self.assertEqual(len(pictures(self.deck.slides[1])), 1)

    def test_caption(self):
        self.assertIn('The team received 1,380 orders.', text(self.deck.slides[2]))

    def test_picture_fallbacks(self):
        deck = Presentation(BytesIO(to_pptx(demo_deck())))
        self.assertEqual(sum(len(pictures(s)) for s in deck.slides), 5)

    def test_charts(self):
        chart = charts(self.deck)[0]
        self.assertEqual(chart.series[0].values, (180, 210, 190, 240, 260, 300))
        self.assertIn('showVal val="1"', chart.series[0]._ser.xml)
        self.assertEqual(str(chart.series[0].points[0].format.fill.fore_color.rgb), '4F46E5')
        self.assertFalse(chart.has_legend)
        self.assertTrue(charts(self.deck)[1].has_legend)

    def test_long_table(self):
        doc = demo_report()
        doc['blocks'] = [b for b in doc['blocks'] if b['type'] == 'table']
        ds = doc['datasets']['monthly']
        ds['rows'] = (ds['rows'] * 5)[:25]
        deck = Presentation(BytesIO(to_pptx(doc, lambda s: 'Local ' + s)))
        tables = [s.table for slide in deck.slides for s in slide.shapes if s.has_table]
        self.assertEqual([len(t.rows) for t in tables], [13, 13, 3])
        self.assertIn('Monthly results Local (continued)', text(deck.slides[2]))
        self.assertEqual(tables[-1].cell(2, 0).text, 'Local Total')

    def test_pivot(self):
        table = next(s.table for s in self.deck.slides[-2].shapes if s.has_table)
        self.assertEqual(table.cell(1, 1).text, '108')
        self.assertEqual(table.cell(7, 3).text, '1,380')

    def test_notes(self):
        slide = self.deck.slides[-1]
        self.assertIn('Figures as at 30 June 2026', text(slide))
        self.assertIn('Cancelled orders are excluded.', ' '.join(text(slide)))

    def test_embedded_text(self):
        doc = demo_one_page()
        doc['datasets']['monthly']['rows'][0][0] = '=SUM(A1:A8)'
        with ZipFile(BytesIO(to_pptx(doc))) as parts:
            name = next(n for n in parts.namelist() if n.endswith('.xlsx'))
            book = load_workbook(BytesIO(parts.read(name)))
            self.assertEqual(book.active['A2'].data_type, 's')

    def test_empty(self):
        doc = demo_one_page()
        doc['datasets']['monthly']['rows'] = []
        deck = Presentation(BytesIO(to_pptx(doc)))
        self.assertFalse(charts(deck))
        self.assertIn('Nothing to show for this period.', text(deck.slides[0]))

    def test_negative_pie(self):
        doc = demo_one_page()
        doc['blocks'][1]['chart'] = 'pie'
        doc['datasets']['monthly']['rows'][0][1] = -100
        deck = Presentation(BytesIO(to_pptx(doc)))
        self.assertIn('Choose a bar chart to show negative values.', text(deck.slides[0]))
        self.assertEqual(charts(deck)[0].series[0].values, (None,))

    def test_sorted_bars(self):
        deck = Presentation(BytesIO(to_pptx(demo_deck())))
        self.assertEqual(charts(deck)[0].series[0].values, (300, 260, 240, 210, 190, 180))

    def test_one_page_limits(self):
        doc = demo_report()
        doc['meta']['kind'] = 'one_page'
        doc['blocks'][0]['items'].append({'figure': 'change', 'caption': 'Extra card'})
        doc['blocks'].append(dict(type='text', role='finding', text='Extra finding'))
        deck = Presentation(BytesIO(to_pptx(doc)))
        self.assertEqual(len(charts(deck)), 2)
        self.assertEqual(len(deck.slides), 1)
        self.assertNotIn('Extra card', text(deck.slides[0]))
        self.assertNotIn('Extra finding', text(deck.slides[0]))
