"""Translate reviewed form answers to the same operations the settings screens use."""
from contextlib import contextmanager
import math

from odoo import SUPERUSER_ID
from odoo.exceptions import UserError

from .money import money_digits, parse_money


def _support_logins(env):
    if 'pb.approval.matrix' in env:
        from odoo.addons.pb_approval_config.models.setup_rails import recovery_logins
        return recovery_logins(env)
    # Hiring also works without Approval Matrix installed.
    from odoo.addons.biz_access.models.access_common import RECOVERY_LOGIN_DEFAULT, recovery_login
    extra = env['ir.config_parameter'].sudo().get_param('pb_tenants.break_glass_login')
    return {RECOVERY_LOGIN_DEFAULT, recovery_login(env), (extra or '').strip().lower()}


def _approval_accounts(env, company, domain):
    """Shared eligibility for approval and hiring choices, even in a sudo plan."""
    users = env['res.users'].search([
        ('id', '!=', SUPERUSER_ID), ('company_ids', 'in', company.ids),
        ('active', '=', True), *domain])
    if users:
        hidden = _support_logins(env)
        users = users.filtered(lambda u: (u.sudo().login or '').strip().lower() not in hidden)
    return users


def approval_staff(env, company, domain):
    return _approval_accounts(env, company, [('share', '=', False), *domain])


def support_account(env, user):
    return user.id == SUPERUSER_ID or (user.sudo().login or '').strip().lower() in _support_logins(env)


def _review_work_email(env, company, user):
    """Distinguish a selected sign-in from a namesake without one."""
    employees = env['hr.employee'].sudo()
    scope = [('company_id', '=', company.id), ('active', '=', True)]
    linked = employees.search(scope + [('user_id', '=', user.id)], limit=1)
    for name in filter(None, {user.name, linked.name}):
        pattern = name.replace('\\', '\\\\').replace('%', r'\%').replace('_', r'\_')
        if employees.search_count(scope + [('user_id', '=', False), ('name', '=ilike', pattern)], limit=1):
            return linked.work_email or user.email
    return False


def approval_name(env, company, uid, *, administrator=False, distinguish=False):
    user = env['res.users'].sudo().browse(uid).exists()
    if user and (uid == SUPERUSER_ID or company in user.company_ids):
        if support_account(env, user):
            return env._('Held by Payobook support for now') if administrator else env._('Nobody yet')
        if user.active and user.share:
            return env._('Nobody yet')
        if user.active:
            if distinguish and env.user.has_group('base.group_system'):
                address = _review_work_email(env, company, user)
                if address:
                    return f'{user.name} ({address})'
            return user.name
    return env._('Unavailable person')


def approval_person(env, company, value, *, unresolved=False, restoring=False):
    """Resolve the sign-in. An employee link supplies an alias, never a prerequisite."""
    env = env(su=True)
    name = None
    if type(value) is int and 0 < value <= 2147483647:
        if restoring:
            user = env['res.users'].browse(value).exists()
            if user and (user.id == SUPERUSER_ID or company in user.company_ids) and support_account(env, user):
                return user.id
        domain = [('id', '=', value)]
    elif isinstance(value, str) and value.strip() and len(value) <= 200 and '\x00' not in value:
        name = value.strip()
        pattern = name.replace('\\', '\\\\').replace('%', r'\%').replace('_', r'\_')
        employees = env['hr.employee'].search([
            ('company_id', '=', company.id), ('active', '=', True),
            '|', ('name', '=ilike', pattern), ('work_email', '=ilike', pattern)])
        domain = ['|', '|', '|', ('name', '=ilike', pattern), ('email', '=ilike', pattern),
                  ('login', '=ilike', pattern), ('id', 'in', employees.user_id.ids)]
    else:
        raise UserError(env._('What is the person’s full name?'))

    accounts = _approval_accounts(env, company, domain)
    staff = accounts.filtered(lambda user: not user.share)
    if len(staff) == 1:
        return staff.id
    if accounts and not staff:
        raise UserError(env._('%(name)s has an employee sign-in only. Approvers need a staff sign-in.',
                              name=accounts[0].name))
    if not name:
        raise UserError(env._('This person is no longer available. Choose someone else.'))
    if not accounts and employees and not employees.user_id:
        raise UserError(env._('%(name)s has no sign-in yet. Approvers need a sign-in.', name=name))
    if unresolved:  # An administrator resolves unknown or ambiguous route names.
        return name
    if staff:
        raise UserError(env._('More than one person has this name. Enter their email address.'))
    raise UserError(env._('Enter the full name or email of someone with a staff sign-in in this company.'))


@contextmanager
def approval_box(env, line, label, field, **location):
    """Keep the control address separate from the translated error text."""
    try:
        yield
    except UserError as exc:
        if hasattr(exc, 'approval_box'):
            raise
        error = UserError(env._('%(line)s — %(box)s: %(reason)s', line=line, box=label, reason=str(exc)))
        error.approval_box = dict(location, field=field)
        raise error from None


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


