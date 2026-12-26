"""Translate reviewed form answers to the same operations the settings screens use."""
from copy import deepcopy
from datetime import date
import math

from odoo.exceptions import UserError


class SettingAdapter:
    ref = ''
    action = 'pb_settings.action_pb_settings_hub'
    step = ''
    review = False
    needs_date = False

    def __init__(self, env, question):
        self.env = env
        self.question = question
        self.key = question.bank_key
        self.area = question.area_id.name

    def preview(self, payload):
        if not payload.get('rows'):
            return self.question._summary(payload)
        # The answer rail abbreviates long lists. An update must show every row.
        return '\n'.join(self.question._summary({'rows': [row]}) for row in payload['rows'])

    def validate(self, payload):
        if not (payload.get('rows') or payload.get('choice') or payload.get('logo')):
            return [self.env._('Add an answer before updating this setting.')]
        detail = self.question._next_detail(payload)
        return [detail['text']] if detail else []

    def apply(self, payload):
        records = self._save(payload)
        return {'state': 'updated', 'records': records}

    def link(self):
        context = {'pb_lens': self.ref.split('/')[0]} if self.action == SettingAdapter.action else {}
        if self.step:
            context['pb_wfs_step'] = self.step
        return {'action': self.action, 'context': context, 'label': self.label}

    def company_matches(self, name):
        if name and name.strip().casefold() != self.env.company.name.casefold():
            raise UserError(self.env._('Check the company name before saving this answer.'))

    def country(self, name):
        countries = self.env['res.country'].search(['|', ('name', '=ilike', name), ('code', '=ilike', name)])
        if len(countries) != 1:
            raise UserError(self.env._('Choose one country listed in Settings.'))
        return countries


class Company(SettingAdapter):
    action = 'pb_settings.action_pb_company_profile'
    ref = 'company'
    review = True

    @property
    def label(self):
        return self.env._('Settings › Your company')

    def _save(self, payload):
        if self.env.user.company_id != self.env.company:
            raise UserError(self.env._('Ask an administrator whose main company is this one to update its details.'))
        if self.key == 'CO-04':
            values = {'logo': payload['logo']}
        else:
            if len(payload['rows']) != 1:
                raise UserError(self.env._('Enter one company at a time.'))
            row = payload['rows'][0]
            if self.key != 'CO-01':
                self.company_matches(row.get('0'))
            keys = {'CO-01': ['name', 'vat', 'company_registry'],
                    'CO-02': [None, 'street', 'street2', 'city', None, 'zip'],
                    'CO-03': [None, 'phone', 'email', 'website']}[self.key]
            values = {k: row[str(i)].strip() for i, k in enumerate(keys) if k and row.get(str(i), '').strip()}
            if self.key == 'CO-02':
                country = self.country(row['6']) if row.get('6') else self.env.company.country_id
                if row.get('6'):
                    values['country_id'] = country.id
                if row.get('4'):
                    states = country.state_ids.filtered(lambda s: s.name.casefold() == row['4'].strip().casefold())
                    if len(states) != 1:
                        raise UserError(self.env._('Check the state or province for this country.'))
                    values['state_id'] = states.id
        self.env['pb.company.profile'].save(values)
        return [self.env.company.id]


class Section(SettingAdapter):
    @property
    def ref(self):
        return {'CO-05': 'branding', 'WF-24': 'employee_self_service',
                'WS-16': 'payai_can_act', 'AT-05': 'attendance_approvals'}[self.key]

    @property
    def label(self):
        return {'CO-05': self.env._('Settings › Branding'), 'WF-24': self.env._('Settings › Self-service'),
                'WS-16': self.env._('Settings › What PayAI can do'),
                'AT-05': self.env._('Settings › Hours for pay')}[self.key]

    review = True

    def _save(self, payload):
        choice = payload.get('choice')
        if self.key == 'CO-05':
            if len(payload['rows']) != 1:
                raise UserError(self.env._('Enter one company at a time.'))
            row = payload['rows'][0]
            keys = ['biz_debrand_brand_name', 'biz_debrand_product_name', 'biz_debrand_theme_color',
                    'biz_debrand_brand_website', 'biz_debrand_loader_logo_url']
            values = {key: row[str(i)].strip() for i, key in enumerate(keys) if row.get(str(i), '').strip()}
        elif self.key == 'WF-24':
            values = {'pb_ess_portal_clock': choice in ('clock', 'both'),
                      'pb_me_project_time_enabled': choice in ('project', 'both')}
        elif self.key == 'WS-16':
            values = {'payai_tier_look': True, 'payai_tier_prepare': choice == 'prepare', 'payai_tier_decide': False}
        else:
            values = {'pb_timesheet_payroll': choice == 'approved'}
        self.env['res.config.settings'].pb_save_section(self.ref, values, in_place=True)
        return [self.env.company.id]


