"""Company and site settings. A client proposes values, an administrator compares and saves."""
from datetime import date

from odoo import _, fields
from odoo.exceptions import AccessError, UserError

from ..credentials import check_credentials
from ..released import value_key
from .packs import Pack, TimeChecks, _integer, _keys, _step
from .roster_packs import _later
from .time_packs import _date_text
from .setting_adapters import approval_name, approval_person, approval_staff


def _tick(code, message):
    return dict(code=code, message=message)


def _day(value):
    try:
        if isinstance(value, str) and date.fromisoformat(value).isoformat() == value:
            return value
    except ValueError:
        pass
    raise UserError(_('Choose a date.'))


def _check(result):
    if result is False or isinstance(result, dict) and (
            result.get('ok') is False or result.get('error') or result.get('allowed') is False):
        raise UserError(_('Check the settings and try again.'))
    return result


def _whole(label, low, high):
    return dict(label=label, type='number', min=low, max=high, whole=True)


def _choice(label, options):
    return dict(label=label, type='one', choices=options, selection=True)


def _cell(env, spec, value):
    kind = spec['type']
    if kind == 'one':
        if spec.get('selection'):
            if isinstance(value, str) and value in spec['choices']:
                return value
        elif type(value) is bool or value in ('yes', 'no'):
            return value is True or value == 'yes'
    elif kind == 'number':
        return _integer(value, _('%(box)s: enter a whole number from %(low)s to %(high)s.',
                                 box=spec['label'], low=spec['min'], high=spec['max']), spec['min'], spec['max'])
    elif kind == 'person':
        return False if value is False else approval_person(env, env.company, value)
    elif kind == 'people':
        if isinstance(value, list) and len(value) <= 100:
            people = [approval_person(env, env.company, person) for person in value]
            if len(set(people)) == len(people):
                return sorted(people)
    elif kind == 'date':
        return _day(value) if value else False
    elif kind == 'text' and isinstance(value, str) and len(value) <= 500 and '\x00' not in value:
        return value.strip()
    raise UserError(_('Check your answer for %(field)s.', field=spec['label']))


