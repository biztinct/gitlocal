"""Fictional order data spanning all block and chart types."""


def _data(kind):
    actual = [180, 210, 190, 240, 260, 300]
    plan = [190, 200, 210, 230, 250, 280]
    months = ['January', 'February', 'March', 'April', 'May', 'June']
    rows = [[m, a, p, a - 25, a + 30, a / 400] for m, a, p in zip(months, actual, plan)]
    return {
        'version': 1,
        'meta': {'title': 'Orders at a glance', 'subtitle': 'January to June 2026',
                 'allowed_literals': ['June 2026'], 'kind': kind, 'lang': 'en_US',
                 'generated_at': '2026-07-01T08:00:00Z', 'generated_for': 'Planning team',
                 'as_at': 'Figures as at 30 June 2026', 'confidentiality': 'Confidential'},
        'brand': {'name': 'Example Studio', 'primary': '#4f46e5', 'accent': '#0ea5e9'},
        'figures': {
            'total': {'label': 'Orders', 'value': sum(actual), 'format': 'integer',
                      'source': {'measure': 'orders', 'rows': len(rows), 'filters': {}}},
            'change': {'label': 'Change from May', 'value': 40 / 260, 'format': 'percent'},
            'june': {'label': 'June orders', 'value': 300, 'format': 'integer'},
            'plan': {'label': 'June target', 'value': 280, 'format': 'integer'},
            'ahead': {'label': 'Above target', 'value': 20, 'format': 'integer'},
        },
        'datasets': {
            'monthly': {
                'columns': [{'key': 'month', 'label': 'Month', 'type': 'text'},
                            {'key': 'orders', 'label': 'Orders', 'type': 'integer'},
                            {'key': 'plan', 'label': 'Target', 'type': 'integer'},
                            {'key': 'low', 'label': 'Low', 'type': 'integer'},
                            {'key': 'high', 'label': 'High', 'type': 'integer'},
                            {'key': 'use', 'label': 'Capacity used', 'type': 'percent'}],
                'rows': rows, 'totals': {'orders': 'sum', 'plan': 'sum', 'use': 'avg'}},
            'channels': {
                'columns': [{'key': 'month', 'label': 'Month', 'type': 'text'},
                            {'key': 'channel', 'label': 'Channel', 'type': 'text'},
                            {'key': 'orders', 'label': 'Orders', 'type': 'integer'}],
                'rows': [[m, ch, int(a * part / 10)] for m, a in zip(months, actual)
                         for ch, part in [('Online', 6), ('In store', 4)]]},
            'bridge': {
                'columns': [{'key': 'step', 'label': 'Step', 'type': 'text'},
                            {'key': 'orders', 'label': 'Orders', 'type': 'integer'}],
                'rows': [['May', 260], ['New', 60], ['Cancelled', -20], ['June', 300]]},
        },
        'blocks': [],
    }


def _chart(kind, title, keys=('orders',), **options):
    return {'type': 'chart', 'chart': kind, 'title': title, 'dataset': 'monthly', 'x': 'month',
            'series': [{'key': k} for k in keys], 'options': options}


def demo_one_page():
    doc = _data('one_page')
    doc['blocks'] = [
        {'type': 'kpis', 'items': [
            {'figure': 'total', 'sparkline': {'dataset': 'monthly', 'x': 'month', 'key': 'orders'}},
            {'figure': 'june', 'delta': 'change', 'tone': 'up_good'},
            {'figure': 'plan'}, {'figure': 'ahead'}]},
        _chart('bar', 'June was the busiest month'),
        _chart('line', 'Orders stayed ahead of target from April', ('orders', 'plan')),
        {'type': 'text', 'role': 'finding', 'text': 'The team received {{fig:total}} orders.'},
        {'type': 'text', 'role': 'finding', 'text': 'June orders rose {{fig:change}} from May.'},
        {'type': 'text', 'role': 'finding', 'text': 'June finished {{fig:ahead}} orders above target.'},
    ]
    return doc


