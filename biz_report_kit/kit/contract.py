"""Validate a version-one report before it reaches any output format.

Only the caller supplies figure and column labels, text cells, the brand name
and the as_at, generated_for and confidentiality fields. These values are
not digit-checked. CALLER_FIELDS uses dotted paths with * for a key/index.
All strings supplied in blocks are checked before adding any defaults.

A figure or dataset may supply source['display'], a list of at most 12
[label, value] pairs of already translated strings, each up to 120 characters.
Labels follow the wording rules. Values are caller-supplied cells and may
contain digits. Without display pairs only the row count may be shown.
Other source metadata is opaque and must never be printed.
"""
import base64
import math
import re
import unicodedata
from copy import deepcopy
from io import BytesIO

from .formats import FORMATS
from .pivot import AGGS, axis

CALLER_FIELDS = frozenset({
    'figures.*.label', 'datasets.*.columns.*.label', 'datasets.*.rows.*.*',
    'brand.name', 'meta.as_at', 'meta.generated_for', 'meta.confidentiality',
    'figures.*.source.display.*.1', 'datasets.*.source.display.*.1',
})
BLOCK_FIELDS = {
    'heading': {'level', 'text'}, 'text': {'text', 'role'}, 'kpis': {'items'},
    'chart': {'chart', 'dataset', 'title', 'subtitle', 'x', 'series', 'x_title', 'y_title'},
    'table': {'dataset', 'title', 'subtitle'},
    'pivot': {'dataset', 'title', 'subtitle', 'rows', 'cols', 'value', 'agg', 'label'},
    'page_break': set(), 'notes': {'items'},
}
OPTION_FIELDS = {
    'chart': {'sort', 'top', 'keep_orientation', 'band', 'target', 'x_title', 'y_title'},
    'table': {'total_row', 'zebra'}, 'pivot': {'row_totals', 'col_totals'},
}
CJK_NUMERALS = frozenset('〇一二三四五六七八九十百千万億')
PALETTE = ['#4f46e5', '#0ea5e9', '#22c55e', '#f59e0b', '#ef4444', '#8b5cf6', '#14b8a6', '#64748b']
CHARTS = ('bar', 'bar_h', 'bar_stacked', 'bar_grouped', 'line', 'area', 'combo',
          'pie', 'donut', 'waterfall', 'heatmap', 'scatter', 'sparkline', 'bullet', 'trend_band')
TOKEN = re.compile(r'\{\{fig:([^{}\s]+)\}\}')
INVALID_TEXT = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]')
TONES = ('up_good', 'up_bad', 'down_good', 'down_bad', 'neutral')


class ReportError(ValueError):
    def __init__(self, messages):
        self.messages = list(messages)
        super().__init__('\n'.join(self.messages))


def tokens(text):
    return TOKEN.findall(text)


def require(condition, message):
    if not condition:
        raise ReportError([message])


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _list(value):
    if not isinstance(value, list):
        raise TypeError
    return value


def _string(value):
    if not isinstance(value, str) or INVALID_TEXT.search(value):
        raise TypeError
    return value


def _json(value, _):
    # Includes opaque source metadata. No executable objects, non-finite numbers or invalid XML.
    if isinstance(value, dict):
        for key, item in value.items():
            _string(key)
            _json(item, _)
    elif isinstance(value, list):
        for item in value:
            _json(item, _)
    elif isinstance(value, str):
        _string(value)
    elif type(value) in (int, float):
        # Compare before converting large integers to a float.
        if not abs(value) <= 10**15:
            raise ReportError([_('This report has a number that is too large to show.')])
    elif value is not None and type(value) is not bool:
        raise TypeError


def logo_url(raw, translate=None):
    if not raw:
        return ''
    _ = translate or str
    from PIL import Image
    error = _('Choose a PNG or JPEG logo up to one megabyte.')
    require(len(raw) <= 1398130, error)
    try:
        prefix, sep, encoded = raw.partition(',')
        data = base64.b64decode(encoded if sep else raw, validate=True)
        require(len(data) <= 1024 ** 2, error)
        with Image.open(BytesIO(data), formats=('PNG', 'JPEG')) as image:
            mime = {'PNG': 'png', 'JPEG': 'jpeg'}[image.format]
            image.verify()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise ReportError([error]) from None
    expected = f'data:image/{mime};base64'
    require(not sep or prefix == expected, error)
    return expected + ',' + base64.b64encode(data).decode('ascii')


def _spec(spec, field, _):
    kind = spec[field]
    require(kind in FORMATS, _('Choose a supported number or text format.'))
    places = spec.get('decimals', 0)
    require(type(places) is int and 0 <= places <= 20, _('Check the number of decimal places.'))
    if 'currency' in spec:
        require(re.fullmatch('[A-Z]{3}', spec['currency']), _('Check the currency code.'))
    if 'label' in spec:
        _string(spec['label'])


