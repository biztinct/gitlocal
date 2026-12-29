import math
from .base import nice_ticks, scale


def vertical(c, row, key, x, width, base, end, color):
    # Round the two outer corners, leaving the baseline flush.
    r = min(3, width / 2, abs(end - base))
    edge = end + (r if base > end else -r)
    d = (f'M{x:.2f},{base:.2f} V{edge:.2f} Q{x:.2f},{end:.2f} {x+r:.2f},{end:.2f} '
         f'H{x+width-r:.2f} Q{x+width:.2f},{end:.2f} {x+width:.2f},{edge:.2f} V{base:.2f} Z')
    c.path(d, color, c.trace(row, key))


def horizontal(c):
    c.left, c.right = min(152, c.width * .28), c.width - 122
    step, stride = c.row_layout(min(44, max(16, 220 / c.n)), 36)
    values = [c.val(row, k) for row in c.rows for k in c.keys]
    ticks = nice_ticks(min(0, min(values)), max(0, max(values)))
    x = scale(ticks[0], ticks[-1], c.left, c.right)
    for v in ticks:
        c.text(x(v), c.bottom + 19, c.tick_label(v, c.keys[0]))
    for i, row in enumerate(c.rows):
        y = c.top + (i + .5) * step
        if i % stride == 0:
            lines = c.wrap(c.category(row), c.left - 18, lines=2 if step >= 28 else 1)
            for j, line in enumerate(lines):
                c.text(c.left - 9, y + 4 + 13 * j - 6 * (len(lines) - 1), line, 'end')
        h = step * .68 / len(c.keys)
        for j, k in enumerate(c.keys):
            v = c.val(row, k)
            top = y - step * .34 + j * h
            c.rect(min(x(0), x(v)), top, abs(x(v) - x(0)), h, c.color(i if len(c.keys) == 1 else j),
                   c.trace(row, k), min(3, h / 2))
            if len(values) <= 12:
                center = max(x(0), x(v)) + 6 + c.measure(c.formatted(v, k)) / 2
                c.label(center, top + h / 2 + 4, v, k, row, bar=True)


def draw(c):
    auto = c.n > 8 or any(len(c.category(r)) > 14 for r in c.rows)
    if c.kind == 'bar_h' or (c.kind == 'bar' and auto and not c.options.get('keep_orientation')):
        return horizontal(c)
    stacked = c.kind == 'bar_stacked'
    values = [[c.val(row, k) for k in c.keys] for row in c.rows]
    bounds = [v for group in values for v in group]
    if stacked:
        bounds = [math.fsum(v for v in group if (v > 0) == positive)
                  for group in values for positive in (True, False)]
    y = c.axis(bounds)
    centers, step = c.categories()
    width = min(76, step * .74)
    group = 1 if stacked else len(c.keys)
    for i, row in enumerate(c.rows):
        offsets = {True: 0, False: 0}
        for j, k in enumerate(c.keys):
            v = values[i][j]
            start = offsets[v >= 0] if stacked else 0
            end = start + v
            offsets[v >= 0] = end
            left = centers[i] - width / 2 + (0 if stacked else j * width / group)
            vertical(c, row, k, left, width / group * .96, y(start), y(end),
                     c.color(i if len(c.keys) == 1 else j))
            if c.n * len(c.keys) <= 12:
                at = (y(start) + y(end)) / 2 if stacked else y(end) + (-7 if v >= 0 else 13)
                c.label(left + width / group * .48, at, v, k, row, bar=True)