class SetupValues(TimeChecks, Pack):
    # Never expose current settings in client comparisons. JoiningList
    # explicitly prefills only this company's own checklist for editing.
    private_current = True
    own_rights = True
    distinguish_people = False
    shared = False
    model = 'res.config.settings'
    required_fields = ()

    def _yes(self, label):
        # A workbook can be opened in a different language from the request.
        return dict(label=label, type='one', choices={'yes': self.env._('Yes'), 'no': self.env._('No')})

    @property
    def fields(self):
        return tuple(self.choices(self.env.company))

    @property
    def label(self):
        return self.link()['label']

    def link(self):
        link = self.env['pb.cs.plan']._manual_link(self.question)
        if link['context'].get('pb_lens') == 'workspace_settings':
            step = 'ask_hr/ask_hr' if self.name == 'ask_hr_owner' else self.ref
            menu = {'ask_hr': 'home', 'reviews': 'talent', 'learning': 'learning', 'hiring': 'hiring'}
            link.update(settings_menu=menu[step.split('/')[0]], settings_step=step)
        return link

    def available(self):
        return self.model in self.env and all(k in self.env[self.model]._fields for k in self.required_fields)

    def later(self, company):
        if not self.available():
            return dict(_later(_('We will ask this when the setting is available.')),
                        status=self.env._('Not available here'))
        return False

    def role_issue(self):
        return False

    def review_access(self, company):
        if self.env.user.share or not self.env.user.has_group('base.group_system') or self.env.company != company:
            return _('Only a platform administrator can update settings.')
        if not self.available():
            return _('This setting is not available. Ask your administrator to set it up first.')
        try:
            return self.role_issue()
        except UserError:
            return _('Ask someone who can change this setting to check it.')

    def can_open(self, company, payload=None):
        return not self.review_access(company)

    def save_access(self, company, payload, undo=False):
        reason = self.review_access(company)
        if reason or not undo:
            return reason
        try:
            return self.restore_issue(company, payload)
        except UserError as error:
            return str(error)

    def restore_issue(self, company, payload):
        return self.issue(company, payload)

    def person_choices(self, term):
        # Like the approval picker, return only matches for this company.
        if not isinstance(term, str) or len(term.strip()) < 2 or len(term) > 150:
            return []
        name = term.strip().replace('\\', r'\\').replace('%', r'\%').replace('_', r'\_')
        users = approval_staff(self.env, self.env.company, ['|', ('name', 'ilike', name), ('login', '=ilike', name)])
        return [dict(id=user.id, name=user.name) for user in users[:20]]

    def blocked(self, company, payload=None):
        return self.review_access(company) or self.issue(company, payload)

    def issue(self, company, payload):
        return False

    def steps(self, payload):
        return [_step(k, s['label'], s['type'], s.get('choices', {a: b for a, b in s.items()
                                                                  if a not in ('label', 'type')}))
                for k, s in self.choices(self.env.company).items()]

    def client_steps(self, payload):
        steps = self.steps(payload)
        for step in steps:
            if step['control'] in ('people', 'person'):
                value = payload.get(step['id'])
                ids = value if isinstance(value, list) else [value]
                step['choices']['names'] = {uid: approval_name(self.env, self.env.company, uid)
                                            for uid in ids if type(uid) is int and 0 < uid <= 2147483647}
        return steps

    def next_step(self, payload):
        step = super().next_step(payload)
        if not step and self.validate(payload):
            steps = self.steps(payload)
            return steps[-1] if steps else None
        return step

    def _answered(self, key, payload):
        try:
            self.cell(key, self.choices(self.env.company)[key], payload.get(key))
            return True
        except UserError:
            return False

    def cell(self, key, spec, value):
        if value is None and spec['type'] != 'number':
            raise UserError(_('Check your answer for %(field)s.', field=spec['label']))
        return _cell(self.env, spec, value)

    def draft(self, value):
        check_credentials(self.env, value)
        return super().draft(value)

    def clean(self, payload):
        if not self.available():
            raise UserError(_('This setting is not available. Ask your administrator to set it up first.'))
        self.draft(payload)
        return {k: self.cell(k, s, payload.get(k)) for k, s in self.choices(self.env.company).items()}

    def sheet_choices(self):
        # Previous decisions retain their original labels in the document.
        from .question_editor import CHOICES
        return [dict(key=k, label=self.env._(label), usual=False)
                for k, label in CHOICES.get(self.key, [('yes', 'Yes'), ('no', 'No')])]

    def example(self, payload, company, inputs):
        return self.question.example

    def client_example(self, payload, company):
        return ''

    def client_partial_lines(self, payload):
        partial = {}
        for key, spec in self.choices(self.env.company).items():
            if key in payload:
                try:
                    partial[key] = self.cell(key, spec, payload[key])
                except UserError:
                    continue
        return self.lines(partial, self.env.company)

    def person_name(self, company, uid):
        return approval_name(self.env, company, uid, distinguish=self.distinguish_people)

    def lines(self, payload, company):
        lines = []
        for key, spec in self.choices(company).items():
            if key not in payload:
                continue
            value = payload[key]
            if spec['type'] in ('person', 'people'):
                ids = [value] if spec['type'] == 'person' else value
                text = ', '.join(self.person_name(company, uid) for uid in ids if type(uid) is int)
                text = text or spec['empty']
            elif spec['type'] == 'date':
                text = _date_text(self.env, value) if value else ''
            elif type(value) is bool:
                text = (_('Yes') if value else _('No')) if spec['type'] == 'one' else ''
            elif spec['type'] == 'one':
                text = spec['choices'].get(str(value), '')
            else:
                text = str(value)
            lines.append((spec['label'], text))
        return lines

    def current(self, company, payload=None):
        reason = self.review_access(company)
        if reason:
            raise AccessError(reason)
        return self.read(company, payload)

    def compare(self, company, payload):
        result = super().compare(company, payload)
        result['revision_key'] = value_key([result['before'], self.hidden(company, payload)])
        return result

    def confirmation(self, payload, company):
        ticks = []
        if self.shared:
            peers = self._peer_companies(company).sorted('id')
            if peers:
                ticks.append(_tick('site-' + value_key(peers.ids), _(
                    'This also changes the setting for %(names)s.', names=', '.join(peers.mapped('name')))))
        return ticks + self.effects(payload, company)

    def undo_confirmation(self, snapshot, company):
        ticks = self.confirmation(snapshot['value'], company)
        for tick in ticks:
            if tick['code'] == 'rules':
                tick['message'] = _('Undo restores the previous country rules. Courses already assigned stay assigned.')
            else:
                tick['message'] = _('Undo restores the previous setting. %(effect)s', effect=tick['message'])
        return ticks

    def effects(self, payload, company):
        return []

    def _save(self, payload):
        self.write_values(payload)
        return self.target_ids(self.env.company, payload)

    def same_target(self, company, saved, records):
        return self.target_ids(company, saved) == records

    def saved_payload(self, company, value, reviewed):
        return reviewed

    def restore_snapshot(self, company, saved, records, snapshot):
        # Review has checked the administrator, target and saved revision.
        # An exact snapshot need not pass today's client entry rules.
        before = snapshot['value']
        self._check_confirmations(before)
        self.write_values(before)
        self.verify(company, before, saved)
        if self.hidden(company, before) != snapshot.get('hidden', {}):
            raise UserError(_('The earlier value could not be restored. Nothing was changed.'))