class Access(SettingAdapter):
    ref = 'access'
    action = 'biz_access.action_pb_access_board'
    review = True

    @property
    def label(self):
        return self.env._('Settings › Roles')

    def validate(self, payload):
        rows = payload.get('rows') or []
        if len(rows) != 1 or rows[0].get('3') or rows[0].get('5'):
            return [self.env._('Choose one permanent role here. Use Roles for temporary cover or several people.')]
        return []

    def apply(self, payload):
        row = payload['rows'][0]
        self.company_matches(row.get('2'))
        users = self.env['res.users'].search([('company_ids', 'in', self.env.company.ids),
            ('share', '=', False), ('name', '=', row.get('0', '').strip())], limit=2)
        roles = self.env['pb.role.profile'].search([('name', '=', row.get('1', '').strip())], limit=2)
        if len(users) != 1 or users == self.env.user or users.company_ids != self.env.company or len(roles) != 1:
            raise UserError(self.env._('Choose one role and another staff member who works only for this company.'))
        result = self.env['pb.access'].grant(roles.id, users.id, row.get('4'))
        if result.get('pending'):
            if not result.get('request_id'):
                raise UserError(self.env._('Check the request in Approvals.'))
            return {'state': 'pending', 'records': [result['access_request_id']], 'request_id': result['request_id']}
        return {'state': 'updated', 'records': [users.id, roles.id]}


class Workforce(SettingAdapter):
    ref = 'workforce_workspace/setup'
    action = 'pb_workforce_setup.action_setup_studio'

    @property
    def studio(self):
        return self.env['pb.workforce.setup']

    def find_shift(self, name):
        return self.env['hr.shift.template'].search([
            ('company_id', '=', self.env.company.id), ('name', '=', name.strip())])


class Shifts(Workforce):
    step = 'shifts'

    @property
    def label(self):
        return self.env._('Workforce › Shifts')

    def preview(self, payload):
        return '\n'.join(self.env._('%(name)s, %(start)s to %(end)s, %(minutes)s minutes unpaid',
            name=r.get('name', ''), start=r.get('start', ''), end=r.get('end', ''),
            minutes=r.get('break') or '0') for r in payload.get('rows', []))

    def _save(self, payload):
        ids = []
        for row in payload['rows']:
            name = row.get('name', '').strip()
            existing = self.find_shift(name)
            vals = dict(row, break_minutes=row.get('break') or 0)
            if len(existing) > 1 or existing.id in ids:
                raise UserError(self.env._('Give each shift a different name.'))
            result = self.studio.save_shift(vals, existing.id)
            ids.append(result['id'])
        return ids


class Weeks(Workforce):
    step = 'weeks'
    review = True

    @property
    def label(self):
        return self.env._('Workforce › Working weeks')

    def _save(self, payload):
        ids = []
        for row in payload['rows']:
            name = row.get('0', '').strip()
            days = [s.strip() for s in row.get('1', '').split(',')]
            if len(days) != 7 or row.get('2'):
                raise UserError(self.env._('List seven shift names from Monday to Sunday, separated by commas. Use a dash for days off and leave the separate days off box empty.'))
            shifts = []
            for day in days:
                if day == '-':
                    shifts.append(False)
                else:
                    shift = self.find_shift(day)
                    if len(shift) != 1:
                        raise UserError(self.env._('Check each shift name against the saved shifts.'))
                    shifts.append(shift.id)
            week = self.env['pb.shift.pattern'].search([('company_id', '=', self.env.company.id), ('name', '=', name)])
            if len(week) > 1 or week.id in ids:
                raise UserError(self.env._('Give each week a different name.'))
            ids.append(self.studio.save_week({'name': name, 'weeks': [shifts]}, week.id)['id'])
        return ids


class Holidays(Workforce):
    step = 'holidays'
    review = True

    @property
    def label(self):
        return self.env._('Workforce › Holidays')

    def _save(self, payload):
        for row in payload['rows']:
            if row.get('0') and self.country(row['0']) != self.env.company.country_id:
                raise UserError(self.env._('Check the country for this holiday.'))
            kind = row.get('4', '').strip().casefold()
            kinds = {'public': 'public', 'public holiday': 'public', 'company': 'company', 'company day off': 'company'}
            if kind not in kinds:
                raise UserError(self.env._('Choose public holiday or company day off.'))
            self.studio.add_day_off(row.get('1'), row.get('3'), kinds[kind], row.get('2'))
        return [self.env.company.id]


class People(Workforce):
    review = True
    step = 'people'

    @property
    def label(self):
        return self.env._('Workforce › Who works what')

    def _save(self, payload):
        ids = []
        for row in payload['rows']:
            is_week = self.key == 'WF-04'
            name = row.get('0' if is_week else '1', '').strip()
            employee = self.env['hr.employee'].search([
                ('company_id', '=', self.env.company.id), ('name', '=', name)], limit=2)
            if len(employee) != 1 or employee.id in ids:
                raise UserError(self.env._('Choose one staff member by their full name.'))
            if is_week:
                week = self.env['pb.shift.pattern'].search([
                    ('company_id', '=', self.env.company.id), ('name', '=', row.get('1', '').strip())], limit=2)
                if len(week) != 1 or not row.get('2'):
                    raise UserError(self.env._('Choose one saved week and a start date for each person.'))
                args = (employee.ids, week.id, date.fromisoformat(row['2']).isoformat())
                preview = self.studio.assign_week_preview(*args, mode='keep')
                if preview['problems'] or preview['ends'] or preview['keep_theirs']:
                    raise UserError(self.env._('Check overlapping weeks in Workforce before making this change.'))
                self.studio.assign_week(*args, mode='keep')
            else:
                label = row.get('0', '').strip().casefold()
                groups = {v.casefold(): k for k, v in self.question._audiences().items() if k != 'all'}
                group = groups.get(label, label)
                if group not in ('manager', 'worker'):
                    raise UserError(self.env._('Choose worker or manager and enter one full name per row.'))
                self.studio.set_late_rule(employee.ids, group)
            ids.append(employee.id)
        return ids


