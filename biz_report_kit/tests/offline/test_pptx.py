from base64 import b64encode
from io import BytesIO
import sys
import unittest
from time import monotonic
from unittest.mock import Mock, patch
from zipfile import ZipFile

from PIL import Image
from openpyxl import load_workbook

from biz_report_kit.kit.charts.base import measure
from biz_report_kit.kit.contract import ReportError
from biz_report_kit.kit.demo import demo_deck, demo_one_page, demo_report
from biz_report_kit.kit.pptx import to_pptx
from .make_office import DEMOS
from .test_raster import check_package, sample_png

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
        cls.deck = Presentation(BytesIO(to_pptx(demo_report(), png=sample_png)))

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
        deck = Presentation(BytesIO(to_pptx(demo_deck(), png=sample_png)))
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
        deck = Presentation(BytesIO(to_pptx(demo_deck(), png=sample_png)))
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

    def test_findings_in_order_and_leftovers(self):
        doc = demo_report()
        a, b = doc['blocks'][1:3]
        table = next(b for b in doc['blocks'] if b['type'] == 'table')
        doc['blocks'] = [dict(type='heading', text='Overview'), a, b, dict(a, title='Last chart'),
                         *(dict(type='text', role='finding', text=t) for t in ['First', 'Second', 'Third']),
                         table, dict(type='text', text='Extra detail'), dict(type='heading', text='Closing')]
        slides = Presentation(BytesIO(to_pptx(doc))).slides
        all_text = '\n'.join(t for s in slides for t in text(s))
        for i, phrase in enumerate(['First', 'Second', 'Third'], 1):
            self.assertIn(phrase, text(slides[i]))
            self.assertEqual(all_text.count(phrase), 1)
        self.assertIn('Overview', text(slides[1]))
        self.assertIn('Extra detail', all_text)
        self.assertIn('Closing', all_text)

    def test_charts_match_sources_before_fallback(self):
        doc = demo_report()
        a, b = doc['blocks'][1:3]
        c = next(b for b in doc['blocks'] if b.get('chart') == 'waterfall')
        doc['datasets']['bridge']['source'] = {'measure': 'net_orders', 'group_by': ['step']}
        doc['figures']['june']['source'] = {'measure': 'net_orders', 'group_by': ['step'], 'rows': 4}
        doc['blocks'] = [dict(type='text', text='June {{fig:june}}'), a,
                         dict(b, title='Target {{fig:plan}}'), c,
                         dict(type='text', text='Target was {{fig:plan}}'),
                         dict(type='text', text='Remaining finding')]
        slides = Presentation(BytesIO(to_pptx(doc))).slides
        self.assertIn('Remaining finding', text(slides[1]))
        self.assertIn('Target was 280', text(slides[2]))
        self.assertIn('June 300', text(slides[3]))

    def test_more_than_four_cards(self):
        doc = demo_report()
        doc['blocks'] = [doc['blocks'][0]]
        doc['blocks'][0]['items'].append(dict(figure='change', caption='Latest change'))
        slides = Presentation(BytesIO(to_pptx(doc))).slides
        self.assertEqual(len(slides), 4)
        self.assertIn('Latest change', text(slides[2]))
        self.assertIn('Key figures (continued)', text(slides[2]))

    def test_picture_failure_note(self):
        convert = Mock(return_value=(b'', False))
        deck = Presentation(BytesIO(to_pptx(demo_report(), lambda s: 'Local ' + s, png=convert)))
        convert.assert_called_once()
        self.assertFalse(pictures(deck.slides[1]))
        self.assertNotIn('Local Chart unavailable', text(deck.slides[1]))
        self.assertIn('Local Chart unavailable', text(deck.slides[4]))
        self.assertIn('Local 1 chart could not be drawn.', ' '.join(text(deck.slides[-1])))

    def test_large_table(self):
        doc = demo_report()
        doc['blocks'] = [b for b in doc['blocks'] if b['type'] == 'table']
        doc['datasets']['monthly'] = dict(
            columns=[dict(key=str(i), type='integer') for i in range(8)],
            rows=[[r+i for i in range(8)] for r in range(5000)], totals={'0': 'sum'})
        start = monotonic()
        data = to_pptx(doc, lambda s: 'Local ' + s)
        self.assertLess(monotonic()-start, 5)
        deck = Presentation(BytesIO(data))
        tables = [s.table for slide in deck.slides for s in slide.shapes if s.has_table]
        self.assertEqual([len(t.rows) for t in tables], [13]*5)
        self.assertEqual(tables[-1].cell(12, 7).text, '66')
        self.assertIn('Local The full table is in the Excel file.', text(deck.slides[-2]))

    def test_long_values_and_titles_fit(self):
        doc = demo_report()
        doc['figures']['total'].update(value=1234567890, format='money', currency='VND')
        doc['meta']['title'] = 'Monthly results and orders by team ' * 4
        doc['blocks'][1]['title'] = 'How the monthly totals for each group changed over time ' * 3
        doc['blocks'][3]['text'] = 'The team received more orders than expected. ' * 5
        deck = Presentation(BytesIO(to_pptx(doc)))
        for index, phrase, original in [(0, doc['meta']['title'], 40), (1, '1,234,567,890 ₫', 34),
                                        (2, doc['blocks'][1]['title'], 28), (2, doc['blocks'][3]['text'], 16)]:
            shape = next(s for s in deck.slides[index].shapes if s.has_text_frame and s.text == phrase)
            size = shape.text_frame.paragraphs[0].font.size.pt
            self.assertLess(size, original)
            self.assertNotIn('normAutofit', shape._element.xml)
            if index == 1:
                self.assertFalse(shape.text_frame.word_wrap)
                self.assertLess(measure(phrase, size, 'pdf'), shape.width.pt)

    def test_repeated_dataset_reference_stays_with_its_chart(self):
        doc = demo_report()
        a = doc['blocks'][1]
        b = next(b for b in doc['blocks'] if b.get('chart') == 'waterfall')
        doc['figures']['june']['source'] = {'dataset': 'bridge'}
        doc['blocks'] = [a, b, dict(type='text', text='June {{fig:june}}'),
                         dict(type='text', text='Still June {{fig:june}}'),
                         dict(type='text', text='All months')]
        slides = Presentation(BytesIO(to_pptx(doc))).slides
        self.assertIn('All months', text(slides[1]))
        self.assertIn('June 300', text(slides[2]))
        self.assertIn('Still June 300', ' '.join(text(slides[-1])))

    def test_one_page_footer_has_separate_spaces(self):
        doc = demo_one_page()
        doc['meta']['confidentiality'] = 'Confidential and for internal review only. ' * 4
        doc['blocks'][1]['chart'] = 'waterfall'
        deck = Presentation(BytesIO(to_pptx(doc, png=lambda *args: (b'', False))))
        footer = sorted((s.left, s.left+s.width, s.text) for s in deck.slides[0].shapes
                        if s.has_text_frame and s.text and s.top.inches > 6.9)
        self.assertEqual(len(footer), 4)
        self.assertEqual(footer[0][2], doc['meta']['confidentiality'])
        self.assertIn('could not be drawn', footer[1][2])
        for a, b in zip(footer, footer[1:]):
            self.assertLessEqual(a[1], b[0])

    def test_long_notes_keep_readable_type(self):
        doc = demo_report()
        notes = ['Keep every note. ' * 350, 'W'*250, 'Last note.']
        doc['blocks'] = [dict(type='notes', items=notes)]
        slides = Presentation(BytesIO(to_pptx(doc))).slides
        self.assertGreater(len(slides), 3)
        pages = []
        for slide in list(slides)[1:]:
            body = next(s for s in slide.shapes if s.has_text_frame and s.height.inches > 4)
            self.assertTrue(all(p.font.size.pt >= 12 for p in body.text_frame.paragraphs))
            pages.append(body.text)
        self.assertEqual(''.join(''.join(pages).split()), ''.join(''.join(notes).split()))

    def test_change_uses_full_width_without_sparkline(self):
        doc = demo_report()
        doc['figures']['change'].update(value=-1234567890, format='money', currency='VND', decimals=0)
        deck = Presentation(BytesIO(to_pptx(doc, png=sample_png)))
        shapes = {s.text: s for s in deck.slides[1].shapes if s.has_text_frame}
        delta = shapes['−1,234,567,890 ₫']
        self.assertEqual(delta.width, shapes['300'].width)
        self.assertEqual(delta.left, shapes['300'].left)
