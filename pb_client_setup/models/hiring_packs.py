"""Hiring tables. Resolve every row again within the company before calling the hiring board."""
from odoo import _
from odoo.exceptions import UserError

from .packs import _integer, _keys, _step
from .setting_adapters import approval_name, approval_person
from .setup_packs import Hiring, _day, _tick


class HiringRows(Hiring):
    fields = ('rows',)

    def steps(self, payload):
        return [_step('rows', self.question.name, self.name, self.choices(self.env.company))]

    def _answered(self, key, payload):
        return not self.validate(payload)

    def rows(self, payload):
        self.draft(payload)
        rows = payload.get('rows')
        if not isinstance(rows, list) or not 1 <= len(rows) <= 250:
            raise UserError(_('Add a row and try again.'))
        return rows

    def read_answer(self, value):
        if not isinstance(value, dict) or not isinstance(value.get('rows', []), list):
            return {}
        if any(not isinstance(row, dict) or '0' in row for row in value.get('rows') or []):
            return {}
        return super().read_answer(value)

    def client_partial_lines(self, payload):
        return [('', self.question.name)] if self.validate(payload) else self.lines(self.clean(payload), self.env.company)

    def restore_snapshot(self, company, saved, records, snapshot):
        self._check_confirmations(snapshot['value'])
        self.restore_rows(company, snapshot['value'], saved)
        self.verify(company, snapshot['value'], saved)


