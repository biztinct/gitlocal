"""Current attendance export. Times are Excel values, with local clock readings for diagnosis."""
import base64
import io
import math
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta

import pytz
import xlsxwriter

from .time_format import clock_label

MEASURES = ('normal', 'overtime', 'excess', 'bonus', 'approved', 'night')
LABELS = ('Normal hours', 'Overtime worked', 'Over the limit (estimate)',
          'Bonus hours approved', 'Overtime approved', 'Night hours')
CLOCKS = ['Punch-in', 'Punch-out', 'Out date', 'Roster start', 'Roster end', 'End date', 'Time zone']
DETAIL = ['Punch status', 'Roster status', 'Clock records', 'Saved attendance', 'Configured shifts']
NAVY, GREEN, PURPLE = '#1A2546', '#006A67', '#4A4194'
DURATION = '[h]:mm'


def _file_day(value):
    """'Thu 1 Oct 2026' — the Excel date cells' own `ddd d mmm yyyy`."""
    names = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')
    months = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')
    return '%s %d %s %d' % (names[value.weekday()], value.day, months[value.month - 1], value.year)


def local_clock(utc, zone):
    return pytz.utc.localize(utc).astimezone(pytz.timezone(zone)).replace(tzinfo=None)


def clock_columns(day, cell, templates, zone, today, tomorrow):
    """Retain individual events and split shifts without inventing a combined pair."""
    tz = pytz.timezone(zone)

    def local(value):
        return datetime.fromisoformat(value).astimezone(tz).replace(tzinfo=None) if value else None

    def clock(stamp):
        return stamp.time().replace(second=0, microsecond=0) if stamp else None

    def show(stamp):
        if stamp is None:
            return '—'
        label = clock_label(stamp.hour * 60 + stamp.minute)   # the one format (S3)
        delta = (stamp.date() - day).days
        return label + (' (%+d)' % delta if delta else '')

    sessions = sorted([(local(p['in']), local(p['out'])) for p in cell['punches']], key=lambda p: p[0])
    start, end = sessions[0] if len(sessions) == 1 else (None, None)
    midnight = datetime.combine(day, time.min)
    windows = []
    for begin, finish, night, state in templates:
        opening = midnight + timedelta(minutes=round(begin * 60))
        closing = midnight + timedelta(days=int(night or finish < begin), minutes=round(finish * 60))
        windows.append((opening, closing))
    windows.sort()
    opening, closing = windows[0] if len(windows) == 1 else (None, None)
    roster = ', '.join(dict.fromkeys(t[3].capitalize() for t in templates)) or 'No roster'
    if len(windows) > 1:
        roster += ' (multiple)'
    # Match the Timesheets evidence window even if a night shift was rostered as a day.
    cutoff = max((b for _, b in sessions if b), default=None)
    if cutoff is None and windows:
        early_day = today and min(today).hour < 12 and windows[-1][1].date() == day
        cutoff = midnight + timedelta(days=1, minutes=300 if early_day else 570)
    taps = sorted(set(today) | {v for v in tomorrow if cutoff and v <= cutoff})
    if sessions:
        status = 'Prior record' if cell.get('prior_attendance') else 'Saved'
        if len(sessions) > 1:
            status += ' (multiple)'
    else:
        status = 'Unpaired' if taps else 'No punches'
        # A single observed tap near exactly one boundary is provisional, never paid time.
        if (len(taps) == 1 and opening and roster == 'Published' and cell['issues']
                and (taps[0].date() == day or closing.date() > day)):
            near_in = abs(taps[0] - opening) <= timedelta(hours=1)
            near_out = abs(taps[0] - closing) <= timedelta(hours=1)
            if near_in != near_out:
                start, end = (taps[0], None) if near_in else (None, taps[0])
                status = 'For review'
    return [clock(start), clock(end), end.date() if end else None, clock(opening), clock(closing),
            closing.date() if closing else None, zone, status, roster,
            ' · '.join(map(show, taps)),
            ' · '.join(show(a) + ' – ' + show(b) for a, b in sessions),
            ' · '.join(show(a) + ' – ' + show(b) for a, b in windows)]


