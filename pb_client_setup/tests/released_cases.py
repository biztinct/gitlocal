"""Shared inputs for the offline and installed pack checks."""

MARKER = 'unaccounted cell'


def extra_cells(key, columns_old):
    marker = MARKER
    if key in ('approval_path', 'leave_approval'):
        rows = [dict(kind='manager'), dict(kind='manager2'), dict(kind='role', name='HR lead'),
                dict(kind='person', name='Ana'), dict(kind='amount', amount='500', currency='VND')]
        columns = ['kind', 'name', 'amount', 'currency']
    elif key == 'late':
        rows = [{'from': '1', 'to': '', 'outcome': 'hour', 'who': 'all'}]
        columns = list(rows[0])
    elif key == 'shifts':
        rows = [{'name': 'Day', 'start': '08:00', 'end': '17:00', 'break': '60'}]
        columns = [*rows[0], 'break_minutes']
    elif columns_old:
        columns = [str(i) for i in range(len(columns_old))]
        rows = [{'0': '20'}]
        if key == 'approval_holders':
            rows = [{'0': '', '1': '', '2': 'HR lead', '3': 'Ana'}]
        if key == 'pay_closing_day':
            rows = [{'0': '20', '2': 'next pay'}]
    else:
        columns, rows = [], []
    cases = []
    if columns_old:
        # Even a sparse sheet may contain only the last or first cell.
        cases.extend({'rows': [{column: marker}]} for column in columns)
    for row in rows:
        for column in set(columns + ['99', 'extra']) - row.keys():
            prefix = [dict(kind='manager'), dict(kind='role', name='HR lead')] if row.get('kind') == 'amount' else []
            cases.append(dict(rows=[*prefix, dict(row, **{column: marker})]))
    if rows:
        cases.append(dict(rows=rows, extra=marker))
    else:
        cases.extend([dict(choice='yes', words='', extra=marker), dict(words='Note', extra=marker)])
    if key == 'pay_closing_day':
        cases.append({'rows': [{'0': '20', '2': marker}]})
    return cases
