"""Time and attendance answers. Each save owns only its part of the setting."""
from hashlib import sha256
import json
import math
import re

from odoo import SUPERUSER_ID, _
from odoo.exceptions import UserError

from .packs import Pack, QuotedNumbers, RuleSetPack, TimeChecks, _integer, _keys, _step, _text


def _date_text(env, value, end=None):
    from datetime import date
    from babel.dates import format_date

    def parse(day):
        return date.fromisoformat(day) if isinstance(day, str) else day

    first = parse(value)
    last = parse(end) if end else first
    locale = env.lang or 'en_US'
    pattern = "d MMM y" if not locale.startswith('vi') else "d MMM, y"

    def display(day, fmt):
        return format_date(day, format=fmt, locale=locale)

    if first == last:
        return display(first, pattern)
    left = pattern if first.year != last.year else 'd MMM' if first.month != last.month else 'd'
    return display(first, left) + '–' + display(last, pattern)


def _box_error(field, reason, **location):
    error = UserError(str(reason))
    error.time_box = dict(time=True, field=field, **location)
    return error


def _row_error(index, field, reason):
    return _box_error(field, _('Row %(row)s. %(reason)s', row=index + 1, reason=str(reason)), row=index)


def _switch(env, label):
    return dict(label=label, type='one', choices={'yes': env._('Yes'), 'no': env._('No')})


def _number(label, bounds, whole=False):
    return dict(label=label, type='number', min=bounds[0], max=bounds[1], whole=whole)


def _time(env, value):
    if not isinstance(value, str) or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]', value):
        raise UserError(env._('Enter a time like 08:30.'))
    return value


def _cell(env, spec, value):
    if spec['type'] == 'one':
        if type(value) is bool:
            return value
        if value in ('yes', 'no'):
            return value == 'yes'
        raise UserError(env._('Choose yes or no.'))
    if spec['type'] == 'time':
        return _time(env, value)
    low, high = spec['min'], spec['max']
    if spec['whole']:
        message = env._('Enter a whole number from %(low)s to %(high)s.',
                        low=_display(low, env.lang), high=_display(high, env.lang))
        return _integer(value, message, low, high)
    if isinstance(value, str) and re.fullmatch(r'[0-9]{1,12}(?:\.[0-9]+)?', value):
        value = float(value)
    if (type(value) not in (int, float) or value < low or value > 1e308 or not math.isfinite(value)
            or (high is not None and value > high)):
        if high is None:
            raise UserError(env._('Enter zero or more hours.'))
        raise UserError(env._('Enter a number from %(low)s to %(high)s.',
                              low=_display(low, env.lang), high=_display(high, env.lang)))
    return float(value)


class TimeAnswer:
    """Common draft, review and history rules. Never infer a new switch from an old answer."""

    def review_notes(self, payload, after_lines):
        # Rate notes may include named nationalities before the final undo note.
        # Keep the actual settings in the comparison, even when a note has a label.
        if not after_lines or after_lines[-1][0] or len(after_lines) == 1:
            return []
        if self.name in ('rule_rates', 'rule_night'):
            return after_lines[len(self.lines(payload, self.env.company)):]
        return after_lines[-1:] if self.name in (
            'overtime_rules', 'ot_limits', 'clock_extra_hours', 'clock_handling') else []

    def submitted_lines(self, payload, company):
        return self.client_lines(payload, company)

    def client_request_option(self):
        return True

    def client_example(self, payload, company):
        return ''

    def sheet_choices(self):
        # Retain the words for earlier choices in the administrator's history.
        from .question_editor import CHOICES
        return [dict(key=k, label=self.env._(label), usual=False)
                for k, label in CHOICES.get(self.key, [('yes', 'Yes'), ('no', 'No')])]

    def review_access(self, company):
        if self.model in self.env and not self.can_open(company):
            if isinstance(self, RuleSetPack) or self.name == 'overtime_rules':
                return _('Ask an attendance manager to check these rules.')
            if self.name in ('self_service_time', 'hours_for_pay'):
                return _('Ask a Settings administrator to check this answer.')
            if self.name in ('shift_cover', 'schedule_budget'):
                return _('Ask an attendance or payroll manager to check the schedule.')
            if self.name in ('workforce_menu', 'clock_extra_hours', 'clock_handling'):
                return _('Ask an attendance officer to check this answer.')
            return _('Ask an attendance manager to check this answer.')
        return False

    def previous_text(self, value):
        if isinstance(value, dict) and ('choice' in value or 'words' in value or
                any(isinstance(r, dict) and any(str(k).isdecimal() for k in r) for r in value.get('rows') or [])):
            return super().previous_text(value)
        return ''

    def read_answer(self, value):
        # History is shown separately. Do not put numbered cells in a new table.
        if self.previous_text(value):
            return {}
        return super().read_answer(value)

    def supported(self, raw, quote):
        # Never infer a switch, a shift id or a time from a number in a quote.
        numbers = QuotedNumbers(quote)
        specs = self.choices(self.env.company)
        return all(isinstance(specs.get(key), dict) and specs[key].get('type') == 'number'
                   and numbers.has(_cell(self.env, specs[key], v))
                   for key, v in raw.items())


