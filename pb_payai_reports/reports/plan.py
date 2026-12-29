"""Validate untrusted plans before any record is read. Never echo a proposed label."""
import re

from .catalogue import DIMENSIONS, MEASURES
from .periods import PRESETS, parse_period, previous_period, same_period_last_year

CHARTS = {
    'bar': 'Bar chart', 'bar_h': 'Horizontal bar chart', 'bar_stacked': 'Stacked bar chart',
    'bar_grouped': 'Grouped bar chart', 'line': 'Line chart', 'area': 'Area chart',
    'combo': 'Combined chart', 'pie': 'Pie chart', 'donut': 'Ring chart', 'waterfall': 'Waterfall chart',
    'heatmap': 'Heat map', 'scatter': 'Scatter plot', 'sparkline': 'Small line chart',
    'bullet': 'Progress chart', 'trend_band': 'Trend with a range',
}
COMPARISONS = {'previous_period': previous_period, 'same_period_last_year': same_period_last_year}
ITEM_KEYS = {
    'kpi': {'compare'}, 'chart': {'group_by', 'chart', 'top'},
    'pivot': {'rows', 'cols'}, 'table': {'group_by', 'top'},
}


class PlanError(ValueError):
    def __init__(self, messages, suggestions):
        self.messages = messages
        self.suggestions = suggestions
        super().__init__(' '.join(messages))


def validate_plan(plan, catalogue, today, translate=None):
    _ = translate or str

    def check(ok, message, choices=()):
        if not ok:
            raise PlanError([message], list(choices) or [_('Choose a measure and a period.')])

    check(isinstance(plan, dict) and set(plan) <= {
        'version', 'kind', 'title_hint', 'period', 'filters', 'items', 'notes'}
        and type(plan.get('version')) is int and plan['version'] == 1,
        _('Please use the current report format.'))
    kind = plan.get('kind', 'report')
    check(kind in ('report', 'one_page', 'deck'), _('Choose a report, a single page or slides.'),
          [_('Report'), _('Single page'), _('Slides')])
    try:
        period = parse_period(plan.get('period'), today)
    except (ValueError, OverflowError):
        raise PlanError([_('Choose dates in order covering up to thirty-six months.')],
                        [_(s.replace('_', ' ')) for s in PRESETS]) from None
    filters = plan.get('filters', {})
    check(isinstance(filters, dict) and set(filters) <= {'company', 'department', 'country', 'scheme'},
          _('Choose a company, department, country or pay scheme.'),
          [_(DIMENSIONS[k]) for k in ('company', 'department', 'country', 'scheme')])
    clean = {}
    for key, values in filters.items():
        check(isinstance(values, list) and len(values) <= 500 and all(
            (isinstance(v, str) and re.fullmatch('[A-Z]{2}', v)) if key == 'country'
            else (type(v) is int and 0 < v < 2**31) for v in values),
            _('Check the choices in your filter.'), [_(DIMENSIONS[key])])
        if values:
            clean[key] = list(dict.fromkeys(values))

    items = plan.get('items')
    check(isinstance(items, list) and 1 <= len(items) <= 12,
          _('Choose between one and twelve parts for your report.'))
    # The planner validates once, then build (and refresh) validate again.
    # Only preserve notices reproducible from our own fixed templates.
    current_note = _('Contract pay shows current rates, so I left out the comparison.')

    def chart_note(kind):
        return _('%(chart)s used to fit these figures.') % {'chart': _(CHARTS[kind])}

    out, notes = [], []
    if 'notes' in plan:
        prior = plan['notes']
        valid = {current_note, *(chart_note(key) for key in CHARTS)}
        check(isinstance(prior, list) and len(prior) <= 12
              and all(isinstance(n, str) and n in valid for n in prior),
              _('Please use the current report format.'))
        notes.extend(prior)
    for raw in items:
        check(isinstance(raw, dict) and isinstance(raw.get('type'), str),
              _('Choose a type for each part.'))
        part = raw['type']
        if part == 'findings':
            refs = raw.get('about')
            check(set(raw) == {'type', 'about'} and isinstance(refs, list) and 0 < len(refs) <= len(out)
                  and all(type(i) is int and 0 <= i < len(out) and out[i]['type'] != 'findings'
                          for i in refs) and len(set(refs)) == len(refs),
                  _('Choose earlier figures for the findings.'))
            out.append(dict(type=part, about=refs.copy()))
            continue
        check(part in ITEM_KEYS and raw.keys() <= ITEM_KEYS[part] | {'type', 'measure'},
              _('Choose a figure, chart, summary table, table or finding.'))
        key = raw.get('measure')
        check(isinstance(key, str) and key in catalogue and key in MEASURES,
              _('That measure is not available here.'), [m['label'] for m in catalogue.values()])
        spec = catalogue[key]
        item = dict(type=part, measure=key)
        groups = []
        for name in (('rows', 'cols') if part == 'pivot' else ('group_by',) if part != 'kpi' else ()):
            dims = raw.get(name, [])
            check(isinstance(dims, list) and 1 <= len(dims) <= 2
                  and all(isinstance(d, str) and d in spec['dimensions'] for d in dims),
                  _('Choose how to group %(measure)s.') % {'measure': spec['label']},
                  [_(DIMENSIONS[d]) for d in spec['dimensions']])
            groups.extend(dims)
            item[name] = dims.copy()
        check(len(groups) <= 2 and len(set(groups)) == len(groups),
              _('Choose up to two different ways to group these figures.'),
              [_(DIMENSIONS[d]) for d in spec['dimensions']])
        if 'compare' in raw:
            mode = raw['compare']
            check(isinstance(mode, str) and mode in COMPARISONS and key != 'open_roles',
                  _('Choose a comparison for a measure with dates.'),
                  [_('Previous period'), _('Same period last year')])
            if key == 'contract_wage':
                notes.append(current_note)
            else:
                try:
                    COMPARISONS[mode](period)
                except (ValueError, OverflowError):
                    raise PlanError([_('These dates are too early to compare.')], [_('Choose later dates.')]) from None
                item['compare'] = mode
        if 'top' in raw:
            check(type(raw['top']) is int and 3 <= raw['top'] <= 50,
                  _('Choose between three and fifty groups to show first.'))
            if 'month' not in groups:
                item['top'] = raw['top']
        if part == 'chart':
            default = 'line' if 'month' in groups else spec['default_chart']
            chart = raw.get('chart', default)
            check(isinstance(chart, str) and chart in CHARTS, _('Choose an available chart.'),
                  [_(caption) for caption in CHARTS.values()])
            timeline = 'month' in groups and len(groups) == 2
            if timeline:
                replacement = ('bar_stacked' if chart in ('bar', 'bar_stacked') and key != 'average_gross'
                               else 'line')
            elif (chart in ('combo', 'trend_band', 'scatter', 'bullet', 'heatmap', 'bar_stacked', 'bar_grouped')
                  or (chart in ('pie', 'donut') and ('month' in groups or len(groups) > 1 or key == 'average_gross'))):
                replacement = 'bar' if len(groups) > 1 else default
            else:
                replacement = chart
            if replacement != chart:
                notes.append(chart_note(replacement))
                chart = replacement
            item['chart'] = chart
        out.append(item)
    return dict(version=1, kind=kind, period=period, filters=clean, items=out, notes=list(dict.fromkeys(notes)))


def grouping(item):
    return item.get('group_by', item.get('rows', []) + item.get('cols', []))
