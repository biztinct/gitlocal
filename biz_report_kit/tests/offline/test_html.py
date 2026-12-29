import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from biz_report_kit.kit.contract import CHARTS, ReportError
from biz_report_kit.kit.demo import demo_report, demo_deck, demo_one_page, demo_gallery
from biz_report_kit.kit.html import to_html

DEMOS = (demo_report, demo_one_page, demo_deck)


class HTML(unittest.TestCase):
    def setUp(self):
        self.doc = demo_report()

    def test_escaping(self):
        payload = '<script>alert("x")</script> & \'>'
        for key in ('title', 'subtitle', 'generated_for', 'as_at', 'confidentiality', 'lang'):
            self.doc['meta'][key] = payload
        self.doc['brand']['name'] = payload
        self.doc['figures']['total']['label'] = payload
        self.doc['datasets']['monthly']['columns'][1]['label'] = payload
        self.doc['datasets']['monthly']['rows'][0][0] = payload
        for block in self.doc['blocks']:
            if block['type'] in ('heading', 'text'):
                block['text'] = payload
            if block['type'] == 'notes':
                block['items'] = [payload]
            if block['type'] in ('table', 'chart', 'pivot'):
                block.update(title=payload, subtitle=payload)
            if block['type'] == 'chart':
                block['series'][0]['label'] = payload
        for target in ('screen', 'pdf'):
            html = to_html(self.doc, target=target)['html']
            self.assertNotIn('<script', html)
            self.assertGreater(html.count('&lt;script&gt;'), 15)
            ET.fromstring(html)

    def test_class_prefix(self):
        for demo in DEMOS:
            for tag in ET.fromstring(to_html(demo())['html']).iter():
                for cls in tag.get('class', '').split():
                    self.assertTrue(cls.startswith('brk-'), cls)

    def test_no_external_requests(self):
        css = to_html(self.doc)['css']
        self.assertIn('data:font/woff2;base64,', css)
        self.assertNotRegex(css, r'url\(["\x27]?https?')

    def test_all_charts(self):
        charts = set()
        for demo in DEMOS:
            for block in demo()['blocks']:
                if block['type'] == 'chart':
                    charts.add(block['chart'])
        self.assertEqual(charts, set(CHARTS))

    def test_safe_pdf(self):
        result = to_html(self.doc, target='pdf')
        self.assertNotRegex(result['css'], r'(?i)display:\s*(?:grid|flex)|var\(|clamp\(')
        self.assertIn('page-break-inside:avoid', result['css'])
        self.assertIn('table-header-group', result['css'])
        self.assertNotIn('brk-footer', result['html'])

    def test_structure(self):
        html = to_html(self.doc)['html']
        self.assertIn('<span class="brk-fig" data-fig="total">1,380</span>', html)
        self.assertNotIn('{{fig:', html)
        self.assertIn('Commentary', html)
        self.assertIn('Figures as at', html)
        self.assertIn('▲', html)
        self.assertIn('scope="col"', html)
        self.assertIn('scope="row"', html)
        self.assertEqual(html.count('<tfoot>'), 2)
        self.assertEqual(re.findall('<h([1-6]) ', html), ['1', '2'])

    def test_translation(self):
        html = to_html(self.doc, lambda s: 'Translated ' + s)['html']
        self.assertIn('Translated Commentary', html)
        self.assertIn('Translated Total', html)

    def test_summary_limits(self):
        self.doc['meta']['kind'] = 'one_page'
        self.doc['blocks'] *= 2
        html = to_html(self.doc)['html']
        self.assertEqual(html.count('class="brk-card"'), 4)
        self.assertEqual(html.count('class="brk-chart"'), 2)
        self.assertEqual(html.count('class="brk-finding"'), 3)
        self.assertNotIn('<table', html)

    def test_empty(self):
        for ds in self.doc['datasets'].values():
            ds['rows'] = []
        html = to_html(self.doc)['html']
        self.assertGreaterEqual(html.count('Nothing to show for this period.'), 6)

    def test_error(self):
        self.doc['blocks'][1]['title'] = '1'
        with self.assertRaises(ReportError):
            to_html(self.doc, target='pdf')


    def test_phone_chart_scroll(self):
        page = to_html(demo_one_page())
        self.assertIn('.brk-chart {max-width:100%; overflow-x:auto;}', page['css'])
        self.assertIn('min-width:560px; width:max(100%,720px)', page['css'])
        for chart in ET.fromstring(page['html']).findall('.//figure'):
            self.assertEqual(chart.get('tabindex'), '0')
            svg = chart[0]
            self.assertLessEqual(float(svg.get('viewBox').split()[2]), 720)
            self.assertTrue(all(float(t.get('font-size')) >= 11 for t in svg.findall('{*}text')))

    def test_brand_accents(self):
        self.doc['brand'].update(primary='#123456', accent='#993311')
        for target in ('screen', 'pdf'):
            root = ET.fromstring(to_html(self.doc, target=target)['html'])
            for card in root.findall(".//*[@class='brk-card']"):
                accent = card.find("span[@class='brk-accent']") if target == 'pdf' else card
                self.assertIn('#993311', accent.get('style'))
            for finding in root.findall(".//*[@class='brk-finding']"):
                self.assertIn('#123456', finding.get('style'))

    def test_gallery(self):
        blocks = {b['type'] for demo in DEMOS for b in demo()['blocks']}
        self.assertEqual(blocks, {'heading', 'text', 'chart', 'kpis', 'table', 'pivot', 'notes', 'page_break'})
        doc = demo_gallery()
        pairs = {(b['chart'], b['dataset']) for b in doc['blocks'] if b['type'] == 'chart'}
        self.assertEqual(pairs, {(kind, case) for kind in CHARTS for case in ('normal', 'negative', 'many')})
        self.assertEqual(len(doc['datasets']['many']['rows']), 200)
        self.assertTrue(any(r[1] < 0 for r in doc['datasets']['negative']['rows']))
        self.assertEqual(to_html(doc)['html'].count('<svg '), 45)

    def test_pdf_previews(self):
        from .make_pdf_html import save_demos
        with TemporaryDirectory(dir=Path(__file__).with_name('out')) as directory:
            out = Path(directory)
            save_demos('pdf', out)
            self.assertEqual(len(list(out.glob('*_pdf.html'))), 4)
            for demo in (*DEMOS, demo_gallery):
                page = to_html(demo(), target='pdf')
                saved = (out / (demo.__name__ + '_pdf.html')).read_text()
                self.assertIn(page['html'], saved)
                self.assertNotIn('height:auto', page['css'])
                for svg in ET.fromstring(page['html']).findall('.//{*}svg'):
                    for dim in ('width', 'height'):
                        self.assertRegex(svg.get(dim), r'^[1-9]\d*px$')


