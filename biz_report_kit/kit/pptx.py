"""Editable wide slides with native charts and a compact one-page layout."""
from base64 import b64decode
from io import BytesIO

from .charts.base import GRID, INK, MUTED, measure, plain, tint
from .contract import ReportError, tokens, validate
from .formats import figure_text
from .office import (Pictures, chart_data, created, finish, label_above, literal_strings, number_format,
                     properties, rgb, table_rows)
from .raster import svg_to_png

NATIVE = {'bar': 'COLUMN_CLUSTERED', 'bar_h': 'BAR_CLUSTERED', 'bar_stacked': 'COLUMN_STACKED',
          'bar_grouped': 'COLUMN_CLUSTERED', 'line': 'LINE', 'area': 'AREA', 'pie': 'PIE',
          'donut': 'DOUGHNUT', 'scatter': 'XY_SCATTER'}


def _data(c):
    from pptx.chart.data import CategoryChartData, XyChartData
    from xlsxwriter import Workbook

    class SafeData(XyChartData if c.kind == 'scatter' else CategoryChartData):
        @property
        def xlsx_blob(self):
            # Keep category labels and series names literal in the embedded Excel file.
            stream = BytesIO()
            with Workbook(stream, {'in_memory': True, 'strings_to_formulas': False,
                                   'strings_to_urls': False}) as book:
                book.set_properties({'created': created(c.doc), 'author': c.doc['brand']['name']})
                self._workbook_writer._populate_worksheet(book, literal_strings(book.add_worksheet()))
            return stream.getvalue()

    data = SafeData()
    if c.kind != 'scatter':
        data.categories = [c.category(r) for r in c.rows] or [c.message]
    for j, key in enumerate(c.keys):
        label, fmt = c.series_label(j), number_format(c.spec[key])
        if c.kind == 'scatter':
            series = data.add_series(label, number_format=fmt)
            for i, row in enumerate(c.rows):
                x = i+1 if c.spec[c.xkey]['type'] == 'text' else c.val(row, c.xkey)
                series.add_data_point(x, c.val(row, key))
        else:
            data.add_series(label, [c.val(r, key) for r in c.rows] or [None], fmt)
    return data


def _color(value):
    from pptx.dml.color import RGBColor
    return RGBColor.from_string(rgb(value))


def _fill(obj, color):
    obj.fill.solid()
    obj.fill.fore_color.rgb = _color(color)


def _font(font, size, color=INK, bold=False):
    from pptx.util import Pt
    font.name, font.size, font.bold = 'Inter', Pt(size), bold
    font.color.rgb = _color(color)


def _box(x, y, width, height):
    from pptx.util import Inches
    return tuple(Inches(v) for v in (x, y, width, height))


def _panel(slide, x, y, w, h, color):
    from pptx.enum.shapes import MSO_SHAPE
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, *_box(x, y, w, h))
    shape.line.fill.background()
    shape.shadow.inherit = False
    shape._element.xpath('./p:style/a:effectRef')[0].set('idx', '0')
    _fill(shape, color)


