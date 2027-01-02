"""Build the local help-video baseline in one shell transaction.

Source references abbreviate addon/models/file.py as addon/file.py.
The common id field is in odoo/orm/fields_misc.py:89-114.
"""

import base64
import io
import json
import os
import secrets
from pathlib import Path
from datetime import datetime, time, timedelta
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlsplit

import pytz
from PIL import Image, ImageDraw, ImageFont
from odoo import models
from odoo.fields import Command
from odoo.exceptions import AccessDenied
from odoo.tools import html2plaintext


# An office snapshot has a different leave approver and a complete week.
# Always build it separately, from the day's phone baseline.
OFFICE = os.environ.get('HV_OFFICE') == '1'
SCREEN = os.environ.get('HV_SCREEN', 'en')
LANGUAGE = {'en': 'en_US', 'vi': 'vi_VN', 'id': 'id_ID'}[SCREEN]
ROOT = next(p for p in (Path.cwd(), *Path.cwd().parents)
            if (p / 'tools/help-video/seed/samples.json').is_file())
SAMPLES = json.loads((ROOT / 'tools/help-video/seed/samples.json').read_text(encoding='utf-8'))
SAMPLE = SAMPLES[SCREEN]
TZ = 'Asia/Ho_Chi_Minh'
ZONE = pytz.timezone(TZ)
COMPANY = 'DEMO Sunrise Trading'
DAY = timedelta(days=1)
WEEK = 7 * DAY
PEOPLE = {
    'minh': ('Minh Tran', 'Sales manager'),
    'lan': ('Lan Nguyen', 'Sales representative'),
    'mai': ('Mai Le', 'Sales representative'),
    'hoa': ('Hoa Pham', 'HR officer'),
}
EARNINGS = (
    ('BASIC', 'Basic salary', 'BASIC', 18_000_000),
    ('LUNCH', 'Lunch allowance', 'ALW', 730_000),
    ('PHONE', 'Phone allowance', 'ALW', 300_000),
)
GROSS = sum(line[3] for line in EARNINGS)
LINES = (
    *EARNINGS,
    ('GROSS', 'Gross', 'GROSS', GROSS),
    ('SIEMP', 'Social insurance', 'DED', -1_440_000),
    ('HIEMP', 'Health insurance', 'DED', -270_000),
    ('UIEMP', 'Unemployment insurance', 'DED', -180_000),
    ('PIT', 'Personal income tax', 'DED', -421_500),
    ('NET', 'Net', 'NET', 16_718_500),
)
CATEGORIES = {'BASIC': 'Basic salary', 'ALW': 'Allowances', 'GROSS': 'Gross',
              'DED': 'Deductions', 'NET': 'Net'}
# hr.payslip.line inherits the translated name of hr.salary.rule. The tax
# sheet uses this very same name as its column heading.
PAY_NAMES = {
    'BASIC': ('Lương cơ bản', 'Gaji pokok'),
    'LUNCH': ('Phụ cấp ăn trưa', 'Tunjangan makan siang'),
    'PHONE': ('Phụ cấp điện thoại', 'Tunjangan telepon'),
    'GROSS': ('Tổng thu nhập', 'Gaji bruto'),
    'SIEMP': ('Bảo hiểm xã hội', 'Jaminan sosial'),
    'HIEMP': ('Bảo hiểm y tế', 'Jaminan kesehatan'),
    'UIEMP': ('Bảo hiểm thất nghiệp', 'Jaminan kehilangan pekerjaan'),
    'PIT': ('Thuế thu nhập cá nhân', 'Pajak penghasilan pribadi'),
    'NET': ('Thực nhận', 'Gaji bersih'),
    'ALW': ('Phụ cấp', 'Tunjangan'),
    'DED': ('Các khoản khấu trừ', 'Potongan'),
}
WAITING_NOTE = 'HV waiting sick leave'
HOLIDAY = SAMPLE['holiday']
BASE_DEMO_COMPANIES = ('DEMO Farms', 'DEMO P6 One Calendar')
HANDBOOK_RULE = SAMPLE['rule']
HR_ANSWER = SAMPLE['answer']
LEAVE_NAMES = {
    'annual': {'en_US': 'Annual leave', 'vi_VN': 'Nghỉ phép năm', 'id_ID': 'Cuti tahunan'},
    'sick': {'en_US': 'Sick leave', 'vi_VN': 'Nghỉ ốm', 'id_ID': 'Cuti sakit'},
}
# Stock shared choices from hr_holidays/data/hr_leave_type_data.xml:4-92.
STOCK_TYPES = (
    'leave_type_compensatory_days', 'holiday_status_eto', 'leave_type_paid_time_off',
    'leave_type_sick_time_off', 'leave_type_unpaid', 'holiday_status_extra_hours',
)


def expect(label, expected, found):
    if found != expected:
        raise ValueError(f'{label}: expected {expected!r}, found {found!r}')


def find(model, **key):
    records = model.search([(field, '=', value) for field, value in key.items()], limit=2)
    if len(records) > 1:
        raise ValueError(f'{model._name}: expected one match for {key}, found duplicates')
    return records


def ensure(model, key, **values):
    return find(model, **key) or model.create({**key, **values})


def translate_name(record, vi, indonesian):
    if record._fields['name'].translate:
        changed = {lang: value for lang, value in [('vi_VN', vi), ('id_ID', indonesian)]
                   if record.with_context(lang=lang).name != value}
        if changed:
            record.update_field_translations('name', changed)


def portal_session(db, employee):
    return db(user=employee.user_id, su=False, context={
        'allowed_company_ids': [db.company.id], 'tz': TZ, 'lang': 'en_US',
        'mail_notify_force_send': False,
    })


def monday(day):
    return day - DAY * day.weekday()


def utc(day, hour):
    local = ZONE.localize(datetime.combine(day, time(hour)))
    return local.astimezone(pytz.UTC).replace(tzinfo=None)


def periods(today):
    end = today.replace(day=1) - DAY
    for _ in range(3):
        yield end.replace(day=1), end
        end = end.replace(day=1) - DAY


def roster(today):
    first = monday(today) - WEEK
    shifts = [first + week * WEEK + d * DAY for week in range(3) for d in range(5)]
    past = [d for d in shifts if d < today]
    # Home counts only this week, including today. Tue-Fri give Lan today
    # off the roster so an empty clock doesn't add a second gap. On Monday
    # keep today's shift for Home and last Friday for the previous-week fix.
    if 1 <= today.weekday() <= 4:
        shifts.remove(today)
    return shifts, past[:-1], past[-1]


# base/res_company.py:32,48,67,78,243-253,330-336 and resource/res_company.py:12,36-45.
# base/res_country.py:33, base/res_currency.py:21-41.
# base/data/res_country_data.xml:1564 and res_currency_data.xml:258.
# resource/resource_calendar.py:43,62-72,102-110 and resource_calendar_attendance.py:10-39.
def practice_company(db):
    companies = db['res.company']
    vn, vnd = db.ref('base.vn'), db.ref('base.VND')
    company = find(companies, name=COMPANY)
    if not company:
        # Avoid immediate localisation installation, which can commit mid-import.
        company = companies.with_context(import_file=True).create({
            'name': COMPANY, 'country_id': vn.id, 'currency_id': vnd.id,
        }).with_env(db)
    expect('company country and currency', (vn.id, vnd.id),
           (company.country_id.id, company.currency_id.id))
    if not company.pbme_alerts_on:
        company.pbme_alerts_on = True
    if getattr(company, 'attendance_device_tracking', False):
        company.attendance_device_tracking = False
    if not db['pb.ess.workforce'].portal_clock_enabled(company):
        db['ir.config_parameter'].set_param('pb_ess_workforce.portal_clock.%s' % company.id, '1')
    calendar = company.resource_calendar_id
    expect('calendar owner', company.id, calendar.company_id.id)
    hours = [(str(d), period, start, end) for d in range(5) for period, start, end in
             [('morning', 8, 12), ('lunch', 12, 13), ('afternoon', 13, 17)]]
    actual = [(a.dayofweek, a.day_period, a.hour_from, a.hour_to) for a in calendar.attendance_ids]
    if calendar.tz != TZ:
        calendar.tz = TZ
    if sorted(actual) != sorted(hours):
        calendar.attendance_ids = [Command.clear()] + [
            Command.create(dict(name=part.title(), dayofweek=d, day_period=part,
                                hour_from=start, hour_to=end))
            for d, part, start, end in hours]
    expect('daily hours', 8, calendar.hours_per_day)
    return company


# base/res_lang.py:50,73,76,161-169 and website/website.py:100,125-129.
def enable_languages(db):
    languages = db['res.lang']
    for code in ('vi_VN', 'id_ID'):
        lang = languages._activate_lang(code)
        expect(f'active language {code}', True, bool(lang and lang.active))
        languages |= lang
    for site in db['website'].with_context(active_test=False).search([]):
        default = site.default_lang_id
        missing = languages - site.language_ids
        if missing:
            site.write({'language_ids': [Command.link(lang.id) for lang in missing]})
        expect('website default language', default.id, site.default_lang_id.id)
        expect('missing website languages', [], (languages - site.language_ids).ids)


def recording_logo():
    """Draw at three times phone size using Pillow's embedded font."""
    image = Image.new('RGBA', (432, 108))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((6, 12, 90, 96), radius=22, fill='#2353C9')
    draw.line([(25, 53), (42, 70), (72, 37)], fill='white', width=10, joint='curve')
    draw.text((105, 53), 'Payobook', font=ImageFont.load_default(size=66),
              fill='#182948', anchor='lm', stroke_width=1)
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    return base64.b64encode(buffer.getvalue())


def brand_recording_site(db):
    # Match the recorder's HTTP host, including the normal first-site fallback
    # (website/website.py:1364-1469). A custom website logo wins over the
    # company fallback (pb_me_portal_website/website.py:39-56).
    host = urlsplit(os.environ.get('HV_BASE') or 'http://127.0.0.1:8169').netloc
    websites = db['website'].with_context(bin_size=False, image_no_postprocess=True)
    site = websites.browse(websites._get_current_website_id(host))
    expect('recording website count', 1, len(site))
    logo = recording_logo()
    if site.name != 'Payobook' or site.logo != logo:
        site.write({'name': 'Payobook', 'logo': logo})
    # Read the stored bytes again, including when an old attachment had
    # metadata but its file was absent from the local copy.
    db.invalidate_all()
    expect('recording website title', 'Payobook', site.name)
    expect('stored website PNG', True, site.logo == logo)
    expect('employee header logo', site.image_url(site, 'logo'), site._pbme_logo_url())
    # The install guide takes its name from the host website's company, which may be
    # another demo company. Do not rename or reassign that company: set only its
    # app-name field, so the guide says "Put Payobook on your home screen".
    if site.company_id.pbme_app_name != 'Payobook':
        site.company_id.write({'pbme_app_name': 'Payobook'})
    return site._pbme_app_name()


# base/res_users.py:163-165,216-234,245-258,312-374, res_partner.py:185,219-223,
# res_groups.py:10 and pb_me_portal/ess_landing.py:64-93.
# base/security/base_groups.xml:42,78, hr/security/hr_security.xml:10,
# hr_holidays/security/hr_holidays_security.xml:14, auth_signup/res_users.py:270-279.
def login_for(db, key, name):
    login = key + '@sunrise.example'
    groups = (['base.group_user', 'hr.group_hr_user', 'hr_holidays.group_hr_holidays_user']
              if key == 'hoa' else ['base.group_portal'])
    if OFFICE and key == 'hoa':
        # Runs filters by pb_formula_config_id.company_id even when our
        # draft has slips. Payroll Officer needs the separate read-only
        # "Pay formulas — can look" role for that search.
        groups += ['hr_contract.group_hr_contract_manager',
                   'pb_hr_payroll_base.group_payroll_base_officer',
                   'pb_hr_payroll_formula.group_formula_user',
                   'hr_attendance.group_hr_attendance_manager']
    ids = [db.ref(xmlid).id for xmlid in groups]
    users = db['res.users']
    user = find(users.with_context(active_test=False), login=login).with_env(db)
    if not user:
        values = dict(login=login, name=name, email=login, lang='en_US', tz=TZ,
                      company_id=db.company.id, company_ids=[Command.set(db.company.ids)],
                      group_ids=[Command.set(ids)])
        user = users.with_context(no_reset_password=True).create(dict(values, password=os.environ['HV_PASSWORD']))
    else:
        if OFFICE and key == 'hoa':
            if user.company_ids.ids != db.company.ids or user.company_id != db.company:
                user.write({'company_id': db.company.id, 'company_ids': [Command.set(db.company.ids)]})
            if sorted(user.group_ids.ids) != sorted(ids):
                user.write({'group_ids': [Command.set(ids)]})
        expect(f'{key} companies', db.company.ids, user.company_ids.ids)
        expect(f'{key} identity', (name, True), (user.name, user.active))
        # Verify through the normal user API so reruns do not rotate a matching secret.
        credentials = dict(type='password', login=login, password=os.environ['HV_PASSWORD'])
        try:
            user.with_user(user)._check_credentials(credentials, {'interactive': True})
        except AccessDenied:
            user.write({'password': os.environ['HV_PASSWORD']})
    # The website language and the account language must agree, including
    # for related records read by a signed-in user's own session.
    language = LANGUAGE if key in ('lan', 'hoa') else 'en_US'
    if (user.lang, user.tz) != (language, TZ):
        user.write({'lang': language, 'tz': TZ})
    expect(f'{key} login settings', (login, language, TZ, db.company.id, db.company.ids),
           (user.email, user.lang, user.tz, user.company_id.id, user.company_ids.ids))
    expect(f'{key} groups', sorted(ids), sorted(user.group_ids.ids))
    expect(f'{key} share account', key != 'hoa', user.share)
    return user.with_env(db)


# hr/hr_department.py:12,19-22, hr/hr_employee.py:39-45,84-96,119-124,195,207,
# hr/hr_version.py:35,64,127-133,150, hr_holidays/hr_employee.py:19,195-208.
# pb_hr_payroll_base/hr_payroll_structure_base.py:261-286 (work country).
def employees(db, today):
    company = db.company
    team = ensure(db['hr.department'], dict(company_id=company.id, name='Sales'))
    translate_name(team, 'Kinh doanh', 'Penjualan')
    people = {}
    for key, (name, title) in PEOPLE.items():
        user = login_for(db, key, name) if key != 'mai' else db['res.users']
        manager = people['minh'] if key in ('lan', 'mai') else db['hr.employee']
        values = dict(user_id=user.id, work_email=user.login or False, job_title=title,
                      department_id=team.id, parent_id=manager.id, tz=TZ,
                      resource_calendar_id=company.resource_calendar_id.id,
                      date_version=today.replace(month=1, day=1, year=today.year - 1),
                      # Avoid adding an officer group to the portal supervisor.
                      # The leave adapter also resolves parent_id.user_id.
                      leave_manager_id=False)
        if 'payroll_country' in db['hr.employee']._fields:
            values['payroll_country'] = 'VN'
        emp = ensure(db['hr.employee'], dict(company_id=company.id, name=name), **values)
        expect(f'{key} employee', (user.id, manager.id, team.id, title, TZ,
                                   company.resource_calendar_id.id, user.login or False),
               (emp.user_id.id, emp.parent_id.id, emp.department_id.id, emp.job_title, emp.tz,
                emp.resource_calendar_id.id, emp.work_email))
        if 'payroll_country' in emp._fields:
            expect(f'{key} work country', 'VN', emp.payroll_country)
        people[key] = emp
    for key in ('lan', 'minh'):
        expect(f'{key} portal only', db.ref('base.group_portal').ids, people[key].user_id.group_ids.ids)
    lan_user = people['lan'].user_id
    expect('Lan employee-only access', True, lan_user.with_user(lan_user)._pb_employee_only())
    return people


def restrict_leave_choices(db, people, types):
    """Keep the recording employees' grants and request choices separate."""
    workforce = db['pb.ess.workforce']
    expected = sorted(kind.id for kind in types.values())
    # Grant balances are employee-specific, independent of the request picker.
    # Refuse through the normal action so used grants cannot be silently lost.
    other = db['hr.leave.allocation'].search([
        ('employee_id', 'in', [emp.id for emp in people.values()]),
        ('holiday_status_id', 'not in', expected),
    ])
    live = other.filtered(lambda a: a.state != 'refuse')
    if live:
        live.action_refuse()
    if other:
        other.unlink()

    # The picker includes shared types even with no grant. Its company and
    # country tests are inclusive, with no per-company exclusion for a shared
    # type (ess_workforce.py:700-713, pb_timeoff.py:106-121). Restrict just
    # the six stock choices that are actually offered to this practice team.
    offered = db['hr.leave.type']
    for emp in people.values():
        offered |= workforce._my_appliable_types(emp)
    timeoff = db['pb.timeoff']
    practice_countries = {timeoff._emp_country(emp) for emp in people.values()}
    for key in STOCK_TYPES:
        kind = db.ref('hr_holidays.' + key, raise_if_not_found=False)
        if not kind or kind not in offered or kind.company_id:
            continue
        # Preserve the company already using the type. Never move allocations
        # or leave history between companies to hide a picker option.
        staff = db['hr.employee'].with_context(active_test=False)
        for model in ('hr.leave.allocation', 'hr.leave'):
            records = db[model].with_context(active_test=False).search([
                ('holiday_status_id', '=', kind.id)])
            staff |= records.employee_id
        owners = staff.company_id
        if len(owners) <= 1 and db.company not in owners:
            owner = owners or db.ref('base.main_company')
            expect('original demo company differs from practice company', True, owner != db.company)
            kind.write({'company_id': owner.id})
            continue
        # Preserve self-service across companies when one employment country
        # covers everyone with history (pb_timeoff/rize_policy.py:1068).
        countries = {timeoff._emp_country(emp) for emp in staff}
        if len(countries) == 1 and '' not in countries and countries.isdisjoint(practice_countries):
            country = find(db['res.country'], code=next(iter(countries)))
            if country:
                kind.write({'pb_policy_country_id': country.id})
                continue
        # Neither filter can preserve all historical users. Leave ownership
        # intact and retain HR access (pb_leave_setup/ess_workforce.py:27).
        if 'pb_ls_hr_only' not in kind._fields:
            raise ValueError(f'Cannot safely restrict shared leave type {kind.name}')
        kind.write({'pb_ls_hr_only': True})
    for key, emp in people.items():
        expect(f'{key} leave choices', expected, sorted(workforce._my_appliable_types(emp).ids))


def seed_routes(db):
    # seed_helper.point_process can repair the global catalogue. Require the
    # right installed adapters up front so only Sunrise routes are added.
    for key, model in [('leave', 'hr.leave'), ('overtime', 'hr.overtime.request')]:
        process = db['biz.approval.process']._by_key(key)
        expect(key + ' approval adapter', model, process.model_name if process else None)
        db[model]._approval_seed_default(db.company)
        bound = db['biz.approval.binding'].search_count([
            ('company_id', '=', db.company.id), ('process_id', '=', process.id), ('active', '=', True)])
        expect('active ' + key + ' approval binding for ' + COMPANY, True, bool(bound))


