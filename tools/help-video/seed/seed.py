"""Build the local help-video baseline in one shell transaction.

Source references abbreviate addon/models/file.py as addon/file.py.
The common id field is in odoo/orm/fields_misc.py:89-114.
"""

import base64
import io
import json
import os
from datetime import datetime, time, timedelta
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlsplit

import pytz
from PIL import Image, ImageDraw, ImageFont
from odoo.fields import Command
from odoo.exceptions import AccessDenied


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
LINES = (
    ('BASIC', 'Basic salary', 'BASIC', 18_000_000),
    ('LUNCH', 'Lunch allowance', 'ALW', 730_000),
    ('PHONE', 'Phone allowance', 'ALW', 300_000),
    ('SIEMP', 'Social insurance', 'DED', -1_440_000),
    ('HIEMP', 'Health insurance', 'DED', -270_000),
    ('UIEMP', 'Unemployment insurance', 'DED', -180_000),
    ('PIT', 'Personal income tax', 'DED', -421_500),
    ('NET', 'Net', 'NET', 16_718_500),
)
CATEGORIES = {'BASIC': 'Basic salary', 'ALW': 'Allowances', 'DED': 'Deductions', 'NET': 'Net'}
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
    # time_hub._person_week counts today too (time_hub.py:416-419).
    # Record a full, closed demo day even for recordings before 17:00.
    missing = past[-1]
    punches = [d for d in shifts if d <= today and d != missing]
    return shifts, punches, missing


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


