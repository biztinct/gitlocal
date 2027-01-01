"""Pay answers own only the calendar fields or setting named by their question."""
from odoo import _
from odoo.exceptions import AccessError, UserError

from .packs import SchemeCalendar, _integer, _keys, _step
from .time_packs import CompanyValues, SettingsSwitches, _box_error, _date_text, _number


class PayClosingDay(SchemeCalendar):
    name = 'pay_closing_day'
    sensitivity = 'pay'
    usual = 'current'
    calendar_fields = dict(rule='cutoff_rule', day='cutoff_day', days_before='cutoff_days_before',
                           late_inputs='late_inputs')
    fields = tuple(calendar_fields)
    numbers = ('day', 'days_before')

    def client_request_option(self):
        return True

    def later(self, company):
        reason = super().later(company)
        if reason:
            reason['workbook'] = _('We left out the closing day because pay set-up has not started.')
        return reason

    def choices(self, company):
        rules = dict(last_working=_('Last working day'), before_payday=_('Working days before payday'),
                     fixed=_('A fixed day of the month'))
        late = dict(next_cycle=_('Use the next pay run'), off_cycle=_('Arrange an extra pay run'),
                    reopen=_('Reopen the pay run'))
        # Only the historical answer format is available without Set up pay.
        if self.model not in self.env:
            return dict(rule=rules, day=dict(min=1, max=28), days_before=dict(min=0, max=20), late_inputs=late)
        from odoo.addons.pb_blueprint.models import blueprint_calendar, payday
        return dict(rule={k: rules.get(k, k.replace('_', ' ').capitalize()) for k in payday.CUTOFF_RULES},
                    day=dict(min=1, max=28), days_before=dict(min=0, max=payday.MAX_DAYS_BEFORE),
                    late_inputs={k: late.get(k, k.replace('_', ' ').capitalize()) for k in blueprint_calendar.LATE_POLICIES})

    def steps(self, payload):
        choices = self.choices(self.env.company)
        steps = [_step('rule', _('When do changes close?'), 'one', choices['rule'],
                       _('This is a date for your team. It does not lock payroll.'))]
        if payload.get('rule') == 'fixed':
            steps.append(_step('day', _('Closing day of the month'), 'number', choices['day'],
                               _('Enter a day from 1 to 28.')))
        elif payload.get('rule') == 'before_payday':
            steps.append(_step('days_before', _('How many working days before payday?'), 'number',
                               choices['days_before'], _('Enter 0 to close on payday.')))
        steps.append(_step('late_inputs', _('What should the team do with late changes?'), 'one',
                           choices['late_inputs']))
        return steps

    def edit(self, payload, changes):
        value = super().edit(payload, changes)
        if 'rule' in changes:
            if value['rule'] != 'fixed':
                value.pop('day', None)
            if value['rule'] != 'before_payday':
                value.pop('days_before', None)
        return value

    def _part(self, step, value):
        key, options = step['id'], step['choices']
        if key in self.numbers:
            try:
                return _integer(value, _('Enter a whole number from %(low)s to %(high)s.',
                                         low=options['min'], high=options['max']), options['min'], options['max'])
            except UserError as exc:
                raise _box_error(key, step['question'] + ' — ' + str(exc)) from None
        if not isinstance(value, str) or value not in options:
            raise _box_error(key, step['question'])
        return value

    def _answered(self, key, payload):
        step = next((s for s in self.steps(payload) if s['id'] == key), None)
        if step:
            try:
                self._part(step, payload.get(key))
                return True
            except UserError:
                pass
        return False

    def clean(self, payload):
        _keys(payload, self.fields)
        value = {s['id']: self._part(s, payload.get(s['id'])) for s in self.steps(payload)}
        if payload.keys() - value.keys():
            raise _box_error('rule', _('Enter only the number for the closing day you chose.'))
        return value

    def from_answer(self, value):
        # Keep the two alternative workbook columns and the late-change phrase.
        if isinstance(value, dict) and 'rows' in value:
            _keys(value, ('rows',))
            rows = value['rows']
            if not isinstance(rows, list) or len(rows) != 1:
                raise UserError(_('Enter one closing day.'))
            row = rows[0]
            _keys(row, ('0', '1', '2'))
            day, before, late = (str(row.get(str(i), '')).strip().casefold() for i in range(3))
            if bool(day) == bool(before):
                raise UserError(_('Enter one closing day.'))
            policies = {'next pay': 'next_cycle', 'next month': 'next_cycle', 'kỳ sau': 'next_cycle',
                        'periode berikutnya': 'next_cycle', 'extra pay run': 'off_cycle', 'kỳ bổ sung': 'off_cycle',
                        'penggajian tambahan': 'off_cycle', 'reopen': 'reopen', 'mở lại': 'reopen', 'buka kembali': 'reopen'}
            if day in ('last working day', 'ngày làm việc cuối tháng', 'hari kerja terakhir'):
                value = dict(rule='last_working')
            else:
                value = dict(rule='fixed', day=day) if day else dict(rule='before_payday', days_before=before)
            value['late_inputs'] = policies.get(late)
        return self.clean(value)

    def current(self, company, payload=None):
        if self.blocked(company):
            return None
        prefs = self.env[self.model]._calendar_prefs(self._schemes(company))[0]
        return self.edit({}, {key: prefs[field] for key, field in self.calendar_fields.items()})

    def lines(self, payload, company):
        choices = self.choices(company)
        rows = self.scheme_lines(company) + [(_('Closing day'), choices['rule'][payload['rule']])]
        if 'day' in payload:
            rows.append((_('Closing day of the month'), str(payload['day'])))
            rows.append(('', _('If that day is not a working day, use the previous working day.')))
        if 'days_before' in payload:
            rows.append((_('Working days before payday'), str(payload['days_before'])))
        return rows + [(_('Late changes'), choices['late_inputs'][payload['late_inputs']])]

    def confirmation(self, payload, company):
        return [dict(code='team_date', message=_('This is a date for your team. It does not lock payroll.'))]

    def example(self, payload, company, inputs):
        value = self.clean(payload)
        reason = self.blocked(company)
        if reason:
            return reason
        studio = self.env[self.model]
        scheme = self._schemes(company)
        prefs = studio._calendar_prefs(scheme)[0]
        prefs.update({self.calendar_fields[key]: item for key, item in value.items()})
        preview = studio._payday_preview(scheme.config_id, scheme, prefs)
        if not preview or not preview['cutoff']:
            return _('Check the working days in the company calendar.')
        payday, closing = preview['date'], preview['cutoff']['date']
        return _('With the current payday of %(pay)s, changes close on %(close)s.',
                 pay=_date_text(self.env, payday), close=_date_text(self.env, closing))