def demo_report():
    doc = demo_one_page()
    doc['meta']['kind'] = 'report'
    doc['blocks'].extend([
        {'type': 'page_break'},
        {'type': 'heading', 'level': 1, 'text': 'How orders changed'},
        {'type': 'text', 'role': 'body', 'text': 'The June target was {{fig:plan}} orders.'},
        dict(_chart('waterfall', 'New orders outweighed cancellations'), dataset='bridge', x='step'),
        {'type': 'text', 'role': 'commentary', 'text': 'Check available space before the next busy month.'},
        {'type': 'table', 'title': 'Monthly results', 'dataset': 'monthly',
         'options': {'zebra': True, 'total_row': True}},
        {'type': 'pivot', 'title': 'Orders by channel', 'dataset': 'channels', 'rows': ['month'],
         'cols': ['channel'], 'value': 'orders', 'agg': 'sum', 'options': {'row_totals': True, 'col_totals': True}},
        {'type': 'text', 'role': 'note', 'text': 'The capacity total shows the monthly average.'},
        {'type': 'notes', 'items': ['Cancelled orders are excluded.', 'All figures are examples.']},
    ])
    return doc


def demo_deck():
    doc = _data('deck')
    both = ('orders', 'plan')
    charts = [
        _chart('bar_h', 'June led the period', sort='desc'),
        _chart('bar_grouped', 'March fell short of target', both),
        dict(_chart('bar_stacked', 'Online orders led each month', ('online', 'store')), dataset='split'),
        _chart('area', 'Orders rose after March'),
        _chart('sparkline', 'June finished above January'),
        _chart('combo', 'Capacity use rose with orders', ('orders', 'use')),
        _chart('pie', 'June contributed the largest share'),
        _chart('donut', 'January contributed the smallest share'),
        _chart('heatmap', 'The busiest months came last', both),
        dict(_chart('scatter', 'Higher targets came with more orders'), x='plan'),
        _chart('bullet', 'June ended above target', both),
        _chart('trend_band', 'The expected range rose in June', band={'low': 'low', 'high': 'high'}),
    ]
    doc['datasets']['split'] = {
        'columns': [{'key': 'month', 'label': 'Month', 'type': 'text'},
                    {'key': 'online', 'label': 'Online', 'type': 'integer'},
                    {'key': 'store', 'label': 'In store', 'type': 'integer'}],
        'rows': [[m, a * 6 // 10, a * 4 // 10] for m, a, *rest in doc['datasets']['monthly']['rows']]}
    for chart in charts:
        if doc['blocks']:
            doc['blocks'].append({'type': 'page_break'})
        doc['blocks'].append(chart)
    return doc


def demo_gallery():
    """All chart drawers on the same three examples, including dense and signed data."""
    from .contract import CHARTS

    doc = _data('report')
    doc['meta'].update(title='Chart gallery', subtitle='Typical orders, changes and larger groups')
    source = doc['datasets']['monthly']
    negative = [[m, a - 220, p - 230, low - 220, high - 220, use - .55]
                for m, a, p, low, high, use in source['rows']]
    many = []
    for i in range(1, 201):
        amount = 120 + (i * 53) % 190
        many.append([f'Group {i}', amount, 130 + i % 90, amount - 20, amount + 30, amount / 400])
    doc['datasets'] = {
        'normal': source, 'negative': dict(source, rows=negative), 'many': dict(source, rows=many),
    }
    examples = {'normal': 'Monthly orders', 'negative': 'Changes from target', 'many': 'Orders by group'}
    multi = {'bar_stacked', 'bar_grouped', 'line', 'area', 'heatmap', 'bullet'}
    for kind in CHARTS:
        name = {'bar_h': 'Horizontal bars', 'bar_grouped': 'Grouped bars',
                'bar_stacked': 'Stacked bars', 'trend_band': 'Forecast range'}.get(kind, kind.capitalize())
        doc['blocks'].append({'type': 'heading', 'text': name})
        for dataset, label in examples.items():
            keys = ('orders', 'plan') if kind in multi else ('orders',)
            if kind == 'combo':
                keys = ('orders', 'use')
            chart = _chart(kind, f'{name} · {label}', keys)
            chart['dataset'] = dataset
            if kind == 'scatter':
                chart['x'] = 'plan'
            doc['blocks'].append(chart)
    return doc