class WorkforceMenu(Workforce):
    review = True

    @property
    def label(self):
        return self.env._('Workforce › Menu')

    def _save(self, payload):
        self.studio.set_workforce_menu(payload['choice'] == 'yes')
        return self.env.company.ids


class ShiftPolicy(Workforce):
    review = True
    step = 'rules'

    @property
    def label(self):
        return self.env._('Workforce › Late and overtime rules')

    def _changes(self, rows):
        if self.key == 'WF-06':
            lines = {}
            for row in rows:
                shift = self.find_shift(row.get('0', ''))
                if len(shift) != 1 or shift.id in lines:
                    raise UserError(self.env._('Check each shift name against the saved shifts.'))
                first, second = int(row.get('3') or 0), int(row.get('5') or 0)
                if (first < 0 or second < 0 or first + second != round(shift.break_duration * 60)
                        or (first and not row.get('2')) or (second and not row.get('4'))):
                    raise UserError(self.env._('Enter both break times and match the unpaid minutes saved for each shift.'))
                lines[shift.id] = {'shift_id': shift.id, 'touched': True, 'overtime_from': row.get('1'),
                    'break_start': row.get('2') or self.studio._hhmm(shift.start_hour),
                    'second_break_start': row.get('4'), 'second_break_minutes': second}
            return {'shifts': list(lines.values())}
        if self.key == 'WF-11':
            rates = {}
            kinds = {'workday': 'normal', 'normal': 'normal', 'rest day': 'rest_day', 'holiday': 'holiday',
                     'public holiday': 'holiday', 'ngày thường': 'normal', 'ngày nghỉ': 'rest_day',
                     'ngày lễ': 'holiday', 'hari kerja': 'normal', 'hari istirahat': 'rest_day', 'hari libur': 'holiday'}
            for row in rows:
                kind = kinds.get(row.get('0', '').strip().casefold())
                if not kind or kind in rates:
                    raise UserError(self.env._('Enter one percentage per workday, rest day or public holiday.'))
                rates[kind] = int(row.get('1', '').strip().removesuffix('%'))
            return {'rates': rates}
        if len(rows) != 1:
            raise UserError(self.env._('This rule applies to every shift. Enter one row for the whole company.'))
        row = rows[0]
        if self.key == 'WF-09':
            if row.get('0') or row.get('3'):
                raise UserError(self.env._('These hours apply to every shift. Leave shift and time zone empty.'))
            return {'clock': {'before': row.get('1'), 'after': row.get('2')}}
        enabled = row.get('0', '').strip().casefold()
        if enabled not in ('yes', 'no', 'có', 'không', 'ya', 'tidak'):
            raise UserError(self.env._('Choose yes or no for night pay.'))
        changes = {'night': {'on': enabled in ('yes', 'có', 'ya'), 'from': row.get('1'), 'to': row.get('2')}}
        if row.get('3'):
            changes['rates'] = {'night': int(row['3'].strip().removesuffix('%'))}
        return changes

    def _save(self, payload):
        changes = self._changes(payload['rows'])
        state = self.studio.rules()['state']
        if state in ('draft', 'revision'):
            raise UserError(self.env._('Finish the current Workforce draft before confirming new rules.'))
        if state == 'active':
            self.studio.change_rules()
        self.studio.save_rules(changes)
        result = self.studio.confirm_rules()
        if result['problems']:
            raise UserError(self.env._('Check the missing shift or arrival details in Workforce.'))
        return [self.env.company.id]


class Late(ShiftPolicy):
    step = 'rules'
    review = True

    @property
    def label(self):
        return self.env._('Workforce › Late arrivals')

    def preview(self, payload):
        audiences = self.question._audiences()
        lines = []
        for row in payload.get('rows', []):
            minutes = (self.env._('%(first)s to %(last)s minutes late', first=row.get('from', ''), last=row['to'])
                       if row.get('to') else self.env._('%(first)s minutes late or more', first=row.get('from', '')))
            lines.append(' · '.join([audiences.get(row.get('who'), ''), minutes,
                                     self.question._summary({'rows': [row]})]))
        return '\n'.join(lines)

    def _changes(self, rows):
        groups = {'worker': [], 'manager': []}
        for row in rows:
            outcome = row['outcome']
            if outcome == 'bonus':
                raise UserError(self.env._('Check the attendance allowance separately before using this rule.'))
            line = {'from': row.get('from'), 'to': row.get('to'),
                    'hours': {'none': 0, 'minutes': 0, 'half_hour': .5, 'hour': 1, 'four_hours': 4}[outcome],
                    'pay_late_minutes': outcome != 'minutes'}
            for group in groups:
                if row['who'] in ('all', group):
                    groups[group].append(line)
        for lines in groups.values():
            if lines and max(lines, key=lambda r: int(r['from']))['to']:
                raise UserError(self.env._('Leave the last end minute empty so the rule covers later arrivals.'))
        return {'late': {g: lines for g, lines in groups.items() if lines}}