def retire_test_holidays(db):
    # pb_holidays.py:97-107,298-332,676-703: my_year replaces only the
    # reader's own column. Every other company's public rows still show,
    # including company-wide holidays with no calendar. Changing Lan's
    # company access or Vietnam calendar cannot filter those columns.
    rows = db['resource.calendar.leaves'].search([
        ('company_id.name', 'in', BASE_DEMO_COMPANIES),
        ('company_id', '!=', db.company.id),
        ('resource_id', '=', False), ('holiday_id', '=', False),
        ('time_type', '=', 'leave'), ('name', '=like', 'DEMO %'),
    ])
    if rows:
        # Keep these fixtures and their dates. Use the base ORM for this
        # one flag: hr_holidays/models/resource.py:56-94,150-154 otherwise
        # reopens and can even refuse unrelated employees' leave requests
        # in the other demo companies. Their historical requests stay intact.
        models.Model.write(rows, {'time_type': 'other'})


def seed_holiday(db, day):
    retire_test_holidays(db)
    holidays = db['pb.holidays']
    calendar = db.company.resource_calendar_id
    row = db['resource.calendar.leaves'].search([
        ('company_id', '=', db.company.id), ('calendar_id', '=', calendar.id),
        ('resource_id', '=', False), ('time_type', '=', 'leave'),
        ('name', 'in', [s['holiday'] for s in SAMPLES.values()])])
    if len(row) > 1:
        raise ValueError('More than one practice holiday')
    if not row:
        row = holidays._create_one_row(db.company, calendar, HOLIDAY, day, day)
    elif holidays._row_days(row) != (day, day):
        start, end = holidays._bounds(day, day, ZONE)
        row.write({'date_from': start, 'date_to': end})
    expect('holiday dates', (day, day), holidays._row_days(row))
    if row._fields['name'].translate:
        translate_name(row, SAMPLES['vi']['holiday'], SAMPLES['id']['holiday'])
    elif row.name != HOLIDAY:
        row.name = HOLIDAY
    expect('holiday title', HOLIDAY, row.with_context(lang=LANGUAGE).name)


def current_sick_request(db, people, sick, day, note=WAITING_NOTE):
    lan = people['lan']
    session = portal_session(db, lan)
    # apply_leave puts the note in the employee's private description.
    leave = find(session['hr.leave'].sudo(), employee_id=lan.id, holiday_status_id=sick.id,
                 name=note)
    if leave and leave.request_date_from != day:
        # The approval freezes both dates. Close the old approval before
        # retiring its sample, even if the old date is now in the past.
        expect('old waiting request', 'confirm', leave.state)
        request = leave._leave_open_request()
        expect('old approval count', 1, len(request))
        session['biz.approval.engine'].sudo().cancel(request, 'New practice week')
        leave.invalidate_recordset()
        expect('old request withdrawn', 'cancel', leave.state)
        leave.with_user(people['hoa'].user_id).sudo().unlink()
        return None
    return leave


# hr_holidays/hr_leave_type.py:34,44-49,73-117, hr_leave_allocation.py:20,58-82,119,899,
# hr_leave.py:69,127-164,176,212-213,923-964,1188-1212,1276-1301.
# pb_timeoff/rize_policy.py:22-23,1066-1070 and hr_leave_approval.py:44,136-147,
# 346-351,656-672,836-859,896-924. biz_approval_workflow/process.py:57,241,
# binding.py:20-46.
def seed_leave(db, people, today):
    company = db.company
    types = {}
    for key, names in LEAVE_NAMES.items():
        unit = 'half_day' if key == 'sick' else 'day'
        kind = ensure(
            db['hr.leave.type'], dict(company_id=company.id, pb_policy_code='HV-' + key),
            name=names['en_US'], pb_policy_category='annual' if key == 'annual' else 'wellness',
            requires_allocation=True, request_unit=unit, leave_validation_type='manager',
            allocation_validation_type='hr', create_calendar_meeting=False)
        if kind.request_unit != unit or kind.support_document:
            kind.write({'request_unit': unit, 'support_document': False})
        # Same translated field API as pb_leave_setup/leave_setup.py:787-796.
        changed = {lang: name for lang, name in names.items()
                   if kind.with_context(lang=lang).name != name}
        if changed:
            kind.update_field_translations('name', changed)
        types[key] = kind
    restrict_leave_choices(db, people, types)
    seed_routes(db)
    thursday = monday(today) + 2 * WEEK + 3 * DAY
    note = WAITING_NOTE
    if OFFICE:
        # Retire only the phone example through its normal withdrawal path.
        current_sick_request(db, people, types['sick'], None)
        sick = types['sick']
        if sick.leave_validation_type != 'hr':
            sick.leave_validation_type = 'hr'
        first_next = (today.replace(day=28) + 4 * DAY).replace(day=1)
        thursday = first_next + (3 - first_next.weekday()) % 7 * DAY + 2 * WEEK
        note = SAMPLE['medical']
        if note != SAMPLES['en']['medical']:
            current_sick_request(db, people, sick, None, SAMPLES['en']['medical'])
    waiting = current_sick_request(db, people, types['sick'], thursday, note)

    # Keep a single grant per person and type. ESS sums even expired grants.
    # Open-ended grants cover the next year's request without expiry warnings.
    first = today.replace(month=1, day=1)
    taken = monday(today) - 8 * WEEK
    upcoming = monday(today) + 3 * WEEK
    seed_holiday(db, upcoming + 2 * DAY)
    allocations = db['hr.leave.allocation'].with_user(people['hoa'].user_id).sudo()
    grants = []
    for key, kind, count in [('lan', 'annual', 12), ('lan', 'sick', 30),
                             ('mai', 'annual', 12), ('minh', 'annual', 12)]:
        start = min(first, taken) if (key, kind) == ('lan', 'annual') else first
        grant = ensure(allocations, dict(employee_id=people[key].id, holiday_status_id=types[kind].id,
                                         notes='HV annual grant' if kind == 'annual' else 'HV sick grant'),
                       number_of_days=count, allocation_type='regular', date_from=start, date_to=False)
        # On a jump to a different year the old leave must remain covered until
        # it has returned to approval and moved to its new dates.
        if grant.date_from > start or grant.date_to:
            grant.write({'date_from': min(grant.date_from, start), 'date_to': False})
        grants.append((grant, start))
        if grant.state != 'validate':
            grant.action_approve()
        expect(f'{key} {kind} allocation', ('validate', count), (grant.state, grant.number_of_days))

    # Import previously decided examples without opening new approval requests
    # or applying employee backdating rules. Approval still builds resource leave.
    leaves = db['hr.leave'].with_context(leave_fast_create=True)
    manager = people['minh'].user_id
    for key, start, count in [('lan', taken, 3), ('mai', upcoming, 2)]:
        end = start + (count - 1) * DAY
        dates = dict(request_date_from=start, request_date_to=end)
        leave = ensure(leaves, dict(employee_id=people[key].id, holiday_status_id=types['annual'].id,
                                    notes='HV annual leave'), name='Family holiday', **dates)
        if (leave.request_date_from, leave.request_date_to) != (start, end):
            if leave.state == 'validate':
                leave.action_back_to_approval()
            leave.write(dates)
        expect(f'{key} leave manager', manager.ids, leave._approval_manager_uids())
        if leave.state != 'validate':
            leave.with_user(manager).sudo().action_approve()
        expect(f'{key} leave', ('validate', count, start, end),
               (leave.state, leave.number_of_days, leave.request_date_from, leave.request_date_to))
    for grant, start in grants:
        if grant.date_from != start:
            grant.write({'date_from': start})
        expect('grant expiry', False, grant.date_to)
    if not waiting:
        session = portal_session(db, people['lan'])
        result = session['pb.ess.workforce'].apply_leave(
            types['sick'].id, str(thursday), str(thursday), note=note, period_from='full')
        waiting = session['hr.leave'].sudo().browse(result['id'])
    expect('waiting sick day', ('confirm', thursday, thursday, 1, note),
           (waiting.state, waiting.request_date_from, waiting.request_date_to,
            waiting.number_of_days, waiting.name))
    waiting.invalidate_recordset(['approval_request_id'])
    request = waiting._leave_open_request()
    expect('open sick leave approval', 1, len(request))
    # Match the open step and seat used by pb.me.team._supervisor_requests.
    seats = request.seat_ids.filtered(lambda s: s.status == 'open' and s.step_id.status == 'active')
    if OFFICE:
        expect('Hoa can decide the waiting request', ('pending', True),
               (request.state, people['hoa'].user_id.id in seats.acting_user_id.ids))
        return types
    expect('waiting for Minh', ('pending', manager.ids), (request.state, seats.acting_user_id.ids))
    if 'pb.me.team' in db:
        team = portal_session(db, people['minh'])['pb.me.team']
        expect('Minh approval inbox', request.ids, team._supervisor_requests('mine', request.id).ids)
    return types


# hr_contract/hr_contract.py:19,24-51,294-305 and om_hr_payroll/hr_contract.py:54-64.
# om_hr_payroll/hr_salary_rule.py:69-78,87-107,164, hr_payslip.py:30-78,145-154,
# 885-929 (lines inherit rule fields). pb_hr_payroll_formula/hr_payslip_line.py:48-55,
# pb_pay_delivery/pay_hold.py:48-53. Optional journal: om_hr_payroll_account/
# hr_payroll_account.py:31-45 and account/account_journal.py:43,95-113,172.
def pay_lines(db, slip, employee, contract, lines=LINES):
    company = db.company
    # Upgrade the existing eight-line examples in place. The tax sheet
    # reads the first GROSS line by code, never a sum of earning lines
    # (pb_me_portal/models/hr_payslip_ess.py:54-65).
    for sequence, (code, name, band, amount) in enumerate(lines, start=1):
        category = ensure(db['hr.salary.rule.category'], dict(company_id=company.id, code=band,
                                                               note='HV'), name=CATEGORIES[band])
        values = dict(name=name, sequence=sequence, category_id=category.id)
        rule = ensure(db['hr.salary.rule'], dict(company_id=company.id, code=code, note='HV'),
                      **values)
        if rule.sequence != sequence:
            rule.sequence = sequence
        # Basic and the allowances already count as earnings. The
        # subtotal is information only (om_hr_payroll/pay_bands.py:31-79).
        if 'pay_role' in db['hr.payslip.line']._fields:
            values['pay_role'] = {'GROSS': 'info', 'NET': 'net'}.get(
                code, 'deduction' if amount < 0 else 'earning')
        line = ensure(db['hr.payslip.line'],
                      dict(slip_id=slip.id, company_id=company.id, employee_id=employee.id,
                           code=code, note='HV'),
                      salary_rule_id=rule.id, contract_id=contract.id,
                      quantity=1, rate=100, amount=amount, **values)
        if line.sequence != sequence:
            line.sequence = sequence


def seed_pay(db, lan, today):
    company = db.company
    months = list(periods(today))
    country = {'payroll_country': 'VN'} if 'payroll_country' in db['hr.contract']._fields else {}
    # This is an existing employment relationship in the practice story.
    contract = ensure(db['hr.contract'], dict(employee_id=lan.id, name='HV Sales contract'),
                      company_id=company.id, date_start=months[-1][0], wage=18_000_000,
                      schedule_pay='monthly', state='open', notes='HV',
                      resource_calendar_id=company.resource_calendar_id.id, **country)
    expect('monthly contract', ('open', 'monthly', 18_000_000),
           (contract.state, contract.schedule_pay, contract.wage))
    slips = db['hr.payslip']
    owned = slips.search([('employee_id', '=', lan.id), ('company_id', '=', company.id),
                          ('note', '=', 'HV')])
    expired = owned.filtered(lambda s: (s.date_from, s.date_to) not in months)
    if expired:
        expired.action_payslip_draft()
        expired.unlink()
    for start, end in months:
        key = dict(employee_id=lan.id, company_id=company.id, note='HV', date_from=start, date_to=end)
        slip = find(slips, **key)
        if not slip:
            title = 'Salary slip, ' + start.strftime('%B %Y')
            slip_values = dict(key, name=title, number=title, contract_id=contract.id)
            if 'journal_id' in slips._fields:
                # The accounting addon's default searches all companies under sudo.
                journal = ensure(db['account.journal'], dict(company_id=company.id, code='HV'),
                                 name='Practice salaries', type='general')
                slip_values['journal_id'] = journal.id
            slip = slips.create(slip_values)

        pay_lines(db, slip, lan, contract)
        # Fixed sample amounts. The normal finish action starts payroll approval
        # at level1. Do not launch payroll or create pay runs for this history.
        if slip.state == 'draft':
            slip.write({'state': 'done'})

    # Include existing P1 slips. Never translate shared payroll records.
    for slip in slips.search([('employee_id', '=', lan.id), ('company_id', '=', company.id),
                              ('note', '=', 'HV')]):
        for line in slip.line_ids:
            for record in (line, line.salary_rule_id, line.category_id):
                expect('practice pay record', (company.id, 'HV'), (record.company_id.id, record.note))
                translate_name(record, *PAY_NAMES[record.code])
        if 'journal_id' in slip._fields and slip.journal_id.code == 'HV':
            expect('practice journal company', company.id, slip.journal_id.company_id.id)
            translate_name(slip.journal_id, 'Lương thực hành', 'Gaji latihan')


def handbook_pdf():
    """Phone-sized, selectable text. Keep the rule first in the policy preview."""
    from reportlab.lib.colors import HexColor
    from reportlab.lib.utils import simpleSplit
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen.canvas import Canvas

    for weight in ('Regular', 'Bold'):
        font = 'Roboto-' + weight
        pdfmetrics.registerFont(TTFont(font, str(ROOT / 'web/static/fonts/google/Roboto' / (font + '.ttf'))))
    buffer = io.BytesIO()
    pdf = Canvas(buffer, pagesize=(390, 844), invariant=True)
    pdf.setTitle(SAMPLE['handbook'])
    pdf.setAuthor(COMPANY)
    pdf.setFillColor(HexColor('#16345B'))
    pdf.rect(0, 678, 390, 166, fill=1, stroke=0)
    pdf.setFillColor(HexColor('#EAF3FF'))
    pdf.roundRect(22, 553, 346, 82, 10, fill=1, stroke=0)
    pdf.setStrokeColor(HexColor('#E8590C'))
    pdf.setLineWidth(3)
    pdf.roundRect(22, 553, 346, 82, 10, fill=0, stroke=1)
    pdf.setFillColor(HexColor('#16345B'))
    pdf.setFont('Roboto-Bold', 15)
    if pdf.stringWidth(HANDBOOK_RULE, 'Roboto-Bold', 15) > 320:
        raise ValueError('Handbook rule does not fit the phone')
    pdf.drawCentredString(195, 589, HANDBOOK_RULE)
    for index, step in enumerate(SAMPLE['steps']):
        y = 485 - index * 100
        pdf.setFillColor(HexColor('#245CC0'))
        pdf.circle(39, y + 5, 15, fill=1, stroke=0)
        pdf.setFillColor(HexColor('#FFFFFF'))
        pdf.setFont('Roboto-Bold', 15)
        pdf.drawCentredString(39, y, str(index + 1))
        pdf.setFillColor(HexColor('#16345B'))
        pdf.setFont('Roboto-Regular', 17)
        for line, words in enumerate(simpleSplit(step, 'Roboto-Regular', 17, 292)):
            pdf.drawString(69, y - 25 * line, words)
    pdf.setFillColor(HexColor('#CBE3FF'))
    pdf.setFont('Roboto-Regular', 15)
    pdf.drawString(24, 780, COMPANY)
    pdf.setFillColor(HexColor('#FFFFFF'))
    pdf.setFont('Roboto-Bold', 29)
    pdf.drawString(24, 720, SAMPLE['handbook'])
    pdf.save()
    return base64.b64encode(buffer.getvalue())


def seed_answers(db, people):
    # pb_ask_hr/models/ticket.py:192-265,442-461. Let the public comment
    # move the ticket to Answered and close Hoa's activity.
    lan, hoa = people['lan'], people['hoa'].user_id
    tickets = portal_session(db, lan)['pb.ask.hr.ticket'].sudo()
    ticket = tickets.search([('company_id', '=', db.company.id), ('employee_id', '=', lan.id),
                             ('name', 'in', [s['question'] for s in SAMPLES.values()])])
    details = dict(name=SAMPLE['question'], description='<p>' + SAMPLE['details'] + '</p>')
    if not ticket:
        ticket = tickets.create(dict(company_id=db.company.id, employee_id=lan.id,
                                     user_id=hoa.id, category='pay', **details))
    else:
        ticket.ensure_one()
        expect('practice HR ticket owner', (hoa.id, 'pay'), (ticket.user_id.id, ticket.category))
        if ticket.name != SAMPLE['question']:
            ticket.write(details)
        reply = ticket._pb_public_messages()
        if reply and html2plaintext(reply.body).strip() != HR_ANSWER:
            reply.ensure_one()
            expect('sample reply author', hoa.partner_id.id, reply.author_id.id)
            expect('known practice reply', True,
                   html2plaintext(reply.body).strip() in [s['answer'] for s in SAMPLES.values()])
            reply.write({'body': '<p>' + HR_ANSWER + '</p>'})
    if not ticket._pb_public_messages():
        ticket.with_user(hoa).sudo().message_post(
            author_id=hoa.partner_id.id, message_type='comment',
            subtype_xmlid='mail.mt_comment', body=HR_ANSWER)
    expect('question title', SAMPLE['question'], ticket.name)
    expect('question details', SAMPLE['details'], html2plaintext(ticket.description).strip())
    expect('answered pay question', (hoa.id, 'pay', 'answered', True),
           (ticket.user_id.id, ticket.category, ticket.state, bool(ticket.answered_on)))
    expect('public HR reply', [(False, hoa.name, HR_ANSWER)],
           [(m['is_employee'], m['author'], html2plaintext(m['body']).strip())
            for m in ticket._portal_messages()])

    # pb_me_payai/models/policy_document.py:180-245 extracts sections on
    # upload. The preview uses pb.policy.section.body, not a separate
    # summary. Neither it nor the title, ticket subject/description or
    # mail.message.body supports translations in this schema.
    docs = db['pb.policy.document'].with_context(active_test=False, bin_size=False)
    data = handbook_pdf()
    doc = ensure(docs, dict(company_id=db.company.id, filename='staff-handbook.pdf'),
                 name=SAMPLE['handbook'], language=LANGUAGE, file=data, published=True, active=True)
    if (doc.name, doc.language, doc.file) != (SAMPLE['handbook'], LANGUAGE, data):
        doc.write({'file': data, 'name': SAMPLE['handbook'], 'language': LANGUAGE})
    expect('published staff handbook', (SAMPLE['handbook'], True, True, LANGUAGE, []),
           (doc.name, doc.published, doc.active, doc.language, doc.department_ids.ids))
    expect('first handbook section begins with shift rule', True,
           bool(doc.section_ids and doc.section_ids[0].body.startswith(HANDBOOK_RULE)))
    return ticket.id, doc.id


# pb_hr_workforce/shift_template.py:8-46, shift_planning.py:11-28,49-59,103-109,
# pb_ess_workforce/shift_planning_ack.py:70-79,122-133,182-205.
# hr_attendance/hr_attendance.py:28,37-48, pb_attendance_flow/hr_attendance.py:28-35.
def practice_shift(db):
    template = ensure(db['hr.shift.template'], dict(company_id=db.company.id, code='HV'),
                      name=SAMPLE['team'], start_hour=8, end_hour=17, break_duration=1, note='HV',
                      resource_calendar_id=db.company.resource_calendar_id.id)
    if template.name != SAMPLE['team']:
        template.name = SAMPLE['team']
    return template


