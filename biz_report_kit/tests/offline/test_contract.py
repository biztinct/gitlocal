import base64
from copy import deepcopy
from io import BytesIO
import unittest

from PIL import Image

from biz_report_kit.kit.contract import ReportError, tokens, validate, logo_url
from biz_report_kit.kit.demo import demo_report
from biz_report_kit.kit.html import to_html

DIGIT = 'This report has a number typed into its wording. Numbers must come from the figures.'
UNKNOWN = 'This report points to a figure that is not in it.'


class Contract(unittest.TestCase):
    def setUp(self):
        self.doc = demo_report()
        self.blocks = self.doc['blocks']
        self.kpi = self.blocks[0]['items'][0]
        self.chart = self.blocks[1]
        self.ds = self.doc['datasets']['monthly']
        self.pivot = next(b for b in self.blocks if b['type'] == 'pivot')

    def refused(self, message=None):
        with self.assertRaises(ReportError) as result:
            validate(self.doc)
        self.assertIsInstance(result.exception.messages, list)
        if message:
            self.assertEqual(result.exception.messages, [message])

    def test_digit(self):
        self.blocks[3]['text'] = 'Up by 10%'
        self.refused(DIGIT)

    def test_unicode(self):
        for digit in ['٢', '４', '²']:
            self.doc['meta']['title'] = digit
            self.refused(DIGIT)

    def test_literals(self):
        self.doc['meta'].update(title='In Q1 2026', allowed_literals=['Q1 2026', 'June 2026'])
        validate(self.doc)
        self.blocks[-1]['items'].append('Q1 2026 8')
        self.refused(DIGIT)

    def test_token(self):
        self.doc['figures']['f2'] = self.doc['figures']['total']
        self.chart['title'] = '{{fig:f2}}: {{fig:june}}'
        self.assertEqual(tokens(self.chart['title']), ['f2', 'june'])
        validate(self.doc)

    def test_mutation(self):
        original = deepcopy(self.doc)
        normal = validate(self.doc)
        self.assertEqual(self.doc, original)
        self.assertEqual(validate(normal), normal)

    def test_unknown_token(self):
        self.blocks[3]['text'] = '{{fig:unknown}}'
        self.refused(UNKNOWN)

    def test_unknown_kpi(self):
        self.kpi['figure'] = 'missing'
        self.refused(UNKNOWN)

    def test_unknown_delta(self):
        self.kpi['delta'] = 'missing'
        self.refused(UNKNOWN)

    def test_unknown_spark(self):
        self.kpi['sparkline']['key'] = 'missing'
        self.refused()

    def test_unknown_dataset(self):
        self.chart['dataset'] = 'missing'
        self.refused()

    def test_unknown_x(self):
        self.chart['x'] = 'missing'
        self.refused()

    def test_unknown_series(self):
        self.chart['series'][0]['key'] = 'missing'
        self.refused()

    def test_unknown_band(self):
        self.chart.update(chart='trend_band', options={'band': {'low': 'missing', 'high': 'high'}})
        self.refused()

    def test_unknown_target(self):
        self.chart.update(chart='bullet', options={'target': 'missing'})
        self.refused()

    def test_unknown_total(self):
        self.ds['totals']['missing'] = 'sum'
        self.refused()

    def test_unknown_pivot(self):
        for field in ('rows', 'cols', 'value', 'agg'):
            original = self.pivot[field]
            self.pivot[field] = ['bad'] if isinstance(original, list) else 'bad'
            self.refused()
            self.pivot[field] = original

    def test_unknown_kind(self):
        self.chart['chart'] = 'bad'
        self.refused()

    def test_unknown_block(self):
        self.chart['type'] = 'bad'
        self.refused()

    def test_unknown_format(self):
        self.doc['figures']['total']['format'] = 'bad'
        self.refused()

    def test_unknown_column_format(self):
        self.ds['columns'][1]['type'] = 'bad'
        self.refused()

    def test_too_many_blocks(self):
        self.doc['blocks'] = [{'type': 'page_break'}] * 60
        validate(self.doc)
        self.doc['blocks'].append({'type': 'page_break'})
        self.refused()

    def test_too_many_datasets(self):
        self.doc['datasets'].update({str(n): self.ds for n in range(38)})
        self.refused()

    def test_too_many_rows(self):
        self.ds['rows'] = self.ds['rows'][:1] * 5000
        validate(self.doc)
        self.ds['rows'].append(self.ds['rows'][0])
        self.refused()

    def test_too_many_pivot_columns(self):
        rows = self.doc['datasets']['channels']['rows']
        rows[:] = [['Month', str(n), 1] for n in range(198)]
        validate(self.doc)
        rows.append(['Month', 'extra', 1])
        self.refused()

    def test_errors_translated(self):
        self.doc['meta']['title'] = '7'
        with self.assertRaises(ReportError) as exc:
            validate(self.doc, lambda s: 'translated ' + s)
        self.assertEqual(exc.exception.messages, ['translated ' + DIGIT])

    def test_shape(self):
        for bad in [None, {}, self.blocks, dict(self.doc, blocks=[None]), dict(self.doc, version=True)]:
            with self.assertRaises(ReportError):
                validate(bad)

    def test_numbers(self):
        for v in [float('nan'), float('inf'), '123', True]:
            self.ds['rows'][0][1] = v
            self.refused()

    def test_colors(self):
        for key in ('primary', 'accent', 'palette'):
            self.doc['brand'][key] = ['red'] if key == 'palette' else '#fff;display:none'
            self.refused()
            self.doc['brand'].pop(key)

    def test_bad_logo(self):
        for value in ['data:image/svg+xml;base64,PHN2Zz4=', 'AAAA', 'A' * 1400000, 'https://example.org']:
            self.doc['brand']['logo_png_b64'] = value
            self.refused()

    def test_logo(self):
        for kind in ('PNG', 'JPEG'):
            stream = BytesIO()
            Image.new('RGB', (2, 2)).save(stream, kind)
            raw = base64.b64encode(stream.getvalue()).decode()
            url = f'data:image/{kind.lower()};base64,' + raw
            self.assertEqual(logo_url(raw), url)
            self.doc['brand']['logo_png_b64'] = url
            self.assertIn(url, to_html(self.doc)['html'])

    def test_block_strings(self):
        for obj, key in ((self.chart['series'][0], 'label'), (self.chart, 'x_title'),
                         (self.chart['options'], 'y_title'), (self.chart, 'title'),
                         (self.pivot, 'label'), (self.kpi, 'caption'), (self.blocks[-1]['items'], 0)):
            with self.subTest(key=key):
                prior = obj[key] if isinstance(obj, list) or key in obj else None
                obj[key] = 'Typed 17'
                self.refused(DIGIT)
                if prior is None:
                    del obj[key]
                else:
                    obj[key] = prior
        validate(self.doc)

    def test_literals_limits(self):
        self.doc['meta']['subtitle'] = ''
        for invalid in (['Q12'], ['1234'], ['Q1  '], ['Season'] * 11):
            self.doc['meta']['allowed_literals'] = invalid
            self.refused()
        self.doc['meta'].update(title='Q123', allowed_literals=['Q123'] * 10)
        validate(self.doc)

    def test_numerals(self):
        for numeral in '½Ⅻ〇一二三四五六七八九十百千万億':
            self.chart['title'] = 'Change ' + numeral
            self.refused(DIGIT)

    def test_braces(self):
        for malformed in ('{{ fig:total }}', '{fig:total}', '{{FIG:total}}', '{{fig:}}',
                          '{{fig:total}}}', 'a{', 'b}', '{{fig:total }', '{{fig:total}}{'):
            self.kpi['caption'] = malformed
            self.refused(UNKNOWN)

    def test_source_display_bounds(self):
        pairs = [['A'*120, '9'*120] for _ in range(12)]
        for item in (self.doc['figures']['total'], self.ds):
            item['source'] = {'display': pairs}
        self.assertEqual(validate(self.doc)['figures']['total']['source']['display'], pairs)

    def test_source_display_shape(self):
        for target in (self.doc['figures']['total'], self.ds):
            for display in (None, {}, 'label', ['ab'], [['a']], [['a', 'b', 'c']], [[1, 'b']],
                            [['a', 1]], [['a'*121, 'b']], [['a', 'b'*121]], [['a', 'b']]*13):
                with self.subTest(display=display):
                    target['source'] = {'display': display}
                    self.refused()
            target.pop('source')

    def test_source_display_wording(self):
        for target in (self.doc['figures']['total'], self.ds):
            target['source'] = {'display': [['Team ２', 'Team 27']]}
            self.refused(DIGIT)
            target['source']['display'] = [['Team', 'Team 27']]
            validate(self.doc)

    def test_caller_fields(self):
        from biz_report_kit.kit.contract import CALLER_FIELDS
        self.assertEqual(CALLER_FIELDS, {'brand.name', 'figures.*.label', 'datasets.*.columns.*.label',
                                         'datasets.*.rows.*.*', 'meta.as_at', 'meta.generated_for',
                                         'meta.confidentiality', 'figures.*.source.display.*.1',
                                         'datasets.*.source.display.*.1'})
        self.ds['columns'][1]['label'] = 'Units 55'
        self.ds['rows'][0][0] = 'Team 22'
        self.doc['figures']['total']['label'] = 'Total 17'
        self.doc['brand']['name'] = 'Studio 5'
        self.doc['meta'].update(as_at='2026', generated_for='Team 3', confidentiality='Level 7')
        html = to_html(validate(self.doc))['html']
        for label in ('Units 55', 'Team 22', 'Total 17', 'Studio 5', 'Team 3', 'Level 7'):
            self.assertIn(label, html)

    def test_extra_keys(self):
        for obj in (self.chart, self.chart['options'], self.chart['series'][0], self.kpi,
                    self.kpi['sparkline'], self.pivot, self.pivot['options'], self.blocks[-1]):
            obj['unsupported'] = 'ignored'
            self.refused('Remove the extra setting from this part of the report.')
            del obj['unsupported']

    def test_value_bound(self):
        for bad in (float('nan'), float('inf'), -float('inf'), 10**15 + 1, -10**15 - 1, 10**500):
            for obj, key in ((self.doc['figures']['total'], 'value'), (self.ds['rows'][0], 1)):
                obj[key] = bad
                self.refused('This report has a number that is too large to show.')
                obj[key] = -10**15
        validate(self.doc)

    def test_combo_requires_pair(self):
        self.chart['chart'] = 'combo'
        self.refused('A combined chart needs two sets of numbers.')