def _display(value, language=None):
    if isinstance(value, float) and not value.is_integer():
        from babel.numbers import format_decimal
        return format_decimal(value, locale=language or 'en_US', decimal_quantization=False, group_separator=False)
    return str(int(value)) if isinstance(value, float) else str(value)


class Values(TimeAnswer):
    def steps(self, payload):
        result = []
        for key, spec in self.choices(self.env.company).items():
            options = spec.get('choices', {k: v for k, v in spec.items() if k not in ('type', 'label')})
            result.append(_step(key, spec['label'], spec['type'], options))
        return result

    def _answered(self, key, payload):
        try:
            _cell(self.env, self.choices(self.env.company)[key], payload.get(key))
            return True
        except UserError:
            return False

    def clean(self, payload):
        specs = self.choices(self.env.company)
        _keys(payload, specs)
        clean = {}
        for key, spec in specs.items():
            try:
                clean[key] = _cell(self.env, spec, payload.get(key))
            except UserError as exc:
                reason = str(exc)[:1].lower() + str(exc)[1:]
                raise _box_error(key, _('%(label)s — %(reason)s', label=spec['label'], reason=reason)) from None
        return clean

    def lines(self, payload, company):
        result = []
        for key, spec in self.choices(company).items():
            if key in payload:
                value = payload[key]
                if type(value) is bool:
                    value = _('Yes') if value else _('No')
                result.append((spec['label'], _display(value, self.env.lang)))
        return result

    def client_partial_lines(self, payload):
        return self.lines(payload, self.env.company) or [('', self.previous_text(payload) or self.question.name)]


class RuleAnswer(RuleSetPack):
    def current(self, company, payload=None):
        if self.model not in self.env:
            return None
        rules = self._usual_read(('time_rules', company.id), lambda: self._active_rules(company))
        return self._read(rules, payload) if rules is not None else None

    def _active_rules(self, company):
        studio = self.studio.with_context(allowed_company_ids=company.ids)
        state, policy, active = studio._rules_state()
        if state != 'active':
            return None
        # A scoped client plan can show the comparison without granting
        # Workforce access. Never return the full setting to the client.
        return studio._rules_payload(state, policy) if self.env.su else studio.rules()

    def example_fields(self, payload, company):
        return [dict(key='employee_id', label=_('Whose shift should we try?'), type='person', required=True),
                dict(key='in_minutes', label=_('Minutes after the start'), type='number', default=0),
                dict(key='out_minutes', label=_('Minutes after the finish'), type='number', default=30),
                dict(key='day_kind', label=_('Kind of day'), type='choice', default='weekday',
                     choices={'weekday': _('Workday'), 'weekend': _('Rest day'), 'holiday': _('Public holiday')})]

    def example_people(self, term):
        return [dict(id=p['id'], name=p['name'], job=p['department'])
                for p in self.studio.find_people(term, limit=8)]

    def example(self, payload, company, inputs):
        employee = _integer(inputs.get('employee_id'), _('Choose a person for this example.'))
        sample = self.studio.rules()
        changes = self._changes(self.clean(payload))
        if 'shifts' in changes:
            by_id = {row['shift_id']: row for row in changes.pop('shifts')}
            sample['shifts'] = [by_id.get(row['shift_id'], row) for row in sample['shifts']]
        for key, values in changes.items():
            sample[key].update(values)
        sample['preview_ungrouped_as_worker'] = True
        result = self.studio.pay_example(employee, inputs.get('in_minutes', 0), inputs.get('out_minutes', 30),
                                         rules=sample, day_kind=inputs.get('day_kind', 'weekday'))
        if result.get('error') and result.get('fix') == 'people':
            if not any(day.get('shift_id') for day in (self.studio.person_week(employee) or {}).get('days', [])):
                raise UserError(_('%s has no working week yet. Assign one in Workforce under Who works what.', result['name']))
            raise UserError(_('Choose Worker or Manager for %s in Workforce under Who works what.', result['name']))
        self._checked(result)

        def hours(key):
            return _display(round(result[key], 2), self.env.lang)

        summary = _('Normal hours %(normal)s. Overtime %(extra)s hours at %(rate)s%%.',
                    normal=hours('normal_hours'), extra=hours('overtime_hours'), rate=result['rate_percent'])
        if result.get('assumed_worker'):
            summary = _('This example uses Worker because no group is set.') + ' ' + summary
        late = result.get('late_minutes') or self.studio._int(inputs.get('in_minutes'), 0)
        if late > 0:
            summary += ' ' + (_('Arrived one minute late.') if late == 1 else _('Arrived %s minutes late.', late))
        if result.get('taken_off_hours'):
            summary = _('%(summary)s Late arrival reduced paid time by %(hours)s hours.',
                        summary=summary, hours=hours('taken_off_hours'))
        if result['night_on']:
            return _('%(summary)s Night work %(hours)s hours at %(rate)s%% extra.',
                     summary=summary, hours=hours('night_hours'), rate=result['night_percent'])
        return summary


