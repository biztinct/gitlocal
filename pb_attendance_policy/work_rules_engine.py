"""Pure, shared calculations for opt-in work rules and their screen examples.

Times are timezone-aware instants. A finish band is measured in minutes after
the normal shift ends; an uncovered interval needs review, never a guessed rate.
"""
from copy import deepcopy
from datetime import timedelta
import math


def number(value, name, low=0, high=1440):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError('%s must be a number from %s to %s.' % (name, low, high))
    return float(value)


def validate_group(group):
    g = deepcopy(group)
    if not str(g.get('name') or '').strip() or not str(g.get('key') or '').strip():
        raise ValueError('Each staff group needs a name and code.')
    if g.get('basis', 'shift') not in ('shift', 'daily', 'weekly'):
        raise ValueError('Choose shift, daily or weekly overtime.')
    if g.get('method', 'exact') not in ('exact', 'blocks', 'bands'):
        raise ValueError('Choose exact minutes, full blocks or finish times.')
    if g.get('minimum_mode', 'all') not in ('all', 'above'):
        raise ValueError('Choose how the minimum time is counted.')
    for key, default, high in [('threshold', 8, 168), ('minimum', 0, 1440), ('grace', 0, 60),
                               ('block', 30, 1440), ('required_normal', 0, 24)]:
        g[key] = number(g.get(key, default), key, high=high)
    if g.get('method') == 'blocks' and not g['block']:
        raise ValueError('A full block must be longer than zero minutes.')
    if g.get('basis') == 'weekly' and not g['threshold']:
        raise ValueError('Enter the normal weekly hours.')
    if not isinstance(g.get('allow_late', True), bool):
        raise ValueError('Choose whether late arrivals can receive overtime.')
    g['allow_late'] = g.get('allow_late', True)
    if g.get('method') == 'bands' and g.get('basis', 'shift') != 'shift':
        raise ValueError('Finish times need overtime after the shift. Use exact minutes or blocks for a daily or weekly total.')
    bands = sorted(g.get('bands') or [], key=lambda b: b.get('from', -1))
    previous = []
    for b in bands:
        lo = number(b.get('from'), 'From minutes', high=2880)
        hi = number(b.get('to'), 'Before minutes', high=2880)
        counted = number(b.get('count'), 'Count until minutes', high=2880)
        templates = b.get('templates') or []
        if not isinstance(templates, list) or any(type(i) is not int or i <= 0 for i in templates):
            raise ValueError('Choose shifts from the list for each finish-time row.')
        overlaps = any(lo < end and (not templates or not scope or set(templates) & set(scope))
                       for end, scope in previous)
        if hi <= lo or overlaps or counted > lo + g['grace']:
            raise ValueError('Finish rows must not overlap. Counted time cannot exceed arrival at the row plus the early-leaving allowance.')
        previous.append((hi, templates))
    g['bands'] = bands
    return g


def interval_hours(start, end, breaks):
    if end <= start:
        return 0.
    points = sorted({start, end, *[p for a, b in breaks for p in (a, b) if start < p < end]})
    return sum((b-a).total_seconds()/3600 for a, b in zip(points, points[1:])
               if not any(x <= a and b <= y for x, y in breaks))