class Overtime(SettingAdapter):
    ref = 'work_overtime/work_rules'
    review = True

    @property
    def label(self):
        return self.env._('Settings › Overtime rules')

    def _save(self, payload):
        service = self.env['pb.work.rules']
        current = service.load_settings()
        values = deepcopy(current['values'])
        dates = set()
        updated = set()
        for row in payload['rows']:
            group_name = row.get('0', '').strip().casefold()
            matches = [g for g in values['groups'] if group_name in (g['name'].casefold(), g['key'].casefold())
                       or not group_name and len(values['groups']) == 1]
            if len(matches) != 1 or matches[0]['key'] in updated:
                raise UserError(self.env._('Choose one existing staff group per row.'))
            group = matches[0]
            updated.add(group['key'])
            mode = row.get('1', '').strip().casefold()
            if mode in ('blocks', 'full blocks', 'complete blocks', 'trọn khối', 'blok penuh'):
                group.update(method='blocks', block=int(row.get('2') or 0), grace=int(row.get('3') or 0))
            elif mode in ('exact', 'exact minutes', 'từng phút', 'menit tepat'):
                group.update(method='exact', grace=0)
            else:
                raise UserError(self.env._('Choose exact minutes or full blocks.'))
            dates.add(date.fromisoformat(row.get('4') or '').isoformat())
        if len(dates) != 1 or current['id'] and (
                current['state'] == 'draft' or current['date_from'] > min(dates)):
            raise UserError(self.env._('Use one start date and finish any existing overtime draft first.'))
        result = service.save_settings(current['company_id'], current['revision'],
            {'name': current['name'], 'date_from': dates.pop(), 'values': values}, activate=True)
        return [result['id']]


class Ceilings(SettingAdapter):
    ref = 'pb_hr_workforce.action_pb_ot_ceiling'
    action = 'pb_workforce_workspace.action_overtime_ceilings'
    review = True

    @property
    def label(self):
        return self.env._('Workforce › Overtime limits')

    def _save(self, payload):
        if len(payload['rows']) != 1:
            raise UserError(self.env._('Enter one company at a time.'))
        row = payload['rows'][0]
        self.company_matches(row.get('0'))
        names = ['daily_cap', 'weekly_cap', 'biweekly_cap', 'monthly_cap']
        changes = {name: float(row[str(i)]) for i, name in enumerate(names, 1) if row.get(str(i), '').strip()}
        if row.get('5', '').strip():
            caps = row['5'].split(',')
            if len(caps) != 2:
                raise UserError(self.env._('Enter the ordinary and special yearly limits separated by a comma.'))
            changes.update(annual_cap=float(caps[0]), annual_cap_special=float(caps[1]))
        if not changes or any(not math.isfinite(v) for v in changes.values()):
            raise UserError(self.env._('Enter the maximum hours for at least one period.'))
        self.env['pb.settings'].ot_ceiling_save(changes)
        return self.env.company.ids


class DatedAttendance(Overtime):
    needs_date = True

    def preview(self, payload):
        text = super().preview(payload)
        if payload.get('start'):
            return self.env._('%(text)s · From %(day)s', text=text, day=payload['start'])
        return text

    def validate(self, payload):
        try:
            date.fromisoformat(payload.get('start') or '')
        except (ValueError, TypeError):
            return [self.env._('Choose Edit and enter the day this rule starts.')]
        return super().validate(payload)

    def _save(self, payload):
        service = self.env['pb.work.rules']
        current = service.load_settings()
        if current['id'] and (current['state'] == 'draft' or current['date_from'] > payload['start']):
            raise UserError(self.env._('Check the existing dates and drafts in Overtime rules first.'))
        values = deepcopy(current['values'])
        if self.key == 'AT-02':
            values['absence'] = {'absence': 'unpaid', 'check': 'review'}[payload['choice']]
        elif self.key == 'AT-04':
            values['holiday_base_when_worked'] = {'yes': True, 'no': False}[payload['choice']]
        elif self.key == 'AT-01':
            if len(payload['rows']) != 1:
                raise UserError(self.env._('This rule applies to every shift. Enter one row for the whole company.'))
            row = payload['rows'][0]
            names = [part.strip() for part in row.get('0', '').split(',')]
            if names[0].casefold() in ('roster', 'rota', 'lịch làm việc', 'jadwal') and len(names) == 1:
                values['shift_choice'] = 'roster'
            else:
                ids = []
                for name in names:
                    shifts = self.env['hr.shift.template'].search([
                        ('company_id', '=', self.env.company.id), ('name', '=', name)], limit=2)
                    if len(shifts) != 1 or shifts.id in ids:
                        raise UserError(self.env._('Check each shift name against the saved shifts.'))
                    ids.append(shifts.id)
                values.update(shift_choice='auto', match_templates=ids,
                              match_minutes=int(row['1']), tie_minutes=int(row['2']))
        elif self.key == 'WF-14':
            if len(values['groups']) != 1 or len(payload['rows']) != 1:
                raise UserError(self.env._('Choose one existing staff group per row.'))
            row = payload['rows'][0]
            how = row.get('1', '').strip().casefold()
            late = row.get('2', '').strip().casefold()
            modes = {'all': 'all', 'all time': 'all', 'excess': 'above', 'tất cả': 'all', 'phần vượt': 'above',
                     'semua': 'all', 'kelebihan': 'above'}
            if how not in modes or late not in ('yes', 'no', 'có', 'không', 'ya', 'tidak'):
                raise UserError(self.env._('Choose all time or excess, then say yes or no for late arrivals.'))
            values['groups'][0].update(minimum=int(row['0']), minimum_mode=modes[how],
                                        allow_late=late in ('yes', 'có', 'ya'))
        result = service.save_settings(current['company_id'], current['revision'],
            {'name': current['name'], 'date_from': payload['start'], 'values': values}, activate=True)
        return [result['id']]


