"""Company working days and fixed paydays for payroll planning and previews."""
from calendar import monthrange
from datetime import date, datetime, timedelta
from functools import lru_cache

import pytz

DEFAULT_WORKDAYS = frozenset(range(5))
MAX_DAYS_BACK = 10


def next_month(year, month):
    """The month after this one, as ``(year, month)``."""
    return (year + 1, 1) if month == 12 else (year, month + 1)


class PayCalendar:
    """Look up each date in its own month, caching only for this calculation."""

    def __init__(self, load_month):
        self.month = lru_cache(maxsize=36)(load_month)

    def __contains__(self, day):
        return day in self.month(day.year, day.month)[1]


def planned_payday(year, month, day, cutoff_day):
    """Choose the pay month before moving payday. Never adjust the closing day."""
    number = max(1, int(day or 1))
    if cutoff_day and number <= cutoff_day:
        year, month = next_month(year, month)
    return date(year, month, min(number, monthrange(year, month)[1]))


def fixed_payday(year, month, day, cutoff_day, workdays, holidays):
    """Return the payday and counts of non-working days and holidays skipped."""
    planned = planned_payday(year, month, day, cutoff_day)
    weekends = holiday_count = 0
    for offset in range(MAX_DAYS_BACK + 1):
        candidate = planned - timedelta(days=offset)
        if candidate.weekday() not in (workdays or DEFAULT_WORKDAYS):
            weekends += 1
        elif holidays and candidate in holidays:
            holiday_count += 1
        else:
            return candidate, weekends, holiday_count
    # No working date within ten days. Keep the original date and show no move.
    return planned, 0, 0


def company_calendar(company, year, month_no):
    calendar = company.resource_calendar_id
    if not calendar:
        return DEFAULT_WORKDAYS, set(), '', False
    days = {int(line.dayofweek) for line in calendar.attendance_ids if line.dayofweek}
    # Leave times are stored in UTC. A local Friday holiday can start on
    # Thursday in UTC and must not turn Thursday into a second holiday.
    zone = pytz.timezone(calendar.tz or 'UTC')

    def midnight(y, m):
        return zone.localize(datetime(y, m, 1)).astimezone(pytz.utc).replace(tzinfo=None)

    first, end = midnight(year, month_no), midnight(*next_month(year, month_no))
    leaves = calendar.env['resource.calendar.leaves'].sudo().search([
        ('resource_id', '=', False), ('time_type', '=', 'leave'),
        ('company_id', 'in', [False, company.id]),
        ('calendar_id', 'in', [False, calendar.id]),
        ('date_from', '<', end), ('date_to', '>=', first),
    ])
    holidays = set()
    for leave in leaves:
        start = pytz.utc.localize(max(first, leave.date_from)).astimezone(zone).date()
        stop = pytz.utc.localize(min(end - timedelta(microseconds=1), leave.date_to)).astimezone(zone).date()
        while start <= stop:
            holidays.add(start)
            start += timedelta(days=1)
    return days or DEFAULT_WORKDAYS, holidays, calendar.name or '', True
