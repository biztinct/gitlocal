"""Deterministic chart geometry. Coordinates are in the SVG view box."""
import math
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from unicodedata import east_asian_width
try:
    from markupsafe import escape
except ImportError:  # Minimal standalone Python
    from html import escape

from ..contract import TOKEN
from ..formats import figure_text, format_value, short_number
from ..pivot import aggregate

INK, MUTED, GRID = '#0f172a', '#475569', '#e2e8f0'
FONT = "Inter, 'DejaVu Sans', Arial, sans-serif"
PDF_FONT = "'Inter', 'Noto Sans', 'DejaVu Sans', Arial, sans-serif"
WIDTHS = {**dict.fromkeys(" il.,:!|i'()", .29), **dict.fromkeys('wmWM@%', .9)}


def esc(value):
    return str(escape(str(value)))


def plain(text, doc):
    return TOKEN.sub(lambda m: figure_text(doc, m[1]), text)


def measure(text, size=11, target='screen'):
    # The fallback print face has wider advances than Inter.
    factor = 1.08 if target == 'pdf' else 1
    return size * factor * sum(WIDTHS.get(ch, 1 if east_asian_width(ch) in 'WF' else .59) for ch in text)


def wrap(text, width, size=11, lines=2, target='screen'):
    result, rest = [], str(text).strip()
    while rest and len(result) < lines:
        used = 0
        for i, ch in enumerate(rest):
            used += measure(ch, size, target)
            if used > width:
                end = max(1, rest.rfind(' ', 0, i) if ' ' in rest[:i] else i)
                result.append(rest[:end])
                rest = rest[end:].lstrip()
                break
        else:
            result.append(rest)
            rest = ''
    if rest:
        while result[-1] and measure(result[-1] + '…', size, target) > width:
            result[-1] = result[-1][:-1]
        result[-1] += '…'
    return result or ['']


def nice_ticks(low, high, count=5):
    low, high = sorted((Decimal(str(low)), Decimal(str(high))))
    if low == high:
        pad = abs(low) / 10 or Decimal(1)
        low, high = low - pad, high + pad
    # Decimal keeps very small differences and quarter steps representable.
    raw = max((high - low) / max(count, 1), Decimal('5e-324'))
    power = Decimal(1).scaleb(raw.adjusted())
    step = next(n * power for n in (1, 2, Decimal('2.5'), 5, 10) if n * power >= raw)
    start = int((low / step).to_integral_value(rounding=ROUND_FLOOR))
    stop = int((high / step).to_integral_value(rounding=ROUND_CEILING))
    return list(dict.fromkeys(float(i * step) for i in range(start, stop + 1)))


def scale(low, high, start, end):
    return lambda v: start + (v - low) / (high - low or 1) * (end - start)


def labels_overlap(boxes):
    """Test (left, top, width, height) rectangles. Touching edges are safe."""
    for i, (x, y, w, h) in enumerate(boxes):
        for a, b, width, height in boxes[:i]:
            if x < a + width and a < x + w and y < b + height and b < y + h:
                return True
    return False


def largest(rows, count, value):
    """Partition by rank, retaining input order on both sides, including ties."""
    keep = {r[0] for r in sorted(rows, key=value, reverse=True)[:count]}
    return [r for r in rows if r[0] in keep], [r for r in rows if r[0] not in keep]


def tint(color, fraction):
    rgb = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return '#' + ''.join(f'{round(c + (255-c)*fraction):02x}' for c in rgb)


def contrast_ink(color):
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
    return '#000000' if sum(x * y for x, y in zip(linear, (.2126, .7152, .0722))) > .179 else '#ffffff'