class RuleClockWindow(Values, RuleAnswer):
    name = 'rule_clock_window'
    sensitivity = 'pay'
    usual = 'current'
    fields = ('before', 'after')

    def choices(self, company):
        from odoo.addons.pb_workforce_setup.models.rules import CLOCK_HOURS
        return dict(before=_number(_('Hours before each shift'), CLOCK_HOURS),
                    after=_number(_('Hours after each shift'), CLOCK_HOURS))

    def _read(self, rules, payload):
        return rules['clock']

    def _changes(self, payload):
        return {'clock': payload}


class RateAnswer(Values, RuleAnswer):
    """The service writes only changed percentages, to both company picks."""

    def _rate_targets(self, payload):
        from odoo.addons.pb_workforce_setup.models.rules import RATE_TYPES
        live = self.studio._rates_payload()
        rates = self._changes(payload)['rates']
        for key, kind in RATE_TYPES:
            if key in rates and rates[key] != live[key]:
                own, create = self.studio._rate_targets(kind)
                yield key, own, create, live[key], rates[key]

    def save_access(self, company, payload, undo=False):
        reason = super().save_access(company, payload, undo)
        if reason:
            return reason
        if not self._has_access(self.env['hr.overtime.config'], 'read', 'write', 'create') or not self._has_access(
                self.env['hr.overtime.request'], 'read'):
            return _('You need Attendance manager access to change overtime rates.')
        return False

    def _affected_rates(self, payload):
        """A new company-wide row also replaces every shared nationality pick."""
        from odoo.addons.pb_workforce_setup.models.rules import RATE_TYPES
        config = self.env['hr.overtime.config']
        company = self.env.company
        for key, own, create, prior, target in self._rate_targets(payload):
            offset = 100 if key == 'night' else 0
            picks = own
            missing = False
            if create:
                kind = dict(RATE_TYPES)[key]
                countries = config.search([('company_id', '=', False), ('overtime_type', '=', kind)]).country_id
                for country in [False, *countries]:
                    pick = config._pb_pick(kind, country, company)
                    if not pick:
                        missing = True
                    elif not pick.company_id:
                        picks |= pick
            rates = [(row, round(row.rate_multiplier * 100 - offset, 8)) for row in picks]
            if missing:
                rates.append((None, None))
            yield key, prior, rates

    def blocked(self, company, payload=None):
        reason = super().blocked(company, payload)
        if reason or not payload:
            return reason
        for key, record in self.studio._rate_rows().items():
            if record and key in self._changes(payload)['rates']:
                percent = record.rate_multiplier * 100
                if abs(percent - round(percent)) > 1e-7:
                    return self._blocked_at(_('An existing rate has a fraction. Only whole percentages can be saved here.'))
        for key, prior, picks in self._affected_rates(payload):
            if any(percent != round(percent) for row, percent in picks if row):
                return self._blocked_at(_('An existing rate has a fraction. Only whole percentages can be saved here.'))
            if len({percent for row, percent in picks if row and row.company_id}) > 1:
                return self._blocked_at(_('The overtime rates differ. Check each rate in Workforce setup.'))
        return False

    def _differences(self, payload):
        return {key: [[row.country_id.id if row else False, percent] for row, percent in picks]
                for key, prior, picks in self._affected_rates(payload)
                if any(percent != prior for row, percent in picks)}

    def compare(self, company, payload):
        info = super().compare(company, payload)
        if self.model in self.env and self._differences(payload):
            info['undo_available'] = False
        return info

    def can_restore(self, snapshot):
        return super().can_restore(snapshot) and not snapshot.get('hidden', {}).get('differences')

    def confirmation(self, payload, company):
        ticks = super().confirmation(payload, company)
        ids = [row.id for key, own, create, prior, target in self._rate_targets(payload)
               for row in own if abs(row.rate_multiplier - (target + (100 if key == 'night' else 0)) / 100) > 1e-9]
        if ids:
            count = self.env['hr.overtime.request'].search_count([
                ('company_id', '=', company.id), ('overtime_config_id', 'in', ids)])
            if count:
                message = (_('One earlier overtime request will also use the new rate.') if count == 1 else
                           _('%s earlier overtime requests will also use the new rate.', count))
                ticks.append(dict(code='earlier', message=message))
        return ticks

    def hidden(self, company, payload):
        # Catch a rate changed outside the country shown by the screen, too.
        from odoo.addons.pb_workforce_setup.models.rules import RATE_TYPES
        own = {key: [[r.id, r.rate_multiplier] for r in self.studio._rate_targets(kind)[0]]
               for key, kind in RATE_TYPES if key in self.fields or key == 'night' and 'extra' in self.fields}
        return dict(own=own, differences=self._differences(payload))

    def _save(self, payload):
        changed = {key for key, *rest in self._rate_targets(payload)}
        records = super()._save(payload)
        # The screen shows one percentage. Verify the other company pick as well.
        rates = self._changes(payload)['rates']
        for key, rows in self.hidden(self.env.company, payload)['own'].items():
            if key not in changed:
                continue
            target = rates[key] + (100 if key == 'night' else 0)
            if not rows or any(abs(rate * 100 - target) > 1e-7 for ident, rate in rows):
                raise UserError(_('The overtime rate did not match. Nothing was changed.'))
        return records

    def restore_snapshot(self, company, saved, records, snapshot):
        # A newly created company row stays. Verify the percentages on both picks.
        before = snapshot['value']
        self.apply(before, company)
        self.verify(company, before, saved)

    def extra_lines(self, company, payload, snapshot=None):
        if self.model not in self.env or not self._changes(payload)['rates']:
            return []
        different = (snapshot.get('hidden', {}).get('differences') if snapshot else self._differences(payload))
        if different:
            lines = []
            if 'night' in different:
                lines.append(('', _('Night rates are saved even when extra pay for night work is off.')))
            for key, picks in different.items():
                label = self.choices(company)['extra' if key == 'night' else key]['label']
                for country, rate in picks:
                    group = self.env['res.country'].browse(country).name if country else _('Other nationalities')
                    message = (_('%s had no saved rate.', group) if rate is None else
                               _('%(group)s previously used %(rate)s%%.', group=group, rate=_display(rate, self.env.lang)))
                    lines.append((label, message))
            if any(rate is None for picks in different.values() for country, rate in picks):
                lines.append(('', _('You cannot undo this change here. A new company rate cannot be removed here.')))
            else:
                lines.append(('', _('You cannot undo this change here. One rate will replace different rates by nationality.')))
            return lines
        if not snapshot and not any(self._rate_targets(payload)):
            return []
        return [('', _('Undo restores the percentages. Any new company rates stay in place.'))]


