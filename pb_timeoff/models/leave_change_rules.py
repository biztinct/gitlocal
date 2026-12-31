"""Calendar boundaries and saved payroll evidence. No balance arithmetic here."""
from datetime import timedelta
import json


def can_shorten(unit, amount):
    """Keep at least one whole day, one half day or one minute respectively."""
    if unit == 'hour':
        return round(amount * 60) > 1
    return amount > (0.5 if unit == 'half_day' else 1)


def removed_dates(first, last, start, end, keep=None):
    """Inclusive request dates, with half-day or hour boundaries within a day.

    A changed boundary removes part of that date, even when neither date moves.
    Never expand one end to compensate for time removed from the other.
    """
    def days(a, b):
        return {a + timedelta(days=i) for i in range((b - a).days + 1)}

    if keep is None:
        return days(first, last)
    a, b, left, right = keep
    if a > b or (a, left) < (first, start) or (b, right) > (last, end) or (a == b and left >= right):
        raise ValueError
    removed = days(first, a) | days(b, last)
    removed.difference_update((a, b))
    if left != (start if a == first else 0):
        removed.add(a)
    if right != (end if b == last else 1):
        removed.add(b)
    if not removed:
        raise ValueError
    return removed


def snapshot_days(payload, leave_id, dates):
    """Only approved sources in the saved inputs of this employee's payslip."""
    matched = False
    daily = None
    for item in json.loads(payload)['inputs']:
        if not any(ref[0] == 'hr.leave' and ref[1] == leave_id and ref[3] == 'validate'
                   for ref in item.get('source_ids', []) if isinstance(ref, list) and len(ref) >= 4):
            continue
        matched = True
        evidence = item.get('evidence') or {}
        # Some derived inputs repeat the source list without day details.
        # Prefer the original daily evidence whenever it is available.
        daily = evidence.get('daily_facts') or (evidence.get('facts') or {}).get('days')
        if daily:
            break
    if not matched:
        return set()
    if not daily:
        return set(dates)
    # Only an explicit zero is evidence that this day was unused.
    return {day for day in dates if day.isoformat() not in daily
            or daily[day.isoformat()].get('leave_hours') != 0}