class PayAI(SetupValues):
    name = 'payai_actions'
    sensitivity = 'access'
    ref = 'payai_can_act'
    required_fields = ('payai_tier_look', 'payai_tier_prepare', 'payai_tier_decide')

    def usual_values(self, company):
        return dict(look=False, prepare=False)

    def choices(self, company):
        return {'look': self._yes(_('Look things up for staff')), 'prepare': self._yes(_('Prepare changes for someone to check'))}

    def edit(self, payload, changes):
        value = super().edit(payload, changes)
        if value.get('look') == '':
            value.pop('look')
        return value

    def next_step(self, payload):
        # A request about preparation can leave lookup unchanged.
        return super().next_step(payload) if self.validate(payload) else None

    def clean(self, payload):
        # An answer about preparation alone is not permission to turn lookup on.
        _keys(payload, self.fields)
        if 'look' not in payload:
            return {'prepare': self.cell('prepare', self.choices(self.env.company)['prepare'], payload.get('prepare'))}
        value = super().clean(payload)
        if value['prepare'] and not value['look']:
            raise UserError(_('PayAI needs to look things up before it can prepare changes.'))
        return value

    def review_payload(self, company, value, reviewed=None):
        value = self.from_answer(value)
        if 'look' not in value:
            value['look'] = self.current(company)['look']
        return value

    def _reactivates_decisions(self, company, payload):
        return payload and payload.get('look') and company.payai_tier_decide and not self.current(company)['look']

    def restore_issue(self, company, payload):
        # Undo restores the exact earlier switches after the saved state
        # and the hidden decision and voice settings have been checked.
        return False

    def issue(self, company, payload):
        if payload and payload['prepare'] and not (payload['look'] if 'look' in payload else self.current(company)['look']):
            return _('PayAI needs to look things up before it can prepare changes.')
        if self._reactivates_decisions(company, payload):
            return _('PayAI is already allowed to decide here. Turn that on or off in PayAI settings first.')
        return False

    def hidden(self, company, payload):
        # Read-back checks the two controls that set-up must never touch.
        return dict(decide=company.payai_tier_decide, voice=company.payai_voice_go_ahead)

    def saved_hidden(self, company, payload, snapshot):
        current = self.hidden(company, payload)
        if current != snapshot['hidden']:
            raise UserError(_('Check the settings and try again.'))
        return current

    def matches_saved_hidden(self, company, payload, snapshot):
        return self.hidden(company, payload) == snapshot.get('saved_hidden')

    def read(self, company, payload):
        section = _check(self.env[self.model].pb_read_section(self.ref))
        return {key: section['payai_tier_' + key] for key in self.fields}

    def extra_lines(self, company, payload, snapshot=None):
        if company.payai_tier_decide and company.payai_tier_look and payload.get('look'):
            return [('', _('PayAI can already make decisions. This answer leaves that setting alone.'))]
        return []

    def effects(self, payload, company):
        ticks = [_tick('action', _('This starts at once for everyone in %(company)s.', company=company.name))]
        if self._reactivates_decisions(company, payload):
            ticks.append(_tick('decide_again', _('PayAI will be able to decide again.')))
        return ticks

    def write_values(self, payload):
        before = self.current(self.env.company)
        changes = {'payai_tier_' + key: val for key, val in payload.items() if val != before[key]}
        _check(self.env[self.model].pb_save_section(self.ref, changes, in_place=True))


class SheetDetails(SetupValues):
    name = ref = 'sheet_details'
    sensitivity = 'team'
    model = 'pb.updates.desk'

    def usual_values(self, company):
        return dict(on=False)

    def choices(self, company):
        return {'on': self._yes(_('Apply personal details from a sheet without approval'))}

    def role_issue(self):
        if not self.env[self.model]._desk()._may_read() or not self.data()['can_set']:
            return _('Only someone who looks after approvals can change this.')
        return False

    def data(self):
        return _check(self.env[self.model].get_details_now())

    def issue(self, company, payload):
        if self.data()['route'] == 'custom':
            return _('Your company has its own approval steps, so this choice changes nothing.')
        return False

    def read(self, company, payload):
        return dict(on=self.data()['on'])

    def hidden(self, company, payload):
        return dict(route=self.data()['route'])

    def effects(self, payload, company):
        return [_tick('details', _('Job titles, phone numbers and other personal details will change without approval.'))] if payload['on'] else []

    def write_values(self, payload):
        _check(self.env[self.model].set_details_now(payload['on']))


class AskHR(SetupValues):
    name = 'ask_hr_owner'
    sensitivity = 'access'
    ref = 'ask_hr'
    required_fields = ('pb_ask_hr_owner_id',)

    def choices(self, company):
        return {'owner': dict(type='person', label=_('Who answers staff questions'), empty=_('The HR team’s shared list'))}

    def read(self, company, payload):
        person = _check(self.env[self.model].pb_read_section(self.ref))['pb_ask_hr_owner_id']
        return dict(owner=person['id'] if person else False)

    def issue(self, company, payload):
        if payload and payload.get('owner'):
            approval_person(self.env, company, payload['owner'])
        return False

    def extra_lines(self, company, payload, snapshot=None):
        if payload.get('owner'):
            owner = self.env['res.users'].browse(payload['owner']).exists()
            if owner and self.env.ref('hr.group_hr_user') not in owner.all_group_ids:
                if self.env.ref('base.group_system') in owner.all_group_ids:
                    return [('', _('This person is not in HR. They can open questions as an administrator.'))]
                return [('', _('This person is not in HR, so they will be told about a question but cannot open it.'))]
        return []

    def effects(self, payload, company):
        return [_tick('owner', _('New questions go to %(name)s. Older questions stay where they are.',
                                 name=self.lines(payload, company)[0][1]))]

    def write_values(self, payload):
        _check(self.env[self.model].pb_save_section(self.ref, {'pb_ask_hr_owner_id': payload['owner']}, in_place=True))


