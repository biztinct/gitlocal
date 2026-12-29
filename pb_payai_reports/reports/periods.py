"""Inclusive calendar periods. Last means completed, this ends today."""
from calendar import monthrange
from datetime import date, timedelta
import re

DAY = timedelta(days=1)
PRESETS = ('this_month', 'last_month', 'last_3_months', 'last_6_months', 'last_12_months',
           'this_quarter', 'last_quarter', 'this_year', 'last_year')
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June',
          'July', 'August', 'September', 'October', 'November', 'December')


def shift(day, months):
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def bounds(period):
    return date.fromisoformat(period['from']), date.fromisoformat(period['to'])


def period_of(start, end):
    return {'from': start.isoformat(), 'to': end.isoformat()}


def parse_period(spec, today):
    if not isinstance(spec, dict):
        raise ValueError
    if set(spec) == {'preset'} and spec['preset'] in PRESETS:
        name = spec['preset']
        size = 12 if name.endswith('year') else 3 if name.endswith('quarter') else 1
        first = today.replace(day=1, month=today.month - (today.month - 1) % size)
        if name.startswith('this'):
            start, end = first, today
        else:
            size = int(name.split('_')[1]) if name.endswith('months') else size
            start, end = shift(first, -size), first - DAY
    elif set(spec) == {'from', 'to'} and all(
            isinstance(s, str) and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', s)
            for s in spec.values()):
        start, end = bounds(spec)
    else:
        raise ValueError
    # Leave space for time zone conversion and an exclusive upper bound.
    if (start <= date.min or end >= date.max - DAY or start > end
            or (end.year - start.year) * 12 + end.month - start.month >= 36):
        raise ValueError
    return period_of(start, end)


def previous_period(period):
    start, end = bounds(period)
    if start.day == 1 and end.day == monthrange(end.year, end.month)[1]:
        months = (end.year - start.year) * 12 + end.month - start.month + 1
        return period_of(shift(start, -months), start - DAY)
    return period_of(start - (end - start) - DAY, start - DAY)


def same_period_last_year(period):
    start, end = bounds(period)
    last = shift(end, -12)
    if start.day == 1 and end.day == monthrange(end.year, end.month)[1]:
        last = last.replace(day=monthrange(last.year, last.month)[1])
    return period_of(shift(start, -12), last)


def bucket_label(day, unit='month', translate=None):
    _ = translate or str
    if unit == 'year':
        return str(day.year)
    if unit == 'quarter':
        return _('Q%(quarter)s %(year)s') % dict(quarter=(day.month - 1) // 3 + 1, year=day.year)
    if unit != 'month':
        raise ValueError
    return f'{_(MONTHS[day.month - 1])} {day.year}'


def buckets(period, unit='month'):
    start, end = bounds(period)
    size = {'month': 1, 'quarter': 3, 'year': 12}[unit]
    while start <= end:
        last_month = start.month + size - 1 - (start.month - 1) % size
        stop = min(end, date(start.year, last_month, monthrange(start.year, last_month)[1]))
        yield start, stop
        if stop == end:
            break
        start = stop + DAY


def long_date(day, translate=None):
    _ = translate or str
    return _('%(day)s %(month)s %(year)s') % dict(day=day.day, month=_(MONTHS[day.month - 1]), year=day.year)


def local_time(stamp, translate=None, format_day=None):
    _ = translate or str
    return _('%(date)s, %(hour)s:%(minute)s %(part)s') % dict(
        date=format_day(stamp.date()) if format_day else long_date(stamp.date(), _),
        hour=stamp.hour % 12 or 12, minute=f'{stamp.minute:02}', part=_('pm') if stamp.hour >= 12 else _('am'))
