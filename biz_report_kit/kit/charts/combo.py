from .bar import vertical
from .line import series


def draw(c):
    c.right = c.width - 76
    k = c.keys[0]
    lines = c.keys[1:]
    y = c.axis([c.val(r, k) for r in c.rows])
    second = c.axis([c.val(r, key) for r in c.rows for key in lines], right=True, zero=False)
    centers, step = c.categories()
    w = min(68, step * .58)
    for x, row in zip(centers, c.rows):
        v = c.val(row, k)
        vertical(c, row, k, x - w / 2, w, y(0), y(v), c.color(0))
        if row is c.rows[-1]:
            c.label(x, y(v) - 7, v, k, row)
    for i, key in enumerate(lines, 1):
        series(c, centers, second, key, i)