class Leave(SettingAdapter):
    ref = 'leave_kinds/leave_kinds'
    action = 'pb_leave_setup.action_pb_leave_set_up'
    review = True

    @property
    def label(self):
        return self.env._('Workforce › Leave set-up')

    def _save(self, payload):
        ids = []
        for row in payload['rows']:
            self.company_matches(row.get('3'))
            vals = {'name': row.get('0'), 'company_id': self.env.company.id}
            if row.get('2'):
                vals['country'] = self.country(row['2']).code
            if row.get('1'):
                names = {}
                for item in row['1'].splitlines():
                    language, _, text = item.partition(':')
                    code = {'vietnamese': 'vi', 'tiếng việt': 'vi', 'indonesian': 'id',
                            'bahasa indonesia': 'id'}.get(language.strip().casefold())
                    if not code or code in names or not text.strip():
                        raise UserError(self.env._('Enter translated names in Leave set-up.'))
                    names[code] = text.strip()
                vals['names'] = names
            existing = self.env['hr.leave.type'].with_context(active_test=False).search([
                ('company_id', '=', self.env.company.id), ('name', '=', vals['name'])])
            if existing:
                raise UserError(self.env._('This leave type already exists. Check it in Leave set-up.'))
            enabled = row.get('4', '').strip().casefold()
            if enabled not in ('', 'yes', 'no', 'có', 'không', 'ya', 'tidak'):
                raise UserError(self.env._('Say yes or no to switching on this leave type.'))
            result = self.env['pb.leave.setup'].save_kind(0, vals, switch_on=enabled in ('yes', 'có', 'ya'))
            ids.append(result['id'])
        return ids


class Payday(SettingAdapter):
    ref = 'guided_setup'
    action = 'pb_blueprint.action_pb_blueprint'

    @property
    def label(self):
        return self.env._('Payroll › Pay calendar')

    @property
    def review(self):
        return self.key == 'PY-03'

    def _schemes(self):
        return self.env['pb.formula.blueprint'].search([
            ('company_id', '=', self.env.company.id), ('config_id.state', '=', 'draft')], limit=2)

    def link(self):
        link = super().link()
        link['label'] = self.env._('Payroll › Set up pay')
        if 'pb.formula.blueprint' in self.env and self.env['pb.formula.blueprint'].has_access('read'):
            schemes = self._schemes()
            if len(schemes) == 1:
                link.update(label=self.label,
                            context={'config_id': schemes.config_id.id, 'mode': 'edit', 'step': 'rules'})
        return link

    def validate(self, payload):
        if self.key == 'PY-03':
            return super().validate(payload)
        if payload.get('choice') != 'last_working':
            return [self.env._('This calendar needs a pay day in the same month. Check the client’s wording before choosing a date.')]
        return []

    def _calendar(self, payload):
        if self.key == 'PY-02':
            return {'payday_rule': 'last_working'}
        if len(payload['rows']) != 1:
            raise UserError(self.env._('Choose a single draft pay scheme in Payroll first.'))
        row = payload['rows'][0]
        day, before, late = [row.get(str(i), '').strip().casefold() for i in range(3)]
        if bool(day) == bool(before):
            raise UserError(self.env._('Enter a day of the month or the number of working days before pay day.'))
        calendar = ({'cutoff_rule': 'fixed', 'cutoff_day': int(day)} if day else
                    {'cutoff_rule': 'before_payday', 'cutoff_days_before': int(before)})
        if late:
            options = {'next pay': 'next_cycle', 'next month': 'next_cycle', 'kỳ sau': 'next_cycle',
                       'periode berikutnya': 'next_cycle', 'extra pay run': 'off_cycle', 'kỳ bổ sung': 'off_cycle',
                       'penggajian tambahan': 'off_cycle', 'reopen': 'reopen', 'mở lại': 'reopen', 'buka kembali': 'reopen'}
            if late not in options:
                raise UserError(self.env._('For late changes, enter next pay, extra pay run or reopen.'))
            calendar['late_inputs'] = options[late]
        return calendar

    def _save(self, payload):
        schemes = self._schemes()
        if len(schemes) != 1:
            raise UserError(self.env._('Choose a single draft pay scheme in Payroll first.'))
        saved = self.env['pb.blueprint.studio'].bp_calendar_save(schemes.config_id.id,
            calendar=self._calendar(payload), revision=schemes.revision)
        if not saved.get('ok'):
            raise UserError(saved['reason'])
        return [schemes.id]