def seed_time(db, lan, today):
    dates, punches, missing = roster(today)
    template = practice_shift(db)
    shift_model = db['hr.shift.planning']
    shifts = shift_model.search([('employee_id', '=', lan.id), ('shift_template_id', '=', template.id),
                                 ('company_id', '=', db.company.id), ('note', '=', 'HV')])
    # Attendance has no note. Only retire our exact imported pairs on marked shifts.
    attendance = db['hr.attendance']
    rows = attendance.search([('employee_id', '=', lan.id)])
    # The time hub adds elapsed punch spans, so leave lunch out. Recognise
    # the original single punch too, but only on our marked practice shifts.
    normal = ((8, 12), (13, 17))
    previous = {(utc(s.date, a), utc(s.date, b)) for s in shifts for a, b in (*normal, (8, 17))}
    wanted = {(utc(d, a), utc(d, b)) for d in punches for a, b in normal}
    obsolete = previous - wanted
    stale = rows.filtered(lambda a: a.pb_entry_source == 'import'
                          and (a.check_in, a.check_out) in obsolete)
    if stale:
        rows -= stale
        stale.unlink()
    old = shifts.filtered(lambda s: s.date not in dates)
    if old:
        shifts -= old
        old.unlink()
    existing = {s.date: s for s in shifts}
    for day in dates:
        shift = existing.get(day) or shift_model.create({
            'employee_id': lan.id, 'company_id': db.company.id, 'note': 'HV',
            'date': day, 'shift_template_id': template.id,
            'start_datetime': utc(day, 8), 'end_datetime': utc(day, 17),
        })
        if shift.state == 'draft':
            shift.action_publish()
        if day < monday(today) + WEEK and shift.ack_state == 'pending':
            # Replay the confirmation before the shift using the model's demo clock.
            shift.with_user(lan.user_id).sudo()._ess_ack(now=utc(monday(day) - DAY, 17))
    for start, end in sorted(wanted - {(a.check_in, a.check_out) for a in rows}):
        attendance.create(dict(employee_id=lan.id, check_in=start, check_out=end,
                               pb_entry_source='import'))
    shifts = shift_model.search([('employee_id', '=', lan.id)], order='date')
    rows = attendance.search([('employee_id', '=', lan.id)], order='check_in')
    expect('published roster', [(d, utc(d, 8), utc(d, 17), 'published',
                                 'acked' if d < monday(today) + WEEK else 'pending') for d in dates],
           [(s.date, s.start_datetime, s.end_datetime, s.state, s.ack_state) for s in shifts])
    expect('closed attendances', sorted(wanted), [(a.check_in, a.check_out) for a in rows])
    return len(shifts), len(rows), missing


# pb_ess_workforce/ess_workforce.py:501-687,1000-1123.
def check_leave(session, lan, types, today):
    workforce = session['pb.ess.workforce']
    leave = workforce.get_my_leave()
    expect('portal employee', lan.id, leave['employee']['id'])
    balances = {b['id']: (b['name'], b['allocated'], b['taken'], b['balance'], b['pending'])
                for b in leave['balances']}
    expect('balance types', sorted(t.id for t in types.values()), sorted(balances))
    for kind, expected in [('annual', ('Annual leave', 12, 3, 9, 0)),
                           ('sick', ('Sick leave', 30, 0, 30, 1))]:
        expect(kind + ' balance', expected, balances.get(types[kind].id))
    start = monday(today) + 2 * WEEK
    expect('Lan requests', [('Sick leave', 'confirm', str(start + 3 * DAY), 1),
                            ('Annual leave', 'validate', str(monday(today) - 8 * WEEK), 3)],
           [(r['type'], r['state'], r['date_from'], r['days']) for r in leave['requests']])
    waiting = leave['requests'][0]
    expect('sick day actions', (True, True, []),
           (waiting['can_withdraw'], waiting['can_add_document'], waiting['files']))
    for key, first, last, part, days in [('annual', start, start + 2 * DAY, 'full', 3),
                                          ('sick', start + DAY, start + DAY, 'pm', 0.5)]:
        preview = workforce.preview_leave(types[key].id, str(first), str(last), period_from=part)
        expect(key + ' preview', (True, days, False, False, False),
               (preview['ok'], preview.get('amount'), preview.get('blocked'),
                bool(preview.get('clash')), bool(preview.get('error'))))
        if key == 'annual':
            expect('annual after three days', 6, preview['left_after'])
        else:
            expect('optional sick note', False, preview['needs_document'])
    offered = {t['id']: t['left'] for t in leave['types']}
    expect('request choices and balances', {types['annual'].id: 9, types['sick'].id: 30}, offered)
    for lang in ('en_US', 'vi_VN', 'id_ID'):
        page = leave if lang == 'en_US' else workforce.with_context(lang=lang).get_my_leave()
        wanted = {kind.id: LEAVE_NAMES[key][lang] for key, kind in types.items()}
        for section in ('types', 'balances'):
            expect(f'{lang} {section}', wanted, {row['id']: row['name'] for row in page[section]})
    # Home shows annual leave as the headline and never adds different kinds together (HVFIX A10).
    card = session['pb.me.home']._pbme_leave(workforce)
    expect('Home leave types, annual, total left and allocated', (2, 9, 9, 12),
           (card['types'], card['annual_days'], card['left'], card['allocated']))
    return waiting['id']


def check_answers(session, lan, ticket_id, doc_id):
    from odoo.addons.pb_me_payai.controllers import policies

    home = session['pb.me.home']
    timeline = home.get_my_requests(lan)
    expect('finished requests', [('leave', 'validate')],
           [(r['key'], r['state']) for r in timeline['rows'] if r['bucket'] == 'done'])
    expect('HR reply in timeline', [('act', ticket_id, SAMPLE['question'])],
           [(r['bucket'], r['id'], r['title']) for r in timeline['rows'] if r['key'] == 'ask_hr'])
    with patch.object(policies, 'request', SimpleNamespace(env=session)):
        files = policies.PbMePayaiPoliciesPortal()._pbpo_files(lan)
    expect('readable handbook with preview', [(SAMPLE['handbook'], True, True)],
           [(f['title'], f['can_read'], f['preview'].startswith(HANDBOOK_RULE))
            for f in files if f['id'] == doc_id])


def check_calendar(session, lan, mai, today):
    away = monday(today) + 3 * WEEK
    holiday = away + 2 * DAY
    # Check the initial page and the year selected in the case, including
    # foreign columns that an _own_column-only check would miss.
    holidays = session['pb.holidays'].with_context(lang=LANGUAGE)
    for year in sorted({holidays._today().year, holiday.year}):
        columns = holidays.my_year(year)['companies']
        expect('other demo holidays on the portal in %s' % year, [],
               [r['name'] for col in columns if col['company_id'] != lan.company_id.id
                for r in col['rows'] if r['name'].startswith('DEMO ')])
        if year == holiday.year:
            expect('holiday on Lan’s calendar', [str(holiday)],
                   [r['date'] for col in columns if col.get('mine')
                    for r in col['rows'] if r['name'] == HOLIDAY])
    calendar = session['pb.leave.calendar.mine'].page(lan, month=away.strftime('%Y-%m'), day=str(away))
    expect('Mai away', True, mai.id in [p['id'] for p in calendar['day']['people']])


# pb_me_portal/controllers/portal.py:49-64,499-566,622-639,
# pb_me_portal/hr_payslip_ess.py:23-65, om_hr_payroll/pay_bands.py:168-189.
def check_pay(session, today):
    from odoo.addons.pb_me_portal.controllers import portal

    # Supply only the missing HTTP request environment to the real controller.
    with patch.object(portal, 'request', SimpleNamespace(env=session)):
        domain = portal.PbMePortal()._get_payslips_domain()
    slips = session['hr.payslip'].sudo().search(domain, order='date_to desc')
    expect('visible payslips', 3, len(slips))
    expect('pay periods', list(periods(today)), [(s.date_from, s.date_to) for s in slips])
    codes = slips._ess_tax_codes()
    expect('missing pb_me_portal.tax_codes', [], sorted({'GROSS', 'PIT'} - set(codes)))
    expect('tax year starts in January', 1, portal.PbMePortal()._ess_tax_year(slips[:1])[0])
    for slip in slips:
        expect(slip.name + ' status', ('done', False), (slip.state, getattr(slip, 'pb_pay_hold', False)))
        net = slip.line_ids.pb_net_line()
        expect(slip.name + ' net', 16_718_500, net.total if net else None)
        expect(slip.name + ' lines', [(c, n, a) for c, n, _, a in LINES],
               [(line.code, line.name, line.total) for line in slip.line_ids.sorted('sequence')])
        cells = slip._ess_tax_rows(codes)
        expect(slip.name + ' gross and tax', (19_030_000, -421_500),
               (cells['GROSS']['amount'], cells['PIT']['amount']))
        totals = slip.line_ids.pb_pay_totals()
        expect(slip.name + ' payroll totals', (19_030_000, 2_311_500, 16_718_500),
               (totals['gross'], totals['deductions'], totals['net']))
        for index, lang in enumerate(('vi_VN', 'id_ID')):
            lines = slip.with_context(lang=lang).line_ids
            expect(slip.name + ' ' + lang, {c: PAY_NAMES[c][index] for c, *_ in LINES},
                   {line.code: line.name for line in lines})
    return slips.ids


# pb_time_hub/time_hub.py:354-459, pb_ess_workforce/ess_workforce.py:152-285,329-385,1324-1465.
def check_time(session, lan, today, missing):
    workforce = session['pb.ess.workforce']
    expect('Lan alerts enabled', lan.id, session['pb.me.alert']._owner().id)
    expect('overtime history', [], workforce.get_my_overtime()['rows'])
    clock = workforce.get_my_clock()
    expect('empty clock today', (True, 'out', False, str(today), '', ''),
           (clock['enabled'], clock['state'], clock['tracking'], clock['today'],
            clock['week'][-1]['first_in'], clock['week'][-1]['last_out']))

    # Home links to a week that contains a missing workday.
    last = workforce.get_my_week(str(monday(today) - WEEK))
    current = workforce.get_my_week(str(monday(today)))
    hours = 32 if today.weekday() == 0 else 40
    expect('last week totals', (40, hours, hours - 40),
           tuple(last['totals'][key] for key in ('sched', 'entered', 'delta')))
    days = last['days'] + current['days']
    for date in roster(today)[1]:
        day = next(d for d in days if d['date'] == str(date))
        expect('regular hours ' + str(date), (8, 8, 0),
               tuple(day[key] for key in ('sched', 'entered', 'delta')))
    flags = {d['date']: d['flags'] for d in days}
    expect('timesheet dates', 14, len(flags))
    if today.weekday() == 0 and 'missing' not in flags[str(today)] and datetime.now(pytz.UTC).date() < today:
        raise ValueError('Home cannot show a Monday gap until 07:00 Vietnam time. The time hub still sees Sunday.')
    gaps = [str(missing)] + ([str(today)] if today.weekday() == 0 else [])
    expect('missing clock times (time hub uses the server date)', gaps,
           [d for d, values in flags.items() if 'missing' in values])
    expect('day available for a fix', True, any(d['date'] == str(missing) and d['can_fix'] for d in days))
    expect('open clock times', [], [d for d, values in flags.items() if 'open' in values])
    next_week = monday(today) + WEEK
    schedule = workforce.with_context(lang=LANGUAGE).get_my_schedule()['weeks'][1]
    start, end = {'en': ('08:00 AM', '05:00 PM'), 'vi': ('08:00', '17:00'), 'id': ('08.00', '17.00')}[SCREEN]
    expect('next week', [(str(next_week + i * DAY), 'published', 'pending', True, start, end)
                         for i in range(5)],
           [(day['date'], card['state'], card['ack_state'], card['can_ack'], card['start'], card['end'])
            for day in schedule['days'] for card in day['shifts']])
    now = datetime.now(pytz.UTC).replace(tzinfo=None)
    needs, _ = session['pb.me.home']._pbme_needs(lan, today, monday(today), now)
    counts = {r['key']: r['n'] for r in needs}
    expect('Home missing days and shifts', (1, 5),
           (counts.get('timesheet_missing'), counts.get('shifts_to_confirm')))


def office_roles(db, hoa):
    # Keep the default pay route's three independent decisions. The extra
    # reviewers have no passwords or employee records. Hoa approves leave,
    # so a different HR reviewer covers pay runs prepared by Hoa.
    company = db.company
    reviewers = {}
    for key, name in [('payroll_mgr', 'Bao Do'), ('hr_lead', 'An Vo'), ('finance', 'Vy Ho')]:
        login = key + '@sunrise.example'
        groups = ['base.group_user', 'pb_hr_payroll_base.group_payroll_base_officer']
        if key == 'hr_lead':
            groups.append('hr_holidays.group_hr_holidays_user')
        user = ensure(db['res.users'].with_context(no_reset_password=True),
                      dict(login=login), name=name, email=login, company_id=company.id,
                      company_ids=[Command.set(company.ids)],
                      group_ids=[Command.set([db.ref(g).id for g in groups])])
        expect(key + ' reviewer', (name, company.ids), (user.name, user.company_ids.ids))
        reviewers[key] = user.id
        role = find(db['biz.approval.role'], key=key)
        # A pooled HR role ignores backup_user_id. The independent
        # reviewer must be a member alongside the preparer.
        hr = key == 'hr_lead'
        values = dict(user_id=hoa.id if hr else user.id,
                      backup_user_id=user.id if hr and not role.is_pool else False)
        members = [hoa.id, user.id] if hr else [user.id]
        if role.is_pool:
            values['pool_user_ids'] = [Command.set(members)]
        row = ensure(db['biz.approval.responsibility'],
                     dict(company_id=company.id, role_id=role.id, scope_key='', active=True),
                     scope_label=company.name, **values)
        if (row.user_id.id != values['user_id'] or row.backup_user_id.id != values['backup_user_id']
                or (role.is_pool and sorted(row.pool_user_ids.ids) != sorted(members))):
            row.write(values)
    expect('pay approval route', True, db['hr.payslip.run']._approval_seed_default(company))
    # The guided form adds the person immediately in this practice company.
    proposal = db['pb.newhire.proposal']
    if proposal.route_mode(company=company, kind_key='employee', scope_keys=['']) != 'fast':
        db['biz.approval.seed'].set_no_approval_needed(company, 'newhire')
    return reviewers


def office_hire_form(db, officer):
    # Step 6 reads Form Builder's custom fields, shared across the database.
    # In the office snapshot only, make optional just the fields that block
    # this officer's Vietnam hire (same test as studio_util.ownMissingOf).
    expect('office form database', 'hv_demo', db.cr.dbname)
    expect('office form company', COMPANY, db.company.name)
    studio = officer['pb.new.hire']
    translations = {
        'Shuttle route': {
            'vi_VN': ('Tuyến xe đưa đón', 'Chọn tuyến xe đưa đón nhân viên.'),
            'id_ID': ('Rute antar jemput', 'Pilih rute antar jemput karyawan.'),
        },
        'Uniform size': {
            'vi_VN': ('Cỡ đồng phục', 'Chọn cỡ đồng phục của nhân viên.'),
            'id_ID': ('Ukuran seragam', 'Pilih ukuran seragam karyawan.'),
        },
    }
    for row in studio._own_fields('VN'):
        if row['label'] in translations:
            names = {lang: (label, help_text if row['help'] else '')
                     for lang, (label, help_text) in translations[row['label']].items()}
            def read_field(lang):
                item = next(f for f in studio.with_context(lang=lang)._own_fields('VN')
                            if f['name'] == row['name'])
                return item['label'], item['help']
            if any(read_field(lang) != values for lang, values in names.items()):
                db['pb.form.studio'].update_field('hr.employee', row['name'], {
                    'labels': {lang: values[0] for lang, values in names.items()},
                    'helps': {lang: values[1] for lang, values in names.items() if values[1]},
                })
            for lang, values in names.items():
                expect(lang + ' ' + row['name'], values, read_field(lang))
        if row['supported'] and row['required'] and row['kind'] != 'bool':
            print('HV OFFICE step 6 required field:', row['name'], row['label'], flush=True)
            db['pb.form.studio'].update_field('hr.employee', row['name'], {'is_required': False})


def office_scheme(db):
    # A company-owned monthly scheme for the practice figures. BASIC reads
    # contract wage. The fixed sample amounts are the same as the phone
    # slips, with gross and take-home pay calculated from the rule columns.
    title = {'en': 'Sunrise monthly pay', 'vi': 'Lương tháng Sunrise', 'id': 'Gaji bulanan Sunrise'}[SCREEN]
    scheme = ensure(db['hr.formula.config'], dict(company_id=db.company.id, code='HV_SUNRISE_VN'),
                    name=title, country_code='VN', state='active', cycle_type='regular')
    if scheme.name != title:
        scheme.name = title
    expect('office scheme', ('VN', 'active', 'regular', 'VND'),
           (scheme.country_code, scheme.state, scheme.cycle_type, scheme.currency_id.name))
    cells = {}
    for seq, (code, name, band, amount) in enumerate(LINES, start=1):
        rule = find(db['hr.salary.rule'], company_id=db.company.id, code=code, note='HV')
        expect('practice salary rule ' + code, band, rule.category_id.code)
        role = {'GROSS': 'info', 'NET': 'net'}.get(code, 'deduction' if amount < 0 else 'earning')
        if code == 'BASIC':
            values = dict(column_type='input', data_source='manual')
        elif code in ('GROSS', 'NET'):
            expression = (cells['BASIC'] + ''.join('+' + cells[k] for k, *_ in EARNINGS[1:])
                          if code == 'GROSS' else
                          cells['GROSS'] + ''.join('-' + cells[k] for k, _, _, n in LINES if n < 0))
            values = dict(column_type='formula', data_source='formula', excel_formula='=' + expression)
        else:
            values = dict(column_type='constant', data_source='manual', constant_value=abs(amount))
        # The hire preview takes the plain column name from the formula,
        # independently of the translated payslip lines and salary rules.
        if SCREEN != 'en':
            name = PAY_NAMES[code][0 if SCREEN == 'vi' else 1]
        component = ensure(db['hr.formula.rule'], dict(config_id=scheme.id, code=code),
                           name=name, sequence=seq, net_role=role, appears_on_payslip=True,
                           category_id=rule.category_id.id, salary_rule_id=rule.id, **values)
        if component.name != name:
            component.name = name
        expect('preview line ' + code, name, component.with_context(lang=LANGUAGE).name)
        cells[code] = component.column_letter + '5'
    return scheme


