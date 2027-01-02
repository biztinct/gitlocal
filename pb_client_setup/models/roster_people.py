"""The client names people. Only an administrator can bind names to employees."""
from collections import Counter
from copy import deepcopy
from datetime import date

from odoo import _
from odoo.exceptions import AccessError, UserError

from .packs import _integer, _keys
from .time_packs import _date_text, _row_error
from .roster_packs import RosterTable, _day, _later, _name


class EmployeeRows(RosterTable):
    step = 'people'

    @property
    def label(self):
        return _('Workforce › Who works what')

    def can_open(self, company, payload=None):
        return super().can_open(company) and (self.env.su or (
            self.env.user.has_group('base.group_system') and self.service(company)._can_edit()))

    def review_access(self, company):
        if self.model in self.env and not self.env.su and not self.env.user.has_group('base.group_system'):
            return _('Ask a Settings administrator to check this answer.')
        return super().review_access(company)

    def _employees(self, company, domain=(), limit=None):
        return self.service(company).env['hr.employee'].sudo().search([
            ('company_id', '=', company.id), ('active', '=', True), *domain], order='name, id', limit=limit)

    def later(self, company):
        if self.model not in self.env or not self._employees(company, limit=1):
            return _later(_('Add staff before choosing who this applies to.'))
        return False

    def choices(self, company):
        return dict(audience=dict(everyone=_('Everyone'), departments=_('Departments and sub-departments'), names=_('Named people')),
                    departments=self._departments(company))

    def clean(self, payload):
        options = self.choices(self.env.company)
        result = []
        for index, row in enumerate(self._rows(payload)):
            _keys(row, ('audience', 'departments', 'people', *self.columns))
            audience = row.get('audience')
            if not isinstance(audience, str) or audience not in options['audience']:
                raise _row_error(index, 'audience', _('Who — choose everyone, departments or named people.'))
            depts, people = row.get('departments', []), row.get('people', [])
            if audience == 'departments' and not depts:
                raise _row_error(index, 'departments', _('Choose at least one department.'))
            if not isinstance(depts, list) or bool(depts) != (audience == 'departments'):
                raise _row_error(index, 'departments', _('Departments — choose departments only for a department answer.'))
            if not isinstance(people, list) or bool(people) != (audience == 'names'):
                raise _row_error(index, 'people', _('Named people — enter one full name per person.'))
            try:
                ids = [self._department(i, options['departments']) for i in depts]
            except UserError as exc:
                raise _row_error(index, 'departments', exc) from None
            if False in ids or len(set(ids)) != len(ids):
                raise _row_error(index, 'departments', _('Departments — choose each department once.'))
            try:
                names = [_name(n, _('Named people')) for n in people]
            except UserError as exc:
                raise _row_error(index, 'people', exc) from None
            try:
                setting = self._setting(row, options)
            except UserError as exc:
                field = 'group'
                if self.name == 'week_people':
                    field = 'week_id' if str(row.get('week_id')) not in map(str, options['weeks']) else 'start_week'
                    if field != 'week_id' and (not row.get('date_from') or str(row['date_from']) < str(self.service(self.env.company)._today())):
                        field = 'date_from'
                raise _row_error(index, field, exc) from None
            result.append(dict(audience=audience, departments=ids, people=names, **setting))
        self._check_departments(result, options['departments'])
        return dict(rows=result)

    def _check_departments(self, rows, names):
        # Check the hierarchy without looking up or exposing any employees.
        selected = {}
        for index, row in enumerate(rows):
            for ident in row['departments']:
                if ident in selected:
                    raise _row_error(index, 'departments', _('Choose %s in only one row.', names[ident]))
                selected[ident] = index
        if len(set(selected.values())) < 2:
            return
        departments = self.env['hr.department'].sudo().browse(list(selected))
        for child in departments:
            for parent in map(int, child.parent_path.strip('/').split('/')[:-1]):
                if parent in selected and selected[parent] != selected[child.id]:
                    raise _row_error(selected[child.id], 'departments', _('%(parent)s already includes %(child)s. Choose them in one row only.',
                                      parent=names[parent], child=names[child.id]))

    def _client(self, value):
        return dict(rows=[{k: v for k, v in row.items() if k != 'employee_ids'} for row in self._rows(value)])

    def unresolved(self, payload):
        names = [n for r in payload['rows'] if not r.get('employee_ids') for n in r['people']]
        return [dict(index=i, name=n) for i, n in enumerate(names)]

    def person_choices(self, term, names=(), include=()):
        company = self.env.company
        if not self.can_open(company):
            raise AccessError(_('Ask an administrator to match staff names.'))
        query = term.strip()
        people = self._employees(company, [('name', 'ilike', query)], limit=50)
        if query:
            exact = self._employees(company, [('name', '=ilike', query)], limit=50)
            people = (exact | people)[:50]
        elif names:
            people |= self._employees(company, [('name', 'in', list(names))], limit=50)
        if include:
            people |= self._employees(company, [('id', 'in', list(include))])
        return [dict(id=e.id, name=e.name, title=' · '.join(filter(None, [
                    e.department_id.name, e.job_title, e.work_email]))) for e in people]

    def resolve_people(self, payload, selections):
        if not self.can_open(self.env.company):
            raise AccessError(_('Ask an administrator to match staff names.'))
        if not isinstance(selections, list) or len(selections) != len(self.unresolved(payload)):
            raise UserError(_('Named people — choose one employee for each name.'))
        result = deepcopy(payload)
        remaining = iter(selections)
        for row in result['rows']:
            if row['people'] and not row.get('employee_ids'):
                row['employee_ids'] = [next(remaining) for n in row['people']]
        return self.review_payload(self.env.company, self._client(result), result)

    def review_payload(self, company, value, reviewed=None):
        result = self.clean(value)
        if reviewed and self._client(reviewed) != result:
            raise UserError(_('The answer changed. Match the names again.'))
        seen = set()
        for i, row in enumerate(result['rows']):
            if row['people']:
                ids = reviewed['rows'][i].get('employee_ids', []) if reviewed else []
                if not ids:
                    continue
                message = _('Named people — choose one active employee in this company for each name.')
                ids = [_integer(ident, message) for ident in ids]
                if len(ids) != len(row['people']) or set(self._employees(company, [('id', 'in', ids)]).ids) != set(ids):
                    raise UserError(message)
            else:
                domain = [('department_id', 'child_of', row['departments'])] if row['departments'] else []
                employees = self._employees(company, domain)
                if not employees or any(not self._employees(company, [('department_id', 'child_of', dept)], limit=1)
                                        for dept in row['departments']):
                    raise UserError(_('Who — add staff to each department you chose.'))
                ids = employees.ids
            if len(set(ids)) != len(ids) or seen.intersection(ids):
                raise UserError(_('Who — include each person only once, even across departments and names.'))
            row['employee_ids'] = ids
            seen.update(ids)
        return result

    def _clean_for_save(self, payload):
        if not any('employee_ids' in r for r in self._rows(payload)):
            return self.review_payload(self.env.company, payload)
        return self.review_payload(self.env.company, self._client(payload), payload)

    def invalid_review(self, company, value):
        try:
            self.review_payload(company, value)
        except UserError as exc:
            return dict(reason=str(exc), link=self.link())
        return False

    def _preview(self, studio, row):
        info = self._checked(self._preview_people(studio, row))
        if info.get('problems'):
            raise UserError(_('Who — check the people and their current settings in Workforce.'))
        return info

    def blocked(self, company, payload=None):
        reason = super().blocked(company, payload)
        if not payload or reason:
            return reason
        if self.unresolved(payload):
            return _('Named people — choose the employee who matches each name.')
        if not all(r.get('employee_ids') for r in payload['rows']):
            return _('Check the staff list before saving.')
        for row in payload['rows']:
            # A saved assignment can be inspected and undone after the start
            # date. The service preview only accepts a new assignment.
            if row.get('date_from') and row['date_from'] < str(self.service(company)._today()):
                return _('Start date — choose today or a later date.')
            self._preview(self.service(company), row)
        return False

    def target_ids(self, company, payload):
        return [i for row in payload['rows'] for i in row.get('employee_ids', [])]

    def hidden(self, company, payload):
        ids = self.target_ids(company, payload)
        employees = self._employees(company, [('id', 'in', ids)])
        if len(employees) != len(ids):
            missing = set(ids) - set(employees.ids)
            former = self.env['hr.employee'].sudo().with_context(active_test=False).search([
                ('company_id', '=', company.id), ('id', 'in', list(missing))], limit=1)
            name = former.name or next((name for row in payload['rows']
                                        for name, ident in zip(row['people'], row['employee_ids'])
                                        if ident in missing), False)
            if name:
                raise UserError(_('%s is no longer on the active staff list for this company.', name))
            raise UserError(_('Named people — check that everyone still works here.'))
        return self._state(company, employees.sorted('id'))

    def current(self, company, payload=None):
        if not payload or not all(r.get('employee_ids') for r in payload['rows']):
            return None
        state = self.hidden(company, payload)
        if all(self._matches(company, r, state) for r in payload['rows']):
            return payload
        return dict(previous=state)

    def _save_reviewed(self, value, snapshot):
        company = self.env.company
        studio = self.service(company)
        self._check_confirmations(value)
        if snapshot is not None and snapshot['hidden'] != self.hidden(company, value):
            raise UserError(_('The staff list changed. Check the answer again.'))
        changes = []
        for row in value['rows']:
            result = self._checked(self._write_people(studio, row))
            if result.get('undo_id'):
                # Copy the service's exact per-person changes in this transaction.
                # Never accept a log id or a restoration payload from the caller.
                log = studio.env['pb.workforce.setup.undo'].sudo().search([
                    ('id', '=', result['undo_id']), ('user_id', '=', self.env.uid),
                    ('company_id', '=', company.id), ('kind', '=', self.kind)], limit=1)
                if not log or not log.payload:
                    raise UserError(_('The earlier working arrangements could not be checked. Nothing was saved.'))
                changes.append(dict(row=row, data=deepcopy(log.payload)))
        if snapshot is not None:
            snapshot['changes'] = changes
        return self.target_ids(company, value)

    def undo_blocked(self, company, saved):
        return self.review_access(company)

    def can_restore(self, snapshot):
        return bool(snapshot.get('changes'))

    def restore_snapshot(self, company, saved, records, snapshot):
        studio = self.service(company)
        studio._gate_edit()
        issue = self.undo_issue(company, snapshot)
        if issue:
            raise UserError(issue)
        for tick in self.undo_confirmation(snapshot, company):
            if tick['code'] not in self.confirmations:
                raise UserError(tick['message'])
        for change in reversed(snapshot['changes']):
            self._restore_people(studio, change['data'])
        if self.hidden(company, saved) != snapshot['hidden']:
            raise UserError(_('The earlier working arrangements did not match. Nothing was changed.'))

    def preview(self, payload):
        if isinstance(payload, dict) and any(isinstance(r, dict) and 'employee_ids' in r for r in payload.get('rows') or []):
            return super().preview(self._client(payload))
        return super().preview(payload)

    def align_review(self, review, company, payload, previous, current):
        # Use the same ordered identities on both sides. A department stays
        # one row even if its members previously followed different weeks.
        if self.unresolved(payload):
            review['before_lines'] = []
            review['before'] = ''
            return
        options = self.choices(company)
        names = {e.id: e.name for e in self._employees(company, [('id', 'in', self.target_ids(company, payload))])}

        def lines(value):
            result = []
            state = (value or {}).get('previous')
            for row in payload['rows']:
                ids = row['employee_ids']
                after = self._description(row, options)
                if row['people']:
                    for ident, typed in zip(ids, row['people']):
                        result.append((names.get(ident, typed), self._prior(state[str(ident)], options) if state else after))
                else:
                    label = options['audience'][row['audience']]
                    if row['departments']:
                        label = ', '.join(options['departments'].get(i, _('Earlier department')) for i in row['departments'])
                    text = after
                    if state:
                        counts = Counter(self._prior(state[str(ident)], options) for ident in ids)
                        text = '\n'.join(
                            _('%(people)s · %(setting)s', setting=title,
                              people=_('One person') if count == 1 else _('%s people', count))
                            for title, count in counts.items())
                    result.append((label, text))
            return result

        review['comparison_before_lines'] = lines(previous) if previous is not None else []
        review['comparison_after_lines'] = lines(payload)
        if review['kind'] == 'updated':
            review['comparison_current_lines'] = lines(current)

    def before_lines(self, company, payload, before):
        lines = self.lines(before, company)
        if 'previous' in before and any(r['audience'] == 'everyone' for r in payload['rows']):
            counts = Counter(text for person, text in lines)
            return [(_('One person') if n == 1 else _('%s people', n), text) for text, n in counts.items()]
        return lines

    def client_lines(self, payload, company, added=None):
        # Never publish the resolved list or any person's earlier settings to the client.
        return [] if 'previous' in payload else self.lines(self._client(payload), company)

    def lines(self, payload, company):
        options = self.choices(company)
        if 'previous' in payload:
            return self._previous(company, payload['previous'], options)
        result = []
        for row in payload['rows']:
            who = options['audience'][row['audience']]
            if row['departments']:
                who = ', '.join(options['departments'].get(i, _('Earlier department')) for i in row['departments'])
            if row['people']:
                who = ', '.join(row['people'])
            if row.get('employee_ids') and self.can_open(company):
                people = self._employees(company, [('id', 'in', row['employee_ids'])])
                by_id = {person.id: person.name for person in people}
                if row['people']:
                    matched = ', '.join(by_id[i] for i in row['employee_ids'] if i in by_id)
                else:
                    matched = _('1 person') if len(people) == 1 else _('%s people', len(people))
                if who != matched:
                    who = ' · '.join([who, matched])
            result.append((who, self._description(row, options)))
        return result