class PolicyQuestions(SetupValues):
    name = ref = 'policy_questions'
    sensitivity = 'access'
    model = 'pb.policy.desk'

    def usual_values(self, company):
        return dict(on=False)

    def choices(self, company):
        return {'on': self._yes(_('Let staff ask about policies')),
                'person_day': _whole(_('Questions per person each day'), 0, 1000),
                'company_day': _whole(_('Questions per company each day'), 0, 100000)}

    def role_issue(self):
        desk = self.env[self.model]
        if not self.env.user.has_group('hr.group_hr_user') or not desk._can_switch():
            return _('Only an HR manager or a platform administrator with HR access can save this.')
        return False

    def client_steps(self, payload):
        # The page can reveal the extra boxes without a round trip.
        return super().steps(payload)

    def edit(self, payload, changes):
        value = super().edit(payload, changes)
        if value.get('on') in (False, 'no'):
            value = {'on': value['on']}
        return value

    def steps(self, payload):
        steps = super().steps(payload)
        return steps[:1] if payload.get('on') in (False, 'no') else steps

    def clean(self, payload):
        _keys(payload, self.fields)
        if (payload.get('on') is False or payload.get('on') == 'no') and len(payload) == 1:
            return dict(on=False)
        value = super().clean(payload)
        if value['on'] and value['person_day'] > value['company_day']:
            raise UserError(_('One person’s limit cannot exceed the company limit.'))
        return value

    def review_payload(self, company, value, reviewed=None):
        value = self.from_answer(value)
        return value if value['on'] else dict(self.current(company), on=False)

    def undo_blocked(self, company, saved):
        # Readiness is required only for the value being restored.
        return self.review_access(company)

    def issue(self, company, payload):
        if payload and payload['on']:
            data = _check(self.env[self.model].get_desk())
            if not data['ready'] or not data['published']:
                return _('Connect an AI account and publish a policy first.')
        return False

    def read(self, company, payload):
        data = _check(self.env[self.model].get_desk())
        return {key: data[key] for key in self.fields}

    def effects(self, payload, company):
        if not payload['on']:
            return []
        ticks = [_tick('policy', _('Questions and parts of your policies go to your company’s AI service.'))]
        if not payload['person_day']:
            ticks.append(_tick('zero', _('Nobody can ask a question.')))
        return ticks

    def write_values(self, payload):
        desk = self.env[self.model]
        if 'person_day' in payload:
            _check(desk.set_limits(payload['person_day'], payload['company_day']))
        _check(desk.set_switch(payload['on']))


class LearningSite(SetupValues):
    shared = True

    def _save_reviewed(self, value, snapshot):
        self._check_confirmations(value)
        # Keep one site snapshot, even when several companies use this card.
        # Restore only the fields on this answer, never another card's changes.
        if snapshot is not None:
            site = {}
            if 'pb.training' in self.env and self.env['pb.training']._can_set():
                site.update(_check(self.env['pb.training'].settings_get())['values'])
            if 'learn.settings' in self.env and self.env['learn.settings'].can_manage():
                site.update(guide=Guide(self.env, self.question).read(self.env.company, None)['guide'])
            snapshot['learning'] = site
        return self._save(value)


class LearningValues(LearningSite):
    """One read for all the values of a card. Undo never rewrites a sibling card."""
    model = 'pb.training'

    def role_issue(self):
        if not self.env[self.model]._can_set():
            return _('Only the head of training or an administrator can save this.')
        return False

    def number(self, key, label):
        if not self.available():
            return dict(label=label, type='number', disabled=True)
        from odoo.addons.pb_training.models.overview_l6 import SETTINGS
        return _whole(label, *SETTINGS[key][2:])

    def cell(self, key, spec, value):
        if not self.available():
            raise UserError(_('This setting is not available. Ask your administrator to set it up first.'))
        return super().cell(key, spec, value)

    def read(self, company, payload):
        values = _check(self.env[self.model].settings_get())['values']
        return {key: values[key] for key in self.fields}

    def write_values(self, payload):
        _check(self.env[self.model].settings_set(payload))

    def effects(self, payload, company):
        return [_tick('mail', _('These email settings apply from tomorrow.'))]