class ConditionalValues:
    """No follow-up controls when off. Keep the complete prior value for undo."""
    def _off(self, payload):
        value = payload.get(self.fields[0])
        return value is False or value == 'no'

    def steps(self, payload):
        steps = super().steps(payload)
        return steps[:1] if self._off(payload) else steps

    def clean(self, payload):
        _keys(payload, self.fields)
        return {self.fields[0]: False} if self._off(payload) else super().clean(payload)

    def edit(self, payload, changes):
        value = super().edit(payload, changes)
        return self.clean(value) if self._off(value) else value

    def lines(self, payload, company):
        return super().lines(self.clean(payload) if self._off(payload) else payload, company)

    def equal(self, a, b):
        off = {self.fields[0]: False}
        if a and b and (a == off or b == off):
            return self._off(a) and self._off(b)
        return super().equal(a, b)

    def restore_snapshot(self, company, saved, records, snapshot):
        # Only a server snapshot may restore inactive fields. The review
        # already checked the target, permissions and current saved value.
        before = super().clean(snapshot['value'])
        self._save_reviewed(before, None)
        self.verify(company, before, saved)


class RuleNight(ConditionalValues, RateAnswer):
    name = 'rule_night'
    sensitivity = 'pay'
    usual = 'current'
    fields = ('on', 'from', 'to', 'extra')

    def choices(self, company):
        from odoo.addons.pb_workforce_setup.models.rules import NIGHT_EXTRA
        return {'on': _switch(self.env, _('Pay extra for night work?')),
                'from': dict(type='time', label=_('Night starts')),
                'to': dict(type='time', label=_('Night ends')),
                'extra': _number(_('Extra pay as a percentage'), NIGHT_EXTRA, True)}

    def clean(self, payload):
        if (not self._off(payload) and payload.get('from') and payload.get('from') == payload.get('to')):
            raise _box_error('to', _('Choose different times for the start and end of the night.'))
        return super().clean(payload)

    def _answered(self, key, payload):
        if key == 'to' and payload.get('from') == payload.get('to'):
            return False
        return super()._answered(key, payload)

    def _read(self, rules, payload):
        return dict(rules['night'], extra=rules['rates']['night'])

    def _changes(self, payload):
        return dict(night={k: payload[k] for k in ('on', 'from', 'to') if k in payload},
                    rates={'night': payload['extra']} if 'extra' in payload else {})