class Canvas:
    def __init__(self, block, doc, translate, *, target='screen', width=720, height=340, inline=False):
        self.target, self.width, self.height, self.inline = target, width, height, inline
        self.font = PDF_FONT if target == 'pdf' else FONT
        self.block, self.doc, self._ = block, doc, translate
        self.lang = doc['meta']['lang']
        self.kind, self.options = block['chart'], block['options']
        self.ds = doc['datasets'][block['dataset']]
        self.spec = {c['key']: c for c in self.ds['columns']}
        self.index = {k: i for i, k in enumerate(self.spec)}
        self.keys = [s['key'] for s in block['series']]
        self.title = plain(block['title'], doc) if block.get('title') else self.series_label(0)
        self.xkey = block['x']
        self.rows = list(enumerate(self.ds['rows']))
        if self.options.get('sort'):
            self.rows.sort(key=lambda r: self.val(r, self.keys[0]), reverse=self.options['sort'] == 'desc')
        self.rows = self.rows[:self.options.get('top')]
        self.other = None
        if (self.kind in ('bar', 'bar_grouped', 'bar_stacked')
                and len(self.rows) > 40 and 'top' not in self.options):
            kept, rest = largest(self.rows, 39, lambda r: math.fsum(self.val(r, k) for k in self.keys))
            cells = list(rest[0][1])
            for key in self.keys:
                cells[self.index[key]] = aggregate((self.val(r, key) for r in rest), 'sum')
            self.other = (rest[0][0], cells)
            self.other_ids = ','.join(str(r[0]) for r in rest)
            self.rows = kept + [self.other]
        self.n = len(self.rows)
        self.parts = []
        self.left, self.right, self.top, self.bottom = 74, width - 32, 12, height - 46
        if inline:
            self.top, self.bottom = 4, height - 4
        self.labels = []
        self.foreground = []

    def measure(self, text, size=11):
        return measure(text, size, self.target)

    def wrap(self, text, width, size=11, lines=2):
        return wrap(text, width, size, lines, self.target)

    def series_label(self, index):
        series = self.block['series'][index]
        if 'label' in series:
            return plain(series['label'], self.doc)
        return self.spec[series['key']]['label']

    def val(self, row, key):
        return row[1][self.index[key]]

    def category(self, row):
        if row is self.other:
            return self._('Other')
        return self.formatted(row[1][self.index[self.xkey]], self.xkey)

    def formatted(self, v, key):
        return format_value(v, self.spec[key], self.lang)

    def color(self, i):
        colors = self.doc['brand']['palette']
        turn, index = divmod(i, len(colors))
        return tint(colors[index], min(.68, turn * .16))

    def trace(self, row, key):
        extra = f' data-rows="{self.other_ids}"' if row is self.other else ''
        return (f'data-ds="{esc(self.block["dataset"])}" data-row="{row[0]}" '
                f'data-col="{esc(key)}"{extra}')

    def text(self, x, y, label, anchor='middle', size=11, fill=MUTED, weight=400, attrs=''):
        self.parts.append(f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchor}" font-size="{size}" '
                          f'font-weight="{weight}" fill="{fill}" {attrs}>{esc(label)}</text>')

    def rect(self, x, y, w, h, fill, attrs='', radius=0):
        self.parts.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{max(w,0):.2f}" height="{max(h,0):.2f}" '
                          f'rx="{radius}" fill="{fill}" {attrs}/>')

    def rule(self, x, y, end, bottom, stroke=GRID, width=1, attrs=''):
        self.parts.append(f'<line x1="{x:.2f}" y1="{y:.2f}" x2="{end:.2f}" y2="{bottom:.2f}" '
                          f'stroke="{stroke}" stroke-width="{width}" {attrs}/>')

    def path(self, d, color, attrs='', stroke='none'):
        self.parts.append(f'<path d="{d}" fill="{color}" stroke="{stroke}" stroke-width="2" {attrs}/>')

    def point(self, x, y, color, attrs, radius=3):
        self.parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{radius}" fill="{color}" {attrs}/>')

    def label(self, x, y, value, key, row, *, bar=False):
        label = self.formatted(value, key)
        half = self.measure(label) / 2 + 5
        x = max(half, min(self.width - half, x))
        y = min(self.bottom - 4, max(self.top - 10, y))
        # Keep bar labels at their marks. Move line end labels vertically.
        offsets = [0] if bar else [0] + [n * sign * 15 for n in range(1, 20) for sign in (-1, 1)]
        for offset in offsets:
            candidate = y + offset
            box = (x - half, candidate - 12, 2 * half, 15)
            if self.top - 10 <= candidate <= self.bottom - 4 and not labels_overlap(self.labels + [box]):
                self.labels.append(box)
                self.foreground.append((x, candidate, half, label, self.trace(row, key)))
                return

    def heading(self):
        if self.inline:
            return
        refs = TOKEN.findall(self.block.get('title', ''))
        trace = f'data-fig="{esc(refs[0])}"' if len(refs) == 1 else ''
        for line in self.wrap(self.title, self.width - 24, 14):
            self.text(12, self.top + 10, line, 'start', 14, INK, 600, trace)
            self.top += 18
        if self.block.get('subtitle'):
            for line in self.wrap(plain(self.block['subtitle'], self.doc), self.width - 24):
                self.text(12, self.top + 9, line, 'start')
                self.top += 14
        if len(self.keys) > 1 and self.kind != 'heatmap':
            x = 12
            for i in range(len(self.keys)):
                label = self.wrap(self.series_label(i), 185, lines=1)[0]
                if x + self.measure(label) + 30 > self.width:
                    self.top += 18
                    x = 12
                self.rect(x, self.top + 6, 10, 10, self.color(i), radius=2)
                self.text(x + 15, self.top + 15, label, 'start')
                x += self.measure(label) + 34
            self.top += 21
        axes = [self.block.get(k) or self.options.get(k) for k in ('x_title', 'y_title')]
        if any(axes):
            self.text(12, self.top + 12, ' · '.join(plain(t, self.doc) for t in axes if t), 'start')
            self.top += 16
        self.top += 24
        self.bottom = max(self.bottom, self.top + 120)
        self.height = self.bottom + 46

    def tick_label(self, value, key):
        if self.spec[key]['type'] == 'percent':
            return short_number(value * 100, self.lang) + '%'
        return short_number(value, self.lang)

    def axis(self, values, right=False, zero=True):
        floor, ceiling = min(values), max(values)
        if zero:
            floor, ceiling = min(0, floor), max(0, ceiling)
        ticks = nice_ticks(floor, ceiling)
        y = scale(ticks[0], ticks[-1], self.bottom, self.top)
        for value in ticks:
            if not right:
                self.rule(self.left, y(value), self.right, y(value),
                          '#94a3b8' if value == 0 else GRID, attrs='shape-rendering="crispEdges"')
            self.text(self.right + 8 if right else self.left - 8, y(value) + 4,
                      self.tick_label(value, self.keys[-1] if right else self.keys[0]), 'start' if right else 'end')
        return y

    def categories(self):
        step = (self.right - self.left) / self.n
        stride = max(1, math.ceil(54 / step))
        centers = [self.left + step * (i + .5) for i in range(self.n)]
        positions = list(range(0, self.n, stride))
        if self.other and positions[-1] != self.n - 1:
            positions[-1] = self.n - 1
        for i in positions:
            for j, line in enumerate(self.wrap(self.category(self.rows[i]), step * stride - 6)):
                self.text(centers[i], self.bottom + 17 + j * 13, line)
        return centers, step

    def row_layout(self, preferred, below):
        """Fit row-based charts to the print area without stretching their text."""
        if self.target == 'pdf':
            limit = {'one_page': 300, 'deck': 510}.get(self.doc['meta']['kind'], 810)
            self.height = min(limit, max(self.height, math.ceil(self.top + self.n * preferred + below)))
            step = max(1, self.height - self.top - below) / self.n
        else:
            step = preferred
            self.height = math.ceil(self.top + self.n * step + below)
        self.bottom = self.top + self.n * step
        return step, max(1, math.ceil(15 / step))

    def empty(self):
        if self.inline:
            message = self._('Nothing to show for this period.')
            self.parts.append(f'<desc>{esc(message)}</desc>')
            for index, line in enumerate(self.wrap(message, self.width - 8, 11)):
                self.text(self.width / 2, self.height / 2 - 3 + 13 * index, line)
            return
        self.rect(12, self.top, self.width - 24, self.bottom - self.top, '#f8fafc', radius=8)
        self.text(self.width / 2, (self.top + self.bottom) / 2, self._('Nothing to show for this period.'), size=14)

    def svg(self):
        # Paint after all series and grid lines. Old WebKit lacks SVG paint-order.
        for x, y, half, label, attrs in self.foreground:
            self.rect(x - half, y - 12, 2 * half, 15, '#ffffff', 'stroke="none"', radius=3)
            self.text(x, y, label, fill=INK, weight=600, attrs=attrs)
        unit = 'px' if self.target == 'pdf' else ''
        return (f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(self.title)}" '
                f'width="{self.width}{unit}" height="{self.height}{unit}" viewBox="0 0 {self.width} {self.height}" '
                f'font-family="{self.font}"><title>{esc(self.title)}</title>{"".join(self.parts)}</svg>')
