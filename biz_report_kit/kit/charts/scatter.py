from .base import nice_ticks, scale


def draw(c):
    if c.spec[c.xkey]['type'] == 'text':
        centers, _ = c.categories()
    else:
        values = [c.val(row, c.xkey) for row in c.rows]
        ticks = nice_ticks(min(values), max(values))
        x = scale(ticks[0], ticks[-1], c.left, c.right)
        for tick in ticks:
            c.text(x(tick), c.bottom + 18, c.tick_label(tick, c.xkey))
        centers = [x(v) for v in values]
    y = c.axis([c.val(r, k) for r in c.rows for k in c.keys], zero=False)
    for j, key in enumerate(c.keys):
        for x, row in zip(centers, c.rows):
            v = c.val(row, key)
            c.point(x, y(v), c.color(j), c.trace(row, key), 4)
            if c.n * len(c.keys) <= 12:
                c.label(x, y(v) - 9, v, key, row)
