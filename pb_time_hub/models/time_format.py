"""TIMESHEETS stage 3 — the ONE way the Timesheets area writes a time, a day
and a zone for people to read.

* Clock time: ``clock_label`` — "07:30 AM" (two-digit hour, AM/PM, never
  seconds). It is the function stage 1 wrote in pb_attendance_flow; it is
  re-exported here (not copied) so every screen above pb_attendance_flow
  imports the same one.
* Day: ``day_label`` — "Mon 14 Dec", in the reader's language; the year is
  added only when the caller says the period crosses a year.
* Zone: ``zone_label`` — "Ho Chi Minh City time (GMT+7)", stage 1's words.
* The zone itself is ALWAYS ``hr.attendance._pb_local_tz`` (person's zone →
  company work schedule zone → UTC; never the viewer's zone). It is the zone
  that decides which day a clock record counts under, so a time is shown in
  the same zone its day is decided in.

24-hour stays on the wire and in the database; these helpers are for words.
"""
import pytz
from babel.dates import format_date as babel_format_date

from odoo.addons.pb_attendance_flow.models.attendance_fix import clock_label  # noqa: F401 — re-export

__all__ = ['clock_label', 'minutes_of', 'local_dt', 'day_label', 'zone_label',
           'clock_of', 'crosses_year', 'punch_labels', 'zone_words']


def local_dt(tzinfo, dt_utc):
    """naive UTC → naive wall clock in `tzinfo` (None stays None)."""
    if not dt_utc:
        return None
    return pytz.UTC.localize(dt_utc).astimezone(tzinfo).replace(tzinfo=None)


def minutes_of(dt_local):
    """Minutes of the day of a wall-clock datetime."""
    return dt_local.hour * 60 + dt_local.minute


def clock_of(tzinfo, dt_utc):
    """naive UTC → '07:30 AM' in `tzinfo` ('' for an empty value)."""
    local = local_dt(tzinfo, dt_utc)
    return clock_label(minutes_of(local)) if local else ''


def crosses_year(first, last):
    return bool(first and last and first.year != last.year)


def day_label(env, value, with_year=False):
    """'Mon 14 Dec' (or 'Mon 14 Dec 2026' when `with_year`), reader's language."""
    if not value:
        return ''
    flow = env['pb.attendance.flow']
    if not with_year:
        return flow._day_label(value)
    try:
        return babel_format_date(value, 'EEE d MMM y', locale=flow._babel())
    except Exception:   # noqa: BLE001 — never fail a screen over a word
        return '%s %d %s %d' % (value.strftime('%a'), value.day,
                                value.strftime('%b'), value.year)


def punch_labels(attendance, zone_name):
    """{'in_label', 'out_label', 'out_next_day'} of one clock record in `zone_name`."""
    tz = pytz.timezone(zone_name or 'UTC')
    ci = local_dt(tz, attendance.check_in)
    co = local_dt(tz, attendance.check_out)
    return {
        'in_label': clock_label(minutes_of(ci)) if ci else '',
        'out_label': clock_label(minutes_of(co)) if co else '',
        'out_next_day': bool(ci and co and co.date() > ci.date()),
    }


def zone_words(env, zone_name, on_date=None):
    """'Asia/Ho_Chi_Minh' → 'Ho Chi Minh City time (GMT+7)'."""
    try:
        return zone_label(env, pytz.timezone(zone_name or 'UTC'), on_date)
    except Exception:   # noqa: BLE001 — an odd name keeps its own words
        return zone_name or ''


def zone_label(env, tzinfo, on_date=None):
    """'Ho Chi Minh City time (GMT+7)' — stage 1's plain zone words."""
    return env['pb.attendance.flow']._zone_label(tzinfo, on_date)