def attendance_workbook(data, holidays, holiday_rows):
    start, end = data['start'], data['end']
    rows = data['rows']
    book_file = io.BytesIO()
    book = xlsxwriter.Workbook(book_file, {'in_memory': True, 'strings_to_formulas': False,
                                          'strings_to_urls': False, 'strings_to_numbers': False})
    # fix round 1 (N7): the one date format, as the date cells show it
    # ("Thu 1 Oct 2026"); the file is English like its headings
    period = '%s to %s' % tuple(_file_day(date.fromisoformat(str(d))) for d in (start, end))
    periods = any(r.get('period') for r in rows)
    keys = ['code', 'name', 'department'] + (['period'] if periods else [])
    ids = ['Employee code', 'Employee', 'Department'] + (['Employment period'] if periods else [])

    def identity(row):
        return [row.get(k, '') for k in keys]

    def style(bg, fg, **props):
        return book.add_format(dict({'font_name': 'Calibri', 'font_size': 11, 'valign': 'vcenter',
                                     'bg_color': bg, 'font_color': fg}, **props))

    title = style(NAVY, '#FFFFFF', bold=True, font_size=17, indent=1)
    subtitle = style('#EEF1FA', NAVY, bold=True, indent=1)
    note = style('#F4F6FC', '#435572', text_wrap=True, indent=1)
    heads = {color: style(color, '#FFFFFF', bold=True, align='center', text_wrap=True)
             for color in (NAVY, GREEN, PURPLE)}
    head = heads[NAVY]
    normal = [style(bg, NAVY, text_wrap=True) for bg in ('#FFFFFF', '#F3F5FA')]
    dates = [style(bg, NAVY, num_format='ddd d mmm yyyy', align='center') for bg in ('#FFFFFF', '#F3F5FA')]
    punch = style('#E2F4F0', GREEN, bold=True, num_format='hh:mm AM/PM', align='center')
    roster = style('#EEECFC', PURPLE, bold=True, num_format='hh:mm AM/PM', align='center')
    hours = style('#E4F5F2', GREEN, bold=True, num_format=DURATION, align='right', indent=1)
    warning = style('#FFF2DA', '#824115', bold=True, text_wrap=True)
    decimal = style('#F3F5FA', NAVY, num_format='0.00')
    widths = {'Employee': 28, 'Department': 25, 'Clock records': 45, 'Time zone': 32,
              'Review item': 58, 'Review': 60, 'Meaning': 100, 'Field': 30, 'Saved attendance': 32,
              'Configured shifts': 32, 'Roster status': 21, 'Punch status': 19, 'Holiday': 25,
              'Status': 30, 'Measure': 35, 'Reading the report': 80, 'Result': 20}

    def banner(ws, name, last_col, explanation):
        ws.hide_gridlines(2)
        width = min(9, max(1, last_col))
        ws.merge_range(0, 0, 0, width, name, title)
        ws.merge_range(1, 0, 1, width, 'Period: ' + period, subtitle)
        ws.merge_range(2, 0, 2, width, explanation, note)
        ws.set_row(0, 32)
        ws.set_row(1, 21)
        ws.set_row(2, 32)
        ws.set_landscape()
        ws.fit_to_pages(1, 0)
        ws.set_footer('&CPayobook | ' + period + ' | Page &P of &N')

    def sheet(name, headers, records, explanation, durations=()):
        ws = book.add_worksheet(name)
        ws.set_tab_color(PURPLE if name == 'Exceptions' else GREEN if durations else NAVY)
        banner(ws, name, len(headers)-1, explanation)
        ws.freeze_panes(5, 2 if len(headers) > 3 else 0)
        ws.repeat_rows(0, 4)
        ws.set_row(4, 34)
        for col, key in enumerate(headers):
            ws.set_column(col, col, widths.get(key, 16))
            color = GREEN if key in CLOCKS[:3] else PURPLE if key in CLOCKS[3:6] else NAVY
            ws.write(4, col, key, heads[color])
        last = 4
        for last, record in enumerate(records, 5):
            height = 24
            for col, (key, value) in enumerate(zip(headers, record, strict=True)):
                fmt = normal[last % 2]
                if key in durations or (key == 'Result' and record[0] in LABELS):
                    fmt = hours
                    if value is not None:
                        value = value / 24
                elif key in ('Work date', 'Out date', 'End date'):
                    fmt = dates[last % 2]
                elif key in CLOCKS[:2]:
                    fmt = punch
                elif key in CLOCKS[3:5]:
                    fmt = roster
                elif key in ('Review item', 'Review', 'Days needing review') and value:
                    fmt = warning
                elif key in ('Rate multiplier', 'Equivalent days (estimate)'):
                    fmt = decimal
                if isinstance(value, str):
                    lines = math.ceil(len(value) / (widths.get(key, 16) * 0.85))
                    height = max(height, 16 * lines + 6)
                ws.write(last, col, value, fmt)
            ws.set_row(last, min(400, height))
        if last == 4:
            ws.write(5, 0, 'No entries', note)
        elif name != 'Overview':
            ws.autofilter(4, 0, last, len(headers)-1)
        return ws

    groups = defaultdict(list)
    messages = Counter()
    for row in rows:
        groups[row['department'] or 'Unassigned'].append(row)
        for cell in row['days'].values():
            messages.update(cell['issues'])
    overview = [
        ['Employees', data['count'], 'All employees matching the selected filters.'],
        ['Days needing review', data['review'], 'Each employee and date counts once, even with several warnings.'],
        ['Exception messages', sum(messages.values()), 'Exceptions lists one row per warning. Filter by employee and work date.'],
    ]
    help_text = ['Working time after breaks and applicable deductions.',
                 'Includes pending and approved overtime.',
                 'Pending overtime above the limit is part of overtime worked.',
                 'Approved hours classified as a bonus.',
                 'Approved overtime within the limit.',
                 'Night hours overlap worked hours. Count them separately.']
    overview.extend([label, data['totals'][k], help_text[i]] for i, (k, label) in enumerate(zip(MEASURES, LABELS)))
    overview.extend(['Exception', count, message] for message, count in messages.most_common())
    sheet('Overview', ['Measure', 'Result', 'Reading the report'], overview,
          'Hours and minutes are shown as 8:30 for eight and a half hours. Clock times use local time, such as 07:32 AM.')

    def day_rows(exceptions):
        for row in rows:
            for day, cell in sorted(row['days'].items()):
                clock = cell['clock']
                prefix = identity(row)[:2] + [date.fromisoformat(day)] + clock[:7]
                suffix = clock[7:] + identity(row)[2:]
                if exceptions:
                    for message in cell['issues']:
                        yield prefix + [message] + suffix
                else:
                    yield prefix + [' · '.join(cell['issues'])] + suffix + [cell[k] for k in MEASURES]

    common = ids[:2] + ['Work date'] + CLOCKS
    more = DETAIL + ids[2:]
    sheet('Exceptions', common + ['Review item'] + more, day_rows(True),
          'One row per warning. Compare green punches with purple roster times. See Clock records for unpaired readings. Blank times are unknown.')
    sheet('Daily detail', common + ['Review'] + more + list(LABELS), day_rows(False),
          'One row per employee and date. Out date and End date show overnight work. (+1) means the next day.', LABELS)
    sheet('Employee summary', ids + list(LABELS) + ['Days needing review'],
          (identity(r) + [r['totals'][k] for k in MEASURES] + [r['review']] for r in rows),
          'Hours and minutes by employee. Employment periods appear separately when probation dates are recorded.', LABELS)
    sheet('Departments', ['Department', 'Employees', 'Days needing review', 'People to review'] + list(LABELS),
          ([dept, len({r['id'] for r in members}), sum(r['review'] for r in members),
            len({r['id'] for r in members if r['review']})] +
           [round(sum(r['totals'][k] for r in members), 2) for k in MEASURES]
           for dept, members in sorted(groups.items())),
          'Headcounts count each employee once within their department.', LABELS)

    days = [date.fromisoformat(d['date']) for d in data['calendar']]
    holiday_dates = {d for mapping in holidays.values() for d in mapping}
    formats = {}
    for shade, color in [('plain', '#FFFFFF'), ('sunday', '#EEF0F5'), ('holiday', '#FFF0C2')]:
        formats[shade] = book.add_format({'num_format': DURATION, 'bg_color': color, 'border': 1, 'border_color': '#E1E5EF'})
        formats[shade + '_head'] = book.add_format({'bold': True, 'align': 'center', 'bg_color': color if shade != 'plain' else '#EDEAF8',
            'font_color': '#241F52', 'border': 1, 'border_color': '#E1E5EF'})
    total_fmt = book.add_format({'bold': True, 'num_format': DURATION, 'bg_color': '#EDEAF8'})
    for name, split in [('Daily Regular', False), ('Daily Overtime', True)]:
        ws = book.add_worksheet(name)
        width = 2 if split else 1
        left = len(ids)
        end_col = left + len(days) * width
        banner(ws, name, end_col + width - 1,
               ('Regular is within the limit. Bonus is above it. Pending amounts are estimates.' if split else
                'Normal working time with breaks and lateness applied.'))
        ws.merge_range(3, 0, 3, min(9, end_col + width - 1),
            'Grey marks Sunday. Amber marks a holiday. Blank means no entry or a pending calculation.', note)
        ws.set_row(3, 30)
        ws.set_column(0, 0, 17)
        ws.set_column(1, 1, 28)
        ws.set_column(2, 2, 25)
        ws.set_column(left, end_col + width - 1, 13)
        ws.set_tab_color(GREEN)
        ws.set_row(6, 30)
        ws.freeze_panes(7, left)
        if periods:
            ws.set_column(3, 3, 23)
        ws.repeat_rows(0, 6)
        ws.repeat_columns(0, left-1)
        for col, value in enumerate(ids):
            ws.write(6, col, value, head)
        for index, day in enumerate(days):
            col = left + index * width
            shade = 'holiday' if day in holiday_dates else 'sunday' if day.weekday() == 6 else 'plain'
            fmt = formats[shade + '_head']
            for line, label in [(4, day.strftime('%d %b')), (5, day.strftime('%a'))]:
                if split:
                    ws.merge_range(line, col, line, col + 1, label, fmt)
                else:
                    ws.write(line, col, label, fmt)
            for k, label in enumerate(['Regular', 'Bonus'] if split else ['Normal']):
                ws.write(6, col + k, label, fmt)
        if split:
            ws.merge_range(4, end_col, 5, end_col + 1, 'Period total', head)
        else:
            ws.merge_range(4, end_col, 5, end_col, 'Period total', head)
        for k, label in enumerate(['Regular', 'Bonus'] if split else ['Normal']):
            ws.write(6, end_col + k, label, head)
        column_totals = [0.0] * (len(days) * width + width)
        for rownum, row in enumerate(data['rows'], 7):
            for col, value in enumerate(identity(row)):
                ws.write(rownum, col, value)
            totals = [0.0] * width
            for index, day in enumerate(days):
                cell = row['days'].get(day.isoformat())
                shade = 'holiday' if day in holidays.get(row['id'], {}) else 'sunday' if day.weekday() == 6 else 'plain'
                values = None
                if cell and not cell.get('pending_update'):
                    if split:
                        requests = [q for q in cell['requests'] if q['type'] != 'night']
                        values = [round(sum(q['approved'] if q['state'] == 'approved' else max(0, q['hours'] - q['excess']) for q in requests), 2),
                                  round(sum(q['bonus'] if q['state'] == 'approved' else q['excess'] for q in requests), 2)]
                    else:
                        values = [cell['normal']]
                for k in range(width):
                    col = left + index * width + k
                    if values is None:
                        ws.write_blank(rownum, col, None, formats[shade])
                    else:
                        ws.write_number(rownum, col, values[k] / 24, formats[shade])
                        totals[k] += values[k]
                        column_totals[index * width + k] += values[k]
            for k, value in enumerate(totals):
                ws.write_number(rownum, end_col + k, round(value, 2) / 24, total_fmt)
                column_totals[len(days) * width + k] += value
        footer_row = 7 + len(data['rows'])
        ws.merge_range(footer_row, 0, footer_row, left-1, 'All matching employees', head)
        for col, value in enumerate(column_totals, left):
            ws.write_number(footer_row, col, round(value, 2) / 24, total_fmt)
        ws.autofilter(6, 0, max(6, footer_row - 1), end_col + width - 1)

    def holiday_items():
        for code, name, dept, day, label, base, ot, rate, normal, equivalent, status, clock, period_name in holiday_rows:
            yield ([code, name, date.fromisoformat(day)] + clock[:7] + [status] + clock[7:] +
                   [dept] + ([period_name] if periods else []) + [label, base, ot, rate, normal, equivalent])

    sheet('Holiday detail', common + ['Status'] + more + [
        'Holiday', 'Base days', 'Recorded holiday OT hours', 'Rate multiplier', 'Normal hours per day',
        'Equivalent days (estimate)'], holiday_items(),
        'Blank punches are expected on paid days off. Check the rate and hours when equivalent days are blank.',
        ('Recorded holiday OT hours', 'Normal hours per day'))
    sheet('Definitions', ['Field', 'Meaning'], [
        ['Period', period],
        ['Coverage', f"All {data['count']} matching employees. The screen page size does not limit this download."],
        ['Local times', 'Times are in the zone each person\'s pay uses: the zone of their attendance rules, or else their own zone. For example Ho Chi Minh City time (GMT+7). The Time zone column names it. Minutes are shown without seconds. (+1) means the following day.'],
        ['Punch-in and punch-out', 'Saved attendance takes priority. Prior record means a recalculation is needed for recorded hours. Check the message on that date.'],
        ['For review', 'A single reading within one hour of just one published shift boundary is shown on that side. Confirm its direction. This does not create attendance.'],
        ['Clock records', 'Individual readings can include the following morning to help identify night shifts. A reading marked (+1) can belong to a neighbouring shift. Check both dates.'],
        ['Roster', 'Roster start and end are configured shift times. Draft shifts have not been published. Multiple shifts or attendance pairs are listed separately in the last detail columns.'],
        ['Durations', 'Totals show hours and minutes, including durations over 24 hours. Each total uses the source hours, so adding rounded minutes can give a different result.'],
        ['Overtime worked', 'Includes draft, submitted and approved overtime. Night hours are shown separately.'],
        ['Over the limit (estimate)', 'Pending requests use remaining limits in date order. Approved usage has priority. The estimate can change on approval.'],
        ['Daily Overtime', 'Regular is within the limit. Bonus is above it. Pending splits are estimated, approved splits use the stored amounts.'],
        ['Holiday detail', 'Equivalent days equal base days plus holiday overtime hours multiplied by the rate and divided by normal hours per day.'],
        ['Employment period', 'Hours are separated by recorded probation dates. This does not confirm a contract.'],
        ['Holiday shading', 'Amber marks a configured holiday and takes priority over Sunday grey. A header applies to at least one employee.'],
        ['Exceptions', 'Each warning has its own row. Missing attendance does not prove absence. Check leave, closures and clock downloads.'],
        ['Payroll', 'The report excludes unrecorded cash hours and does not approve or post pay.'],
    ], 'How to read the period, shifts and hours in this workbook.')
    book.close()
    return {'filename': f'Attendance-{start}-to-{end}.xlsx',
            'content': base64.b64encode(book_file.getvalue()).decode()}
