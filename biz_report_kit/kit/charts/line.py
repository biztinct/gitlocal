from .base import tint


def series(c, centers, y, k, index, area=False):
    points = [(x, y(c.val(r, k))) for x, r in zip(centers, c.rows)]
    d = 'M' + ' L'.join(f'{x:.2f},{v:.2f}' for x, v in points)
    color = c.color(index)
    if area:
        c.path(d + f' V{y(0):.2f} H{centers[0]:.2f} Z', tint(color, .78),
               c.trace(c.rows[0], k) + ' fill-opacity=".6"')
    c.path(d, 'none', c.trace(c.rows[0], k), color)
    for (x, py), row in zip(points, c.rows):
        if c.n <= 24:
            c.point(x, py, color, c.trace(row, k))
        else:
            # Invisible hit areas keep every point traceable without clutter.
            c.point(x, py, 'transparent', c.trace(row, k), 4)
        if (len(c.keys) == 1 and c.n <= 12) or (len(c.keys) > 1 and row is c.rows[-1]):
            c.label(x, py - 8, c.val(row, k), k, row)


def draw(c):
    keys = c.keys.copy()
    if c.kind == 'trend_band':
        band = c.options['band']
        keys.extend((band['low'], band['high']))
    y = c.axis([c.val(r, k) for r in c.rows for k in keys], zero=c.kind == 'area')
    centers, _ = c.categories()
    if c.kind == 'trend_band':
        pairs = list(zip(centers, c.rows))
        edges = [(x, y(c.val(r, band['high']))) for x, r in pairs]
        edges += [(x, y(c.val(r, band['low']))) for x, r in reversed(pairs)]
        c.path('M' + ' L'.join(f'{x:.2f},{v:.2f}' for x, v in edges) + ' Z',
               tint(c.color(0), .81), c.trace(c.rows[0], band['high']))
    for i, k in enumerate(c.keys):
        series(c, centers, y, k, i, c.kind == 'area')