def office_pay(db, staff, hoa, today, scheme):
    start = today.replace(day=1)
    end = (start + 31 * DAY).replace(day=1) - DAY
    company = db.company
    batches, slips = db['hr.payslip.run'], db['hr.payslip']
    # The accounting defaults can pick a journal from a different company.
    journal = {}
    if 'journal_id' in batches._fields or 'journal_id' in slips._fields:
        journal['journal_id'] = ensure(db['account.journal'], dict(company_id=company.id, code='HV'),
                                       name='Practice salaries', type='general').id
    # Batches have no company field. The preparer and the attached slips
    # distinguish Sunrise from any other practice payroll with the same dates.
    period = (f'Tháng {start.month} năm {start.year}' if SCREEN == 'vi'
              else start.strftime('%B %Y'))
    name = 'Sunrise · ' + period
    key = dict(date_start=start, date_end=end, pb_prepared_uid=hoa.id)
    run = find(batches, name='Sunrise · ' + start.strftime('%Y-%m'), **key)
    run = run or ensure(batches, dict(key, name=name), pb_formula_config_id=scheme.id,
                        **(journal if 'journal_id' in batches._fields else {}))
    expect('current pay run', 'draft', run.state)
    if run.name != name:
        run.name = name
    if run.pb_formula_config_id != scheme:
        expect('unassigned practice run', False, run.pb_formula_config_id.id)
        run.pb_formula_config_id = scheme
    if 'journal_id' in batches._fields:
        expect('pay run practice journal', journal['journal_id'], run.journal_id.id)
    for emp in staff:
        extra = {'payroll_country': 'VN'} if 'payroll_country' in db['hr.contract']._fields else {}
        contract = ensure(db['hr.contract'], dict(employee_id=emp.id, name='HV Sales contract'),
                          company_id=company.id, date_start=list(periods(today))[-1][0],
                          wage=18_000_000, schedule_pay='monthly', state='open', notes='HV',
                          resource_calendar_id=company.resource_calendar_id.id, **extra)
        expect('office contract', ('open', company.id), (contract.state, contract.company_id.id))
        # A snapshot seeded last month already holds this scheme from an earlier date.
        db['pb.person.scheme'].search([('employee_id', '=', emp.id), ('config_id', '=', scheme.id)], limit=1) or \
            db['pb.person.scheme'].create(dict(employee_id=emp.id, config_id=scheme.id, date_from=start,
                                               source='hand', note='HV'))
        slip = ensure(slips, dict(payslip_run_id=run.id, employee_id=emp.id, company_id=company.id),
                      contract_id=contract.id, name=emp.name + ' · ' + start.strftime('%Y-%m'),
                      date_from=start, date_to=end, note='HV office', formula_config_id=scheme.id,
                      **(journal if 'journal_id' in slips._fields else {}))
        if 'journal_id' in slips._fields:
            expect('payslip practice journal', journal['journal_id'], slip.journal_id.id)
        expect(emp.name + ' draft', ('draft', start, end), (slip.state, slip.date_from, slip.date_to))
        if slip.formula_config_id != scheme:
            expect('unassigned practice slip', ('HV office', False), (slip.note, slip.formula_config_id.id))
            slip.formula_config_id = scheme
        pay_lines(db, slip, emp, contract)
        for line in slip.line_ids:
            translate_name(line, *PAY_NAMES[line.code])
    expect('pay run staff', sorted(e.id for e in staff), sorted(run.slip_ids.mapped('employee_id').ids))
    db.flush_all()
    db['hr.employee']._pb_recompute_paid_by(employee_ids=[emp.id for emp in staff])
    expect('practice team paid by the monthly scheme', [scheme.id] * len(staff),
           [emp.pb_paid_by_id.id for emp in staff])
    return run


def withdraw_phone_fix(db, lan, start):
    # A phone rehearsal on Monday files last Friday's missing pair. The
    # office example supplies both punches, so Lan can withdraw that sample.
    # Leave every other request alone. The board check below will flag it.
    friday = start + 4 * DAY
    fixes = portal_session(db, lan)['hr.attendance.correction'].sudo().search([
        ('company_id', '=', db.company.id), ('employee_id', '=', lan.id),
        ('create_uid', '=', lan.user_id.id), ('date', '=', friday),
        ('state', '=', 'submitted'), ('exception_kind', '=', 'ess_portal'),
        ('correction_type', '=', 'create'), ('new_check_in', '=', utc(friday, 8)),
        ('new_check_out', '=', utc(friday, 17)),
        ('reason', 'in', ['I forgot to clock in.', 'Tôi quên chấm công vào ca.', 'Saya lupa absen masuk.']),
    ])
    if fixes:
        fixes.ensure_one()
        fixes.action_reset_to_draft()
        expect('phone fix withdrawn', ('draft', False), (fixes.state, bool(fixes._chain_open_request())))


def office_time(db, staff, today):
    start = monday(today) - WEEK
    template = practice_shift(db)
    attendance = db['hr.attendance']
    shifts, punches = [], []
    for emp in staff:
        for offset in range(5):
            day = start + offset * DAY
            shift = ensure(db['hr.shift.planning'], dict(employee_id=emp.id, date=day,
                           company_id=db.company.id, shift_template_id=template.id, note='HV'),
                           start_datetime=utc(day, 8), end_datetime=utc(day, 17))
            if shift.state == 'draft':
                shift.action_publish()
            expect('office shift', ('published', 8), (shift.state, shift.planned_hours))
            shifts.append(shift.id)
            # Upgrade a legacy imported full-day pair. New phone samples
            # already have the lunch break between two four-hour punches.
            morning = find(attendance, employee_id=emp.id, check_in=utc(day, 8))
            if morning and morning.pb_entry_source == 'import' and morning.check_out == utc(day, 17):
                morning.write({'check_out': utc(day, 12)})
            for begin, finish in [(8, 12), (13, 17)]:
                punch = ensure(attendance, dict(employee_id=emp.id, check_in=utc(day, begin)),
                               check_out=utc(day, finish), pb_entry_source='import')
                expect('office clock out', utc(day, finish), punch.check_out)
                punches.append(punch.id)
    return start, shifts, punches


def office_milestone(office):
    # "Fine, thanks" appends an event for the current user and company.
    # A draft is not yet in the first-visit baseline for submitted runs.
    path = office['learn.path']

    def seen():
        return any(row.kind == 'milestone_seen' and row.detail == 'm_submitted'
                   for row in path._seen_milestones())

    if not seen():
        path.ack_milestone('m_submitted')
    expect('officer has seen the submission milestone', True, seen())


def check_office_route(office, run, reviewers):
    # The board previews the same binding, scopes, people and safeguards as
    # submission. A missing later reviewer blocks even the first decision.
    preview = office['pb.payruns']._screen_route_preview(run)
    expect('pay route binding', None, preview['error'])
    decisions = [s for s in preview['steps'] if s['included'] and s['kind'] != 'notify']
    expect('pay route blockers', [], [s['issue'] for s in decisions
                                      if s['issue'] and s['issue']['level'] == 'block'])
    expect('pay reviewers in order (Bao Do, An Vo, Vy Ho)',
           [[reviewers[key]] for key in ('payroll_mgr', 'hr_lead', 'finance')],
           [[p['user_id'] for p in s['people'] if p['active']] for s in decisions])


def seed_office(db, people, types, today, reviewers):
    staff = [people[k] for k in ('lan', 'minh', 'mai')]
    hoa = people['hoa'].user_id
    office_hire_form(db, portal_session(db, people['hoa']))
    scheme = office_scheme(db)
    # The HR step is scoped to the scheme. Its role disallows the company
    # fallback. Keep Hoa's company-wide leave role separate from her own pay run.
    scope = db['hr.payslip.run']._pb_scope_keys(scheme, False)[0]
    ensure(db['biz.approval.responsibility'],
           dict(company_id=db.company.id, role_id=find(db['biz.approval.role'], key='hr_lead').id,
                scope_key=scope, active=True),
           scope_label=scheme.name, user_id=reviewers['hr_lead'])
    run = office_pay(db, staff, hoa, today, scheme)
    start, shifts, punches = office_time(db, staff, today)
    withdraw_phone_fix(db, people['lan'], start)
    waiting = find(db['hr.leave'], employee_id=people['lan'].id, state='confirm',
                   holiday_status_id=types['sick'].id)
    db.flush_all()
    db.invalidate_all()
    office = portal_session(db, people['hoa'])
    office_milestone(office)
    # Check the same user and records the screens act on. A board can
    # show a summary even if the officer cannot open or change its source.
    formula = office['hr.formula.config']
    formula.check_access('read')
    expect('formula configuration is read-only', False, formula.has_access('write'))
    office_run = office['hr.payslip.run'].browse(run.id)
    office_run.check_access('write')
    visible = office['hr.payslip'].search([('payslip_run_id', '=', run.id)])
    expect('officer sees all draft slips', sorted(run.slip_ids.ids), sorted(visible.ids))
    card, = [c for c in office['pb.payruns'].get_board_page(lane='draft')['lanes']['draft']['rows']
             if c['id'] == run.id]
    expect('friendly pay run title', run.name, card['name'])
    expect('ready to submit', (True, 'submit', 3, 50_155_500, True),
           (card['can_act'], card['next_action'], card['employees'], card['net'], card['balance_ok']))
    office_run._approval_validate()
    check_office_route(office, office_run, reviewers)
    expect('pay run still unsubmitted', ('draft', False), (run.state, run.approval_request_id.id))
    board = office['pb.close'].get_close_data(week_start=str(start))
    expect('weekly checklist (rebuild from the untouched phone seed if requests remain)',
           ['locks'], [item['key'] for item in board['checklist'] if not item['done']])
    expect('full week ready', (True, True, 15, 0, 0, 120),
           (board['can_manage_locks'], board['can_lock'], board['stats']['clean'],
            board['stats']['flagged'], board['stats']['days_locked'], board['handoff']['regular']))
    for model in ('hr.employee', 'hr.contract'):
        office[model].check_access('create')
    office['hr.contract'].check_access('write')  # Activate the new contract.
    hire = office['pb.new.hire'].load()
    expect('add employee', ('VN', False, False),
           (hire['draft']['payroll_country'], hire['approval']['needs'], hire['approval']['problem']))
    team = people['lan'].department_id.id
    hire_studio = office['pb.new.hire']
    chosen = hire_studio.decides(team, 'VN', str(today), 'permanent')
    expect('Sales hire pay scheme', (scheme.id, True, False),
           ((chosen['scheme'] or {}).get('id'), (chosen['scheme'] or {}).get('match'), chosen['problem']))
    welcome = hire_studio.welcome_options(dict(hire['draft'], name='Linh Vu', department_id=team,
                                              job_title='Sales assistant', wage=18_000_000))
    expect('step 6 has no missing custom fields', [], [f['name'] for f in welcome['own_fields']
           if f['supported'] and f['required'] and f['kind'] != 'bool'])
    expect('new employee absent', 0, office['hr.employee'].search_count([('name', '=', 'Linh Vu')]))
    office_leave = office['hr.leave'].browse(waiting.id)
    office_leave.check_access('read')
    office_leave.check_access('write')
    queue = office['pb.timeoff'].get_queue_page(filters={'status': ['confirm', 'validate1']})
    expect('one visible waiting request', (1, waiting.ids),
           (queue['total'], [card['id'] for card in queue['cards']]))
    return dict(company_id=db.company.id, employees={k: e.id for k, e in people.items()},
                today=str(today), officer=hoa.id, reviewers=reviewers, pay_run=run.id, scheme=scheme.id,
                draft_slips=run.slip_ids.ids, waiting_leave=waiting.id,
                approval=waiting._leave_open_request().id, leave_date=str(waiting.request_date_from),
                week_start=str(start), shifts=shifts, attendances=punches)


def n4_exit(db, people, office, today):
    company = db.company
    manager = people['minh']
    # The approval engine needs an internal manager seat. Only this isolated
    # snapshot changes Minh's account. No extra employee is needed to review.
    if manager.user_id.share:
        manager.user_id.write({'group_ids': [Command.set(db.ref('base.group_user').ids)]})
    user = login_for(db, 'an', 'An Bui')
    start = list(periods(today))[-1][0]
    extra = {'payroll_country': 'VN'} if 'payroll_country' in db['hr.employee']._fields else {}
    an = ensure(db['hr.employee'], dict(company_id=company.id, name='An Bui'),
                user_id=user.id, work_email=user.login, job_title='Sales assistant', tz=TZ,
                parent_id=manager.id, department_id=people['lan'].department_id.id,
                resource_calendar_id=company.resource_calendar_id.id, date_version=start, **extra)
    expect('leaver', (user.id, user.login, manager.id), (an.user_id.id, an.work_email, an.parent_id.id))
    extra = {'payroll_country': 'VN'} if 'payroll_country' in db['hr.contract']._fields else {}
    contract = ensure(db['hr.contract'], dict(employee_id=an.id, name='HV Sales contract'),
                      company_id=company.id, date_start=start, wage=18_000_000, schedule_pay='monthly',
                      state='open', notes='HV', resource_calendar_id=company.resource_calendar_id.id, **extra)
    expect('leaver contract', 'open', contract.state)
    requests = db['pb.resignation']
    notice = requests.prefill_for(an)['days']
    last = max(monday(today) + 6 * WEEK + 4 * DAY, today + notice * DAY)
    expect('separate employee, manager and HR users', 3, len({user.id, manager.user_id.id, office.uid}))
    expect('Hoa can hold an approval in Sunrise', True, office.user._can_hold_approval_seat(company))
    expect('HR exit board', True, office['pb.exits']._can_write())
    if 'pb.tenancy' in office:
        expect('Exits enabled', True, office['pb.tenancy'].feature_state('lifecycle')[0])

    # The default route keeps an existing holder, even if the group changed.
    # Assign the company responsibility BEFORE submission: both steps are
    # resolved then, using the requested last working day as the scope date.
    role = find(db['biz.approval.role'], key='lifecycle')
    expect('lifecycle responsibility exists', 1, len(role))
    holders = db['biz.approval.responsibility']
    holder = ensure(holders, dict(company_id=company.id, role_id=role.id, scope_key='', active=True),
                    scope_label=company.name, user_id=office.uid, date_from=today)
    changes = {}
    if holder.user_id.id != office.uid:
        changes['user_id'] = office.uid
    if holder.backup_user_id:
        changes['backup_user_id'] = False
    if role.is_pool and holder.pool_user_ids.ids != [office.uid]:
        changes['pool_user_ids'] = [Command.set([office.uid])]
    if holder.date_from and holder.date_from > today:
        changes['date_from'] = today
    if holder.date_to and holder.date_to < last:
        changes['date_to'] = False
    if changes:
        holder.write(changes)
    expect('resignation approval route', True, requests._approval_seed_default(company))
    resolved, _label = holders.resolve(company, role, [''], last)
    expect('HR for the requested last day', [office.uid], resolved._members().ids)

    reason = 'I am moving to another city.' if SCREEN == 'en' else 'Tôi chuyển đến thành phố khác.'
    # Match the employee portal's own filing path. Both reviewers act with
    # their normal accounts and must hold the actual open approval step.
    form = ensure(requests.with_user(user).sudo(), dict(employee_id=an.id),
                  company_id=company.id, requested_lwd=last, reason_text=reason, notice_days=notice, source='portal',
                  departure_reason_id=db.ref('hr.departure_resigned').id)
    if form.state == 'draft':
        form.action_submit()
    if form.state == 'submitted':
        review = form.with_user(manager.user_id)
        expect('Minh holds the manager step', manager.user_id.id, review._chain_my_seat().acting_user_id.id)
        review.action_manager_approve()
    # The form's button flags depend on state, but also read the current
    # user. Read afresh after switching from the manager to the HR officer.
    db.invalidate_all()
    pending = office['pb.resignation'].browse(form.id)
    pending.check_access('write')
    route = pending._chain_open_request()
    seat = pending._chain_my_seat()
    expect('Hoa holds the active HR step', (company.id, 'pending', 'lifecycle', office.uid, office.uid),
           (route.company_id.id, route.state, route.current_step_key, seat.user_id.id, seat.acting_user_id.id))
    expect('HR decision', ('manager_ok', True, reason, last, False, False),
           (pending.state, pending.can_hr_approve, pending.reason_text, pending.requested_lwd,
            pending.approved_lwd, bool(pending.case_id)))
    return dict(leaver=an.id, leaver_user=user.id, contract=contract.id,
                resignation=form.id, last_day=str(last), lifecycle_holder=holder.id,
                approval=route.id, hr_seat=seat.id)


def n4_pay(db, people, office, today):
    company = db.company
    staff = [people[key] for key in ('lan', 'mai', 'minh')]
    if not people['mai'].user_id:
        people['mai'].user_id = login_for(db, 'mai', 'Mai Le')
    if not people['mai'].work_email:
        people['mai'].work_email = 'mai@sunrise.example'
    for emp in staff:
        expect('practice recipient', emp.user_id.login, emp.work_email)
        expect('practice address', True, emp.work_email in {
            'lan@sunrise.example', 'mai@sunrise.example', 'minh@sunrise.example'})
        # The bank preview reads the employee record even when only emailing
        # slips. Use invented accounts once and never print the private values.
        bank = {}
        if not emp.vietnam_bank_account_number:
            bank['vietnam_bank_account_number'] = '000' + str(100_000_000 + secrets.randbelow(900_000_000))
        if not emp.vietnam_bank_account_name:
            bank['vietnam_bank_account_name'] = emp.name
        if not emp.vietnam_bank_name:
            bank['vietnam_bank_name'] = 'Vietcombank'
        if bank:
            emp.write(bank)
        # Keep the private fallback off the badge shown on the time screen.
        if not db['pb.payslip.delivery.batch']._resolve_password(emp):
            emp.identification_id = secrets.token_hex(8)
    run = find(db['hr.payslip.run'], pb_prepared_uid=office.uid, date_start=today.replace(day=1))
    expect('practice slips', sorted(emp.id for emp in staff), sorted(s.employee_id.id for s in run.slip_ids))
    for slip in run.slip_ids:
        expect('practice slip', ('HV office', company.id), (slip.note, slip.company_id.id))
        if slip.state == 'draft':
            slip.write({'state': 'done'})
        expect('finished slip', 'done', slip.state)
    if run.state == 'draft':
        run._pb_chain_ctx().write({'state': 'done'})
    db['pb.payslip.delivery.batch']._approval_seed_default(company)
    data = office['pb.pay.delivery'].get_delivery_data(run.id)
    validation = data['validation']
    expect('bank preview', (3, 0), (validation['eligible'], validation['excluded_count']))
    delivery, counts = data['delivery'], data['recipients']
    expect('ready to send', (True, False, True, 3, 0, 0),
           (data['run']['approved'], delivery['exists'], delivery['fast_lane'],
            counts['count'], counts['no_email_count'], counts['held_count']))
    contract = find(db['hr.contract'], employee_id=people['lan'].id, name='HV Sales contract')
    expect('current contract', ('open', 18_000_000), (contract.state, contract.wage))
    builder = office['pb.pay.builder']
    if not builder.change_open(contract.id)['fast']:
        db['biz.approval.seed'].set_no_approval_needed(company, 'jobchange')
    opened = builder.change_open(contract.id)
    expect('change from next month', (True, str((today.replace(day=1) + 31 * DAY).replace(day=1))),
           (opened['fast'], opened['date']))
    preview = builder.work_out('change', {'contract_id': contract.id}, {'wage': 19_000_000})
    expect('monthly wage preview', ('ok', 18_000_000, 19_000_000),
           (preview['state'], preview['head']['was'], preview['head']['monthly']))
    return dict(run=run.id, slips=sorted(run.slip_ids.ids), contract=contract.id, mai_user=people['mai'].user_id.id)


