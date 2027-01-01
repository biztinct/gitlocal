"""Build a company-only preview. Rebuild it from the stored rows just before applying it."""
import re
from collections import Counter, defaultdict
from graphlib import CycleError, TopologicalSorter

from odoo import fields
from odoo.exceptions import UserError

from .start_files import PEOPLE, labels, normal, problem

MODELS = {'level': 'pb.job.level', 'department': 'hr.department', 'code': 'pb.cost.centre',
          'workplace': 'hr.work.location', 'job': 'hr.job', 'staff': 'hr.employee'}
PERSON_FIELDS = {'name': 'name', 'email': 'work_email', 'start': 'date_of_joining',
                 'clock': 'pb_clock_code', 'country': 'payroll_country'}
LINKS = {'department': 'department_id', 'workplace': 'work_location_id', 'job': 'job_id'}


def require_fields(env, model, names):
    """Fail closed if this installation cannot safely scope or reverse a write."""
    if model not in env or any(name not in env[model]._fields for name in names):
        raise UserError(env._('Ask your administrator to finish setting up the people tools.'))


def badge(number):
    return re.sub('[^A-Za-z0-9]', '', number)


def _close(a, b):
    if len(a) > len(b):
        a, b = b, a
    if len(b) - len(a) > 1:
        return False
    i = next((n for n, pair in enumerate(zip(a, b)) if pair[0] != pair[1]), len(a))
    if len(a) != len(b):
        return a[i:] == b[i + 1:]
    return a[i + 1:] == b[i + 1:] or a[i:i+2][::-1] + a[i+2:] == b[i:]


def lookalikes(rows):
    """One deletion indexes insertions, substitutions and adjacent transpositions too."""
    offers = []
    for key in ('department', 'job'):
        seen = defaultdict(list)
        for value in dict.fromkeys(row.get(key) for row in rows if row.get(key)):
            word = ''.join(value.casefold().split())
            # Store compact signatures, then verify the full spelling before offering a merge.
            variants = [hash(word)] + [hash(word[:i] + word[i + 1:]) for i in range(len(word))]
            match = next((old for token in variants for other, old in seen.get(token, ())
                          if _close(word, other)), None)
            if match:
                offers.append(dict(key=key, old=value, new=match))
            else:
                for token in set(variants):
                    seen[token].append((word, value))
    return offers


def current(record, field):
    value = record[field]
    if record._fields[field].type == 'many2one':
        return value.id
    if record._fields[field].type == 'date':
        return fields.Date.to_string(value) if value else False
    return value or False


