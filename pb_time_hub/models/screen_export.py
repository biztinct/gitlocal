"""TIMESHEETS stage 4 — "Download Excel" from the Hours grid: what is on the
screen, nothing more.

Two sheets, in the reader's language:

* "Hours by day" — one row per person per day that has something on the
  screen (clock times, hours, a leave, a day off, a public holiday, a
  question): person, code, department, the date (a real date), the clock-in
  and clock-out (real times, ``hh:mm AM/PM``; ``+1`` when the clock-out is the
  next day) when clock times are on, the kinds of hours switched on (all six
  for Overall) and the day's status.
* "Period totals" — one row per person, the same kinds of hours, and a last
  row for everyone.

Hours are real numbers written the person's way: ``8.5`` or ``8 h 30 min``
(an Excel duration format over the same number), so sums still work.
"""
import base64
import io
from datetime import date, time

import xlsxwriter

from .attendance_export import MEASURES
from .time_format import hours_excel_format, hours_text

NAVY, PURPLE = '#1A2546', '#4A4194'


def _labels(env):
    """The six easier names, as on the screen (owner decision, 18 Dec 2026)."""
    return {
        'normal': env._('Normal hours'),
        'overtime': env._('Overtime worked'),
        'approved': env._('Overtime approved'),
        'excess': env._('Over the limit (estimate)'),
        'bonus': env._('Bonus hours approved'),
        'night': env._('Night hours'),
    }


#: the order the buttons show the kinds of hours in
ORDER = ('normal', 'overtime', 'approved', 'excess', 'bonus', 'night')


def _clock(label):
    """'07:30 AM' → datetime.time, or None."""
    if not label:
        return None
    try:
        hhmm, half = label.split(' ')
        h, m = (int(x) for x in hhmm.split(':'))
    except ValueError:
        return None
    h = h % 12 + (12 if half.upper() == 'PM' else 0)
    return time(h, m)


