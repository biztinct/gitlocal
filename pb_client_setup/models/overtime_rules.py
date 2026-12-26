"""One client answer, one effective date and one publication through Work Rules."""
from collections import defaultdict
from copy import deepcopy
from datetime import date, timedelta
import re

from dateutil.relativedelta import relativedelta

from odoo import _, fields
from odoo.exceptions import UserError, ValidationError

from .packs import Pack, TimeChecks, _integer, _keys, _step, _text
from .time_packs import TimeAnswer, _box_error, _cell, _date_text, _display, _number, _time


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

    def review_access(self, company):
        if self.model not in self.env:
            return self.later(company)['admin']
        return super().review_access(company)

    def save_access(self, company, payload, undo=False):
        if not self.can_open(company) or not self._has_access(self._service(company), 'create', 'write'):
            return _('You need Attendance manager access to save overtime rules.')
        return False

    def later(self, company):
        if self.model not in self.env:
            message = _('Overtime rules are unavailable. Ask your administrator to set them up.')
            return dict(client=message, admin=message, workbook=message)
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

    def _bounds(self):
        today = self._today()
        return today - relativedelta(months=12), today + relativedelta(months=12)

    def _load(self, company, through=None):
        service = self._service(company)
        data = self._checked(service.load_settings())
        last = str(self._bounds()[1])
        domain = [('company_id', '=', company.id)]
        if not data['id'] or data['state'] == 'draft':
            return data
        if data['date_from'] > last:
            draft = service.search(domain + [('state', '=', 'draft'), ('date_from', '>', last)], limit=1)
            if draft:
                return self._checked(service.load_settings(draft.id))
        # A restoration must still take effect on its original date. Earlier
        # edits use the preceding effective version, skipping the entire
        # superseded date. A later independent publication still blocks them.
        horizon = max(through or '', str(self._today()))
        future = False
        while data['id'] and data['state'] == 'active':
            day = data['date_from']
            if day <= last:
                if day <= horizon or not self.env['pb.settings.source'].sudo().search_count([
                        ('company_id', '=', company.id), ('step_ref', '=', self.ref),
                        ('restored_overtime_id', '=', data['id'])], limit=1):
                    break
                cutoff = str(self._date(day) - timedelta(days=1))
                future = day
            else:
                cutoff = last
                future = str(service.search(domain + [('date_from', '>', last)], order='date_from, id', limit=1).date_from)
            earlier = service.search(domain + [('date_from', '<=', cutoff)], limit=1)
            if earlier:
                data = self._checked(service.load_settings(earlier.id))
            else:
                from odoo.addons.pb_attendance_policy.models.work_rules import defaults
                data = dict(data, id=False, date_from=False, state=False, values=defaults(), name=_('Overtime rules'))
        if future:
            data['future'] = future
        return data

    def _scope(self, data):
        page = {key: deepcopy(data['values'][key]) for key in self.owned}
        page['date_from'] = data['date_from'] if data['id'] else False
        return self._clock_rows(dict(rules=page), data['templates'])

    def current(self, company, payload=None):
        if not self.can_open(company):
            return None
        return self._scope(self._load(company, payload['rules']['date_from'] if payload else None))

    def prefill(self, company):
        if not self.can_open(company):
            return {}
        data = self._load(company, self._suggested())
        value = self._scope(data)
        page = value['rules']
        page['date_from'] = max(page['date_from'] or '', self._suggested())
        return value

    def _old_offsets(self, value):
        page = value.get('rules') if isinstance(value, dict) else None
        return isinstance(page, dict) and isinstance(page.get('groups'), list) and any(
            isinstance(b, dict) and ('templates' in b or isinstance(b.get('from'), (int, float)))
            for g in page['groups'] if isinstance(g, dict)
            and isinstance(g.get('bands'), list) for b in g['bands'])

    def previous_text(self, value):
        if self._old_offsets(value):
            return _('These earlier times were saved as minutes after normal work. Check the shift and enter the clock times again.')
        return super().previous_text(value)

    def read_answer(self, value):
        return value if isinstance(value, dict) and set(value) == {'rules'} and not self._old_offsets(value) else {}

    def _clock_rows(self, value, shifts):
        templates = {t['id']: t for t in shifts}
        for group in value['rules']['groups']:
            bands = []
            for band in group.get('bands', []):
                for ident in band.get('templates') or group.get('band_templates') or list(templates):
                    shift = templates.get(ident)
                    if not shift:
                        bands.append(dict(shift_id=ident))
                        continue
                    row = dict(shift_id=ident)
                    for key in ('from', 'to', 'count'):
                        minutes = shift['normal_end'] + band[key]
                        row[key] = self._clock(minutes)
                        if minutes >= 1440:
                            row[key + '_day'] = int(minutes // 1440)
                    bands.append(row)
            group['bands'] = bands
        return value

    def _group_name(self, group):
        return _('Standard') if group.get('key') == 'standard' and group['name'] == 'Standard' else group['name']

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
        templates = [dict(id=t['id'], name=t['name'], normal_end=t['normal_end'], has_rules=t['has_rules'],
                          time=self._clock(t['start']) + '–' + self._clock(t['end']))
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
                                tie_minutes=_('Ask someone to check when two shifts are this close'),
                                absence=_('What if nobody clocks in?'), allowance_late=_('Allowance for late arrivals'),
                                allowance_absence=_('Allowance for absences'), allowance_days=_('Allowance days per month'),
                                holiday_base_when_worked=_('Keep basic holiday pay when working?')),
                    times={'from': _('From'), 'to': _('Earlier than'), 'count': _('Count up to')},
                    standard_label=_('Standard'), groups=[dict(key=g['key'], name=self._group_name(g)) for g in data['values']['groups']],
                    next_day=_('Next day'), date_limits=[str(d) for d in self._bounds()],
                    maximum_groups=30, maximum_breaks=8, sections=[
                        dict(key='groups', label=_('Staff groups'), control='table'),
                        dict(key='bands', label=_('Finishing times'), control='table', basis='shift', method='bands'),
                        dict(key='overtime_breaks', label=_('Unpaid breaks during overtime'), control='table'),
                        dict(key='other', label=_('Other choices'), expandable=True)],
                    limits=dict(threshold=[0, 168], required_normal=[0, 24], minimum=[0, 1440],
                                block=[1, 1440], grace=[0, 60], minutes=[1, 360], match_minutes=[1, 360],
                                tie_minutes=[1, 120], allowance_days=[1, 31]),
                    bands_later=_('Finishing times only work when overtime starts after a shift.'),
                    auto_later='' if any(t['has_rules'] for t in templates) else
                    _('Choose the closest shift after you confirm the shift rules.'),
                    allowance_later='' if self._has_allowance(company) else
                    _('We will ask about the attendance allowance when a pay scheme uses it.'))

    def steps(self, payload):
        return [_step('rules', self.question.name, 'overtime_rules', self.choices(self.env.company))]

    def supported(self, raw, quote):
        return False

    @staticmethod
    def _checked_box(field, check, *args, **location):
        try:
            return check(*args)
        except UserError as exc:
            raise _box_error(field, exc, **location) from None

    def _date(self, value):
        if isinstance(value, str) and re.fullmatch('[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
            try:
                return date.fromisoformat(value)
            except ValueError:
                pass
        raise UserError(_('Choose one start date for all overtime rules.'))

    def _whole(self, value, low, high, box):
        return _integer(value, _('%(box)s — enter a whole number from %(low)s to %(high)s.',
                                 box=box, low=low, high=high), low, high)

    def _hours(self, value, high, box):
        try:
            return _cell(self.env, _number('', (0, high)), value)
        except UserError as exc:
            raise UserError(_('%(box)s — %(reason)s', box=box, reason=str(exc)[:1].lower() + str(exc)[1:])) from None

    def _ids(self, values, shifts):
        message = _('Choose each shift once from this company’s active shifts.')
        if not isinstance(values, list):
            raise UserError(message)
        ids = [_integer(v, message) for v in values]
        if len(set(ids)) != len(ids) or not set(ids) <= shifts.keys():
            raise UserError(message)
        return sorted(ids)

    def _when(self, minutes):
        hour, minute = divmod(round(minutes) % 1440, 60)
        clock = _('%(hour)s:%(minute)02d am', hour=hour or 12, minute=minute) if hour < 12 else _(
            '%(hour)s:%(minute)02d pm', hour=hour % 12 or 12, minute=minute)
        days = int(minutes // 1440)
        if days == 1:
            return _('%s next day', clock)
        if days:
            return _('%(time)s, %(days)s days later', time=clock, days=days)
        return clock

    def _band(self, row, shifts):
        boxes = {'from': _('From'), 'to': _('Earlier than'), 'count': _('Count up to')}
        _keys(row, ('shift_id', *boxes, 'from_day', 'to_day', 'count_day', 'next_day'))
        ident = self._ids([row.get('shift_id')], shifts)[0]
        shift = shifts[ident]
        finish = shift['normal_end']
        if type(row.get('next_day', False)) is not bool:
            raise UserError(_('Choose whether the finishing time is on the next day.'))
        values, clocks = {}, dict(shift_id=ident)
        for key, box in boxes.items():
            try:
                clock = _time(self.env, row.get(key))
            except UserError:
                raise _box_error(key, _('%s — enter a time like 16:30.', box)) from None
            h, m = map(int, clock.split(':'))
            minute = h * 60 + m
            default_day = int(row.get('next_day', False) or (shift['end'] >= 1440 and minute < shift['start']))
            day = self._checked_box(key + '_day', self._whole, row.get(key + '_day', default_day), 0, 3, box)
            absolute = day * 1440 + minute
            if absolute < finish:
                message = _('%(box)s — %(time)s is before normal time ends at %(finish)s.',
                            box=box, time=self._when(absolute), finish=self._when(finish))
                if h < 12 and absolute + 720 >= finish:
                    message = _('%(message)s Did you mean %(time)s?', message=message, time=self._when(absolute + 720))
                elif day == 0 and h < 12:
                    message = _('%s If the time is after midnight, choose “Next day”.', message)
                raise _box_error(key, message)
            if absolute - finish > 2880:
                raise _box_error(key, _('%s — choose a time within two days of the normal finish.', box))
            values[key] = absolute - finish
            clocks[key] = clock
            if day:
                clocks[key + '_day'] = day
        if values['to'] <= values['from']:
            raise _box_error('to', _('Earlier than — choose a later time than the start of the range.'))
        return clocks, dict(values, templates=[ident])

    def _service_values(self, page, data):
        values = dict(data['values'], **{k: deepcopy(page[k]) for k in self.owned})
        shifts = {t['id']: t for t in data['templates']}
        for group in values['groups']:
            group['bands'] = [self._band(b, shifts)[1] for b in group.get('bands', [])]
        return values

    def _group(self, row, shifts, options, existing):
        from odoo.addons.pb_attendance_policy.models.work_rules import defaults
        from odoo.addons.pb_attendance_policy.work_rules_engine import validate_group
        base = defaults()['groups'][0]
        _keys(row, (*base, 'band_templates'))
        prior = next((g for g in existing if g['key'] == row.get('key')), {})
        group = {**base, **prior, **row}
        name, key = row.get('name'), row.get('key')
        if not isinstance(name, str) or not name.strip() or len(name) > 150 or '\x00' in name:
            raise UserError(_('Give each staff group a name.'))
        if not isinstance(key, str) or not re.fullmatch('[a-z][a-z0-9_]{0,39}', key):
            raise UserError(_('Choose a staff group or add a new one.'))
        group['name'] = name.strip()
        for field in ('basis', 'method', 'minimum_mode'):
            if not isinstance(group[field], str) or group[field] not in options[field]:
                raise _box_error(field, _('Choose when overtime starts and how to count it for each group.'))
        if type(group['allow_late']) is not bool:
            raise _box_error('allow_late', _('Choose whether people who arrive late can earn overtime.'))
        group['threshold'] = self._checked_box(
            'threshold', self._hours, group['threshold'], 168, _('%s · Normal hours', name))
        group['required_normal'] = self._checked_box(
            'required_normal', self._hours, group['required_normal'], 24, _('%s · Normal hours needed first', name))
        if group['basis'] == 'weekly' and not group['threshold']:
            raise _box_error('threshold', _('Enter the normal weekly hours.'))
        group['minimum'] = self._checked_box(
            'minimum', self._whole, group['minimum'], 0, 1440, _('%s · Minimum extra minutes', name))
        group['block'] = self._checked_box(
            'block', self._whole, group['block'], int(group['method'] == 'blocks'), 1440, _('%s · Minutes per block', name))
        group['grace'] = self._checked_box(
            'grace', self._whole, group['grace'], 0, 60, _('%s · Minutes someone may leave early', name))
        if not isinstance(group['bands'], list):
            raise UserError(_('Check the finishing times.'))
        if group['method'] == 'bands':
            if group['basis'] != 'shift':
                raise _box_error('basis', _('Finishing times only work when overtime starts after a shift.'))
            if not group['bands']:
                raise _box_error('method', _('Add a finishing time and choose its shift.'))
        elif group['bands'] or group.get('band_templates'):
            raise _box_error('method', _('Use finishing times or remove the finishing time rows.'))
        pairs = []
        for index, band in enumerate(group['bands']):
            try:
                pairs.append(self._band(band, shifts))
            except UserError as exc:
                ident = band.get('shift_id') if isinstance(band, dict) else None
                message = str(exc)
                if type(ident) is int and ident in shifts:
                    message = _('%(name)s — %(reason)s', name=shifts[ident]['name'], reason=message)
                field = getattr(exc, 'time_box', {}).get('field', 'shift_id')
                raise _box_error(field, message, band=index) from None
        group['bands'] = [clock for clock, offset in pairs]
        if 'band_templates' in group:
            group['band_templates'] = self._checked_box('band_templates', self._ids, group['band_templates'], shifts)
            if group['band_templates'] and any(b['shift_id'] not in group['band_templates']
                                               for b in group['bands']):
                raise _box_error('band_templates', _('Choose a shift that uses these finishing times.'))
        try:
            validate_group(dict(group, bands=[offset for clock, offset in pairs]))
        except ValueError:
            # Only locate the bad range after the engine has refused the group.
            reason = _('Keep the ranges separate. Do not count more extra minutes than you allow for leaving early.')
            finishes = {}
            for index, (clock, offset) in sorted(enumerate(pairs), key=lambda item: item[1][1]['from']):
                if offset['from'] < finishes.get(clock['shift_id'], 0):
                    raise _box_error('from', reason, band=index) from None
                if offset['count'] > offset['from'] + group['grace']:
                    raise _box_error('count', reason, band=index) from None
                finishes[clock['shift_id']] = offset['to']
            raise _box_error('method', reason) from None
        return group

    def clean(self, payload):
        _keys(payload, self.fields)
        page = payload.get('rules')
        _keys(page, (*self.owned, 'date_from'))
        day = self._checked_box('date_from', self._date, page.get('date_from'))
        first, last = self._bounds()
        if not first <= day <= last:
            raise _box_error('date_from', _('Start date — choose a date from %(first)s to %(last)s. For older dates, open Overtime rules.',
                              first=_date_text(self.env, first), last=_date_text(self.env, last)))
        if not self.can_open(self.env.company):
            raise UserError(_('Ask an attendance manager to check the overtime rules.'))
        data = self._load(self.env.company, str(day))
        shifts = {t['id']: t for t in data['templates']}
        options = self._options()
        groups = page.get('groups')
        if not isinstance(groups, list) or not 1 <= len(groups) <= 30:
            raise UserError(_('Add between one and 30 staff groups.'))
        # Keep an existing group's identity on rename. A new row needs only a name.
        previous = self._scope(data)['rules']
        existing = {g['name'].strip().casefold(): g['key'] for g in data['values']['groups']}
        reserved = set(existing.values()) | {r['key'] for r in groups
                                            if isinstance(r, dict) and isinstance(r.get('key'), str)}
        rows = []
        serial = 1
        for index, row in enumerate(groups):
            if isinstance(row, dict) and not row.get('key') and isinstance(row.get('name'), str):
                key = existing.get(row['name'].strip().casefold())
                if not key:
                    while 'group%s' % serial in reserved:
                        serial += 1
                    key = 'group%s' % serial
                    reserved.add(key)
                row = dict(row, key=key)
            try:
                group = self._group(row, shifts, options, previous['groups'])
                if any(g['key'] == group['key'] or g['name'].casefold() == group['name'].casefold() for g in rows):
                    raise UserError(_('Use a different name and a separate row for each group.'))
            except UserError as exc:
                name = row.get('name') if isinstance(row, dict) else None
                if isinstance(name, str) and name.strip() and len(name) <= 150 and '\x00' not in name and not str(exc).startswith(name + ' ·'):
                    reason = _('%(name)s — %(reason)s', name=name, reason=str(exc))
                else:
                    reason = str(exc)
                box = getattr(exc, 'time_box', {})
                message = _('Staff group %(number)s. %(reason)s', number=index + 1, reason=reason)
                raise _box_error(box.get('field', 'name'), message, group=index, band=box.get('band')) from None
            rows.append(group)
        # Preserve choices that are not yet asked. Never take unowned keys from the client.
        values = dict(previous, **page)
        values['groups'] = rows
        for field in ('shift_choice', 'absence', 'allowance_late', 'allowance_absence'):
            if not isinstance(values[field], str) or values[field] not in options[field]:
                raise _box_error(field, _('Choose an option for each attendance rule.'))
        if type(values['holiday_base_when_worked']) is not bool:
            raise _box_error('holiday_base_when_worked', _('Choose whether to keep basic holiday pay when someone works.'))
        for key, high, box in [('match_minutes', 360, _('Minutes to match a shift')),
                               ('tie_minutes', 120, _('Minutes between close matches')),
                               ('allowance_days', 31, _('Allowance days per month'))]:
            values[key] = self._checked_box(key, self._whole, values[key], 1, high, box)
        values['match_templates'] = self._checked_box('match_templates', self._ids, values['match_templates'], shifts)
        if values['shift_choice'] == 'auto' and not values['match_templates']:
            raise _box_error('match_templates', _('Choose at least one shift to match.'))
        breaks = values['overtime_breaks']
        if not isinstance(breaks, list) or len(breaks) > 8:
            raise UserError(_('Add up to eight unpaid breaks during overtime.'))
        cleaned = []
        for index, row in enumerate(breaks, 1):
            if not isinstance(row, dict) or set(row) - {'start', 'minutes'}:
                raise UserError(_('Use an unpaid break at a set time for everyone.'))
            try:
                start = _time(self.env, row.get('start'))
            except UserError:
                raise _box_error('start', _('Unpaid break %s — enter a start time like 18:00.', index), pause=index - 1) from None
            minutes = self._checked_box('minutes', self._whole, row.get('minutes'), 1, 360,
                                        _('Unpaid break %s — minutes', index), pause=index - 1)
            cleaned.append(dict(start=start, minutes=minutes))
        values['overtime_breaks'] = cleaned
        return dict(rules=values)

    def _arrangements(self, company, day):
        return self.env['pb.work.arrangement'].sudo().search([
            ('company_id', '=', company.id), ('kind', '=', 'group'),
            '|', ('date_to', '=', False), ('date_to', '>=', day)])

    def _issue(self, company, page, data):
        first, last = self._bounds()
        if not first <= self._date(page['date_from']) <= last:
            return _('Start date — choose a date from %(first)s to %(last)s. For older dates, open Overtime rules.',
                     first=_date_text(self.env, first), last=_date_text(self.env, last))
        if data['id'] and data['state'] == 'draft':
            return _('Finish the current overtime draft first.')
        if data['id'] and data['date_from'] > page['date_from']:
            return _('Choose a start date on or after %s.', _date_text(self.env, data['date_from']))
        shifts = {t['id'] for t in data['templates']}
        selected = set(page['match_templates'])
        for group in page['groups']:
            if group.get('method') == 'bands':
                selected.update(group.get('band_templates') or [])
                for band in group.get('bands', []):
                    selected.add(band['shift_id'])
        if not selected <= shifts:
            message = _('A shift is no longer available. Check the shifts in overtime rules.')
            affected = [g['name'] for g in page['groups'] if g.get('method') == 'bands' and (
                set(g.get('band_templates') or []) | {b['shift_id'] for b in g.get('bands', [])}) - shifts]
            return _('%(name)s — %(reason)s', name=', '.join(affected), reason=message) if affected else message
        if page['shift_choice'] == 'auto':
            ready = {t['id'] for t in data['templates'] if t['has_rules']}
            if not page['match_templates'] or not set(page['match_templates']) <= ready:
                return _('Confirm the rules for every shift before matching clock times.')
        if (any(page[k] != data['values'][k] for k in self.allowance) and not self._has_allowance(company)):
            return _('Set up the attendance allowance in a pay scheme first.')
        affected = {b['shift_id'] for g in page['groups'] for b in g.get('bands', [])}
        if affected and self._pending_finish(company, affected, data):
            names = ', '.join(g['name'] for g in page['groups'] if g.get('bands'))
            shifts = ', '.join(t['name'] for t in data['templates'] if t['id'] in affected)
            return _('%s — confirm the normal finishing times for these shifts first.', ' · '.join([names, shifts]))
        keys = {g['key'] for g in page['groups']}
        for assignment in self._arrangements(company, page['date_from']):
            if assignment.group_key not in keys:
                name = next((g['name'] for g in data['values']['groups'] if g['key'] == assignment.group_key), _('Earlier group'))
                return _('%s — move everyone out of this staff group before removing it.', name)
        conflict = self._short_day_conflict(company, page)
        if conflict:
            return _('%s — someone has a shorter paid day. Keep overtime after the shift or change their arrangement first.', conflict)
        return False

    def _pending_finish(self, company, affected, data):
        answers = self.env['pb.cs.answer'].sudo().search([
            ('plan_id.company_id', '=', company.id), ('question_id.bank_key', '=', 'WF-06'), ('state', '=', 'answered')])
        ends = {t['id']: self._clock(t['normal_end']) for t in data['templates']}
        for answer in answers:
            decided = self.env['pb.cs.requirement'].sudo().search_count([
                ('answer_id', '=', answer.id), ('revision', '=', answer.revision),
                ('decision', 'in', ['updated', 'rejected', 'pending'])], limit=1)
            if not decided and any(r.get('shift_id') in affected and r.get('overtime_from') != ends.get(r['shift_id'])
                                   for r in (answer.value or {}).get('rows', []) if isinstance(r, dict)):
                return True
        return False

    def _short_day_conflict(self, company, page):
        incompatible = {g['key'] for g in page['groups'] if g.get('basis', 'shift') != 'shift'}
        if not incompatible:
            return False
        day = self._date(page['date_from'])
        short = self.env['pb.work.arrangement'].sudo().search([
            ('company_id', '=', company.id), ('kind', '=', 'short_day'),
            '|', ('date_to', '=', False), ('date_to', '>=', day)])
        if len(page['groups']) == 1:
            return page['groups'][0]['name'] if short else False
        groups = self._arrangements(company, day)
        conflicts = {g.group_key for r in short for g in groups
                     if g.group_key in incompatible and g.employee_id == r.employee_id
                     and max(g.date_from, r.date_from) <= min(g.date_to or date.max, r.date_to or date.max)}
        return ', '.join(g['name'] for g in page['groups'] if g['key'] in conflicts)

    def blocked(self, company, payload=None):
        reason = super().blocked(company, payload) or (self.later(company) or {}).get('admin')
        if reason or not payload:
            return reason or False
        return self._issue(company, payload['rules'], self._load(company, payload['rules']['date_from']))

    def _missing_groups(self, company, day):
        # An active person needs continuous coverage, including future dates.
        # For former staff only count uncovered shifts actually being revisited.
        by_person = defaultdict(list)
        for row in self._arrangements(company, day):
            by_person[row.employee_id.id].append((row.date_from, row.date_to or date.max))
        active = self.env['hr.employee'].sudo().search([('company_id', '=', company.id), ('active', '=', True)])
        missing = set()
        for person in active:
            cursor = day
            for start, end in sorted(by_person[person.id]):
                if start > cursor:
                    break
                if end == date.max:
                    cursor = None  # Covered continuously, with no end date.
                    break
                cursor = max(cursor, end + timedelta(days=1))
            if cursor is not None:
                missing.add(person.id)
        archived = self.env['hr.shift.planning'].sudo().with_context(active_test=False).search([
            ('company_id', '=', company.id), ('date', '>=', day), ('state', '!=', 'cancelled'),
            ('employee_id.active', '=', False)])
        for row in archived:
            if not any(a <= row.date <= b for a, b in by_person[row.employee_id.id]):
                missing.add(row.employee_id.id)
        return len(missing)

    def confirmation(self, payload, company):
        page = payload['rules']
        day = self._date(page['date_from'])
        ticks = []
        future = self._load(company, str(day)).get('future')
        if day > self._today() + relativedelta(months=2):
            ticks.append(dict(code='scheduled', message=_('These rules will only start on %s. Check the date before saving.', _date_text(self.env, day))))
        if future:
            ticks.append(dict(code='future', message=_('The later rules starting on %s will still take effect on that date.', _date_text(self.env, future))))
        count = self.env['hr.shift.planning'].sudo().search_count([
            ('company_id', '=', company.id), ('date', '>=', day), ('state', '!=', 'cancelled'),
            ('end_datetime', '<', fields.Datetime.now())])
        if day < self._today() or count:
            ticks.append(dict(code='past', message=_(
                'Finished shifts to check again from %(day)s — %(count)s. Closed days and submitted or approved overtime stay as they are.',
                day=_date_text(self.env, day), count=count)))
        if len(page['groups']) > 1:
            count = self._missing_groups(company, day)
            if count:
                message = (_('One person has days without a group. To calculate those days, '
                             'assign a group under Employee groups and dated arrangements in Overtime rules.') if count == 1 else
                           _('%s people have days without a group. To calculate those days, '
                             'assign a group under Employee groups and dated arrangements in Overtime rules.', count))
                ticks.append(dict(code='groups', message=message))
        if page['absence'] == 'review':
            ticks.append(dict(code='review', message=_('Pay will wait until each empty day is checked.')))
        return ticks

    def invalid_review(self, company, value):
        if self._old_offsets(value):
            return dict(reason=self.previous_text(value), link=self.link())
        if 'rules' in value:
            try:
                self.clean(value)
            except UserError as exc:
                return dict(reason=str(exc), link=self.link())
        return False

    def saved_payload(self, company, value, reviewed):
        page = reviewed or value
        if self._old_offsets(page) or 'rules' not in page:
            raise UserError(_('Check the earlier shift in overtime rules.'))
        return page

    def compare(self, company, payload):
        # Use one service revision for both columns, the warnings and the review token.
        data = self._load(company, payload['rules']['date_from'])
        before = self._scope(data)
        reason = (self.later(company) or {}).get('admin') or self._issue(company, payload['rules'], data)
        lines = self.lines(before, company, data)
        finishes = [(t['id'], t['normal_end']) for t in data['templates']]
        return dict(before=before, before_lines=lines, revision_key=[data['revision'], finishes],
                    after_lines=self.lines(payload, company, data) + self._undo_note(not data['id']),
                    blocked=reason, already=self.equal(before, payload))

    def hidden(self, company, payload):
        # A new version changing only unrelated choices may still be undone.
        # The date and all the owned values must match and the version must be active.
        data = self._load(company, payload['rules']['date_from'])
        ids = {b['shift_id'] for g in payload['rules']['groups'] for b in g.get('bands', [])}
        return dict(state=data['state'] if data['id'] else False, date_from=data['date_from'] if data['id'] else False,
                    finishes={str(t['id']): t['normal_end'] for t in data['templates'] if t['id'] in ids},
                    future=data.get('future', False))

    def _save_reviewed(self, value, snapshot, *, replacing=None, original=None):
        company = self.env.company
        self._check_confirmations(value)
        page = value['rules']
        data = self._load(company, page['date_from'])
        expected = snapshot['value'] if snapshot is not None else replacing
        if expected is not None and self._scope(data) != expected:
            raise UserError(_('The overtime rules changed. Open the review again.'))
        if snapshot is not None:
            snapshot['version'] = data['id']
            snapshot['original_groups'] = data['values']['groups']
        reason = self._issue(company, page, data)
        if reason:
            raise UserError(reason)
        values = self._service_values(page, data)
        if original is not None:
            values['groups'] = original
        try:
            result = self._service(company).save_settings(company.id, data['revision'],
                dict(name=data['name'], date_from=page['date_from'], values=values), activate=True)
        except (ValidationError, ValueError, KeyError, TypeError):
            raise UserError(_('Check the overtime groups, times and dates before saving.')) from None
        self._checked(result)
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
        restored = self._save_reviewed(value, None, replacing=saved, original=snapshot.get('original_groups'))
        self.verify(company, value, saved)
        return restored[0]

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
        result = [(_('Start date'), _date_text(self.env, page['date_from']) if page.get('date_from') else _('Default rules'))]
        for group in page['groups']:
            basis = group.get('basis', 'shift')
            method = group.get('method', 'exact')
            parts = [options['basis'][basis]]
            if basis != 'shift':
                parts.append(_('%s hours', _display(group.get('threshold', 8), self.env.lang)))
            if group.get('required_normal'):
                parts.append(_('At least %s normal hours', _display(group['required_normal'], self.env.lang)))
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
            result.append((self._group_name(group), ' · '.join(parts)))
            if method == 'bands':
                for band in group.get('bands', []):
                    shift = shifts.get(band.get('shift_id'))
                    if not data and isinstance(band.get('from'), str):
                        result.append((self._group_name(group), ' · '.join(self._when(
                            int(band[k][:2]) * 60 + int(band[k][3:]) + band.get(k + '_day', 0) * 1440)
                            for k in ('from', 'to', 'count'))))
                        continue
                    if not shift or 'from' not in band:
                        result.append((self._group_name(group), _('Check the earlier shift in overtime rules.')))
                        continue
                    finish = shift['normal_end']
                    try:
                        clocks, offset = self._band(band, shifts)
                    except UserError as exc:
                        result.append((shift['name'], str(exc)))
                        continue
                    result.append((shift['name'], _(
                        'Normal time ends at %(finish)s. If work ends at or after %(start)s but before %(end)s, count overtime up to %(count)s. This covers finishes %(low)s to %(high)s minutes after normal time.',
                        finish=self._when(finish), start=self._when(finish + offset['from']),
                        end=self._when(finish + offset['to']),
                        count=self._when(finish + offset['count']), low=offset['from'], high=offset['to'])))
        for row in page['overtime_breaks']:
            result.append((_('Unpaid breaks during overtime'), _('%(minutes)s minutes at %(start)s',
                                                    minutes=row['minutes'], start=self._when(int(row['start'][:2]) * 60 + int(row['start'][3:])))))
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
        if self._old_offsets(payload):
            return self.previous_text(payload)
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
                     choices={str(t['id']): t['name'] + ' · ' + self._clock(t['start']) + '–' + self._clock(t['end'])
                              for t in shifts}, default=str(shifts[0]['id']) if shifts else ''),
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
        extra = self._whole(inputs.get('extra', 45), 0, 2880 - shift['normal_end'], _('Minutes after the normal finish'))
        sample = dict(template_id=ident, start=shift['start'], end=shift['end'], normal_end=shift['normal_end'],
                      first=shift['start'], last=shift['normal_end'] + extra, breaks=shift['breaks'],
                      week_used=self._hours(inputs.get('week', 0), 168, _('Hours earlier in the week')))
        values = self._service_values(page, data)
        try:
            results = self._service(company).preview(values, sample)
        except (UserError, ValueError, TypeError, KeyError):
            raise UserError(_('Check the shift and hours for this example.')) from None
        self._checked(results)
        lines = []
        for group, row in zip(page['groups'], results):
            if row.get('error') or row.get('overtime_review'):
                text = _('A manager needs to check this finishing time.')
            else:
                text = _('%s minutes of overtime', _display(round(row['overtime_hours'] * 60, 2), self.env.lang))
            lines.append((self._group_name(group), text))
        return _text(lines)

    def client_example(self, payload, company):
        return _('Example for a shift ending 45 minutes late') + '\n' + self.example(payload, company, {})
