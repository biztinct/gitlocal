"""Company-scoped roster settings. Only the owning services change records."""
from datetime import date, timedelta
from hashlib import sha256
import json
import re

import pytz

from odoo import _, fields
from odoo.exceptions import AccessError, UserError

from .money import money_digits, parse_money
from .packs import Pack, TimeChecks, _integer, _keys, _step, _text
from .time_packs import TimeAnswer, _date_text, _row_error


def _day(raw, box):
    if isinstance(raw, str) and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', raw):
        try:
            return date.fromisoformat(raw)
        except ValueError:
            pass
    raise UserError(_('%s — choose a date.', box))


def _name(raw, box):
    if not isinstance(raw, str) or not raw.strip() or len(raw) > 200 or '\x00' in raw:
        raise UserError(_('%s — enter a name of up to 200 characters.', box))
    return raw.strip()


def _revision(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def _later(message):
    return dict(client=message, admin=message, workbook=message)


class RosterTable(TimeAnswer, TimeChecks, Pack):
    fields = ('rows',)
    model = 'pb.workforce.setup'
    action = 'pb_workforce_setup.action_setup_studio'
    ref = 'workforce_workspace/setup'

    def service(self, company):
        return self.env[self.model].with_context(allowed_company_ids=company.ids)

    def can_open(self, company, payload=None):
        return self.model in self.env and (self.env.su or (
            self.service(company)._can_read() and self._has_access(self.service(company).env['hr.shift.planning'], 'read')))

    def review_access(self, company):
        if self.model in ('pb.workforce.setup', 'pb.shift.patterns') and self.model in self.env and not self.can_open(company):
            return _('Ask an attendance manager to check this answer.')
        return super().review_access(company)

    def save_access(self, company, payload, undo=False):
        if not self.can_open(company) or not self.service(company)._can_edit():
            return _('You need Attendance manager access to change Workforce settings.')
        return False

    def steps(self, payload):
        return [_step('rows', self.question.name, self.name, self.choices(self.env.company))]

    def example(self, payload, company, inputs):
        return _text(self.lines(payload, company))

    def supported(self, raw, quote):
        return False

    def read_parts(self, raw, quote, existing=None):
        return {}

    def _rows(self, payload):
        _keys(payload, self.fields)
        rows = payload.get('rows')
        if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
            raise UserError(_('Add at least one row.'))
        if self.model not in self.env:
            raise UserError(_('This setting is not available. Ask your administrator to set it up first.'))
        return rows

    def _departments(self, company):
        return {d.id: d.name for d in self.env['hr.department'].sudo().search([
            ('company_id', '=', company.id)], order='name, id')}

    def _department_label(self, departments, ident):
        return departments.get(ident, _('Earlier department')) if ident else _('All departments')

    def _shifts(self, company):
        if 'hr.shift.template' not in self.env:
            return {}
        return {t.id: t.name for t in self.env['hr.shift.template'].sudo().search([
            ('company_id', 'in', [False, company.id]), ('active', '=', True)], order='name, id')}

    def _shift_times(self, company):
        if 'hr.shift.template' not in self.env:
            return {}
        def clock(hours):
            return '%02d:%02d' % divmod(round(hours * 60) % 1440, 60)
        return {t.id: clock(t.start_hour) + '–' + clock(t.end_hour)
                for t in self.env['hr.shift.template'].sudo().browse(list(self._shifts(company)))}

    def _shift(self, raw, shifts):
        if raw is False:
            return False
        message = _('Shift — choose a shift from the list or a day off.')
        ident = _integer(raw, message)
        if ident not in shifts:
            raise UserError(message)
        return ident

    def _department(self, raw, departments):
        if raw is False:
            return False
        message = _('Department — choose a department in this company.')
        ident = _integer(raw, message)
        if ident not in departments:
            raise UserError(message)
        return ident

    def blocked(self, company, payload=None):
        return super().blocked(company, payload) or (self.later(company) or {}).get('admin') or False

    def saved_payload(self, company, value, reviewed):
        return reviewed or self.from_answer(value)

    def compare(self, company, payload):
        result = super().compare(company, payload)
        result['revision_key'] = _revision(self.hidden(company, payload))
        if result['before'] is not None:
            result['before_lines'] = self.before_lines(company, payload, result['before'])
        return result


class NamedRows(RosterTable):
    """The key selects one existing row or a proposed creation. Never replace the whole list."""

    def clean(self, payload):
        rows = self._rows(payload)
        options = self.choices(self.env.company)
        cleaned = []
        seen = set()
        for index, raw in enumerate(rows):
            try:
                row = self._clean(raw, options)
            except UserError as exc:
                raise _row_error(index, self._invalid_field(raw, options), exc) from None
            cleaned.append(row)
            key = self._key(row)
            if key in seen:
                if self.name == 'days_off':
                    raise _row_error(index, 'date', _('%s appears twice. List each day once.', _date_text(self.env, key)))
                raise _row_error(index, 'name' if 'name' in row else 'department_id', _('Use a separate row for each setting. Remove the repeated row.'))
            seen.add(key)
        return dict(rows=cleaned)

    def _invalid_field(self, row, options):
        for field, choices in [('department_id', 'departments'), ('template_id', 'shifts')]:
            if row.get(field) and str(row[field]) not in map(str, options.get(choices, {})):
                return field
        if self.name == 'shift_cover':
            if not row.get('date') and not row.get('weekday'):
                return 'date' if row.get('weekday') is False else 'weekday'
            return 'required_headcount'
        if self.name == 'schedule_budget':
            try:
                return 'amount' if not _day(row.get('week_start'), _('Week starting')).weekday() else 'week_start'
            except UserError:
                return 'week_start'
        if self.name == 'days_off':
            try:
                first = _day(row.get('date'), _('First day'))
            except UserError:
                return 'date'
            if not 2000 <= first.year <= 2200:
                return 'date'
            try:
                last = _day(row.get('date_to') or row.get('date'), _('Last day'))
            except UserError:
                return 'date_to'
            if not 0 <= (last - first).days < 31 or last.year > 2200:
                return 'date_to'
            if not isinstance(row.get('kind'), str) or row['kind'] not in options['kinds']:
                return 'kind'
        if self.name == 'work_weeks' and row.get('name'):
            return '0'
        if self.name == 'repeating_roster':
            if isinstance(row.get('days'), list) and len(row['days']) % 7 == 0:
                return 'days'
            if row.get('name') and not row.get('start_date'):
                return 'start_date'
        return 'name'

    def before_lines(self, company, payload, before):
        previous = {self._key(r): r for r in before['rows']}
        if len(previous) == len(payload['rows']):
            return self.lines(before, company)
        result = []
        for row in payload['rows']:
            old = previous.get(self._key(row))
            lines = self.lines(dict(rows=[old or row]), company)
            result.extend(lines if old else [(lines[0][0], _('Not set yet'))])
        return result

    def invalid_review(self, company, value):
        try:
            self.compare(company, self.clean(value))
        except UserError as exc:
            return dict(reason=str(exc), link=self.link())
        return False

    def hidden(self, company, payload):
        return [self._lookup(company, row) for row in payload['rows']]

    def current(self, company, payload=None):
        if not payload or not self.can_open(company):
            return None
        try:
            return dict(rows=[old['value'] for old in self.hidden(company, payload) if old])
        except UserError:
            # A conflicting name or calendar must not break the client page.
            # Review and save require the complete snapshot and refuse it.
            return None

    def target_ids(self, company, payload):
        return [i for old in self.hidden(company, payload) if old for i in old['ids']]

    def same_target(self, company, saved, records):
        return self.target_ids(company, saved) == records

    def _save_reviewed(self, value, snapshot):
        company = self.env.company
        self._check_confirmations(value)
        old = self.hidden(company, value)
        if snapshot is not None and snapshot['hidden'] != old:
            raise UserError(_('The settings changed. Check the rows again.'))
        ids = []
        for row, prior in zip(value['rows'], old):
            if prior and prior['value'] == row:
                ids.extend(prior['ids'])
            else:
                ids.extend(self._put(company, row, prior))
        if self.target_ids(company, value) != ids:
            raise UserError(_('The saved rows did not match. Nothing was changed.'))
        return ids

    def undo_confirmation(self, snapshot, company):
        return []

    def restore_snapshot(self, company, saved, records, snapshot):
        for tick in self.undo_confirmation(snapshot, company):
            if tick['code'] not in self.confirmations:
                raise UserError(tick['message'])
        for old, now in zip(snapshot['hidden'], snapshot['saved_hidden']):
            if not old:
                self._remove(company, now)
            elif old != now:
                self._put(company, old['value'], now)
        if self.hidden(company, saved) != snapshot['hidden']:
            raise UserError(_('The earlier value could not be restored. Nothing was changed.'))


class PatternRows(NamedRows):
    def _key(self, row):
        return row['name'].casefold()

    def later(self, company):
        if not self._shifts(company):
            return _later(_('Add a shift before choosing which days people work.'))
        return False

    def _patterns(self, company):
        return self.service(company).env['pb.shift.pattern'].sudo().search([('company_id', '=', company.id)])

    def _teams(self, rec):
        return [dict(name=t.name, offset=t.offset_days) for t in rec.team_ids]

    def _members(self, rec):
        keys = {team.id: str(i) for i, team in enumerate(rec.team_ids)}
        rows = [dict(employee_id=m.employee_id.id, team_key=keys[m.team_id.id],
                     date_from=str(m.date_from) if m.date_from else False,
                     date_to=str(m.date_to) if m.date_to else False) for m in rec.member_ids]
        return sorted(rows, key=lambda r: (r['employee_id'], r['team_key'], r['date_from'] or ''))

    def _lookup(self, company, row):
        matches = self._patterns(company).filtered(lambda r: r.name.strip().casefold() == self._key(row))
        if not matches:
            return False
        if len(matches) != 1:
            raise UserError(_('More than one rotation has this name. Give each one a different name in Shift patterns.'))
        return dict(ids=matches.ids, value=self._value(matches), teams=self._teams(matches),
                    members=self._members(matches), start_date=str(matches.start_date),
                    department_id=matches.department_id.id, note=matches.note or False,
                    work_on_holidays=matches.work_on_holidays)

    def _days(self, rec):
        slots = rec._pb_slot_map()
        return [slots[i].id if i in slots else False for i in range(rec.cycle_days)]

    def _day_names(self, days, shifts):
        names = [shifts.get(i, _('Earlier shift')) if i else _('Off') for i in days]
        if len(days) != 7:
            return ' · '.join(names)
        from babel.dates import get_day_names
        labels = get_day_names('abbreviated', locale=self.env.lang or 'en_US')
        runs = []
        first = 0
        for last, name in enumerate(names):
            if last == 6 or name != names[last + 1]:
                span = labels[first] if first == last else labels[first] + '–' + labels[last]
                runs.append(span + ' ' + name)
                first = last + 1
        return ' · '.join(runs)

    def undo_issue(self, company, snapshot):
        for old, now in zip(snapshot.get('hidden', []), snapshot.get('saved_hidden', [])):
            if not old and self.env['pb.shift.pattern.member'].sudo().search_count([
                    ('company_id', '=', company.id), ('pattern_id', 'in', now['ids'])], limit=1):
                return _('Move people to another rotation before removing this one.')
        return False

    def _people_ticks(self, company, rows, states):
        today = str(fields.Date.context_today(self.service(company)))
        ticks = []
        for i, (row, state) in enumerate(zip(rows, states)):
            if not row or not state or state['value'] == row:
                continue
            count = len({m['employee_id'] for m in state['members'] if not m['date_to'] or m['date_to'] >= today})
            if count:
                message = (_('%s — one person follows this rotation. Future plans will use this rotation. Existing shifts stay as they are.', row['name'])
                           if count == 1 else _('%(name)s — %(count)s people follow this rotation. Future plans will use this rotation. Existing shifts stay as they are.',
                                               name=row['name'], count=count))
                ticks.append(dict(code='people%s' % i, message=message))
        return ticks

    def confirmation(self, payload, company):
        return self._people_ticks(company, payload['rows'], self.hidden(company, payload))

    def undo_confirmation(self, snapshot, company):
        return self._people_ticks(company, [old and old['value'] for old in snapshot['hidden']],
                                  snapshot['saved_hidden'])


class WorkWeeks(PatternRows):
    name = 'work_weeks'
    sensitivity = 'everyday'
    step = 'weeks'

    @property
    def label(self):
        return _('Workforce › Working weeks')

    def choices(self, company):
        rows = self.service(company)._week_rows() if self.can_open(company) else []
        return dict(shifts=self._shifts(company), shift_times=self._shift_times(company), maximum=8, rows=[
            dict(name=r['name'], weeks=r['weeks']) for r in rows if r['editable']])

    def _clean(self, row, options):
        _keys(row, ('name', 'weeks'))
        weeks = row.get('weeks')
        if not isinstance(weeks, list) or not 1 <= len(weeks) <= options['maximum']:
            raise UserError(_('Working weeks — add one to eight whole weeks.'))
        if any(not isinstance(w, list) or len(w) != 7 for w in weeks):
            raise UserError(_('Choose a shift or a day off for all seven days of each week.'))
        if not any(shift for week in weeks for shift in week):
            raise UserError(_('Choose at least one shift in this working week.'))
        return dict(name=_name(row.get('name'), _('Name')),
                    weeks=[[self._shift(i, options['shifts']) for i in w] for w in weeks])

    def _value(self, rec):
        if rec.cycle_days % 7 or rec.start_date.weekday():
            raise UserError(_('Choose a whole week starting on Monday. Change other rotations in Shift patterns.'))
        days = self._days(rec)
        return dict(name=rec.name, weeks=[days[i:i + 7] for i in range(0, len(days), 7)])

    def blocked(self, company, payload=None):
        reason = super().blocked(company, payload)
        if not reason and payload:
            for row, state in zip(payload['rows'], self.hidden(company, payload)):
                if state and any(t['offset'] >= len(row['weeks']) * 7 for t in state['teams']):
                    return _('Move teams that start in a later week before shortening this rotation.')
        return reason

    def _put(self, company, row, old):
        return [self._checked(self.service(company).save_week(row, old['ids'][0] if old else False))['id']]

    def _remove(self, company, state):
        self._checked(self.service(company).remove_week(state['ids'][0]))

    def lines(self, payload, company):
        shifts = self._shifts(company)
        return [(_('%(name)s · Week %(number)s', name=row['name'], number=i), self._day_names(w, shifts))
                for row in payload['rows'] for i, w in enumerate(row['weeks'], 1)]


class RepeatingRoster(PatternRows):
    name = 'repeating_roster'
    sensitivity = 'everyday'
    model = 'pb.shift.patterns'
    action = 'pb_shift_patterns.action_pb_shift_patterns'
    ref = 'workforce_workspace/patterns'

    @property
    def label(self):
        return _('Shift patterns')

    def save_access(self, company, payload, undo=False):
        if not self.can_open(company) or not self.service(company)._engine()._pb_can_make():
            return _('Ask an attendance manager to change shift patterns.')
        return False

    def choices(self, company):
        return dict(shifts=self._shifts(company), shift_times=self._shift_times(company), departments=self._departments(company),
                    maximum=56, maximum_teams=8, rows=[self._value(r) for r in self._patterns(company)
                    if r.cycle_days % 7] if self.can_open(company) else [])

    def _clean(self, row, options):
        _keys(row, ('name', 'days', 'start_date', 'teams', 'work_on_holidays', 'department_id'))
        days = row.get('days')
        if not isinstance(days, list) or not 1 <= len(days) <= options['maximum']:
            raise UserError(_('Choose between 1 and 56 days.'))
        if len(days) % 7 == 0:
            raise UserError(_('This pattern covers whole weeks. Enter it under Working weeks.'))
        name = _name(row.get('name'), _('Name'))
        previous = next((r for r in options['rows'] if self._key(r) == name.casefold()), {})
        teams = row.get('teams', previous.get('teams', [dict(name=_('Team A'), offset=0)]))
        if not isinstance(teams, list) or not 1 <= len(teams) <= options['maximum_teams']:
            raise UserError(_('Teams — add one to eight teams.'))
        clean = []
        for t in teams:
            _keys(t, ('name', 'offset'))
            clean.append(dict(name=_name(t.get('name'), _('Team')),
                              offset=_integer(t.get('offset'), _('Team start — choose a day in the rotation.'), 0, len(days)-1)))
        if len({t['name'].casefold() for t in clean}) != len(clean):
            raise UserError(_('Give each team a different name.'))
        if previous and [t['name'] for t in clean] != [t['name'] for t in previous['teams']]:
            raise UserError(_('Keep every team in the same order. Change teams in Shift patterns.'))
        holidays = row.get('work_on_holidays', previous.get('work_on_holidays', False))
        if type(holidays) is not bool:
            raise UserError(_('Choose whether people work on holidays.'))
        return dict(name=name, days=[self._shift(d, options['shifts']) for d in days], teams=clean,
                    start_date=str(_day(row.get('start_date'), _('First day'))), work_on_holidays=holidays,
                    department_id=self._department(row.get('department_id', previous.get('department_id', False)),
                                                   options['departments']))

    def _value(self, rec):
        if rec.cycle_days % 7 == 0:
            raise UserError(_('Change this rotation in Working weeks.'))
        return dict(name=rec.name, start_date=str(rec.start_date), days=self._days(rec),
                    department_id=rec.department_id.id, work_on_holidays=rec.work_on_holidays, teams=self._teams(rec))

    def _put(self, company, row, old):
        vals = dict(name=row['name'], start_date=row['start_date'], cycle_days=len(row['days']),
                    department_id=row['department_id'], work_on_holidays=row['work_on_holidays'],
                    note=old['note'] if old else False, members=old['members'] if old else [],
                    teams=[dict(t, key=str(i)) for i, t in enumerate(row['teams'])],
                    slots=[dict(day=i, template_id=d) for i, d in enumerate(row['days']) if d])
        result = self._checked(self.service(company).save_pattern(vals, old['ids'][0] if old else False))
        check = self._lookup(company, row)
        if not check or check['members'] != vals['members'] or check['note'] != vals['note']:
            raise UserError(_('The people on this rotation changed. Nothing was saved.'))
        return [result['id']]

    def _remove(self, company, state):
        self._checked(self.service(company).archive_pattern(state['ids'][0]))

    def lines(self, payload, company):
        shifts, depts = self._shifts(company), self._departments(company)
        return [(r['name'], ' · '.join([_date_text(self.env, r['start_date']), self._department_label(depts, r['department_id']),
                self._day_names(r['days'], shifts), _('Work on holidays') if r['work_on_holidays'] else _('Holidays off')]
                + [_('%(name)s starts on day %(day)s', name=t['name'], day=t['offset'] + 1) for t in r['teams']]))
                for r in payload['rows']]


class ScheduleRows(NamedRows):
    action = 'pb_schedule.action_pb_schedule'
    ref = 'workforce_workspace/schedule'

    @property
    def label(self):
        return _('Schedule')

    def later(self, company):
        return False if self._departments(company) else _later(_('Add departments before setting up the schedule.'))

    def client_steps(self, payload):
        steps = super().client_steps(payload)
        company = self.env.company
        # Client plans are already scoped to the assigned question and company.
        # Only formatted current values go to the browser, never record ids.
        if self.model in self.env and (self.env.su or self.can_open(company)):
            records = self.service(company).search([('company_id', '=', company.id)])
            rows = [dict({key: rec[key].id if key.endswith('_id') else str(rec[key]) if rec[key] else False
                          for key in self.dimensions}, **{self.measure: rec[self.measure]}) for rec in records]
            if rows:
                steps[0]['choices']['current_lines'] = self.lines(dict(rows=rows), company)
        return steps

    def _grid(self, company):
        return self.service(company).env['hr.shift.planning.grid']

    def can_open(self, company, payload=None):
        if self.model not in self.env:
            return False
        try:
            self._grid(company)._require_officer()
        except AccessError:
            return False
        return self._has_access(self.service(company), 'read')

    def save_access(self, company, payload, undo=False):
        if not self.can_open(company) or not self.service(company)._pb_can_edit():
            return _('Ask an attendance or payroll manager to change the schedule.')
        return False

    def _key(self, row):
        return tuple(row[k] for k in self.dimensions)

    def _lookup(self, company, row):
        domain = [('company_id', '=', company.id)] + [(k, '=', row[k]) for k in self.dimensions]
        rec = self.service(company).search(domain, limit=2)
        if len(rec) > 1:
            raise UserError(_('Two schedule rows match. Check them in Schedule first.'))
        return dict(ids=rec.ids, value=dict(row, **{self.measure: rec[self.measure]})) if rec else False


class ShiftCover(ScheduleRows):
    name = 'shift_cover'
    sensitivity = 'everyday'
    model = 'hr.shift.coverage.requirement'
    dimensions = ('department_id', 'weekday', 'date', 'template_id')
    measure = 'required_headcount'

    def choices(self, company):
        return dict(departments=self._departments(company), shifts=self._shifts(company), shift_times=self._shift_times(company),
                    weekdays=dict(self.service(company)._fields['weekday']._description_selection(self.env))
                    if self.model in self.env else {})

    def _clean(self, row, options):
        if set(row) - {*self.dimensions, self.measure}:
            raise UserError(_('Enter only the number of people needed. Leave out jobs, skills and locations.'))
        weekday, day = row.get('weekday', False), row.get('date', False)
        if bool(day) == bool(weekday) or (weekday and (not isinstance(weekday, str) or weekday not in options['weekdays'])):
            raise UserError(_('Choose a weekday or one date.'))
        return dict(department_id=self._department(row.get('department_id', False), options['departments']),
                    template_id=self._shift(row.get('template_id', False), options['shifts']),
                    date=str(_day(day, _('Date'))) if day else False, weekday=weekday or False,
                    required_headcount=_integer(row.get(self.measure), _('People needed — enter a whole number of zero or more.'), 0))

    def _put(self, company, row, old):
        return [self._checked(self._grid(company).save_coverage_requirement(row, old['ids'][0] if old else False))]

    def _remove(self, company, state):
        self._checked(self._grid(company).delete_coverage_requirement(state['ids'][0]))

    def lines(self, payload, company):
        options = self.choices(company)
        return [(' · '.join([self._department_label(options['departments'], r['department_id']),
                             _date_text(self.env, r['date']) if r['date'] else options['weekdays'].get(r['weekday'], _('Weekday')),
                             options['shifts'].get(r['template_id'], _('Earlier shift')) if r['template_id'] else _('Whole day')]),
                 _('People needed — %s', r[self.measure])) for r in payload['rows']]


class ScheduleBudget(ScheduleRows):
    name = 'schedule_budget'
    sensitivity = 'everyday'
    model = 'pb.schedule.budget'
    dimensions = ('department_id', 'week_start')
    measure = 'amount'

    def choices(self, company):
        return dict(departments=self._departments(company), currency=company.currency_id.name,
                    decimals=money_digits(company.currency_id), stored_digits=company.currency_id.decimal_places)

    def _clean(self, row, options):
        _keys(row, (*self.dimensions, self.measure))
        monday = _day(row.get('week_start'), _('Week starting'))
        if monday.weekday():
            raise UserError(_('Week starting — choose a Monday.'))
        raw = row.get('amount')
        digits = options['stored_digits'] if type(raw) in (int, float) else options['decimals']
        amount = parse_money(self.env, raw, digits)
        return dict(department_id=self._department(row.get('department_id', False), options['departments']),
                    week_start=str(monday), amount=amount)

    def _put(self, company, row, old):
        return [self._checked(self._grid(company).set_budget(row['week_start'], row['department_id'], row['amount']))]

    def _remove(self, company, state):
        row = state['value']
        self._checked(self._grid(company).clear_budget(row['week_start'], row['department_id']))

    def lines(self, payload, company):
        from babel.numbers import format_decimal

        depts = self._departments(company)
        locale = self.env.lang or 'en_US'
        return [(' · '.join([self._department_label(depts, r['department_id']), _date_text(self.env, r['week_start'])]),
                 '%s %s' % (company.currency_id.name, format_decimal(r['amount'], locale=locale, decimal_quantization=False)))
                for r in payload['rows']]


class DaysOff(NamedRows):
    name = 'days_off'
    sensitivity = 'pay'
    step = 'holidays'

    @property
    def label(self):
        return _('Workforce › Holidays')

    def later(self, company):
        if not company.sudo().resource_calendar_id:
            return _later(_('Choose the company’s working calendar before adding days off.'))
        return False

    def choices(self, company):
        return dict(country=company.country_id.name or '', range_help=_('Choose up to 31 days in each row.'), kinds=dict(
            public=_('Public holiday'), company=_('Company day off'), collective=_('Collective leave')))

    def _key(self, row):
        return row['date']

    def _clean(self, row, options):
        if set(row) - {'name', 'date', 'date_to', 'kind'}:
            raise UserError(_('Days off apply to the whole company in its own country. Leave out sites and other countries.'))
        first = _day(row.get('date'), _('First day'))
        last = _day(row.get('date_to') or row.get('date'), _('Last day'))
        if last < first:
            raise UserError(_('The last day must be on or after the first day.'))
        if first.year < 2000 or last.year > 2200:
            raise UserError(_('Choose dates between 2000 and 2200.'))
        if (last - first).days >= 31:
            raise UserError(_('Choose up to 31 days in each row.'))
        if not isinstance(row.get('kind'), str) or row['kind'] not in options['kinds']:
            raise UserError(_('Choose a public holiday, a company day off or collective leave.'))
        return dict(name=_name(row.get('name'), _('Name')), date=str(first), date_to=str(last), kind=row['kind'])

    def clean(self, payload):
        value = super().clean(payload)
        rows = sorted(value['rows'], key=self._key)
        for a, b in zip(rows, rows[1:]):
            if a['date_to'] >= b['date']:
                raise _row_error(value['rows'].index(b), 'date', _('%s appears twice. List each day once.', _date_text(self.env, b['date'])))
        return value

    def _target(self, company):
        holidays = self.service(company).env['pb.holidays'].sudo()
        cals, country = holidays._write_calendars(company.sudo(), company.sudo().resource_calendar_id)
        if any(c.pb_country_id and c.pb_country_id != country for c in cals):
            raise UserError(_('Choose a working calendar in this company’s country first.'))
        return holidays, cals

    def _range(self, row):
        return date.fromisoformat(row['date']), date.fromisoformat(row['date_to'])

    def _lookup(self, company, row):
        holidays, cals = self._target(company)
        first, last = self._range(row)
        leaves = holidays.env['resource.calendar.leaves'].search([
            ('company_id', '=', company.id), ('calendar_id', 'in', [False] + cals.ids),
            ('resource_id', '=', False), ('time_type', '=', 'leave'),
            ('date_from', '<', last + timedelta(days=2)), ('date_to', '>=', first - timedelta(days=1))], order='id')
        hits = []
        for leave in leaves:
            start, end = holidays._row_days(leave)
            if start <= last and end >= first:
                if (start, end, leave.name, leave.pb_holiday_kind or 'public') != (first, last, row['name'], row['kind']):
                    raise UserError(_('%(day)s is already covered by %(name)s. Check Holidays first.',
                                      day=_date_text(self.env, max(start, first)), name=leave.name or _('Day off')))
                hits.append(leave)
        if not hits:
            return False
        if not (len(hits) == 1 and not hits[0].calendar_id) and (
                {r.calendar_id.id for r in hits} != set(cals.ids) or len(hits) != len(cals)):
            raise UserError(_('%s differs between working calendars. Check Holidays first.', _date_text(self.env, row['date'])))
        return dict(ids=[r.id for r in hits], value=row, calendars=[r.calendar_id.id for r in hits],
                    times=[[str(r.date_from), str(r.date_to)] for r in hits])

    def _put(self, company, row, old):
        result = self.service(company)._guided_holidays().add_day_off(row['date'], row['name'], row['kind'], row['date_to'])
        return sorted(self._checked(result)['ids'])

    def _remove(self, company, state):
        holidays, cals = self._target(company)
        rows = holidays.env['resource.calendar.leaves'].browse(state['ids'])
        if any(set(holidays._siblings(r).ids) - set(rows.ids) for r in rows):
            raise UserError(_('The days off have changed. Check Holidays first.'))
        self._checked(self.service(company)._guided_holidays().remove_days_off(rows.ids))

    def _impact(self, company, rows, undo=False):
        if not rows:
            return []
        holidays, cals = self._target(company)
        ranges = [self._range(r) for r in rows]
        bounds = [(cal.id, holidays._bounds(a, b, holidays._tz(cal, company))) for cal in cals for a, b in ranges]
        domain = holidays.env['resource.calendar.leaves']._get_domain([
            dict(company_id=company.id, date_from=start, date_to=end) for cal_id, (start, end) in bounds])
        people = len(holidays.env['hr.leave'].search(domain).employee_id) if bounds else 0
        studio = self.service(company)
        shifts = studio.env['hr.shift.planning']
        count = 0
        if 'pb_day_kind' in shifts._fields:
            planned = shifts.search(studio._future_rows_domain() + [('pb_day_kind_manual', '=', False),
                ('pb_day_kind', '=' if undo else '!=', 'holiday'),
                ('date', '>=', min(a for a, b in ranges) - timedelta(days=1)),
                ('date', '<=', max(b for a, b in ranges) + timedelta(days=1))])
            grid = studio.env['hr.shift.planning.grid']
            for shift in planned:
                emp = shift.employee_id
                calendars = {emp.resource_calendar_id.id, company.resource_calendar_id.id}
                zone = pytz.timezone(grid._pb_shift_tzname(emp))
                if any(cid in calendars and holidays._local_date(a, zone) <= shift.date <= holidays._local_date(b, zone)
                       for cid, (a, b) in bounds):
                    count += 1
        ticks = []
        if count:
            if undo:
                message = (_('One holiday shift will be checked again.') if count == 1 else
                           _('%s holiday shifts will be checked again.', count))
            else:
                message = (_('One planned shift will become a holiday shift.') if count == 1 else
                           _('%s planned shifts will become holiday shifts.', count))
            ticks.append(dict(code='shifts', message=message))
        if people:
            message = (_('One person has leave booked on these dates. Their leave will be counted again. No message will be sent.')
                       if people == 1 else
                       _('%s people have leave booked on these dates. Their leave will be counted again. No message will be sent.', people))
            ticks.append(dict(code='leave', message=message))
        return ticks

    def confirmation(self, payload, company):
        return self._impact(company, [r for r, old in zip(payload['rows'], self.hidden(company, payload)) if not old])

    def undo_confirmation(self, snapshot, company):
        return self._impact(company, [now['value'] for old, now in zip(snapshot['hidden'], snapshot['saved_hidden'])
                                      if not old], undo=True)

    def lines(self, payload, company):
        kinds = self.choices(company)['kinds']
        return [(r['name'], ' · '.join([kinds[r['kind']], _date_text(self.env, r['date'], r['date_to'])]))
                for r in payload['rows']]