def n4_time(db, people, office, today):
    start = monday(today) - WEEK
    lan, minh = people['lan'], people['minh']
    if lan.parent_id != people['hoa']:
        expect('original manager', minh.id, lan.parent_id.id)
        lan.parent_id = people['hoa']
    requests = db['hr.overtime.request']
    requests._approval_seed_default(db.company)
    reason = 'Finish the stock count' if SCREEN == 'en' else 'Kiểm kê hàng cuối ngày'
    ot = ensure(requests.with_user(lan.user_id).sudo(), dict(employee_id=lan.id, date=start + 2 * DAY),
                planned_hours=2, overtime_type='weekday', reason=reason)
    if ot.state == 'draft':
        ot.action_submit()
    route = ot._ot_open_request()
    expect('waiting for overtime approval', ('submitted', True, reason), (ot.state, bool(route), ot.reason))
    seats = route.seat_ids.filtered(lambda s: s.status == 'open' and s.step_id.status == 'active')
    expect('Hoa can decide the waiting overtime', ('pending', True),
           (route.state, office.uid in seats.acting_user_id.ids))
    queue = office['pb.ot.desk'].get_queue_page(filters={'status': ['submitted']})
    expect('two hours ready to approve', [(ot.id, True, 2, [])],
           [(r['id'], r['can_act'], r['split']['approved'], r['issues']) for r in queue['rows']])
    friday = start + 4 * DAY
    punch = find(db['hr.attendance'], employee_id=minh.id, check_in=utc(friday, 13), pb_entry_source='import')
    if punch.check_out:
        expect('practice afternoon', utc(friday, 17), punch.check_out)
        punch.check_out = False
    week = office['pb.attendance.flow'].get_control_data(str(start), str(start + 6 * DAY))
    expect('missing clock-out', [(str(friday), 780, 1020, True)],
           [(x['date'], x['known_in_min'], x['shift_end_min'], x['can_fix_now']) for x in week['exceptions']
            if x['employee_id'] == minh.id and x['kind'] == 'missing_checkout'])
    template = practice_shift(db)
    next_week = monday(today) + WEEK
    shifts = db['hr.shift.planning']
    domain = [('company_id', '=', db.company.id), ('date', '>=', next_week), ('date', '<', next_week + WEEK)]
    # Remove only the phone example's marked shifts on this private copy.
    old = shifts.search(domain + [('employee_id', '=', lan.id), ('note', '=', 'HV'),
                                  ('shift_template_id', '=', template.id)])
    if old:
        old.action_cancel()
        old.action_reset_draft()
        old.unlink()
    expect('empty next week', 0, shifts.search_count(domain))
    office['hr.shift.planning.grid'].get_grid_data(str(next_week))
    return dict(overtime=ot.id, approval=route.id, missing_punch=punch.id, friday=str(friday),
                shift_template=template.id, next_week=str(next_week))


def seed_n4(db, today, variant):
    expect('office snapshot', True, OFFICE and SCREEN in ('en', 'vi') and variant in ('main', 'exit'))
    servers = db['ir.mail_server'].search([('active', '=', True)])
    if servers:
        servers.write({'active': False})
    expect('outgoing servers', 0, db['ir.mail_server'].search_count([('active', '=', True)]))
    people = {key: find(db['hr.employee'], name=name, company_id=db.company.id)
              for key, (name, title) in PEOPLE.items()}
    expect('practice staff', True, all(people.values()))
    hoa = people['hoa'].user_id
    expect('practice officer', ('hoa@sunrise.example', db.company.ids, LANGUAGE),
           (hoa.login, hoa.company_ids.ids, hoa.lang))
    group = 'pb_lifecycle.group_lifecycle_manager' if variant == 'exit' else 'om_hr_payroll.group_hr_payroll_manager'
    if db.ref(group) not in hoa.group_ids:
        hoa.write({'group_ids': [Command.link(db.ref(group).id)]})
    office = portal_session(db, people['hoa'])
    expect('no administration rights', False, office.user.has_group('base.group_system'))
    result = dict(variant=variant, today=str(today), company=db.company.id, officer=hoa.id,
                  employees={k: e.id for k, e in people.items()})
    if variant == 'exit':
        result.update(n4_exit(db, people, office, today))
    else:
        result.update(n4_pay(db, people, office, today))
        result.update(n4_time(db, people, office, today))
    return result


def b1_route(db, hoa, variant):
    # Keep the preparer and the approver independent. This practice company
    # uses one decision, so both sides fit on screen in under two minutes.
    company = db.company
    bao = find(db['res.users'], login='payroll_mgr@sunrise.example')
    expect('independent reviewer', ('Bao Do', company.ids, False),
           (bao.name, bao.company_ids.ids, bao.id == hoa.id))
    # Applying a person-to-scheme proposal requires formula manager rights.
    level = 'manager' if variant == 'main' else 'user'
    access = db.ref('pb_hr_payroll_formula.group_formula_' + level)
    if access not in bao.group_ids:
        bao.write({'group_ids': [Command.link(access.id)]})
    if bao.lang != LANGUAGE:
        bao.lang = LANGUAGE
    credentials = dict(type='password', login=bao.login, password=os.environ['HV_PASSWORD'])
    try:
        bao.with_user(bao)._check_credentials(credentials, {'interactive': True})
    except AccessDenied:
        bao.with_context(no_reset_password=True).write({'password': os.environ['HV_PASSWORD']})
    process = db['biz.approval.process']._by_key('payrun')
    binding = find(db['biz.approval.binding'], company_id=company.id, process_id=process.id,
                   scope_key='', active=True)
    workflow = binding.workflow_id
    expect('practice pay route', 'follow', binding.mode)
    current = workflow.published_version_id
    steps = current.definition['steps']
    if len(steps) != 1:
        expect('original route', ['payroll_mgr', 'hr_lead', 'finance'],
               [step['who']['role'] for step in steps])
        expect('no unfinished route', False, bool(workflow.draft_version_id))
        draft = workflow.action_new_draft()
        title = 'Duyệt lương' if SCREEN == 'vi' else 'Payroll approval'
        draft.definition = dict(current.definition, steps=[dict(steps[0], kind='approve', title=title)])
        engine = db['biz.approval.engine'].with_user(workflow.owner_user_id).sudo()
        checks = engine.validate_for_publish(draft.id)
        expect('practice route errors', [], checks['errors'])
        engine.publish(draft.id, draft.draft_revision, None, 'Sunrise practice run',
                       [w['code'] for w in checks['warnings']])
    current = workflow.published_version_id
    expect('one pay decision', [('approve', 'payroll_mgr')],
           [(s['kind'], s['who']['role']) for s in current.definition['steps']])
    return dict(reviewer=bao.id, route=current.id)


def b1_ledgers(db, office, people, run, scheme, previous):
    if 'pb.tenancy' in db:
        params = db['ir.config_parameter']
        features = json.loads(params.get_param('pb_tenancy.features') or '{}')
        for key in ('retro_proration', 'fullfinal'):
            if not db['pb.tenancy'].feature_state(key)[0]:
                features[key] = True
                params.set_param('pb_tenancy.features', json.dumps(features))
            expect(key, True, office['pb.tenancy'].feature_state(key)[0])
    basic = find(db['hr.formula.rule'], config_id=scheme.id, code='BASIC')
    common = dict(formula_config_id=scheme.id, component_id=basic.id)
    retro = ensure(db['hr.payroll.retro.adjustment'],
                   dict(common, employee_id=previous.employee_id.id, period_from=previous.date_from),
                   period_to=previous.date_to, change_effective_date=previous.date_from,
                   original_payslip_id=previous.id, contract_id=previous.contract_id.id,
                   old_amount=17_500_000, new_amount=18_000_000, delta_amount=500_000, state='draft')
    start, end = run.date_start, run.date_end
    days = end.day
    part = ensure(db['hr.payroll.proration.line'],
                  dict(common, employee_id=people['mai'].id, date_from=start),
                  date_to=end, effective_date=start + 10 * DAY, period_days=days,
                  old_days=10, new_days=days - 10, old_amount=0, new_amount=18_000_000,
                  prorated_amount=round(18_000_000 * (days - 10) / days), state='draft')
    # Use a separate former employee. Nobody in the three-person run is leaving.
    an = ensure(db['hr.employee'], dict(company_id=db.company.id, name='An Bui'),
                department_id=people['lan'].department_id.id, work_email='an@sunrise.example',
                date_version=previous.date_from, tz=TZ)
    final = ensure(db['hr.full.final.settlement'], dict(company_id=db.company.id, employee_id=an.id,
                   settlement_date=previous.date_to), name='An Bui · ' + str(previous.date_to),
                   source='manual', date_from=previous.date_from, date_to=previous.date_to,
                   formula_config_id=scheme.id, computed_values_json=json.dumps(
                       {'BASIC': 9_000_000, 'PHONE': 300_000, 'PIT': 100_000}))
    expect('final pay', (9_300_000, 100_000, 9_200_000),
           (final.total_earnings, final.total_deductions, final.net_payable))
    for model, record in [('pb.retro', retro), ('pb.proration', part), ('pb.fullfinal', final)]:
        expect(model, record.employee_id.name, office[model].get_detail(record.id)['title'])
    return dict(leaver=an.id, settlement=final.id, retro=retro.id, proration=part.id)


def b1_approve(db, record, hoa, reviewers):
    # Read the assignment from the fresh request, then decide as each named
    # reviewer with their own rights. Never use the setup account to decide.
    record.invalidate_recordset(['approval_request_id', 'approval_state'])
    request = record.approval_request_id
    expect('practice submitter', hoa.id, request.submitter_uid.id)
    expect('different reviewers', len(reviewers), len(set(reviewers)))
    excluded = {hoa.id, *(request.maker_uids or []), *(request.subject_uids or [])}
    expect('independent approval', True, excluded.isdisjoint(reviewers))
    for uid in reviewers:
        request.invalidate_recordset()
        step = request.step_ids.filtered(lambda s: s.status == 'active')
        seats = step.seat_ids.filtered(lambda s: s.status == 'open')
        expect('assigned reviewer ' + (request.block_reason or ''), [uid], seats.acting_user_id.ids)
        reviewer = db(user=uid, su=False)
        reviewer['biz.approval.engine'].decide(
            request.id, step.key, 'approve', 'Sunrise', request.lock_revision)
    request.invalidate_recordset()
    expect('approval applied ' + (request.block_reason or ''), 'applied', request.state)
    record.invalidate_recordset()
    return request.id


def b1_build_draft(db, source, key, name):
    scheme = source.copy(dict(key, name=name, state='draft'))
    expect('new draft', ('draft', False), (scheme.state, scheme.id == source.id))
    expect('original monthly columns', sorted(code for code, *_ in LINES), sorted(scheme.rule_ids.mapped('code')))
    inputs = {}
    for seq, (code, label, vi, band, role) in enumerate([
            ('INCENTV', 'Bonus', 'Thưởng', 'ALW', 'earning'),
            ('LOAN', 'Loan repayment', 'Trả nợ vay', 'DED', 'deduction')], 20):
        category = find(db['hr.salary.rule.category'], company_id=db.company.id, code=band, note='HV')
        label = vi if SCREEN == 'vi' else label
        rule = ensure(db['hr.salary.rule'], dict(company_id=db.company.id, code=code, note='HV'),
                      name=label, category_id=category.id, sequence=seq)
        inputs[code] = db['hr.formula.rule'].create(dict(
            config_id=scheme.id, code=code, sequence=seq, name=label, column_type='input',
            data_source='manual', category_id=category.id, salary_rule_id=rule.id,
            net_role=role, appears_on_payslip=True))
    # Use the same setting as Loans before submitting the draft. Awards
    # resolves its configured input by code, independently of Loans.
    expect('draft repayment item', True,
           db['pb.loans'].set_loan_item(scheme.id, inputs['LOAN'].id)['ok'])
    expect('resolved loan item', inputs['LOAN'], scheme._pb_loan_rule())
    feed = db['pb.oneoff.feed']
    expect('resolved bonus item', inputs['INCENTV'], feed._code_rule(scheme, feed._incentive_code()))
    for code, sign, item in [('GROSS', '+', 'INCENTV'), ('NET', '-', 'LOAN')]:
        row = find(db['hr.formula.rule'], config_id=scheme.id, code=code)
        row.excel_formula += sign + inputs[item].column_letter + '5'
    scheme.action_validate()
    expect('monthly formula validation', 'validated', scheme.state)
    return scheme


def b1_scheme(db, office, source, bao):
    # A branch merge only transfers changed values, not added columns.
    # Build a separate monthly scheme on a draft copy and submit it through
    # the company's existing scheme approval route. Never edit the original.
    key = dict(company_id=db.company.id, code='HV_SUNRISE_B1')
    scheme = find(db['hr.formula.config'], **key)
    if scheme:
        expect('approved monthly scheme', 'active', scheme.state)
        proposal = find(db['pb.scheme.proposal'], config_id=scheme.id, kind='activate', state='applied')
        expect('approved monthly terms', scheme._content_hash(), proposal.sealed_hash)
        return scheme, proposal.id

    name = 'Lương tháng và thưởng Sunrise' if SCREEN == 'vi' else 'Sunrise monthly pay and bonuses'
    scheme = b1_build_draft(db, source, key, name)
    # Check the actual pay calculation before proposing activation. The sample
    # slip is in memory only. No award or repayment enters the recording run.
    sample = db['hr.payslip'].new({'formula_config_id': scheme.id})
    for bonus, loan, net in [(0, 0, 16_718_500), (500_000, 0, 17_218_500), (0, 1_000_000, 15_718_500)]:
        amounts, _log = sample._evaluate_rules_with_dependencies(
            scheme.rule_ids, dict(BASIC=18_000_000, INCENTV=bonus, LOAN=loan))
        expect('monthly pay with bonus and repayment', (18_000_000, GROSS + bonus, net),
               (amounts['BASIC'], amounts['GROSS'], amounts['NET']))

    # The published steps are scheme owner, payroll manager and director.
    # An and Vy already belong to the practice company. The final signer
    # must have permission to activate the scheme in their own right.
    signers = []
    for role_key, login, group in [
            ('scheme_owner', 'hr_lead', 'group_formula_user'),
            ('director', 'finance', 'group_formula_manager')]:
        user = find(db['res.users'], login=login + '@sunrise.example')
        expect(role_key, db.company.ids, user.company_ids.ids)
        access = db.ref('pb_hr_payroll_formula.' + group)
        if access not in user.group_ids:
            user.write({'group_ids': [Command.link(access.id)]})
        role = find(db['biz.approval.role'], key=role_key)
        values = dict(user_id=user.id, backup_user_id=False)
        if role.is_pool:
            values['pool_user_ids'] = [Command.set(user.ids)]
        seat = ensure(db['biz.approval.responsibility'], dict(
            company_id=db.company.id, role_id=role.id, scope_key='', active=True),
            scope_label=db.company.name, **values)
        if seat.user_id != user or seat.backup_user_id or (role.is_pool and seat.pool_user_ids != user):
            seat.write(values)
        signers.append(user.id)
    candidate = office['hr.formula.config'].browse(scheme.id)
    proposal = office['pb.scheme.proposal'].propose(
        candidate, 'activate', note=name, diff=[{'code': r.code} for r in scheme.rule_ids],
        tests={'verdict': True, 'summary': 'BASIC · INCENTV · LOAN'})
    proposal.action_submit()
    b1_approve(db, db['pb.scheme.proposal'].browse(proposal.id), office.user, [signers[0], bao, signers[1]])
    expect('scheme applied', ('applied', 'active'), (proposal.state, scheme.state))
    return scheme, proposal.id


def b1_check_draft(run, source):
    expect('unsubmitted practice run', ('draft', False), (run.state, bool(run.approval_request_id)))
    expect('unlocked monthly slips', True, all(
        s.state == 'draft' and s.formula_config_id == source and s.date_from == run.date_start
        and s.date_to == run.date_end for s in run.slip_ids))


def b1_inputs(db, office, run, scheme, reviewer):
    source = run.pb_formula_config_id
    b1_check_draft(run, source)
    values = {'BASIC': 18_000_000}
    if scheme.code == 'HV_SUNRISE_B1':
        values.update(LOAN=0, INCENTV=0)
    if source != scheme:
        expect('original practice scheme', 'HV_SUNRISE_VN', source.code)
        for emp in run.slip_ids.employee_id:
            assignment = find(db['pb.person.scheme'], employee_id=emp.id, config_id=source.id,
                              date_from=run.date_start, note='HV')
            expect('current monthly assignment', True, bool(assignment))
        staff = run.slip_ids.employee_id
        answer = office['pb.scheme.board'].person_set(
            staff.ids, scheme.id, date_from=str(run.date_start), note='HV')
        expect('monthly assignment ' + answer.get('message', ''), True, answer['ok'])
        if answer.get('pending'):
            change = db['pb.schememap.proposal'].browse(answer['proposal_id'])
            b1_approve(db, change, office.user, [reviewer])
        else:
            expect('monthly assignment applied', True, answer.get('applied'))
        db.flush_all()
        db['hr.employee']._pb_recompute_paid_by(employee_ids=staff.ids)
        expect('monthly scheme for all three', [scheme.id] * 3, [e.pb_paid_by_id.id for e in staff])
        run.pb_formula_config_id = scheme
    for slip in run.slip_ids:
        data = dict(formula_config_id=scheme.id, calculation_method='formula',
                    formula_input_values=json.dumps(values))
        if (slip.formula_config_id != scheme or slip.calculation_method != 'formula'
                or slip.formula_input_values != data['formula_input_values']):
            slip.write(data)
    b1_check_draft(run, scheme)


def b1_retire_original(db, office, source, scheme, bao):
    # Loans checks every active scheme, even one that nobody uses any more.
    # Retire only the replaced practice scheme through its normal approval.
    expect('replaced Sunrise scheme', ('HV_SUNRISE_VN', 'HV_SUNRISE_B1', db.company.id),
           (source.code, scheme.code, source.company_id.id))
    if source.state == 'active':
        proposal = office['pb.scheme.proposal'].propose(
            source.with_env(office), 'archive', note=scheme.name)
        proposal.action_submit()
        owner = find(db['res.users'], login='hr_lead@sunrise.example')
        director = find(db['res.users'], login='finance@sunrise.example')
        b1_approve(db, db['pb.scheme.proposal'].browse(proposal.id), office.user,
                   [owner.id, bao, director.id])
    expect('retired practice scheme', ('archived', False), (source.state, source.active))
    retired = find(db['pb.scheme.proposal'], config_id=source.id, kind='archive', state='applied')
    expect('original monthly terms preserved', source._content_hash(), retired.sealed_hash)
    return retired.id


def b1_previous_lines():
    # Both months use the same signed payslip lines. The formula engine's
    # intermediate deduction inputs are positive and are not line totals.
    return [(code, name, band, amount - 500_000 if code in ('BASIC', 'GROSS', 'NET') else amount)
            for code, name, band, amount in LINES]


def b1_previous(db, run, scheme, employee):
    # Minh has no prior phone slip. Calculate a separate comparison draft
    # from his previous salary, leaving all completed history untouched.
    end = run.date_start - DAY
    start = end.replace(day=1)
    slips = db['hr.payslip']
    key = dict(employee_id=employee.id, company_id=db.company.id, date_from=start, date_to=end)
    previous = find(slips, **key)
    if not previous:
        current = run.slip_ids.filtered(lambda s: s.employee_id == employee)
        extra = {'journal_id': current.journal_id.id} if 'journal_id' in slips._fields else {}
        values = dict(BASIC=17_500_000, INCENTV=0, LOAN=0)
        previous = slips.create(dict(key, **extra, name=employee.name + ' · ' + start.strftime('%Y-%m'),
                                     contract_id=current.contract_id.id, note='HV B1', formula_config_id=scheme.id,
                                     calculation_method='formula', formula_input_values=json.dumps(values)))
        expect('new comparison draft', 'draft', previous.state)
        pay_lines(db, previous, employee, current.contract_id, b1_previous_lines())
    expect('prior comparison', ('HV B1', 'draft', scheme.id, False),
           (previous.note, previous.state, previous.formula_config_id.id, bool(previous.payslip_run_id)))
    return previous