class CourseReminders(LearningValues):
    name = 'course_reminders'
    sensitivity = 'everyday'
    ref = 'learning/reminders'

    def usual_values(self, company):
        return dict(reminders=True, manager_days=2, hr_days=5)

    def choices(self, company):
        return {'reminders': self._yes(_('Send course reminders')),
                'manager_days': self.number('manager_days', _('Days overdue before telling the manager')),
                'hr_days': self.number('hr_days', _('Days overdue before telling the HR lead'))}

    def client_steps(self, payload):
        return super().steps(payload)

    def steps(self, payload):
        steps = super().steps(payload)
        return steps[:1] if payload.get('reminders') is False or payload.get('reminders') == 'no' else steps

    def edit(self, payload, changes):
        value = super().edit(payload, changes)
        return {'reminders': value['reminders']} if value.get('reminders') is False or value.get('reminders') == 'no' else value

    def clean(self, payload):
        _keys(payload, self.fields)
        if payload.get('reminders') is False or payload.get('reminders') == 'no':
            # Validate access and the switch, but never write hidden day counts.
            self.draft(payload)
            return dict(reminders=self.cell('reminders', self.choices(self.env.company)['reminders'], payload['reminders']))
        return super().clean(payload)

    def review_payload(self, company, value, reviewed=None):
        value = self.from_answer(value)
        return value if value['reminders'] else dict(self.current(company), reminders=False)


class CertificateReminders(LearningValues):
    name = 'certificate_reminders'
    sensitivity = 'everyday'
    ref = 'learning/reminders'

    def usual_values(self, company):
        return dict(cert_reminders=True, renew_before=60)

    def choices(self, company):
        return {'cert_reminders': self._yes(_('Send certificate reminders')),
                'renew_before': self.number('renew_before', _('Days before expiry to start renewal'))}

    def extra_lines(self, company, payload, snapshot=None):
        if payload['cert_reminders'] and not self.env[self.model].settings_get()['values']['reminders']:
            return [('', _('Certificate reminders wait until course reminders are on.'))]
        return []


class CourseLimit(LearningValues):
    name = 'course_limit'
    sensitivity = 'everyday'
    ref = 'learning/reminders'

    def usual_values(self, company):
        return dict(enforce_cap=500)

    def choices(self, company):
        return {'enforce_cap': self.number('enforce_cap', _('Most required courses in one morning'))}

    def effects(self, payload, company):
        return [_tick('assign', _('Up to %(count)s courses may be assigned in one morning.', count=payload['enforce_cap']))]


class CourseFeedback(LearningValues):
    name = 'course_feedback'
    sensitivity = 'everyday'
    ref = 'learning/feedback'

    def usual_values(self, company):
        return dict(feedback_on=True, followup_on=True, followup_days=30)

    def choices(self, company):
        return {'feedback_on': self._yes(_('Ask for course feedback')),
                'followup_on': self._yes(_('Ask the manager if the course made a difference')),
                'followup_days': self.number('followup_days', _('Days after the course ends before asking the manager'))}


class TrainingReports(LearningValues):
    name = 'training_reports'
    sensitivity = 'access'
    ref = 'learning/report_pack'

    def choices(self, company):
        return {'report_pack': self._yes(_('Send training reports')),
                'report_pack_period': _choice(_('How often'), {'weekly': _('Weekly'), 'monthly': _('Monthly')}),
                'report_pack_email': dict(type='emails', label=_('Work email addresses'))}

    def cell(self, key, spec, value):
        if key != 'report_pack_email':
            return super().cell(key, spec, value)
        if self.available() and isinstance(value, str) and len(value) <= 6000 and '\x00' not in value:
            from odoo.addons.pb_training.models.overview_l6 import EMAIL_RE, split_emails
            from odoo.addons.pb_training.models.pack import MAIL_CAP
            addresses = split_emails(value)
            if len(addresses) <= MAIL_CAP and all(EMAIL_RE.fullmatch(a) for a in addresses):
                return ', '.join(addresses)
        raise UserError(_('Check the work email addresses and the number of recipients.'))

    def clean(self, payload):
        value = super().clean(payload)
        if value['report_pack'] and not value['report_pack_email']:
            raise UserError(_('Enter a work email address.'))
        return value

    def effects(self, payload, company):
        if payload['report_pack']:
            if not payload['report_pack_email']:
                return [_tick('report', _('Reports will be on, but nobody will receive them.'))]
            return [_tick('report', _('From tomorrow, reports go to %(emails)s.', emails=payload['report_pack_email']))]
        return super().effects(payload, company)


class Guide(LearningSite):
    name = 'learning_guide'
    sensitivity = 'everyday'
    ref = 'settings'
    model = 'learn.settings'

    def usual_values(self, company):
        return dict(guide=True)

    def choices(self, company):
        return {'guide': self._yes(_('Show help in Payobook'))}

    def read(self, company, payload):
        switches = _check(self.env[self.model].get_switches())
        for item in switches:
            if item['key'] == 'guide':
                return dict(guide=item['on'])
        raise UserError(_('Check the settings and try again.'))

    def write_values(self, payload):
        _check(self.env[self.model].set_switch('guide', payload['guide']))