class CountryPeople(HiringRows):
    name = 'hiring_people'
    ref = 'hiring/hiring_rules'
    people = {'recruiter': 'recruiter_id', 'lead': 'ta_lead_id', 'standin': 'cover_hr_fallback_id'}

    def choices(self, company):
        countries = self.env['res.country'].search([])
        return dict(countries={str(c.id): c.name for c in countries}, fallback=_('All other countries'),
                    recruiter=_('Recruiter'), lead=_('Talent lead'), standin=_('Stand-in'),
                    start=_('First day away'), end=_('Last day away'))

    def client_steps(self, payload):
        steps = self.steps(payload)
        if self.available():
            choices = steps[0]['choices']
            choices['inactive'] = [cid for cid, rule in self.rules(self.env.company, None).items() if not rule.active]
            choices['names'] = {r[k]: approval_name(self.env, self.env.company, r[k])
                                for r in payload.get('rows', []) if isinstance(r, dict)
                                for k in self.people if type(r.get(k)) is int and 0 < r[k] <= 2147483647}
        return steps

    def clean(self, payload):
        result, seen = [], set()
        for row in self.rows(payload):
            _keys(row, (*self.people, 'country', 'start', 'end'))
            country = row.get('country')
            if country is not False:
                country = _integer(country, _('Choose one country listed in Settings.'))
                if not self.env['res.country'].browse(country).exists():
                    raise UserError(_('Choose one country listed in Settings.'))
            if country in seen:
                raise UserError(_('Use one row per country.'))
            seen.add(country)
            people = {key: approval_person(self.env, self.env.company, row.get(key))
                      if key == 'recruiter' or row.get(key) else False for key in self.people}
            start, end = [(_day(row[k]) if row.get(k) else '') for k in ('start', 'end')]
            if bool(start) != bool(end) or start > end or (start and not people['standin']):
                raise UserError(_('Choose a stand-in and check both dates.'))
            result.append(dict(people, country=country, start=start, end=end))
        return dict(rows=result)

    def rules(self, company, payload):
        domain = [('company_id', '=', company.id)]
        if payload is not None:
            domain.append(('country_id', 'in', [r['country'] for r in payload['rows']]))
        rules = self.env['pb.hiring.country.rule'].with_context(active_test=False).search(domain)
        return {r.country_id.id or False: r for r in rules}

    def read(self, company, payload):
        rules = self.rules(company, payload)
        rows = []
        scope = payload['rows'] if payload is not None else [dict(country=cid) for cid in rules]
        for row in scope:
            cid = row['country']
            rule = rules.get(cid)
            if not rule:
                rows.append(dict(country=cid, missing=True))
                continue
            values = {key: rule[field].id or False for key, field in self.people.items()}
            values.update(country=cid, start=str(rule.ta_absent_from or ''), end=str(rule.ta_absent_until or ''))
            if not rule.active:
                values['inactive'] = True
            rows.append(values)
        return dict(rows=rows)

    def lines(self, payload, company):
        opts = self.choices(company)
        lines = []
        for row in payload['rows']:
            country = opts['countries'].get(str(row['country']), opts['fallback'])
            details = [opts[k] + ' · ' + approval_name(self.env, company, row[k]) for k in self.people if row.get(k)]
            if row.get('start'):
                details.append(row['start'] + ' – ' + row['end'])
            if row.get('inactive'):
                details.insert(0, _('Switched off'))
            lines.append((country, ' · '.join(details) or _('Not set yet')))
        return lines

    def effects(self, payload, company):
        ticks = [_tick('roles', _('New roles go to this recruiter. Open roles keep their recruiter.'))]
        if any(not r.active for r in self.rules(company, payload).values()):
            ticks.append(_tick('restore', _('Bring the switched-off countries back.')))
        return ticks

    def target_ids(self, company, payload):
        return sorted(rule.id for rule in self.rules(company, payload).values())

    def hidden(self, company, payload):
        rules = self.rules(company, payload)
        # A new role may already have inherited this recruiter. Include every
        # country for a fallback rule, even when the role is no longer open.
        roles = self.env['pb.hiring.requisition'].with_context(active_test=False).search([
            ('company_id', '=', company.id), ('recruiter_id', 'in', [r.recruiter_id.id for r in rules.values()])])
        return dict(rules=[[r.id, str(r.write_date)] for r in sorted(rules.values(), key=lambda r: r.id)],
                    roles=sorted(r.id for r in roles if False in rules or r.country_id.id in rules))

    def write_values(self, payload):
        rules = self.rules(self.env.company, payload)
        for row in payload['rows']:
            cid = row['country']
            rule = rules.get(cid)
            if row.get('missing'):
                if rule:
                    self.act('country_remove', id=rule.id)
                continue
            if rule:
                ident = rule.id
                if not rule.active:
                    self.act('country_restore', id=ident)
            else:
                ident = self.act('country_add', country_id=cid, fallback=not cid, recruiter_id=row['recruiter'])['id']
            for key in self.people:
                self.act('country_save', id=ident, field=key, value=row[key])
            self.act('country_save', id=ident, field='away', value={'from': row['start'], 'until': row['end']})
            if row.get('inactive'):
                self.act('country_remove', id=ident)

    def issue(self, company, payload):
        for row in (payload or {}).get('rows', []):
            for key in self.people:
                if row.get(key):
                    approval_person(self.env, company, row[key])
        return False

    def restore_rows(self, company, before, saved):
        self.issue(company, before)
        self.write_values(before)

    def verify(self, company, expected, scope):
        if any(row.get('missing') for row in expected['rows']):
            # Undo archives newly added countries. Existing inactive rows must
            # also recover their exact earlier people and dates.
            actual = self.current(company, scope)
            for old, now in zip(expected['rows'], actual['rows']):
                if old.get('missing') and now.get('inactive') and old['country'] == now['country']:
                    now.clear()
                    now.update(old)
            if actual == expected:
                return actual
        return super().verify(company, expected, scope)