class PayChangeAlert(SettingsSwitches):
    name = 'pay_change_alert'
    sensitivity = 'team'
    shared = True
    ref = 'pay_run_review'

    def usual_values(self, company):
        return dict(pb_review_change_pct=30)

    @property
    def label(self):
        return _('Settings › Pay run review')

    def choices(self, company):
        return {'pb_review_change_pct': _number(_('Percentage change (0 turns the alert off)'), (0, 100), True)}

    def clean(self, payload):
        if isinstance(payload, dict) and isinstance(payload.get('pb_review_change_pct'), str):
            text = payload['pb_review_change_pct'].strip().casefold()
            number = 0 if text in ('off', 'tắt', 'nonaktif') else text.removesuffix('%').strip()
            payload = dict(payload, pb_review_change_pct=number)
        return super().clean(payload)

    def _answered(self, key, payload):
        return not self.validate(payload)

    def from_answer(self, value):
        if isinstance(value, dict) and 'rows' in value:
            _keys(value, ('rows',))
            rows = value['rows']
            if not isinstance(rows, list) or len(rows) != 1:
                raise UserError(_('Enter one percentage or turn the alert off.'))
            _keys(rows[0], ('0',))
            value = dict(pb_review_change_pct=rows[0].get('0'))
        return self.clean(value)

    def comparison_value(self, stored):
        if isinstance(stored.get('pb_review_change_pct'), str):
            return self.read_answer(stored)
        return super().comparison_value(stored)

    def read_answer(self, value):
        if 'rows' in value:
            try:
                return self.from_answer(value)
            except UserError:
                return {}
        return super().read_answer(value)

    def blocked(self, company, payload=None):
        return self.review_access(company)

    def review_access(self, company):
        if not self.can_open(company):
            return _('Ask a Settings administrator to check this answer.')
        return False

    def lines(self, payload, company):
        pct = payload.get('pb_review_change_pct')
        if pct in (None, ''):
            return []
        return [(_('Pay change alert'), _('Off') if not pct or pct == '0' else
                 _('More than %(percent)s%%', percent=pct))]

    def confirmation(self, payload, company):
        if self._peer_companies(company):
            return [dict(code='shared', message=_('Tick to confirm that this applies to every company here.'))]
        return []

    def restore(self, company, before, saved, records, hidden):
        # Settings itself has no upper bound. Restore even an earlier threshold over 100.
        self._check_confirmations(before)
        self._save(before)

    def example(self, payload, company, inputs):
        pct = self.clean(payload)['pb_review_change_pct']
        if not pct:
            return _('A change in take-home pay alone will not flag a payslip.')
        return _('A change of %(percent)s%% triggers a check. It does not stop pay.', percent=pct + 1)