class CountryCourses(SetupValues):
    name = 'country_courses'
    sensitivity = 'everyday'
    ref = 'learning/country_packs'
    model = 'pb.training'

    def role_issue(self):
        try:
            self.env[self.model]._require_manager()
        except AccessError:
            return _('Only a training manager can save this.')
        return False

    def choices(self, company):
        if not self.available():
            return {}
        from odoo.addons.pb_training.models.requirement import PACKS
        countries = self.env['res.country'].search([('code', 'in', [p['country'] for p in PACKS])])
        names = {c.code: c.name for c in countries}
        return {p['cc']: self._yes(names.get(p['country'], p['country'])) for p in PACKS}

    def clean(self, payload):
        if not self.available():
            raise UserError(_('This setting is not available. Ask your administrator to set it up first.'))
        return super().clean(payload)

    def read(self, company, payload):
        rules = self.env['pb.training.requirement']
        return {cc: rules._pack_is_on(cc, company) for cc in self.fields}

    def hidden(self, company, payload):
        from odoo.addons.pb_training.models.requirement import PACKS
        rules = self.env['pb.training.requirement'].with_context(active_test=False).search([
            ('company_id', '=', company.id), ('pack_key', 'in', [p['key'] for p in PACKS])], order='id')
        return dict(rules=[[r.id, str(r.write_date), r.active, r.pack_paused, r.auto_assign] for r in rules])

    def effects(self, payload, company):
        from odoo.addons.pb_training.models.requirement import PACK_BY_CC
        before = self.current(company)
        choices = self.choices(company)
        rules = self.env['pb.training.requirement'].with_context(active_test=False)
        ticks = []
        for cc, on in payload.items():
            if not on or before[cc]:
                continue
            key = PACK_BY_CC[cc]['key']
            count = rules.search_count([
                ('company_id', '=', company.id), ('pack_key', '=', key), ('pack_paused', '=', True),
                ('auto_assign', '=', True), ('channel_id', '!=', False), ('rule_id', '=', False),
                ('schedule_id', '=', False), ('ratio_people', '=', 0),
                ('code', 'in', rules._templates(key).mapped('code'))])
            if count:
                country = choices[cc]['label']
                message = (_('%(country)s — 1 rule will assign courses automatically from tomorrow.', country=country)
                           if count == 1 else _('%(country)s — %(count)s rules will assign courses automatically from tomorrow.',
                                               country=country, count=count))
                ticks.append(_tick('auto-%s-%s' % (cc, count), message))
        return ticks or [_tick('rules', _('Adding rules assigns nobody. Check each rule before turning on automatic assignments.'))]

    def write_values(self, payload):
        before = self.current(self.env.company)
        for cc, on in payload.items():
            if before[cc] != on:
                _check(self.env[self.model].switch_pack(cc, on))

    def restore_snapshot(self, company, saved, records, snapshot):
        # The service puts new copies away, keeping their history.
        self._check_confirmations(snapshot['value'])
        self.write_values(snapshot['value'])
        self.verify(company, snapshot['value'], saved)


class Hiring(SetupValues):
    model = 'pb.hiring'
    ref = 'hiring/hiring_setup'

    def role_issue(self):
        if not self.env[self.model]._can_write():
            return _('Only the talent lead can save this.')
        return False

    def act(self, verb, *, lang=None, **values):
        board = self.env[self.model]
        if lang:
            board = board.with_context(lang=lang)
        return _check(board.act(verb, values))


class HiringSwitches(Hiring):
    name = 'interview_rules'
    sensitivity = 'team'
    shared = True

    def usual_values(self, company):
        return dict(line_managers_move=False, note_sharing=False, interview_lock=True)

    def choices(self, company):
        return {'line_managers_move': self._yes(_('Managers can move candidates for their own roles')),
                'note_sharing': self._yes(_('Let recruiters share notes with managers or panellists')),
                'interview_lock': self._yes(_('Wait for the last interview result before moving a candidate forward'))}

    def read(self, company, payload):
        from odoo.addons.pb_hiring.models.board_p1 import SWITCHES
        from odoo.addons.pb_hiring.models.hiring_common import flag
        return {key: flag(self.env, SWITCHES[key]) for key in self.fields}

    def effects(self, payload, company):
        ticks = []
        if payload['line_managers_move']:
            ticks.append(_tick('move', _('Managers can move candidates for their own roles')))
        if payload['note_sharing'] and not self.current(company)['note_sharing']:
            ticks.append(_tick('notes', _('Notes shared earlier can be read again by the people they were shared with.')))
        return ticks

    def write_values(self, payload):
        before = self.current(self.env.company)
        for key, on in payload.items():
            if before[key] != on:
                self.act('set_switch', key=key, on=on)


