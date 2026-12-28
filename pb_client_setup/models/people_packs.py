"""Company jobs, cost centres and limits on group figures."""
from odoo import _
from odoo.exceptions import UserError

from .company_packs import LocalAnswer, checked_text
from .packs import Pack, TimeChecks, _integer, _keys, _step, _text
from .roster_packs import _later
from .setting_adapters import approval_name, approval_person
from .time_packs import TimeAnswer, _row_error


def _normal(text):
    return ' '.join((text or '').split()).casefold()


def _one(records, field, text):
    matches = records.filtered(lambda record: _normal(record[field]) == _normal(text))
    if len(matches) > 1:
        raise UserError(_('More than one entry matches %(name)s. Check it in Job structure.', name=text))
    return matches


class PeopleTable(LocalAnswer, TimeAnswer, TimeChecks, Pack):
    fields = ('rows',)
    model = 'pb.org.structure'
    action = 'pb_org_structure.action_pb_org_jobs'
    ref = 'org'

    @property
    def label(self):
        return _('People › Settings › Job structure')

    def link(self):
        link = super().link()
        if self.name in ('job_levels', 'cost_centres'):
            link['context']['pb_focus'] = 'levels' if self.name == 'job_levels' else 'cost'
        return link

    def steps(self, payload):
        return [_step('rows', self.question.name, self.name, self.choices(self.env.company))]

    def example(self, payload, company, inputs):
        return _text(self.lines(payload, company))

    def blocked(self, company, payload=None):
        return super().blocked(company, payload) or (self.later(company) or {}).get('admin', False)

    def _records(self, model, company, *, shared=False, archived=False):
        return self.env[model].sudo().with_context(active_test=not archived).search([
            ('company_id', 'in', [company.id, False] if shared else company.ids)])

    def draft(self, value):
        value = super().draft(value)
        rows = value.get('rows', [])
        if not isinstance(rows, list):
            raise UserError(_('Add at least one row.'))
        for i, row in enumerate(rows):
            _keys(row, self.columns)
            for key, item in row.items():
                if type(item) not in (str, bool, int) or (isinstance(item, str) and ('\x00' in item or len(item) > 12000)):
                    raise _row_error(i, key, _('Check the answer and try again.'))
        return value

    def clean(self, payload):
        _keys(payload, self.fields)
        rows = payload.get('rows')
        if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
            raise UserError(_('Add at least one row.'))
        reason = self.blocked(self.env.company)
        if reason:
            raise UserError(reason)
        options = self.choices(self.env.company)
        result = []
        for index, raw in enumerate(rows):
            try:
                _keys(raw, self.columns)
                row = self._clean(raw, options, result)
                self._lookup(self.env.company, row)
            except UserError as exc:
                raise _row_error(index, getattr(exc, 'column', self.columns[0]), exc) from None
            result.append(row)
        return dict(rows=result)

    def _refuse(self, column, message):
        error = UserError(message)
        error.column = column
        raise error

    def _text_cell(self, raw, key, label, limit=256):
        try:
            return checked_text(raw.get(key), label, limit)
        except UserError as exc:
            self._refuse(key, str(exc))

    def hidden(self, company, payload):
        return [self._lookup(company, row) for row in payload['rows']]

    def _can_reuse(self, company, record):
        # Only undo of this very question can authorise bringing an archive back.
        if record.id in getattr(self, '_just_archived', ()):
            return True
        history = self.env['pb.cs.requirement'].sudo().search([
            ('answer_id.plan_id.company_id', '=', company.id),
            ('answer_id.question_id', '=', self.question.id), ('decision', '=', False),
            ('problem', '=', 'This change was undone.')])
        return any(record.id in (r.before or {}).get('archived', []) for r in history)

    def current(self, company, payload=None):
        if self.model not in self.env or not payload:
            return None
        return dict(rows=[state['value'] for state in self.hidden(company, payload)])

    def target_ids(self, company, payload):
        return [state['id'] for state in self.hidden(company, payload) if state['id']]

    def same_target(self, company, saved, records):
        return self.target_ids(company, saved) == records

    def _save_reviewed(self, value, snapshot):
        company = self.env.company
        self._check_confirmations(value)
        old = self.hidden(company, value)
        if snapshot is not None and old != snapshot['hidden']:
            raise UserError(_('The settings changed. Check the rows again.'))
        service = self.service(company)
        for row, state in zip(value['rows'], old):
            if row != state['value']:
                self._put(service, row, state)
        return self.target_ids(company, value)

    def undo_confirmation(self, snapshot, company):
        return []

    def restore_snapshot(self, company, saved, records, snapshot):
        for warning in self.undo_confirmation(snapshot, company):
            if warning['code'] not in self.confirmations:
                raise UserError(warning['message'])
        old, now = snapshot['hidden'], snapshot['saved_hidden']
        self._restore(self.service(company), old, now)
        self._just_archived = sorted({b['id'] for a, b in zip(old, now) if not a['id'] and b['id']})
        if self.hidden(company, saved) != old:
            raise UserError(_('The earlier value could not be restored. Nothing was changed.'))
        return self._just_archived