class OtherNameAccount(CompanyValues):
    name = 'other_name_account'
    sensitivity = 'team'
    model = 'pb.bank.layout.studio'
    ref = 'bank_layouts/bank_layouts'
    action = 'pb_pay_delivery.action_pb_bank_layouts'
    fields = ('policy',)

    def usual_values(self, company):
        return dict(policy='leave_out')

    @property
    def label(self):
        return _('Bank layouts')

    def can_open(self, company, payload=None):
        if self.model not in self.env:
            return False
        try:
            self.service(company)._require()
        except AccessError:
            return False
        return True

    def review_access(self, company):
        if not self.can_open(company):
            return _('Bank layouts are set up by the payroll manager.')
        return False

    def save_access(self, company, payload, undo=False):
        if self.model not in self.env:
            return self.review_access(company)
        from odoo.addons.pb_pay_delivery.models.bank_layout_studio import MANAGER_GROUP
        if not self.env.user.has_group(MANAGER_GROUP):
            return _('Bank layouts are set up by the payroll manager.')
        return self.review_access(company)

    def choices(self, company):
        labels = dict(leave_out=_('Leave out of the bank file'), pay=_('Pay by file'))
        if self.model not in self.env:
            return labels
        from odoo.addons.pb_pay_delivery.models.other_name import POLICY
        return {key: labels.get(key, self.env._(label)) for key, label in POLICY}

    def sheet_choices(self):
        return [dict(key=k, label=v, usual=False) for k, v in self.choices(self.env.company).items()]

    def sheet_choice(self, key):
        return self.clean(dict(policy=key))

    def steps(self, payload):
        return [_step('policy', self.question.name, 'one', self.choices(self.env.company))]

    def clean(self, payload):
        _keys(payload, self.fields)
        key = payload.get('policy')
        if not isinstance(key, str) or key not in self.choices(self.env.company):
            raise _box_error('policy', _('Choose whether to include accounts in another name in the bank file.'))
        return dict(policy=key)

    def _answered(self, key, payload):
        return not self.validate(payload)

    def _read(self, service):
        if not self.can_open(service.env.company):
            return None
        return dict(policy=service.get_board()['other_name']['value'])

    def _write(self, service, payload):
        return service.set_other_name_policy(payload['policy'])

    def lines(self, payload, company):
        return [(_('Accounts in another name'), self.choices(company).get(payload.get('policy'), ''))]

    def confirmation(self, payload, company):
        if payload['policy'] != 'pay':
            return []
        service = self.service(company)
        service._require()
        employees = service.env['hr.employee'].search([('company_id', '=', company.id), ('active', '=', True)])
        # Mark as seen hides the notice, but the third value still identifies a name mismatch.
        count = sum(bool(person._pb_other_name_facts()[2]) for person in employees)
        return [dict(code='pay_other', message=_(
            'People with an account in another name: %(count)s. New payment-list files will include these accounts.',
            count=count))]

    def example(self, payload, company, inputs):
        if self.clean(payload)['policy'] == 'pay':
            return _('A payment list still flags the account even when the file includes it.')
        return _('The payment list flags the account and the bank file leaves it out.')