def apply_rules(result, group, start, normal_end, breaks, arrangement=None, week_used=0):
    """Retain actual punches and worked hours; return eligible OT separately.

    No ceiling split or approval occurs here. Those remain the existing
    authoritative overtime approval and ceiling workflows.
    """
    if result.get('error'):
        return result
    from datetime import datetime
    out = deepcopy(result)
    g = validate_group(group)
    a = arrangement or {}
    first, last = [datetime.fromisoformat(out[k]) for k in ('first', 'last')]
    actual_normal = interval_hours(max(first, start), min(last, normal_end), breaks)
    early_actual = interval_hours(first, min(last, start), breaks)
    out['worked_hours'] = interval_hours(first, last, breaks)
    out['actual_normal_hours'] = actual_normal
    out['early_worked_hours'] = early_actual
    out['recorded_overtime_hours'] = out['overtime_hours'] + early_actual
    out['paid_credit_hours'] = 0.
    target = float(a.get('paid_normal_hours') or 0)
    required = float(a.get('required_work_hours') or 0)
    if required and target and out['day_kind'] == 'weekday':
        # This rule explicitly needs actual work; paid lateness grace is not work.
        grace = out.get('grace_hours', 0.)
        out['normal_hours'] = max(0., out['normal_hours'] - grace)
        out['grace_hours'] = 0.
        if actual_normal + 1e-8 >= required:
            credit = max(0., min(target - out['normal_hours'], target-required))
            out['normal_hours'] += credit
            out['paid_credit_hours'] = credit
    normal = out['normal_hours']
    raw_late = interval_hours(max(first, normal_end), last, breaks)
    basis = g.get('basis', 'shift')
    if basis == 'daily':
        base_normal = min(out['worked_hours'], g['threshold'])
        candidate = max(0., out['worked_hours'] - base_normal - max(0., out['penalty_hours']-base_normal))
        out['normal_hours'] = max(0., base_normal - out['penalty_hours'])
    elif basis == 'weekly':
        remaining = max(0., g['threshold']-week_used)
        base_normal = min(out['worked_hours'], remaining)
        candidate = max(0., out['worked_hours']-base_normal-max(0., out['penalty_hours']-base_normal))
        out['normal_hours'] = max(0., base_normal-out['penalty_hours'])
    else:
        candidate = out['overtime_hours']
    if out['day_kind'] != 'weekday':
        candidate = out['overtime_hours']
        out['normal_hours'] = 0.
    normal = out['normal_hours']
    review = ''
    eligible = ((out['day_kind'] != 'weekday' or normal + 1e-8 >= g['required_normal'])
                and (g['allow_late'] or out['late_minutes'] <= 0))
    if not eligible:
        candidate = 0.
    elif g.get('method') == 'bands' and out['day_kind'] == 'weekday':
        finish = max(0., (last-normal_end).total_seconds()/60)
        if finish:
            applies = not g.get('band_templates') or out.get('template_id') in g['band_templates']
            rows = [b for b in g['bands'] if b['from'] <= finish < b['to']
                    and (not b.get('templates') or out.get('template_id') in b['templates'])] if applies else []
            if len(rows) != 1:
                review = 'No finish-time rule covers this clock-out. HR must review the overtime.'
                candidate = 0.
            else:
                allowed_end = normal_end + timedelta(minutes=rows[0]['count'])
                limit = interval_hours(max(first, normal_end), allowed_end, breaks)
                # Only the configured early-leaving allowance can credit unworked minutes.
                candidate = min(limit, candidate + g['grace']/60)
    elif g.get('method') == 'blocks':
        candidate = math.floor((candidate*60+g['grace']+1e-8)/g['block'])*g['block']/60
    if candidate*60 + 1e-8 < g['minimum']:
        candidate = 0.
    elif g.get('minimum_mode') == 'above':
        candidate = max(0., candidate-g['minimum']/60)
    early = min(early_actual, float(a.get('early_limit_hours') or 0)) if basis == 'shift' and eligible else 0.
    out.update(overtime_hours=round(candidate+early, 8), early_overtime_hours=early,
               overtime_review=review, overtime_group=g['key'], overtime_rule=deepcopy(g),
               arrangement=deepcopy(a), week_used_hours=week_used,
               unapproved_recorded_hours=max(0., raw_late+early_actual-candidate-early))
    return out


def matching_shift(first, candidates, tolerance_minutes=120, tie_minutes=15):
    """Match the start punch only. An unknown or tied shift requires review."""
    matches = sorted(((abs((first-c['start']).total_seconds())/60, c['key']) for c in candidates))
    if not matches or matches[0][0] > tolerance_minutes:
        return None
    if len(matches) > 1 and matches[1][0]-matches[0][0] < tie_minutes:
        return None
    return matches[0][1]


def probation_fraction(actual_normal, full_day_hours):
    """Partial days accumulate; overtime never accelerates probation."""
    return min(1., max(0., actual_normal)/full_day_hours) if full_day_hours > 0 else 0.


def extra_breaks(start, rows):
    """Configured clock-time breaks during the 24 hours from the shift start.

    The interval calculator merges overlapping breaks, including a break already
    present on the normal shift. Only the portion actually worked is removed.
    """
    result = []
    for row in rows:
        hour, minute = map(int, row['start'].split(':'))
        midnight = start.replace(hour=0, minute=0, second=0, microsecond=0)
        for day in (0, 1):
            begin = midnight + timedelta(days=day, hours=hour, minutes=minute)
            finish = begin + timedelta(minutes=row['minutes'])
            if finish > start and begin < start + timedelta(hours=24):
                result.append((begin, finish))
    return result


def validate_extra_time(values):
    number(values.get('capture_after_hours', 0), 'Hours to look for a late clock-out', 0, 18)
    rows = values.get('overtime_breaks', [])
    if not isinstance(rows, list) or len(rows) > 8:
        raise ValueError('Use at most eight overtime breaks.')
    import re
    for row in rows:
        if not isinstance(row, dict) or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]', str(row.get('start', ''))):
            raise ValueError('Enter a break start time, such as 23:30.')
        number(row.get('minutes'), 'Break minutes', 1, 360)