class JobLevels(PeopleTable):
    name = 'job_levels'
    columns = ('job', 'level')

    def choices(self, company):
        if self.model not in self.env:
            return {}
        levels = self._records('pb.job.level', company, shared=True)
        return dict(jobs=self._records('hr.job', company).mapped('name'),
                    levels=[dict(name=level.name, fixed=not level.company_id) for level in levels])

    def _clean(self, raw, options, result):
        job = self._text_cell(raw, 'job', _('Job title'), 128)
        level = self._text_cell(raw, 'level', _('Level'))
        if any(_normal(r['job']) == _normal(job) for r in result):
            self._refuse('job', _('List each job once.'))
        for prior in result:
            if _normal(prior['level']) == _normal(level):
                level = prior['level']
        return dict(job=next((j for j in options['jobs'] if _normal(j) == _normal(job)), job),
                    level=next((v['name'] for v in options['levels'] if _normal(v['name']) == _normal(level)), level))

    def _level(self, company, name):
        return _one(self._records('pb.job.level', company, shared=True), 'name', name)

    def _lookup(self, company, row):
        job = _one(self._records('hr.job', company, archived=True), 'name', row['job'])
        if job and not job.active:
            if not self._can_reuse(company, job):
                self._refuse('job', _('Bring back %(name)s in Job structure first.', name=job.name))
            job = job.browse()
        current = job.pb_level_id
        if current.company_id and current.company_id != company:
            self._refuse('level', _('Choose a level of this company.'))
        try:
            level = self._level(company, row['level'])
        except UserError as exc:
            self._refuse('level', str(exc))
        if current and not current.active:
            self._refuse('level', _('Choose a level of this company.'))
        return dict(id=job.id, prior=current.id, level=level.id, shared=bool(level and not level.company_id),
                    description=level.description or '', sequence=level.sequence or 0,
                    value=dict(job=job.name or row['job'], level=current.name or ''))

    def _put(self, service, row, state):
        company = service.env.company
        level = self._level(company, row['level'])
        if not level:
            service.save_level(dict(name=row['level'], company_id=company.id))
            level = self._level(company, row['level'])
            if not level or level.company_id != company:
                raise UserError(_('Choose a level of this company.'))
        if state['id']:
            service.save_job(state['id'], dict(level_id=level.id))
        else:
            archived = _one(self._records('hr.job', company, archived=True), 'name', row['job'])
            if archived and not archived.active and self._can_reuse(company, archived):
                service.set_job_active(archived.id, True)
                service.save_job(archived.id, dict(level_id=level.id))
            else:
                service.add_job(dict(name=row['job'], level_id=level.id))

    def _restore(self, service, old, now):
        levels = set()
        for prior, current in zip(old, now):
            if not prior['id']:
                service.save_job(current['id'], dict(level_id=False))
                service.set_job_active(current['id'], False)
            elif prior['prior'] != current['prior']:
                service.save_job(current['id'], dict(level_id=prior['prior']))
            if not prior['level'] and not current['shared']:
                levels.add(current['level'])
        for ident in sorted(levels):
            service.archive_level(ident)

    def lines(self, payload, company):
        return [(r['job'], r['level'] or _('Not set yet')) for r in payload['rows']]