def _captions(doc):
    """Reserve specific matches before pairing the remaining blocks in order."""
    blocks = doc['blocks']
    charts = [i for i, b in enumerate(blocks) if b['type'] == 'chart']
    texts = [i for i, b in enumerate(blocks) if b.get('role') in ('finding', 'body')]
    candidates = []
    for i in charts:
        chart = blocks[i]
        key = chart['dataset']
        dataset = doc['datasets'][key]
        source = dataset.get('source') or {}
        direct = set(tokens(chart.get('title', '') + ' ' + chart.get('subtitle', '')))
        for series in chart['series']:
            direct.update(tokens(series.get('label', '')))
        for j in texts:
            score = 0
            for name in tokens(blocks[j]['text']):
                figure = doc['figures'][name]
                origin = figure.get('source') or {}
                if name in direct:
                    score = 100
                elif (figure.get('dataset') == key or origin == key or
                      isinstance(origin, dict) and origin.get('dataset') == key):
                    score = max(score, 80)
                elif source and origin == source:
                    score = max(score, 60)
                elif isinstance(source, dict) and isinstance(origin, dict):
                    shared = source.keys() & origin.keys() & {'measure', 'group_by', 'currency', 'period', 'filters'}
                    if 'measure' in shared and all(source[k] == origin[k] for k in shared):
                        score = max(score, len(shared))
            if score:
                candidates.append((-score, i, j))
    # A second finding about an already captioned chart belongs in the
    # notes, not under an unrelated chart. Prefer less ambiguous ties.
    choices = {}
    for _, i, j in candidates:
        choices.setdefault(j, set()).add(i)
    captions, used = {}, set()
    for _, i, j in sorted(candidates, key=lambda pair: (pair[0], len(choices[pair[2]]), pair[1], pair[2])):
        if i not in captions and j not in used:
            captions[i] = j
            used.add(j)
    remaining = (i for i in charts if i not in captions)
    captions.update(zip(remaining, (j for j in texts if j not in choices)))
    return captions


def _fits(value, width, height, size):
    """Allow for word wrapping, wider fallback fonts and line spacing."""
    available = height * 72 / (size * 1.26)
    space = width * 72 * .92
    for line in value.split('\n'):
        used = 0
        available -= 1
        for word in line.split():
            length = measure(word, size, 'pdf')
            if length > space:
                return False
            if used and used + length > space:
                available -= 1
                used = 0
            if available < 0:
                return False
            used += length + size * .32
    return available >= 0


def _fit(value, width, height, size, single):
    """Choose a point size before writing the slide."""
    if single:
        space = width * 72 * .92
        return min(size, space / max(1, measure(value, 1, 'pdf')), height * 55)
    while size > 1 and not _fits(value, width, height, size):
        size -= .5
    return max(1, size)


def _note_pages(notes):
    """Keep notes together where possible, splitting oversized ones at a word boundary."""
    def fits(text):
        return len(text) <= 4096 and _fits(text, 11.7, 4.45, 12)

    page = ''
    for note in notes:
        candidate = page + '\n\n' + note if page else note
        if fits(candidate):
            page = candidate
            continue
        if page:
            yield page
        while not fits(note):
            # Bounded search also handles an unbroken line wider than the page.
            lo, hi = 1, min(4096, len(note))
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if fits(note[:mid]):
                    lo = mid
                else:
                    hi = mid - 1
            space = max(note.rfind(' ', 0, lo+1), note.rfind('\n', 0, lo+1))
            cut = space if space > 0 else lo
            yield note[:cut]
            note = note[cut:].lstrip()
        page = note
    yield page


def _text(slide, value, x, y, w, h, size=16, color=INK, bold=False, right=False, single=False):
    from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
    if not value:
        return
    frame = slide.shapes.add_textbox(*_box(x, y, w, h)).text_frame
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    frame.word_wrap = not single
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.text = value
    size = _fit(value, w, h, size, single)
    for p in frame.paragraphs:
        p.alignment = PP_ALIGN.RIGHT if right else PP_ALIGN.LEFT
        _font(p.font, size, color, bold)