def _column(dataset, key, _, numeric=False):
    for spec in dataset['columns']:
        if spec['key'] == key:
            require(not numeric or spec['type'] != 'text', _('Choose a column with numbers.'))
            return spec
    raise ReportError([_('This report points to a column that is not in it.')])


def check_pivot(dataset, rows, cols, value, agg, options, _):
    require(_list(rows) and isinstance(cols, list), _('Choose how to group the rows.'))
    for key in rows + cols:
        _column(dataset, key, _)
    require(agg in AGGS, _('Choose how to add up the figures.'))
    _column(dataset, value, _, numeric=agg != 'count')
    keys = [s['key'] for s in dataset['columns']]
    indexes = [keys.index(k) for k in cols]
    width = len(rows) + len({axis(r, indexes) for r in dataset['rows']})
    require(width + int(options.get('row_totals', True)) <= 200,
            _('This summary has too many columns. Choose fewer groups.'))


def _dataset(ds, _):
    columns = _list(ds['columns'])
    require(columns, _('Choose a column for each table.'))
    keys = set()
    for column in columns:
        key = _string(column['key'])
        require(key and key not in keys, _('Give each column a different name.'))
        keys.add(key)
        column.setdefault('label', key)
        _spec(column, 'type', _)
        require(column.get('format', column['type']) == column['type'], _('Check the column format.'))
    for row in ds['rows']:
        require(len(_list(row)) == len(columns), _('Check the number of cells in each row.'))
        for v, spec in zip(row, columns):
            require(_number(v) if spec['type'] != 'text' else isinstance(v, str),
                    _('A value does not match its column. Check the table.'))
    for key, agg in ds.get('totals', {}).items():
        _column(ds, key, _, numeric=agg != 'none')
        require(agg in ('sum', 'avg', 'none'), _('Check how the table totals are worked out.'))


