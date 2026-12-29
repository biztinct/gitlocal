from .base import GRID, scale


def draw(c):
    key = c.keys[0]
    values = [c.val(r, key) for r in c.rows]
    if c.kind == 'sparkline':
        if not c.inline and c.target == 'screen':
            c.height = c.top + 64
        low = c.top if c.inline else c.top + 12
        y = scale(min(values), max(values), c.height - 5, low)
        points = [(6 + (i + .5) * (c.width - 12) / c.n, y(v)) for i, v in enumerate(values)]
        c.path('M' + ' L'.join(f'{x:.2f},{py:.2f}' for x, py in points),
               'none', c.trace(c.rows[0], key), c.color(0))
        for i, (x, py) in enumerate(points):
            c.point(x, py, c.color(0), c.trace(c.rows[i], key), 3 if i == c.n - 1 else 1)
            if not c.inline and c.n <= 12:
                c.label(x, py - 7, values[i], key, c.rows[i])
        return
    target = c.options.get('target') or (c.keys[1] if len(c.keys) > 1 else None)
    targets = [c.val(r, target) for r in c.rows] if target else []
    domain = [0] + values + targets
    left, right = min(154, c.width * .28), c.width - 130
    x = scale(min(domain), max(domain), left, right)
    step, stride = c.row_layout(32, 12)
    thickness = min(22, step * .6)
    for i, row in enumerate(c.rows):
        y = c.top + (i + .5) * step
        v = values[i]
        if i % stride == 0:
            c.text(left - 12, y + 4, c.wrap(c.category(row), left - 22, lines=1)[0], 'end')
            c.text(right + 12, y + 4, c.formatted(v, key), 'start', attrs=c.trace(row, key))
        c.rect(left, y - thickness / 2, right - left, thickness, GRID, radius=3)
        c.rect(min(x(v), x(0)), y - thickness / 4, abs(x(v) - x(0)), thickness / 2,
               c.color(0), c.trace(row, key), 2)
        if target:
            at = x(targets[i])
            c.rule(at, y - thickness * .65, at, y + thickness * .65, c.color(1), 3, c.trace(row, target))