def b1_bank(db, office, run, reviewer):
    if run.state == 'draft':
        b1_inputs(db, office, run, run.pb_formula_config_id, reviewer)
        for emp in run.slip_ids.employee_id:
            bank = {}
            if not emp.vietnam_bank_account_number:
                bank['vietnam_bank_account_number'] = '000' + str(100_000_000 + secrets.randbelow(900_000_000))
            if not emp.vietnam_bank_account_name:
                bank['vietnam_bank_account_name'] = emp.name
            if not emp.vietnam_bank_name:
                bank['vietnam_bank_name'] = 'Vietcombank'
            if bank:
                emp.write(bank)
        office['hr.payslip.run'].browse(run.id).action_approval_submit()
        b1_approve(db, run, office.user, [reviewer])
    expect('approved run', ('done', 'applied', office.uid),
           (run.state, run.approval_request_id.state, run.approval_request_id.submitter_uid.id))
    expect('approved slips', ['done'] * 3, run.slip_ids.mapped('state'))
    binding = db['biz.approval.seed'].set_no_approval_needed(db.company, 'bankfile')
    data = office['pb.pay.delivery'].get_delivery_data(run.id)
    expect('ready bank file', (True, False, True, 3, 0),
           (data['run']['approved'], data['bank_file']['exists'], data['bank_file']['fast_lane'],
            data['validation']['eligible'], data['validation']['excluded_count']))
    expect('bank layout', True, any(b['key'] == 'vietcombank' for b in data['banks']))
    expect('bank total', 50_155_500, data['run']['bank_ready_net'])
    return dict(bank_route=binding.id, approval=run.approval_request_id.id)


def seed_b1(db, today, variant):
    expect('B1 copy', True, OFFICE and SCREEN in ('en', 'vi') and variant in ('main', 'bank'))
    company = db.company
    servers = db['ir.mail_server'].search([('active', '=', True)])
    if servers:
        servers.write({'active': False})
    expect('outgoing servers', 0, db['ir.mail_server'].search_count([('active', '=', True)]))
    people = {key: find(db['hr.employee'], name=name, company_id=company.id)
              for key, (name, title) in PEOPLE.items()}
    expect('practice staff', True, all(people.values()))
    hoa = people['hoa'].user_id
    expect('practice officer', ('hoa@sunrise.example', company.ids, LANGUAGE),
           (hoa.login, hoa.company_ids.ids, hoa.lang))
    roles = ['om_hr_payroll.group_hr_payroll_manager']
    if variant == 'main':
        roles += ['pb_hr_payroll_formula.group_formula_manager', 'pb_comp_ben.group_comp_head']
    for role in roles:
        if db.ref(role) not in hoa.group_ids:
            hoa.write({'group_ids': [Command.link(db.ref(role).id)]})
    office = portal_session(db, people['hoa'])
    expect('no administration rights', False, office.user.has_group('base.group_system'))
    run = find(db['hr.payslip.run'], pb_prepared_uid=hoa.id, date_start=today.replace(day=1))
    source = find(db['hr.formula.config'].with_context(active_test=False),
                  company_id=company.id, code='HV_SUNRISE_VN')
    replaced = variant == 'main' and run.pb_formula_config_id.code == 'HV_SUNRISE_B1'
    expect('original office scheme', 'archived' if replaced else 'active', source.state)
    scheme = run.pb_formula_config_id
    expect('practice scheme', (company.id, True), (scheme.company_id.id, scheme == source or (
        variant == 'main' and scheme.code == 'HV_SUNRISE_B1')))
    expect('Sunrise slips', sorted(people[k].id for k in ('lan', 'mai', 'minh')),
           sorted(s.employee_id.id for s in run.slip_ids))
    expect('only practice slips', True, all(s.company_id == company and s.note == 'HV office' for s in run.slip_ids))
    result = dict(variant=variant, today=str(today), company=company.id, officer=hoa.id,
                  employees={k: e.id for k, e in people.items()}, run=run.id,
                  slips=sorted(run.slip_ids.ids), scheme=scheme.id)
    seed_service = db['biz.approval.seed']
    if variant == 'main' or run.state != 'done':
        b1_check_draft(run, scheme)
    result.update(b1_route(db, hoa, variant))
    params = db['ir.config_parameter']
    for key, value in [('incentive_code', 'INCENTV'), ('letter_send', '0'), ('finance_pack', '0')]:
        if params.get_param('pb_comp_ben.' + key) != value:
            params.set_param('pb_comp_ben.' + key, value)
    if variant == 'bank':
        result.update(b1_bank(db, office, run, result['reviewer']))
        return result
    reviewer = db(user=result['reviewer'], su=False, context=dict(office.context, lang=LANGUAGE))
    expect('reviewer sees the run', True, any(row['id'] == run.id for row in
           reviewer['pb.payruns'].get_board_page(lane='draft')['lanes']['draft']['rows']))
    original_terms = source._content_hash()
    scheme, proposal = b1_scheme(db, office, source, result['reviewer'])
    expect('original monthly terms', original_terms, source._content_hash())
    b1_inputs(db, office, run, scheme, result['reviewer'])
    result['retirement'] = b1_retire_original(db, office, source, scheme, result['reviewer'])
    result.update(scheme=scheme.id, proposal=proposal, inputs={
        code: find(db['hr.formula.rule'], config_id=scheme.id, code=code).id for code in ('INCENTV', 'LOAN')})
    db['hr.payroll.import.batch']._approval_seed_default(company)
    office_run = office['hr.payslip.run'].browse(run.id)
    office_run._approval_validate()
    preview = office['pb.payruns']._screen_route_preview(office_run)
    expect('route error', None, preview['error'])
    expect('only Bao can decide', [result['reviewer']],
           [p['user_id'] for step in preview['steps'] if step['included'] for p in step['people'] if p['active']])
    # The dialog previews the first run before the officer can make a choice.
    awards = office['pb.incentives']
    expect('first award run', [run.id], [r['id'] for r in awards._open_runs()[:1]])
    initial = awards.preview_queue(run.id)
    expect('first award preview', (True, 'INCENTV'), (initial['code_ok'], initial['code']))
    setup = office['pb.loans']._setup()['schemes']
    expect('practice loan item', [(scheme.id, result['inputs']['LOAN'])],
           [(r['id'], r['rule_id']) for r in setup])
    for process in ('awards', 'loan'):
        result[process + '_route'] = seed_service.set_no_approval_needed(company, process).id
    for key, emp in enumerate((people['lan'], people['mai'], people['minh']), 1):
        if emp.barcode != f'SUN0{key}':
            emp.barcode = f'SUN0{key}'
    prior = b1_previous(db, run, scheme, people['minh'])
    grid = office['pb.payrun.results'].get_grid(run.id, {'with_variance': True})
    row = next(r for r in grid['rows'] if r['employee_id'] == prior.employee_id.id)
    expect('comparison', (3, 500_000, 500_000, 50_155_500),
           (grid['row_count'], row['deltas']['BASIC'], row['deltas']['NET'], grid['totals']['NET']))
    for code in ('GROSS', 'SIEMP', 'HIEMP', 'UIEMP', 'PIT'):
        expect('comparison ' + code, 500_000 if code == 'GROSS' else 0, row['deltas'][code])
    result.update(b1_ledgers(db, office, people, run, scheme, prior))
    expect('input scheme', True, any(row['id'] == scheme.id for row in office['pb.import.wizard'].get_defaults()['configs']))
    return dict(result, previous=prior.id)


def b2_clocks(db, office, people, today):
    # A disconnected practice terminal. A resend can be queued, never delivered.
    first = monday(today) - 2 * WEEK
    device = ensure(db['pb.clock.device'], dict(company_id=db.company.id, serial='HV-204'),
                    name='Sunrise', location='Gate 1' if SCREEN == 'en' else 'Cổng 1',
                    tz=TZ, kind='terminal', state='allowed', allowed_at=utc(first, 6),
                    first_seen_at=utc(first, 7), last_seen_at=utc(first, 17),
                    last_punch_at=utc(first, 17), history_from=first)
    expect('practice terminal', (True, TZ, first), (device._listening(), device.tz, device.history_from))
    mai, minh = people['mai'], people['minh']
    if not minh.pb_clock_code:
        minh.pb_clock_code = '8042'
    expect('known and unknown clock numbers', ('8042', False), (minh.pb_clock_code, bool(mai.pb_clock_code)))
    punches = []
    for hour, direction in [(8, 'in'), (17, 'out')]:
        punch = ensure(db['pb.clock.punch'], dict(device_id=device.id, user_code='7316',
                       punch_local=datetime.combine(first, time(hour))), source='adms',
                       direction=direction, state='unmatched', received_at=utc(first, hour))
        expect('unassigned punch', ('unmatched', False), (punch.state, bool(punch.employee_id)))
        punches.append(punch.id)
    lens = office['pb.clock.lens'].get_lens()
    expect('two unmatched taps', [('7316', 2, False)],
           [(r['code'], r['punches'], bool(r['suggestion'])) for r in lens['unknown']['rows']])
    expect('resend is available', (True, [(device.id, True, False)]),
           (lens['can_manage'], [(d['id'], d['listening'], bool(d.get('command')))
                                 for d in lens['devices'] if d['id'] == device.id]))
    flow = office['pb.attendance.flow']
    expect('punch file mode', ['days', 'punches'], [m['key'] for m in flow.import_modes()])
    day = first + DAY
    sample = ''.join(f'     8042\t{day} {hour}:00:00\t{direction}\t1\t0\t0\n'
                     for hour, direction in [('08', 0), ('17', 1)])
    preview = flow.import_parse(base64.b64encode(sample.encode()).decode(), 'attlog.dat', 'punches')['preview']
    expect('upload preview', (2, 1, 0, 0), tuple(preview[k] for k in ('new', 'people', 'unknown_count', 'bad')))
    return dict(device=device.id, unmatched=punches, last_contact=str(first), upload_day=str(day))


def b2_requests(db, office, people):
    lan = people['lan']
    sick = find(db['hr.leave.type'], company_id=db.company.id, pb_policy_code='HV-sick')
    session = portal_session(db, lan)
    leaves = session['hr.leave'].sudo()
    first = find(leaves, employee_id=lan.id, holiday_status_id=sick.id, name=SAMPLE['medical'])
    expect('office request', 'confirm', first.state)
    day = first.request_date_from + WEEK
    note = 'Follow-up visit' if SCREEN == 'en' else 'Tái khám'
    second = find(leaves, employee_id=lan.id, holiday_status_id=sick.id, name=note)
    if not second:
        result = session['pb.ess.workforce'].apply_leave(sick.id, str(day), str(day), note=note, period_from='full')
        second = leaves.browse(result['id'])
    expect('second day', (day, 'confirm', 1), (second.request_date_from, second.state, second.number_of_days))
    approvals = []
    for leave in (first, second):
        leave.invalidate_recordset(['approval_request_id'])
        request = leave._leave_open_request()
        expect('one waiting approval', 1, len(request))
        expect('can approve together', (True, ''), office['pb.approval.inbox']._can_bulk(request.with_env(office).sudo()))
        approvals.append(request.id)
    # The separate overtime request goes to Minh, never back to its preparer.
    manager = people['minh'].user_id
    # The existing portal supervisor qualifies through active direct reports.
    # Do not grant an office login for this demonstration.
    expect('line manager', (manager.id, True),
           (lan.parent_id.user_id.id, manager._can_hold_approval_seat(db.company)))
    return dict(leave=[first.id, second.id], approvals=approvals, manager=manager.id)


def seed_b2(db, today, variant):
    expect('Time copy', True, OFFICE and SCREEN in ('en', 'vi') and variant == 'main')
    company = db.company
    expect('practice company', COMPANY, company.name)
    servers = db['ir.mail_server']
    servers.search([('active', '=', True)]).write({'active': False})
    expect('outgoing servers', 0, servers.search_count([('active', '=', True)]))
    if 'pb_workforce_workspace_enabled' in company._fields and company.pb_workforce_workspace_enabled:
        company.pb_workforce_workspace_enabled = False
    people = {k: find(db['hr.employee'], company_id=company.id, name=name) for k, (name, _) in PEOPLE.items()}
    expect('practice staff', True, all(people.values()))
    office = portal_session(db, people['hoa'])
    hoa = office.user
    expect('office login', ('hoa@sunrise.example', company.ids, LANGUAGE, False),
           (hoa.login, hoa.company_ids.ids, hoa.lang, hoa.has_group('base.group_system')))
    start = monday(today) - WEEK
    days = [str(start + i * DAY) for i in range(7)]
    close = office['pb.close']
    data = close.get_close_data(week_start=days[0])
    expect('complete office week', (15, 120), (data['stats']['clean'], data['handoff']['regular']))
    if not data['all_locked']:
        expect('ready to lock', (True, 0), (data['can_lock'], data['stats']['days_locked']))
        expect('locked dates', days, close.lock_days(days)['locked'])
    expect('sealed week', True, close.get_close_data(week_start=days[0])['all_locked'])
    binding = db['biz.approval.seed'].set_no_approval_needed(company, 'unlock')
    template = practice_shift(db)
    ids = []
    for person in ('lan', 'minh'):
        shift = ensure(db['hr.shift.planning'], dict(company_id=company.id, employee_id=people[person].id,
                       date=today, shift_template_id=template.id, note='HV'),
                       start_datetime=utc(today, 8), end_datetime=utc(today, 17))
        if shift.state == 'draft':
            shift.action_publish()
        expect('today shift', 'published', shift.state)
        ids.append(shift.id)
    late = ensure(db['hr.attendance'], dict(employee_id=people['lan'].id,
                  check_in=utc(today, 8) + timedelta(minutes=30)), check_out=utc(today, 12), pb_entry_source='import')
    board = office['pb.today'].get_today_data()
    expect('same practice day', str(today), board['day'])
    rows = {row['id']: row for row in board['rows']}
    expect('late and not started', (True, 'not_started'),
           (rows[people['lan'].id]['is_late'], rows[people['minh'].id]['state']))
    office['pb.shift.patterns']._require_maker()
    result = dict(variant=variant, today=str(today), company=company.id, officer=hoa.id,
                  employees={key: emp.id for key, emp in people.items()}, locked=days,
                  unlock_route=binding.id, shifts=ids, late=late.id, template=template.id)
    result.update(b2_requests(db, office, people))
    result.update(b2_clocks(db, office, people, today))
    return result


def b3_probation(db, office, mai, end):
    if mai.trial_date_end != end:
        mai.trial_date_end = end
    if mai.pb_probation_state != 'in_probation':
        mai._pb_set_probation_state('in_probation')
    policy = ensure(db['pb.probation.policy'], dict(name='Sales', company_id=db.company.id),
                    sequence=-100, hr_reviewer_id=office.uid)
    expect('reviewer', office.uid, policy.hr_reviewer_id.id)
    review = ensure(db['pb.probation.review'], dict(employee_id=mai.id, kind='probation',
                    trial_end=end, company_id=db.company.id), policy_id=policy.id,
                    state='verdict', pb_manager_quality='3', pb_manager_culture='3',
                    pb_manager_adaptability='3', pb_manager_initiative='3')
    if review.pb_gate == 'manager':
        review._ensure_one_on_one()
        review.one_on_one_checkin_id.sudo().write({'state': 'done'})
        review.action_verdict('pass',
            strengths='Liên hệ lại với khách hàng đúng hẹn.' if SCREEN == 'vi' else 'Follows up with customers on time.',
            improvements='Ghi lại từng cuộc gọi ngay trong ngày.' if SCREEN == 'vi' else 'Record each call the same day.')
    data = office['pb.probation'].get_person(mai.id)
    expect('HR decision due', (review.id, str(end), 'hr', False, 'pass'),
           (data['row']['review_id'], data['row']['trial_end'], data['sop']['gate'],
            data['sop']['leadership'], data['sop']['proposal']['verdict']))
    return review.id


def b3_joining(db, office, first_day):
    # One existing invitation for the arrival instructions. The other
    # invitation is created on camera. Neither has an email address.
    board = office['pb.joining.board']
    rows = db['pb.joining'].search([('company_id', '=', db.company.id)])
    if not rows:
        board.invite(dict(name='An Bui', phone='0000000102', first_day=str(first_day),
                          payroll_country='VN', lang=LANGUAGE,
                          job_title='Trợ lý kinh doanh' if SCREEN == 'vi' else 'Sales assistant'))
        rows = db['pb.joining'].search([('company_id', '=', db.company.id)])
    expect('only practice invitation', ['An Bui'], rows.mapped('name'))
    data = board.get_one(rows.id)
    expect('manual invitation', (True, 'invited', str(first_day), 'pass_on', '', False),
           (data['can_manage'], data['state'], data['first_day'], data['link']['mode'],
            data['link']['sent_at'], bool(rows.email)))
    return rows.id


def seed_b3(db, today, variant):
    expect('People copy', True, OFFICE and SCREEN in ('en', 'vi') and variant == 'main')
    company = db.company
    expect('practice company', COMPANY, company.name)
    servers = db['ir.mail_server']
    servers.search([('active', '=', True)]).write({'active': False})
    expect('outgoing servers', 0, servers.search_count([('active', '=', True)]))
    params = db['ir.config_parameter']
    for key in ('pb_contract_lifecycle.contract_mail', 'pb_probation.probation_mail', 'pb_hiring.candidate_mail'):
        params.set_param(key, '0')
        expect('mail off', '0', params.get_param(key))
    staff = db['hr.employee'].search([('company_id', '=', company.id)])
    expect('practice staff only', sorted(name for name, _ in PEOPLE.values()), sorted(staff.mapped('name')))
    people = {k: find(db['hr.employee'], company_id=company.id, name=name) for k, (name, _) in PEOPLE.items()}
    lan, mai, hoa = people['lan'], people['mai'], people['hoa'].user_id
    expect('practice officer', ('hoa@sunrise.example', company.ids, LANGUAGE),
           (hoa.login, hoa.company_ids.ids, hoa.lang))
    for group in ('hr.group_hr_manager', 'pb_lifecycle.group_lifecycle_manager'):
        if db.ref(group) not in hoa.group_ids:
            hoa.write({'group_ids': [Command.link(db.ref(group).id)]})
    office = portal_session(db, people['hoa'])
    expect('no administration rights', False, office.user.has_group('base.group_system'))
    for emp, code, number in ((lan, 'SUN031', '4101'), (mai, 'SUN032', '4102')):
        if not emp.barcode:
            emp.barcode = code
        expect('update row', (code, people['minh'].id, False),
               (emp.barcode, emp.parent_id.id, emp.work_phone == number))
    # Only the disposable copy accepts these two practice changes directly.
    company.pb_records_sheet_details_now = True
    routes = {key: db['biz.approval.seed'].set_no_approval_needed(company, key).id
              for key in ('records', 'jobchange')}
    expect('People actions', (True, True, True, True, True),
           (office['pb.updates.desk']._gate()._may_write('hr.employee'),
            office['pb.job.change.board']._can(), office['pb.orgchart']._may_write(),
            office['pb.contractlife']._can_write(), office['pb.probation']._can_write()))
    contract = find(db['hr.contract'], employee_id=lan.id, name='HV Sales contract')
    if not contract.date_end:
        contract.date_end = today + 2 * WEEK
    expect('expiring contract', ('open', today + 2 * WEEK), (contract.state, contract.date_end))
    decision = db['pb.contract.review'].open_for(contract)
    expect('visible review', decision.id, office['pb.contractlife'].get_contract(contract.id)['review_id'])
    profile = office['pb.people'].get_employee_360(lan.id)['profile']
    expect('payroll warning', (contract.id, False), (profile['contract']['id'], bool(profile['statutory']['bank'])))
    docs = office['pb.people'].get_employee_documents(mai.id)
    expect('empty CV section', (1, 0), (sum(c['code'] == 'RESUME' for c in docs['categories']),
           sum(d['category_code'] == 'RESUME' for d in docs['documents'])))
    return dict(variant=variant, today=str(today), company=company.id, officer=office.uid,
                employees={key: emp.id for key, emp in people.items()}, routes=routes,
                contract=contract.id, decision=decision.id, end=str(contract.date_end),
                probation=b3_probation(db, office, mai, today + WEEK),
                joining=b3_joining(db, office, monday(today) + WEEK))