class Approval(SettingAdapter):
    action = 'pb_approval_config.action_pb_approval_matrix'
    ref = 'approvals'
    review = True

    @property
    def label(self):
        return self.env._('Settings › Approvals')

    def preview(self, payload):
        return self.question._summary(payload)

    def _who(self, row):
        kind = row['kind']
        if kind in ('manager', 'manager2'):
            return {'mode': 'manager' if kind == 'manager' else 'skip'}
        name = row.get('name', '').strip()
        if kind == 'person':
            users = self.env['res.users'].search([('company_ids', 'in', self.env.company.ids),
                ('share', '=', False), ('name', '=', name)], limit=2)
            if len(users) != 1:
                raise UserError(self.env._('Choose one staff member by their full name.'))
            return {'mode': 'people', 'user_ids': users.ids, 'all': False}
        roles = self.env['biz.approval.role'].search([('name', '=', name)], limit=2)
        if len(roles) != 1:
            raise UserError(self.env._('Check the responsibility name in Approvals.'))
        return {'mode': 'role', 'role': roles.key, 'scope': 'company'}

    def _steps(self, payload):
        steps = []
        for row in payload['rows']:
            if row['kind'] == 'amount':
                amount = float(row.get('amount') or 0)
                if len(steps) < 2 or steps[-1].get('condition') or not math.isfinite(amount) or amount <= 0:
                    raise UserError(self.env._('Add the extra approver before the amount. Keep the first approval for every request.'))
                if row.get('currency', '').strip().upper() != self.env.company.currency_id.name:
                    raise UserError(self.env._('Use the company currency for the amount.'))
                steps[-1]['condition'] = {'fact': 'amount', 'op': 'gt', 'value': amount}
                continue
            steps.append({'kind': 'approve', 'key': 's%d' % (len(steps) + 1),
                          'title': self.question._summary({'rows': [row]}), 'who': self._who(row)})
        return steps

    def _save(self, payload):
        matrix = self.env['pb.approval.matrix']
        binding = self.env['biz.approval.binding'].search([
            ('company_id', '=', self.env.company.id), ('process_id.key', '=', self.question.process_key),
            ('kind_key', '=', 'any'), ('scope_key', 'in', [False, '']), ('mode', '=', 'follow'),
            ('date_to', '=', False), ('date_from', '=', False)] + matrix.UNMANAGED)
        if len(binding) != 1 or not binding.process_id.connected:
            raise UserError(self.env._('Choose a company route for this request in Approvals first.'))
        matrix._refuse_leave_on_paths(self.env.company, binding.process_id)
        workflow = binding.workflow_id
        if workflow.draft_version_id:
            raise UserError(self.env._('Finish the existing draft in Approvals first.'))
        if self.env['biz.approval.binding'].search_count([('workflow_id', '=', workflow.id)]) != 1:
            raise UserError(self.env._('This route is shared. Check the other requests in Approvals.'))
        draft = matrix.get_workflow(workflow.id)['draft']
        definition = draft['definition']
        definition.update(steps=self._steps(payload), tiers={'enabled': False, 'fact': None})
        result = matrix.save_draft(draft['version_id'], draft['draft_revision'], definition)
        if result['errors']:
            raise UserError(self.env._('Check the steps and the people in Approvals.'))
        matrix.publish(draft['version_id'], result['draft_revision'], reason=self.env._('Reviewed during client set-up'))
        return [workflow.id, draft['version_id']]


class ApprovalPeople(Approval):
    def preview(self, payload):
        return SettingAdapter.preview(self, payload)

    def _save(self, payload):
        matrix = self.env['pb.approval.matrix']
        ids = []
        for row in payload['rows']:
            name = row.get('2', '').strip()
            role = self.env['biz.approval.role'].search([('name', '=', name)], limit=2)
            if len(role) != 1 or role.is_pool:
                raise UserError(self.env._('Check the responsibility name in Approvals.'))

            def staff(label):
                return self._who({'kind': 'person', 'name': label})['user_ids'][0]

            if self.key == 'AR-03':
                self.company_matches(row.get('0'))
                self.company_matches(row.get('1'))
                people = [part.strip() for part in row.get('3', '').split(',')]
                if len(people) > 2:
                    raise UserError(self.env._('Enter the holder and optional backup separated by a comma.'))
                result = matrix.set_responsibility(self.env.company.id, role.key, '', staff(people[0]),
                    backup_user_id=staff(people[1]) if len(people) == 2 else None)
            else:
                first = date.fromisoformat(row.get('3', ''))
                last = date.fromisoformat(row.get('4', ''))
                if last < first:
                    raise UserError(self.env._('The end date must be on or after the start date.'))
                result = matrix.set_delegation({
                    'company_id': self.env.company.id,
                    'principal_user_id': staff(row.get('0', '')), 'delegate_user_id': staff(row.get('1', '')),
                    'role_ids': role.ids, 'date_from': first.isoformat(), 'date_to': last.isoformat(),
                    'reason': self.env._('Reviewed during client set-up')})
            ids.append(result['id'])
        return ids


class StarterLeave(Leave):
    def _save(self, payload):
        service = self.env['pb.leave.setup']
        ids = []
        for row in payload['rows']:
            country = self.country(row.get('0', ''))
            names = [part.strip().casefold() for part in row.get('1', '').split(',')]
            options = service.starter_list(country.code, self.env.company.id)
            rows = [item for item in options['rows'] if item['name'].casefold() in names]
            if (options['warning'] or not all(names) or len(rows) != len(names)
                    or len({item['name'].casefold() for item in rows}) != len(names)):
                raise UserError(self.env._('Check the country and the names of the leave types in Leave set-up.'))
            result = service.starter_apply(country.code, self.env.company.id, keys=[item['key'] for item in rows])
            ids.extend(result['created'])
            ids.extend(item['made_id'] for item in rows if item['made'])
        return ids


