import unittest
from xml.etree import ElementTree as ET
from biz_report_kit.kit.charts import draw
from biz_report_kit.kit.charts.base import nice_ticks, wrap
from biz_report_kit.kit.contract import CHARTS, ReportError
from biz_report_kit.kit.demo import demo_report


class Charts(unittest.TestCase):
    def setUp(self):
        self.doc = demo_report()
        self.block = self.doc['blocks'][1]
        self.rows = self.doc['datasets']['monthly']['rows']

    def test_ticks(self):
        self.assertEqual(nice_ticks(0, 12), [0, 2.5, 5, 7.5, 10, 12.5])
        for low, high in [(0, 0), (-10, -2), (-8, 17), (0, .001)]:
            ticks = nice_ticks(low, high)
            self.assertLessEqual(ticks[0], low)
            self.assertGreaterEqual(ticks[-1], high)
            self.assertGreater(len(ticks), 1)

    def test_wrap(self):
        lines = wrap('A very long category that should not take up three lines', 50)
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[-1].endswith('…'))

    def test_auto_horizontal(self):
        self.rows[0][0] = 'A much longer category'
        self.assertEqual(draw(self.block, self.doc), draw(dict(self.block, chart='bar_h'), self.doc))
        self.block['options'] = {'keep_orientation': True}
        self.assertNotEqual(draw(self.block, self.doc), draw(dict(self.block, chart='bar_h'), self.doc))

    def test_pie_other(self):
        self.rows *= 4
        svg = draw(dict(self.block, chart='pie'), self.doc, lambda s: 'Remaining' if s == 'Other' else s)
        self.assertIn('Remaining', svg)
        self.assertEqual(svg.count('<path '), 6)
        self.assertIn('data-rows=', svg)

    def test_sort(self):
        block = dict(self.block, options={'sort': 'desc', 'top': 1})
        svg = draw(block, self.doc)
        self.assertIn('data-row="5"', svg)
        self.assertNotIn('data-row="0"', svg)

    def test_external_block(self):
        with self.assertRaises(ReportError):
            draw(dict(self.block, title='12'), self.doc)

    def test_bad_document(self):
        self.doc['blocks'][-1]['items'].append('12')
        with self.assertRaises(ReportError):
            draw(self.block, self.doc)


def chart_case(kind, scenario):
    def test(self):
        block = dict(self.block, chart=kind)
        if kind in ('bar_stacked', 'bar_grouped', 'combo', 'heatmap', 'bullet'):
            block['series'] = [{'key': 'orders'}, {'key': 'plan'}]
        if kind == 'scatter':
            block['x'] = 'plan'
        if scenario == 'empty':
            self.rows.clear()
        elif scenario == 'single':
            del self.rows[1:]
        elif scenario == 'negative':
            self.rows[0][1] *= -1
        elif scenario == 'many':
            self.rows[:] = [[str(i), i + 1, i + 2, i, i + 3, .5] for i in range(200)]
        svg = draw(block, self.doc)
        root = ET.fromstring(svg)
        self.assertEqual(root.get('role'), 'img')
        self.assertEqual(root.get('aria-label'), block['title'])
        self.assertEqual(svg, draw(block, self.doc))
        if scenario == 'empty':
            self.assertIn('Nothing to show for this period.', svg)
        elif scenario != 'negative' or kind not in ('pie', 'donut'):
            self.assertIn('data-ds="monthly"', svg)
            self.assertIn('data-col="orders"', svg)
            self.assertIn('data-row="0"', svg)
    return test


for chart in CHARTS:
    for scenario in ('normal', 'empty', 'single', 'negative', 'many'):
        setattr(Charts, f'test_{chart}_{scenario}', chart_case(chart, scenario))