class CostCentres(PeopleTable):
    name = 'cost_centres'
    columns = ('code', 'name', 'team')

    def later(self, company):
        if self.model in self.env and not self._records('hr.department', company):
            return _later(_('Add a team before choosing its cost centre.'))
        return False

    def choices(self, company):
        if self.model not in self.env:
            return {}
        return dict(teams={d.id: d.complete_name for d in self._records('hr.department', company)},
                    centres={c.code: c.name for c in self._records('pb.cost.centre', company)})

    def _clean(self, raw, options, result):
        code = self._text_cell(raw, 'code', _('Code'))
        name = self._text_cell(raw, 'name', _('Name'))
        try:
            team = _integer(raw.get('team'), _('Choose a team in this company.'))
        except UserError as exc:
            self._refuse('team', str(exc))
        if team not in options['teams'] or any(r['team'] == team for r in result):
            self._refuse('team', _('Choose each team in this company only once.'))
        code = next((c for c in options['centres'] if _normal(c) == _normal(code)), code)
        for other in result:
            if _normal(other['code']) == _normal(code):
                if other['name'] != name:
                    self._refuse('name', _('Use the same name for each cost centre code.'))
                code = other['code']
            elif {_normal(code), _normal(name)} & {_normal(other['name']), _normal(other['code'])}:
                self._refuse('code', _('Choose a different cost centre name or code.'))
        return dict(code=code, name=name, team=team)

    def _lookup(self, company, row):
        team = self.env['hr.department'].sudo().browse(row['team']).exists()
        if not team or team.company_id != company or not team.active:
            self._refuse('team', _('Choose a team in this company.'))
        centres = self._records('pb.cost.centre', company, archived=True)
        centre = _one(centres, 'code', row['code'])
        if centre and not centre.active:
            if not self._can_reuse(company, centre) or centre.name != row['name']:
                self._refuse('code', _('Bring back %(name)s in Job structure first.', name=centre.name))
            centres -= centre
            centre = centre.browse()
        if centre and centre.name != row['name']:
            self._refuse('name', _('Use the existing name, %(name)s, for this code.', name=centre.name))
        keys = {_normal(row['code']), _normal(row['name'])}
        if any(keys & {_normal(c.name), _normal(c.code)} for c in centres - centre):
            self._refuse('code', _('Choose a different cost centre name or code.'))
        previous = team.pb_cost_centre_id
        if previous and (previous.company_id != company or not previous.active):
            self._refuse('team', _('Choose a team in this company.'))
        links = [[c.id, c.pb_cost_centre_id.id] for c in self._contracts(company, row).sorted('id')]
        teams = self.env['hr.department'].sudo().with_context(active_test=False).search([
            ('company_id', '=', company.id), ('pb_cost_centre_id', '=', centre.id)]) if centre else None
        return dict(id=centre.id, link=previous.id, note=centre.note or '', contracts=links,
                    teams=sorted(teams.ids) if teams else [],
                    value=dict(code=previous.code or '', name=previous.name or '', team=team.id))

    def _contracts(self, company, row):
        keys = {_normal(row['code']), _normal(row['name'])}
        return self.env['hr.contract'].sudo().with_context(active_test=False).search([
            ('company_id', '=', company.id), ('costcenter', '!=', False)
        ]).filtered(lambda c: _normal(c.costcenter) in keys)

    def confirmation(self, payload, company):
        warnings = []
        seen = set()
        for row, state in zip(payload['rows'], self.hidden(company, payload)):
            if state['id'] or row['code'] in seen:
                continue
            seen.add(row['code'])
            count = len(state['contracts'])
            if count:
                warnings.append(dict(code='contracts-%s-%s' % (row['team'], count),
                                     message=_('%(code)s — %(n)s contracts will be linked to this cost centre.',
                                               code=row['code'], n=count)))
        return warnings

    def _put(self, service, row, state):
        company = service.env.company
        centre = _one(self._records('pb.cost.centre', company), 'code', row['code'])
        if not centre:
            archived = _one(self._records('pb.cost.centre', company, archived=True), 'code', row['code'])
            if archived and not archived.active and self._can_reuse(company, archived):
                service.set_cost_centre_active(archived.id, True)
            else:
                service.save_cost_centre(dict(company_id=company.id, code=row['code'], name=row['name']))
            centre = _one(self._records('pb.cost.centre', company), 'code', row['code'])
            if not centre or any(c.pb_cost_centre_id != centre for c in self._contracts(company, row)):
                raise UserError(_('The saved rows did not match. Nothing was changed.'))
        service.set_team_cost_centre(row['team'], centre.id)

    def _restore(self, service, old, now):
        created = set()
        for prior, current in zip(old, now):
            if prior['link'] != current['link']:
                service.set_team_cost_centre(prior['value']['team'], prior['link'])
            if not prior['id']:
                created.add(current['id'])
        for ident in sorted(created):
            service.set_cost_centre_active(ident, False)

    def lines(self, payload, company):
        teams = self.choices(company).get('teams', {})
        return [(teams.get(r['team'], _('Earlier department')),
                 ' · '.join(filter(None, [r['code'], r['name']])) or _('Not set yet')) for r in payload['rows']]