class AgencyWait(Hiring):
    name = 'agency_wait'
    sensitivity = 'everyday'
    shared = True

    def usual_values(self, company):
        return dict(months=6)

    def choices(self, company):
        return {'months': _whole(_('Months an agency must wait'), 1, 36)}

    def read(self, company, payload):
        from odoo.addons.pb_hiring.models.agency_p7 import COOLING_DEFAULT, P_COOLING_MONTHS
        from odoo.addons.pb_hiring.models.hiring_common import number
        return dict(months=number(self.env, P_COOLING_MONTHS, COOLING_DEFAULT) or COOLING_DEFAULT)

    def write_values(self, payload):
        self.act('p7_cooling', **payload)


class BudgetPeople(Hiring):
    name = 'budget_people'
    sensitivity = 'access'

    def choices(self, company):
        return {'people': dict(type='people', label=_('Who is told when a hiring request goes over budget'), empty=_('No extra people'))}

    def read(self, company, payload):
        return dict(people=sorted(company.with_env(self.env).with_context(active_test=False).pb_budget_flag_user_ids.ids))

    def issue(self, company, payload):
        for uid in (payload or {}).get('people', []):
            approval_person(self.env, company, uid)
        return False

    def effects(self, payload, company):
        return [_tick('budget', _('These people are told. Nothing waits for them.'))]

    def write_values(self, payload):
        self.act('set_budget_people', user_ids=payload['people'])


class JoiningPapers(Hiring):
    name = 'joining_papers'
    shared = True  # Document timing and automatic invitations affect every company.
    sensitivity = 'everyday'

    def available(self):
        return super().available() and 'pb.joining.board' in self.env

    def role_issue(self):
        if not self.env['pb.joining.board']._can_manage():
            return _('Only the HR team can change joining details.')
        return super().role_issue()

    def choices(self, company):
        if not self.available():
            return {}
        from odoo.addons.pb_hiring.models.hiring_common import DOCREQ_TRIGGERS
        labels = {'before_offer': _('When the offer is drafted'),
                  'on_check_clear': _('When the background check is clear'),
                  'on_accept': _('When the candidate accepts the offer')}
        options = {key: labels.get(key) or self.env._(label) for key, label in DOCREQ_TRIGGERS}
        return {'trigger': _choice(_('When to ask for papers'), options),
                'auto_invite': self._yes(_('Send an invitation when an offer is signed')),
                'place': dict(type='text', label=_('Where to go on the first day')),
                'bring': dict(type='text', label=_('What to bring'))}

    def read(self, company, payload):
        from odoo.addons.pb_hiring.models.hiring_common import P_DOCREQ_TRIGGER, text
        data = _check(self.env['pb.joining.board'].settings())
        return dict(trigger=text(self.env, P_DOCREQ_TRIGGER), auto_invite=data['auto_invite'],
                    place=data['pb_joining_day_place'], bring=data['pb_joining_day_bring'])

    def confirmation(self, payload, company):
        before = self.current(company)
        ticks = []
        if any(before[k] != payload[k] for k in ('trigger', 'auto_invite')):
            peers = self._peer_companies(company).sorted('id')
            if peers:
                ticks.append(_tick('site-' + value_key(peers.ids), _(
                    'The timing and invitation settings also apply to %(names)s.', names=', '.join(peers.mapped('name')))))
        if before['trigger'] != payload['trigger']:
            ticks.append(_tick('papers', _('Candidates will get an email asking for papers at this point.')))
        if payload['auto_invite'] and not before['auto_invite']:
            ticks.append(_tick('invite', _('New joiners will get an invitation by email.')))
        return ticks

    def write_values(self, payload):
        before = self.current(self.env.company)
        if before['trigger'] != payload['trigger']:
            self.act('set_docreq_trigger', key=payload['trigger'])
        changes = {field: payload[key] for key, field in (
            ('auto_invite', 'auto_invite'), ('place', 'pb_joining_day_place'), ('bring', 'pb_joining_day_bring'))
            if payload[key] != before[key]}
        if changes:
            _check(self.env['pb.joining.board'].settings(changes))