def screen_workbook(env, data, view, zones, period):
    measures = [k for k in ORDER if k in MEASURES and (view['show'] == ['overall'] or k in view['show'])]
    overall = view['show'] == ['overall']
    # fix round 1 (B2): clock times can be switched off in Overall too
    clock = bool(view['clock'])
    names = _labels(env)
    divide, _fmt = hours_excel_format(env, view['style'])
    hm = divide != 1

    def amount(value):
        # "8 h 30 min": whole minutes, rounded the way the screen rounds them,
        # so Excel never shows a minute less than the grid (27.51 h = 27 h 31 min)
        if not hm:
            return round(value or 0.0, 2) or 0.0
        return round((value or 0.0) * 60) / 60.0 / divide

    def minutes_amount(minutes):
        # a total in "8 h 30 min" is the sum of the whole minutes of the cells
        # the reader sees (fix round 1, C4), not the rounded sum of hours
        return (minutes or 0) / 60.0 / divide
    one_zone = len(set(zones.values())) <= 1

    out = io.BytesIO()
    book = xlsxwriter.Workbook(out, {'in_memory': True, 'strings_to_formulas': False,
                                     'strings_to_urls': False, 'strings_to_numbers': False})

    def style(**props):
        return book.add_format(dict({'font_name': 'Calibri', 'font_size': 11, 'valign': 'vcenter',
                                     'font_color': NAVY}, **props))

    title = style(bold=True, font_size=16, font_color='#FFFFFF', bg_color=NAVY, indent=1)
    sub = style(bg_color='#EEF1FA', bold=True, indent=1)
    note = style(bg_color='#F4F6FC', text_wrap=True, indent=1)
    head = style(bold=True, font_color='#FFFFFF', bg_color=NAVY, text_wrap=True, align='center')
    head_new = style(bold=True, font_color='#FFFFFF', bg_color=PURPLE, text_wrap=True, align='center')
    text = style()
    day_fmt = style(num_format='ddd d mmm yyyy', align='left')
    time_fmt = style(num_format='hh:mm AM/PM', align='center')
    time_next = style(num_format='hh:mm AM/PM "+1"', align='center')
    total_text = style(bold=True, bg_color='#EDEAF8')
    count_text = style(align='right')
    count_total = style(bold=True, bg_color='#EDEAF8', align='right')
    formats = {}

    def hours_cell(ws, r, col, minutes, value, total=False):
        """Write an amount as a real number in the reader's style: '8 h',
        '30 min', '8 h 5 min' or '0' — the same words the screen shows."""
        _d, fmt = hours_excel_format(env, view['style'], minutes if hm else None)
        key = (fmt, total)
        if key not in formats:
            formats[key] = (style(bold=True, bg_color='#EDEAF8', num_format=fmt, align='right') if total
                            else style(num_format=fmt, align='right'))
        ws.write_number(r, col, value, formats[key])

    shown = env._('Overall') if overall else ', '.join(names[k] for k in measures)
    # the banner writes 8.5 the reader's way ("8,5" in Vietnamese)
    style_words = hours_text(env, 8.5, view['style'])
    people = env._('%s people', data['count'])
    line = ' · '.join([env._('Showing: %s', shown), env._('Hours as %s', style_words), people])
    if one_zone and zones:
        line += ' · ' + env._("Times follow each person's work zone: %s", next(iter(zones.values())))

    def banner(ws, sheet_title, width):
        ws.hide_gridlines(2)
        last = max(3, width - 1)
        ws.merge_range(0, 0, 0, last, sheet_title, title)
        ws.merge_range(1, 0, 1, last, period, sub)
        ws.merge_range(2, 0, 2, last, line, note)
        ws.set_row(0, 30)
        ws.set_row(2, 30)
        ws.set_landscape()
        ws.fit_to_pages(1, 0)
        ws.repeat_rows(0, 4)

    # ---------------------------------------------------------- by day
    ws = book.add_worksheet(env._('Hours by day')[:31])
    cols = [(env._('Person'), 28), (env._('Employee code'), 15), (env._('Department'), 24),
            (env._('Date'), 18)]
    if not one_zone:
        cols.append((env._('Time zone'), 30))
    if clock:
        cols += [(env._('Clock in'), 13), (env._('Clock out'), 13)]
    cols += [(names[k], 15) for k in measures]
    cols.append((env._('Status'), 44))
    banner(ws, env._('Hours grid'), len(cols))
    for i, (label, width) in enumerate(cols):
        ws.set_column(i, i, width)
        ws.write(4, i, label, head_new if label in (env._('Clock in'), env._('Clock out')) else head)
    ws.set_row(4, 32)
    ws.freeze_panes(5, 1)
    r = 5
    for row in data['rows']:
        for iso in sorted(row['days']):
            c = row['days'][iso]
            status = c.get('status') or ''
            has_hours = any(c.get(k) for k in MEASURES)
            if not (status or has_hours or c.get('punches')):
                continue
            col = 0
            for value in (row['name'], row['code'], row['department']):
                ws.write_string(r, col, str(value or ''), text)
                col += 1
            ws.write_datetime(r, col, date.fromisoformat(iso), day_fmt)
            col += 1
            if not one_zone:
                ws.write_string(r, col, zones.get(row['id'], ''), text)
                col += 1
            if clock:
                cin, cout = _clock(c.get('clock_in')), _clock(c.get('clock_out'))
                if cin:
                    ws.write_datetime(r, col, cin, time_fmt)
                else:
                    ws.write_blank(r, col, None, time_fmt)
                if cout:
                    ws.write_datetime(r, col + 1, cout, time_next if c.get('out_next_day') else time_fmt)
                else:
                    ws.write_blank(r, col + 1, None, time_fmt)
                col += 2
            counted = not c.get('pending_update') and (has_hours or status in ('ok', 'review', 'fix'))
            minutes = c.get('minutes') or {}
            for k in measures:
                if counted:
                    hours_cell(ws, r, col, minutes.get(k, 0), amount(c.get(k)))
                else:
                    ws.write_blank(r, col, None, text)
                col += 1
            ws.write_string(r, col, _status_words(env, c), text)
            r += 1
    if r == 5:
        ws.write_string(5, 0, env._('Nothing to show for this period.'), note)
    else:
        ws.autofilter(4, 0, r - 1, len(cols) - 1)

    # ---------------------------------------------------------- totals
    ws = book.add_worksheet(env._('Period totals')[:31])
    cols = [(env._('Person'), 28), (env._('Employee code'), 15), (env._('Department'), 24)]
    cols += [(names[k], 15) for k in measures]
    # the screen's two counts, in the screen's words (fix round 1, A1)
    cols += [(env._('To fix'), 12), (env._('Overtime to approve'), 16)]
    banner(ws, env._('Period totals'), len(cols))
    for i, (label, width) in enumerate(cols):
        ws.set_column(i, i, width)
        ws.write(4, i, label, head)
    ws.set_row(4, 32)
    ws.freeze_panes(5, 1)

    def total_amount(src, k):
        return minutes_amount((src.get('minutes') or {}).get(k, 0)) if hm else amount(src['totals'][k])

    r = 5
    for row in data['rows']:
        for i, value in enumerate((row['name'], row['code'], row['department'])):
            ws.write_string(r, i, str(value or ''), text)
        for i, k in enumerate(measures, 3):
            hours_cell(ws, r, i, (row.get('minutes') or {}).get(k, 0), total_amount(row, k))
        ws.write_number(r, 3 + len(measures), row.get('fix') or 0, count_text)
        ws.write_number(r, 4 + len(measures), row.get('ot_wait') or 0, count_text)
        r += 1
    ws.merge_range(r, 0, r, 2, env._('Everyone'), total_text)
    for i, k in enumerate(measures, 3):
        hours_cell(ws, r, i, (data.get('minutes') or {}).get(k, 0), total_amount(data, k), total=True)
    ws.write_number(r, 3 + len(measures), data.get('fix') or 0, count_total)
    ws.write_number(r, 4 + len(measures), data.get('ot_wait') or 0, count_total)

    book.close()
    return base64.b64encode(out.getvalue()).decode()


def _status_words(env, c):
    """The day's status in the day sheet's own words (one rule, fix round 1:
    "Late 40 min", "No clock-in or clock-out", "All good", "Day off" …), plus
    "By hand" when a time was typed in by hand."""
    status = c.get('status') or ''
    if status in ('leave', 'day_off', 'absent', 'holiday'):
        words = [c.get('tag') or '']
    else:
        words = [c.get('label') or '']
    if c.get('edited'):
        words.append(env._('By hand'))
    return ' · '.join(w for w in dict.fromkeys(words) if w)
