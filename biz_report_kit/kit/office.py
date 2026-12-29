"""Presentation helpers shared by the three in-memory Office writers."""
from datetime import datetime, timezone
from io import BytesIO
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED

from .charts import _draw
from .charts.base import Canvas, largest, plain
from .contract import TOKEN
from .formats import SYMBOLS, figure_text, format_value
from .pivot import aggregate, pivot


class Pictures:
    """One converter per export. Stop on failure and report missing full charts."""
    def __init__(self, doc, translate, convert):
        self.doc, self._, self.convert = doc, translate, convert
        self.failed = 0

    def draw(self, block, width, height, small=False):
        if self.convert is not None:
            svg = _draw(block, self.doc, self._, target='pdf', width=width, height=height, inline=small)
            data, real = self.convert(svg, width)
            if real:
                return data
            self.convert = None
        if not small:
            self.failed += 1
        return None

    def note(self):
        if not self.failed:
            return ''
        message = (self._('%s chart could not be drawn.') if self.failed == 1
                   else self._('%s charts could not be drawn.'))
        return message % self.failed


def long_date(value, _):
    """Show supplied ISO dates in words without depending on the system locale."""
    if not value:
        return ''
    try:
        stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return value
    zone = ''
    if stamp.tzinfo:
        stamp = stamp.astimezone(timezone.utc)
        zone = ' ' + _('UTC')
    month = (_('January'), _('February'), _('March'), _('April'), _('May'), _('June'),
             _('July'), _('August'), _('September'), _('October'), _('November'), _('December'))[stamp.month-1]
    day = _('%(day)s %(month)s %(year)s') % {
        'day': stamp.day, 'month': month, 'year': stamp.year}
    if len(value) <= 10:
        return day
    time = stamp.strftime('%H:%M:%S' if stamp.second else '%H:%M')
    return _('%(date)s at %(time)s') % {'date': day, 'time': time + zone}


def rgb(color):
    return color.lstrip('#').upper()


def literal_strings(sheet):
    # XlsxWriter also recognizes array formulas in braces, even with auto-formulas off.
    sheet.add_write_handler(str, lambda ws, row, col, text, *fmt: ws.write_string(row, col, text, *fmt))
    return sheet


def label_above(c, row, index):
    if len(c.keys) == 2:
        first, second = (c.val(row, k) for k in c.keys)
        return (first >= second) == (index == 0)
    return index % 2 == 0


def number_format(spec):
    kind = spec.get('format', spec.get('type'))
    if kind == 'text':
        return '@'
    code = spec.get('currency', '')
    places = spec.get('decimals', {'integer': 0, 'percent': 1,
                                   'money': 0 if code == 'VND' else 2}.get(kind, 2))
    fmt = '#,##0' + ('.' + '0' * places if places else '')
    if kind == 'percent':
        fmt += '%'
    if kind == 'money' and code:
        fmt = fmt + '" ₫"' if code == 'VND' else '"' + SYMBOLS.get(code, code + ' ') + '"' + fmt
    return fmt + ';"−"' + fmt


def runs(text, doc):
    """Yield literal and emphasized (figure) fragments without interpreting markup."""
    start = 0
    for match in TOKEN.finditer(text):
        if start < match.start():
            yield text[start:match.start()], False
        yield figure_text(doc, match[1]), True
        start = match.end()
    if start < len(text):
        yield text[start:], False


def created(doc):
    try:
        stamp = datetime.fromisoformat(doc['meta']['generated_at'].replace('Z', '+00:00'))
    except ValueError:
        return datetime(2000, 1, 1)
    return stamp.astimezone(timezone.utc).replace(tzinfo=None) if stamp.tzinfo else stamp


def properties(file, doc):
    props = file.core_properties
    props.title = plain(doc['meta']['title'], doc)[:255]
    props.author = doc['brand']['name'][:255]
    props.last_modified_by = props.comments = ''
    props.created = props.modified = created(doc)