class JoiningList(HiringRows):
    name = 'joining_list'

    def templates(self, company):
        return self.env['pb.hiring.prejoin.template'].with_context(active_test=False).search([
            ('company_id', '=', company.id)], order='sequence, id')

    def choices(self, company):
        if not self.available():
            return {}
        from odoo.addons.pb_hiring.models.hiring_common import PREJOIN_KINDS, PREJOIN_OWNERS
        return dict(kinds={key: self.env._(label) for key, label in PREJOIN_KINDS},
                    owners={key: self.env._(label) for key, label in PREJOIN_OWNERS}, min=-120, max=30)

    def prefill(self, company):
        if self.available():
            return self.read(company, None)
        return {}

    def clean(self, payload):
        if not self.available():
            raise UserError(_('This setting is not available. Ask your administrator to set it up first.'))
        rows = self.rows(payload)
        existing = {t.id: t.kind for t in self.templates(self.env.company) if t.active}
        specs = self.choices(self.env.company)
        result, seen = [], set()
        for row in rows:
            _keys(row, ('id', 'kind', 'owner', 'title', 'days'))
            ident = row.get('id', False)
            if ident is not False and (type(ident) is not int or ident in seen or existing.get(ident) != row.get('kind')):
                raise UserError(_('Check the joining list and try again.'))
            seen.add(ident)
            title = row.get('title')
            if (not isinstance(title, str) or not 1 <= len(title.strip()) <= 200 or '\x00' in title
                    or str(row.get('kind')) not in specs['kinds'] or str(row.get('owner')) not in specs['owners']):
                raise UserError(_('Check the joining list and try again.'))
            days = row.get('days')
            if isinstance(days, str) and len(days) <= 4 and days.removeprefix('-').isascii() and days.removeprefix('-').isdigit():
                days = int(days)
            if type(days) is not int or not -120 <= days <= 30:
                raise UserError(_('Choose from 120 days before joining to 30 days after.'))
            result.append(dict(row, title=title.strip(), days=days, id=ident))
        return dict(rows=result)

    def read(self, company, payload):
        return dict(rows=[dict(id=t.id, kind=t.kind, owner=t.owner, title=t.title, days=t.due_offset_days)
                          for t in self.templates(company) if t.active])

    def lines(self, payload, company):
        choices = self.choices(company)
        return [(r['title'], ' · '.join((choices['kinds'][r['kind']], choices['owners'][r['owner']],
                                         _('%(count)s days from joining', count=r['days']))))
                for r in payload['rows']] or [('', _('Not set yet'))]

    def effects(self, payload, company):
        ticks = [_tick('join', _('New signed offers use this list. New joiners may get messages about their tasks.'))]
        keep = {r['id'] for r in payload['rows']}
        removed = [r.title for r in self.templates(company) if r.active and r.id not in keep]
        if removed:
            ticks.append(_tick('remove', _('Take these tasks off the list for future offers. %(tasks)s',
                                            tasks=', '.join(removed))))
        return ticks

    def hidden(self, company, payload):
        return dict(rows=[[r.id, r.active, r.sequence, str(r.write_date)] for r in self.templates(company)])

    def target_ids(self, company, payload):
        return self.templates(company).filtered('active').ids

    def write_values(self, payload):
        existing = {r.id: r for r in self.templates(self.env.company)}
        ids = []
        for row in payload['rows']:
            ident = row['id']
            if ident:
                if ident not in existing or existing[ident].kind != row['kind']:
                    raise UserError(_('Check the joining list and try again.'))
                if not existing[ident].active:
                    self.act('prejoin_tpl_restore', id=ident)
            else:
                ident = self.act('prejoin_tpl_add', kind=row['kind'], title=row['title'])['id']
            self.act('prejoin_tpl_save', id=ident, title=row['title'], days=row['days'], owner=row['owner'])
            ids.append(ident)
        for ident, record in existing.items():
            if record.active and ident not in ids:
                self.act('prejoin_tpl_remove', id=ident)
        self.act('prejoin_tpl_reorder', ids=ids)
        self.written_ids = ids

    def verify(self, company, expected, scope):
        rows = [dict(r, id=r['id'] or ident) for r, ident in zip(expected['rows'], self.written_ids, strict=True)]
        return super().verify(company, dict(rows=rows), scope)

    def restore_rows(self, company, before, saved):
        self.write_values(before)
