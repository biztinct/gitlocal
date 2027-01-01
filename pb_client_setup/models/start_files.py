"""Local Start pack workbooks. Only known, explicitly matched columns reach the importer."""
import re
import unicodedata
from contextlib import ExitStack, closing
from datetime import date, datetime, time
from io import BytesIO
from zipfile import ZipFile

from babel.dates import format_date
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter, quote_sheetname
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

from odoo.exceptions import UserError
from odoo.tools.translate import code_translations

from ..credentials import check_credentials

# First item = stable key. Next three are also the template headings in the three languages.
PEOPLE = (
    ('staff', 'Staff number', 'Mã nhân viên', 'Nomor karyawan', 'Staff no', 'Employee number', 'Employee ID', 'Employee code', 'Staff ID', 'Mã NV', 'ID karyawan'),
    ('name', 'Full name', 'Họ và tên', 'Nama lengkap', 'Name', 'Employee name', 'Họ tên', 'Tên nhân viên', 'Nama', 'Nama karyawan'),
    ('email', 'Work email', 'Email công việc', 'Email kantor', 'Email', 'Work e-mail', 'Email công ty', 'Email kerja'),
    ('department', 'Department', 'Phòng ban', 'Departemen', 'Department name', 'Dept', 'Bộ phận', 'Divisi'),
    ('parent', 'Part of', 'Phòng ban cấp trên', 'Bagian dari', 'Parent department', 'Bộ phận cấp trên', 'Departemen induk'),
    ('job', 'Job title', 'Chức danh', 'Jabatan', 'Job', 'Position', 'Vị trí', 'Posisi'),
    ('level', 'Job level', 'Cấp bậc', 'Jenjang jabatan', 'Level', 'Cấp công việc', 'Level jabatan'),
    ('manager', "Manager's staff number", 'Mã nhân viên của quản lý', 'Nomor karyawan atasan', 'Manager ID', 'Manager staff number', 'Manager number', 'Mã quản lý', 'ID atasan'),
    ('workplace', 'Workplace', 'Nơi làm việc', 'Tempat kerja', 'Work location', 'Địa điểm làm việc', 'Lokasi kerja'),
    ('code', 'Cost centre code', 'Mã trung tâm chi phí', 'Kode pusat biaya', 'Cost center code', 'Mã chi phí', 'Kode biaya'),
    ('centre', 'Cost centre name', 'Tên trung tâm chi phí', 'Nama pusat biaya', 'Cost center name', 'Trung tâm chi phí', 'Pusat biaya'),
    ('country', 'Country of work', 'Quốc gia làm việc', 'Negara tempat kerja', 'Work country', 'Country', 'Quốc gia', 'Negara'),
    ('contract', 'Contract type', 'Loại hợp đồng', 'Jenis kontrak', 'Employment contract type', 'Loại HĐ', 'Tipe kontrak'),
    ('start', 'Start date', 'Ngày bắt đầu', 'Tanggal mulai', 'Joining date', 'Date of joining', 'Ngày vào làm', 'Tanggal masuk'),
    ('clock', 'Clock number', 'Mã chấm công', 'Nomor mesin absensi', 'Clock ID', 'Số chấm công', 'Nomor absen'),
    ('group', 'Late rule group', 'Nhóm quy định đi muộn', 'Kelompok aturan keterlambatan', 'Late group', 'Nhóm đi trễ', 'Kelompok terlambat'),
)
DAYS = (
    ('name', 'Name', 'Tên', 'Nama', 'Holiday', 'Ngày nghỉ', 'Hari libur'),
    ('date', 'First day', 'Ngày đầu', 'Hari pertama', 'Start date', 'Ngày bắt đầu', 'Tanggal mulai'),
    ('date_to', 'Last day', 'Ngày cuối', 'Hari terakhir', 'End date', 'Ngày kết thúc', 'Tanggal akhir'),
    ('kind', 'Kind of day off', 'Loại ngày nghỉ', 'Jenis hari libur', 'Kind', 'Loại', 'Jenis'),
)
SHIFTS = (
    ('name', 'Shift name', 'Tên ca', 'Nama sif', 'Shift', 'Ca làm', 'Sif'),
    ('start', 'Starts', 'Giờ bắt đầu', 'Jam mulai', 'Start', 'Bắt đầu', 'Mulai'),
    ('end', 'Ends', 'Giờ kết thúc', 'Jam selesai', 'End', 'Kết thúc', 'Selesai'),
    ('break', 'Unpaid break in minutes', 'Số phút nghỉ không lương', 'Menit istirahat tanpa upah', 'Break minutes', 'Phút nghỉ', 'Menit istirahat'),
)
GROUPS = (('worker', 'Worker', 'Nhân viên', 'Pekerja'), ('manager', 'Manager', 'Quản lý', 'Manajer'))
KINDS = (('public', 'Public holiday', 'Ngày lễ', 'Hari libur nasional'),
         ('company', 'Company closure', 'Ngày công ty đóng cửa', 'Hari libur perusahaan'),
         ('collective', 'Shared leave day', 'Ngày nghỉ chung', 'Cuti bersama'))
