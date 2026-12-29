"""Cross tables in first-seen order. Totals aggregate the original observations."""
from collections import defaultdict
from decimal import Decimal

AGGS = ('sum', 'avg', 'count', 'min', 'max')


def aggregate(values, agg):
    numbers = [v for v in values if v is not None]
    if agg == 'count':
        return len(numbers)
    if not numbers:
        return None
    if agg in ('min', 'max'):
        return (min if agg == 'min' else max)(numbers)
    total = sum(Decimal(str(n)) for n in numbers)
    if agg == 'avg':
        total /= len(numbers)
    return int(total) if total == total.to_integral_value() else float(total)


def axis(row, indexes):
    return tuple(row[i] for i in indexes)


def pivot(dataset, rows, cols, value, agg='sum', options=None, translate=None):
    """Return column specs, cell arrays and an optional aligned totals array."""
    from .contract import check_pivot
    _ = translate or str
    options = options or {}
    check_pivot(dataset, rows, cols, value, agg, options, _)
    specs = {c['key']: c for c in dataset['columns']}
    keys = list(specs)
    ri, ci = [keys.index(k) for k in rows], [keys.index(k) for k in cols]
    vi = keys.index(value)
    by_row, by_col, cells = defaultdict(list), defaultdict(list), defaultdict(list)
    for row in dataset['rows']:
        r, c = axis(row, ri), axis(row, ci)
        by_row[r].append(row[vi])
        by_col[c].append(row[vi])
        cells[r, c].append(row[vi])
    show_row = options.get('row_totals', True)
    numeric = dict(specs[value])
    if agg == 'count':
        numeric = {'type': 'integer'}
    elif agg == 'avg' and numeric['type'] == 'integer':
        numeric.update(type='number', decimals=2)
    columns = [specs[k].copy() for k in rows]
    for i, c in enumerate(by_col):
        label = ' / '.join(map(str, c)) or specs[value].get('label', value)
        columns.append(dict(numeric, key=f'group_{i}', label=label))
    if show_row:
        columns.append(dict(numeric, key='total', label=_('Total')))
    body = []
    for r, values in by_row.items():
        line = list(r) + [aggregate(cells.get((r, c), ()), agg) for c in by_col]
        if show_row:
            line.append(aggregate(values, agg))
        body.append(line)
    totals = []
    if options.get('col_totals', True) and body:
        totals = [_('Total')] + [''] * (len(rows) - 1)
        totals.extend(aggregate(v, agg) for v in by_col.values())
        if show_row:
            totals.append(aggregate((r[vi] for r in dataset['rows']), agg))
    return {'columns': columns, 'rows': body, 'totals': totals}