# Practice-only guards and fixtures for the Hiring board, role studio and joining panel.
def b4_offline(db):
    expect('Hiring database', 'hv_demo', db.cr.dbname)
    expect('practice company', COMPANY, db.company.name)
    servers = db['ir.mail_server']
    servers.search([('active', '=', True)]).write({'active': False})
    expect('mail servers', 0, servers.search_count([('active', '=', True)]))
    params = db['ir.config_parameter']
    for name in ('platform_mail', 'candidate_mail', 'notify_mail', 'offer_mail', 'closure_mail',
                 'referral_auto', 'referral_mail', 'referral_announce', 'phone_auto_mail', 'signoff_advisory'):
        key = 'pb_hiring.' + name
        params.set_param(key, '0')
        expect('practice switch ' + name, '0', params.get_param(key))
    company = [('company_id', '=', db.company.id)]
    db['pb.hiring.connection'].search(company + [('enabled', '=', True)]).write({'enabled': False})
    db['pb.hiring.automation.rule'].search(company).write({'active': False})
    expect('outside services', 0, db['pb.hiring.connection'].search_count(company + [('enabled', '=', True)]))


def b4_offer(db, req, person, start, signed):
    # Local practice letters only. Never contact a signing service or fetch a template.
    if not req.selected_applicant_id:
        req.selected_applicant_id = person
    expect('chosen candidate', person.id, req.selected_applicant_id.id)
    offer = db['pb.hiring.offer'].draft_for(req.id, {'start_date': start})
    if offer.state == 'draft':
        offer.action_add_line(dict(name={'en': 'Basic pay', 'vi': 'Lương cơ bản',
                                         'id': 'Gaji pokok'}[SCREEN],
                                   kind='earning', amount=18_000_000, period='monthly'))
        page = Image.new('RGB', (640, 840), 'white')
        draw = ImageDraw.Draw(page)
        draw.multiline_text((48, 70), 'DEMO Sunrise Trading\n\n' + person.partner_name +
                            '\nHanoi\n18,000,000 VND / month\n' + str(start) +
                            ('\n\nSigned practice copy' if signed else '\n\nPractice offer'), fill='black')
        data = io.BytesIO()
        page.save(data, format='PDF')
        letter = db['ir.attachment'].create(dict(name='Sunrise.pdf', res_model=offer._name, res_id=offer.id,
                                                 datas=base64.b64encode(data.getvalue()), mimetype='application/pdf'))
        offer.write(dict(attachment_id=letter.id, state='accepted' if signed else 'hr_ok'))
        if signed:
            offer.action_record_signed(filename='Sunrise.pdf', content=data.getvalue(),
                                       mimetype='application/pdf', signed_on=start - DAY)
    expect('practice offer', (person.id, start, 'signed' if signed else 'hr_ok', 'VND', 18_000_000, True),
           (offer.applicant_id.id, offer.start_date, offer.state, offer.currency_id.name,
            offer.monthly_total, bool(offer.attachment_id)))
    return offer.id


def b4_feedback(db, req, person, manager, today):
    # Insert the historical meeting without scheduling a calendar event or sending invites.
    model = db['pb.hiring.interview']
    past = utc(monday(today) - WEEK, 10)
    meeting = find(model, applicant_id=person.id, requisition_id=req.id)
    if not meeting:
        # Creation requires a future time. Age the fixture before asking for opinions.
        meeting = model.create(dict(applicant_id=person.id, requisition_id=req.id, company_id=db.company.id,
                                    recruiter_id=req.recruiter_id.id, start=utc(today + WEEK, 10),
                                    panel_employee_ids=[Command.set(manager.ids)], location='Hanoi'))
        meeting.write({'start': past, 'feedback_due_at': past + DAY})
        meeting._mint_feedback()
    feedback = meeting.feedback_ids
    feedback.ensure_one()
    expect('one overdue opinion', (past, manager.id, 'pending', 0, True, True),
           (meeting.start, feedback.panel_employee_id.id, feedback.state, feedback.reminder_count,
            bool(feedback._address()), feedback.due_at < utc(today, 0)))
    return feedback.id


def seed_b4(db, today, variant):
    expect('Hiring copy', True, OFFICE and SCREEN in ('en', 'vi', 'id') and variant == 'main')
    b4_offline(db)
    co = db.company
    staff = db['hr.employee'].search([('company_id', '=', co.id)])
    expect('practice staff only', sorted(name for name, _ in PEOPLE.values()), sorted(staff.mapped('name')))
    people = {k: find(db['hr.employee'], company_id=co.id, name=name) for k, (name, _) in PEOPLE.items()}
    manager, hoa = people['minh'], people['hoa'].user_id
    team = manager.department_id
    for login, user in [('hoa', hoa), ('minh', manager.user_id)]:
        expect('practice account', (login + '@sunrise.example', co.ids), (user.login, user.company_ids.ids))
        for field in ('google_calendar_rtoken', 'microsoft_calendar_rtoken'):
            if field in user._fields:
                expect('no calendar connection', False, bool(user[field]))
    # Mirror the customer Recruiter grant (pb_vendor_access/hooks.py).
    # Leave the earlier office snapshot's payroll and HR grants behind.
    # The department, not a recruiting grant, lets Minh request a hire.
    internal = db.ref('base.group_user').id
    for user, ids in [(hoa, [internal, db.ref('pb_hiring.group_hiring_user').id]),
                      (manager.user_id, [internal])]:
        if sorted(user.group_ids.ids) != sorted(ids):
            user.write({'group_ids': [Command.set(ids)]})
    if manager.user_id.lang != LANGUAGE:
        manager.user_id.lang = LANGUAGE
    if team.manager_id != manager:
        team.manager_id = manager
    recruiter, head = portal_session(db, people['hoa']), portal_session(db, manager)
    board = recruiter['pb.hiring']
    expect('recruiter', (LANGUAGE, True, True, False, True, True, True),
           (hoa.lang, board.can_open(), board._can_recruit(), recruiter.user.has_group('base.group_system'),
            recruiter.user.has_group('hr_recruitment.group_hr_recruitment_user'),
            recruiter['hr.applicant'].has_access('read'),
            recruiter['hr.applicant'].has_access('create')))
    expect('department head', (True, False, 'request', team.id, False, False),
           (head['pb.hiring'].can_open(), head['pb.hiring']._can_recruit(),
            head['pb.hiring.role.studio'].blank()['mode'], manager.department_id.id,
            head['hr.applicant'].has_access('read'), head['hr.applicant'].has_access('create')))
    expect('Vietnam office', 'VN', co.country_id.code)
    country = ensure(db['pb.hiring.country.rule'], dict(company_id=co.id, country_id=co.country_id.id),
                     recruiter_id=hoa.id)
    expect('Vietnam recruiter', hoa.id, country.recruiter_id.id)
    db['pb.hiring.channel']._ensure_for(co)
    titles = {'en': ('Sales assistant', 'Sales adviser', 'Sales coordinator'),
              'vi': ('Trợ lý kinh doanh', 'Tư vấn bán hàng', 'Điều phối viên kinh doanh'),
              'id': ('Asisten penjualan', 'Penasihat penjualan', 'Koordinator penjualan')}[SCREEN]
    roles = []
    for title in titles:
        job = ensure(db['hr.job'], dict(company_id=co.id, name=title), department_id=team.id,
                     user_id=hoa.id, manager_id=manager.id, no_of_recruitment=2, website_published=False)
        req = ensure(db['pb.hiring.requisition'], dict(company_id=co.id, title=title),
                     department_id=team.id, job_id=job.id, country_id=co.country_id.id, location='Hanoi',
                     requested_by_id=manager.id, reporting_manager_id=manager.id, recruiter_id=hoa.id,
                     headcount=2, state='open', opened_on=today - 3 * WEEK, request_state='agreed',
                     requirements={'en': 'Help customers choose products.', 'vi': 'Giúp khách hàng chọn sản phẩm.',
                                   'id': 'Bantu pelanggan memilih produk.'}[SCREEN])
        expect('open practice job', (job.id, hoa.id, 'open', 'agreed', False),
               (req.job_id.id, req.recruiter_id.id, req.state, req.request_state, job.website_published))
        roles.append(req)
    if not roles[0].jd_current_id:
        roles[0]._ensure_advert()
    candidates = {}
    for name, role, stage in [('An Bui', 0, 'screening'), ('Linh Vu', 0, 'screening'),
                              ('Nam Do', 1, 'offer'), ('Ha Vo', 2, 'offer')]:
        req = roles[role]
        email = name.split()[0].lower() + '@sunrise.example'
        app = ensure(db['hr.applicant'], dict(job_id=req.job_id.id, partner_name=name),
                     company_id=co.id, email_from=email, pb_requisition_id=req.id,
                     stage_id=db['hr.recruitment.stage']._pb_stage(stage).id)
        expect('practice application', (email, req.id), (app.email_from, app.pb_requisition_id.id))
        candidates[name] = app
    feedback = b4_feedback(db, roles[0], candidates['Linh Vu'], manager, today)
    offers = [b4_offer(db, roles[1], candidates['Nam Do'], monday(today) + 2 * WEEK, False),
              b4_offer(db, roles[2], candidates['Ha Vo'], today, True)]
    db.flush_all()
    db.invalidate_all()
    expect('only practice roles', sorted(r.id for r in roles), sorted(db['pb.hiring.requisition'].search(
        [('company_id', '=', co.id)]).ids))
    expect('only practice candidates', sorted(p.id for p in candidates.values()), sorted(
        db['hr.applicant'].with_context(active_test=False).search([('company_id', '=', co.id)]).ids))
    # Check the actual opening read for each login, in the recording language.
    for reader, can_recruit in [(board, True), (head['pb.hiring'], False)]:
        overview = reader.with_context(lang=LANGUAGE).get_board()
        expect('Hiring opening rights', (True, can_recruit, True),
               (overview['allowed'], overview['can_recruit'], overview['can_raise']))
        if can_recruit:
            expect('recruiter can see pending interview', True, any(
                row['applicant_id'] == candidates['Linh Vu'].id for row in overview['interviews']))
    expect('unpublished', False, board.get_publish_panel(roles[0].id)['on_page'])
    expect('current stage', 'screening', board.get_candidate(candidates['An Bui'].id)['stage_key'])
    expect('next stage available', 'shortlist', candidates['An Bui']._pb_next_stage().pb_key)
    expect('pending review', feedback, board.get_candidate(candidates['Linh Vu'].id)['scorecards'][0]['rows'][0]['id'])
    expect('approved offer', 'hr_ok', board.get_requisition(roles[1].id)['journey']['offer']['state'])
    expect('joining day', str(today), board.get_candidate(candidates['Ha Vo'].id)['joining']['expected'])
    return dict(variant=variant, today=str(today), company=co.id, officer=hoa.id, manager=manager.user_id.id,
                roles=[r.id for r in roles], candidates={n: a.id for n, a in candidates.items()},
                feedback=feedback, offers=offers)


def b5_dates(today):
    # The office copy uses Mon/Tue for Mai and Wednesday for the holiday.
    # Lan's Thursday in the film is separate from all the examples below.
    first = today.replace(day=1)
    tuesday = first + (1 - first.weekday()) % 7 * DAY
    friday = first + (4 - first.weekday()) % 7 * DAY
    return [tuesday, tuesday + 2 * WEEK], [friday + WEEK, friday + 3 * WEEK]


def b5_booking(today, unavailable):
    # Prefer the last complete Monday to Wednesday in the recording month.
    # The ordinary office snapshot has one holiday three weeks from now.
    first = today.replace(day=1)
    start = first + (-first.weekday() % 7) * DAY
    holiday = monday(today) + 3 * WEEK + 2 * DAY
    for week in reversed(range(5)):
        days = [start + week * WEEK + n * DAY for n in range(3)]
        if days[-1].month == today.month and holiday not in days and unavailable.isdisjoint(days):
            return days
    raise ValueError('No open three-day practice booking in this month')


def seed_b5(db, today, variant):
    expect('Leave database', 'hv_demo', db.cr.dbname)
    expect('Leave copy', True, OFFICE and SCREEN in ('en', 'vi') and variant == 'main')
    co = db.company
    expect('practice company', COMPANY, co.name)
    servers = db['ir.mail_server']
    servers.search([('active', '=', True)]).write({'active': False})
    expect('mail servers', 0, servers.search_count([('active', '=', True)]))
    staff = db['hr.employee'].search([('company_id', '=', co.id)])
    expect('practice staff only', sorted(name for name, _ in PEOPLE.values()), sorted(staff.mapped('name')))
    people = {k: find(db['hr.employee'], company_id=co.id, name=name) for k, (name, _) in PEOPLE.items()}
    lan, mai, hoa = people['lan'], people['mai'], people['hoa'].user_id
    expect('practice officer', ('hoa@sunrise.example', co.ids, LANGUAGE), (hoa.login, hoa.company_ids.ids, hoa.lang))
    for user in staff.mapped('user_id'):
        for field in ('google_calendar_rtoken', 'microsoft_calendar_rtoken'):
            if field in user._fields:
                expect('no calendar connection', False, bool(user[field]))
    groups = [db.ref(g).id for g in ('base.group_user', 'hr.group_hr_user', 'hr_holidays.group_hr_holidays_manager')]
    if sorted(hoa.group_ids.ids) != sorted(groups):
        hoa.write({'group_ids': [Command.set(groups)]})
    office = portal_session(db, people['hoa'])
    board = office['pb.timeoff']
    setup = office['pb.leave.setup']
    expect('leave administrator', (True, True, True, False),
           (setup._can_write(), office['pb.leave.policy.studio']._can_manage(),
            office['pb.holidays']._can_edit(), office.user.has_group('base.group_system')))
    expect('country of work', 'VN', board.get_scope()['default_country'])
    annual = find(db['hr.leave.type'], company_id=co.id, pb_policy_code='HV-annual')
    sick = find(db['hr.leave.type'], company_id=co.id, pb_policy_code='HV-sick')
    # Use the open-ended practice grants, including Lan's prior-year
    # opening grant. Never grant those days twice at the January boundary.
    start = today.replace(month=1, day=1)
    grants = []
    for emp, kind, days in [(lan, annual, 12), (mai, annual, 12), (people['minh'], annual, 12), (lan, sick, 30)]:
        grant = find(db['hr.leave.allocation'], employee_id=emp.id, holiday_status_id=kind.id, state='validate')
        expect('valid practice allowance', (days, True, False),
               (grant.number_of_days, bool(grant.date_from and grant.date_from <= start), grant.date_to))
        grants.append(grant.id)
    refusal = find(db['hr.leave'], employee_id=lan.id, holiday_status_id=sick.id, state='confirm')
    expect('current office snapshot', (today.replace(day=28) + 4 * DAY).replace(day=1),
           refusal.request_date_from.replace(day=1))
    request = refusal._leave_open_request()
    seats = request.seat_ids.filtered(
        lambda s: s.status == 'open' and s.step_id.status == 'active')
    expect('Hoa can decide the sick day', True, hoa.id in seats.acting_user_id.ids)
    inbox = office['pb.approval.inbox'].get_request(request.id)
    expect('assigned to Hoa in Approvals', ('pending', True), (inbox['state'], inbox['mine']))
    approved, pending = b5_dates(today)
    ids = []
    for day in approved:
        leave = ensure(db['hr.leave'].with_context(leave_fast_create=True),
                       dict(employee_id=lan.id, holiday_status_id=annual.id, request_date_from=day,
                            request_date_to=day), name='Family visit' if SCREEN == 'en' else 'Thăm gia đình')
        if leave.state != 'validate':
            leave.with_user(people['minh'].user_id).sudo().action_approve()
        expect('one approved day', ('validate', 1), (leave.state, leave.number_of_days))
        ids.append(leave.id)
    for day in pending:
        leave = find(db['hr.leave'], employee_id=mai.id, holiday_status_id=annual.id,
                     request_date_from=day, request_date_to=day)
        if not leave:
            filed = board.apply_on_behalf(mai.id, annual.id, str(day), str(day),
                                          'Family event' if SCREEN == 'en' else 'Việc gia đình')
            leave = db['hr.leave'].browse(filed['id'])
        expect('one waiting day', ('confirm', 1), (leave.state, leave.number_of_days))
        ids.append(leave.id)
    # Minh has a linked practice account for both local notifications.
    # Leave Lan's and Mai's existing examples and balances alone.
    minh = people['minh']
    expect('practice contact', ('minh@sunrise.example', True),
           (minh.user_id.login, bool(co.pbme_alerts_on)))
    month_days = {today.replace(day=1) + i * DAY for i in range(31)}
    month_days = {day for day in month_days if day.month == today.month}
    unavailable = set()
    if 'pb.wf.lock' in db:
        unavailable.update(db['pb.wf.lock']._locked_dates(co, month_days))
    if 'pb.timesheet.freeze' in db:
        frozen = db['pb.timesheet.freeze'].sudo().frozen_map([(minh.id, d) for d in month_days])
        unavailable.update(d for _, d in frozen)
    days = b5_booking(today, unavailable)
    booking = ensure(db['hr.leave'].with_context(leave_fast_create=True),
                     dict(employee_id=minh.id, holiday_status_id=annual.id,
                          request_date_from=days[0], request_date_to=days[-1]),
                     name='Family visit' if SCREEN == 'en' else 'Thăm gia đình')
    if booking.state != 'validate':
        booking.with_user(hoa).sudo().action_approve()
    expect('three approved days', ('validate', 3), (booking.state, booking.number_of_days))
    board._check_removed_days(booking, set(days))
    panel = board.get_person_panel(minh.id, annual.id)
    controls = [r['change'] for r in panel['requests'] if r['id'] == booking.id]
    expect('one editable booking', True, len(controls) == 1 and bool(controls[0] and controls[0]['can_shorten']))
    preview = board.preview_approved_change(controls[0], dict(
        action='shorten', date_from=str(days[0]), date_to=str(days[1])))
    expect('preview returns one day', (2, 1, 3), (preview['after']['amount'],
           preview['new'] - preview['old'], booking.number_of_days))
    db.flush_all()
    db.invalidate_all()
    month = today.strftime('%Y-%m')
    calendar = board.get_calendar_people(scope={'country': 'VN'}, month=month, only_off=True)
    cells = {r['employee']['id']: r['cells'] for r in calendar['rows']}
    for day, uid, state in ([(d, lan.id, 'approved') for d in approved] +
                            [(d, mai.id, 'waiting') for d in pending]):
        expect('visible calendar day', state, cells[uid][str(day)]['leave']['state'])
    change = board.get_change_form(lan.id, annual.id)
    expect('usable balance', (True, ''), (change['left'] > 1, change['refusals']['add']))
    expect('editable holiday calendar', True, bool(board.get_holiday_calendar(
        scope={'country': 'VN', 'include_calendars': True}, year=today.year)['targets']))
    paths = {p['ready_key']: p['id'] for p in setup.get_board()['paths'] if p['ready_key']}
    expect('annual leave starts with manager', paths['manager'], setup.get_kind(annual.id)['path_id'])
    expect('visible sick day', True, refusal.id in [r['id'] for r in board.get_queue_page(
        filters={'status': ['confirm', 'validate1']})['cards']])
    return dict(company_id=co.id, officer=hoa.id, today=str(today), grants=grants,
                employees={k: e.id for k, e in people.items()}, annual=annual.id, sick=sick.id,
                left=change['left'], refusal=refusal.id, approval=request.id, month=month, requests=ids,
                dates=list(map(str, approved + pending)), reviewers=paths['both'],
                booking=booking.id, booking_dates=list(map(str, days)), booking_left=preview['old'])


