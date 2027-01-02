"""Question packs. Reads are scoped to the answer being compared, never to a
company, record id or saved snapshot supplied by a review RPC.
"""
import re
from collections import Counter
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from odoo import _, fields
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL

from ..released import numbered
from .setting_adapters import Approval, SettingAdapter


_PACKS = {}


def pack_for(env, question):
    cls = _PACKS.get(question.adapter_key)
    return cls(env, question) if cls else None


def _integer(value, message, minimum=1, maximum=2147483647):
    if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 10:
        value = int(value)
    if type(value) is not int or not minimum <= value <= maximum:
        raise UserError(message)
    return value


def _keys(obj, allowed):
    if not isinstance(obj, dict) or obj.keys() - set(allowed):
        raise UserError(_('Check the answer and try again.'))


def _step(key, question, control, choices, hint=''):
    return dict(id=key, question=question, control=control, choices=choices, hint=hint)


def _text(lines):
    return '\n'.join(' · '.join(filter(None, line)) for line in lines)


class QuotedNumbers:
    """Compare quantities, never digits in JSON keys, IDs or inferred bands."""
    number = r'(?<![\d.])(?:\d+(?:[.,]\d+)?|\.\d+)(?!\d)'
    words = {'one': 1, 'an': 1, 'two': 2, 'three': 3, 'four': 4, 'half': .5}

    def __init__(self, quote):
        quote = quote.casefold()
        self.times = set(re.findall(r'\b(\d{1,2}):(\d{2})\b', quote))
        quote = re.sub(r'\b\d{1,2}:\d{2}\b', '', quote)
        self.numbers = Counter()
        self.hours = Counter()
        self.minutes = Counter()
        for match in re.finditer(
                rf"({self.number}|\bhalf(?: an?)?|\bone|\ban|\btwo|\bthree|\bfour)"
                r"(?:[ -]*(hours?|hrs?|h|minutes?|mins?|m)\b)?", quote):
            raw, unit = match.groups()
            if raw[0].isalpha():
                if not unit:
                    continue
                raw = str(self.words[raw.split()[0]])
            n = Decimal(raw.replace(',', '.'))
            if not unit:
                self.numbers[n] += 1
            elif unit.startswith('h'):
                self.hours[n] += 1
            else:
                self.minutes[n] += 1
        if re.search(r'\b(?:no|without an?) (?:unpaid )?break\b', quote):
            self.minutes[Decimal(0)] += 1

    def has(self, value, unit=None, thresholds=()):
        if value in (None, ''):
            return True
        n = Decimal(str(value))
        if unit == 'hours':
            # "30 minutes late" alone cannot also justify a half-hour penalty.
            return (n in self.hours or self.minutes[n * 60] > int(n * 60 in thresholds)
                    or self.numbers[n] > int(n in thresholds))
        if unit == 'minutes':
            return n in self.minutes or n in self.numbers
        return n in self.numbers


class Pack(SettingAdapter):
    review = True
    fields = ()
    later_group = None
    resolve_people = None
    sensitivity = 'team'
    shared = False
    own_rights = False
    # A match alone can reveal a private setting, even without a comparison.
    private_current = False
    usual = None

    def _usual_read(self, key, read):
        """Shared only by the short-lived packs for one plan render."""
        cache = getattr(self, '_usual_cache', None)
        if cache is None:
            return read()
        if key not in cache:
            cache[key] = read()
        return cache[key]

    def usual_preview(self, raw):
        return self.from_answer(self.clean(raw))

    def usual_current(self, company):
        return self.current(company)

    def usual_values(self, company):
        return None

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if cls.__dict__.get('name'):
            _PACKS[cls.__dict__.get('adapter_key', cls.name)] = cls

    def later(self, company):
        """Return client, administrator and workbook messages while deferred."""
        return False

    def screen(self, company):
        return self.link()

    def client_safe_reason(self, reason):
        # Administrator messages may name other companies, employees or records.
        return False

    def blocked(self, company, payload=None):
        if self.model not in self.env:
            return _('This setting is not available. Ask your administrator to set it up first.')
        return False

    def _blocked_at(self, reason, action=None):
        destination = self.env.ref(action or self.action, raise_if_not_found=False)
        if destination:
            return _('%(reason)s Open %(title)s to fix it.', reason=reason, title=destination.sudo().name)
        return reason

    def warnings(self, payload, company):
        return []

    def confirmation(self, payload, company):
        return []

    def undo_confirmation(self, snapshot, company):
        return self.confirmation(snapshot['value'], company)

    def review_link(self, company, payload):
        return self.link()

    def no_change(self, payload):
        return False

    def review_access(self, company):
        """Reason the reviewer may see the answer but not the setting."""
        return False

    def invalid_review(self, company, value):
        """Optional current reason and destination for a formerly valid answer."""
        return False

    def _peer_companies(self, company):
        # Leave set-up's home-country filter is tenant-wide. Every active
        # company can use a shared kind, even before it has a path assignment.
        return self._usual_read(('peers', company.id), lambda: self.env['res.company'].sudo().with_context(
            active_test=True).search([('id', '!=', company.id)]))

    def _has_access(self, records, *operations):
        try:
            for operation in operations:
                if not self.env['ir.model.access'].check(records._name, operation, raise_exception=False):
                    return False
                records.with_env(self.env).check_access(operation)
            return True
        except AccessError:
            return False

    def can_open(self, company, payload=None):
        return self.model in self.env

    def save_access(self, company, payload, undo=False):
        return False

    def not_set_yet(self, company):
        return False

    def client_help(self):
        return self.question.detail, self.question.example

    def client_request_option(self):
        return False

    def client_lines(self, payload, company, added=None):
        return self.lines(payload, company)

    def client_part_lines(self, step, payload, added=None):
        return []

    def added_bands(self, raw, value, previous=None):
        return {}

    def sheet_choice(self, key):
        return self.from_answer({'choice': key})

    def sheet_choices(self):
        return []

    def target_ids(self, company, payload):
        return [company.id]

    def hidden(self, company, payload):
        """Values the save service can change even though the control is off."""
        return {}

    def saved_hidden(self, company, payload, snapshot):
        return self.hidden(company, payload)

    def matches_saved_hidden(self, company, payload, snapshot):
        return self.saved_hidden(company, payload, snapshot) == snapshot.get('saved_hidden', {})

    def review_snapshot(self, requirement):
        return requirement.before or {}

    def previous_text(self, value):
        return self.question._legacy_summary(value)

    def read_answer(self, value):
        """Return editable fields only. The original stays on the answer."""
        try:
            return self.from_answer(value)
        except UserError:
            return value if isinstance(value, dict) and not numbered(value) and value.keys() <= set(self.fields) else {}

    def supported(self, raw, quote):
        return True

    def follow_up(self, raw, quote):
        return None

    def draft(self, value):
        _keys(value, self.fields)
        return value

    def from_answer(self, value):
        """Only explicit, column-aware converters may consume numbered rows."""
        if numbered(value) or (isinstance(value, dict) and ('choice' in value or 'words' in value)):
            raise UserError(_('Check the answer and try again.'))
        return self.clean(value)

    def validate(self, payload):
        try:
            self.from_answer(payload)
        except UserError as error:
            return [str(error)]
        return []

    def preview(self, payload):
        try:
            return _text(self.lines(self.from_answer(payload), self.env.company))
        except UserError:
            return self.previous_text(payload) or _('Please answer this question again.')

    def edit(self, payload, changes):
        _keys(payload, self.fields)
        _keys(changes, self.fields)
        return {**payload, **changes}

    def next_step(self, payload):
        for step in self.steps(payload):
            if not self._answered(step['id'], payload):
                return step
        return None

    def _answered(self, key, payload):
        try:
            self.clean(payload)
            return True
        except UserError:
            return False

    def client_steps(self, payload):
        """Describe the controls without coupling the page to particular settings."""
        return self.steps(payload)

    def client_next_step(self, payload):
        return self.next_step(payload)

    def client_parts(self, payload):
        return [step for step in self.client_steps(payload)
                if self._answered(step['id'], payload)]

    def client_partial_lines(self, payload):
        """Describe known answers even when another input is still needed."""
        lines = []
        for step in self.client_parts(payload):
            value = payload.get(step['id'])
            choices = step['choices']
            if step['control'] == 'one':
                text = choices.get(value, '')
                text = text.get('label', '') if isinstance(text, dict) else text
            elif step['control'] == 'several':
                text = choices['all'] if value == 'all' else ', '.join(
                    choices[key] for key in value if key in choices)
            elif step['control'] == 'ordered':
                text = (' → '.join(choices['kinds'].get(row['kind'], '') for row in value)
                        if value else choices.get('empty', ''))
            elif step['control'] == 'number':
                text = str(value)
            elif step['control'] == 'optional_number':
                text = choices['off'] if value is False else str(value)
            else:
                part_lines = self.client_part_lines(step, payload)
                text = _text(part_lines) if part_lines else self.preview(payload)
            if text:
                lines.append((step['question'], text))
        return lines or [('', self.preview(payload))]

    def validate_client_step(self, changes, value):
        key = next(iter(changes))
        if not self._answered(key, value):
            self.clean(value)

    def client_example(self, payload, company):
        return self.example(payload, company, {})

    def example_fields(self, payload, company):
        return []

    def read_parts(self, raw, quote, existing=None):
        """Accept only fields which can be independently checked against the source."""
        _keys(raw, self.fields)
        if not self.supported(raw, quote):
            return {}
        return self.clean(raw)

    def focused_read_parts(self, raw, quote, existing):
        return self.read_parts(raw, quote, existing)

    def merge_read_parts(self, accepted, parts):
        if any(k in accepted and accepted[k] != v for k, v in parts.items()):
            return None
        return {**accepted, **parts}

    def finish_read_parts(self, value, accepted):
        return self.draft(self.edit(value, accepted))

    def equal(self, a, b):
        return a is not None and b is not None and a == b

    @staticmethod
    def recorded_match(requirement):
        # A match has no settings write to preserve. Its status depends on
        # today's comparison, unlike a confirmed change with an undo snapshot.
        return requirement.decision == 'updated' and bool((requirement.before or {}).get('already'))

    def match_equal(self, current, reviewed):
        # Only for a recorded match. Save verification and Undo stay strict.
        # Keep sequences such as approval steps, weekdays and rotation days in order.
        def normal(value, key=None):
            if isinstance(value, dict):
                return {k: normal(v, k) for k, v in value.items()}
            if isinstance(value, (list, tuple)):
                items = [normal(v) for v in value]
                if key in ('rows', 'kinds', 'keys', 'roles') or (key == 'steps' and self.name == 'leave_service_steps'):
                    return sorted(items, key=lambda item: repr(sorted(item.items()) if isinstance(item, dict) else item))
                return items
            if isinstance(value, date):
                return str(value)
            if isinstance(value, float) and value.is_integer():
                return int(value)
            return False if value is None else value

        if current is None or not reviewed:
            return False
        same = self.equal(current, reviewed)
        # Workflow definitions have their own normaliser for conditions and step order.
        if same or self.name == 'approval_route':
            return same
        return self.equal(normal(current), normal(reviewed))

    def client_match(self, company, decision):
        # The scoped plan supplies this revision. Never accept employee IDs,
        # approval decisions or pay scheme bindings from the browser.
        if (self.model not in self.env or not decision.reviewed or self.private_current
                or decision.answer_id.plan_id.company_id != company or decision.answer_id.question_id != self.question
                or decision.revision != decision.answer_id.revision or not self.recorded_match(decision)):
            return None, False
        try:
            current = self.current(company, decision.reviewed)
            # Only a completed, positive comparison can keep a recorded match.
            return current, self.match_equal(current, decision.reviewed) is True
        except (UserError, LookupError, ValueError, StopIteration):
            # A record may have gone away, become inaccessible or changed name.
            # Keep details of the failed lookup off the client page.
            return None, False

    def comparison_value(self, stored):
        # Convert old workbook cells and choices only. A structured revision
        # may refer to archived records and must never be validated again.
        legacy = ('choice' in stored or ('rows' in stored and 'rows' not in self.fields)
                  or any(isinstance(row, dict) and ('0' in row or (self.name == 'shifts' and 'break' in row))
                         for row in stored.get('rows') or []))
        if legacy:
            try:
                return self.from_answer(stored)
            except UserError:
                pass
        return stored

    def prefill(self, company):
        return {}

    def unreadable(self, company, payload):
        return [('', self.blocked(company, payload) or _('The current setting cannot be shown reliably. You cannot undo this change here.'))]

    def review_payload(self, company, value, reviewed=None):
        return self.from_answer(value)

    def saved_payload(self, company, value, reviewed):
        return self.review_payload(company, value, reviewed)

    def released_correction(self, value, reviewed):
        if not reviewed or reviewed == value:
            return False
        # A released choice and its saved setting can mean exactly the same
        # thing. Employee ids added when matching names are not client edits.
        def meaning(raw):
            data = self.comparison_value(raw or {})
            if self.name in ('week_people', 'late_groups') and isinstance(data.get('rows'), list):
                return self._client(data)
            return data

        try:
            original, saved = meaning(value), meaning(reviewed)
            return original != saved and not self.match_equal(original, saved)
        except (UserError, AccessError, KeyError, TypeError, ValueError, AttributeError):
            return reviewed != value

    def review_cells(self, company, before, after):
        """Optional, read-only presentation of changed cells grouped by record."""
        return []

    def review_notes(self, payload, after_lines):
        return []

    def extra_lines(self, company, payload, snapshot=None):
        return []

    def client_extra_lines(self, company, payload, snapshot=None):
        return self.extra_lines(company, payload, snapshot)

    def compare(self, company, payload):
        reason = self.blocked(company, payload)
        before = self.current(company, payload) if self.model in self.env else None
        lines = self.lines(before, company) if before is not None else self.unreadable(company, payload)
        # The review already shows the blocking message below the comparison.
        if reason and lines == [('', reason)]:
            lines = []
        return dict(before=before, before_lines=lines,
                    after_lines=self.lines(payload, company) + self.extra_lines(company, payload),
                    blocked=reason, already=self.equal(before, payload))

    def _clean_for_save(self, payload):
        return self.clean(payload)

    def apply(self, payload, company, *, snapshot=None):
        if company != self.env.company or self.env.user.share or not self.env.user.has_group('base.group_system'):
            raise AccessError(_('Only a platform administrator can update settings.'))
        if self.env['pb.cs.plan']._is_live():
            raise UserError(_('This company is already live. Make changes in Settings.'))
        value = self._clean_for_save(payload)
        reason = self.blocked(company, value) or self.save_access(company, value)
        if reason:
            raise UserError(reason)
        return self._save_reviewed(value, snapshot)

    def _save_reviewed(self, value, snapshot):
        return self._save(value)

    def undo_blocked(self, company, saved):
        return self.blocked(company, saved)

    def undo_issue(self, company, snapshot):
        return False

    def can_restore(self, snapshot):
        return snapshot.get('value') is not None

    def restore_snapshot(self, company, saved, records, snapshot):
        before = snapshot['value']
        hidden = snapshot.get('hidden', {})
        self.restore(company, before, saved, records, hidden)
        self.verify(company, before, saved)
        if self.hidden(company, before) != hidden:
            raise UserError(_('The earlier value could not be restored. Nothing was changed.'))

    def verify(self, company, expected, scope):
        actual = self.current(company, scope)
        if not self.equal(expected, actual):
            found = self.lines(actual, company) if actual is not None else self.unreadable(company, scope)
            raise UserError(_('Nothing was saved. Expected %(expected)s. Found %(found)s.',
                              expected=_text(self.lines(expected, company)), found=_text(found)))
        return actual

    def restore(self, company, before, saved, records, hidden):
        self.apply(before, company)

    def same_target(self, company, saved, records):
        return True