def _native(slide, c, area, compact):
    from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE
    from pptx.util import Pt
    kind = getattr(XL_CHART_TYPE, NATIVE[c.kind])
    chart = slide.shapes.add_chart(kind, *_box(*area), _data(c)).chart
    chart.has_title = False
    chart.has_legend = len(c.keys) > 1
    _font(chart.font, 10 if compact else 13, MUTED)
    if chart.has_legend:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
    pie = c.kind in ('pie', 'donut')
    if not pie:
        chart.category_axis.has_major_gridlines = False
        if c.kind == 'bar_h':
            chart.category_axis.reverse_order = True
        chart.value_axis.has_major_gridlines = True
        chart.value_axis.major_gridlines.format.line.color.rgb = _color(GRID)
        chart.value_axis.tick_labels.number_format = number_format(c.spec[c.keys[0]])
    for j, series in enumerate(chart.series):
        if 0 < c.n * len(c.keys) <= 12:
            # Scatter plots have no plot-level label accessor in python-pptx.
            from pptx.chart.datalabel import DataLabels
            labels = DataLabels(series._ser.get_or_add_dLbls())
            labels.show_value = True
            labels.show_category_name = pie
            if c.kind == 'line':
                for row, point in zip(c.rows, series.points):
                    point.data_label.position = (XL_LABEL_POSITION.ABOVE if label_above(c, row, j)
                                                 else XL_LABEL_POSITION.BELOW)
            elif c.kind == 'pie':
                labels.position = XL_LABEL_POSITION.OUTSIDE_END
            labels.number_format = number_format(c.spec[c.keys[j]])
            _font(labels.font, 10 if compact else 12, INK)
        color = c.color(j)
        _fill(series.format, tint(color, .48) if c.kind == 'area' else color)
        if c.kind in ('line', 'scatter'):
            if c.kind == 'line':
                series.format.line.color.rgb = _color(color)
                series.format.line.width = Pt(1.5)
                series.smooth = False
            else:
                series.format.line.fill.background()
            marker = series.marker
            marker.style = XL_MARKER_STYLE.CIRCLE if c.n <= 24 or c.kind == 'scatter' else XL_MARKER_STYLE.NONE
            marker.size = 6
            _fill(marker.format, color)
            marker.format.line.color.rgb = _color(color)
        if len(c.keys) == 1 and (pie or c.kind.startswith('bar')):
            for i, point in enumerate(series.points):
                _fill(point.format, c.color(i))