MAX_SIZE = 10 * 1024 * 1024
REQUIRED = ('staff', 'name', 'department')


def normal(value):
    return ' '.join((value or '').split()).casefold()


def _heading(value):
    text = unicodedata.normalize('NFKD', normal(value)).replace('đ', 'd')
    return ''.join(c for c in text if c.isalnum())


def _match(text, options):
    token = _heading(text)
    return next((key for key, *aliases in options if any(_heading(a) == token for a in aliases)), '')


def labels(env, columns):
    language = {'vi_VN': 2, 'id_ID': 3}.get(env.lang, 1)
    return {c[0]: c[language] for c in columns}


def _cell(sheet, row, column, value):
    cell = sheet.cell(row, column, value)
    if isinstance(value, str):
        cell.data_type = 's'  # Never turn a stored name into an Excel formula.
    if row == 1:
        cell.font = Font(name='Calibri', bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='493C93')
    elif row == 3:
        cell.font = Font(name='Calibri', italic=True, color='495366')
        cell.fill = PatternFill('solid', fgColor='E8EAF0')
    return cell


def _example(fields, _, language):
    if fields is DAYS:
        return [_('Example'), '2027-03-15', '', KINDS[0][language]]
    if fields is SHIFTS:
        return [_('Morning'), '08:00', '16:30', 30]
    return ['001', 'Alex Green', 'alex@example.invalid', _('Packing'), _('Operations'), _('Packer'),
            _('Junior'), '', _('Main office'), 'C10', _('Packing'), 'VN', '', '2027-03-15', '001', GROUPS[0][language]]


def _untouched(fields, keys, values):
    if any(value and (i >= len(keys) or not keys[i]) for i, value in enumerate(values)):
        return False
    for language, lang in enumerate(('en_US', 'vi_VN', 'id_ID'), 1):
        translations = code_translations.get_python_translations('pb_client_setup', lang) if language > 1 else {}
        example = _example(fields, lambda source: translations.get(source, source), language)
        expected = {field[0]: _text(value) for field, value in zip(fields, example)}
        if all((values[i] if i < len(values) else '') == expected[key] for i, key in enumerate(keys) if key):
            return True
    return False