class TimeChecks:
    confirmations = ()

    def _checked(self, result):
        if isinstance(result, dict) and result.get('error'):
            message = str(result['error'])
            if '_' in message or 'odoo' in message.lower() or 'Traceback' in message:
                message = _('Check the settings and try again.')
            raise UserError(message)
        return result

    def _check_confirmations(self, value):
        # Recount on both save and undo. Bulk saves never carry ticks.
        for warning in self.confirmation(value, self.env.company):
            if warning['code'] not in self.confirmations:
                raise UserError(warning['message'])

    def _save_reviewed(self, value, snapshot):
        self._check_confirmations(value)
        return self._save(value)


class SchemeHistory:
    # Only bind the per-request presenter for a saved revision. Drafts and
    # replacement answers always start with a new instance.
    saved_records = None
    saved_schemes = ()
    saved_match = False
    reopened_match = False

    def bind_history(self, requirement):
        if requirement.decision == 'updated':
            self.saved_records = requirement.records or []
            self.saved_schemes = (requirement.before or {}).get('schemes', [])
            self.saved_match = bool((requirement.before or {}).get('already'))
        return self


class SchemeCalendar(SchemeHistory, TimeChecks, Pack):
    """One draft, with independent snapshots for the two calendar answers."""
    model = 'pb.blueprint.studio'
    ref = 'guided_setup'
    action = 'pb_blueprint.action_pb_blueprint'

    @property
    def label(self):
        return _('Payroll › Set up pay › Calendar')

    def _has_scheme(self, company):
        return 'hr.formula.config' in self.env and self.env['hr.formula.config'].sudo().with_context(
            active_test=False).search_count([('company_id', '=', company.id), ('parent_branch_id', '=', False)], limit=1)

    def later(self, company):
        if not self._has_scheme(company):
            return dict(client=_('We will ask this after your pay set-up has started.'),
                        admin=_('Not asked yet: there is no draft pay scheme.'),
                        workbook=_('We left out the payday answer because pay set-up has not started.'))
        return False

    def scheme_snapshot(self, company, payload):
        scheme = self._schemes(company)
        return [dict(id=scheme.config_id.id, name=scheme.config_id.name, blueprint=scheme.id)]

    def _schemes(self, company):
        domain = [('company_id', '=', company.id), ('config_id.parent_branch_id', '=', False)]
        if self.saved_records is None:
            domain.append(('config_id.state', '=', 'draft'))
        else:
            domain.append(('id', 'in', self.saved_records))
            if self.saved_schemes:
                saved = self.saved_schemes[0]
                domain.extend([('config_id', '=', saved['id']), ('id', '=', saved['blueprint'])])
        return self.env['pb.formula.blueprint'].sudo().search(domain, limit=2)

    def undo_issue(self, company, snapshot):
        return self.blocked(company)

    def link(self):
        link = super().link()
        if self.saved_records is not None and self._edit_problem(self.env.company):
            link['action'] = False
        elif self.can_open(self.env.company):
            schemes = self._schemes(self.env.company)
            if len(schemes) == 1:
                link['context'] = dict(config_id=schemes.config_id.id, mode='edit', step='rules', rules_tab='calendar')
        return link

    def blocked(self, company, payload=None):
        # A recorded match never wrote settings. Keep comparing its original
        # scheme after activation without offering an edit or an undo.
        if self.saved_match and self.model in self.env:
            if len(self._schemes(company)) == 1:
                return False
            return _('The saved pay scheme is no longer available.')
        return self._edit_problem(company)

    def _edit_problem(self, company):
        reason = super().blocked(company)
        if reason:
            return reason
        schemes = self._schemes(company)
        if self.saved_records is not None:
            if len(schemes) != 1:
                if self.reopened_match:
                    return _('The saved pay scheme is no longer available.')
                return _('You cannot undo this change because the saved pay scheme is no longer available.')
            if schemes.config_id.state != 'draft':
                if self.reopened_match:
                    return _('This pay scheme is live. Ask your pay team to change the dates in Payroll.')
                return _('You cannot undo this change because the saved pay scheme is no longer a draft.')
        if not schemes:
            return self._blocked_at(_('There is no draft pay scheme.'))
        if len(schemes) > 1 or (self.saved_records is not None and
                self.env['pb.formula.blueprint'].sudo().search_count([
                    ('company_id', '=', company.id), ('config_id.state', '=', 'draft'),
                    ('config_id.parent_branch_id', '=', False), ('id', '!=', schemes.id)], limit=1)):
            return self._blocked_at(_('There is more than one draft pay scheme. Keep just one draft.'))
        if self.env[self.model].sudo()._has_payslips(schemes.config_id):
            if self.saved_records is not None and not self.reopened_match:
                return _('You cannot undo this change because the saved pay scheme has payslips.')
            return self._blocked_at(_('This scheme already has payslips. Choose a draft without payslips.'))
        return False

    def can_open(self, company, payload=None):
        if not super().can_open(company, payload):
            return False
        schemes = self._schemes(company)
        return (self._has_access(self.env['pb.formula.blueprint'], 'read')
                and self._has_access(self.env['hr.formula.config'], 'read')
                and self._has_access(schemes, 'read')
                and self._has_access(schemes.config_id, 'read'))

    def save_access(self, company, payload, undo=False):
        schemes = self._schemes(company)
        if not self.can_open(company, payload) or not self._has_access(schemes, 'write'):
            return _('You need Payroll configuration manager access to save the pay calendar.')
        return False

    def not_set_yet(self, company):
        return self.model in self.env and not self._has_scheme(company)

    def target_ids(self, company, payload):
        return self._schemes(company).ids

    def hidden(self, company, payload):
        prefs, _payment = self.env[self.model]._calendar_prefs(self._schemes(company))
        return {key: prefs[self.calendar_fields[key]] for key in self.numbers}

    def restore(self, company, before, saved, records, hidden):
        self._check_confirmations(before)
        self._save({**before, **hidden})

    def _save(self, payload):
        scheme = self._schemes(self.env.company)
        calendar = {self.calendar_fields[key]: value for key, value in payload.items()}
        studio = self.env[self.model].with_context(allowed_company_ids=self.env.company.ids)
        result = studio.bp_calendar_save(scheme.config_id.id, calendar=calendar, revision=scheme.revision)
        if not result.get('ok'):
            self._checked({'error': result.get('reason') or _('Check the settings and try again.')})
        return scheme.ids

    def same_target(self, company, saved, records):
        return self._schemes(company).ids == records

    def review_access(self, company):
        if self.model in self.env and not self.can_open(company):
            return _('You need Payroll configuration manager access to save the pay calendar.')
        return False

    def compare(self, company, payload):
        result = super().compare(company, payload)
        if not result['blocked']:
            result['revision_key'] = self._schemes(company).id
        return result

    def scheme_lines(self, company):
        schemes = self._schemes(company) if self.model in self.env else None
        if self.env.su or self.can_open(company):
            if self.saved_schemes:
                return [(_('Pay scheme'), self.saved_schemes[0]['name'])]
            if schemes and len(schemes) == 1:
                return [(_('Pay scheme'), schemes.config_id.name)]
            if self.saved_records is not None:
                return [(_('Pay scheme'), _('Earlier pay scheme'))]
        return []

    def client_steps(self, payload):
        steps = self.steps(payload)
        for label, name in self.scheme_lines(self.env.company):
            steps[0]['hint'] = ' · '.join(filter(None, [label, name, steps[0]['hint']]))
        return steps

    def client_example(self, payload, company):
        return '' if self.blocked(company, payload) else self.example(payload, company, {})