class RuleRates(RateAnswer):
    name = 'rule_rates'
    sensitivity = 'pay'
    usual = 'current'

    @property
    def fields(self):
        from odoo.addons.pb_workforce_setup.models.rules import RATE_TYPES
        return tuple(key for key, kind in RATE_TYPES if key != 'night')

    def choices(self, company):
        from odoo.addons.pb_workforce_setup.models.rules import OVERTIME_PERCENT
        labels = dict(normal=_('Workday pay as a percentage'), rest_day=_('Rest day pay as a percentage'),
                      holiday=_('Public holiday pay as a percentage'))
        return {key: _number(labels[key], OVERTIME_PERCENT, True)
                for key in self.fields}

    def _read(self, rules, payload):
        return {key: rules['rates'][key] for key in self.fields}

    def _changes(self, payload):
        return {'rates': payload}


class RuleShifts(TimeAnswer, RuleAnswer):
    name = 'rule_shifts'
    sensitivity = 'pay'
    fields = ('rows',)
    columns = ('shift_id', 'overtime_from', 'break_start', 'break_minutes',
               'second_break_start', 'second_break_minutes')

    def _shifts(self, company):
        if self.model not in self.env:
            return {}
        shifts, used = self.studio.with_context(allowed_company_ids=company.ids)._rule_shifts()
        return {s.id: s for s in shifts if s.id in used}

    def later(self, company):
        if not any(s.company_id == company for s in self._shifts(company).values()):
            return dict(client=_('We will ask this after you put one of this company’s shifts in a working week.'),
                        admin=_('Not asked yet. Add one of this company’s shifts to a working week first.'),
                        workbook=_('We left out the break times because no company shift is in a working week.'))
        return False

    def choices(self, company):
        rows = []
        for shift in self._shifts(company).values():
            rows.append(dict(shift_id=shift.id, name=shift.name, start=self.studio._hhmm(shift.start_hour),
                             end=self.studio._hhmm(shift.end_hour), minutes=round(shift.break_duration * 60),
                             fixed='' if shift.company_id == company else _('This shift is shared with other companies.')))
        return dict(rows=rows, columns=dict(overtime_from=_('Normal finishing time'),
                    break_start=_('First break starts'), break_minutes=_('First break in minutes'),
                    second_break_start=_('Second break starts'), second_break_minutes=_('Second break in minutes')))

    def steps(self, payload):
        return [_step('rows', self.question.name, 'table', self.choices(self.env.company))]

    def clean(self, payload):
        _keys(payload, self.fields)
        shifts = self._shifts(self.env.company)
        rows = payload.get('rows')
        if not isinstance(rows, list) or not rows or len(rows) > len(shifts):
            raise UserError(_('Choose a shift in a working week.'))
        result = {}
        for index, row in enumerate(rows):
            _keys(row, self.columns)
            ident = _integer(row.get('shift_id'), _('Choose a shift in a working week.'))
            shift = shifts.get(ident)
            if not shift or shift.company_id != self.env.company or ident in result:
                raise UserError(_('Choose each shift once. Use only this company’s shifts in a working week.'))
            total = round(shift.break_duration * 60)
            problem = _('%(shift)s — the two breaks must add up to %(total)s minutes. To change the total, open Shifts.',
                        shift=shift.name, total=total)
            def duration(key, default=None):
                try:
                    return _integer(row.get(key, default), problem, 0, 1440)
                except UserError as exc:
                    raise _row_error(index, key, exc) from None

            first = duration('break_minutes')
            second = duration('second_break_minutes', 0)
            if first + second != total:
                raise _row_error(index, 'second_break_minutes' if second else 'break_minutes', problem)
            start = self.studio._hhmm(shift.start_hour)
            line = dict(shift_id=ident, break_minutes=first, second_break_minutes=second,
                        break_start=start, second_break_start='')
            for key, label, needed in [('overtime_from', _('Normal finishing time'), True),
                                       ('break_start', _('First break starts'), first),
                                       ('second_break_start', _('Second break starts'), second)]:
                if needed:
                    try:
                        line[key] = _time(self.env, row.get(key))
                    except UserError:
                        raise _row_error(index, key, _('%(shift)s — %(box)s — enter a time like 08:30.',
                                                     shift=shift.name, box=label)) from None
            span = self.studio._span_minutes(shift)

            def offset(field):
                return round(self.studio._offset_of(shift, line[field]) * 60)

            if not 0 < offset('overtime_from') <= span:
                raise _row_error(index, 'overtime_from', shift.name + ' — ' + _('Normal time must end after the shift starts and by the time it finishes.'))
            breaks = [(offset(k), offset(k) + n) for k, n in (
                ('break_start', first), ('second_break_start', second)) if n]
            for key, minutes in [('break_start', first), ('second_break_start', second)]:
                if minutes and offset(key) + minutes > span:
                    raise _row_error(index, key, shift.name + ' — ' + _('Keep each break inside the shift.'))
            if len(breaks) == 2 and max(b[0] for b in breaks) < min(b[1] for b in breaks):
                raise _row_error(index, 'second_break_start', shift.name + ' — ' + _('The two breaks must not overlap.'))
            self.studio._clean_shift_line(shift, line)
            result[ident] = line
        return dict(rows=[result[k] for k in sorted(result)])

    def _read(self, rules, payload):
        selected = {row['shift_id'] for row in payload['rows']} if payload else None
        rows = []
        for row in rules['shifts']:
            if row['in_weeks'] and (selected is None or row['shift_id'] in selected):
                if row['problem'] or not row['stored']:
                    return None
                rows.append({key: row[key] for key in self.columns})
        if not rows or (selected is not None and len(selected) != len(rows)):
            return None
        try:
            return self.clean(dict(rows=rows))
        except UserError:
            return None

    def _changes(self, payload):
        return dict(shifts=[dict(row, touched=True) for row in payload['rows']])

    def submitted_lines(self, payload, company):
        return self.lines(payload, company, include_omitted=False)

    def lines(self, payload, company, include_omitted=True):
        shifts = self._shifts(company)
        lines = []
        for row in payload['rows']:
            shift = shifts.get(row['shift_id'])
            parts = [_('Normal time ends at %s.', row['overtime_from'])]
            for prefix in ('', 'second_'):
                if row[prefix + 'break_minutes']:
                    parts.append(_('Break at %(time)s for %(minutes)s minutes.',
                                   time=row[prefix + 'break_start'], minutes=row[prefix + 'break_minutes']))
            lines.append((shift.name if shift else _('Earlier shift'), ' '.join(parts)))
        omitted = set(shifts) - {r['shift_id'] for r in payload['rows']}
        if include_omitted and omitted:
            lines.append((_('Shifts left out of this answer'), ', '.join(shifts[i].name for i in sorted(omitted))))
        return lines