class PeoplePlan:
    def __init__(self, plan, rows):
        self.env = plan.env
        self.company = plan.company_id
        self.rows = [dict(row) for row in rows]
        self.problems = []
        self.labels = labels(self.env, PEOPLE)
        self.records = {}
        self.names = {key: {} for key in MODELS}
        self.links = defaultdict(dict)
        self.matches = {}
        self.index = {}
        self.ambiguous = set()
        self.archived = set()
        self.badges = {}
        self.existing = {}
        require_fields(self.env, 'hr.employee', ('employee_id', 'barcode', 'active', 'name', 'parent_id',
            'company_id', 'user_id', 'department_id', 'resource_id', 'version_id', 'resource_calendar_id'))
        require_fields(self.env, 'hr.version', ('company_id', 'employee_id', 'department_id'))
        require_fields(self.env, 'hr.department', ('company_id', 'name', 'active', 'parent_id', 'child_ids'))
        if any(r.get('job') for r in rows):
            require_fields(self.env, 'hr.job', ('no_of_recruitment', 'pb_hiring_pause_self', 'pb_hiring_paused'))
        if any(r.get('code') for r in rows):
            require_fields(self.env, 'hr.department', ('pb_cost_centre_id',))
        if any(r.get('level') and r.get('job') for r in rows):
            require_fields(self.env, 'hr.job', ('pb_level_id',))
        for key, model in MODELS.items():
            if model not in self.env:
                if any(r.get(key) for r in rows):
                    raise UserError(self.env._('Ask your administrator to finish setting up the people tools.'))
                continue
            require_fields(self.env, model, ('company_id', 'name'))
            companies = [self.company.id, False] if key == 'level' else [self.company.id]
            records = self.env[model].search([('company_id', 'in', companies)])
            if key in ('job', 'code') and 'active' in records._fields:
                archived = records.with_context(active_test=False).search([
                    ('company_id', '=', self.company.id), ('active', '=', False)])
                self.archived.update((key, normal(r.code if key == 'code' else r.name)) for r in archived)
            self.existing[key] = records
            index = self.records[key] = {}
            if key == 'staff':
                continue
            for rec in records:
                token = normal(rec.code if key == 'code' else rec.name)
                if key == 'department':
                    token = (normal(rec.parent_id.name), token)
                if token in index:
                    self.ambiguous.add((key, token))
                index[token] = rec
        if 'pb.org.structure' not in self.env and any(
                row.get(k) for row in rows for k in ('job', 'code', 'level')):
            raise UserError(self.env._('Ask your administrator to finish setting up the people tools.'))
        self._people()
        self._structure()
        self._managers()
        self._summary()

    def error(self, row, key, message):
        self.problems.append(problem(row['row'], self.labels[key], message))

    def _people(self):
        employees = self.existing['staff']

        def staff_key(value):
            return (value or '').strip().casefold()

        staff = {staff_key(r['staff']): r['staff'] for r in self.rows if r.get('staff')}
        for row in self.rows:
            if row.get('manager'):
                row['manager'] = staff.get(staff_key(row['manager']), row['manager'])
        numbers = {r[k] for r in self.rows for k in ('staff', 'manager') if r.get(k)}
        forms = Counter(staff_key(badge(r['staff'])) for r in self.rows if r.get('staff'))
        by_field = defaultdict(lambda: defaultdict(list))
        for field in ('employee_id', 'barcode', 'pb_source_ref', 'pb_clock_code'):
            if field in employees._fields:
                for emp in employees:
                    if emp[field] and (field != 'barcode' or not staff_key(emp.employee_id)):
                        key = emp[field] if field == 'pb_clock_code' else staff_key(emp[field])
                        by_field[field][key].append(emp)
        for number in numbers:
            for field, value in (('employee_id', number), ('barcode', number),
                                 ('barcode', badge(number)), ('pb_source_ref', number)):
                hits = by_field[field].get(staff_key(value))
                if hits:
                    self.index[number] = (field, hits[0])
                    if len(hits) > 1:
                        self.ambiguous.add(('staff', number))
                    break
        # Only badges are unique across companies. Never read other companies' staff numbers.
        new_numbers = set(staff.values()) - self.index.keys()
        all_staff = employees.with_context(active_test=False, prefetch_fields=False)
        probes = [badge(n) for n in new_numbers if 0 < len(badge(n)) <= 18]
        taken = set(all_staff.search([('barcode', 'in', probes)]).mapped('barcode')) if probes else set()
        clocks = Counter(r['clock'] for r in self.rows if r.get('clock'))
        reserved, old_badges = set(), set()
        if new_numbers or clocks:
            former = employees.with_context(active_test=False).search([
                ('company_id', '=', self.company.id), ('active', '=', False)])
            for emp in former:
                if staff_key(emp.employee_id):
                    reserved.add(staff_key(emp.employee_id))
                elif emp.barcode:
                    old_badges.add(staff_key(emp.barcode))
                if 'pb_source_ref' in emp._fields and emp.pb_source_ref:
                    reserved.add(staff_key(emp.pb_source_ref))
                if clocks and 'pb_clock_code' in emp._fields and emp.pb_clock_code:
                    by_field['pb_clock_code'][emp.pb_clock_code].append(emp)
        countries = {}
        if 'payroll_country' in employees._fields and any(r.get('country') for r in self.rows):
            for code, title in employees._fields['payroll_country']._description_selection(self.env):
                countries[normal(code)] = countries[normal(title)] = code
            for country in self.env['res.country'].search([('code', 'in', list(set(countries.values())))]):
                countries[normal(country.name)] = country.code
                countries[normal(country.with_context(lang='en_US').name)] = country.code
        self.types = {}
        if 'hr.contract.type' in self.env and any(row.get('contract') for row in self.rows):
            types = self.env['hr.contract.type']
            domain = [('country_id', 'in', [False, self.company.country_id.id])] if 'country_id' in types._fields else []
            for rec in types.search(domain):
                titles = [rec.name, rec.with_context(lang='en_US').name] if 'name' in types._fields else []
                if 'code' in types._fields:
                    titles.append(rec.code)
                for title in titles:
                    if title:
                        token = normal(title)
                        if self.types.setdefault(token, rec.id) != rec.id:
                            self.ambiguous.add(('contract', token))
        duplicates = Counter(staff_key(r.get('staff')) for r in self.rows)
        matched = set()
        for row in self.rows:
            number = row.get('staff')
            if not number:
                continue
            self.names['staff'][number] = row.get('name', '')
            if duplicates[staff_key(number)] > 1:
                self.error(row, 'staff', self.env._('This staff number appears more than once.'))
                continue
            form = badge(number)
            if form and forms[staff_key(form)] > 1:
                self.error(row, 'staff', self.env._('These staff numbers give the same badge number.'))
                continue
            emp = self.index[number][1] if number in self.index else None
            if not emp:
                if staff_key(number) in reserved or {staff_key(number), staff_key(form)} & old_badges:
                    self.error(row, 'staff', self.env._('This staff number belonged to someone who has left. Ask your administrator.'))
                    continue
                self.badges[number] = form if 0 < len(form) <= 18 and form not in taken else False
            elif emp.id in matched or ('staff', number) in self.ambiguous:
                self.error(row, 'staff', self.env._('Two people already here have this staff number. Ask your administrator.'))
                continue
            clock = row.get('clock')
            if clock and (clocks[clock] > 1 or any(owner != emp for owner in by_field['pb_clock_code'].get(clock, []))):
                self.error(row, 'clock', self.env._('This clock number is already used.'))
            if emp:
                matched.add(emp.id)
                self.matches[number] = emp
                if row.get('email') and 'work_email' in emp._fields and row['email'] != emp.work_email:
                    contact = emp.work_contact_id if 'work_contact_id' in emp._fields else None
                    if (emp.user_id or not contact or not {'company_id', 'employee_ids', 'user_ids'} <= contact._fields.keys()
                            or contact.company_id != self.company or contact.user_ids
                            or len(contact.with_context(active_test=False).employee_ids) > 1):
                        self.error(row, 'email', self.env._('Update this shared email in People first.'))
            if row.get('country'):
                code = countries.get(normal(row['country']))
                if code:
                    row['country'] = code
                else:
                    self.error(row, 'country', self.env._('Choose a country of work supported here.'))
            if row.get('contract'):
                contract = normal(row['contract'])
                if ('contract', contract) in self.ambiguous:
                    self.error(row, 'contract', self.env._('More than one record has this name. Check it in People.'))
                elif ('contract_type_id' not in employees._fields
                        or 'contract_type_id' not in self.env['hr.version']._fields or contract not in self.types):
                    self.error(row, 'contract', self.env._('Use a contract type already listed for this company.'))
            for key, field in LINKS.items():
                if row.get(key) and (field not in employees._fields or field not in self.env['hr.version']._fields):
                    self.error(row, key, self.env._('This detail is not available here.'))
            for key, field in PERSON_FIELDS.items():
                if row.get(key) and field not in employees._fields:
                    self.error(row, key, self.env._('This detail is not available here.'))
        new = set(self.names['staff']) - set(self.matches)
        if new and 'pb.tenancy' in self.env:
            seat = self.env['pb.tenancy'].seat_state(fresh=True)
            limit = seat.get('limit') or 0
            remaining = max(0, limit - (seat.get('count') or 0))
            if limit and len(new) > remaining:
                row = [r for r in self.rows if r.get('staff') in new][remaining]
                message = (self.env._('Your plan allows 1 person. This file would go over that limit.') if limit == 1 else
                           self.env._('Your plan allows %(limit)s people. This file would go over that limit.', limit=limit))
                self.error(row, 'staff', message)

    def _structure(self):
        parents = defaultdict(set)
        names = self.names['department']
        for row in self.rows:
            dept, parent = normal(row.get('department')), normal(row.get('parent'))
            if dept:
                parents[dept].add((parent, dept))
                names[parent, dept] = row['department']
            if row.get('centre') and not row.get('code'):
                self.error(row, 'code', self.env._('Add the cost centre code.'))
            for key in ('job', 'level', 'code', 'workplace'):
                if row.get(key):
                    self.names[key][normal(row[key])] = row[key]
            for key, target, token in [('job', 'level', normal(row.get('job'))),
                                       ('department', 'code', (parent, dept)),
                                       ('code', 'centre', normal(row.get('code')))]:
                if row.get(target) and row.get(key):
                    value = row[target] if target == 'centre' else normal(row[target])
                    if self.links[key].setdefault(token, value) != value:
                        self.error(row, target, self.env._('Use one value for this item throughout the file.'))
        for row in self.rows:
            parent = normal(row.get('parent'))
            if parent and not parents[parent]:
                names['', parent] = row['parent']
                parents[parent].add(('', parent))
            if parent and len(parents[parent]) > 1:
                self.error(row, 'parent', self.env._('Use a unique name for the bigger department.'))
        self.parents = {token: next(iter(parents[token[0]])) for token in names if token[0]}
        try:
            self.order = list(TopologicalSorter({t: [self.parents[t]] if t in self.parents else []
                                                 for t in names}).static_order())
        except CycleError as exc:
            for row in self.rows:
                if (normal(row.get('parent')), normal(row.get('department'))) in exc.args[1]:
                    self.error(row, 'parent', self.env._('These departments form a loop. Check which one is bigger.'))
        for row in self.rows:
            dept = (normal(row.get('parent')), normal(row.get('department')))
            tokens = {k: normal(row[k]) for k in ('job', 'code', 'level', 'workplace') if row.get(k)}
            tokens['department'] = dept
            if dept in self.parents:
                tokens['parent'] = self.parents[dept]
            for key, token in tokens.items():
                target = ('department' if key == 'parent' else key, token)
                if target in self.archived and not (key == 'job' and token in self.records['job']):
                    self.error(row, key, self.env._('This item is archived. Ask your administrator to restore it.'))
                if target in self.ambiguous:
                    self.error(row, key, self.env._('More than one record has this name. Check it in People.'))

    def _managers(self):
        parents = {e.id: e.parent_id.id for e in self.existing['staff'] if e.parent_id}
        def identity(number):
            return self.index[number][1].id if number in self.index else number
        rows = {}
        names = {e.id: e.name for e in self.existing['staff']}
        names.update({identity(n): name for n, name in self.names['staff'].items()})
        bad = {p['row'] for p in self.problems if p['column'] == self.labels['staff']}
        for row in self.rows:
            manager = row.get('manager')
            if not manager or not row.get('staff') or row['row'] in bad:
                continue
            if (manager not in self.names['staff'] and manager not in self.index) or ('staff', manager) in self.ambiguous:
                self.error(row, 'manager', self.env._('Use a manager’s staff number from this file or this company.'))
                continue
            who = identity(row['staff'])
            rows[who] = row
            parents[who] = identity(manager)
        visited = set()
        for person in rows:
            path = {}
            while person in parents and person not in visited:
                if person in path:
                    cycle = list(path)[path[person]:]
                    if len(cycle) == 1:
                        message = self.env._('Choose a different manager for %(name)s.', name=names[person])
                    else:
                        message = self.env._('%(first)s and %(last)s report to each other. Change one manager.',
                                             first=', '.join(names[i] for i in cycle[:-1]), last=names[cycle[-1]])
                    for item in cycle:
                        if item in rows:
                            self.error(rows[item], 'manager', message)
                    break
                path[person] = len(path)
                person = parents[person]
            visited.update(path)

    def values(self, row):
        """Negative links are for comparison only. Rebuild after the parent records exist."""
        vals = {field: row[key] for key, field in PERSON_FIELDS.items()
                if row.get(key) and field in self.existing['staff']._fields}
        if row.get('contract') and 'contract_type_id' in self.existing['staff']._fields:
            vals['contract_type_id'] = self.types.get(normal(row['contract']))
        for key, field in LINKS.items():
            if row.get(key) and field in self.existing['staff']._fields:
                token = normal(row[key])
                if key == 'department':
                    token = (normal(row.get('parent')), token)
                record = self.records[key].get(token)
                vals[field] = record.id if record else -1
        if row.get('manager'):
            mgr = self.index.get(row['manager'])
            vals['parent_id'] = mgr[1].id if mgr else -1
        return vals

    def _setting_changes(self):
        changes = {}
        for source, target, field in (('job', 'level', 'pb_level_id'),
                                      ('department', 'code', 'pb_cost_centre_id'), ('code', 'centre', 'name')):
            names = []
            for token, value in self.links[source].items():
                rec = self.records.get(source, {}).get(token)
                if not rec:
                    continue
                new = value if source == 'code' else self.records[target].get(value)
                if rec[field] != new:
                    names.append(rec.name)
            if names:
                changes[source] = dict(count=len(names), names=names[:5])
        return changes

    def _summary(self):
        counts = Counter()
        touched = {rec.id for token, rec in self.records['department'].items() if token in self.names['department']}
        for row in self.rows:
            emp = self.matches.get(row.get('staff'))
            if not emp:
                counts['new'] += 1
            else:
                vals = self.values(row)
                counts['changed' if any(current(emp, k) != v for k, v in vals.items()) else 'unchanged'] += 1
        # Project the moves first. A retained child protects its ancestors,
        # even if nobody reports directly to the parent department.
        extras = self.existing['department'].filtered(lambda d: d.id not in touched)
        extra = []
        if extras:
            staying = self.env['hr.employee'].with_context(active_test=False).search([('active', '=', True),
                ('company_id', '=', self.company.id), ('department_id', 'child_of', extras.ids),
                ('id', 'not in', [e.id for e in self.matches.values()])])
            seats = Counter(e.department_id.id for e in staying)
            for row in self.rows:
                token = (normal(row.get('parent')), normal(row.get('department')))
                rec = self.records['department'].get(token)
                if rec:
                    seats[rec.id] += 1
            # Include indirect reports without making one employee query per team.
            totals = Counter()
            retained = set(touched)
            for department in self.existing['department'] | staying.department_id:
                ancestor = department
                while ancestor and ancestor.company_id == self.company:
                    totals[ancestor.id] += seats[department.id]
                    if department.id in touched:
                        retained.add(ancestor.id)
                    ancestor = ancestor.parent_id
            for dept in extras:
                extra.append(dict(id=dept.id, name=dept.display_name, people=totals[dept.id],
                                  removable=not totals[dept.id] and dept.id not in retained,
                                  children=sorted(dept.child_ids.ids)))
        additions = {key: [name for token, name in names.items()
                           if token not in (self.matches if key == 'staff' else self.records.get(key, {}))]
                     for key, names in self.names.items()}
        matched = {record.id for record in self.matches.values()}
        missing = [emp.name for emp in self.existing['staff'] if emp.id not in matched]
        self.summary = dict(missing=missing, people=len(self.rows), departments=len(self.names['department']),
            jobs=len(self.names['job']), levels=len(self.names['level']), centres=len(self.names['code']),
            workplaces=len(self.names['workplace']), managers=len({r['manager'] for r in self.rows if r.get('manager')}),
            new=counts['new'], changed=counts['changed'], unchanged=counts['unchanged'],
            additions=additions, extra=extra, changes=self._setting_changes(),
            without_badge=sum(not value for value in self.badges.values()))