class Reviewed(SettingAdapter):
    """Require a person even for a complete answer. Never infer missing values."""
    review = True

    def one_row(self, payload):
        rows = payload.get('rows', [])
        if len(rows) != 1:
            raise UserError(self.env._('Use one row for this setting.'))
        return [rows[0].get(str(i), '').strip() for i in range(len(self.question._columns()))]

    def number(self, text):
        text = text.strip()
        if not text.isdecimal() or len(text) > 8:
            raise UserError(self.env._('Enter a whole number.'))
        return int(text)

    def yes(self, value):
        v = value.casefold()
        if v in ('yes', 'có', 'ya'):
            return True
        if v in ('no', 'không', 'tidak'):
            return False
        raise UserError(self.env._('Enter Yes or No.'))

    def staff(self, name):
        users = self.env['res.users'].search([
            ('company_ids', 'in', self.env.company.ids), ('share', '=', False), ('active', '=', True),
            '|', ('name', '=', name), ('login', '=', name)], limit=2)
        if not name or len(users) != 1:
            raise UserError(self.env._('Enter the work login of one staff member in this company.'))
        return users.id

    def validate(self, payload):
        try:
            self.changes(payload)
        except UserError as exc:
            return [str(exc)]
        return []


class ClaimPayment(Reviewed):
    ref = 'pb_expense_payroll.action_pb_expense_pay_setup'

    @property
    def label(self):
        return self.env._('Expenses › How claims are paid')

    def link(self):
        return dict(super().link(), context={'pb_lens': 'expenses'})

    def changes(self, payload):
        choice = payload.get('choice')
        if self.key == 'EX-03' and choice in ('yes', 'no'):
            return {'allow_over': choice == 'yes'}
        if self.key == 'EX-07' and choice in ('finance', 'payrun'):
            return {'paid_by': choice}
        raise UserError(self.env._('Choose how to handle claims.'))

    def _save(self, payload):
        self.env['pb.settings'].claims_pay_save(self.changes(payload))
        return self.env.company.ids


class ChangeAlert(Reviewed):
    ref = 'pay_run_review'

    @property
    def label(self):
        return self.env._('Payroll › Changes in take-home pay')

    def changes(self, payload):
        value, = self.one_row(payload)
        if value.casefold() in ('off', 'tắt', 'nonaktif'):
            return {'pb_review_change_pct': 0}
        return {'pb_review_change_pct': self.number(value.removesuffix('%'))}

    def _save(self, payload):
        self.env['res.config.settings'].pb_save_section(self.ref, self.changes(payload), in_place=True)
        return self.env.company.ids


class CostCentres(Reviewed):
    action = ref = 'pb_org_structure.action_pb_org_jobs'

    @property
    def label(self):
        return self.env._('People › Cost centres')

    def changes(self, payload):
        seen = set()
        values = []
        for row in payload.get('rows', []):
            name, code, company, team = [row.get(str(i), '').strip() for i in range(4)]
            self.company_matches(company)
            if not code or not name or code.casefold() in seen:
                raise UserError(self.env._('Give each cost centre a name and a different code.'))
            seen.add(code.casefold())
            values.append(dict(name=name, code=code, company_id=self.env.company.id, note=team))
        if not values:
            raise UserError(self.env._('Add an answer before updating this setting.'))
        return values

    def preview(self, payload):
        return super().preview(payload) + '\n' + self.env._('The team is a note. Assign people to cost centres separately.')

    def _save(self, payload):
        ids = []
        for vals in self.changes(payload):
            domain = [('company_id', '=', self.env.company.id), ('code', '=', vals['code'])]
            model = self.env['pb.cost.centre'].with_context(active_test=False)
            if model.search_count(domain):
                raise UserError(self.env._('This cost centre already exists. Check it in People.'))
            self.env['pb.org.structure'].save_cost_centre(vals)
            ids.extend(model.search(domain).ids)
        return ids


class HiringPeople(Reviewed):
    ref = 'hiring/hiring_rules'

    @property
    def label(self):
        return self.env._('Hiring › Countries')

    def changes(self, payload):
        changes = {}
        for row in payload.get('rows', []):
            country, recruiter, lead, cover, dates = [row.get(str(i), '').strip() for i in range(5)]
            if not country or '%' in country or '_' in country:
                raise UserError(self.env._('Choose one country listed in Settings.'))
            cid = self.country(country).id
            if cid in changes:
                raise UserError(self.env._('Use one row per country.'))
            values = {'recruiter': self.staff(recruiter)}
            if lead:
                values['lead'] = self.staff(lead)
            if cover:
                values['standin'] = self.staff(cover)
            if dates:
                try:
                    start, end = [date.fromisoformat(d.strip()) for d in dates.split('/')]
                    if start > end or not cover:
                        raise ValueError
                except ValueError:
                    raise UserError(self.env._('Name the stand-in and enter dates like 2027-04-01 / 2027-04-10.')) from None
                values['away'] = {'from': str(start), 'until': str(end)}
            changes[cid] = values
        if not changes:
            raise UserError(self.env._('Add an answer before updating this setting.'))
        return changes

    def _save(self, payload):
        board = self.env['pb.hiring']
        result = []
        for cid, values in self.changes(payload).items():
            rule = self.env['pb.hiring.country.rule'].with_context(active_test=False).search([
                ('company_id', '=', self.env.company.id), ('country_id', '=', cid)])
            if rule and not rule.active:
                raise UserError(self.env._('Check the inactive country in Hiring before continuing.'))
            rule_id = rule.id or board.act('country_add', {
                'country_id': cid, 'recruiter_id': values.pop('recruiter')})['id']
            for field, value in values.items():
                board.act('country_save', {'id': rule_id, 'field': field, 'value': value})
            result.append(rule_id)
        return result


