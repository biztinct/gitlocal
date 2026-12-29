from .base import contrast_ink, tint


def draw(c):
    c.left = 142
    w = (c.right - c.left) / len(c.keys)
    c.top += 16
    h, stride = c.row_layout(min(44, max(17, 230 / c.n)), 20)
    values = [c.val(r, k) for r in c.rows for k in c.keys]
    low, high = min(values), max(values)
    for j, key in enumerate(c.keys):
        name = c.series_label(j)
        for n, label in enumerate(c.wrap(name, w - 6)):
            c.text(c.left + (j + .5) * w, c.top - 20 + n * 13, label, weight=600)
        for i, row in enumerate(c.rows):
            y = c.top + i * h
            if j == 0 and i % stride == 0:
                labels = c.wrap(c.category(row), c.left - 20, lines=2 if h > 28 else 1)
                for n, label in enumerate(labels):
                    c.text(c.left - 9, y + h / 2 + 4 + n * 13 - 6 * (len(labels) - 1), label, 'end')
            v = c.val(row, key)
            shade = tint(c.color(0), .94 * (high - v) / (high - low or 1))
            x = c.left + j * w
            attrs = c.trace(row, key)
            c.rect(x, y, w - 1, h - min(1, h * .1), shade, attrs, 2)
            label = c.formatted(v, key)
            if h >= 15 and c.measure(label) < w - 6:
                c.text(x + w / 2, y + h / 2 + 4, label, fill=contrast_ink(shade), attrs=attrs)
