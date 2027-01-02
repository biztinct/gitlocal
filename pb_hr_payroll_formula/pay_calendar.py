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


def _closed_dates(leaves, zone, year, month, hours):
    """A company closure must cover the local day or every scheduled shift."""
    if not leaves:
        return set()

    def local(stamp):
        return pytz.utc.localize(stamp).astimezone(zone).replace(tzinfo=None)

    # Merge touching closures so separate morning and afternoon records can
    # cover one shift. Ends are exclusive, including midnight of the next day.
    intervals = []
    for start, stop in sorted((local(row.date_from), local(row.date_to)) for row in leaves):
        if intervals and start <= intervals[-1][1]:
            intervals[-1] = (intervals[-1][0], max(stop, intervals[-1][1]))
        else:
            intervals.append((start, stop))

    def covered(start, stop):
        return any(left <= start and stop <= right for left, right in intervals)

    holidays = set()
    for number in range(1, monthrange(year, month)[1] + 1):
        day = datetime(year, month, number)
        shifts = hours.get(day.weekday())
        # All-day entries can end at the final stored second (23:59:59).
        if covered(day, day + timedelta(days=1, seconds=-1)) or (
                shifts and all(covered(day + start, day + stop) for start, stop in shifts)):
            holidays.add(day.date())
    return holidays


def company_calendar(company, year, month_no):
    calendar = company.resource_calendar_id
    if not calendar:
        return DEFAULT_WORKDAYS, set(), '', False
    # Take the union of working periods in both weeks. Section headings can
    # carry a default weekday, and a break alone is not a working period.
    hours = {}
    for line in calendar.attendance_ids:
        if line.display_type or line.day_period == 'lunch' or line.hour_to <= line.hour_from:
            continue
        hours.setdefault(int(line.dayofweek), set()).add((
            timedelta(hours=line.hour_from), timedelta(hours=line.hour_to)))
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
        ('date_from', '<', end), ('date_to', '>', first),
    ])
    holidays = _closed_dates(leaves, zone, year, month_no, hours)
    return set(hours) or DEFAULT_WORKDAYS, holidays, calendar.name or '', True