class ReviewWeights(Reviewed):
    ref = 'reviews/review_forms'

    @property
    def label(self):
        return self.env._('Reviews › Review form')

    def changes(self, payload):
        labels = {'goals': 'share_goals', 'mục tiêu': 'share_goals', 'sasaran': 'share_goals',
                  'skills': 'share_skills', 'kỹ năng': 'share_skills', 'keterampilan': 'share_skills',
                  'questions': 'share_questions', 'câu hỏi': 'share_questions', 'pertanyaan': 'share_questions'}
        values = {}
        for row in payload.get('rows', []):
            key = labels.get(row.get('0', '').strip().casefold())
            if not key or key in values:
                break
            values[key] = self.number(row.get('1', '').strip().removesuffix('%'))
        if len(values) != 3 or len(payload.get('rows', [])) != 3 or sum(values.values()) != 100:
            raise UserError(self.env._('Enter Goals, Skills and Questions on separate rows. The percentages must add up to 100.'))
        return values

    def _save(self, payload):
        cycle = self.env['pb.goal.cycle'].search([('company_id', '=', self.env.company.id), ('state', '!=', 'closed')])
        if len(cycle) != 1:
            raise UserError(self.env._('Choose one goal year in Reviews first.'))
        form = self.env['pb.review.form'].search([('cycle_id', '=', cycle.id)])
        if form and (form.locked_at or form.state != 'draft'):
            raise UserError(self.env._('Check the published review form in Reviews.'))
        self.env['pb.review.forms'].studio_save(cycle.id, self.changes(payload))
        return cycle.ids


class Learning(Reviewed):
    @property
    def ref(self):
        return {'LE-11': 'learning/reminders', 'LE-12': 'learning/feedback', 'LE-13': 'learning/report_pack'}[self.key]

    @property
    def label(self):
        return self.env._('Learning › Settings')

    def changes(self, payload):
        if self.key == 'LE-11':
            return {'enforce_cap': self.number(payload.get('words', ''))}
        a, b, c = self.one_row(payload)
        if self.key == 'LE-12':
            return {'feedback_on': self.yes(a), 'followup_on': self.yes(b), 'followup_days': self.number(c)}
        period = {'weekly': 'weekly', 'hằng tuần': 'weekly', 'mingguan': 'weekly',
                  'monthly': 'monthly', 'hằng tháng': 'monthly', 'bulanan': 'monthly'}.get(b.casefold())
        if not period or not c:
            raise UserError(self.env._('Enter Weekly or Monthly and a work email address.'))
        return {'report_pack': self.yes(a), 'report_pack_period': period, 'report_pack_email': c}

    def _save(self, payload):
        self.env['pb.training'].settings_set(self.changes(payload))
        return self.env.company.ids


MORE = {
    'EX-03': ('pb.expense.pay.setup', ClaimPayment), 'EX-07': ('pb.expense.pay.setup', ClaimPayment),
    'PE-04': ('pb.org.structure', CostCentres), 'HI-01': ('pb.hiring', HiringPeople),
    'PY-12': ('res.config.settings', ChangeAlert), 'TA-05': ('pb.review.forms', ReviewWeights),
    'LE-11': ('pb.training', Learning), 'LE-12': ('pb.training', Learning), 'LE-13': ('pb.training', Learning),
}


ADAPTERS = {
    'WF-12': Ceilings, 'WF-14': DatedAttendance, 'AT-01': DatedAttendance,
    'AT-02': DatedAttendance, 'AT-04': DatedAttendance,
    'WF-06': ShiftPolicy, 'WF-09': ShiftPolicy, 'WF-10': ShiftPolicy, 'WF-11': ShiftPolicy,
    'WF-04': People, 'WF-08': People, 'WF-30': WorkforceMenu, 'LV-01': StarterLeave,
    'AR-03': ApprovalPeople, 'AR-04': ApprovalPeople,
    'CO-01': Company, 'CO-02': Company, 'CO-03': Company, 'CO-04': Company,
    'WS-19': Access, 'CO-05': Section, 'WF-24': Section, 'WS-16': Section, 'AT-05': Section,
    'WF-01': Shifts, 'WF-02': Weeks, 'WF-05': Holidays, 'WF-07': Late,
    'WF-15': Overtime, 'LV-02': Leave, 'PY-02': Payday, 'PY-03': Payday,
}


def adapter_for(env, question):
    adapter = Approval if question.process_key else ADAPTERS.get(question.bank_key)
    if question.bank_key in MORE:
        model, adapter = MORE[question.bank_key]
        if model not in env:
            return None
        if question.bank_key == 'EX-03' and 'allow_over' not in env[model]._fields:
            return None
        if question.bank_key == 'PY-12' and 'pb_review_change_pct' not in env[model]._fields:
            return None
    return adapter(env, question) if adapter else None