class ChartReview(unittest.TestCase):
    def setUp(self):
        self.doc = demo_report()
        self.block = self.doc['blocks'][1]
        self.rows = self.doc['datasets']['monthly']['rows']

    def test_largest_slices(self):
        self.rows[:] = [[f'Group {i}', v, v, v, v, .3] for i, v in enumerate([1, 40, 20, 2, 80, 20, 9, 50])]
        for kind in ('pie', 'donut'):
            root = ET.fromstring(draw(dict(self.block, chart=kind), self.doc))
            labels = [n.text for n in root.findall('{*}text') if n.get('x') == '390.00']
            self.assertEqual(labels, ['Group 1', 'Group 2', 'Group 4', 'Group 5', 'Group 7', 'Other'])
            other = root.find("{*}text[@data-rows='0,3,6']")
            self.assertEqual(other.text, '12')

    def test_many_bars(self):
        self.rows[:] = [[f'Group {i}', i, i + 1, i, i, .5] for i in range(50)]
        for kind in ('bar', 'bar_grouped', 'bar_stacked'):
            block = dict(self.block, chart=kind)
            if kind != 'bar':
                block['series'] = [{'key': 'orders'}, {'key': 'plan'}]
            root = ET.fromstring(draw(block, self.doc))
            self.assertLessEqual(int(root.get('width')), 1400)
            self.assertIn('Other', [n.text for n in root.findall('{*}text')])
            marks = root.findall("*[@data-col='orders']")
            self.assertEqual(len(marks), 40)
            self.assertEqual([int(n.get('data-row')) for n in marks[:-1]], list(range(11, 50)))
            self.assertEqual(marks[-1].get('data-rows'), ','.join(map(str, range(11))))
            explicit = ET.fromstring(draw(dict(block, options={'top': 43}), self.doc))
            self.assertEqual(len(explicit.findall("*[@data-col='orders']")), 43)
            self.assertNotIn('Other', list(explicit.itertext()))

    def test_extreme_inputs(self):
        for values in ((0, 5e-324), (10**15, 10**15 - .125), (-10**15, 10**15), (0, 0)):
            self.rows[:] = [['Group', v, v, v, v, v] for v in values]
            for kind in CHARTS:
                block = dict(self.block, chart=kind)
                if kind == 'combo':
                    block['series'] = [{'key': 'orders'}, {'key': 'plan'}]
                svg = draw(block, self.doc)
                self.assertNotRegex(svg, r'(?i)\b(inf|nan)\b')
                ET.fromstring(svg)

    def test_end_labels(self):
        for n in (6, 100):
            self.rows[:] = [[str(i), i, i, i, i, i] for i in range(n)]
            for kind in ('line', 'area', 'combo'):
                block = dict(self.block, chart=kind, series=[{'key': 'orders'}, {'key': 'plan'}])
                root = ET.fromstring(draw(block, self.doc))
                labels = root.findall('{*}text[@data-row]')
                self.assertEqual([v.get('data-row') for v in labels], [str(n-1)] * 2)
                self.assertGreaterEqual(abs(float(labels[0].get('y')) - float(labels[1].get('y'))), 14)

    def test_label_boxes(self):
        from biz_report_kit.kit.charts.base import labels_overlap, measure
        from biz_report_kit.kit.demo import demo_deck, demo_one_page
        self.assertTrue(labels_overlap([(0, 0, 5, 5), (4, 4, 3, 5)]))
        self.assertFalse(labels_overlap([(0, 0, 5, 5), (5, 0, 5, 5)]))
        self.rows[:] = [['Group', 10**15, 0, 0, 0, 0]] * 8
        for doc in (self.doc, demo_report(), demo_deck(), demo_one_page()):
            for block in doc['blocks']:
                if block.get('chart') not in ('line', 'area', 'combo', 'bar', 'bar_h', 'bar_grouped', 'bar_stacked'):
                    continue
                labels = ET.fromstring(draw(block, doc)).findall('{*}text[@data-row]')
                boxes = []
                for label in labels:
                    width = measure(label.text)
                    boxes.append((float(label.get('x')) - width/2, float(label.get('y')) - 11, width, 14))
                self.assertFalse(labels_overlap(boxes))
                if block is self.block:
                    self.assertTrue(0 < len(labels) < 8)


class PrintGeometry(unittest.TestCase):
    def setUp(self):
        self.doc = demo_report()
        self.bar = self.doc['blocks'][1]

    def test_native_widths(self):
        for width in (505, 700, 1040):
            for kind in CHARTS:
                with self.subTest(kind=kind, width=width):
                    block = dict(self.bar, chart=kind)
                    if kind in ('combo', 'bullet', 'heatmap', 'bar_stacked', 'bar_grouped'):
                        block['series'] = [{'key': 'orders'}, {'key': 'plan'}]
                    root = ET.fromstring(draw(block, self.doc, target='pdf', width=width))
                    self.assertEqual(root.get('width'), f'{width}px')
                    self.assertEqual(root.get('viewBox').split()[2], str(width))
                    self.assertEqual(root.get('height'), root.get('viewBox').split()[3] + 'px')
                    for mark in root:
                        for attr in ('x', 'cx', 'x1', 'x2'):
                            if attr in mark.attrib:
                                self.assertTrue(0 <= float(mark.get(attr)) <= width, (kind, mark.attrib))
            grid = ET.fromstring(draw(self.bar, self.doc, target='pdf', width=width)).find('{*}line')
            self.assertEqual(float(grid.get('x2')), width - 32)

    def test_grid_hairlines(self):
        for target in ('screen', 'pdf'):
            root = ET.fromstring(draw(self.bar, self.doc, target=target))
            lines = root.findall('{*}line')
            self.assertGreater(len(lines), 2)
            for i, line in enumerate(lines):
                self.assertEqual(line.get('stroke-width'), '1')
                self.assertEqual(line.get('shape-rendering'), 'crispEdges')
                self.assertEqual(line.get('stroke'), '#94a3b8' if i == 0 else '#e2e8f0')
                self.assertEqual(line.get('y1'), line.get('y2'))

    def test_white_label_backing(self):
        from biz_report_kit.kit.charts.base import measure
        for target in ('screen', 'pdf'):
            marks = list(ET.fromstring(draw(self.bar, self.doc, target=target)))
            last_grid = max(i for i, node in enumerate(marks) if node.tag.endswith('}line'))
            labels = [i for i, node in enumerate(marks) if node.text in ('180', '190')]
            self.assertEqual(len(labels), 2)
            for i in labels:
                self.assertGreater(i - 1, last_grid)
                rect, text = marks[i - 1], marks[i]
                self.assertTrue(rect.tag.endswith('}rect'))
                self.assertEqual(rect.get('fill'), '#ffffff')
                self.assertGreater(float(rect.get('rx')), 0)
                self.assertGreater(float(rect.get('width')), measure(text.text, target=target))
                self.assertAlmostEqual(float(rect.get('x')) + float(rect.get('width')) / 2,
                                       float(text.get('x')), places=1)
                self.assertLess(float(rect.get('y')), float(text.get('y')))
                self.assertGreater(float(rect.get('y')) + float(rect.get('height')), float(text.get('y')))

    def test_fallback_metrics(self):
        from biz_report_kit.kit.charts.base import measure
        text = 'September'
        self.assertAlmostEqual(measure(text, target='pdf'), 1.08 * measure(text))
        self.assertEqual(wrap(text, measure(text) + 1), [text])
        self.assertEqual(len(wrap(text, measure(text) + 1, target='pdf')), 2)
        root = ET.fromstring(draw(self.bar, self.doc, target='pdf'))
        self.assertEqual(root.get('font-family'), "'Inter', 'Noto Sans', 'DejaVu Sans', Arial, sans-serif")