class Section(SettingAdapter):
    @property
    def ref(self):
        return {'WF-24': 'employee_self_service',
                'AT-05': 'attendance_approvals'}[self.key]

    @property
    def label(self):
        return {'WF-24': self.env._('Settings › Self-service'),
                'AT-05': self.env._('Settings › Hours for pay')}[self.key]

    review = True

    def _save(self, payload):
        choice = payload.get('choice')
        if self.key == 'WF-24':
            values = {'pb_ess_portal_clock': choice in ('clock', 'both'),
                      'pb_me_project_time_enabled': choice in ('project', 'both')}
        else:
            values = {'pb_timesheet_payroll': choice == 'approved'}
        self.env['res.config.settings'].pb_save_section(self.ref, values, in_place=True)
        return [self.env.company.id]


class Workforce(SettingAdapter):
    ref = 'workforce_workspace/setup'
    action = 'pb_workforce_setup.action_setup_studio'

    @property
    def studio(self):
        return self.env['pb.workforce.setup']

    def find_shift(self, name):
        return self.env['hr.shift.template'].search([
            ('company_id', '=', self.env.company.id), ('name', '=', name.strip())])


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

    def first_rule_issue(self):
        if 'pb.workforce.setup' not in self.env:
            return self.env._('Workforce setup is not available.')
        if self.studio.rules()['state'] == 'new':
            return self.env._('Confirm the late-arrival answer first.')
        return False

    def _save(self, payload):
        reason = self.first_rule_issue()
        if reason:
            raise UserError(reason)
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
            users = approval_staff(self.env, self.env.company, [('name', '=', name)])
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
                unit = row.get('currency')
                if not isinstance(unit, str) or unit.strip().upper() != self.env.company.currency_id.name:
                    raise UserError(self.env._('Use the company currency for the amount.'))
                amount = parse_money(self.env, row.get('amount'), money_digits(self.env.company.currency_id), positive=True)
                if len(steps) < 2 or steps[-1].get('condition'):
                    raise UserError(self.env._('Add the extra approver before the amount. Keep the first approval for every request.'))
                steps[-1]['condition'] = {'fact': 'amount', 'op': 'gt', 'value': amount}
                continue
            steps.append({'kind': 'approve', 'key': 's%d' % (len(steps) + 1),
                          'title': self._step_title(row), 'who': self._who(row)})
        return steps

    def _step_title(self, row):
        pack = self.question._pack()
        if pack:
            return pack.choices(self.env.company)['steps'][row['kind']]
        return self.question._summary({'rows': [row]})

    def _binding(self):
        matrix = self.env['pb.approval.matrix']
        return self.env['biz.approval.binding'].search([
            ('company_id', '=', self.env.company.id), ('process_id.key', '=', self.question.process_key),
            ('kind_key', '=', 'any'), ('scope_key', 'in', [False, '']), ('mode', '=', 'follow'),
            ('date_to', '=', False), ('date_from', '=', False)] + matrix.UNMANAGED)

    def _proposed_definition(self, base, payload):
        from odoo.addons.biz_approval_workflow.models import definition as D
        definition = D.normalise(base)
        definition.update(steps=self._steps(payload), tiers={'enabled': False, 'fact': None})
        return D.normalise(definition)

    def publication_checks(self, payload, workflow):
        from odoo.addons.biz_approval_workflow.models import definition as D
        source = workflow.published_version_id
        definition = self._proposed_definition(source.definition if source else D.empty_definition(), payload)
        return self.env['biz.approval.engine']._validate_definition_for_publish(workflow, definition)

    def _save(self, payload, *, confirmations=()):
        matrix = self.env['pb.approval.matrix']
        binding = self._binding()
        if len(binding) != 1 or not binding.process_id.connected:
            raise UserError(self.env._('Choose a company route for this request in Approvals first.'))
        matrix._refuse_leave_on_paths(self.env.company, binding.process_id)
        workflow = binding.workflow_id
        if workflow.draft_version_id:
            raise UserError(self.env._('Finish the existing draft in Approvals first.'))
        if self.env['biz.approval.binding'].search_count([('workflow_id', '=', workflow.id)]) != 1:
            raise UserError(self.env._('This route is shared. Check the other requests in Approvals.'))
        draft = matrix.get_workflow(workflow.id)['draft']
        definition = self._proposed_definition(draft['definition'], payload)
        result = matrix.save_draft(draft['version_id'], draft['draft_revision'], definition)
        if result['errors']:
            raise UserError(self.env._('Check the steps and the people in Approvals.'))
        matrix.publish(draft['version_id'], result['draft_revision'],
                       reason=self.env._('Reviewed during client set-up'), confirmations=list(confirmations))
        return [workflow.id, draft['version_id']]


ADAPTERS = {
    'WF-12': Ceilings,
    'WF-06': ShiftPolicy, 'WF-09': ShiftPolicy, 'WF-10': ShiftPolicy, 'WF-11': ShiftPolicy,
    'WF-30': WorkforceMenu,
    'WF-24': Section, 'AT-05': Section,
}


def adapter_for(env, question):
    if question.bank_key == 'WS-19':
        return None  # Roles can only be granted from the access screen.
    from .packs import pack_for
    pack = pack_for(env, question)
    if pack:
        return pack
    adapter = ADAPTERS.get(question.bank_key)
    return adapter(env, question) if adapter else None