def finish(stream, doc):
    """Replace template properties and normalize package dates, including chart workbooks."""
    brand = escape(doc['brand']['name'])
    app = ('<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
           f'<Application>{brand}</Application><Company>{brand}</Company></Properties>')
    date = created(doc)
    stamp = date.timetuple()[:6] if 1980 <= date.year <= 2107 else (1980, 1, 1, 0, 0, 0)
    result = BytesIO()
    with ZipFile(stream) as source, ZipFile(result, 'w', ZIP_DEFLATED) as target:
        for info in source.infolist():
            data = source.read(info)
            if info.filename == 'docProps/app.xml':
                data = app.encode()
            elif info.filename.startswith('xl/charts/chart') and info.filename.endswith('.xml'):
                # Explicitly disable Excel's implicit label fields for other Office readers.
                value = b'<c:showVal val="1"/>'
                data = data.replace(value, b'<c:showLegendKey val="0"/>' + value)
                for end in (b'</c:dLbl>', b'</c:dLbls>'):
                    data = data.replace(value + end, value + b'<c:showCatName val="0"/>' + end)
                    data = data.replace(end, b'<c:showSerName val="0"/><c:showPercent val="0"/>' + end)
            elif info.filename.endswith('.xlsx'):
                data = finish(BytesIO(data), doc)
            info.date_time = stamp
            target.writestr(info, data)
    return result.getvalue()


def table_rows(doc, block, _, limit):
    """Share R1 grouping and total semantics. Only format at the point of display."""
    ds = doc['datasets'][block['dataset']]
    opts = block['options']
    totals = []
    if block['type'] == 'pivot':
        ds = pivot(ds, block['rows'], block['cols'], block['value'], block['agg'], opts, _)
        totals = ds['totals']
    elif (len(ds['rows']) <= limit and opts.get('total_row', True)
          and any(fn != 'none' for fn in ds.get('totals', {}).values())):
        for i, spec in enumerate(ds['columns']):
            fn = ds.get('totals', {}).get(spec['key'], 'none')
            totals.append(aggregate((r[i] for r in ds['rows']), fn) if fn != 'none'
                          else (_('Total') if not i else ''))
    specs = ds['columns']

    def formatted(row, total=False):
        for spec, value in zip(specs, row):
            if (total and block['type'] == 'table' and spec['type'] == 'integer'
                    and ds.get('totals', {}).get(spec['key']) == 'avg'):
                spec = dict(spec, type='number', decimals=2)
            yield value if isinstance(value, str) else format_value(value, spec, doc['meta']['lang'])

    clipped = len(ds['rows']) > limit
    rows = [list(formatted(row)) for row in ds['rows'][:limit]]
    # A full-table total under a partial table would look like a subtotal.
    return specs, rows, [] if clipped else list(formatted(totals, True)), clipped


def chart_data(doc, block, _):
    """Reuse R1 ordering, top groups, colours and category formatting for native charts."""
    c = Canvas(block, doc, _)
    if c.kind == 'bar' and not c.options.get('keep_orientation') and (
            c.n > 8 or any(len(c.category(r)) > 14 for r in c.rows)):
        c.kind = 'bar_h'
    c.message = ''
    if c.kind in ('pie', 'donut'):
        key = c.keys[0]
        c.keys = [key]
        if any(c.val(r, key) < 0 for r in c.rows):
            # Office pie charts otherwise silently plot absolute values.
            c.message = _('Choose a bar chart to show negative values.')
            c.rows = []
        c.rows = [r for r in c.rows if c.val(r, key) > 0]
        if len(c.rows) > 6:
            kept, rest = largest(c.rows, 5, lambda r: c.val(r, key))
            cells = list(rest[0][1])
            cells[c.index[key]] = aggregate((c.val(r, key) for r in rest), 'sum')
            c.other = (rest[0][0], cells)
            c.other_ids = ','.join(str(r[0]) for r in rest)
            c.rows = kept + [c.other]
    c.n = len(c.rows)
    if not c.n and not c.message:
        c.message = _('Nothing to show for this period.')
    return c