class PeopleScope(PeopleTable):
    name = 'people_scope'
    model = 'pb.group.room'
    action = 'pb_group.action_pb_group'
    ref = 'group'
    columns = ('person', 'kind', 'ref')

    @property
    def label(self):
        return _('Group › Who sees what')

    def can_open(self, company, payload=None):
        return super().can_open(company) and self.service(company)._can_write()

    def client_steps(self, payload):
        steps = self.steps(payload)
        # Keep the original match until the client edits the name. Do not
        # send a directory of staff or silently rematch two identical names.
        names = {}
        for row in payload.get('rows', []):
            person = row.get('person')
            if type(person) is int and 0 < person <= 2147483647:
                names[person] = approval_name(self.env, self.env.company, person)
        steps[0]['choices']['names'] = names
        return steps

    def _divisions(self, company):
        return self.env['pb.division.link'].sudo().search([
            ('company_id', '=', company.id), ('active', '=', True)]).division_id.filtered('active')

    def later(self, company):
        if self.model in self.env and not self._peer_companies(company) and not self._divisions(company):
            return _later(_('Add another company or a division before limiting who sees figures.'))
        return False

    def choices(self, company):
        if self.model not in self.env:
            return {}
        return dict(kinds={v['key']: v['label'] for v in self.service(company)._visibility_kinds()},
                    company={company.id: company.name},
                    country={company.country_id.id: company.country_id.name} if company.country_id else {},
                    division={d.id: d.name for d in self._divisions(company)})

    def _clean(self, raw, options, result):
        try:
            person = approval_person(self.env, self.env.company, raw.get('person'))
        except UserError:
            self._refuse('person', _('Enter the full name or email of someone with a staff sign-in in this company.'))
        if any(r['person'] == person for r in result):
            self._refuse('person', _('List each person once.'))
        kind = raw.get('kind')
        if not isinstance(kind, str) or kind not in options['kinds']:
            self._refuse('kind', _('Choose which figures this person can see.'))
        ref = raw.get('ref')
        if kind == 'all':
            if ref is not None and ref is not False:
                self._refuse('ref', _('Choose which figures this person can see.'))
            ref = False
        else:
            try:
                ref = _integer(ref, _('Choose which figures this person can see.'))
            except UserError as exc:
                self._refuse('ref', str(exc))
            if ref not in options.get(kind, {}):
                self._refuse('ref', _('Choose which figures this person can see.'))
        return dict(person=person, kind=kind, ref=ref)

    def _lookup(self, company, row):
        uid = row['person']
        visibility = self.env['pb.group.visibility'].sudo()
        record = visibility.search([('user_id', '=', uid)], limit=1)
        kind = record.kind or 'all'
        ref = record[kind + '_id'].id if kind != 'all' else False
        value = dict(person=uid, kind=kind, ref=ref)
        account = self.env['res.users'].sudo().browse(uid).exists()
        scope = visibility.scope_for(account)
        return dict(id=record.id, value=value, note=record.note or '',
                    eligible=bool(account.active and not account.share and company in account.company_ids),
                    entitled=sorted(account.company_ids.ids), visible=sorted(scope['company_ids']),
                    departments=sorted(scope['department_ids']))

    def _narrower(self, company, row, prior):
        old = prior['value']
        if old == row:
            return True
        if row['kind'] == 'all':
            return False
        if old['kind'] == 'all':
            return True
        if old['kind'] == 'division':
            return False
        if old['kind'] == 'company' and old['ref'] != company.id:
            return False
        if old['kind'] == 'country' and old['ref'] != company.country_id.id:
            return False
        if row['kind'] == 'company':
            return old['kind'] == 'country'
        if row['kind'] != 'division':
            return False
        companies = self.env['pb.division.link'].sudo().search([
            ('division_id', '=', row['ref'])]).company_id
        return all(c == company if old['kind'] == 'company' else c.country_id == company.country_id
                   for c in companies if c.id in prior['entitled'])

    def blocked(self, company, payload=None):
        reason = super().blocked(company, payload)
        if reason or not payload:
            return reason
        for row, prior in zip(payload['rows'], self.hidden(company, payload)):
            if not prior['eligible'] or not self._narrower(company, row, prior):
                return _('This would give %(name)s more access. Keep their current limit.',
                         name=approval_name(self.env, company, row['person']))
        return False

    def confirmation(self, payload, company):
        return [dict(code='scope-%s' % row['person'],
                     message=_('%(name)s will see fewer figures.', name=approval_name(self.env, company, row['person'])))
                for row, prior in zip(payload['rows'], self.hidden(company, payload)) if row != prior['value']]

    def _put(self, service, row, state):
        service.set_visibility(row['person'], row['kind'], row['ref'], state['note'])
        actual = self._lookup(service.env.company, row)
        if set(actual['visible']) - set(state['visible']):
            raise UserError(_('The saved rows did not match. Nothing was changed.'))

    def _restore(self, service, old, now):
        for prior, current in zip(old, now):
            if prior != current:
                row = prior['value']
                service.set_visibility(row['person'], row['kind'] if prior['id'] else '', row['ref'], prior['note'])

    def lines(self, payload, company):
        options = self.choices(company)
        result = []
        for row in payload['rows']:
            kind = row['kind']
            text = options.get(kind, {}).get(row['ref']) or options.get('kinds', {}).get(kind)
            result.append((approval_name(self.env, company, row['person']), text or _('Not set yet')))
        return result
