"""Hiring tables. Resolve every row again within the company before calling the hiring board."""
from odoo import _
from odoo.exceptions import UserError

from .packs import _integer, _keys, _step
from .setting_adapters import approval_name, approval_person
from .setup_packs import Hiring, _day, _tick
from .time_packs import _date_text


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
    sensitivity = 'access'
    ref = 'hiring/hiring_rules'
    people = {'recruiter': 'recruiter_id', 'lead': 'ta_lead_id', 'standin': 'cover_hr_fallback_id'}

    def choices(self, company):
        countries = self.env['res.country'].search([])
        return dict(countries={str(c.id): c.name for c in countries}, fallback=_('All other countries'),
                    recruiter=_('Recruiter'), lead=_('Talent lead'), standin=_('Stand-in for the talent lead'),
                    start=_("Talent lead's first day away"), end=_("Talent lead's last day away"),
                    remove=_('Remove'))

    def client_steps(self, payload):
        steps = self.steps(payload)
        if self.available():
            choices = steps[0]['choices']
            active = {str(cid) for cid, rule in self.rules(self.env.company, None).items() if rule.active}
            countries = choices['countries']
            choices['countries'] = {cid: name for cid, name in countries.items() if cid in active}
            choices['add_country'] = _('Add a country')
            # The picker must not distinguish paused countries from new ones.
            choices['available'] = {cid: name for cid, name in countries.items() if cid not in active}
            choices['names'] = {r[k]: approval_name(self.env, self.env.company, r[k])
                                for r in payload.get('rows', []) if isinstance(r, dict)
                                for k in self.people if type(r.get(k)) is int and 0 < r[k] <= 2147483647}
        return steps

    @staticmethod
    def _incomplete_cover(row):
        # Explicit removals are separate instructions. Only a new cover
        # arrangement needs all three boxes, even if settings have old dates.
        if row.get('start') == row.get('end') == 'remove':
            return False  # A new stand-in can take over without a scheduled absence.
        supplied = [bool(row.get(k)) and row[k] != 'remove' for k in ('standin', 'start', 'end')]
        return any(supplied) and not all(supplied)

    def invalid_review(self, company, value):
        rows = value.get('rows') if isinstance(value, dict) else None
        if isinstance(rows, list) and any(isinstance(r, dict) and self._incomplete_cover(r) for r in rows):
            return dict(reason=_("Give both of the talent lead's away dates and the stand-in."), link=self.link())
        return False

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
            if self._incomplete_cover(row):
                raise UserError(_("Give both of the talent lead's away dates and the stand-in."))
            people = {'recruiter': approval_person(self.env, self.env.company, row.get('recruiter'))}
            for key in ('lead', 'standin'):
                person = row.get(key)
                people[key] = ('remove' if person == 'remove' else
                               approval_person(self.env, self.env.company, person) if person else False)
            start, end = [row.get(k) or '' for k in ('start', 'end')]
            if 'remove' in (start, end) or people['standin'] == 'remove':
                if any(day and day != 'remove' for day in (start, end)):
                    raise UserError(_("Give both of the talent lead's away dates and the stand-in."))
                start = end = 'remove'
            else:
                start, end = [_day(day) if day else '' for day in (start, end)]
                if start and end and start > end:
                    raise UserError(_("Give both of the talent lead's away dates and the stand-in."))
            result.append(dict(people, country=country, start=start, end=end))
        return dict(rows=result)

    def review_payload(self, company, value, reviewed=None):
        payload = self.from_answer(value)
        for row, before in zip(payload['rows'], self.current(company, payload)['rows']):
            for key in ('lead', 'standin', 'start', 'end'):
                empty = '' if key in ('start', 'end') else False
                row[key] = empty if row[key] == 'remove' else row[key] or before.get(key, empty)
            if bool(row['start']) != bool(row['end']) or row['start'] > row['end'] or (
                    row['start'] and not row['standin']):
                raise UserError(_("Give both of the talent lead's away dates and the stand-in."))
        return payload

    def _clean_for_save(self, payload):
        # Direct callers must also resolve blanks. The review passes the
        # original keep/remove instructions, never an ambiguous empty value.
        return self.review_payload(self.env.company, payload)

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
            details = [opts[k] + ' · ' + (opts['remove'] if row[k] == 'remove' else self.person_name(company, row[k]))
                       for k in self.people if row.get(k)]
            if row.get('start') == 'remove':
                details.append(_("Remove the talent lead's away dates"))
            elif row.get('start') or row.get('end'):
                for key in ('start', 'end'):
                    if row.get(key):
                        details.append(opts[key] + ' · ' + _date_text(self.env, row[key]))
            if row.get('inactive'):
                details.insert(0, _('Switched off'))
            lines.append((country, ' · '.join(details) or _('Not set yet')))
        return lines

    def extra_lines(self, company, payload, snapshot=None):
        opts = self.choices(company)
        lines = []
        previous = snapshot.get('value') if snapshot else self.current(company, payload)
        for row, before in zip(payload['rows'], (previous or {}).get('rows', [])):
            country = opts['countries'].get(str(row['country']), opts['fallback'])
            for key in ('lead', 'standin', 'start', 'end'):
                if before.get(key) and not row.get(key):
                    lines.append((country, opts[key] + ' · ' + opts['remove']))
        return lines

    def effects(self, payload, company):
        ticks = [_tick('roles', _('This recruiter can open and edit new roles, including confidential roles, and read their offers. Open roles keep their recruiter.'))]
        if any(r.get('standin') and r.get('start') for r in payload['rows']):
            ticks.append(_tick('cover', _('The stand-in approves cover requests while the talent lead is away.')))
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
    sensitivity = 'everyday'
    fields = ('rows', 'lang')

    def match_equal(self, current, reviewed):
        # The order of a joining checklist is part of the setting.
        return self.equal(current, reviewed)

    def templates(self, company, lang=None):
        return self.env['pb.hiring.prejoin.template'].with_context(active_test=False, lang=lang or self.env.lang).search([
            ('company_id', '=', company.id)], order='sequence, id')

    def choices(self, company):
        if not self.available():
            return {}
        from odoo.addons.pb_hiring.models.hiring_common import PREJOIN_KINDS, PREJOIN_OWNERS
        return dict(kinds={key: self.env._(label) for key, label in PREJOIN_KINDS},
                    owners={key: self.env._(label) for key, label in PREJOIN_OWNERS}, min=-120, max=30)

    def prefill(self, company):
        if self.available() and company == self.env.company:
            return self.read(company, None)
        return {}

    def clean(self, payload):
        if not self.available():
            raise UserError(_('This setting is not available. Ask your administrator to set it up first.'))
        rows = self.rows(payload)
        lang = payload.get('lang', self.env.lang)
        if not isinstance(lang, str) or lang not in dict(self.env['res.lang'].get_installed()):
            raise UserError(_('Check the joining list and try again.'))
        existing = {t.id: t.kind for t in self.templates(self.env.company, lang) if t.active}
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
                raise UserError(_('Days from the start date: enter a whole number from −120 to 30.'))
            result.append(dict(row, title=title.strip(), days=days, id=ident))
        return dict(rows=result, lang=lang)

    def review_payload(self, company, value, reviewed=None):
        payload = self.from_answer(value)
        # A client's saved answer can still have no id for a task added by
        # an earlier save. Reserve explicit ids before matching repeated titles.
        used = {r['id'] for r in payload['rows'] if r['id']}
        available = {}
        for task in self.templates(company, payload['lang']):
            if task.active and task.id not in used:
                available.setdefault((task.kind, task.title), []).append(task.id)
        for row in payload['rows']:
            matches = available.get((row['kind'], row['title']))
            if not row['id'] and matches:
                row['id'] = matches.pop(0)
        return payload

    def _clean_for_save(self, payload):
        return self.review_payload(self.env.company, payload)

    def read(self, company, payload):
        lang = (payload or {}).get('lang') or self.env.lang
        rows = [dict(id=t.id, kind=t.kind, owner=t.owner, title=t.title, days=t.due_offset_days)
                for t in self.templates(company, lang) if t.active]
        return dict(lang=lang, rows=rows)

    def _task_words(self, lang=None):
        env = self.env if not lang or lang == self.env.lang else self.env(context=dict(self.env.context, lang=lang))
        return {'{manager}': env._('the manager'), '{name}': env._('the new joiner')}

    def _standard_titles(self):
        # A language may have been installed after Hiring created these
        # translated fields. Localise the display only, never the stored row.
        if not self.available():
            return {}
        from odoo.addons.pb_hiring.models.joining_p6 import DEFAULT_PREJOIN
        from odoo.addons.pb_hiring.models.seed_translations import WORDS
        titles = {}
        for _, _, title, _, _ in DEFAULT_PREJOIN:
            variants = dict(zip(('vi_VN', 'id_ID'), WORDS.get(title, ())))
            for source in (title, *variants.values()):
                titles[source] = variants.get(self.env.lang, title)
        return titles

    def _task_title(self, title, lang=None, standard=None):
        if standard and title in standard:
            title, lang = standard[title], self.env.lang
        for token, words in self._task_words(lang).items():
            title = title.replace(token, words)
        return title

    def client_steps(self, payload):
        steps = super().client_steps(payload)
        steps[0]['choices'].update(taskWords=self._task_words(), taskTitles=self._standard_titles(),
                                   originalWords=self._task_words(payload.get('lang')))
        return steps

    def _timing(self, days):
        if days == -1:
            return self.env._('1 day before joining')
        if days < 0:
            return self.env._('%(count)s days before joining', count=-days)
        if days == 0:
            return self.env._('On the joining day')
        if days == 1:
            return self.env._('1 day after joining')
        return self.env._('%(count)s days after joining', count=days)

    def lines(self, payload, company):
        choices = self.choices(company)
        standard = self._standard_titles()
        return [(self._task_title(r['title'], payload.get('lang'), standard),
                 ' · '.join((choices['kinds'][r['kind']], choices['owners'][r['owner']], self._timing(r['days']))))
                for r in payload['rows']] or [('', _('Not set yet'))]

    def effects(self, payload, company):
        ticks = [_tick('join', _('New signed offers use this list. New joiners may get messages about their tasks.'))]
        keep = {r['id'] for r in payload['rows']}
        standard = self._standard_titles()
        removed = [self._task_title(r.title, payload.get('lang'), standard)
                   for r in self.templates(company, payload.get('lang')) if r.active and r.id not in keep]
        if removed:
            ticks.append(_tick('remove', _('Take these tasks off the list for future offers. %(tasks)s',
                                            tasks=', '.join(removed))))
        return ticks

    def hidden(self, company, payload):
        return dict(rows=[[r.id, r.active, r.sequence, str(r.write_date)] for r in self.templates(company)])

    def target_ids(self, company, payload):
        return self.templates(company).filtered('active').ids

    def write_values(self, payload):
        lang = payload.get('lang') or self.env.lang
        existing = {r.id: r for r in self.templates(self.env.company, lang)}
        ids = []
        for row in payload['rows']:
            ident = row['id']
            changes = dict(days=row['days'], owner=row['owner'])
            if ident:
                if ident not in existing or existing[ident].kind != row['kind']:
                    raise UserError(_('Check the joining list and try again.'))
                if not existing[ident].active:
                    self.act('prejoin_tpl_restore', id=ident)
                if existing[ident].title != row['title']:
                    changes['title'] = row['title']
            else:
                ident = self.act('prejoin_tpl_add', lang=lang, kind=row['kind'], title=row['title'])['id']
            self.act('prejoin_tpl_save', lang=lang, id=ident, **changes)
            ids.append(ident)
        for ident, record in existing.items():
            if record.active and ident not in ids:
                self.act('prejoin_tpl_remove', id=ident)
        self.act('prejoin_tpl_reorder', ids=ids)
        self.written_ids = ids

    def verify(self, company, expected, scope):
        rows = [dict(r, id=r['id'] or ident) for r, ident in zip(expected['rows'], self.written_ids, strict=True)]
        return super().verify(company, dict(expected, rows=rows), scope)

    def restore_rows(self, company, before, saved):
        self.write_values(before)