def seed_b6(db, today, variant):
    expect('Set-up database', 'hv_demo', db.cr.dbname)
    expect('Set-up copy', True, OFFICE and SCREEN in ('en', 'vi') and variant == 'main')
    co = db.company
    expect('practice company', COMPANY, co.name)
    # The stock image contains the English words "Your Logo". Start the
    # practice preview with its empty icon. Leave any custom logo alone.
    if co.uses_default_logo:
        co.logo = False
    servers = db['ir.mail_server']
    servers.search([('active', '=', True)]).write({'active': False})
    expect('mail servers', 0, servers.search_count([('active', '=', True)]))
    staff = db['hr.employee'].search([('company_id', '=', co.id)])
    expect('practice staff only', sorted(name for name, _ in PEOPLE.values()), sorted(staff.mapped('name')))
    for user in staff.mapped('user_id'):
        for field in ('google_calendar_rtoken', 'microsoft_calendar_rtoken'):
            if field in user._fields:
                expect('no calendar connection', False, bool(user[field]))
    employee = find(db['hr.employee'], company_id=co.id, name=PEOPLE['hoa'][0])
    hoa = employee.user_id
    expect('practice officer', ('hoa@sunrise.example', co.ids, LANGUAGE), (hoa.login, hoa.company_ids.ids, hoa.lang))
    groups = [db.ref(g).id for g in (
        'base.group_user', 'biz_access.group_access_manager', 'biz_approval_workflow.group_approval_config',
        'pb_settings.group_company_editor', 'hr_attendance.group_hr_attendance_manager',
        'pb_hr_payroll_formula.group_formula_manager', 'pb_hr_payroll_base.group_payroll_base_manager',
        'om_hr_payroll.group_hr_payroll_manager', 'pb_lifecycle.group_lifecycle_admin')]
    if sorted(hoa.group_ids.ids) != sorted(groups):
        hoa.write({'group_ids': [Command.set(groups)]})
    office = portal_session(db, employee)
    expect('practice permissions', (False, True, True, True),
           (office.user.has_group('base.group_system'), office['pb.company.profile']._may_edit(),
            office['pb.workforce.setup']._can_edit(), office['pb.formula.studio']._can_edit()))
    board = office['pb.access']
    expect('practice access manager', True, board.can_manage())
    vy = find(db['res.users'], login='finance@sunrise.example')
    expect('practice colleague', ('Vy Ho', co.ids, False),
           (vy.name, vy.company_ids.ids, vy.has_group('hr_attendance.group_hr_attendance_officer')))
    expect('visible colleague', [vy.id], [r['id'] for r in board.people('Vy Ho')])
    header = board.passport(vy.id)['header']
    expect('sign-in desk', ('staff', vy.login), (header['kind'], header['desk']['email']))
    role = office['pb.role.profile'].search([('ability_ids.technical_key', '=', 'time-attendance-work')]).filtered(
        lambda row: len(row.ability_ids) == 1)
    role.ensure_one()
    access = board.get_board()
    studio = board.studio_data('people', 'Vy Ho', 'all')
    expect('People category', True, role.id in studio['role_ids'])
    expect('People search', [vy.id], [r['id'] for r in studio['people']])
    expect('can lend the team role', True, role.id in [r['id'] for r in access['mine']])
    expect('empty Delegation tab', [], [r['id'] for r in access['delegations'] if r['id'] in studio['delegation_ids']])

    # Never key a fixture on the recording day. Each take starts from this
    # same snapshot, including after the calendar turns over.
    login = 'linh.dao@sunrise.example'
    reviewer = ensure(db['res.users'].with_context(no_reset_password=True), dict(login=login),
                      name='Linh Dao', email=login, company_id=co.id, company_ids=[Command.set(co.ids)],
                      group_ids=[Command.set([db.ref(g).id for g in (
                          'base.group_user', 'pb_hr_payroll_base.group_payroll_base_officer',
                          'om_hr_payroll.group_hr_payroll_user')])])
    expect('practice reviewer', ('Linh Dao', co.ids), (reviewer.name, reviewer.company_ids.ids))
    matrix = office['pb.approval.matrix']
    candidates = matrix.user_options('Linh Dao', process_key='payrun')
    expect('eligible pay reviewer', [reviewer.id], [r['id'] for r in candidates if r['eligible']])
    routes = [r['workflow_id'] for area in matrix.get_matrix(False)['areas']
              for r in area['rows'] if r['process_key'] == 'payrun' and r['workflow_id']]
    expect('pay run route', 1, len(routes))
    scheme = find(db['hr.formula.config'], company_id=co.id, code='HV_SUNRISE_VN')
    expect('practice pay scheme', ('VN', 'active'), (scheme.country_code, scheme.state))
    # BASIC is a pay input. Identify its employee separately, at the end of
    # the practice columns so existing formula references stay unchanged.
    identity = ensure(db['hr.formula.rule'], dict(config_id=scheme.id, code='EMPKEY'),
                      name='Mã nhân viên' if SCREEN == 'vi' else 'Employee code',
                      column_type='input', data_source='manual', column_role='identity',
                      column_role_source='user', is_text_component=True, value_kind='identifier',
                      appears_on_payslip=False)
    expect('employee code', ('identity', 'identifier', False),
           (identity.column_role, identity.value_kind, identity.appears_on_payslip))
    problems = office['pb.formula.studio'].get_problems(scheme.id)
    expect('practice configuration checked', True, problems['ok'])
    expect('practice configuration errors', 0, problems['counts']['error'])
    office['pb.statutory.wizard']._require_manager()
    for model in ('pb.statutory.proposal', 'vietnam.insurance.policy'):
        expect(model, True, model in office)

    title = 'Sunrise · ' + ('Thư chào mừng' if SCREEN == 'vi' else 'Welcome letter')
    letters = db['pb.letter.template']
    studio = office['pb.doc.studio'].with_context(lang=LANGUAGE, tracking_disable=True)
    letter = find(letters, name=title, letter_type='custom', company_id=False)
    if not letter:
        letter = letters.browse(studio.create_blank('other', title)['id'])
        letter.pbds_main_lang = LANGUAGE
    expect('welcome letter', True, '${employee_name}' in studio.open(letter.id)['body'])
    layouts = office['pb.bank.layout.studio'].get_board()['layouts']
    csv = [row for row in layouts if row['shipped'] and row['key'] == 'generic']
    expect('practice layout', ['csv'], [row['file_type'] for row in csv])
    return dict(company_id=co.id, officer=hoa.id, colleague=vy.id, role=role.id,
                reviewer=reviewer.id, route=routes[0], scheme=scheme.id, identity=identity.id, letter=letter.id,
                layout=csv[0]['id'], access_route=board._roles_route_live(), today=str(today))


def b7_inbox(db, office, people, today):
    """Create genuine submissions. Never set a decision or a bulk permission."""
    from reportlab.pdfgen import canvas

    co = db.company
    lan, minh = people['lan'], people['minh']
    if minh.parent_id != people['hoa']:
        minh.parent_id = people['hoa']
    if lan.expense_manager_id.id != office.uid:
        lan.expense_manager_id = office.uid
    trips = portal_session(db, minh)['pb.business.trip'].sudo()
    requests = []

    def waiting(record, bulk):
        record.invalidate_recordset()
        request = record.approval_request_id.with_env(office).sudo()
        request.ensure_one()
        box = office['pb.approval.inbox']
        card = box.get_request(request.id)
        expect('waiting for Hoa', ('pending', True, bulk),
               (card['state'], card['mine'], box._can_bulk(request)[0]))
        requests.append(request.id)

    for week, city in enumerate(('Hue', 'Hanoi'), start=2):
        start = monday(today) + week * WEEK
        trip = ensure(trips, dict(employee_id=minh.id, destination_city=city, company_id=co.id),
                      destination_country_id=co.country_id.id, date_from=start, date_to=start + DAY,
                      purpose='Meet the sales team' if SCREEN == 'en' else 'Gặp nhóm kinh doanh')
        if trip.state == 'draft':
            trip.action_submit()
        waiting(trip, True)

    product = ensure(db['product.product'], dict(default_code='HV7TAXI', company_id=co.id),
                     name='Taxi', can_be_expensed=True, standard_price=0.0)
    expenses = portal_session(db, lan)['pb.me.expense']
    claim = find(db['pb.expense.claim'], company_id=co.id, employee_id=lan.id)
    if not claim:
        # Use a recent, unmistakable day even in the first week of a month.
        taxi_day = today if today.day > 12 else today.replace(day=1) - DAY
        buffer = io.BytesIO()
        receipt = canvas.Canvas(buffer, invariant=1)
        receipt.drawString(55, 760, 'Sunrise Taxi   /   Lan Nguyen   /   ' + str(taxi_day))
        receipt.drawString(55, 730, 'VND 150,000')
        receipt.save()
        claim = expenses.new_claim(lan, ('taxi.pdf', buffer.getvalue(), 'application/pdf'),
                                   150000, product.id, taxi_day, 'Taxi')
    if claim.state == 'draft':
        claim = expenses.send(claim)
    waiting(claim, False)
    return requests


def b7_history(office, lan):
    # The employee vault already watches job_title on hr.version. Make
    # the edit as Hoa, then read it through the same console as the film.
    def events():
        page = office['pb.audit.console'].get_stream({'text': lan.name})
        return [r['key'] for r in page['rows'] if r['old'] == 'Sales representative'
                and r['new'] == 'Senior sales representative' and r['actor']['name'] == 'Hoa Pham'
                and r['employee'] and r['employee']['name'] == lan.name]

    ids = events()
    if not ids:
        employee = lan.with_env(office)
        expect('original job title', 'Sales representative', employee.job_title)
        employee.write({'job_title': 'Senior sales representative'})
        office.flush_all()
        ids = events()
    expect('position history', (1, 'Senior sales representative'), (len(ids), lan.job_title))
    return ids[0]


def b7_presentation(db, people):
    # Report cards and My reports show real write times. Keep the true dates
    # and make the order unambiguous in each disposable practice copy.
    # Both languages in both copies: the running app keeps the formats it read
    # from the first copy, also after the next take restores the other one.
    for code in ('en_US', 'vi_VN'):
        language = find(db['res.lang'], code=code)
        if language.date_format != '%Y-%m-%d':
            language.date_format = '%Y-%m-%d'
    operations = ensure(db['hr.department'], dict(company_id=db.company.id, name='Operations'))
    translate_name(operations, 'Vận hành', 'Operasional')
    if people['mai'].department_id != operations:
        people['mai'].department_id = operations
    expect('two departments', True, people['lan'].department_id != people['mai'].department_id)
    # The same invented sunrise mark as the company guide, entirely in memory.
    image = Image.new('RGB', (160, 160), '#17375c')
    pen = ImageDraw.Draw(image)
    pen.pieslice((30, 40, 130, 140), 180, 360, fill='#ffc55e')
    pen.rectangle((22, 98, 138, 105), fill='#ffc55e')
    pen.rectangle((42, 113, 118, 118), fill='#ffc55e')
    buf = io.BytesIO()
    image.save(buf, 'PNG')
    logo = base64.b64encode(buf.getvalue())
    if db.company.with_context(bin_size=False).logo != logo:
        db.company.logo = logo
    expect('report logo', True, bool(db['pb.payai.report.engine']._brand().get('logo_png_b64')))


def seed_b7(db, today, variant):
    expect('Across areas database', 'hv_demo', db.cr.dbname)
    expect('Across areas copy', True, OFFICE and SCREEN in ('en', 'vi') and variant == 'main')
    co = db.company
    expect('practice company', COMPANY, co.name)
    staff = db['hr.employee'].search([('company_id', '=', co.id)])
    expect('practice staff only', sorted(name for name, _ in PEOPLE.values()), sorted(staff.mapped('name')))
    people = {k: find(db['hr.employee'], company_id=co.id, name=name) for k, (name, _) in PEOPLE.items()}
    for key, emp in people.items():
        login = key + '@sunrise.example'
        expect('practice recipient', True, emp.work_email in (False, login))
        if emp.user_id:
            expect('practice login', (login, co.ids), (emp.user_id.login, emp.user_id.company_ids.ids))
            expect('practice address', True, emp.user_id.email in (False, login))
    servers = db['ir.mail_server']
    servers.search([('active', '=', True)]).write({'active': False})
    expect('mail servers', 0, servers.search_count([('active', '=', True)]))
    # The chat also checks other companies when this one has no connection.
    db['payroll.ai.config'].search([('is_active', '=', True)]).write({'is_active': False})
    expect('no chat connection', False, bool(db['payroll.ai.config'].get_active_config()))
    signoff = db['ir.config_parameter'].get_param('pb_hr_comm.signoff', '0')
    expect('practice wall publishes directly', False, str(signoff).strip().lower() in ('1', 'true', 'yes', 'on'))
    hoa = people['hoa'].user_id
    expect('practice officer', ('hoa@sunrise.example', LANGUAGE), (hoa.login, hoa.lang))
    groups = [db.ref(g).id for g in ('om_hr_payroll.group_hr_payroll_manager',
              'pb_hr_govt.group_pb_hr_govt_user', 'pb_payroll_ai_insights.group_payai_user',
              'pb_hr_comm.group_comm_user')]
    extra = sorted(set(groups) - set(hoa.group_ids.ids))
    if extra:
        hoa.write({'group_ids': [Command.link(g) for g in extra]})
    office = portal_session(db, people['hoa'])
    expect('ordinary officer', False, office.user.has_group('base.group_system'))
    expect('no report provider', False, bool(office['pb.payai.report.planner']._provider()))
    b7_presentation(db, people)
    catalogue = office['pb.payai.report.engine'].catalogue_for_asker()
    for question in ('Report on headcount by department', 'Báo cáo số nhân viên theo phòng ban'):
        expect('local report question', True, office['pb.payai.report'].rpc_is_report(question))
        plan, method, _ = office['pb.payai.report.planner'].plan_for(question, catalogue, today)
        expect('built with local rules', (True, 'rules'), (bool(plan), method))
    expect('can build reports', True, office['pb.report.builder'].can_open())
    expect('can reply', True, office['pb.ask.hr']._can_act())
    office['pb.filing.flow']._require_officer()
    for model in ('pb.filing.proposal', 'pb.business.trip', 'pb.expense.claim'):
        db[model]._approval_seed_default(co)
    run = find(db['hr.payslip.run'], pb_prepared_uid=hoa.id, date_start=today.replace(day=1))
    expect('current practice run', 3, office['pb.payrun.results'].get_grid(run.id, {})['row_count'])
    lan = people['lan']
    ticket = ensure(portal_session(db, lan)['pb.ask.hr.ticket'].sudo(),
                    dict(company_id=co.id, employee_id=lan.id, category='equipment'), user_id=hoa.id,
                    name='Where can I collect my staff card?' if SCREEN == 'en' else 'Tôi nhận thẻ nhân viên ở đâu?',
                    description='<p>I will be at the office on Monday.</p>' if SCREEN == 'en'
                    else '<p>Thứ Hai tôi sẽ đến văn phòng.</p>')
    requests = b7_inbox(db, office, people, today)
    return dict(batch='b7', screen=SCREEN, today=str(today), run=run.id, ticket=ticket.id,
                requests=requests, event=b7_history(office, lan))


def seed(shell):
    expect('practice database', 'hv_demo', shell.cr.dbname)
    if not os.environ.get('HV_PASSWORD', '').strip():
        raise ValueError('The practice login secret is missing or empty')
    # Check the actual connection, including Unix sockets, before any writes.
    shell.cr.execute("SELECT inet_server_addr() IS NULL OR inet_server_addr() IN ('127.0.0.1', '::1')")
    expect('local database connection', True, shell.cr.fetchone()[0])
    for model, module in [('pb.ask.hr.ticket', 'pb_ask_hr'), ('pb.policy.document', 'pb_me_payai')]:
        if model not in shell:
            raise ValueError(f'Enable {module} on the local hv_demo copy before seeding')
    variant = os.environ.get('HV_N4')
    batch = os.environ.get('HV_B1')
    time_batch = os.environ.get('HV_B2')
    people_batch = os.environ.get('HV_B3')
    hiring_batch = os.environ.get('HV_B4')
    leave_batch = os.environ.get('HV_B5')
    setup_batch = os.environ.get('HV_B6')
    across_batch = os.environ.get('HV_B7')
    if sum(map(bool, (batch, variant, time_batch, people_batch, hiring_batch, leave_batch, setup_batch, across_batch))) > 1:
        raise ValueError('Choose one practice batch')
    if variant or batch or time_batch or people_batch or hiring_batch or leave_batch or setup_batch or across_batch:
        shell.cr.execute('SELECT inet_server_port()')
        expect('private practice port', 5544, shell.cr.fetchone()[0])
    today = datetime.now(ZONE).date()
    context = dict(tz=TZ, lang='en_US', tracking_disable=True, mail_notify_force_send=False)
    admin = shell(su=True, context=context)
    company = practice_company(admin)
    enable_languages(admin)
    app_name = brand_recording_site(admin)
    db = admin(context=dict(context, allowed_company_ids=company.ids))
    if across_batch:
        return seed_b7(db, today, across_batch)
    if setup_batch:
        return seed_b6(db, today, setup_batch)
    if leave_batch:
        return seed_b5(db, today, leave_batch)
    if hiring_batch:
        return seed_b4(db, today, hiring_batch)
    if people_batch:
        return seed_b3(db, today, people_batch)
    if time_batch:
        return seed_b2(db, today, time_batch)
    if batch:
        return seed_b1(db, today, batch)
    if variant:
        return seed_n4(db, today, variant)
    people = employees(db, today)
    lan = people['lan']
    if OFFICE:
        reviewers = office_roles(db, people['hoa'].user_id)
    types = seed_leave(db, people, today)
    ticket_id, doc_id = seed_answers(db, people)
    seed_pay(db, lan, today)
    if OFFICE:
        return seed_office(db, people, types, today, reviewers)
    shifts, attendances, missing = seed_time(db, lan, today)
    db.flush_all()
    db.invalidate_all()
    session = portal_session(db, lan)
    lan = session['hr.employee'].sudo().browse(lan.id)
    for lang, name in [('vi_VN', 'Kinh doanh'), ('id_ID', 'Penjualan')]:
        expect(lang + ' department', name, lan.department_id.with_context(lang=lang).name)
    waiting_id = check_leave(session, lan, types, today)
    check_answers(session, lan, ticket_id, doc_id)
    check_calendar(session, lan, people['mai'], today)
    payslips = check_pay(session, today)
    check_time(session, lan, today, missing)
    return dict(company_id=company.id, employees={k: e.id for k, e in people.items()},
                waiting_leave=waiting_id, holiday=str(monday(today) + 3 * WEEK + 2 * DAY),
                hr_ticket=ticket_id, handbook=doc_id, app_name=app_name,
                leave_types={k: t.id for k, t in types.items()}, payslips=payslips,
                shifts=shifts, attendances=attendances, missing_day=str(missing), today=str(today))


try:
    summary = json.dumps(dict(seed(env), screen=SCREEN), sort_keys=True)
    env.cr.commit()
except Exception as error:
    env.cr.rollback()
    reason = str(error) or type(error).__name__
    secret = os.environ.get('HV_PASSWORD')
    if secret and secret in reason:
        reason = reason.replace(secret, '[redacted]')
        print('HV SEED FAILED:', reason, flush=True)
        raise RuntimeError(reason) from None
    print('HV SEED FAILED:', reason, flush=True)
    raise
print('HV SEED OK', summary, flush=True)