class Deck:
    def __init__(self, file, doc, translate, png):
        self.file, self.doc, self._ = file, doc, translate
        self.pictures = Pictures(doc, translate, png)
        self.meta, self.brand = doc['meta'], doc['brand']
        self.primary = self.brand['primary']
        self.blocks = doc['blocks']
        self.items = [item for b in self.blocks if b['type'] == 'kpis' for item in b['items']]
        self.compact = self.meta['kind'] == 'one_page'
        self.title = plain(self.meta['title'], doc)

    def slide(self, title='', heading=''):
        slide = self.file.slides.add_slide(self.file.slide_layouts[6])
        _panel(slide, 0, 0, 13.333, .09, self.primary)
        if heading:
            _text(slide, heading, .62, .13, 12.1, .29, 13, self.primary, True)
        _text(slide, title, .62, .42 if heading else .28, 12.1, .66, 28, INK, True)
        _panel(slide, .62, 6.91, 12.1, .012, GRID)
        _text(slide, self.meta['confidentiality'], .62, 6.99, 5.5 if self.compact else 8, .3, 10, MUTED)
        _text(slide, str(len(self.file.slides)), 11.72, 6.99, 1, .3, 10, MUTED, right=True)
        return slide

    def cover(self):
        slide = self.slide()
        _panel(slide, .75, 2.34, .095, 2.28, self.primary)
        _text(slide, self.brand['name'], .75, .67, 9, .48, 18, self.primary, True)
        raw = self.brand['logo_png_b64']
        if raw:
            from PIL import Image
            logo = BytesIO(b64decode(raw.split(',')[-1]))
            with Image.open(logo) as image:
                w, h = image.size
            ratio = min(2.5/w, .88/h)
            slide.shapes.add_picture(logo, *_box(12.5-w*ratio, .53, w*ratio, h*ratio))
        _text(slide, self.title, 1.18, 2.26, 11.3, 1.43, 40, INK, True)
        _text(slide, plain(self.meta['subtitle'], self.doc), 1.2, 3.81, 11, .7, 23, MUTED)
        _text(slide, self.meta['as_at'], 1.2, 5.78, 11, .42, 14, MUTED)

    def picture(self, slide, b, area, small=False):
        from PIL import Image
        x, y, width, height = area
        px = 124 if small else max(360, round(width*96))
        # The editable slide title already contains the finding.
        data = self.pictures.draw(dict(b, title=' '), px, round(height*96), small)
        if not data:
            if not small:
                _text(slide, self._('Chart unavailable'), x+.18, y+.1, width-.36, .32, 13, MUTED)
            return
        with Image.open(BytesIO(data)) as image:
            w, h = image.size
        ratio = min(width/w, height/h)
        w, h = w*ratio, h*ratio
        slide.shapes.add_picture(BytesIO(data), *_box(x+(width-w)/2, y+(height-h)/2, w, h))
        return True

    def cards(self, slide, items):
        y, h = (1.12, 1.19) if self.compact else (1.93, 3.53)
        width = 12.25/len(items) - .15 if items else 0
        for i, item in enumerate(items):
            x = .62 + i*(width+.15)
            key = item['figure']
            label = (plain(item['caption'], self.doc) if 'caption' in item
                     else self.doc['figures'][key]['label'])
            _panel(slide, x, y, width, h, tint(self.primary, .94))
            _panel(slide, x, y, width, .045, self.primary)
            _text(slide, label, x+.15, y+h*.10, width-.3, h*.24, 12 if self.compact else 16, MUTED)
            _text(slide, figure_text(self.doc, key), x+.15, y+h*.33, width-.3, h*.38,
                  22 if self.compact else 34, self.primary, True, single=True)
            spark = 'sparkline' in item and self.picture(
                slide, item['sparkline'], (x+width*.51, y+h*.72, width*.43, h*.23), True)
            if 'delta' in item:
                tone = item.get('tone', '')
                color = '#166534' if tone.endswith('good') else '#991b1b' if tone.endswith('bad') else MUTED
                _text(slide, figure_text(self.doc, item['delta']), x+.15, y+h*.72,
                      width*.44 if spark else width-.3, h*.22, 11 if self.compact else 16, color, True, single=True)

    def chart(self, slide, block, area):
        if block['chart'] in NATIVE:
            c = chart_data(self.doc, block, self._)
            if c.n or (c.ds['rows'] and c.kind in ('pie', 'donut')):
                _native(slide, c, area, self.compact)
            if c.message:
                x, y, w, h = area
                _text(slide, c.message, x+.2, y+h/2-.25, w-.4, .5, 16, MUTED)
        else:
            self.picture(slide, block, area)

    def table(self, block, heading):
        from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
        from pptx.util import Inches, Pt
        specs, rows, totals, clipped = table_rows(self.doc, block, self._, limit=60)
        title = plain(block.get('title') or block.get('label') or self._('Details'), self.doc)
        if not rows:
            _text(self.slide(title, heading), self._('Nothing to show for this period.'), .62, 2, 12, 1, 20, MUTED)
            return
        for start in range(0, len(rows), 12):
            slide = self.slide(title + (' ' + self._('(continued)') if start else ''), heading if not start else '')
            values = [[s['label'] for s in specs], *rows[start:start+12]]
            final = start + 12 >= len(rows) and bool(totals)
            if final:
                values.append(totals)
            h = min(.59, (5 if clipped else 5.47) / len(values))
            if clipped:
                _text(slide, self._('The full table is in the Excel file.'), .62, 6.35, 12.1, .37, 13, MUTED)
            table = slide.shapes.add_table(len(values), len(specs), *_box(.62, 1.23, 12.1, len(values)*h)).table
            table.first_row = table.horz_banding = False
            for i, row in enumerate(values):
                strong = not i or (final and i == len(values)-1)
                table.rows[i].height = Inches(h)
                for j, value in enumerate(row):
                    cell = table.cell(i, j)
                    cell.margin_top = cell.margin_bottom = Pt(1)
                    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                    cell.text = value
                    _fill(cell, tint(self.primary, .86 if strong else .96 if i%2 == 0 else 1))
                    p = cell.text_frame.paragraphs[0]
                    p.alignment = PP_ALIGN.LEFT if specs[j]['type'] == 'text' else PP_ALIGN.RIGHT
                    size = min(15, h*34, 820/len(specs)/max(1, measure(value, 1)))
                    _font(p.font, max(9, size), INK, strong)

    def one_page(self):
        slide = self.slide()
        _text(slide, self.title, .62, .28, 8.2, .72, 28, INK, True)
        _text(slide, plain(self.meta['subtitle'], self.doc), 8.95, .36, 3.77, .56, 14, MUTED, right=True)
        self.cards(slide, self.items[:4])
        charts = [b for b in self.blocks if b['type'] == 'chart'][:2]
        for i, block in enumerate(charts):
            x = .62+i*6.2
            width = 5.9 if len(charts) > 1 else 12.1
            _text(slide, plain(block.get('title', ''), self.doc), x, 2.46, width, .4, 15, INK, True)
            self.chart(slide, block, (x, 2.93, width, 2.68))
        findings = [b for b in self.blocks if b.get('role') == 'finding'][:3]
        for i, b in enumerate(findings):
            x = .62 + 4.08*i
            _panel(slide, x, 5.86, 3.94, .82, tint(self.primary, .94))
            _text(slide, plain(b['text'], self.doc), x+.13, 5.9, 3.68, .74, 13)

        if self.pictures.failed:
            _text(slide, self.pictures.note(), 6.3, 6.99, 2.52, .3, 10, MUTED)
        left = 8.97 if self.pictures.failed else 6.3
        _text(slide, self.meta['as_at'], left, 6.99, 11.3-left, .3, 10, MUTED, right=True)

    def build(self):
        if self.compact:
            self.one_page()
        else:
            self.cover()
            for start in range(0, len(self.items), 4):
                title = self._('Key figures') + (' ' + self._('(continued)') if start else '')
                self.cards(self.slide(title), self.items[start:start+4])
            captions = _captions(self.doc)
            used = set(captions.values())
            notes, heading = [], ''
            for index, b in enumerate(self.blocks):
                if b['type'] == 'heading':
                    if heading:
                        notes.append(heading)
                    heading = plain(b['text'], self.doc)
                elif b['type'] == 'chart':
                    title = plain(b.get('title', ''), self.doc) or self.title
                    slide = self.slide(title, heading)
                    heading = ''
                    caption = self.blocks[captions[index]]['text'] if index in captions else ''
                    self.chart(slide, b, (.62, 1.17, 12.1, 4.78 if caption else 5.5))
                    _text(slide, plain(caption, self.doc), .72, 6.06, 11.9, .66, 16, MUTED)
                elif b['type'] in ('table', 'pivot'):
                    self.table(b, heading)
                    heading = ''
                elif b['type'] == 'notes':
                    notes.extend(plain(item, self.doc) for item in b['items'])
                elif b['type'] == 'text' and index not in used:
                    prefix = self._('Commentary') + '  ' if b['role'] == 'commentary' else ''
                    notes.append(prefix + plain(b['text'], self.doc))
            if heading:
                notes.append(heading)
            if self.pictures.failed:
                notes.append(self.pictures.note())
            for start, page in enumerate(_note_pages(notes)):
                slide = self.slide(self._('Notes') + (' ' + self._('(continued)') if start else ''))
                _text(slide, page, .78, 1.17, 11.7, 4.45, 18)
                _text(slide, self.meta['as_at'], .78, 5.9, 11.7, .61, 16, self.primary, True)
        output = BytesIO()
        self.file.save(output)
        return finish(output, self.doc)


def to_pptx(doc, translate=None, png=svg_to_png):
    _ = translate or str
    doc = validate(doc, _)
    try:
        from pptx import Presentation
    except ImportError:
        raise ReportError([_('PowerPoint files are not set up on this server yet.')]) from None
    file = Presentation()
    file.slide_width, file.slide_height = _box(0, 0, 13.333, 7.5)[2:]
    properties(file, doc)
    return Deck(file, doc, _, png).build()
