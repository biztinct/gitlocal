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

TIMESHEETS stage 4 — hours "your way": ``hours_text`` writes an amount of
hours as the person chose on the screen, ``8.5`` (decimal) or ``8 h 30 min``
(hm); ``hours_excel_format`` is the same choice as an Excel number format, so
an hours cell stays a real number. The browser twin is ``hoursText`` in
``pb_time_hub/static/src/js/hours_format.js``; both round to whole minutes.
"""
import pytz
from babel.dates import format_date as babel_format_date
from babel.numbers import format_decimal

from odoo.addons.pb_attendance_flow.models.attendance_fix import clock_label  # noqa: F401 — re-export

__all__ = ['clock_label', 'minutes_of', 'local_dt', 'day_label', 'zone_label',
           'clock_of', 'crosses_year', 'punch_labels', 'zone_words',
           'HOURS_STYLES', 'hours_style', 'hours_text', 'hours_excel_format']

#: how hours are written: '8.5' or '8 h 30 min' (owner, stage 4)
HOURS_STYLES = ('decimal', 'hm')


def hours_style(value):
    """A known style name; anything else reads as the decimal default."""
    return value if value in HOURS_STYLES else 'decimal'


def _hm_words(env):
    """The two unit words of the 8 h 30 min style, in the reader's language
    (the hours unit "h", the minutes unit "min")."""
    if env is None:
        return 'h', 'min'
    return env._('h'), env._('min')


def hours_text(env, value, style='decimal'):
    """8.5 → '8.5' (decimal) or '8 h 30 min' (hm), in the reader's language.

    Whole minutes: 8.333 h is '8 h 20 min' and '8.33'. Zero minutes drop
    ('8 h'); less than an hour drops the hours ('30 min'); zero is '0'.
    """
    # `or 0.0`: a tiny minus rounds to -0.0, which must read "0", never "-0"
    number = round(float(value or 0.0), 2) or 0.0
    if hours_style(style) == 'decimal':
        lang = (env.lang or 'en_US') if env else 'en_US'
        try:
            return format_decimal(number, format='#,##0.##', locale=lang)
        except Exception:   # noqa: BLE001 — an odd language code reads as English
            return format_decimal(number, format='#,##0.##', locale='en_US')
    minutes = int(round(abs(float(value or 0.0)) * 60))
    if not minutes:
        return '0'
    sign = '-' if float(value or 0.0) < 0 else ''
    h, m = divmod(minutes, 60)
    unit_h, unit_m = _hm_words(env)
    if h and m:
        return '%s%d %s %d %s' % (sign, h, unit_h, m, unit_m)
    if h:
        return '%s%d %s' % (sign, h, unit_h)
    return '%s%d %s' % (sign, m, unit_m)


def hours_excel_format(env, style='decimal', minutes=None):
    """(divide_by, number format) for an hours cell in the chosen style.

    decimal: the hours as they are, 'General' ('8.5', '8').
    hm: the hours as a day fraction (value / 24). Fix round 1 (C8): the
    format follows the amount the cell holds (``minutes``, whole minutes) so
    Excel writes what the screen writes — '8 h' (not '8 h 00 min'),
    '30 min', '8 h 5 min' and '0'.
    """
    if hours_style(style) == 'decimal':
        return 1, 'General'
    unit_h, unit_m = (w.replace('"', '') for w in _hm_words(env))
    if minutes is None:
        return 24, '[h] "%s" m "%s"' % (unit_h, unit_m)
    minutes = abs(int(minutes))
    if not minutes:
        return 24, '0'
    if not minutes % 60:
        return 24, '[h] "%s"' % unit_h
    if minutes < 60:
        return 24, '[m] "%s"' % unit_m
    return 24, '[h] "%s" m "%s"' % (unit_h, unit_m)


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
