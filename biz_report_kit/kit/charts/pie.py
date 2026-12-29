from math import cos, sin, pi, tau
from .base import largest, INK
from ..pivot import aggregate


def draw(c):
    key = c.keys[0]
    rows = [r for r in c.rows if c.val(r, key) > 0]
    if any(c.val(r, key) < 0 for r in c.rows):
        c.text(c.width / 2, (c.top + c.bottom) / 2, c._('Choose a bar chart to show negative values.'), size=14)
        return
    if not rows:
        return c.empty()
    kept, rest = largest(rows, 5, lambda r: c.val(r, key)) if len(rows) > 6 else (rows, [])
    slices = [(c.category(r), c.val(r, key), [r]) for r in kept]
    if rest:
        slices.append((c._('Other'), aggregate((c.val(r, key) for r in rest), 'sum'), rest))
    total = sum(v for _, v, _ in slices)
    angle = -pi / 2
    legend = c.width / 2 + 10
    cx, cy = c.width / 4 + 15, (c.top + c.bottom) / 2
    radius = min(c.width / 4 - 20, (c.bottom - c.top) / 2)
    line_height = min(34, (c.bottom - c.top) / len(slices))
    for i, (label, v, rows) in enumerate(slices):
        end = angle + tau * v / total
        attrs = c.trace(rows[0], key)
        if len(rows) > 1:
            attrs += ' data-rows="' + ','.join(str(r[0]) for r in rows) + '"'
        if len(slices) == 1:
            c.point(cx, cy, c.color(i), attrs, radius)
        else:
            d = (f'M{cx},{cy} L{cx+radius*cos(angle):.2f},{cy+radius*sin(angle):.2f} '
                 f'A{radius},{radius} 0 {int(end-angle > pi)},1 '
                 f'{cx+radius*cos(end):.2f},{cy+radius*sin(end):.2f} Z')
            c.path(d, c.color(i), attrs)
        angle = end
        y = cy + (i - (len(slices) - 1) / 2) * line_height
        c.rect(legend, y - 6, 12, 12, c.color(i), attrs, 3)
        value = c.formatted(v, key)
        available = c.width - legend - 54 - c.measure(value)
        lines = c.wrap(label, available, lines=2 if line_height >= 28 else 1)
        for j, part in enumerate(lines):
            c.text(legend + 20, y + 4 + 13 * j - 6 * (len(lines) - 1), part, 'start')
        c.text(c.width - 21, y + 4, value, 'end', fill=INK, weight=600, attrs=attrs)
    if c.kind == 'donut':
        c.point(cx, cy, '#ffffff', '', radius * .6)