def _check(doc, _):
    require(type(doc['version']) is int and doc['version'] == 1, _('Choose a supported report version.'))
    meta = doc['meta']
    meta.setdefault('kind', 'report')
    meta.setdefault('lang', 'en_US')
    require(meta['kind'] in ('report', 'one_page', 'deck'), _('Choose a report, summary or slide deck.'))
    require(_string(meta['title']).strip(), _('Give this report a title.'))
    for key in ('subtitle', 'as_at', 'generated_for', 'generated_at', 'confidentiality'):
        _string(meta.setdefault(key, ''))
    _string(meta['lang'])
    literals = sorted((_string(x) for x in _list(meta.get('allowed_literals', []))), key=len, reverse=True)
    require(len(literals) <= 10 and all(len(x.strip()) >= 4 and any(c.isalpha() for c in x)
                                        for x in literals),
            _('Use up to ten exceptions. Each needs a letter and at least four characters.'))
    brand = doc.setdefault('brand', {})
    _string(brand.setdefault('name', ''))
    logo_url(_string(brand.setdefault('logo_png_b64', '')), _)
    brand['font'] = 'Inter'
    brand.setdefault('primary', PALETTE[0])
    brand.setdefault('accent', PALETTE[1])
    if 'palette' not in brand or brand['palette'] == []:
        brand['palette'] = [brand['primary'], brand['accent'], *PALETTE[2:]]
    for color in [brand['primary'], brand['accent'], *_list(brand['palette'])]:
        require(re.fullmatch('#[a-fA-F0-9]{6}', color), _('Check the report colours.'))
    figures, datasets = doc.setdefault('figures', {}), doc.setdefault('datasets', {})

    def figure(key):
        require(key in figures, _('This report points to a figure that is not in it.'))

    def wording(text):
        for key in tokens(_string(text)):
            figure(key)
        rest = TOKEN.sub(' ', text)
        require('{' not in rest and '}' not in rest, _('This report points to a figure that is not in it.'))
        for literal in literals:
            if literal:
                rest = rest.replace(literal, ' ')
        require(not any(unicodedata.category(c).startswith('N') or c in CJK_NUMERALS for c in rest), _(
            'This report has a number typed into its wording. Numbers must come from the figures.'))

    def source_display(item):
        source = item.get('source')
        if not isinstance(source, dict) or 'display' not in source:
            return
        pairs = _list(source['display'])
        require(len(pairs) <= 12, _('Use up to twelve lines for the source.'))
        for pair in pairs:
            require(len(_list(pair)) == 2, _('Give each source line a label and a value.'))
            label, value = pair
            require(len(_string(label)) <= 120 and len(_string(value)) <= 120,
                    _('Shorten the source label or value.'))
            wording(label)

    wording(meta['title'])
    wording(meta['subtitle'])
    for key, spec in figures.items():
        require(key and _number(spec['value']), _('Check the values in the report.'))
        _spec(spec, 'format', _)
        require(spec['format'] != 'text', _('Choose a number format for each figure.'))
        spec.setdefault('label', key)
        source_display(spec)
    for dataset in datasets.values():
        _dataset(dataset, _)
        source_display(dataset)

    def check_strings(value):
        if isinstance(value, str):
            wording(value)
        elif isinstance(value, list):
            for item in value:
                check_strings(item)
        elif isinstance(value, dict):
            for item in value.values():
                check_strings(item)

    def fields(value, allowed):
        require(isinstance(value, dict) and value.keys() <= allowed,
                _('Remove the extra setting from this part of the report.'))

    def check_block(block):
        kind = block['type']
        require(kind in BLOCK_FIELDS, _('This report has a part we cannot show.'))
        fields(block, BLOCK_FIELDS[kind] | {'type', 'options'})
        options = block.setdefault('options', {})
        fields(options, OPTION_FIELDS.get(kind, set()))
        for obj in (block, options):
            for key in ('title', 'subtitle', 'text', 'label', 'x_title', 'y_title'):
                if key in obj:
                    _string(obj[key])
        for flag in ('row_totals', 'col_totals', 'total_row', 'zebra', 'keep_orientation'):
            if type(options.get(flag, False)) is not bool:
                raise TypeError
        if kind == 'page_break':
            return
        if kind in ('heading', 'text'):
            _string(block['text'])
            if kind == 'heading':
                require(type(block.get('level', 1)) is int and 1 <= block.get('level', 1) <= 6,
                        _('Check the heading level.'))
            else:
                require(block.setdefault('role', 'body') in ('finding', 'body', 'note', 'commentary'),
                        _('Choose how to show this text.'))
            return
        if kind == 'notes':
            for note in _list(block['items']):
                _string(note)
            return
        if kind == 'kpis':
            for item in _list(block['items']):
                fields(item, {'figure', 'delta', 'tone', 'sparkline', 'caption'})
                if 'caption' in item:
                    _string(item['caption'])
                figure(item['figure'])
                if 'delta' in item:
                    figure(item['delta'])
                require(item.get('tone', 'neutral') in TONES, _('Choose how to show the change.'))
                if 'sparkline' in item:
                    spark = item['sparkline']
                    require(spark.get('type', 'chart') == 'chart' and spark.get('chart', 'sparkline') == 'sparkline',
                            _('Choose a small line chart for this figure.'))
                    spark.update(type='chart', chart='sparkline')
                    if 'series' not in spark and 'key' in spark:
                        spark['series'] = [{'key': spark.pop('key')}]
                    check_block(spark)
            return
        require(block.get('dataset') in datasets, _('This report points to a table that is not in it.'))
        ds = datasets[block['dataset']]
        if kind == 'pivot':
            check_pivot(ds, block['rows'], block['cols'], block['value'], block['agg'], options, _)
        if kind != 'chart':
            return
        chart = block.get('chart')
        require(chart in CHARTS, _('Choose a supported chart.'))
        _column(ds, block.get('x'), _)
        require(_list(block['series']), _('Choose a column to show on the chart.'))
        require(chart != 'combo' or len(block['series']) >= 2,
                _('A combined chart needs two sets of numbers.'))
        for s in block['series']:
            fields(s, {'key', 'label'})
            _column(ds, s.get('key'), _, numeric=True)
            if 'label' in s:
                _string(s['label'])
        require(options.get('sort') in (None, 'asc', 'desc'), _('Check the order of the chart.'))
        require(type(options.get('top', 1)) is int and options.get('top', 1) > 0,
                _('Choose how many items to show.'))
        if chart == 'trend_band' or 'band' in options:
            band = options.get('band', {'low': 'low', 'high': 'high'})
            if isinstance(band, list) and len(band) == 2:
                band = dict(zip(('low', 'high'), band))
            fields(band, {'low', 'high'})
            for side in ('low', 'high'):
                _column(ds, band.get(side), _, numeric=True)
            options['band'] = band
        if 'target' in options:
            _column(ds, options['target'], _, numeric=True)

    for block in doc['blocks']:
        check_strings(block)
        check_block(block)
    return doc


def validate(doc, translate=None):
    """Return a normalised copy. Caller-owned objects are never modified."""
    _ = translate or str
    try:
        # Check sizes before copying or walking every cell in an over-limit document.
        require(len(_list(doc['blocks'])) <= 60, _('This report has too many parts. Choose fewer parts.'))
        datasets = doc.get('datasets', {})
        require(len(datasets) <= 40, _('This report has too many tables. Choose fewer tables.'))
        for ds in datasets.values():
            require(len(_list(ds['rows'])) <= 5000,
                    _('Keep each table to five thousand rows or fewer.'))
        _json(doc, _)
        return _check(deepcopy(doc), _)
    except ReportError:
        raise
    except (KeyError, AttributeError, TypeError, ValueError, IndexError, OverflowError, RecursionError):
        raise ReportError([_('Some report details are missing or incorrect. Check the report.')]) from None