def template(env, kind, choices, holidays):
    book = Workbook()
    guide = book.active
    guide.title = env._('How to fill in')
    guide.column_dimensions['A'].width = 92
    lines = [env._('Use one row for each person.') if kind == 'people' else env._('Check the days off and add your shifts.'),
             env._('Fill in every column marked with a star.'),
             env._('Leave the first three rows in place. We skip the grey example.'),
             env._('Write dates like 2027-03-15 and times like 08:30.'),
             env._('Save the file as an Excel workbook and upload it to Start pack.')]
    for i, line in enumerate(lines, 1):
        guide.cell(i, 1, line)
    groups, kinds = labels(env, GROUPS), labels(env, KINDS)
    choices = dict(choices, group=list(groups.values()), kind=list(kinds.values()))
    sheets = [(env._('People'), PEOPLE, REQUIRED)]
    if kind == 'calendar':
        sheets = [(env._('Days off'), DAYS, ('name', 'date')), (env._('Shifts'), SHIFTS, ('name',))]
    lookup = 1
    for title, fields, required in sheets:
        example = _example(fields, env._, {'vi_VN': 2, 'id_ID': 3}.get(env.lang, 1))
        sheet = book.create_sheet(title)
        sheet.row_dimensions[2].hidden = True
        sheet.freeze_panes = 'A4'
        for col, (key, heading) in enumerate(labels(env, fields).items(), 1):
            letter = get_column_letter(col)
            sheet.column_dimensions[letter].width = max(22, len(heading) + 6)
            if key in ('staff', 'manager', 'clock', 'code'):
                sheet.column_dimensions[letter].number_format = '@'
            _cell(sheet, 1, col, heading + (' *' if key in required else ''))
            _cell(sheet, 2, col, key)
            _cell(sheet, 3, col, example[col - 1])
            values = choices.get(key)
            if values:
                lookup += 1
                column = get_column_letter(lookup)
                guide.column_dimensions[column].hidden = True
                for i, value in enumerate(values, 1):
                    _cell(guide, i, lookup, value)
                name = 'Choices_' + key
                ref = f'{quote_sheetname(guide.title)}!${column}$1:${column}${len(values)}'
                names = book.defined_names
                (names.add if hasattr(names, 'add') else names.append)(DefinedName(name, attr_text=ref))
                check = DataValidation(type='list', formula1=name, allow_blank=True,
                                       showErrorMessage=key in ('kind', 'group'))
                sheet.add_data_validation(check)
                check.add(f'{letter}4:{letter}5003')
        if fields is DAYS:
            for i, (day, name) in enumerate(holidays, 4):
                _cell(sheet, i, 1, name)
                _cell(sheet, i, 2, day)
                _cell(sheet, i, 4, kinds['public'])
    data = BytesIO()
    book.save(data)
    return data.getvalue()


def _text(value):
    if value is None:
        return ''
    if isinstance(value, datetime):
        value = value.date() if value.time() == time.min else value
    if isinstance(value, time) and not value.second and not value.microsecond:
        return value.strftime('%H:%M')
    return str(value).strip()


def _tables(env, raw):
    """Read all cells locally, even unmapped ones, before accepting the attachment."""
    if not raw or len(raw) > MAX_SIZE:
        raise UserError(env._('Choose a file with some content, up to 10 MB.'))
    try:
        with ZipFile(BytesIO(raw)) as archive:
            if len(archive.infolist()) > 2000 or sum(z.file_size for z in archive.infolist()) > 40 * 1024 ** 2:
                raise ValueError()
        tables = []
        with ExitStack() as stack:
            # Excel stores a formula and its last calculated value separately. Never evaluate it.
            def open_book(data_only):
                return stack.enter_context(closing(load_workbook(
                    BytesIO(raw), read_only=True, data_only=data_only, keep_links=False)))
            book, cache = open_book(False), open_book(True)
            if len(book.worksheets) > 8:
                raise ValueError()
            cells = 0
            for sheet, cached in zip(book.worksheets, cache.worksheets):
                sheet.reset_dimensions()
                cached.reset_dimensions()
                rows, issues = [], []
                for number, (values, results) in enumerate(zip(sheet.iter_rows(), cached.iter_rows()), 1):
                    cells += len(values)
                    if number > 10000 or len(values) > 128 or cells > 800000:
                        raise UserError(env._('Use up to 5,000 people and 128 columns in one file.'))
                    row = [_text(cell.value) for cell in results]
                    check_credentials(env, row, [_text(c.value) for c in values if c.data_type == 'f'])
                    has_data = any(row)
                    for i, cell in enumerate(values):
                        message = None
                        if cell.data_type == 'f' and (results[i].value is None or results[i].data_type == 'e'):
                            message = env._('Save the calculated result or enter the value here.')
                        elif len(row[i]) > 500:
                            message = env._('Use at most 500 characters in this cell.')
                        if message:
                            row[i] = ''
                            issues.append((i, problem(number, sheet.title + ' · ' + get_column_letter(i + 1), message)))
                    if has_data or (issues and issues[-1][1]['row'] == number):
                        rows.append((number, row))
                tables.append((rows, issues))
        return tables
    except UserError:
        raise
    except Exception as exc:
        raise UserError(env._('Choose a readable Excel file saved as .xlsx.')) from exc