class WeekPeople(EmployeeRows):
    name = 'week_people'
    sensitivity = 'everyday'
    kind = 'assign'
    columns = ('week_id', 'date_from', 'start_week', 'mode')

    def _weeks(self, company):
        if self.model not in self.env:
            return {}
        return {r['id']: dict(name=r['name'], count=max(1, len(r['weeks'])), days=r['cycle_days'])
                for r in self.service(company)._week_rows()}

    def later(self, company):
        if not self._weeks(company):
            return _later(_('Save a working week before choosing who follows it.'))
        return super().later(company)

    def choices(self, company):
        return dict(super().choices(company), weeks=self._weeks(company),
                    modes=dict(replace=_('Move to this week'), keep=_('Skip people who already follow another week')))

    def _setting(self, row, options):
        message = _('Working week — choose a saved week in this company.')
        week = _integer(row.get('week_id'), message)
        if week not in options['weeks']:
            raise UserError(message)
        day = _day(row.get('date_from'), _('Start date'))
        if day < self.service(self.env.company)._today():
            raise UserError(_('Start date — choose today or a later date.'))
        mode = row.get('mode', 'replace')
        if not isinstance(mode, str) or mode not in options['modes']:
            raise UserError(_('Choose whether to keep or replace other weeks.'))
        start = _integer(row.get('start_week', 1), _('Start in week — choose a week in this rotation.'),
                         1, options['weeks'][week]['count'])
        return dict(week_id=week, date_from=str(day), start_week=start, mode=mode)

    def _args(self, row):
        return row['employee_ids'], row['week_id'], row['date_from'], row['start_week'] - 1, row['mode']

    def _preview_people(self, studio, row):
        return studio.assign_week_preview(*self._args(row))

    def _write_people(self, studio, row):
        return studio.assign_week(*self._args(row))

    def _state(self, company, employees):
        state = {str(i): [] for i in employees.ids}
        members = self.service(company).env['pb.shift.pattern.member'].sudo().search([
            ('company_id', '=', company.id), ('employee_id', 'in', employees.ids),
            ('pattern_id.active', '=', True)], order='employee_id, pattern_id, team_id, date_from, date_to')
        for m in members:
            # Undo can re-create an earlier membership with a new database id.
            state[str(m.employee_id.id)].append(dict(week=m.pattern_id.id, team=m.team_id.id,
                offset=m.team_id.offset_days, cycle=m.pattern_id.cycle_days, start=str(m.pattern_id.start_date),
                first=str(m.date_from) if m.date_from else False, last=str(m.date_to) if m.date_to else False))
        return state

    def _matches(self, company, row, state):
        monday = self.service(company)._monday(date.fromisoformat(row['date_from']))
        for ident in row['employee_ids']:
            found = False
            for m in state[str(ident)]:
                if m['last'] and m['last'] < row['date_from']:
                    continue
                if m['week'] != row['week_id']:
                    found |= row['mode'] == 'keep'
                elif not m['first'] or m['first'] <= row['date_from']:
                    offset = ((monday - date.fromisoformat(m['start'])).days - 7 * (row['start_week'] - 1)) % m['cycle']
                    found |= m['offset'] == offset
            if not found:
                return False
        return True

    def confirmation(self, payload, company):
        ticks = []
        for i, row in enumerate(payload['rows']):
            info = self._preview(self.service(company), row)
            if row['mode'] == 'replace' and info['keep_theirs']:
                count = info['keep_theirs']
                message = (_('One person moves from another week on %s.', _date_text(self.env, row['date_from'])) if count == 1 else
                           _('%(count)s people move from another week on %(day)s.', count=count, day=_date_text(self.env, row['date_from'])))
                ticks.append(dict(code='move%s' % i, message=message))
        return ticks

    def undo_issue(self, company, snapshot):
        for change in snapshot.get('changes', []):
            row, data = change['row'], change['data']
            if self.env['hr.shift.planning'].sudo().search_count([
                    ('company_id', '=', company.id), ('pb_pattern_id', '=', row['week_id']),
                    ('employee_id', 'in', [c['employee_id'] for c in data['created']]),
                    ('date', '>=', row['date_from']), ('state', 'in', ['published', 'completed'])], limit=1):
                return _('Shifts from this week have been published. Change them in Schedule.')
            members = {m['id'] for m in data['created'] + data['ended']}
            if members and len(self.env['pb.shift.pattern.member'].sudo().browse(list(members)).exists()) != len(members):
                return _('The rotation changed after this assignment. Check the people on the working week before changing it.')
            teams = {d['team_id']: d['pattern_id'] for d in data['deleted']}
            found = self.env['pb.shift.pattern.team'].sudo().search([
                ('company_id', '=', company.id), ('pattern_id.active', '=', True), ('id', 'in', list(teams))])
            if {t.id: t.pattern_id.id for t in found} != teams:
                return _('The earlier teams changed. Check the working weeks first.')
        return False

    def undo_confirmation(self, snapshot, company):
        if any(c['data']['ended'] or c['data']['deleted'] for c in snapshot['changes']):
            return [dict(code='restore', message=_('This puts people back on their earlier weeks. Draft shifts stay as they are.'))]
        return [dict(code='drafts', message=_('This removes the assignment. Draft shifts stay as they are.'))]

    def _restore_people(self, studio, data):
        studio._undo_assign(data)

    def _description(self, row, options):
        week = options['weeks'].get(row['week_id'], {})
        start = (_('Repeats every %s days', week['days']) if week.get('days', 7) % 7 else
                 _('Week %s', row['start_week']))
        return ' · '.join([week.get('name') or _('Earlier week'), _date_text(self.env, row['date_from']), start, options['modes'][row['mode']]])

    def _prior(self, items, options):
        return ' · '.join(options['weeks'].get(m['week'], {}).get('name', _('Earlier rotation'))
                          for m in items) or _('No working week')

    def _previous(self, company, state, options):
        employees = self._employees(company, [('id', 'in', [int(i) for i in state])])
        return [(e.name, self._prior(state[str(e.id)], options)) for e in employees]


