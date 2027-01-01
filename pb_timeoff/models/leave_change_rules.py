"""Calendar boundaries for approved leave changes. No balance arithmetic here."""
from datetime import timedelta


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