class Payday(SchemeCalendar):
    name = 'payday'
    sensitivity = 'pay'
    calendar_fields = {'rule': 'payday_rule', 'day': 'payday_day'}
    fields = tuple(calendar_fields)
    numbers = ('day',)

    def client_help(self):
        return (_('Choose the last working day, the second last working day, or a fixed day each month.'),
                _('If a fixed payday is not a working day, pay is on the previous working day.'))

    def choices(self, company):
        labels = {'last_working': _('Last working day'), 'second_last_working': _('Second last working day'),
                  'fixed': _('A fixed day of the month')}
        # Saved answers must still be readable when Set up pay is absent.
        if self.model not in self.env:
            return dict(rule=labels, day=dict(min=1, max=31))
        from odoo.addons.pb_blueprint.models import payday
        return {'rule': {key: labels.get(key, key.replace('_', ' ').capitalize()) for key in payday.PAYDAY_RULES},
                'day': {'min': 1, 'max': 31}}

    def previous_text(self, value):
        if value.get('choice') in ('last_working', 'next_5', 'next_10'):
            return super().previous_text({'choice': value['choice']})
        return super().previous_text(value)

    def sheet_choices(self):
        return [dict(key=k, label=v, usual=False) for k, v in self.choices(self.env.company)['rule'].items()]

    def supported(self, raw, quote):
        return QuotedNumbers(quote).has(raw.get('day'))

    def draft(self, value):
        if isinstance(value, dict) and 'choice' in value:
            return self.from_answer(value)
        return super().draft(value)

    def from_answer(self, value):
        if isinstance(value, dict) and 'choice' in value and value.get('choice') != 'other':
            _keys(value, ('choice', 'words'))
            value = {'rule': value['choice']}
        return self.clean(value)

    def edit(self, payload, changes):
        value = super().edit(payload, changes)
        if 'rule' in changes and changes['rule'] != 'fixed':
            value.pop('day', None)
        return value

    def steps(self, payload):
        options = self.choices(self.env.company)
        steps = [_step('rule', _('When do people get paid?'), 'one', options['rule'],
                       _('Choose the last or second last working day, or a fixed day of the month.'))]
        if payload.get('rule') == 'fixed':
            steps.append(_step('day', _('Which day?'), 'number', options['day'], _('Enter a day from 1 to 31.')))
        return steps

    def _answered(self, key, payload):
        if key == 'rule':
            rule = payload.get(key)
            return isinstance(rule, str) and rule in self.choices(self.env.company)['rule']
        return super()._answered(key, payload)

    def read_parts(self, raw, quote, existing=None):
        _keys(raw, self.fields)
        rule = raw.get('rule')
        if set(raw) == {'day'} and (existing or {}).get('rule') == 'fixed':
            if self.supported(raw, quote):
                return {'day': self.clean({'rule': 'fixed', 'day': raw['day']})['day']}
            return {}
        if not self._answered('rule', raw):
            return {}
        if rule == 'fixed':
            try:
                if self.supported(raw, quote):
                    return self.clean(raw)
            except (UserError, ValueError, ArithmeticError):
                pass
            return {'rule': rule}
        return super().read_parts(raw, quote, existing)

    def clean(self, payload):
        from .time_packs import _box_error
        _keys(payload, self.fields)
        rule = payload.get('rule')
        if not isinstance(rule, str) or rule not in self.choices(self.env.company)['rule']:
            raise _box_error('rule', _('Choose when people get paid.'))
        if rule == 'fixed':
            try:
                return dict(rule=rule, day=_integer(payload.get('day'), _('Enter a day from 1 to 31.'), 1, 31))
            except UserError as exc:
                raise _box_error('day', exc) from None
        if 'day' in payload:
            raise _box_error('rule', _('Only enter a day for a fixed payday.'))
        return {'rule': rule}

    def current(self, company, payload=None):
        if self.blocked(company):
            return None
        scheme = self._schemes(company)
        calendar, _payment = self.env[self.model]._calendar_prefs(scheme)
        result = {'rule': calendar['payday_rule']}
        if result['rule'] == 'fixed':
            result['day'] = calendar['payday_day']
        return result

    def lines(self, payload, company):
        rows = self.scheme_lines(company) + [(_('Payday'), self.choices(company)['rule'][payload['rule']])]
        if payload['rule'] == 'fixed':
            rows.append((_('Which day'), str(payload['day'])))
            if payload['day'] > 28:
                rows.append(('', _('In shorter months, use the last day of the month.')))
            rows.append(('', _('If that day is not a working day, pay is on the previous working day.')))
        return rows

    def example(self, payload, company, inputs):
        from .time_packs import _date_text
        payload = self.clean(payload)
        reason = self.blocked(company)
        if reason:
            return reason
        studio = self.env[self.model]
        scheme = self._schemes(company)
        prefs = studio._calendar_prefs(scheme)[0]
        prefs.update({self.calendar_fields[key]: value for key, value in payload.items()})
        dates = []
        note = ''
        for preview in studio._upcoming_paydays(scheme.config_id, scheme, prefs, count=3):
            month = preview['period']
            dates.append(_date_text(self.env, preview['date']))
            if not note and preview.get('cutoff') and preview['date'][:7] > month:
                note = _('%(month)s pay closes on %(close)s and is paid on %(pay)s.',
                         month=preview['month_label'], close=_date_text(self.env, preview['cutoff']['date']),
                         pay=dates[-1])
        if len(dates) == 3:
            summary = _('Next three pay dates — %(dates)s', dates=', '.join(dates))
            return ' '.join(filter(None, [note, summary]))
        return _('Check the working days in the company calendar.')


class WorkforcePack(Pack):
    model = 'pb.workforce.setup'
    action = 'pb_workforce_setup.action_setup_studio'
    ref = 'workforce_workspace/setup'

    @property
    def studio(self):
        return self.env[self.model]

    def can_open(self, company, payload=None):
        return (super().can_open(company, payload) and self.studio._can_read()
                and self._has_access(self.env['hr.shift.template'], 'read'))

    def review_access(self, company):
        if self.model in self.env and not self.can_open(company):
            return _('You need Attendance manager access to change Workforce settings.')
        return False

    def save_access(self, company, payload, undo=False):
        if not self.can_open(company, payload) or not self.studio._can_edit():
            return _('You need Attendance manager access to change Workforce settings.')
        return False