class CompanyValues(Values, TimeChecks, Pack):
    def client_match(self, company, decision):
        # These services check the account's own groups even in a scoped
        # plan read. Only the equality result may leave this comparison.
        if (self.name in ('self_service_time', 'hours_for_pay', 'pay_change_alert', 'other_name_account')
                and self.env.su and self.env.user.share and company == self.env.user.company_id
                and decision.answer_id.plan_id.company_id == company and decision.answer_id.question_id == self.question
                and self.recorded_match(decision)):
            question = self.question.with_user(SUPERUSER_ID).with_context(
                allowed_company_ids=company.ids, active_test=True)
            reader = question._pack()
            _current, same = Pack.client_match(reader, company, decision)
            return None, same
        return super().client_match(company, decision)

    def service(self, company):
        return self.env[self.model].with_context(allowed_company_ids=company.ids)

    def blocked(self, company, payload=None):
        return super().blocked(company, payload) or (self.later(company) or {}).get('admin', False)

    def current(self, company, payload=None):
        if self.model not in self.env:
            return None
        return self._read(self.service(company))

    def _save(self, payload):
        self._checked(self._write(self.service(self.env.company), payload))
        return self.env.company.ids

    def example(self, payload, company, inputs):
        return _text(self.lines(self.clean(payload), company))


class OvertimeLimits(CompanyValues):
    name = 'ot_limits'
    sensitivity = 'pay'
    usual = 'current'
    model = 'pb.settings'
    ref = 'pb_hr_workforce.action_pb_ot_ceiling'
    action = 'pb_workforce_workspace.action_overtime_ceilings'

    @property
    def label(self):
        return _('Workforce › Overtime limits')

    @property
    def fields(self):
        from odoo.addons.pb_settings.models.inplace_settings import OT_FIELDS
        return OT_FIELDS

    def choices(self, company):
        from odoo.addons.pb_settings.models.inplace_settings import OT_MAX
        labels = dict(daily_cap=_('Hours a day'), weekly_cap=_('Hours a week'),
                      biweekly_cap=_('Hours in two weeks'), monthly_cap=_('Hours a month'),
                      annual_cap=_('Hours a year'), annual_cap_special=_('Hours a year for special sectors'))
        # Allow a 31-day month and a leap year, even when planning ahead.
        limits = dict(monthly_cap=31 * 24, annual_cap=366 * 24, annual_cap_special=366 * 24)
        limits.update(OT_MAX)
        return {key: _number(labels[key], (0, limits[key])) for key in self.fields}

    def can_open(self, company, payload=None):
        return 'pb.ot.ceiling' in self.env and self._has_access(self.env['pb.ot.ceiling'], 'read')

    def save_access(self, company, payload, undo=False):
        if not self.can_open(company) or not self._has_access(self.env['pb.ot.ceiling'], 'write', 'create'):
            return _('You need Attendance manager access to change overtime limits.')
        return False

    def _read(self, service):
        return service.ot_ceiling()['caps'] if 'pb.ot.ceiling' in self.env else None

    def _write(self, service, payload):
        return service.ot_ceiling_save(payload)

    def hidden(self, company, payload):
        return dict(own=self.service(company).ot_ceiling()['own'])

    def restore_snapshot(self, company, saved, records, snapshot):
        self.apply(snapshot['value'], company)
        self.verify(company, snapshot['value'], saved)

    def undo_confirmation(self, snapshot, company):
        return [dict(code='bonus', message=_('Undo restores the earlier limits. Hours above them are still paid as bonus hours.'))]

    def confirmation(self, payload, company):
        return [dict(code='bonus', message=_('Hours above the limit are paid as bonus hours. They are not stopped.'))]

    def lines(self, payload, company):
        return [(spec['label'], _('No limit') if payload[key] == 0 else _display(payload[key], self.env.lang))
                for key, spec in self.choices(company).items() if key in payload]

    def extra_lines(self, company, payload, snapshot=None):
        return [('', _('Undo restores the limits. This company keeps its own copy.'))]