def _table(env, tables, fields, mapping=None):
    names = labels(env, fields)
    # Single words like 'staff' and 'manager' are ordinary client data.
    candidates = []
    for table, issues in tables:
        for pos, (number, cells) in enumerate(table):
            if number > 15:
                break
            filled = [v for v in cells if v]
            hits = [v for v in filled if v in names]
            if (len(filled) >= 3 and len(hits) * 5 >= len(filled) * 3
                    and (fields is PEOPLE or set(hits) - {'name'})):
                candidates.append((len(hits), table, issues, pos))
    if candidates:
        _, table, issues, pos = max(candidates, key=lambda item: item[0])
        tables = [(table, issues)]
    for table, issues in tables:
        for position, (number, cells) in enumerate(table):
            if number > 15:
                break
            if candidates:
                if position != pos:
                    continue
                # Judge the heading row over template columns only. Extra headings
                # have no machine key and must not dilute the match.
                above = [title for title, key in zip(table[pos - 1][1], cells)
                         if key in names and title] if pos else []
                known = sum(1 for v in above if v in names or _match(v, fields))
                separate = known >= 3 and known * 5 >= len(above) * 3
                heading_row, titles = table[pos - 1] if separate else (number, cells)
                matched = [key if key in names else ('' if separate else _match(key, fields)) for key in cells]
                matched.extend([''] * (len(titles) - len(matched)))
            else:
                heading_row, titles = number, cells
                matched = [_match(v, fields) for v in cells]
                if len(set(matched) - {''}) < 2:
                    continue
            headings = {}
            for i, key in enumerate(matched):
                title = titles[i] if i < len(titles) else ''
                title = title or env._('Column %(letter)s', letter=get_column_letter(i + 1))
                if title in headings:
                    title += ' (' + get_column_letter(i + 1) + ')'
                headings[title] = key
            if mapping is not None:
                if set(mapping) != set(headings) or any(k and k not in names for k in mapping.values()):
                    raise UserError(env._('Check the column matches and try again.'))
                headings = {title: mapping[title] for title in headings}
            keys = list(headings.values())
            used = [k for k in keys if k]
            problems, invalid = [], set()
            for i, issue in issues:
                if issue['row'] > number and i < len(keys) and keys[i]:
                    problems.append(issue)
                    invalid.add((issue['row'], keys[i]))
            required = REQUIRED if fields is PEOPLE else ('name', 'date') if fields is DAYS else ('name',)
            for key in required:
                if key not in used:
                    problems.append(problem(heading_row, names[key],
                        env._('Your file has no %(column)s column.', column=names[key])))
            if len(used) != len(set(used)):
                problems.append(problem(number, '', env._('Match each detail to only one column.')))
            rows = []
            # Blank physical rows were dropped, but keep the workbook numbers for errors.
            for offset, (index, values) in enumerate(table[position + 1:]):
                if (offset == 0 and (candidates or any(v.endswith(' *') for v in titles))
                        and _untouched(fields, matched, values)):
                    continue
                row = {key: values[i] for i, key in enumerate(headings.values()) if key and i < len(values) and values[i]}
                # A bad formula or a long cell already has a precise error.
                # Do not also describe that same cell as missing.
                if fields is PEOPLE:
                    for key in REQUIRED:
                        if key in used and not row.get(key) and (index, key) not in invalid:
                            problems.append(problem(index, names[key], env._('Fill in this detail.')))
                elif invalid:
                    row['_invalid'] = {key for key in used if (index, key) in invalid}
                row['row'] = index
                rows.append(row)
            if len(rows) > 5000:
                raise UserError(env._('Use up to 5,000 people and 128 columns in one file.'))
            return headings, rows, problems
    if fields is not PEOPLE:
        return {}, [], []
    raise UserError(env._('We could not find the headings. Use the template or put the headings in the first 15 rows.'))


def problem(row, column, message):
    return dict(row=row, column=column, message=message)


def _date(value):
    try:
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
            return date.fromisoformat(value).isoformat()
        match = re.fullmatch(r'(\d{1,2})([/-])(\d{1,2})\2(\d{4})', value)
        if match:
            a, b, year = map(int, match.group(1, 3, 4))
            if a == b or max(a, b) > 12:
                return date(year, min(a, b), max(a, b)).isoformat()
    except ValueError:
        pass
    return ''


