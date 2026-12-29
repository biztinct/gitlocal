"""Build a kit document from authorised observations, without reading any records.

Each row has dimension keys (month as ISO YYYY-MM), value, optional count and
currency/decimals. For averages, value is gross and count is the number of slips.
Keep observations unrounded in tables so the kit can total before formatting.
"""
from collections import Counter, defaultdict
from itertools import groupby, islice
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import unicodedata

from .catalogue import DIMENSIONS, MEASURES
from .periods import bounds, bucket_label, buckets, long_date, period_of
from .plan import grouping


def _decimal(value):
    return Decimal(str(value))


def _rounded(value, places):
    return float(value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def _safe_label(label):
    return not any(c in '{}〇一二三四五六七八九十百千万億' or unicodedata.category(c).startswith('N')
                   for c in label)


class Bucket:
    def __init__(self):
        self.amount = Decimal(0)
        self.count = 0

    def add(self, amount, count):
        self.amount += _decimal(amount)
        self.count += count

    def value(self, average):
        return self.amount / self.count if average and self.count else self.amount


class Members:
    """Keep identities until all duplicate names and their qualifiers are known."""
    def __init__(self):
        self.names = defaultdict(dict)

    def add(self, row, key):
        value = row[key]
        if not isinstance(value, tuple):
            return value
        identity, label = value
        self.names[key][identity] = (label, row.get('_context', {}).get(key))
        return identity

    def labels(self):
        labels = {}
        for key, names in self.names.items():
            counts = Counter(label for label, _ in names.values())
            used = set()
            labels[key] = {}
            for identity, (label, qualifier) in sorted(names.items()):
                if counts[label] > 1 and qualifier:
                    label = f'{label} ({qualifier})'
                # Two people can even share a department. Keep separate cells
                # in pivots without displaying internal ids.
                candidate, number = label, 1
                while candidate in used:
                    number += 1
                    candidate = f'{label} ({number})'
                used.add(candidate)
                labels[key][identity] = candidate
        return labels


def detail_page(rows, groups):
    members = Members()
    page = []
    for row in islice(rows, 201):
        fields = set(groups) | {'employee'}
        values = {k: members.add(row, k) if k in fields else v for k, v in row.items() if k != '_context'}
        values['value'] = float(values['value'])
        page.append(values)
    for field, names in members.labels().items():
        for row in page:
            if field in row:
                row[field] = names[row[field]]
    return dict(rows=page[:200], more=len(page) > 200)


def aggregate(rows, groups):
    """Sum by identity, then assign distinct labels across all currencies."""
    currencies = {}
    members = Members()
    for row in rows:
        currency = row.get('currency', '')
        if currency not in currencies:
            currencies[currency] = (row.get('decimals', 0 if currency == 'VND' else 2),
                                    Bucket(), defaultdict(Bucket))
        _, total, data = currencies[currency]
        key = tuple(members.add(row, g) for g in groups)
        count = row.get('count', 1)
        if count:
            total.add(row['value'], count)
            data[key].add(row['value'], count)
    names = members.labels()
    for currency, (places, total, data) in currencies.items():
        labelled = {tuple(names[g][v] if g in names else v for g, v in zip(groups, key)): bucket
                    for key, bucket in data.items()}
        currencies[currency] = places, total, labelled
    return currencies


def _rank(data, top, average, other):
    entries = sorted(data.items())
    if not top:
        return entries
    entries.sort(key=lambda pair: pair[1].value(average), reverse=True)
    if len(entries) <= top:
        return entries
    rest = Bucket()
    for _, bucket in entries[top:]:
        rest.add(bucket.amount, bucket.count)
    return entries[:top] + [((other,) + ('',) * (len(entries[0][0]) - 1), rest)]


def _labels(groups, key, _):
    return [bucket_label(date.fromisoformat(v + '-01'), translate=_)
            if g == 'month' and len(v) == 7 and v[4] == '-' else v for g, v in zip(groups, key)]


def _title(label, groups, currency, _):
    if groups:
        label = _('%(measure)s by %(groups)s') % {
            'measure': label, 'groups': _(' and ').join(_(DIMENSIONS[g]).lower() for g in groups)}
    return f'{label} ({currency})' if currency else label


def _timeline(item, data, spec, source, title, identifier, _):
    """A rectangular month axis. Missing averages never become zero pay."""
    groups = source['group_by']
    time_index = groups.index('month')
    average = item['measure'] == 'average_gross'
    totals = defaultdict(Bucket)
    for key, bucket in data.items():
        name = key[1 - time_index] if len(groups) == 2 else spec['label']
        totals[name].add(bucket.amount, bucket.count)
    names = sorted(totals, key=lambda n: (-totals[n].value(average), n))
    if len(groups) == 1:
        names = [spec['label']]
    elif not names:
        names = [_('Total')]
    series = names[:6]
    if len(names) > 6:
        other = _('Other')
        while other in series:
            other += ' *'
        series.append(other)
    index = {name: min(i, 6) for i, name in enumerate(names)}
    cells = defaultdict(Bucket)
    for key, bucket in data.items():
        col = index[key[1 - time_index]] if len(groups) == 2 else 0
        cells[key[time_index], col].add(bucket.amount, bucket.count)
    months = [first for first, last in buckets(source['period'])]
    columns = [dict(spec, type=spec['format'], key='series_' + chr(97 + i), label=name)
               for i, name in enumerate(series)]
    month_col = dict(key='month', label=_('Month'), type='text')

    def present(day):
        return tuple(i for i in range(len(series)) if not average or (day.strftime('%Y-%m'), i) in cells)

    # The kit requires a real number in every numeric cell. Break lines at
    # gaps, keeping empty months visible without inventing observations.
    for part, (active, days) in enumerate(groupby(months, present)):
        suffix = '' if not part else '_' + chr(97 + part // 26) + chr(97 + part % 26)
        table_id = identifier + suffix
        rows = [[bucket_label(day, translate=_)] +
                [float(cells[day.strftime('%Y-%m'), i].value(average)) for i in active] for day in days]
        cols = [month_col] + [columns[i] for i in active]
        dataset = dict(columns=cols, rows=rows, source=source)
        if active:
            block = dict(type='chart', dataset=table_id, title=title, chart=item['chart'], x='month',
                         series=[dict(key=columns[i]['key']) for i in active])
        else:
            block = dict(type='table', dataset=table_id,
                         title=_('%(title)s — no payslips') % {'title': title}, options=dict(total_row=False))
        yield table_id, dataset, block


def _dataset(item, data, spec, source, title, identifier, _):
    groups = source['group_by']
    average = item['measure'] == 'average_gross'
    columns = [dict(key=g, type='text', label=_(DIMENSIONS[g])) for g in groups]
    combined = item['type'] == 'chart' and len(groups) > 1
    if combined:
        columns.append(dict(key='group', type='text', label=_('Group')))
    columns.append(dict(spec, key='value', type=spec['format']))
    rows = []
    for key, bucket in _rank(data, item.get('top'), average, _('Other')):
        labels = _labels(groups, key, _)
        if combined:
            labels.append(' / '.join(filter(None, labels)))
        rows.append(labels + [float(bucket.value(average))])
    dataset = dict(columns=columns, rows=rows, source=source, totals={'value': 'none' if average else 'sum'})
    block = dict(type=item['type'], dataset=identifier, title=title)
    if item['type'] == 'pivot':
        # Cells are already grouped. Never sum averages or average unequal groups.
        block.update(rows=item['rows'], cols=item['cols'], value='value', agg='avg' if average else 'sum',
                     options=dict(row_totals=not average, col_totals=not average))
    elif item['type'] == 'table':
        block.update(options=dict(total_row=not average, zebra=True))
    else:
        block.update(chart=item['chart'], x='group' if combined else groups[0],
                     series=[dict(key='value', label=spec['label'])])
    return dataset, block


def _finding(title, data, groups, total, average, figure, delta, _):
    if groups:
        key, best = max(data.items(), key=lambda pair: pair[1].value(average))
        label = ' / '.join(_labels(groups, key, _))
        value = figure('highest', best.value(average), _('Highest value'))
        if label and _safe_label(label):
            text = _('%(name)s had the highest value for %(title)s at %(value)s.') % {
                'name': label, 'title': title, 'value': value}
        else:
            text = _('The highest value for %(title)s was %(value)s.') % dict(title=title, value=value)
        if not average and total.amount > 0 and all(b.amount >= 0 for b in data.values()):
            share = figure('share', best.amount / total.amount, _('Share of total'), percent=True)
            text += ' ' + _('This was %(share)s of the total.') % dict(share=share)
        return text
    if delta:
        return _('The change in %(title)s was %(change)s.') % dict(title=title, change=delta)
    return _('%(title)s came to %(value)s.') % dict(title=title, value=figure('total', total.value(average), title))


def assemble(plan, results, *, meta=None, brand=None, translate=None, format_day=None, today=None):
    """results maps original item indexes to (current, comparison) aggregates.
    Missing indexes are refused items. Findings retain the original numbering.
    """
    _ = translate or str
    start, end = bounds(plan['period'])
    format_day = format_day or (lambda day: long_date(day, _))
    today = today or date.today()
    now_label = _('Current rates as at %(today)s') % {'today': format_day(today)}
    only_current = results and all(plan['items'][i]['measure'] == 'contract_wage' for i in results)
    subtitle = now_label if only_current else _('%(start)s to %(end)s') % dict(
        start=format_day(start), end=format_day(end))
    metadata = dict(meta or {}, kind=plan['kind'], subtitle=subtitle, allowed_literals=[subtitle],
                    title=_('People and pay'), confidentiality=_('Confidential'))
    figures, datasets, blocks = {}, {}, []
    doc = dict(version=1, meta=metadata, brand=brand or {}, figures=figures, datasets=datasets, blocks=blocks)
    findings = defaultdict(list)
    wanted = {i for item in plan['items'] for i in item.get('about', [])}
    for index, item in enumerate(plan['items']):
        if item['type'] == 'findings':
            for ref in item['about']:
                blocks.extend(findings[ref])
            continue
        if index not in results:
            continue
        current, previous = results[index]
        measure = item['measure']
        definition = MEASURES[measure]
        groups = grouping(item)
        label = _(definition['label'])
        if len(results) == 1:
            metadata['title'] = _title(label, groups, '', _)
        elif len({plan['items'][i]['measure'] for i in results}) == 1:
            metadata['title'] = label                     # one subject: name it, not "People and pay"
        now = measure == 'contract_wage'
        period = period_of(today, today) if now else plan['period']
        timeline = item['type'] == 'chart' and 'month' in groups
        if not current and timeline and (not definition['is_pay'] or measure == 'overtime_hours'):
            current = {'': (2, Bucket(), {})}
        if not current:
            message = (_('No current contract pay to show.') if now else
                       _('No records for %(measure)s in this period.') % {'measure': label})
            blocks.append(dict(type='text', role='note', text=message))
        for currency, (places, total, data) in sorted(current.items()):
            # All strings in blocks, including internal references, are digit-checked.
            identifier = chr(97 + index) + ('_' + currency if currency else '')
            title = _title(label, groups, currency, _)
            source = dict(measure=measure, group_by=groups, period=period, filters=plan['filters'],
                          currency=currency, rows=total.count)
            # What a reader may be told about where a number comes from: plain words only.
            # Everything else in `source` is for the engine and is never printed.
            display = [[_('What'), label], [_('Period'), now_label if now else subtitle]]
            if groups:
                display.append([_('Grouped by'), ', '.join(_(DIMENSIONS[g]) for g in groups)])
            if plan['filters']:
                display.append([_('Limited to'), _('Your chosen companies or departments')])
            source['display'] = display
            fmt = definition['format']
            spec = dict(format=fmt, label=label, decimals=0 if fmt == 'integer' else places)
            if fmt == 'money':
                spec['currency'] = currency
            average = measure == 'average_gross'
            value = total.value(average)

            def figure(suffix, amount, caption, percent=False):
                key = identifier + '_' + suffix
                style = dict(format='percent', decimals=1) if percent else spec
                number = float(amount) if percent else _rounded(amount, style['decimals'])
                figures[key] = dict(style, label=caption, source=source, value=number)
                return '{{fig:' + key + '}}'

            if total.count:
                figure('total', value, title)
            delta = None
            if item['type'] == 'kpi':
                kpi = dict(figure=identifier + '_total')
                if now:
                    kpi['caption'] = now_label
                if item.get('compare') and currency in previous:
                    old = previous[currency][1].value(average)
                    if old:
                        caption = (_('Change from the previous period') if item['compare'] == 'previous_period'
                                   else _('Change from the same period last year'))
                        delta = figure('change', (value - old) / abs(old), caption, percent=True)
                        kpi.update(delta=identifier + '_change', tone=definition['tone'])
                blocks.append(dict(type='kpis', items=[kpi]))
            elif timeline:
                for key, dataset, block in _timeline(item, data, spec, source, title, identifier, _):
                    datasets[key] = dataset
                    blocks.append(block)
            else:
                datasets[identifier], block = _dataset(item, data, spec, source, title, identifier, _)
                if now:
                    block['subtitle'] = now_label
                blocks.append(block)
            if now and now_label not in metadata['allowed_literals']:
                metadata['allowed_literals'].append(now_label)
            if index in wanted and total.count:
                text = _finding(title, data, groups, total, average, figure, delta, _)
                findings[index].append(dict(type='text', role='finding', text=text))
    return doc