class WorkforceSwitch(CompanyValues):
    model = 'pb.workforce.setup'
    ref = 'workforce_workspace/setup'
    action = 'pb_workforce_setup.action_setup_studio'
    fields = ('on',)

    def sheet_choice(self, key):
        return self.clean({'on': key})

    def can_open(self, company, payload=None):
        return super().can_open(company) and self.service(company)._can_read()


class WorkforceMenu(WorkforceSwitch):
    name = 'workforce_menu'
    sensitivity = 'everyday'
    usual = 'current'

    @property
    def label(self):
        return _('Workforce › Settings › Workforce setup')

    def choices(self, company):
        return dict(on=_switch(self.env, _('Show one Workforce menu?')))

    def _read(self, service):
        return dict(on=bool(service.env.company.pb_workforce_workspace_enabled))

    def _write(self, service, payload):
        return service.set_workforce_menu(payload['on'])


class ClockExtraHours(WorkforceSwitch):
    name = 'clock_extra_hours'
    sensitivity = 'pay'
    shared = True
    usual = 'current'
    step = 'rules'

    @property
    def label(self):
        return _('Workforce › Settings › Workforce setup › Late and overtime rules')

    def choices(self, company):
        return dict(on=_switch(self.env, _('Use the built-in rules to count extra hours on attendance records?')))

    def _read(self, service):
        state = service._extra_hours_state()
        return dict(on=state['on']) if state else None

    def blocked(self, company, payload=None):
        issue = super().blocked(company, payload)
        if issue:
            return issue
        state = self.service(company)._extra_hours_state()
        if not state:
            return _('The built-in extra hours setting is not available.')
        if payload and payload['on'] and not state['on'] and not self._restorable(company):
            return _('There are no saved extra hours rules to put back. Open Workforce setup.')
        if state['on'] and state['saved']:
            return _('Check the saved extra hours rules in Workforce setup first.')
        return False

    def _restorable(self, company):
        try:
            rows = json.loads(company.pb_wfs_extra_hours_saved or '[]')
        except ValueError:
            return False
        available = set(self.service(company)._extra_rulesets().ids)
        return (isinstance(rows, list) and bool(rows) and all(
            isinstance(row, dict) and type(row.get('ruleset_id')) is int
            and row['ruleset_id'] in available and isinstance(row.get('values'), dict) for row in rows))

    def hidden(self, company, payload):
        # A different set of rules can have the same on/off status.
        rulesets = self.service(company)._extra_rulesets()
        rules = rulesets.mapped('rule_ids')
        saved = company.pb_wfs_extra_hours_saved or ''
        return dict(saved=sha256(saved.encode()).hexdigest(), sets=sorted(rulesets.ids),
                    rules=[[r.id, str(r.write_date)] for r in rules.sorted('id')])

    def restore_snapshot(self, company, saved, records, snapshot):
        # Restored rules receive new ids. The owning service restores their values.
        self.apply(snapshot['value'], company)
        self.verify(company, snapshot['value'], saved)

    def confirmation(self, payload, company):
        if self._peer_companies(company):
            return [dict(code='shared', message=_('This changes extra hours for every company in this system.'))]
        return []

    def _write(self, service, payload):
        if payload['on']:
            expected = len(json.loads(service.env.company.pb_wfs_extra_hours_saved or '[]'))
            result = service.extra_hours_on()
            if not result.get('error') and result.get('restored') != expected:
                raise UserError(_('Some extra hours rules could not be put back. Nothing was changed.'))
            return result
        return service.extra_hours_off()

    def extra_lines(self, company, payload, snapshot=None):
        return [('', _('This changes the built-in count. Overtime for pay still follows your pay rules.'))]