class ReviewForm(SetupValues):
    model = 'pb.review.forms'
    ref = 'reviews/review_forms'

    def role_issue(self):
        if not self.env[self.model]._hr_lead():
            return _('Only the talent lead can save this.')
        return False

    def forms(self, company):
        if not self.available():
            return []
        # A scoped client plan can offer year names. The saving administrator
        # must independently find the form using their own record rules.
        return self.env['pb.review.form'].search(self._open_forms(company))

    def _open_forms(self, company):
        return [('company_id', '=', company.id), ('cycle_id.state', '!=', 'closed')]

    def later(self, company):
        reason = super().later(company)
        if reason:
            return reason
        # Ask only whether a form exists, so the plan, the client's pages and the
        # review count the same questions whatever the reader may open.
        if not self.env['pb.review.form'].sudo().search_count(self._open_forms(company), limit=1):
            return _later(_('Start a review form for an open or planned goal year in Talent first.'))
        return reason

    def choices(self, company):
        try:
            years = {str(f.cycle_id.id): f.cycle_id.name for f in self.forms(company)}
        except AccessError:
            years = {}
        return {'cycle': _choice(_('Goal year'), years)}

    def cell(self, key, spec, value):
        if key == 'cycle' and type(value) is int:
            value = str(value)
        return super().cell(key, spec, value)

    def form(self, company, payload):
        for form in self.forms(company):
            if str(form.cycle_id.id) == payload.get('cycle'):
                return form
        raise UserError(_('Start a review form for an open or planned goal year in Talent first.'))

    def target_ids(self, company, payload):
        return self.form(company, payload).ids

    def read(self, company, payload):
        if not payload:
            forms = self.forms(company)
            if len(forms) != 1:
                return None
            payload = dict(cycle=str(forms.cycle_id.id))
        form = self.form(company, payload)
        data = {key: form[key] for key in self.fields if key != 'cycle'}
        if data.get('reveal_date'):
            data['reveal_date'] = str(data['reveal_date'])
        return dict(data, cycle=payload['cycle'])

    def write_values(self, payload):
        form = self.form(self.env.company, payload)
        # Never let studio_save fall through to its create-a-form branch.
        self.env.cr.execute('SELECT id FROM pb_review_form WHERE id = %s FOR UPDATE', [form.id])
        if not self.env.cr.fetchone():
            raise UserError(_('Start a review form for an open or planned goal year in Talent first.'))
        form.invalidate_recordset()
        if self.env[self.model]._form_of(form.cycle_id) != form or form.cycle_id.state == 'closed':
            raise UserError(_('Choose a goal year that is still open.'))
        changes = {k: v for k, v in payload.items() if k != 'cycle'}
        _check(self.env[self.model].studio_save(form.cycle_id.id, changes))


class ReviewScores(ReviewForm):
    name = 'review_scores'
    sensitivity = 'pay'

    def choices(self, company):
        return dict(super().choices(company), share_goals=_whole(_('Goals (%)'), 0, 100),
                    share_skills=_whole(_('Skills (%)'), 0, 100),
                    share_questions=_whole(_('Questions (%)'), 0, 100))

    def clean(self, payload):
        value = super().clean(payload)
        if sum(v for k, v in value.items() if k != 'cycle') != 100:
            raise UserError(_('The three percentages must add up to 100.'))
        return value

    def issue(self, company, payload):
        if payload:
            form = self.form(company, payload)
            if form.locked_at or form.state != 'draft':
                return _('This form is already in use. Choose a draft form.')
        return False

    def effects(self, payload, company):
        return [_tick('score', _('This changes the score used for pay reviews.'))]


class ReviewDate(ReviewForm):
    name = 'review_date'
    sensitivity = 'access'

    def lines(self, payload, company):
        lines = super().lines(payload, company)
        if payload.get('cycle'):
            try:
                form = next((f for f in self.forms(company) if str(f.cycle_id.id) == payload['cycle']), None)
            except AccessError:
                return lines
            if form:
                lines.insert(0, (self.env._('Review form'), form.name))
        return lines

    def choices(self, company):
        modes = {}
        if self.available():
            from odoo.addons.pb_review_forms.models.rf_common import REVEAL_MODES
            modes = {key: self.env._(label) for key, label in REVEAL_MODES if key in ('manager_done', 'date')}
        return dict(super().choices(company), reveal=_choice(_('When staff see reviews'), modes),
            reveal_date=dict(type='date', label=_('Date staff can see the review')))

    def client_steps(self, payload):
        # The page can reveal the extra boxes without a round trip.
        return super().steps(payload)

    def edit(self, payload, changes):
        value = super().edit(payload, changes)
        if value.get('reveal') != 'date':
            value.pop('reveal_date', None)
        return value

    def steps(self, payload):
        steps = super().steps(payload)
        return steps if payload.get('reveal') == 'date' else steps[:2]

    def clean(self, payload):
        _keys(payload, self.fields)
        value = super().clean(dict(payload, reveal_date=payload.get('reveal_date') or False))
        if value['reveal'] == 'date' and not value['reveal_date']:
            raise UserError(_('Choose a date.'))
        if value['reveal'] != 'date':
            value['reveal_date'] = False
        return value

    def effects(self, payload, company):
        if payload['reveal'] == 'manager_done' or (
                payload['reveal'] == 'date' and payload['reveal_date']
                and _day(payload['reveal_date']) <= str(fields.Date.context_today(self.env[self.model]))):
            count = self.env['pb.review.entry'].search_count([
                ('form_id', '=', self.form(company, payload).id), ('released_at', '=', False), ('mgr_state', '=', 'done')])
            if count == 1:
                return [_tick('show-1', _('1 finished review can be read by the employee straight away. Undo cannot hide it again.'))]
            if count:
                return [_tick('show-%s' % count, _(
                    '%(count)s finished reviews can be read by their employees straight away. Undo cannot hide them again.',
                    count=count))]
        return []