def _date_problem(env, value):
    match = re.fullmatch(r'(\d{1,2})([/-])(\d{1,2})\2(\d{4})', value)
    if match:
        a, b, year = map(int, match.group(1, 3, 4))
        if 0 < a <= 12 and 0 < b <= 12 and a != b and year:
            first, second = date(year, b, a), date(year, a, b)
            locale = env.lang or 'en_US'
            return env._('We could not tell if %(value)s is %(first)s or %(second)s. Write it as %(iso1)s or %(iso2)s.',
                         value=value, first=format_date(first, 'd MMMM', locale=locale),
                         second=format_date(second, 'd MMMM', locale=locale),
                         iso1=first.isoformat(), iso2=second.isoformat())
    return env._('Check the date “%(value)s”. Write it like 2026-04-03.', value=value)


def people(env, raw, mapping=None):
    columns, rows, problems = _table(env, _tables(env, raw), PEOPLE, mapping)
    if not rows and not problems:
        problems.append(problem(1, '', env._('Add at least one person.')))
    names = labels(env, PEOPLE)
    for row in rows:
        if row.get('start'):
            value = row['start']
            row['start'] = _date(value)
            if not row['start']:
                problems.append(problem(row['row'], names['start'], _date_problem(env, value)))
        if row.get('group'):
            row['group'] = _match(row['group'], GROUPS)
            if not row['group']:
                problems.append(problem(row['row'], names['group'], env._('Choose Worker or Manager.')))
    return columns, rows, problems


def calendar(env, raw):
    tables = _tables(env, raw)
    columns, days, problems = _table(env, tables, DAYS)
    shifts_columns, shifts, other = _table(env, tables, SHIFTS)
    if not columns and not shifts_columns:
        raise UserError(env._('We could not find the headings. Use the template or put the headings in the first 15 rows.'))
    problems.extend(other)
    seen = set()
    for row in days:
        number = row['row']
        invalid = row.pop('_invalid', ())
        if 'name' in columns.values() and 'name' not in invalid and not row.get('name'):
            problems.append(problem(number, env._('Days off'), env._('Add a name.')))
        start = _date(row.get('date', ''))
        end = _date(row.get('date_to', '')) if row.get('date_to') else start
        if 'date' in columns.values() and 'date' not in invalid and (not start or not end):
            value = row.get('date' if not start else 'date_to')
            problems.append(problem(number, env._('Days off'),
                                    _date_problem(env, value) if value else env._('Fill in this detail.')))
        elif start and end and end < start:
            problems.append(problem(number, env._('Days off'), env._('Check both dates. The last day cannot be earlier.')))
        kind = _match(row.get('kind', 'Public holiday'), KINDS)
        if not kind:
            problems.append(problem(number, env._('Days off'), env._('Choose a kind of day off from the list.')))
        row.update(date=start, date_to=end, kind=kind)
    for row in shifts:
        number = row['row']
        name = normal(row.get('name'))
        invalid = row.pop('_invalid', ())
        if 'name' in shifts_columns.values() and 'name' not in invalid and (not name or name in seen):
            problems.append(problem(number, env._('Shifts'), env._('Give each shift a different name.')))
        seen.add(name)
        try:
            minutes = []
            for key in ('start', 'end'):
                text = row.get(key, '')
                if not text:
                    continue  # A named shift may still need its times in the answers.
                if not re.fullmatch(r'\d{1,2}:\d{2}', text):
                    raise ValueError()
                value = datetime.strptime(text, '%H:%M')
                row[key] = value.strftime('%H:%M')
                minutes.append(value.hour * 60 + value.minute)
            duration = (minutes[1] - minutes[0]) % 1440 if len(minutes) == 2 else 1440
            if not 0 <= int(row.get('break', '0')) < duration:
                raise ValueError()
            if 'break' in row:
                row['break'] = int(row['break'])
        except ValueError:
            problems.append(problem(number, env._('Shifts'), env._('Use times like 08:30 and a break shorter than the shift.')))
    return dict(days=columns, shifts=shifts_columns), dict(days=days, shifts=shifts), problems
