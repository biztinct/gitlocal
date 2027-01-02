from .bar import vertical


def draw(c):
    key = c.keys[0]
    spans = []
    end = 0
    for i, row in enumerate(c.rows):
        total = i in (0, c.n - 1)
        start = 0 if total else end
        value = c.val(row, key)
        end = start + value
        color = c.color(0) if total else ('#16a34a' if value >= 0 else '#dc2626')
        spans.append((row, start, end, color))
    y = c.axis([v for _, start, end, _ in spans for v in (start, end)])
    centers, step = c.categories()
    w = min(80, step * .65)
    for i, (row, start, end, color) in enumerate(spans):
        x = centers[i]
        vertical(c, row, key, x - w / 2, w, y(start), y(end), color)
        if i + 1 < c.n:
            c.rule(x + w / 2, y(end), x + step - w / 2, y(end), attrs='shape-rendering="crispEdges"')
        if c.n <= 12:
            c.label(x, min(y(start), y(end)) - 8, c.val(row, key), key, row, bar=True)
