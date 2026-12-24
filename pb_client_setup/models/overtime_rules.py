"""One client answer, one effective date and one publication through Work Rules."""
from copy import deepcopy
from datetime import date, timedelta
import re

from odoo import _, fields
from odoo.exceptions import UserError

from .packs import Pack, TimeChecks, _integer, _keys, _step, _text
from .time_packs import TimeAnswer, _cell, _display, _number, _time


class WorkRulesPack(TimeAnswer, TimeChecks, Pack):
    name = 'overtime_rules'
    model = 'pb.work.rules'
    ref = 'work_overtime/work_rules'
    fields = ('rules',)
    owned = ('groups', 'overtime_breaks', 'shift_choice', 'match_templates', 'match_minutes', 'tie_minutes',
             'absence', 'allowance_late', 'allowance_absence', 'allowance_days', 'holiday_base_when_worked')
    allowance = ('allowance_late', 'allowance_absence', 'allowance_days')

    @property
    def label(self):
        return _('Settings › Workforce › Overtime rules')

    def _service(self, company):
        return self.env[self.model].with_context(allowed_company_ids=company.ids)

    def can_open(self, company, payload=None):
        return self.model in self.env and (self.env.su or (
            (self.env.user.has_group('hr_attendance.group_hr_attendance_officer')
             or self.env.user.has_group('base.group_system'))
            and self._has_access(self._service(company), 'read')
            and self._has_access(self.env['pb.attendance.policy.shift'], 'read')))

    def save_access(self, company, payload, undo=False):
        if not self.can_open(company) or not self._has_access(self._service(company), 'create', 'write'):
            return _('You need Attendance manager access to save overtime rules.')
        return False

    def later(self, company):
        if 'hr.shift.template' not in self.env or not self.env['hr.shift.template'].sudo().search_count(
                [('company_id', '=', company.id), ('active', '=', True)], limit=1):
            return dict(client=_('We will ask about overtime after you add a shift.'),
                        admin=_('Add a shift for this company before setting overtime rules.'),
                        workbook=_('We left out overtime rules because this company has no shifts yet.'))
        return False

    def _has_allowance(self, company):
        if 'hr.formula.config' not in self.env or 'pb_clock_from' not in self.env['hr.formula.config']._fields:
            return False
        schemes = self.env['hr.formula.config'].sudo().search([
            ('company_id', '=', company.id), ('pb_clock_from', '!=', False)])
        return any(rule.pb_clock_key == 'clock.attendance_allowance_factor'
                   for scheme in schemes for rule in scheme._pb_clock_rules())

    def _today(self):
        return fields.Date.context_today(self.env['pb.cs.plan'])

    def _suggested(self):
        return str((self._today().replace(day=1) + timedelta(days=32)).replace(day=1))

    def _load(self, company):
        return self._checked(self._service(company).load_settings())

    def _scope(self, data):
        return dict(rules=dict({key: deepcopy(data['values'][key]) for key in self.owned},
                               date_from=data['date_from'] if data['id'] else False))

    def current(self, company, payload=None):
        if not self.can_open(company):
            return None
        return self._scope(self._load(company))

    def prefill(self, company):
        if not self.can_open(company):
            return {}
        data = self._load(company)
        value = self._scope(data)
        page = value['rules']
        page['date_from'] = max(page['date_from'] or '', self._suggested())
        return self._clock_rows(value, data['templates'])

    def read_answer(self, value):
        if not isinstance(value, dict) or set(value) != {'rules'}:
            return {}
        try:
            result = self.clean(value)
        except UserError:
            return value
        return self._clock_rows(result, self._load(self.env.company)['templates'])

    def _clock_rows(self, value, shifts):
        # Show the page in clock times. A shared finish range may mean
        # different times on different shifts. Keep long ranges intact.
        templates = {t['id']: t for t in shifts}
        for group in value['rules']['groups']:
            bands = []
            for band in group.get('bands', []):
                ids = band.get('templates') or group.get('band_templates') or list(templates)
                if (ids and set(ids) <= templates.keys() and
                        all(0 <= band[k] < 1440 and band[k] == int(band[k]) for k in ('from', 'to', 'count'))):
                    for ident in ids:
                        finish = templates[ident]['normal_end']
                        bands.append(dict(shift_id=ident, **{k: self._clock(finish + band[k])
                                                           for k in ('from', 'to', 'count')}))
                else:
                    bands.append(band)
            group['bands'] = bands
        return value

    def _options(self):
        allowance = dict(unchanged=_('Keep the allowance'), day=_('Lose one day'), month=_('Lose one month'))
        return dict(basis=dict(shift=_('After the shift'), daily=_('After daily hours'), weekly=_('After weekly hours')),
                    method=dict(exact=_('Count each minute'), blocks=_('Count full blocks'), bands=_('Use finishing times')),
                    minimum_mode=dict(all=_('Count all the time'), above=_('Only count time above the minimum')),
                    shift_choice=dict(roster=_('Use the rota'), auto=_('Use the closest shift')),
                    absence=dict(unpaid=_('Leave the day unpaid'), review=_('Wait for someone to check')),
                    allowance_late=allowance, allowance_absence=allowance)

    def choices(self, company):
        if not self.can_open(company):
            return {}
        data = self._load(company)
        templates = [dict(id=t['id'], name=t['name'], normal_end=t['normal_end'], has_rules=t['has_rules'])
                     for t in data['templates']]
        return dict(options=self._options(), shifts=templates, suggested_date=self._suggested(),
                    labels=dict(date_from=_('Start date for all groups'), name=_('Staff group'),
                                basis=_('When does overtime start?'), threshold=_('Normal hours'),
                                required_normal=_('Normal hours needed first'), allow_late=_('Can late arrivals earn overtime?'),
                                minimum=_('Minimum extra minutes'), minimum_mode=_('Which minutes count?'),
                                method=_('How should we count the time?'), block=_('Minutes per block'),
                                grace=_('Minutes someone may leave early'), shift_id=_('Shift'),
                                start=_('Break starts'), minutes=_('Unpaid minutes'),
                                shift_choice=_('Which shift should clock readings use?'),
                                match_templates=_('Shifts to match'), match_minutes=_('Match within this many minutes'),
                                tie_minutes=_('Check matches this many minutes apart'),
                                absence=_('What if nobody clocks in?'), allowance_late=_('Allowance for late arrivals'),
                                allowance_absence=_('Allowance for absences'), allowance_days=_('Allowance days per month'),
                                holiday_base_when_worked=_('Keep basic holiday pay when working?')),
                    times={'from': _('From'), 'to': _('Before'), 'count': _('Count up to')},
                    groups=[dict(key=g['key'], name=g['name']) for g in data['values']['groups']],
                    maximum_groups=30, maximum_breaks=8, sections=[
                        dict(key='groups', label=_('Staff groups'), control='table'),
                        dict(key='bands', label=_('Finishing times'), control='table', basis='shift', method='bands'),
                        dict(key='overtime_breaks', label=_('Unpaid breaks during overtime'), control='table'),
                        dict(key='other', label=_('Other choices'), expandable=True)],
                    limits=dict(threshold=[0, 168], required_normal=[0, 24], minimum=[0, 1440],
                                block=[1, 1440], grace=[0, 60], minutes=[1, 360], match_minutes=[1, 360],
                                tie_minutes=[1, 120], allowance_days=[1, 31]),
                    auto_later='' if any(t['has_rules'] for t in templates) else
                    _('Choose the closest shift after you confirm the shift rules.'),
                    allowance_later='' if self._has_allowance(company) else
                    _('We will ask about the attendance allowance when a pay scheme uses it.'))

    def steps(self, payload):
        return [_step('rules', self.question.name, 'overtime_rules', self.choices(self.env.company))]

    def supported(self, raw, quote):
        return False

    def _date(self, value):
        if isinstance(value, str) and re.fullmatch('[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
            try:
                return date.fromisoformat(value)
            except ValueError:
                pass
        raise UserError(_('Choose one start date for all overtime rules.'))

    def _whole(self, value, low, high):
        return _integer(value, _('Enter a whole number from %(low)s to %(high)s.', low=low, high=high), low, high)

    def _hours(self, value, high):
        return _cell(self.env, _number('', (0, high)), value)

    def _ids(self, values, shifts):
        message = _('Choose each shift once from this company’s active shifts.')
        if not isinstance(values, list):
            raise UserError(message)
        ids = [_integer(v, message) for v in values]
        if len(set(ids)) != len(ids) or not set(ids) <= shifts.keys():
            raise UserError(message)
        return sorted(ids)

    def _offset(self, value, finish):
        hour, minute = map(int, _time(self.env, value).split(':'))
        return (hour * 60 + minute - finish) % 1440

    def _band(self, row, shifts):
        # The page supplies times. Stored answers and settings use offsets.
        if isinstance(row, dict) and 'shift_id' in row:
            _keys(row, ('shift_id', 'from', 'to', 'count'))
            ids = self._ids([row['shift_id']], shifts)
            finish = shifts[ids[0]]['normal_end']
            values = {key: self._offset(row.get(key), finish) for key in ('from', 'to', 'count')}
            if values['to'] <= values['from']:
                raise UserError(_('Choose a later end for the finishing time range.'))
        else:
            _keys(row, ('templates', 'from', 'to', 'count'))
            ids = self._ids(row.get('templates'), shifts)
            if not ids:
                raise UserError(_('Choose a shift for each finishing time.'))
            values = {key: self._whole(row.get(key), 0, 2880) for key in ('from', 'to', 'count')}
        return dict(values, templates=ids)

    def _group(self, row, shifts, options):
        from odoo.addons.pb_attendance_policy.models.work_rules import defaults
        from odoo.addons.pb_attendance_policy.work_rules_engine import validate_group
        base = defaults()['groups'][0]
        _keys(row, (*base, 'band_templates'))
        group = dict(base, **row)
        name, key = row.get('name'), row.get('key')
        if not isinstance(name, str) or not name.strip() or len(name) > 150 or '\x00' in name:
            raise UserError(_('Give each staff group a name.'))
        if not isinstance(key, str) or not re.fullmatch('[a-z][a-z0-9_]{0,39}', key):
            raise UserError(_('Choose a staff group or add a new one.'))
        group['name'] = name.strip()
        for field in ('basis', 'method', 'minimum_mode'):
            if not isinstance(group[field], str) or group[field] not in options[field]:
                raise UserError(_('Choose when overtime starts and how to count it for each group.'))
        if type(group['allow_late']) is not bool:
            raise UserError(_('Choose whether people who arrive late can earn overtime.'))
        group['threshold'] = self._hours(group['threshold'], 168)
        group['required_normal'] = self._hours(group['required_normal'], 24)
        if group['basis'] == 'weekly' and not group['threshold']:
            raise UserError(_('Enter the normal weekly hours.'))
        group['minimum'] = self._whole(group['minimum'], 0, 1440)
        group['block'] = self._whole(group['block'], int(group['method'] == 'blocks'), 1440)
        group['grace'] = self._whole(group['grace'], 0, 60)
        if not isinstance(group['bands'], list):
            raise UserError(_('Check the finishing times.'))
        if group['method'] == 'bands':
            if group['basis'] != 'shift':
                raise UserError(_('Finishing times only work when overtime starts after a shift.'))
            if not group['bands']:
                raise UserError(_('Add a finishing time and choose its shift.'))
        elif group['bands'] or group.get('band_templates'):
            raise UserError(_('Use finishing times or remove the finishing time rows.'))
        group['bands'] = [self._band(b, shifts) for b in group['bands']]
        if 'band_templates' in group:
            group['band_templates'] = self._ids(group['band_templates'], shifts)
            if group['band_templates'] and any(not set(b['templates']) <= set(group['band_templates'])
                                               for b in group['bands']):
                raise UserError(_('Choose a shift that uses these finishing times.'))
        try:
            validate_group(group)
        except ValueError:
            raise UserError(_('Keep finishing time ranges separate. Only add minutes within the early leaving allowance.')) from None
        return group

    def clean(self, payload):
        _keys(payload, self.fields)
        page = payload.get('rules')
        _keys(page, (*self.owned, 'date_from'))
        self._date(page.get('date_from'))
        if not self.can_open(self.env.company):
            raise UserError(_('Ask an attendance manager to check the overtime rules.'))
        data = self._load(self.env.company)
        shifts = {t['id']: t for t in data['templates']}
        options = self._options()
        groups = page.get('groups')
        if not isinstance(groups, list) or not 1 <= len(groups) <= 30:
            raise UserError(_('Add between one and 30 staff groups.'))
        # Keep an existing group's identity on rename. A new row needs only a name.
        existing = {g['name'].strip().casefold(): g['key'] for g in data['values']['groups']}
        reserved = set(existing.values()) | {r['key'] for r in groups
                                            if isinstance(r, dict) and isinstance(r.get('key'), str)}
        rows = []
        serial = 1
        for row in groups:
            if isinstance(row, dict) and not row.get('key') and isinstance(row.get('name'), str):
                key = existing.get(row['name'].strip().casefold())
                if not key:
                    while 'group%s' % serial in reserved:
                        serial += 1
                    key = 'group%s' % serial
                    reserved.add(key)
                row = dict(row, key=key)
            rows.append(self._group(row, shifts, options))
        if len({g['key'] for g in rows}) != len(rows) or len({g['name'].casefold() for g in rows}) != len(rows):
            raise UserError(_('Use a different name and a separate row for each group.'))
        # Preserve choices that are not yet asked. Never take unowned keys from the client.
        values = dict(self._scope(data)['rules'], **page)
        values['groups'] = rows
        for field in ('shift_choice', 'absence', 'allowance_late', 'allowance_absence'):
            if not isinstance(values[field], str) or values[field] not in options[field]:
                raise UserError(_('Choose an option for each attendance rule.'))
        if type(values['holiday_base_when_worked']) is not bool:
            raise UserError(_('Choose whether to keep basic holiday pay when someone works.'))
        for key, high in [('match_minutes', 360), ('tie_minutes', 120), ('allowance_days', 31)]:
            values[key] = self._whole(values[key], 1, high)
        values['match_templates'] = self._ids(values['match_templates'], shifts)
        if values['shift_choice'] == 'auto' and not values['match_templates']:
            raise UserError(_('Choose at least one shift to match.'))
        breaks = values['overtime_breaks']
        if not isinstance(breaks, list) or len(breaks) > 8:
            raise UserError(_('Add up to eight unpaid breaks during overtime.'))
        cleaned = []
        for row in breaks:
            if not isinstance(row, dict) or set(row) != {'start', 'minutes'}:
                raise UserError(_('Use an unpaid break at a set time for everyone.'))
            cleaned.append(dict(start=_time(self.env, row['start']), minutes=self._whole(row['minutes'], 1, 360)))
        values['overtime_breaks'] = cleaned
        return dict(rules=values)

    def _arrangements(self, company, day):
        return self.env['pb.work.arrangement'].sudo().search([
            ('company_id', '=', company.id), ('kind', '=', 'group'),
            '|', ('date_to', '=', False), ('date_to', '>=', day)])

    def _issue(self, company, page, data):
        if data['id'] and data['state'] == 'draft':
            return _('Finish the current overtime draft first.')
        if data['id'] and data['date_from'] > page['date_from']:
            return _('Choose a start date on or after %s.', data['date_from'])
        shifts = {t['id'] for t in data['templates']}
        selected = set(page['match_templates'])
        for group in page['groups']:
            if group.get('method') == 'bands':
                selected.update(group.get('band_templates') or [])
                for band in group.get('bands', []):
                    selected.update(band.get('templates') or [])
        if not selected <= shifts:
            return _('A shift is no longer available. Check the shifts in overtime rules.')
        if page['shift_choice'] == 'auto':
            ready = {t['id'] for t in data['templates'] if t['has_rules']}
            if not page['match_templates'] or not set(page['match_templates']) <= ready:
                return _('Confirm the rules for every shift before matching clock times.')
        if (any(page[k] != data['values'][k] for k in self.allowance) and not self._has_allowance(company)):
            return _('Set up the attendance allowance in a pay scheme first.')
        keys = {g['key'] for g in page['groups']}
        if any(r.group_key not in keys for r in self._arrangements(company, page['date_from'])):
            return _('Move everyone out of a staff group before removing it.')
        return False

    def blocked(self, company, payload=None):
        reason = super().blocked(company, payload) or (self.later(company) or {}).get('admin')
        if reason or not payload:
            return reason or False
        return self._issue(company, payload['rules'], self._load(company))

    def confirmation(self, payload, company):
        page = payload['rules']
        day = self._date(page['date_from'])
        ticks = []
        if day < self._today():
            ticks.append(dict(code='past', message=_(
                'Hours already recorded from %s will be worked out again. Closed days and approved overtime stay as they are.',
                page['date_from'])))
        if len(page['groups']) > 1:
            assigned = self._arrangements(company, day).filtered(lambda r: r.date_from <= day).employee_id
            count = self.env['hr.employee'].sudo().search_count([
                ('company_id', '=', company.id), ('active', '=', True), ('id', 'not in', assigned.ids)])
            if count:
                message = (_('One person has no group. Their days cannot be calculated until they have a group.')
                           if count == 1 else
                           _('%s people have no group. Their days cannot be calculated until each one has a group.', count))
                ticks.append(dict(code='groups', message=message))
        if page['absence'] == 'review':
            ticks.append(dict(code='review', message=_('Pay will wait until each empty day is checked.')))
        return ticks

    def compare(self, company, payload):
        # Use one service revision for both columns, the warnings and the review token.
        data = self._load(company)
        before = self._scope(data)
        reason = (self.later(company) or {}).get('admin') or self._issue(company, payload['rules'], data)
        lines = self.lines(before, company, data) if data['id'] else [('', _('No overtime version has been saved yet.'))]
        return dict(before=before, before_lines=lines, revision_key=data['revision'],
                    after_lines=self.lines(payload, company, data) + self._undo_note(not data['id']),
                    blocked=reason, already=self.equal(before, payload))

    def hidden(self, company, payload):
        # A new version changing only unrelated choices may still be undone.
        # The date and all the owned values must match and the version must be active.
        data = self._load(company)
        return dict(state=data['state'] if data['id'] else False, date_from=data['date_from'] if data['id'] else False)

    def _save_reviewed(self, value, snapshot, *, replacing=None):
        company = self.env.company
        self._check_confirmations(value)
        page = value['rules']
        data = self._load(company)
        expected = snapshot['value'] if snapshot is not None else replacing
        if expected is not None and self._scope(data) != expected:
            raise UserError(_('The overtime rules changed. Open the review again.'))
        if snapshot is not None:
            snapshot['version'] = data['id']
        reason = self._issue(company, page, data)
        if reason:
            raise UserError(reason)
        values = dict(data['values'], **{key: page[key] for key in self.owned})
        result = self._checked(self._service(company).save_settings(
            company.id, data['revision'], dict(name=data['name'], date_from=page['date_from'], values=values),
            activate=True))
        if not result['id'] or result['state'] != 'active' or result['values'] != values:
            raise UserError(_('The overtime rules did not match. Nothing was saved.'))
        return [result['id']]

    def _restore_value(self, snapshot):
        # Recalculate from the date of this publication, never from the
        # earlier version's start date. A first publication restores defaults.
        return dict(rules=dict(snapshot['value']['rules'], date_from=snapshot['saved_hidden']['date_from']))

    def undo_issue(self, company, snapshot):
        if not snapshot.get('value') or not snapshot.get('saved_hidden'):
            return _('There is no earlier version to put back.')
        return self.blocked(company, self._restore_value(snapshot))

    def undo_confirmation(self, snapshot, company):
        return self.confirmation(self._restore_value(snapshot), company)

    def restore_snapshot(self, company, saved, records, snapshot):
        # Preserve the original service values, including older optional group
        # fields. Never take the version to restore from an RPC.
        value = self._restore_value(snapshot)
        self._save_reviewed(value, None, replacing=saved)
        self.verify(company, value, saved)

    def extra_lines(self, company, payload, snapshot=None):
        return self._undo_note(not snapshot.get('version') if snapshot else not self._load(company)['id'])

    def _undo_note(self, first):
        if first:
            return [('', _('Undo saves the default rules from the same date and works out the hours again.'))]
        return [('', _('Undo saves the earlier rules from the same date and works out the hours again.'))]

    def _clock(self, minutes):
        return '%02d:%02d' % divmod(round(minutes) % 1440, 60)

    def lines(self, payload, company, data=None):
        page = payload['rules']
        options = self._options()
        if data is None and self.can_open(company):
            data = self._load(company)
        shifts = {t['id']: t for t in data['templates']} if data else {}
        result = [(_('Start date'), page.get('date_from') or _('Default rules'))]
        for group in page['groups']:
            basis = group.get('basis', 'shift')
            method = group.get('method', 'exact')
            parts = [options['basis'][basis]]
            if basis != 'shift':
                parts.append(_('%s hours', _display(group.get('threshold', 8))))
            if group.get('required_normal'):
                parts.append(_('At least %s normal hours', _display(group['required_normal'])))
            if not group.get('allow_late', True):
                parts.append(_('No overtime for late arrivals'))
            if group.get('minimum'):
                parts.extend([_('Minimum of %s minutes', group['minimum']),
                              options['minimum_mode'][group.get('minimum_mode', 'all')]])
            parts.append(options['method'][method])
            if method == 'blocks':
                parts.append(_('%s minutes per block', group.get('block', 30)))
            if method != 'exact' and group.get('grace'):
                parts.append(_('Allow up to %s minutes early', group['grace']))
            result.append((group['name'], ' · '.join(parts)))
            if method == 'bands':
                for band in group.get('bands', []):
                    for ident in band.get('templates') or group.get('band_templates') or list(shifts):
                        shift = shifts.get(ident)
                        if not shift:
                            result.append((group['name'], _('Check the earlier shift in overtime rules.')))
                            continue
                        times = {key: self._clock(shift['normal_end'] + band[key]) for key in ('from', 'to', 'count')}
                        result.append((shift['name'], _('From %(from)s to before %(to)s, count up to %(count)s.', **times)))
        for row in page['overtime_breaks']:
            result.append((_('Unpaid break'), _('%(minutes)s minutes at %(start)s',
                                                    minutes=row['minutes'], start=row['start'])))
        if not page['overtime_breaks']:
            result.append((_('Unpaid breaks during overtime'), _('None')))
        result.append((_('Matching clock times'), options['shift_choice'][page['shift_choice']]))
        if page['shift_choice'] == 'auto':
            names = [shifts[i]['name'] for i in page['match_templates'] if i in shifts]
            result.append((', '.join(names), _('Match within %(match)s minutes. Check shifts within %(tie)s minutes of each other.',
                                            match=page['match_minutes'], tie=page['tie_minutes'])))
        result.append((_('No clock readings'), options['absence'][page['absence']]))
        if any(page[key] != 'unchanged' for key in self.allowance[:2]) or (shifts and self._has_allowance(company)):
            result.extend([(_('Allowance for late arrivals'), options['allowance_late'][page['allowance_late']]),
                           (_('Allowance for absences'), options['allowance_absence'][page['allowance_absence']]),
                           (_('Allowance days per month'), str(page['allowance_days']))])
        result.append((_('Keep basic holiday pay when working'), _('Yes') if page['holiday_base_when_worked'] else _('No')))
        return result

    def preview(self, payload):
        if isinstance(payload, dict) and 'rules' in payload and not self.can_open(self.env.company):
            # The analyst can read the submitted answer without opening Settings.
            try:
                return _text(self.lines(payload, self.env.company))
            except (KeyError, TypeError, ValueError, AttributeError):
                return self.previous_text(payload) or self.question.name
        return super().preview(payload)

    def example_fields(self, payload, company):
        shifts = self._load(company)['templates']
        return [dict(key='shift', type='choice', label=_('Which shift?'),
                     choices={str(t['id']): t['name'] for t in shifts}, default=str(shifts[0]['id']) if shifts else ''),
                dict(key='extra', type='number', label=_('Minutes after the normal finish'), default=45),
                dict(key='week', type='number', label=_('Hours earlier in the week'), default=0)]

    def example(self, payload, company, inputs):
        page = self.clean(payload)['rules']
        data = self._load(company)
        shifts = {t['id']: t for t in data['templates']}
        ident = _integer(inputs.get('shift', next(iter(shifts), None)), _('Choose a shift for this example.'))
        if ident not in shifts:
            raise UserError(_('Choose a shift for this example.'))
        shift = shifts[ident]
        extra = self._whole(inputs.get('extra', 45), 0, 2880 - shift['normal_end'])
        sample = dict(template_id=ident, start=shift['start'], end=shift['end'], normal_end=shift['normal_end'],
                      first=shift['start'], last=shift['normal_end'] + extra, breaks=shift['breaks'],
                      week_used=self._hours(inputs.get('week', 0), 168))
        values = dict(data['values'], **{k: page[k] for k in self.owned})
        results = self._checked(self._service(company).preview(values, sample))
        lines = []
        for group, row in zip(page['groups'], results):
            if row.get('error') or row.get('overtime_review'):
                text = _('Check the finishing times for this shift.')
            else:
                text = _('%s minutes of overtime', _display(round(row['overtime_hours'] * 60, 4)))
            lines.append((group['name'], text))
        return _text(lines)

    def client_example(self, payload, company):
        return self.example(payload, company, {})