class Shifts(WorkforcePack):
    name = step = 'shifts'
    sensitivity = 'pay'
    fields = ('rows',)
    columns = ('name', 'start', 'end', 'break_minutes')

    @property
    def label(self):
        return _('Workforce › Settings › Workforce setup › Shifts')

    def _records(self, company):
        return self.env['hr.shift.template'].sudo().search([('company_id', '=', company.id)], order='sequence, id')

    def choices(self, company):
        rows = self.current(company) if self.model in self.env else None
        return {'rows': (rows or {}).get('rows', []),
                'columns': dict(name=_('Shift name'), start=_('Start'), end=_('End'),
                                break_minutes=_('Unpaid break in minutes'))}

    def prefill(self, company):
        return {'rows': self.choices(company)['rows'] or [dict.fromkeys(self.columns, '')]}

    def supported(self, raw, quote):
        evidence = QuotedNumbers(quote)
        times = {(int(h), int(m)) for h, m in evidence.times}
        for row in raw['rows']:
            if any(tuple(map(int, row[k].split(':'))) not in times for k in ('start', 'end')):
                return False
            if any(not evidence.has(n) for n in re.findall(QuotedNumbers.number, row['name'])):
                return False
            if not evidence.has(row.get('break_minutes', row.get('break')), 'minutes'):
                return False
        return True

    def follow_up(self, raw, quote):
        return self.missing_break(raw, QuotedNumbers(quote))

    def missing_break(self, payload, evidence=None):
        rows = payload.get('rows') if isinstance(payload, dict) else None
        if isinstance(rows, list):
            for index, row in enumerate(rows):
                if not isinstance(row, dict) or not all(row.get(k) for k in ('name', 'start', 'end')):
                    break
                minutes = str(row.get('break_minutes', row.get('break', ''))).strip()
                if not minutes.isascii() or not minutes.isdigit() or (
                        evidence and not evidence.has(minutes, 'minutes')):
                    return dict(_step('break_minutes', _('How many minutes are unpaid? Enter 0 for no unpaid break.'),
                                      'number', {'min': 0}, row['name']), row=index)
        return None

    def steps(self, payload):
        missing = self.missing_break(payload)
        if missing:
            return [missing]
        return [_step('rows', _('Which shifts do you run?'), 'rows', self.choices(self.env.company),
                      _('Add each shift once. Later questions will use these names.'))]

    def client_steps(self, payload):
        # The full shift table remains editable while a break is being clarified.
        steps = self.steps(payload)
        if steps[0]['control'] != 'rows':
            steps += self.steps({})
        options = self.choices(self.env.company)
        for step in steps:
            if step['control'] == 'rows':
                step['choices'] = {'columns': [
                    dict(key=key, label=options['columns'][key], type=kind,
                         **({'min': 0} if kind == 'number' else {}))
                    for key, kind in [('name', 'text'), ('start', 'time'), ('end', 'time'), ('break_minutes', 'number')]],
                    'initial': self.prefill(self.env.company)['rows']}
        return steps

    def client_parts(self, payload):
        if self.missing_break(payload):
            return [step for step in self.client_steps(payload) if step['id'] == 'rows']
        return super().client_parts(payload)

    def validate_client_step(self, changes, value):
        if self.missing_break(value):
            # A complete shift with an unknown break opens its own follow-up.
            rows = [dict(row, break_minutes=row.get('break_minutes') or 0)
                    for row in value['rows']]
            self.clean({'rows': rows})
        else:
            super().validate_client_step(changes, value)

    def read_parts(self, raw, quote, existing=None):
        if isinstance(raw, dict) and set(raw) == {'break_minutes'} and self.missing_break(existing or {}):
            minutes = _integer(raw['break_minutes'], _('Enter the unpaid break in whole minutes.'), 0)
            if not QuotedNumbers(quote).has(minutes, 'minutes'):
                return {}
            changes = {'break_minutes': minutes}
            self.validate_client_step(changes, self.edit(existing, changes))
            return changes
        _keys(raw, self.fields)
        rows = raw.get('rows')
        if not isinstance(rows, list) or not rows:
            return {}
        # Validate the completed shape, but keep unknown breaks unanswered.
        missing = self.missing_break(raw, QuotedNumbers(quote))
        if missing:
            rows = [dict(row) for row in rows]
            evidence = QuotedNumbers(quote)
            for row in rows:
                if not evidence.has(row.get('break_minutes'), 'minutes') or row.get('break_minutes') in (None, ''):
                    row.pop('break_minutes', None)
            check = {'rows': [dict(row, break_minutes=row.get('break_minutes', 0)) for row in rows]}
            self.clean(check)
            if self.supported({'rows': rows}, quote):
                return {'rows': rows}
            return {}
        return super().read_parts(raw, quote, existing)

    def edit(self, payload, changes):
        if isinstance(changes, dict) and set(changes) == {'break_minutes'}:
            missing = self.missing_break(payload)
            if missing:
                rows = [dict(row) for row in payload['rows']]
                row = rows[missing['row']]
                row.pop('break', None)
                row.update(changes)
                return self.draft({'rows': rows})
        if isinstance(changes, dict) and isinstance(changes.get('rows'), list):
            rows = [dict(row) for row in changes['rows']]
            for row in rows:
                if 'break_minutes' in row:
                    row.pop('break', None)
            changes = {'rows': rows}
        return super().edit(payload, changes)

    def draft(self, value):
        _keys(value, self.fields)
        rows = value.get('rows', [])
        if not isinstance(rows, list) or len(rows) > 600:
            raise UserError(_('Check the shifts and try again.'))
        for row in rows:
            _keys(row, (*self.columns, 'break'))
        return value

    def read_answer(self, value):
        # Even invalid shifts must keep their breaks while the names are fixed.
        try:
            return self.from_answer(value)
        except UserError:
            try:
                return self._rename_breaks(value)
            except UserError:
                return {}

    def from_answer(self, value):
        return self.clean(self._rename_breaks(value))

    def from_released(self, value):
        # An omitted break meant zero on old imports. Blank still needs an answer.
        normalized = self._rename_breaks(value)
        for row in normalized.get('rows') or []:
            row.setdefault('break_minutes', 0)
        return self.clean(normalized)

    def _rename_breaks(self, value):
        _keys(value, self.fields)
        if isinstance(value.get('rows'), list):
            rows = []
            for raw in value['rows']:
                _keys(raw, (*self.columns, 'break'))
                row = raw.copy()
                if 'break' in row and 'break_minutes' in row:
                    raise UserError(_('Check the answer and try again.'))
                if 'break' in row:
                    row['break_minutes'] = row.pop('break')
                rows.append(row)
            value = {'rows': rows}
        return value

    def clean(self, payload):
        _keys(payload, self.fields)
        rows = payload.get('rows')
        if not isinstance(rows, list) or not 1 <= len(rows) <= 600:
            raise UserError(_('Add at least one shift.'))
        if self.model not in self.env:
            raise UserError(self.blocked(self.env.company))
        names, result = set(), []
        for row in rows:
            _keys(row, self.columns)
            name = row.get('name')
            if not isinstance(name, str) or not name.strip() or len(name) > 1500 or '\x00' in name:
                raise UserError(_('Give the shift a name.'))
            if name.strip().casefold() in names:
                raise UserError(_('Give each shift a different name.'))
            names.add(name.strip().casefold())
            start = self.studio._minutes(row.get('start'))
            end = self.studio._minutes(row.get('end'))
            minutes = _integer(row.get('break_minutes'), _('Enter the unpaid break in whole minutes.'), 0)
            self.studio._clean_shift(dict(row, break_minutes=minutes))
            result.append(dict(name=name.strip(), start='%02d:%02d' % divmod(start, 60),
                               end='%02d:%02d' % divmod(end, 60), break_minutes=minutes))
        return {'rows': result}

    def current(self, company, payload=None):
        if self.model not in self.env:
            return None
        rows = []
        for shift in self._records(company):
            row = self.studio._shift_row(shift)
            rows.append({k: row[k] for k in self.columns})
        if payload is not None:
            by_name = {r['name'].strip().casefold(): r for r in rows}
            if len(by_name) != len(rows):
                return None
            rows = [by_name[k] for r in payload['rows'] if (k := r['name'].strip().casefold()) in by_name]
        return {'rows': rows}

    def blocked(self, company, payload=None):
        reason = super().blocked(company)
        if reason:
            return reason
        names = [s.name.strip().casefold() for s in self._records(company)]
        if len(set(names)) != len(names):
            return self._blocked_at(_('Some shifts have the same name. Give each shift a different name.'))
        return False

    def save_access(self, company, payload, undo=False):
        reason = super().save_access(company, payload, undo)
        if reason:
            return reason
        existing = {shift.name.strip().casefold(): shift for shift in self._records(company)}
        touched = []
        for row in payload['rows']:
            name = row['name'].strip().casefold()
            shift = existing.get(name, self.env['hr.shift.template'])
            if shift:
                touched.append(shift.id)
            if not self._has_access(shift, 'write' if shift else 'create'):
                return _('You need Attendance manager access to save shifts.')
        if undo and not self._has_access(self.env['hr.shift.template'], 'write', 'unlink'):
            return _('You need Attendance manager access to undo shifts.')
        if 'pb.attendance.policy.shift' in self.env:
            lines = self.env['pb.attendance.policy.shift'].sudo().search([
                ('template_id', 'in', touched),
                ('policy_id.state', '=', 'draft'), ('company_id', '=', company.id)])
            if lines and not self._has_access(lines, 'write'):
                return _('You need Attendance manager access to save shifts.')
        return False

    def client_part_lines(self, step, payload, added=None):
        if step['id'] != 'rows':
            return []
        rows = []
        for row in payload['rows']:
            name = row.get('name') or _('Shift name')
            if all(row.get(k) for k in ('start', 'end')):
                text = _('%(start)s to %(end)s', start=row['start'], end=row['end'])
                if row.get('break_minutes') not in (None, ''):
                    text = _('%(time)s, %(minutes)s minutes unpaid break', time=text, minutes=row['break_minutes'])
                rows.append((name, text))
            else:
                columns = step['choices']['columns']
                rows.append((name, ' · '.join('%s: %s' % (column['label'], row[column['key']])
                                             for column in columns if column['key'] != 'name'
                                             and row.get(column['key']) not in (None, ''))))
        return rows

    def equal(self, a, b):
        def ordered(p):
            return sorted(p['rows'], key=lambda row: row['name'].casefold())
        return a is not None and b is not None and ordered(a) == ordered(b)

    def lines(self, payload, company):
        lines = []
        for row in payload['rows']:
            text = _('%(start)s to %(end)s', start=row['start'], end=row['end'])
            if row['end'] < row['start']:
                text = _('%(time)s (ends the next day)', time=text)
            lines.append((row['name'], _('%(time)s · %(minutes)s minutes unpaid',
                                         time=text, minutes=row['break_minutes'])))
        return (lines or [(_('Shifts'), _('No shifts'))]) + [('', _('Shifts you did not list stay as they are.'))]

    def target_ids(self, company, payload):
        existing = {s.name.strip().casefold(): s.id for s in self._records(company)}
        return [existing.get(row['name'].casefold()) for row in payload['rows']]

    def _save(self, payload):
        existing = {s.name.strip().casefold(): s.id for s in self._records(self.env.company)}
        return [self.studio.save_shift(row, existing.get(row['name'].casefold(), False))['id']
                for row in payload['rows']]

    def same_target(self, company, saved, records):
        return self.target_ids(company, saved) == records

    def restore(self, company, before, saved, records, hidden):
        # Only undo creations from this decision. Never remove an omitted shift.
        original = {r['name'].strip().casefold() for r in before['rows']}
        if original:
            self.apply(before, company)
        for row, ident in zip(saved['rows'], records):
            if row['name'].casefold() not in original:
                self.studio.remove_shift(ident)

    def example(self, payload, company, inputs):
        lines = []
        for row in self.clean(payload)['rows']:
            span = (self.studio._minutes(row['end']) - self.studio._minutes(row['start'])) % 1440
            paid = span - row['break_minutes']
            lines.append((row['name'], _('%(hours)s hours and %(minutes)s minutes paid',
                                         hours=paid // 60, minutes=paid % 60)))
        return _text(lines)


class RuleSetPack(TimeChecks, WorkforcePack):
    step = 'rules'
    starts_rules = False

    @property
    def studio(self):
        return self.env[self.model].with_context(allowed_company_ids=self.env.company.ids)

    @property
    def label(self):
        return _('Workforce › Settings › Workforce setup › Late and overtime rules')

    def blocked(self, company, payload=None):
        reason = super().blocked(company)
        if reason:
            return reason
        state = self.studio._rules_state()[0]
        if state == 'new' and not self.starts_rules:
            return _('Confirm the late-arrival answer first.')
        if state == 'new' and not self.studio._rule_shifts()[1]:
            return self._blocked_at(_('A working week with at least one shift is needed.'))
        if state == 'advanced':
            return self._blocked_at(_('This company uses more than one set of rules.'))
        if state in ('draft', 'revision'):
            return self._blocked_at(_('Finish the current draft before confirming new rules.'))
        return False

    def can_open(self, company, payload=None):
        return (super().can_open(company, payload)
                and self._has_access(self.env['pb.attendance.policy'], 'read'))

    def save_access(self, company, payload, undo=False):
        reason = super().save_access(company, payload, undo)
        if reason:
            return reason
        state, policy, active = self.studio._rules_state()
        models = ('pb.attendance.policy', 'pb.attendance.policy.shift')
        if (not all(self._has_access(self.env[model], 'read', 'create', 'write') for model in models)
                or not self._has_access(self.env['pb.attendance.policy.band'], 'read', 'create', 'write', 'unlink')
                or (active and not self._has_access(active, 'read', 'write'))
                or not self._has_access(self.env['hr.shift.planning'], 'read', 'write')):
            return _('You need Attendance manager access to save these rules.')
        return False

    def not_set_yet(self, company):
        return self.model in self.env and self.studio._rules_state()[0] == 'new'

    def confirmation(self, payload, company):
        people = self.studio.rules()['people']
        ticks = []
        if people['total']:
            message = (_('This applies to one person from today.') if people['total'] == 1 else
                       _('This applies to %s people from today.', people['total']))
            ticks.append(dict(code='people', message=message))
        if people['no_group']:
            message = (_('One person without a group will be treated as Worker.') if people['no_group'] == 1 else
                       _('%s people without a group will be treated as Worker.', people['no_group']))
            ticks.append(dict(code='worker', message=message))
        return ticks

    def _ungrouped(self, company):
        employees = self.env['hr.employee'].sudo().search([
            ('company_id', '=', company.id), ('active', '=', True), ('pb_attendance_category', '=', False)])
        return {str(e.id): e.pb_attendance_policy_id.id or False for e in employees}

    def _save_reviewed(self, value, snapshot):
        if snapshot is not None:
            snapshot['ungrouped'] = self._ungrouped(self.env.company)
        return super()._save_reviewed(value, snapshot)

    def undo_issue(self, company, snapshot):
        ids = [int(key) for key in snapshot.get('ungrouped', {})]
        if ids and self.env['hr.employee'].sudo().search_count([
                ('id', 'in', ids), ('company_id', '=', company.id), ('active', '=', True),
                ('pb_attendance_category', '=', 'worker'),
                ('pb_attendance_policy_id', '=', self.studio._rules_state()[1].id)]) != len(ids):
            return _('The staff list or their rules have changed. Check their groups in Workforce before undoing.')
        return super().undo_issue(company, snapshot)

    def undo_confirmation(self, snapshot, company):
        ticks = super().undo_confirmation(snapshot, company)
        for tick in ticks:
            if tick['code'] == 'people':
                total = self.studio.rules()['people']['total']
                tick['message'] = (_('Undo restores the earlier rules for one person from today.') if total == 1 else
                                   _('Undo restores the earlier rules for %s people from today.', total))
        count = len(snapshot.get('ungrouped', {}))
        if count:
            message = (_('One person will go back to having no group.') if count == 1 else
                       _('%s people will go back to having no group.', count))
            ticks.append(dict(code='restore_groups', message=message))
        return ticks

    def restore_rules(self, company, saved, records, snapshot):
        # Confirming the replacement version also assigns Worker to anyone
        # added since the save. Preserve their original group as well.
        for tick in self.undo_confirmation(snapshot, company):
            if tick['code'] not in self.confirmations:
                raise UserError(tick['message'])
        original = {**self._ungrouped(company), **snapshot.get('ungrouped', {})}
        self.restore_snapshot(company, saved, records, snapshot)
        if not original:
            return
        policy = self.studio._rules_state()[1]
        self.studio._undo_late(dict(rows=[
            dict(id=int(key), cat=False, pol=policy.id if previous else False,
                 new_cat='worker', new_pol=policy.id) for key, previous in original.items()]))
        if not original.keys() <= self._ungrouped(company).keys():
            raise UserError(_('The earlier staff groups could not be restored. Nothing was changed.'))

    def _save(self, payload):
        if self.studio._rules_state()[0] == 'active':
            self._checked(self.studio.change_rules())
        self._checked(self.studio.save_rules(self._changes(payload)))
        result = self._checked(self.studio.confirm_rules())
        if result['problems']:
            self._checked({'error': result['problems'][0]})
        return [self.env.company.id]


class Late(RuleSetPack):
    name = 'late'
    sensitivity = 'pay'
    starts_rules = True
    fields = ('mode', 'groups')

    def _changes(self, payload):
        return {'late': self._groups(payload)}

    def choices(self, company):
        from odoo.addons.pb_workforce_setup.models import rules
        labels = self.question._audiences()
        groups = {key: labels.get(key, key.replace('_', ' ').capitalize()) for key in rules.GROUPS}
        return {'mode': {'none': _('No. We only keep a record'), 'bands': _('Yes, take off time in steps')},
                'groups': {'all': _('Everyone'), **groups}, 'max_minutes': rules.MAX_LATE_MINUTES,
                'hours': {'min': 0, 'max': 24, 'step': .25},
                'pay_late_minutes': _('Pay the missed minutes and keep the late-arrival record')}

    def edit(self, payload, changes):
        value = super().edit(payload, changes)
        if changes.get('mode') == 'none':
            value.pop('groups', None)
        elif 'groups' in changes:
            previous = payload.get('groups', {})
            groups = changes['groups']
            if isinstance(previous, dict) and isinstance(groups, dict) and 'all' not in groups:
                if 'all' in previous:
                    previous = {k: previous['all'] for k in self.choices(self.env.company)['groups'] if k != 'all'}
                value['groups'] = {**previous, **groups}
        return value

    def steps(self, payload):
        choices = self.choices(self.env.company)
        steps = [_step('mode', _('Is any time taken off their pay when someone is late?'), 'one', choices.pop('mode'))]
        if payload.get('mode') == 'bands':
            steps.append(_step('groups', _('How much time is taken off?'), 'rows', choices,
                               _('Leave the last end minute empty for “or more”.')))
        return steps

    def client_steps(self, payload):
        steps = self.steps(payload)
        for step in steps:
            if step['control'] == 'rows':
                options = step['choices']
                step['choices'] = {'groups': options['groups'], 'columns': [
                    dict(key='from', label=_('From minutes late'), type='number', min=1, max=options['max_minutes']),
                    dict(key='to', label=_('To minutes late'), type='number', min=1, max=options['max_minutes']),
                    dict(key='hours', label=_('Extra hours taken off'), type='number', **options['hours']),
                    dict(key='pay_late_minutes', label=options['pay_late_minutes'], type='checkbox')],
                    'initial': [{'from': 1, 'to': '', 'hours': 0, 'pay_late_minutes': False}]}
        return steps

    def read_parts(self, raw, quote, existing=None):
        _keys(raw, self.fields)
        if raw.get('mode', (existing or {}).get('mode')) != 'bands':
            return super().read_parts(raw, quote, existing)
        result = {'mode': 'bands'} if 'mode' in raw else {}
        if 'groups' not in raw:
            return result
        groups = raw['groups']
        if not isinstance(groups, dict) or not groups or set(groups) - self.choices(self.env.company)['groups'].keys():
            return {}
        if 'all' in groups and len(groups) != 1:
            return {}
        accepted = {}
        for group, rows in groups.items():
            part = {'mode': 'bands', 'groups': {'all': rows}}
            if self.supported(part, quote):
                self.clean(part)
                accepted[group] = rows
        if accepted:
            result['groups'] = accepted
        return result

    def _answered(self, key, payload):
        if key == 'mode':
            mode = payload.get(key)
            return isinstance(mode, str) and mode in self.choices(self.env.company)['mode']
        return super()._answered(key, payload)

    def draft(self, value):
        if isinstance(value, dict) and 'rows' in value:
            return self.question._legacy_answer(value)
        return super().draft(value)

    def supported(self, raw, quote):
        evidence = QuotedNumbers(quote)
        # Check the submitted thresholds only. Workforce fills the interval
        # before the first threshold and copies Everyone to both groups.
        for rows in ([raw['rows']] if 'rows' in raw else raw.get('groups', {}).values()):
            for row in rows:
                if not all(evidence.has(row.get(key), 'minutes') for key in ('from', 'to')):
                    return False
                hours = self.legacy_hours[row['outcome']] if 'outcome' in row else row['hours']
                thresholds = {int(row[k]) for k in ('from', 'to') if row.get(k)}
                if hours and not evidence.has(hours, 'hours', thresholds):
                    return False
        return True

    legacy_hours = {'none': 0, 'minutes': 0, 'half_hour': .5, 'hour': 1, 'four_hours': 4}

    def from_answer(self, value):
        if not isinstance(value, dict) or 'rows' not in value:
            return self.clean(value)
        _keys(value, ('rows',))
        groups = {}
        # The old sheet represents each band by a label, not a number.
        hours = self.legacy_hours
        if not isinstance(value['rows'], list):
            raise UserError(_('Add a late rule for each group.'))
        for row in value['rows']:
            _keys(row, ('from', 'to', 'who', 'outcome'))
            outcome = row.get('outcome')
            if not isinstance(outcome, str) or outcome not in hours or not isinstance(row.get('who'), str):
                raise UserError(_('Choose how much time to take off.'))
            groups.setdefault(row.get('who'), []).append({
                'from': row.get('from'), 'to': row.get('to'), 'hours': hours[outcome],
                'pay_late_minutes': outcome != 'minutes'})
        return self.clean(dict(mode='bands', groups=groups))

    def clean(self, payload):
        _keys(payload, self.fields)
        options = self.choices(self.env.company)
        if payload.get('mode') == 'none' and payload.get('groups', {}) == {}:
            return {'mode': 'none', 'groups': {}}
        if payload.get('mode') != 'bands':
            raise UserError(_('Choose whether time is taken off.'))
        raw = payload.get('groups')
        groups = [k for k in options['groups'] if k != 'all']
        if not isinstance(raw, dict) or raw.keys() not in ({'all'}, set(groups)):
            raise UserError(_('Choose Everyone or enter the rules for each group.'))
        if self.model not in self.env:
            raise UserError(self.blocked(self.env.company))
        result = {}
        for group in groups:
            rows = raw.get('all', raw.get(group))
            if not isinstance(rows, list) or not rows or len(rows) > options['max_minutes']:
                raise UserError(_('Add a late rule for each group.'))
            lines = []
            for row in rows:
                _keys(row, ('from', 'to', 'hours', 'pay_late_minutes'))
                start = _integer(row.get('from'), _('Enter the first minute, starting at 1.'), 1, options['max_minutes'])
                end = row.get('to')
                if end not in (None, ''):
                    end = _integer(end, _('Check the last minute.'), start, options['max_minutes'])
                hours = row.get('hours')
                if (type(hours) not in (int, float, str) or not str(hours).isascii()
                        or not str(hours).replace('.', '', 1).isdigit() or len(str(hours)) > 12):
                    raise UserError(_('Enter the hours taken off in quarter hours.'))
                if not (float(hours) / options['hours']['step']).is_integer():
                    raise UserError(_('Enter the hours taken off in quarter hours.'))
                paid = row.get('pay_late_minutes')
                if type(paid) is not bool:
                    raise UserError(_('Choose whether to pay the missed minutes.'))
                lines.append({'from': start, 'to': end or None, 'hours': float(hours), 'pay_late_minutes': paid})
            if max(lines, key=lambda row: row['from'])['to'] is not None:
                raise UserError(_('Leave the last end minute empty so the rule covers later arrivals.'))
            clean = self.studio._clean_lines(lines)
            # Workforce makes the initial interval explicit when it reads back
            # a first threshold above one. Show its actual pay treatment up front.
            if clean[0]['from'] > 1:
                clean.insert(0, {'from': 1, 'to': clean[0]['from'] - 1,
                                 'hours': 0., 'pay_late_minutes': False})
            result[group] = clean
        if all(lines == self._none() for lines in result.values()):
            return {'mode': 'none', 'groups': {}}
        return {'mode': 'bands', 'groups': result}

    @staticmethod
    def _none():
        return [{'from': 1, 'to': None, 'hours': 0., 'pay_late_minutes': True}]

    def _groups(self, payload):
        if payload['mode'] == 'none':
            return {k: self._none() for k in self.choices(self.env.company)['groups'] if k != 'all'}
        return payload['groups']

    def unreadable(self, company, payload):
        if self.not_set_yet(company) and not self.blocked(company, payload):
            return [('', _('No late-arrival rules have been set yet.'))]
        return super().unreadable(company, payload)

    def preview(self, payload):
        if isinstance(payload, dict) and 'rows' in payload:
            try:
                value = self.from_answer(payload)
            except UserError:
                return self.previous_text(payload) or _('Please answer this question again.')
            return _text(self.lines(value, self.env.company, added=self.added_bands(payload, value)))
        return super().preview(payload)

    def added_bands(self, raw, value, previous=None):
        previous = previous or {}
        raw_groups = raw.get('groups') or {}
        if 'groups' not in raw and isinstance(raw.get('rows'), list):
            for row in raw['rows']:
                if isinstance(row, dict) and isinstance(row.get('who'), str):
                    raw_groups.setdefault(row['who'], []).append(row)
        if not isinstance(raw_groups, dict):
            return {}
        result = {}
        if value.get('mode') != 'bands' or self.validate(value):
            return result
        for group, rows in value['groups'].items():
            first = rows[0]
            if first['from'] != 1 or not first['to'] or first['hours'] or first['pay_late_minutes']:
                continue
            source = raw_groups.get('all', raw_groups.get(group, []))
            starts = [int(row['from']) for row in source if str(row.get('from', '')).isdigit()]
            if (starts and min(starts) == first['to'] + 1) or previous.get(group) == first['to']:
                result[group] = first['to']
        return result

    def client_lines(self, payload, company, added=None):
        return self.lines(payload, company, added=added)

    def client_part_lines(self, step, payload, added=None):
        if step['id'] == 'groups' and not self.validate(payload):
            return self.client_lines(self.clean(payload), self.env.company, added)
        return []

    def current(self, company, payload=None):
        if self.model not in self.env:
            return None
        state, policy, _active = self.studio._rules_state()
        if state != 'active':
            return None
        groups = {}
        for key in self.choices(company)['groups']:
            if key == 'all':
                continue
            bands = policy.band_ids.filtered(lambda band: band.category == key)
            rows = self.studio._bands_to_lines(bands)
            groups[key] = [dict(row, pay_late_minutes=row.get('pay_late_minutes', False)) for row in rows]
        try:
            return self.clean({'mode': 'bands', 'groups': groups})
        except UserError:
            return None

    def lines(self, payload, company, added=None):
        if payload['mode'] == 'none':
            return [(_('Late arrival'), _('Nothing is taken off'))]
        labels = self.choices(company)['groups']
        result = []
        for group, rows in payload['groups'].items():
            for row in rows:
                when = (_('%(first)s to %(last)s minutes late', first=row['from'], last=row['to'])
                        if row['to'] else _('%(first)s minutes late or more', first=row['from']))
                paid = _('Pay the missed minutes') if row['pay_late_minutes'] else _('Do not pay the missed minutes')
                if row['hours']:
                    paid = _('%(paid)s. Take off %(hours)s extra hours.', paid=paid, hours='%g' % row['hours'])
                if added and row['from'] == 1 and added.get(group) == row['to']:
                    paid = _('Added automatically: no extra time is taken off. The missed minutes are unpaid.')
                result.append((labels[group] + ' · ' + when, paid))
        return result

    def calculation_bands(self, payload, group):
        rows = self._groups(self.clean(payload))[group]
        bands = self.studio._lines_to_bands(rows, group, confirmed=True)
        for band in bands:
            if band['open_ended']:
                band['maximum'] = None
        return bands

    def example_fields(self, payload, company):
        options = self.choices(company)
        groups = {key: options['groups'][key] for key in self._groups(payload)}
        return [dict(key='minutes', label=_('Minutes late'), type='number', min=1,
                     max=options['max_minutes'], default=12, required=True),
                dict(key='group', label=_('Staff group'), type='choice',
                     choices=groups, default=next(iter(groups)), required=True)]

    def example(self, payload, company, inputs):
        from odoo.addons.pb_attendance_policy.engine import calculate
        options = self.choices(company)
        minutes = _integer(inputs.get('minutes', 12), _('Enter the number of minutes late.'), 1, options['max_minutes'])
        groups = self._groups(self.clean(payload))
        group = inputs.get('group', next(iter(groups)))
        if not isinstance(group, str) or group not in groups:
            raise UserError(_('Choose a staff group.'))
        bands = self.calculation_bands(payload, group)
        start = datetime(2000, 1, 1, tzinfo=timezone.utc)
        arrival = start + timedelta(minutes=minutes)
        end = arrival + timedelta(hours=24)  # Show the full requested deduction, without a short shift cap.
        result = calculate([arrival, end], start, end, end, [], bands, group)
        when = (_('Someone arrives one minute late.') if minutes == 1
                else _('Someone arrives %(minutes)s minutes late.', minutes=minutes))
        return options['groups'][group] + ' · ' + when + ' ' + self.effect(result)

    def effect(self, result):
        missed = _('The missed minutes are paid.') if result.get('grace_hours') else _('The missed minutes are unpaid.')
        deduction = result['requested_penalty_hours']
        effect = (_('Take off %(hours)s extra hours.', hours='%g' % deduction) if deduction
                  else _('No extra time is taken off.'))
        return missed + ' ' + effect


class LeaveApproval(Pack):
    name = 'leave_approval'
    sensitivity = 'approvals'
    shared = True
    model = 'pb.leave.setup'
    action = 'pb_leave_setup.action_pb_leave_set_up'
    ref = 'approvals'
    fields = ('steps', 'scope', 'long_days')
    allowed = ('manager', 'manager2', 'head', 'hr', 'payroll')
    confirmations = ()

    def confirmation(self, payload, company):
        if company.pb_lp_adopted or self.blocked(company, payload):
            return []
        if self._needs_paths(payload):
            if self.save_access(company, payload):
                return []
            # The owner's preview seeds missing paths. Never persist those
            # writes during review, example requests or an unticked save.
            with closing(self.env.cr.savepoint()):
                preview = self.env[self.model].with_company(company).adoption_preview()
            lines = [_('This also turns on Use approval paths for this company.'),
                     *preview['changes'], *preview['warnings']]
            return [dict(code='adopt_paths', message='\n'.join(lines))]
        approval = Approval(self.env(su=True), self.question)
        checks = approval.publication_checks({'rows': payload['steps']}, self._route().workflow_id)
        return checks['warnings']

    def review_link(self, company, payload):
        if self.model in self.env and not company.pb_lp_adopted and not self._needs_paths(payload):
            return Approval(self.env, self.question).link()
        return self.link()

    def can_open(self, company, payload=None):
        if not super().can_open(company, payload):
            return False
        if not company.pb_lp_adopted and not self._needs_paths(payload):
            matrix = self.env['pb.approval.matrix']
            return (matrix._can_config() and self._has_access(self.env['biz.approval.workflow'], 'read')
                    and self._has_access(self._route().workflow_id, 'read'))
        return self.env[self.model]._can_read()

    def save_access(self, company, payload, undo=False):
        if not company.pb_lp_adopted and self._needs_paths(payload):
            return self._adoption_access(company)
        if not company.pb_lp_adopted:
            matrix = self.env['pb.approval.matrix']
            workflow = self._route().workflow_id
            if (not self.can_open(company, payload) or not matrix._can_publish()
                    or not self._has_access(self.env['biz.approval.workflow.version'], 'create', 'write')
                    or not self._has_access(workflow.published_version_id, 'read')):
                return _('You need permission to set up and publish routes in Approvals.')
        elif not self.env[self.model]._can_write():
            return _('You need Time Off manager access to save leave approval paths.')
        return False

    @property
    def label(self):
        return _('Workforce › Settings › Leave set-up › Who approves')

    def link(self):
        return dict(action=self.action, label=self.label, context={'pb_ls_step': 'approve'})

    def _kinds(self, company):
        studio = self.env[self.model].with_company(company)
        return studio._Kind().search(studio._ls_kind_domain(company), order='name, id')

    def choices(self, company):
        from odoo.addons.pb_leave_setup.models import leave_path
        kinds = self._kinds(company) if self.model in self.env else []
        steps = {key: self.env._(label) for key, label in leave_path.STEP_KINDS if key in self.allowed}
        ready = {key: dict(label=self.env._(label), steps=[{'kind': k} for k in leave_path.READY_STEPS[key]])
                 for key, label in leave_path.READY_KEYS if key in leave_path.READY_STEPS
                 and all(k in steps for k in leave_path.READY_STEPS[key])}
        ready.update(two=dict(label=_('Two levels'), count=2), custom=dict(label=_('Something else'), count=1))
        return dict(ready=ready, steps=steps, max_steps=leave_path.MAX_STEPS,
                    scope={kind.id: kind.name for kind in kinds}, all=_('All kinds of leave'),
                    long_days=dict(min=1, label=_('HR also checks leave longer than this many days')))

    def edit(self, payload, changes):
        value = super().edit(payload, changes)
        if 'long_days' in changes and changes['long_days'] is None:
            value.pop('long_days', None)
        key = changes.get('steps')
        if isinstance(key, str):
            ready = self.choices(self.env.company)['ready'].get(key)
            if not ready:
                raise UserError(_('Choose who approves leave.'))
            value['steps'] = ready['steps'] if 'steps' in ready else [{'kind': ''} for i in range(ready['count'])]
        return value

    def steps(self, payload):
        choices = self.choices(self.env.company)
        if 'steps' in payload:
            route = _step('steps', _('Who approves, in order?'), 'ordered',
                          dict(kinds=choices['steps'], max_steps=choices['max_steps']), _('Choose each step.'))
        else:
            route = _step('steps', self.question.name, 'one', choices['ready'],
                          _('Pick the one that fits, or build your own.'))
        return [route, _step('scope', _('Which kinds of leave follow this rule?'), 'several',
                             {'all': choices['all'], **choices['scope']}, _('Pick one or more.'))]

    def _answered(self, key, payload):
        try:
            self.clean({'steps': payload.get(key), 'scope': 'all'} if key == 'steps' else payload)
            return True
        except UserError:
            return False

    def client_steps(self, payload):
        steps = self.steps(payload)
        if steps[0]['control'] == 'ordered':
            steps[0]['choices']['empty'] = _('No approval')
        steps.append(dict(_step('long_days', _('Should HR also check longer leave?'), 'optional_number',
                                {**self.choices(self.env.company)['long_days'],
                                 'preserve': _('Keep the current rule'), 'off': _('No extra HR check'),
                                 'extra': _('Add an extra HR check')},
                                _('This applies to every kind of leave.')), optional=True))
        return steps

    def client_next_step(self, payload):
        ordinary = {key: value for key, value in payload.items() if key != 'long_days'}
        step = self.next_step(ordinary)
        if step:
            return step
        if 'long_days' in payload and self.validate(payload):
            return next(step for step in self.client_steps(payload) if step.get('optional'))
        return None

    def client_parts(self, payload):
        ordinary = {key: value for key, value in payload.items() if key != 'long_days'}
        return [step for step in self.client_steps(payload) if step['id'] in payload and (
            not self.validate(payload) if step.get('optional') else self._answered(step['id'], ordinary))]

    def validate_client_step(self, changes, value):
        if 'long_days' in changes:
            self.clean(value)
        elif isinstance(changes.get('steps'), str) and not self._answered('steps', value):
            # The two-level/custom choice deliberately opens the ordered editor.
            if changes['steps'] not in self.choices(self.env.company)['ready']:
                raise UserError(_('Choose who approves leave.'))
        else:
            super().validate_client_step(changes, value)

    def read_parts(self, raw, quote, existing=None):
        _keys(raw, self.fields)
        # Validate each independently supplied part with a neutral counterpart.
        if not self.supported(raw, quote):
            return {}
        result = {}
        for key in ('steps', 'scope', 'long_days'):
            if key in raw:
                check = self.clean({'steps': [], 'scope': 'all', key: raw[key]})
                result[key] = check[key]
        return result

    def client_example(self, payload, company):
        # The real simulator needs an employee. The client summary can show the
        # rule without exposing other employees' records.
        kinds = self.choices(company)['steps']
        if not payload['steps']:
            return _('A leave request is approved at once.')
        return _('A leave request goes to %(people)s in this order.',
                 people=' → '.join(kinds[row['kind']] for row in payload['steps']))

    def supported(self, raw, quote):
        days = raw.get('long_days')
        return not days or QuotedNumbers(quote).has(days)

    def from_answer(self, value):
        if isinstance(value, dict) and 'rows' in value:
            _keys(value, ('rows',))
            if not isinstance(value['rows'], list) or not value['rows']:
                raise UserError(_('Choose who approves leave or choose No approval.'))
            steps = []
            for row in value['rows']:
                _keys(row, ('kind', 'name', 'amount', 'currency'))
                if any(row.get(k) for k in ('name', 'amount', 'currency')):
                    raise UserError(_('Choose who approves each step.'))
                steps.append({'kind': row.get('kind')})
            value = dict(scope='all', steps=steps)
        return self.clean(value)

    def clean(self, payload):
        _keys(payload, self.fields)
        options = self.choices(self.env.company)
        rows = payload.get('steps')
        if not isinstance(rows, list):
            raise UserError(_('Choose who approves leave or choose No approval.'))
        if len(rows) > options['max_steps']:
            raise UserError(_('Choose up to %(count)s approval steps.', count=options['max_steps']))
        steps = []
        for row in rows:
            _keys(row, ('kind',))
            key = row.get('kind')
            if not isinstance(key, str) or key not in options['steps']:
                raise UserError(_('Choose who approves each step.'))
            if key in steps:
                raise UserError(_('Choose each approver only once.'))
            steps.append(key)
        scope = payload.get('scope')
        if scope != 'all':
            if (not isinstance(scope, list) or not scope
                    or any(type(i) is not int or i not in options['scope'] for i in scope)
                    or len(set(scope)) != len(scope)):
                raise UserError(_('Choose one or more kinds of leave for this company.'))
            scope = sorted(scope)
        result = {'scope': scope, 'steps': [{'kind': k} for k in steps]}
        if 'long_days' in payload:
            days = payload['long_days']
            result['long_days'] = False if days is False else _integer(days, _('Enter at least one day.'))
        return result

    def _scope(self, company, payload):
        kinds = self._kinds(company)
        scope = payload.get('scope', 'all')
        return kinds if scope == 'all' else kinds.filtered(lambda kind: kind.id in scope)

    def _needs_paths(self, payload):
        return payload and (payload.get('scope', 'all') != 'all' or payload.get('long_days')
                            or any(s['kind'] not in ('manager', 'manager2') for s in payload.get('steps', [])))

    def _adoption_access(self, company):
        try:
            self.env[self.model].with_company(company)._ls_require_adopt()
        except AccessError:
            return _('Only a Time off administrator can switch this on.')
        return False

    def _legacy_blocked(self):
        binding = self._route()
        if len(binding) != 1 or not binding.process_id.connected:
            return self._blocked_at(_('No company route is set for this request.'), Approval.action)
        if binding.workflow_id.draft_version_id:
            return self._blocked_at(_('There is an unfinished draft.'), Approval.action)
        if self.env['biz.approval.binding'].sudo().search_count([('workflow_id', '=', binding.workflow_id.id)]) != 1:
            return self._blocked_at(_('This route is shared with other requests.'), Approval.action)
        return False

    def blocked(self, company, payload=None):
        reason = super().blocked(company, payload)
        if reason:
            return reason
        if not company.pb_lp_adopted and not self._needs_paths(payload):
            return self._legacy_blocked()
        if not self._kinds(company):
            return self._blocked_at(_('Add a kind of leave.'))
        elif payload and payload.get('steps') == [] and self.env['pb.leave.path.use'].sudo().search_count([
                ('company_id', '=', company.id), ('leave_type_id', 'in', self._scope(company, payload).ids),
                ('unit_key', '!=', False)], limit=1):
            return self._blocked_at(_('Some groups have their own approval steps. Check those exceptions.'))
        elif payload and 'steps' in payload and self._changes_other_companies(company, payload):
            return self._blocked_at(_('This would change approval for another company too. Check shared leave.'))
        return False

    def _matching_path(self, company, payload):
        paths = self.env['pb.leave.path'].sudo().search([
            ('company_id', '=', company.id), ('unit_key', '=', False)])
        return next((path for path in paths.sorted(lambda p: not p.ready_key)
                     if self._path_steps(path) == payload['steps']), None)

    def _changes_other_companies(self, company, payload):
        from odoo.addons.pb_leave_setup.models.leave_path import READY_STEPS
        shared = [(kind, path) for kind, path in self._mains(company, payload) if not kind.company_id]
        if not shared:
            return False
        target = self._matching_path(company, payload)
        key = target.ready_key if target else False
        if not company.pb_lp_adopted and not key:
            # Adoption seeds missing ready-made paths. The save prefers
            # those over a custom path with the same steps.
            steps = [step['kind'] for step in payload['steps']]
            key = next((k for k, v in READY_STEPS.items() if v == steps), False)
            if key:
                target = None
        return self._shared_change(company, shared, target, key)

    def _shared_change(self, company, shared, target, key, *, restoring=None):
        from odoo.addons.pb_leave_setup.models.leave_path import READY_TO_VALIDATION, VALIDATION_TO_READY
        immediate = key == 'none'
        validation = restoring if restoring is not None else READY_TO_VALIDATION.get(key, 'hr')
        switching = []
        changes_validation = []
        for kind, path in shared:
            current = path.ready_key if path else VALIDATION_TO_READY.get(kind.leave_validation_type, 'hr')
            if (path and path == target) or (not path and current == key):
                continue  # _ls_assign does not write or mirror an unchanged main.
            if kind.leave_validation_type != validation:
                changes_validation.append(kind.id)
            if (current == 'none') != immediate:
                switching.append(kind.id)
        # A company falls back to the kind if it hasn't switched on paths
        # or if this kind became shared after the company seeded its mains.
        # The owner's unique index permits only one main per company/kind.
        if changes_validation:
            peers = self._peer_companies(company)
            if any(not c.pb_lp_adopted for c in peers):
                return True
            if peers and self.env['pb.leave.path.use'].sudo().search_count([
                    ('company_id', 'in', peers.ids), ('leave_type_id', 'in', changes_validation),
                    ('unit_key', '=', False)]) != len(peers) * len(changes_validation):
                return True
        return bool(switching and self.env['pb.leave.path.use'].sudo().search_count([
            ('company_id', '!=', company.id), ('leave_type_id', 'in', switching), ('unit_key', '=', False),
            ('path_id.ready_key', '!=' if immediate else '=', 'none')], limit=1))

    def _route(self):
        return Approval(self.env(su=True), self.question)._binding()

    def _route_steps(self):
        binding = self._route()
        if len(binding) != 1 or not binding.workflow_id.published_version_id:
            return None
        definition = binding.workflow_id.published_version_id.definition or {}
        if (definition.get('tiers') or {}).get('enabled'):
            return None
        rows = []
        for step in definition.get('steps', []):
            mode = (step.get('who') or {}).get('mode')
            if (step.get('kind') != 'approve' or mode not in ('manager', 'skip')
                    or step.get('condition') or step.get('min_amount')):
                return None
            rows.append({'kind': 'manager' if mode == 'manager' else 'manager2'})
        return rows

    def _path_steps(self, path):
        if not path or path.unit_key:
            return None
        rows = []
        for step in path.step_ids.sorted(lambda s: (s.sequence, s.id)):
            if step.kind not in self.allowed or step.tell_only or step.grouping_id:
                return None
            rows.append({'kind': step.kind})
        return rows

    def _mains(self, company, payload):
        kinds = self._scope(company, payload)
        uses = self.env['pb.leave.path.use'].sudo().search([
            ('company_id', '=', company.id), ('leave_type_id', 'in', kinds.ids), ('unit_key', '=', False)])
        paths = {use.leave_type_id.id: use.path_id for use in uses}
        return [(kind, paths.get(kind.id)) for kind in kinds]

    def current(self, company, payload=None):
        if self.model not in self.env:
            return None
        result = {'scope': (payload or {}).get('scope', 'all')}
        if not company.pb_lp_adopted:
            result.update(scope='all', steps=self._route_steps())
            if payload and 'long_days' in payload:
                result['long_days'] = False
        else:
            rows = [self._path_steps(path) for kind, path in self._mains(company, payload or {})]
            if not rows or any(row != rows[0] for row in rows):
                return None
            result['steps'] = rows[0]
            if payload is None or 'long_days' in payload:
                result['long_days'] = company.pb_lp_long_days if company.pb_lp_long_on else False
        try:
            return self.clean(result)
        except UserError:
            return None

    def extra_lines(self, company, payload, snapshot=None):
        if snapshot:
            switching = snapshot.get('adoption')
        else:
            switching = self.model in self.env and not company.pb_lp_adopted and self._needs_paths(payload)
        return [(_('Approval paths'), _('Turned on'))] if switching else []

    def compare(self, company, payload):
        info = super().compare(company, payload)
        if self.model in self.env and not company.pb_lp_adopted and self._needs_paths(payload):
            info['undo_available'] = True
        return info

    def unreadable(self, company, payload):
        rows = []
        if self.model in self.env and not company.pb_lp_adopted and self._needs_paths(payload):
            legacy = self.env[self.model].sudo().with_company(company)._ls_legacy(company.sudo())
            return [(_('Approval paths'), '\n'.join(legacy['lines']))]
        if self.blocked(company, payload):
            return super().unreadable(company, payload)
        if self.model in self.env and company.pb_lp_adopted:
            rows = [(kind.name, path.name if path else _('No main path')) for kind, path in self._mains(company, payload)]
            rows.append(('', _('These paths cannot be shown as one answer. You cannot undo this change here.')))
            return rows
        return super().unreadable(company, payload)

    def lines(self, payload, company):
        options = self.choices(company)
        scope = payload['scope']
        rows = [(_('Applies to'), options['all'] if scope == 'all' else ', '.join(options['scope'][i] for i in scope))]
        for index, row in enumerate(payload['steps'], 1):
            rows.append((_('Step %(number)s', number=index), options['steps'][row['kind']]))
        if not payload['steps']:
            rows.append((_('Approval'), _('None. Approved at once')))
        if 'long_days' in payload:
            days = payload['long_days']
            text = (_('HR also checks leave longer than %(days)s days', days=days) if days
                    else _('No extra HR check for long leave'))
            if scope != 'all':
                text = _('%(rule)s for every kind of leave', rule=text)
            rows.append((_('Long leave'), text))
        return rows

    def hidden(self, company, payload):
        if company.pb_lp_adopted and 'long_days' in payload:
            return {'long_days': company.pb_lp_long_days}
        return {}

    def restore(self, company, before, saved, records, hidden):
        self.apply(before, company)
        if hidden and not before['long_days']:
            self.env[self.model].set_extras(dict(long_on=False, **hidden))

    def target_ids(self, company, payload):
        if company.pb_lp_adopted:
            return [sorted(self._scope(company, payload).ids)]
        workflow = self._route().workflow_id
        return [workflow.id, workflow.published_version_id.id]

    def _route_version(self, company):
        workflow = company.sudo()._lp_legacy_workflow()
        return [workflow.id, workflow.published_version_id.id] if workflow else []

    def _legacy_snapshot(self, company):
        # Compare the owner's sentences in one language even if a different
        # administrator undoes the change. Display uses the reader's language.
        company = company.sudo().with_context(lang='en_US')
        return company.env[self.model].with_company(company)._ls_legacy(company)

    def _legacy_bindings(self, company):
        # Adoption can seed a company route as well as the managed paths.
        # Only the former survives unadopt(). Track edits and replacements.
        bindings = self.env['biz.approval.binding'].sudo().search([
            ('company_id', '=', company.id), ('process_id.key', '=', self.question.process_key),
            ('active', '=', True), ('workflow_id.managed_by', '=', False)], order='id')
        return [[b.id, b.revision, b.workflow_id.id, b.workflow_id.published_version_id.id,
                 b.workflow_id.draft_version_id.id] for b in bindings]

    def _path_stamp(self, company):
        # Two small, company-scoped aggregates. Include archived paths and
        # deletions. A row version distinguishes even two writes with the same
        # transaction timestamp. A table rewrite conservatively prevents undo.
        stamps = []
        for name in ('pb.leave.path', 'pb.leave.path.use'):
            model = self.env[name]
            model.flush_model()
            stamps.append(self.env.execute_query(SQL("""
                SELECT md5(string_agg(concat_ws('/', id, write_date, xmin, ctid), ',' ORDER BY id))
                  FROM %s WHERE company_id = %s
            """, SQL.identifier(model._table), company.id))[0][0])
        return stamps

    def _main_ids(self, company, payload):
        return sorted([[kind.id, path.id] for kind, path in self._mains(company, payload)])

    def _kind_approvals(self, company, payload):
        return sorted([[kind.id, kind.leave_validation_type] for kind in self._scope(company, payload)])

    def _long_rule(self, company):
        return dict(long_on=bool(company.pb_lp_long_on), long_days=company.pb_lp_long_days)

    def _save_reviewed(self, value, snapshot):
        company = self.env.company
        if company.pb_lp_adopted or not self._needs_paths(value):
            return self._save(value, snapshot=snapshot)
        if 'adopt_paths' not in self.confirmations or snapshot is None:
            raise UserError(_('Tick the box to turn on approval paths for this company.'))
        route = self._route_version(company)
        legacy = self._legacy_snapshot(company)
        bindings = self._legacy_bindings(company)
        approvals = self._kind_approvals(company, value)
        self.env[self.model].with_company(company).adopt_paths()
        if not company.pb_lp_adopted:
            raise UserError(_('Approval paths could not be turned on.'))
        adoption = dict(adopted=False, route=route, legacy=legacy, bindings=bindings,
                        saved_bindings=self._legacy_bindings(company),
                        approvals=approvals, mains=self._main_ids(company, value),
                        extras=self._long_rule(company))
        if not bindings and adoption['saved_bindings']:
            # The seed creates exactly one unmanaged, company-wide binding.
            # Never claim an existing route or archive a different binding.
            seeded = self._route()
            if len(adoption['saved_bindings']) != 1 or seeded.ids != [adoption['saved_bindings'][0][0]]:
                raise UserError(_('Approval paths could not be turned on.'))
            adoption['seeded_binding'] = seeded.id
        records = self._save(value, snapshot=snapshot)
        adoption.update(at=fields.Datetime.to_string(fields.Datetime.now()),
                        stamp=self._path_stamp(company), saved_extras=self._long_rule(company),
                        saved_approvals=self._kind_approvals(company, value))
        snapshot['adoption'] = adoption
        return records

    def can_restore(self, snapshot):
        if 'adoption' in snapshot:
            return bool(snapshot['adoption'].get('legacy') or snapshot['adoption']['route'])
        return super().can_restore(snapshot)

    def undo_issue(self, company, snapshot):
        adoption = snapshot.get('adoption')
        if not adoption or not self.can_restore(snapshot):
            return False
        previous = dict(adoption['mains'])
        scope = dict(scope=list(previous))
        approvals = dict(adoption.get('approvals', []))
        if approvals.keys() != previous.keys():
            return self._blocked_at(_('The earlier leave approval settings are missing.'))
        route_changed = (self._legacy_bindings(company) != adoption['saved_bindings']
                         if 'saved_bindings' in adoption else self._route_version(company) != adoption['route'])
        if (not company.pb_lp_adopted or self._path_stamp(company) != adoption['stamp']
                or self._kind_approvals(company, scope) != adoption.get('saved_approvals')
                or self._long_rule(company) != adoption['saved_extras']
                or route_changed):
            return self._blocked_at(_('Leave approvals have changed since this was saved.'))
        # A request sent on the new paths would lose its remaining steps if
        # the paths were switched off underneath it.
        if adoption.get('at') and self.env['hr.leave'].sudo().search_count([
                ('employee_id.company_id', '=', company.id), ('state', 'in', ('confirm', 'validate1')),
                ('create_date', '>=', adoption['at'])], limit=1):
            return self._blocked_at(_('Leave requests sent since this was saved are still waiting. Finish them first.'))
        # A neighbour may have reverted to its company route since the save.
        for kind, current in self._mains(company, scope):
            if not kind.company_id:
                target = self.env['pb.leave.path'].sudo().browse(previous[kind.id])
                if self._shared_change(company, [(kind, current)], target, target.ready_key,
                                       restoring=approvals[kind.id]):
                    return self._blocked_at(_('This would change approval for another company too. Check shared leave.'))
        return self._adoption_access(company)

    def restore_snapshot(self, company, saved, records, snapshot):
        adoption = snapshot.get('adoption')
        if not adoption:
            super().restore_snapshot(company, saved, records, snapshot)
            return self._remove_created_path(company, snapshot)
        from odoo.addons.pb_leave_setup.models.leave_path import READY_TO_VALIDATION, VALIDATION_TO_READY, _quiet
        studio = self.env[self.model].with_company(company)
        failed = _('The earlier value could not be restored. Nothing was changed.')
        approvals = dict(adoption['approvals'])
        for kind_id, path_id in adoption['mains']:
            path = studio._ls_path(path_id, company)
            original = approvals[kind_id]
            assign = studio
            if READY_TO_VALIDATION.get(path.ready_key, 'hr') != original:
                # A different company's main may have set the shared kind.
                # Restore its value through our own ready-made path, then
                # restore our dormant main without mirroring a second time.
                kind = studio._ls_kind(kind_id, company)
                key = VALIDATION_TO_READY.get(original)
                if kind.company_id or not key or key == 'none' or path.ready_key == 'none':
                    raise UserError(failed)
                if kind.leave_validation_type != original:
                    ready = self.env['pb.leave.path'].sudo().search([
                        ('company_id', '=', company.id), ('ready_key', '=', key)], limit=1)
                    if not ready or studio.set_kind_path(kind_id, ready.id).get('main_path_id') != ready.id:
                        raise UserError(failed)
                assign = _quiet(studio)
            if assign.set_kind_path(kind_id, path_id).get('main_path_id') != path_id:
                raise UserError(failed)
        studio.set_extras(adoption['extras'])
        self._remove_created_path(company, snapshot)
        studio.unadopt()
        if adoption.get('seeded_binding'):
            seeded = self._route()
            if (adoption['bindings'] or seeded.ids != [adoption['seeded_binding']]
                    or self._legacy_bindings(company) != adoption['saved_bindings']):
                raise UserError(failed)
            seeded.action_archive()
        if (company.pb_lp_adopted or self._main_ids(company, saved) != adoption['mains']
                or self._kind_approvals(company, saved) != adoption['approvals']
                or self._long_rule(company) != adoption['extras']
                or ('legacy' in adoption and self._legacy_snapshot(company) != adoption['legacy'])
                or ('bindings' in adoption and self._legacy_bindings(company) != adoption['bindings'])
                or self._route_version(company) != adoption['route']
                or self.current(company, saved) != snapshot['value']):
            raise UserError(failed)

    def _remove_created_path(self, company, snapshot):
        path_id = snapshot.get('created_path')
        if path_id:
            path = self.env['pb.leave.path'].sudo().browse(path_id).exists()
            if path and path.company_id == company and not path.use_ids:
                self.env[self.model].with_company(company).delete_path(path.id)

    def _save(self, payload, *, snapshot=None):
        company = self.env.company
        if not company.pb_lp_adopted:
            return Approval(self.env, self.question)._save({'rows': payload['steps']},
                                                          confirmations=self.confirmations)
        studio = self.env[self.model]
        match = self._matching_path(company, payload)
        if match:
            path_id = match.id
        else:
            labels = self.choices(company)['steps']
            base = ' → '.join(labels[row['kind']] for row in payload['steps'])
            taken = {p.name.strip().casefold() for p in self.env['pb.leave.path'].sudo().search([
                ('company_id', '=', company.id)])}
            name, number = base, 2
            while name.casefold() in taken:
                name, number = '%s (%d)' % (base, number), number + 1
            result = studio.save_path(False, dict(name=name, steps=payload['steps']))
            if not result['ok']:
                raise UserError(result['message'])
            path_id = result['path']['id']
            if snapshot is not None:
                snapshot['created_path'] = path_id
        kinds = self._scope(company, payload)
        for kind in kinds:
            result = studio.set_kind_path(kind.id, path_id)
            if result.get('main_path_id') != path_id:
                raise UserError(_('Check this kind of leave in Leave set-up first.'))
        if 'long_days' in payload:
            days = payload['long_days']
            studio.set_extras(dict(long_on=True, long_days=days) if days else dict(long_on=False))
        # A single nested list cannot be mistaken for a workflow/version pair.
        # Pin "all" so undo never changes a kind added after this decision.
        return [sorted(kinds.ids)]

    def same_target(self, company, saved, records):
        if company.pb_lp_adopted:
            return records == self.target_ids(company, saved)
        binding = self._route()
        return len(binding) == 1 and records == [binding.workflow_id.id, binding.workflow_id.published_version_id.id]

    def warnings(self, payload, company):
        kinds = [row['kind'] for row in payload['steps'] if row['kind'] in ('manager', 'manager2', 'head')]
        if not kinds:
            return []
        # Resolve the same three seats as hr.leave, once per distinct login.
        # The employee's department can come from a version, so let the ORM
        # build its joins. Never fetch the company's employee list.
        staff = self.env['hr.employee'].sudo()
        query = staff._search([('company_id', '=', company.id), ('active', '=', True)])
        columns = [SQL('%s AS %s', staff._field_to_sql(query.table, field, query), SQL.identifier(field))
                   for field in ('user_id', 'leave_manager_id', 'parent_id', 'department_id')]
        staff.flush_model(['user_id', 'parent_id', 'company_id'])
        self.env['hr.department'].flush_model(['manager_id'])
        groups = self.env.execute_query(SQL('''
            SELECT seat.kind, NULLIF(seat.uid, employee.user_id), COUNT(*)
              FROM %s employee
              LEFT JOIN hr_employee manager ON manager.id = employee.parent_id AND manager.company_id = %s
              LEFT JOIN hr_employee senior ON senior.id = manager.parent_id AND senior.company_id = %s
              LEFT JOIN hr_department department ON department.id = employee.department_id
              LEFT JOIN hr_employee head ON head.id = department.manager_id AND head.company_id = %s
              CROSS JOIN LATERAL (VALUES
                  ('manager', COALESCE(employee.leave_manager_id, manager.user_id)),
                  ('manager2', senior.user_id), ('head', head.user_id)
              ) seat(kind, uid)
             WHERE seat.kind IN %s
             GROUP BY 1, 2
        ''', query.subselect(*columns), company.id, company.id, company.id, tuple(kinds)))
        users = self.env['res.users'].sudo().browse({uid for key, uid, count in groups if uid})
        allowed = {user.id for user in users if user._can_hold_approval_seat(company)}
        counts = dict.fromkeys(kinds, 0)
        for key, uid, count in groups:
            if uid not in allowed:
                counts[key] += count
        messages = {'manager': _('%(count)s people have no manager who can approve.', count=counts.get('manager', 0)),
                    'manager2': _('%(count)s people have no manager’s manager who can approve.', count=counts.get('manager2', 0)),
                    'head': _('%(count)s people have no department head who can approve.', count=counts.get('head', 0))}
        suffix = (_('That step is skipped and the HR team is asked instead.')
                  if company.pb_lp_adopted or self._needs_paths(payload) else _('Check the company route in Approvals.'))
        single = {'manager': _('1 person has no manager who can approve.'),
                  'manager2': _('1 person has no manager’s manager who can approve.'),
                  'head': _('1 person has no department head who can approve.')}
        return [(single[k] if counts[k] == 1 else messages[k]) + ' ' + suffix for k in kinds if counts[k]]

    def example_fields(self, payload, company):
        return [dict(key='employee_id', label=_('Who is asking?'), type='person', required=True),
                dict(key='kind_id', label=_('Kind of leave'), type='choice', required=True,
                     choices={kind.id: kind.name for kind in self._scope(company, payload)}),
                dict(key='days', label=_('Days of leave'), type='number', min=.5, step=.5, default=1, required=True)]

    def example_people(self, term):
        return self.env[self.model].search_employees(term)

    def example(self, payload, company, inputs):
        value = self.clean(payload)
        employee = _integer(inputs.get('employee_id'), _('Choose who is asking.'))
        kind = _integer(inputs.get('kind_id'), _('Choose a kind of leave.'))
        if kind not in self._scope(company, value).ids:
            raise UserError(_('Choose a kind of leave covered by this answer.'))
        draft = dict(steps=[s['kind'] for s in value['steps']])
        if 'long_days' in value:
            draft['long_days'] = value['long_days']
        result = self.env[self.model].try_example(kind, employee, inputs.get('days', 1),
                                                  inputs.get('date_from'), draft=draft)
        rows = [(result['who'], result['kind'])]
        for step in result['asked']:
            rows.append((step['who'], ' · '.join(filter(None, [', '.join(step['names']), step['why']]))))
        return _text(rows + [('', note) for note in result['notes']])