class ClockHandling(CompanyValues):
    name = 'clock_handling'
    sensitivity = 'team'
    usual = 'current'
    model = 'pb.clock.lens'
    ref = 'pb_clock.action_pb_clock_lens'
    action = ref
    fields = ('max_span_h', 'double_tap_min', 'trust_direction', 'encrypted', 'alert_mail')

    @property
    def label(self):
        return _('Time clocks')

    def choices(self, company):
        from odoo.addons.pb_clock.models.clock_lens import SPAN_HOURS, DOUBLE_TAP_MINUTES
        return dict(max_span_h=_number(_('Longest working day in hours'), SPAN_HOURS),
                    double_tap_min=_number(_('Minutes to count two taps as one'), DOUBLE_TAP_MINUTES, True),
                    trust_direction=_switch(self.env, _('Use the clock’s in and out buttons?')),
                    encrypted=_switch(self.env, _('Must clocks use an encrypted connection?')),
                    alert_mail=_switch(self.env, _('Send email alerts about clock problems?')))

    def later(self, company):
        connected = 'pb.clock.connector' in self.env and self.env['pb.clock.connector'].sudo().search_count([
            ('company_id', '=', company.id), ('state', '=', 'connected')], limit=1)
        if not connected and 'pb.clock.device' in self.env:
            connected = self.env['pb.clock.device'].sudo().search_count([
                ('company_id', '=', company.id), ('kind', '=', 'terminal'), ('state', '=', 'allowed'),
                ('allowed_at', '!=', False)], limit=1)
        if not connected:
            return dict(client=_('We will ask this after a clock is connected.'),
                        admin=_('Not asked yet. Connect a clock first.'),
                        workbook=_('We left out clock settings because no clock is connected.'))
        return False

    def can_open(self, company, payload=None):
        return super().can_open(company) and self.service(company)._is_officer()

    def save_access(self, company, payload, undo=False):
        if not self.service(company)._is_manager():
            return _('Only attendance managers can change these settings.')
        return False

    def _read(self, service):
        service._require_officer()
        values = service._settings()
        values['encrypted'] = not values.pop('allow_plain')
        return values

    def _write(self, service, payload):
        values = dict(payload)
        values['allow_plain'] = not values.pop('encrypted')
        return service.save_settings(**values)

    def confirmation(self, payload, company):
        if not payload['encrypted']:
            return [dict(code='plain', message=_('Clock readings can be read by others on the network.'))]
        return []

    def extra_lines(self, company, payload, snapshot=None):
        return [('', _('Readings already paired stay the same until you pair them again.'))]


class SettingsSwitches(CompanyValues):
    model = 'res.config.settings'

    @property
    def fields(self):
        from odoo.addons.pb_settings.models.native_sections import SECTIONS
        return SECTIONS[self.ref]

    def can_open(self, company, payload=None):
        return self.env.user.has_group('base.group_system') and all(
            key in self.env[self.model]._fields for key in self.fields)

    def blocked(self, company, payload=None):
        if not self.can_open(company):
            return _('Ask your administrator to set up both choices in Settings first.')
        return False

    def _read(self, service):
        return service.pb_read_section(self.ref) if self.can_open(service.env.company) else None

    def _write(self, service, payload):
        return service.pb_save_section(self.ref, payload, in_place=True)


class SelfServiceTime(SettingsSwitches):
    name = 'self_service_time'
    sensitivity = 'access'
    ref = 'employee_self_service'

    def usual_values(self, company):
        return dict(pb_ess_portal_clock=True, pb_me_project_time_enabled=True)

    @property
    def label(self):
        return _('Settings › Self-service')

    def choices(self, company):
        return dict(pb_ess_portal_clock=_switch(self.env, _('Can staff clock in on their own page?')),
                    pb_me_project_time_enabled=_switch(self.env, _('Can staff record project time on their own page?')))

    def sheet_choice(self, key):
        if key not in ('clock', 'project', 'both', 'neither'):
            raise UserError(_('Choose which tasks staff can do on their own page.'))
        return dict(pb_ess_portal_clock=key in ('clock', 'both'),
                    pb_me_project_time_enabled=key in ('project', 'both'))

    def undo_confirmation(self, snapshot, company):
        return [dict(code='everyone', message=_('Undo restores the earlier self-service choices for everyone immediately.'))]

    def confirmation(self, payload, company):
        return [dict(code='everyone', message=_('This takes effect immediately for everyone in this company.'))]


class HoursForPay(ConditionalValues, SettingsSwitches):
    name = 'hours_for_pay'
    sensitivity = 'team'
    ref = 'attendance_approvals'

    def usual_values(self, company):
        return dict(pb_timesheet_payroll=True, pb_timesheet_block_run=False)

    @property
    def label(self):
        return _('Settings › Which hours does pay read?')

    def choices(self, company):
        return dict(pb_timesheet_payroll=_switch(self.env, _('Use only approved weeks for pay?')),
                    pb_timesheet_block_run=_switch(self.env, _('When using approved weeks, wait until every week is approved?')))

    def sheet_choice(self, key):
        if key == 'recorded':
            return dict(pb_timesheet_payroll=False)
        raise UserError(_('Choose whether pay must wait for every week to be approved.'))

    def confirmation(self, payload, company):
        if not payload['pb_timesheet_payroll']:
            message = _('Pay can use recorded hours without waiting for approval.')
        elif payload['pb_timesheet_block_run']:
            message = _('A pay run cannot start while a week is waiting.')
        else:
            message = _('Weeks that are not approved are left out of pay.')
        return [dict(code='pay', message=message)]