# base/res_users.py:163-165,216-234,245-258,312-374, res_partner.py:185,219-223,
# res_groups.py:10 and pb_me_portal/ess_landing.py:64-93.
# base/security/base_groups.xml:42,78, hr/security/hr_security.xml:10,
# hr_holidays/security/hr_holidays_security.xml:14, auth_signup/res_users.py:270-279.
def login_for(db, key, name):
    login = key + '@sunrise.example'
    groups = (['base.group_user', 'hr.group_hr_user', 'hr_holidays.group_hr_holidays_user']
              if key == 'hoa' else ['base.group_portal'])
    ids = [db.ref(xmlid).id for xmlid in groups]
    users = db['res.users']
    user = find(users.with_context(active_test=False), login=login).with_env(db)
    if not user:
        values = dict(login=login, name=name, email=login, lang='en_US', tz=TZ,
                      company_id=db.company.id, company_ids=[Command.set(db.company.ids)],
                      group_ids=[Command.set(ids)])
        user = users.with_context(no_reset_password=True).create(dict(values, password=os.environ['HV_PASSWORD']))
    else:
        expect(f'{key} companies', db.company.ids, user.company_ids.ids)
        expect(f'{key} identity', (name, True), (user.name, user.active))
        # Verify through the normal user API so reruns do not rotate a matching secret.
        credentials = dict(type='password', login=login, password=os.environ['HV_PASSWORD'])
        try:
            user.with_user(user)._check_credentials(credentials, {'interactive': True})
        except AccessDenied:
            user.write({'password': os.environ['HV_PASSWORD']})
    # A recording in another language saves that language (and the browser's time zone) on the login; put both back.
    if (user.lang, user.tz) != ('en_US', TZ):
        user.write({'lang': 'en_US', 'tz': TZ})
    expect(f'{key} login settings', (login, 'en_US', TZ, db.company.id, db.company.ids),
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


# hr_holidays/hr_leave_type.py:34,44-49,73-112, hr_leave_allocation.py:20,58-82,119,899,
# hr_leave.py:69,127-164,176,212-213,923-964,1188-1212,1276-1301.
# pb_timeoff/rize_policy.py:22-23,1066-1070 and hr_leave_approval.py:44,136-147,
# 346-351,656-672,836-859,896-924. biz_approval_workflow/process.py:57,241,
# binding.py:20-46.
def seed_leave(db, people, today):
    company = db.company
    types = {}
    for key, names in LEAVE_NAMES.items():
        kind = ensure(
            db['hr.leave.type'], dict(company_id=company.id, pb_policy_code='HV-' + key),
            name=names['en_US'], pb_policy_category='annual' if key == 'annual' else 'wellness',
            requires_allocation=True, request_unit='day', leave_validation_type='manager',
            allocation_validation_type='hr', create_calendar_meeting=False)
        # Same translated field API as pb_leave_setup/leave_setup.py:787-796.
        changed = {lang: name for lang, name in names.items()
                   if kind.with_context(lang=lang).name != name}
        if changed:
            kind.update_field_translations('name', changed)
        types[key] = kind
    restrict_leave_choices(db, people, types)
    db['hr.leave']._approval_seed_default(company)
    process = db['biz.approval.process']._by_key('leave')
    bound = process and db['biz.approval.binding'].search_count([
        ('company_id', '=', company.id), ('process_id', '=', process.id), ('active', '=', True)])
    expect('active leave approval binding for ' + COMPANY, True, bool(bound))

    # Keep a single grant per person and type. ESS sums even expired grants.
    # Open-ended grants cover the next year's request without expiry warnings.
    first = today.replace(month=1, day=1)
    taken = monday(today) - 8 * WEEK
    upcoming = monday(today) + 3 * WEEK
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
    return types


# hr_contract/hr_contract.py:19,24-51,294-305 and om_hr_payroll/hr_contract.py:54-64.
# om_hr_payroll/hr_salary_rule.py:69-78,87-107,164, hr_payslip.py:30-78,145-154,
# 885-929 (lines inherit rule fields). pb_hr_payroll_formula/hr_payslip_line.py:48-55,
# pb_pay_delivery/pay_hold.py:48-53. Optional journal: om_hr_payroll_account/
# hr_payroll_account.py:31-45 and account/account_journal.py:43,95-113,172.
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
        if find(slips, **key):
            continue
        title = 'Salary slip, ' + start.strftime('%B %Y')
        slip_values = dict(key, name=title, number=title, contract_id=contract.id)
        if 'journal_id' in slips._fields:
            # The accounting addon's default searches all companies under sudo.
            journal = ensure(db['account.journal'], dict(company_id=company.id, code='HV'),
                             name='Practice salaries', type='general')
            slip_values['journal_id'] = journal.id
        slip = slips.create(slip_values)
        for sequence, (code, name, band, amount) in enumerate(LINES, start=1):
            category = ensure(db['hr.salary.rule.category'], dict(company_id=company.id, code=band,
                                                                   note='HV'), name=CATEGORIES[band])
            values = dict(name=name, sequence=sequence, category_id=category.id)
            rule = ensure(db['hr.salary.rule'], dict(company_id=company.id, code=code, note='HV'),
                          **values)
            if 'pay_role' in db['hr.payslip.line']._fields:
                values['pay_role'] = 'net' if code == 'NET' else 'deduction' if amount < 0 else 'earning'
            db['hr.payslip.line'].create(dict(
                values, slip_id=slip.id, salary_rule_id=rule.id, company_id=company.id,
                employee_id=lan.id, contract_id=contract.id, code=code, note='HV',
                quantity=1, rate=100, amount=amount))
        # Fixed sample amounts. The normal finish action starts payroll approval
        # at level1. Do not launch payroll or create pay runs for this history.
        slip.write({'state': 'done'})


# pb_hr_workforce/shift_template.py:8-46, shift_planning.py:11-28,49-59,103-109,
# pb_ess_workforce/shift_planning_ack.py:70-79,122-133,182-205.
# hr_attendance/hr_attendance.py:28,37-48, pb_attendance_flow/hr_attendance.py:28-35.
def seed_time(db, lan, today):
    dates, punches, missing = roster(today)
    template = ensure(db['hr.shift.template'], dict(company_id=db.company.id, code='HV'),
                      name='Sales', start_hour=8, end_hour=17, break_duration=1, note='HV',
                      resource_calendar_id=db.company.resource_calendar_id.id)
    shift_model = db['hr.shift.planning']
    shifts = shift_model.search([('employee_id', '=', lan.id), ('shift_template_id', '=', template.id),
                                 ('company_id', '=', db.company.id), ('note', '=', 'HV')])
    # Attendance has no note. Only retire our exact imported pairs on marked shifts.
    attendance = db['hr.attendance']
    rows = attendance.search([('employee_id', '=', lan.id)])
    previous = {(utc(s.date, 8), utc(s.date, 17)) for s in shifts}
    wanted = {(utc(d, 8), utc(d, 17)) for d in punches}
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


# pb_ess_workforce/ess_workforce.py:92-111,152-255,329-381,501-575,646-658,
# pb_time_hub/time_hub.py:410-459, pb_me_portal/controllers/portal.py:49-64,622-639,
# pb_me_portal/hr_payslip_ess.py:23-37, om_hr_payroll/pay_bands.py:168-189.
def check_portal(db, lan, types, today, missing):
    from odoo.addons.pb_me_portal.controllers import portal

    session = db(user=lan.user_id, context={
        'allowed_company_ids': [db.company.id], 'tz': TZ, 'lang': 'en_US',
    })
    workforce = session['pb.ess.workforce']
    leave = workforce.get_my_leave()
    expect('portal employee', lan.id, leave['employee']['id'])
    balances = {b['id']: (b['name'], b['allocated'], b['taken'], b['balance'], b['pending'])
                for b in leave['balances']}
    expect('balance types', sorted(t.id for t in types.values()), sorted(balances))
    for kind, expected in [('annual', ('Annual leave', 12, 3, 9, 0)),
                           ('sick', ('Sick leave', 30, 0, 30, 0))]:
        expect(kind + ' balance', expected, balances.get(types[kind].id))
    expect('Lan requests', ['validate'], [r['state'] for r in leave['requests']])
    offered = {t['id']: t['left'] for t in leave['types']}
    expect('request choices and balances', {types['annual'].id: 9, types['sick'].id: 30}, offered)
    for lang in ('en_US', 'vi_VN', 'id_ID'):
        page = leave if lang == 'en_US' else workforce.with_context(lang=lang).get_my_leave()
        wanted = {kind.id: LEAVE_NAMES[key][lang] for key, kind in types.items()}
        for section in ('types', 'balances'):
            expect(f'{lang} {section}', wanted, {row['id']: row['name'] for row in page[section]})
    # Home sums both balances, while annual_days is the separate annual figure
    # (pb_me_portal/models/pb_me_home.py:635-647).
    card = session['pb.me.home']._pbme_leave(workforce)
    expect('Home leave types, annual, total left and allocated', (2, 9, 39, 42),
           (card['types'], card['annual_days'], card['left'], card['allocated']))

    # Supply only the missing HTTP request environment to the real controller.
    with patch.object(portal, 'request', SimpleNamespace(env=session)):
        domain = portal.PbMePortal()._get_payslips_domain()
    slips = session['hr.payslip'].sudo().search(domain, order='date_to desc')
    expect('visible payslips', 3, len(slips))
    expect('pay periods', list(periods(today)), [(s.date_from, s.date_to) for s in slips])
    for slip in slips:
        expect(slip.name + ' status', ('done', False), (slip.state, getattr(slip, 'pb_pay_hold', False)))
        net = slip.line_ids.pb_net_line()
        expect(slip.name + ' net', 16_718_500, net.total if net else None)
        expect(slip.name + ' lines', [(c, n, a) for c, n, _, a in LINES],
               [(line.code, line.name, line.total) for line in slip.line_ids.sorted('sequence')])

    # Home counts every missing flag in this week (pb_me_home.py:801-806).
    # On Mondays the only gap is Friday, in the preceding week.
    days = [day for week in (monday(today) - WEEK, monday(today))
            for day in workforce.get_my_week(week.isoformat())['days']]
    flags = {d['date']: d['flags'] for d in days}
    expect('timesheet dates', 14, len(flags))
    expect('missing clock times', [str(missing)],
           [d for d, values in flags.items() if 'missing' in values])
    expect('open clock times', [], [d for d, values in flags.items() if 'open' in values])
    next_week = monday(today) + WEEK
    schedule = workforce.get_my_schedule(next_week.isoformat())['weeks'][0]
    expect('next week', [(str(next_week + i * DAY), 'published', 'pending', True) for i in range(5)],
           [(day['date'], card['state'], card['ack_state'], card['can_ack'])
            for day in schedule['days'] for card in day['shifts']])
    return slips.ids


def seed(shell):
    expect('practice database', 'hv_demo', shell.cr.dbname)
    if not os.environ.get('HV_PASSWORD', '').strip():
        raise ValueError('The practice login secret is missing or empty')
    # Check the actual connection, including Unix sockets, before any writes.
    shell.cr.execute("SELECT inet_server_addr() IS NULL OR inet_server_addr() IN ('127.0.0.1', '::1')")
    expect('local database connection', True, shell.cr.fetchone()[0])
    today = datetime.now(ZONE).date()
    context = dict(tz=TZ, lang='en_US', tracking_disable=True, mail_notify_force_send=False)
    admin = shell(su=True, context=context)
    company = practice_company(admin)
    enable_languages(admin)
    brand_recording_site(admin)
    db = admin(context=dict(context, allowed_company_ids=company.ids))
    people = employees(db, today)
    lan = people['lan']
    types = seed_leave(db, people, today)
    seed_pay(db, lan, today)
    shifts, attendances, missing = seed_time(db, lan, today)
    db.flush_all()
    db.invalidate_all()
    payslips = check_portal(db, lan, types, today, missing)
    return dict(company_id=company.id, employees={k: e.id for k, e in people.items()},
                leave_types={k: t.id for k, t in types.items()}, payslips=payslips,
                shifts=shifts, attendances=attendances, missing_day=str(missing), today=str(today))


try:
    summary = json.dumps(seed(env), sort_keys=True)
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