class PrintLayout(unittest.TestCase):
    def test_target_widths(self):
        for demo, width in ((demo_report, 700), (demo_one_page, 505), (demo_deck, 1040),
                            (demo_gallery, 700)):
            for target in ('screen', 'pdf'):
                root = ET.fromstring(to_html(demo(), target=target)['html'])
                charts = root.findall('.//figure')
                self.assertTrue(charts)
                for chart in charts:
                    expected = width if target == 'pdf' else 720
                    self.assertEqual(chart[0].get('viewBox').split()[2], str(expected))
        doc = demo_one_page()
        del doc['blocks'][2]
        root = ET.fromstring(to_html(doc, target='pdf')['html'])
        self.assertEqual(root.find('.//figure')[0].get('width'), '1040px')

    def test_chart_text_fits(self):
        from biz_report_kit.kit.charts.base import measure
        for demo in (*DEMOS, demo_gallery):
            for target in ('pdf', 'screen'):
                root = ET.fromstring(to_html(demo(), target=target)['html'])
                for svg in root.findall('.//{*}svg'):
                    width, height = map(float, svg.get('viewBox').split()[2:])
                    for node in svg.findall('{*}text'):
                        x, y, size = (float(node.get(k)) for k in ('x', 'y', 'font-size'))
                        length = measure(node.text or '', size, target)
                        x -= length * {'middle': .5, 'end': 1, 'start': 0}[node.get('text-anchor')]
                        self.assertTrue(0 <= x <= width - length, (target, demo.__name__, node.text))
                        self.assertTrue(size <= y <= height - .2 * size, (target, demo.__name__, node.text))

    def test_landscape_summary(self):
        from .make_pdf_html import _print_preview
        doc = demo_one_page()
        pdf = to_html(doc, target='pdf')
        root = ET.fromstring(pdf['html'])
        pair = root.find("./div[@class='brk-pair']")
        self.assertEqual([figure[0].get('height') for figure in pair], ['300px', '300px'])
        group = root.find("./div[@class='brk-findings']")
        self.assertEqual(len(group.findall("p[@class='brk-finding']")), 3)
        self.assertGreater(list(root).index(group), list(root).index(pair))
        self.assertRegex(pdf['css'], r'brk-findings .brk-finding \{\s*display:table-cell')
        frame = Path(__file__).resolve().parents[2] / 'report/report_kit_templates.xml'
        footer = ET.parse(frame).find(".//div[@class='footer']")
        self.assertIn('border-top:1px solid #e2e8f0', footer.get('style'))
        self.assertIsNotNone(footer.find(".//span[@class='topage']"))
        self.assertIn('bottom:0', _print_preview(doc, pdf)['css'])

    def test_print_font(self):
        screen = to_html(demo_report())['css']
        pdf = to_html(demo_report(), target='pdf')['css']
        self.assertIn('@font-face', screen)
        self.assertIn('data:font/woff2', screen)
        self.assertNotIn('@font-face', pdf)
        self.assertNotIn('woff2', pdf)
        self.assertIn("font-family:'Inter', 'Noto Sans', 'DejaVu Sans', Arial, sans-serif", pdf)

    def test_kpi_inner_bar(self):
        doc = demo_one_page()
        pdf = to_html(doc, target='pdf')
        cards = ET.fromstring(pdf['html']).findall(".//div[@class='brk-card']")
        self.assertEqual(len(cards), 4)
        for card in cards:
            self.assertEqual(card[0].get('class'), 'brk-accent')
            self.assertEqual(card[0].get('style'), 'background-color:' + doc['brand']['accent'])
        self.assertIn('border:1px solid #e2e8f0; border-radius:6px', pdf['css'])
        self.assertIn('height:3px; border-radius:0', pdf['css'])

    def test_balanced_breaks(self):
        doc = demo_report()
        split = doc['blocks'].index({'type': 'page_break'})
        self.assertEqual(doc['blocks'][split + 1]['type'], 'heading')
        for target in ('screen', 'pdf'):
            before, after = to_html(doc, target=target)['html'].split('<div class="brk-break"></div>')
            self.assertEqual(before.count('<figure'), 2)
            self.assertEqual(after.count('<figure'), 1)
            self.assertEqual(after.count('<table'), 2)
            repeated = {'type': 'page_break'}
            extra = dict(doc, blocks=[repeated, repeated, *doc['blocks'][:split], repeated,
                                      *doc['blocks'][split:], repeated])
            self.assertEqual(to_html(extra, target=target), to_html(doc, target=target))

    def test_tables_separated(self):
        pdf = to_html(demo_report(), target='pdf')
        tables = ET.fromstring(pdf['html']).findall("./div[@class='brk-scroll']")
        self.assertEqual([node.find('table/caption').text for node in tables],
                         ['Monthly results', 'Orders by channel'])
        self.assertIn('.brk-scroll + .brk-scroll {padding-top:14px;}', pdf['css'])


if __name__ == '__main__':
    from .make_pdf_html import save_demos
    save_demos('screen')