class LateGroups(EmployeeRows):
    name = 'late_groups'
    sensitivity = 'pay'
    kind = 'late'
    columns = ('group',)

    def later(self, company):
        if self.model in self.env:
            studio = self.service(company)
            policy = studio._single_policy()
            if policy and policy.state == 'active':
                worker = studio._bands_to_lines(policy.band_ids.filtered(lambda b: b.category == 'worker'))
                manager = studio._bands_to_lines(policy.band_ids.filtered(lambda b: b.category == 'manager'))
                if worker != manager:
                    return super().later(company)
        return _later(_('We will ask about groups when workers and managers have different late rules.'))

    def choices(self, company):
        return dict(super().choices(company), groups=dict(worker=_('Worker'), manager=_('Manager')))

    def _setting(self, row, options):
        if not isinstance(row.get('group'), str) or row['group'] not in options['groups']:
            raise UserError(_('Late group — choose Worker or Manager.'))
        return dict(group=row['group'])

    def _state(self, company, employees):
        return {str(e.id): dict(group=e.pb_attendance_category or False,
                                policy=e.pb_attendance_policy_id.id or False) for e in employees}

    def _matches(self, company, row, state):
        return all(state[str(i)]['group'] == row['group'] and state[str(i)]['policy'] for i in row['employee_ids'])

    def _preview_people(self, studio, row):
        return studio.set_late_rule_preview(row['employee_ids'], row['group'])

    def _write_people(self, studio, row):
        return studio.set_late_rule(row['employee_ids'], row['group'])

    def confirmation(self, payload, company):
        previews = [self._preview(self.service(company), row) for row in payload['rows']]
        return self._now() if any(p['changed'] or p['policy_set'] for p in previews) else []

    def _now(self):
        return [dict(code='now', message=_('This takes effect as soon as you save the change.'))]

    def undo_confirmation(self, snapshot, company):
        return [dict(code='now', message=_('The earlier late groups will apply as soon as you undo this change.'))]

    def _restore_people(self, studio, data):
        studio._undo_late(data)

    def _description(self, row, options):
        return options['groups'][row['group']]

    def _prior(self, item, options):
        return options['groups'].get(item['group'], _('No late group'))

    def _previous(self, company, state, options):
        employees = self._employees(company, [('id', 'in', [int(i) for i in state])])
        return [(e.name, self._prior(state[str(e.id)], options)) for e in employees]
