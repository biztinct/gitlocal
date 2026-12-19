"""GROUPINGS P4 — "Only for matching records" can look at a grouping.

A grouping (`pb.grouping`, module `pb_group`) splits the people into units by
one employee field ("Country of work" → Indonesia, Vietnam…); the built-in
one is the departments' divisions. Here a workflow's start filter may say
"Country of work is Vietnam":

  * the field list of the start filter offers every live grouping under
    "Where the person sits" — only while `pb_group.groupings` is on and only
    for a record type that is about a person (`hr.employee`, a record with an
    `employee_id`, or one that says who it is about, `_workflow_subject`);
  * the condition is stored like any other: field `grouping:<id>`, value the
    unit KEY (`unit:12`, `division:3`) or `none` for "in no unit", so a
    renamed unit never breaks it;
  * at the start (`pb.workflow.event._process`) the record's person is found
    and their unit compared (`_scope_facts` → `D.matches`); the native rule's
    search domain leaves the grouping term out (wider, never narrower) and
    the exact check stays with `matches`, which every start path runs;
  * a unit merged away, or a grouping that can no longer be read, makes the
    term false for every comparison (never a silent "everyone"), Review says
    so and the plain summary reads "a unit that no longer exists".

Runtime never reads the feature switch: a workflow published while it was on
keeps starting as it was told if the switch is turned off again (the same
promise approval routes make, GROUPINGS P3). Only the offer is switched.

No local is called `user` or `uid` in a function that calls `_()` (G12).
"""
from odoo import api, models, _
from odoo.exceptions import AccessError, UserError

from odoo.addons.pb_group.models.pb_grouping import groupings_on

from . import workflow_definition as D

#: The comparisons offered for a grouping ("is", "is not", "is one of").
GROUPING_OPS = ('eq', 'ne', 'in')
#: How many workflow names "put away" refusals spell out.
MAX_NAMED = 5


def _grouping_id(field):
    """`grouping:12` → 12, anything else → 0."""
    if not D.is_grouping_field(field):
        return 0
    ident = field[len(D.GROUPING_PREFIX):]
    return int(ident) if ident.isdigit() else 0


def _rule_values(rule):
    value = rule.get('value')
    return [v for v in (value if isinstance(value, list) else [value])]


class WorkflowGroupings(models.AbstractModel):
    _inherit = 'pb.workflow.studio'

    # ------------------------------------------------------------ the person
    @api.model
    def _grouping_subject_ok(self, model):
        """Whether records of `model` are about one person."""
        if not model or model not in self.env:
            return False
        if model == 'hr.employee':
            return True
        Model = self.env[model]
        field = Model._fields.get('employee_id')
        if field is not None and field.type == 'many2one' \
                and field.comodel_name == 'hr.employee':
            return True
        return hasattr(Model, '_workflow_subject')

    @api.model
    def _grouping_employee(self, record):
        """The employee a record is about (empty when it names nobody): the
        record itself, its `employee_id`, else what it says about itself."""
        Employee = self.env['hr.employee'].sudo()
        if record is None or not record:
            return Employee
        rec = record.sudo()[:1]
        if rec._name == 'hr.employee':
            return rec
        field = rec._fields.get('employee_id')
        if field is not None and field.type == 'many2one' \
                and field.comodel_name == 'hr.employee':
            return rec.employee_id.sudo()[:1]
        if hasattr(rec, '_workflow_subject'):
            try:
                found = (rec._workflow_subject() or {}).get('employee')
            except (AccessError, UserError):
                found = None
            if found is not None and getattr(found, '_name', '') == 'hr.employee':
                return found.sudo()[:1]
        return Employee

    # ---------------------------------------------------------- the groupings
    @api.model
    def _filter_grouping(self, field):
        """The `pb.grouping` behind `grouping:<id>` (archived ones included),
        or an empty recordset."""
        Grouping = self.env['pb.grouping'].sudo().with_context(active_test=False)
        ident = _grouping_id(field)
        return Grouping.browse(ident).exists() if ident else Grouping

    @staticmethod
    def _grouping_usable(grouping):
        return bool(grouping and grouping.active and grouping.state == 'live'
                    and not grouping._field_missing())

    @api.model
    def _live_filter_groupings(self):
        """Live groupings, the built-in one first (as everywhere else)."""
        found = self.env['pb.grouping'].sudo().search([('state', '=', 'live')])
        return found.filtered(lambda g: not g._field_missing()).sorted(
            lambda g: (g.kind != 'division', g.sequence, g.id))

    def _no_unit_words(self, grouping):
        if grouping.kind == 'division':
            return _('In no unit')
        return _('No %s', grouping.with_env(self.env)._route_phrase() or _('value'))

    def _grouping_field(self, grouping):
        """One entry of "Where the person sits": a choice field whose choices
        are the units (key, name), then "No <grouping>"; with headcounts for
        the "N of M people match today" line."""
        grouping = grouping.with_env(self.env)
        rows = grouping.sudo().scope_options()
        nobody = grouping.sudo()._headcounts().get('', 0)
        options = [[row['key'], row['label']] for row in rows]
        options.append([D.NO_UNIT, self._no_unit_words(grouping)])
        people = {row['key']: row['people'] for row in rows}
        people[D.NO_UNIT] = nobody
        return {'key': '%s%d' % (D.GROUPING_PREFIX, grouping.id),
                'label': grouping._display_name_for_screen(),
                'type': 'selection', 'group': 'grouping',
                'options': options, 'people': people,
                'total': sum(people.values()),
                'missing': _('a unit that no longer exists')}

    @api.model
    def _grouping_fields(self, model):
        """The groupings the start filter offers for `model` ([] while the
        feature is off or when the record is about nobody)."""
        if not groupings_on(self.env) or not self._grouping_subject_ok(model):
            return []
        return [self._grouping_field(g) for g in self._live_filter_groupings()]

    @api.model
    def metadata(self, model='', workflow_id=None):
        result = super().metadata(model, workflow_id=workflow_id)
        fields = self._grouping_fields(model)
        if not fields and workflow_id and self._grouping_subject_ok(model):
            # Switched off again (rollback): a filter this workflow already
            # has keeps showing by name, so it can be read and removed. No
            # other grouping is offered.
            w = self.env['pb.workflow'].sudo().browse(int(workflow_id)).exists()
            used = self._scope_extra_fields(model, w.draft or {}) if w else set()
            fields = [self._grouping_field(g) for g in self._live_filter_groupings()
                      if '%s%d' % (D.GROUPING_PREFIX, g.id) in used]
        if fields:
            # Only when there is something to offer: with the feature off
            # the payload is exactly what it was.
            result['groupings'] = fields
        return result

    # ------------------------------------------------------- validation
    def _scope_extra_fields(self, model, definition):
        """The `grouping:<id>` names this definition's start filter uses,
        accepted as fields when the record is about a person. Whether each
        one still points at a live grouping and live units is checked below
        with its own plain words."""
        scope = definition.get('scope') if isinstance(definition, dict) else None
        if not isinstance(scope, dict) or not self._grouping_subject_ok(model):
            return set()
        return {r['field'] for r in D.leaves(scope)
                if D.is_grouping_rule(r) and _grouping_id(r['field'])}

    def _grouping_issues(self, w, definition):
        out = []
        scope = definition.get('scope') if isinstance(definition, dict) else None
        if not isinstance(scope, dict):
            return out

        def error(code, text):
            if not any(i['code'] == code for i in out):
                out.append({'id': 'trigger', 'code': code, 'text': text, 'severity': 'error'})
        for rule in D.leaves(scope):
            if not D.is_grouping_rule(rule):
                continue
            grouping = self._filter_grouping(rule['field'])
            if not self._grouping_usable(grouping):
                error('grouping_gone', _('A filter looks at a grouping that was put away. Choose another field.'))
                continue
            if rule.get('op') not in GROUPING_OPS:
                error('grouping_comparison', _('For a grouping, choose “is”, “is not” or “is one of”.'))
                continue
            values = _rule_values(rule)
            if not values or any(not isinstance(v, str) or not v for v in values):
                error('grouping_value', _('Choose a unit for this filter.'))
                continue
            if any(v != D.NO_UNIT and not grouping._route_key_live(v)
                   or v != D.NO_UNIT and not self._key_of(grouping, v)
                   for v in values):
                error('grouping_unit_gone', _('A filter names a unit that no longer exists. Choose another unit.'))
        return out

    @staticmethod
    def _key_of(grouping, key):
        """Whether `key` is a unit key of THIS grouping."""
        kind, _sep, ident = (key or '').partition(':')
        if not ident.isdigit():
            return False
        if grouping.kind == 'division':
            return kind == 'division'
        if kind != 'unit':
            return False
        unit = grouping.env['pb.grouping.unit'].sudo().with_context(
            active_test=False).browse(int(ident)).exists()
        return bool(unit and unit.grouping_id == grouping)

    def _validate(self, w, definition):
        issues = super()._validate(w, definition)
        if any(i.get('code') in D.STRUCTURAL for i in issues) or not isinstance(definition, dict):
            return issues
        try:
            issues += self._grouping_issues(w, definition)
        except (KeyError, TypeError, AttributeError, ValueError):
            pass
        return issues

    # ------------------------------------------------------------- runtime
    def _grouping_key(self, grouping, employee):
        """The person's unit key, `''` for none. A value seen for the first
        time becomes a unit (as everywhere, P1), except on a read-only
        cursor, where it simply counts as "no unit yet"."""
        if not employee:
            return ''
        grouping = grouping.sudo()
        if not getattr(self.env.cr, 'readonly', False) or grouping.kind == 'division':
            return grouping.scope_key_for(employee) or ''
        field = grouping._employee_field()
        if field is None:
            return ''
        key = grouping._value_key(field, employee.sudo()[grouping.field_name])
        if not key:
            return ''
        value = self.env['pb.grouping.value'].sudo().search(
            [('grouping_id', '=', grouping.id), ('key', '=', key)], limit=1)
        return 'unit:%d' % value.unit_id.id if value and value.unit_id.active else ''

    def _scope_facts(self, source, scope, facts):
        rules = [r for r in D.leaves(scope) if D.is_grouping_rule(r)] \
            if isinstance(scope, dict) else []
        if not rules:
            return super()._scope_facts(source, scope, facts)
        out = dict(super()._scope_facts(source, scope, facts))
        employee = self._grouping_employee(source) if source is not None \
            else self.env['hr.employee']
        wanted = {}
        for rule in rules:
            wanted.setdefault(rule['field'], set()).update(
                v for v in _rule_values(rule) if isinstance(v, str))
        for field, values in wanted.items():
            grouping = self._filter_grouping(field)
            if not self._grouping_usable(grouping):
                # Never "everyone": every comparison on it is false.
                out[field] = {'key': None, 'gone': sorted(values | {D.NO_UNIT})}
                continue
            gone = sorted(v for v in values if v != D.NO_UNIT and not (
                self._key_of(grouping, v) and grouping._route_key_live(v)))
            key = (self._grouping_key(grouping, employee) or D.NO_UNIT) if employee else None
            out[field] = {'key': key, 'gone': gone}
        return out

    # ---------------------------------------------------------------- words
    def _scope_meta_extra(self, model, rules):
        out = dict(super()._scope_meta_extra(model, rules))
        for rule in rules:
            field = rule.get('field')
            if not D.is_grouping_rule(rule) or field in out:
                continue
            grouping = self._filter_grouping(field)
            if not grouping:
                out[field] = {'key': field, 'label': _('A grouping that was put away'),
                              'type': 'selection', 'options': [],
                              'missing': _('a unit that no longer exists')}
                continue
            entry = self._grouping_field(grouping) if self._grouping_usable(grouping) else {
                'key': field, 'label': grouping.with_env(self.env)._display_name_for_screen(),
                'type': 'selection', 'options': [], 'missing': _('a unit that no longer exists')}
            out[field] = entry
        return out

    # ----------------------------------------------------- schedule preview
    @api.model
    def schedule_preview(self, workflow_id, trigger=None):
        """"Would start for N records today" counts only the records whose
        person matches a grouping filter (the search alone is wider)."""
        result = super().schedule_preview(workflow_id, trigger=trigger)
        w = self._workflow(workflow_id)
        scope = (w.draft or {}).get('scope') or {}
        if not w.source_model or result.get('count') is None or result.get('over_cap') \
                or not any(D.is_grouping_rule(r) for r in D.leaves(scope)):
            return result
        Model = self.env[w.source_model].sudo()
        records = Model.search(self._schedule_domain(w, dict(w.draft or {})), order='id')
        service = self.sudo()
        kept = [r for r in records if D.matches(scope, service._scope_facts(r, scope, service._facts(r)))]
        result.update(count=len(kept), names=[r.display_name for r in kept[:5]])
        return result


class GroupingWorkflowUse(models.Model):
    _inherit = 'pb.grouping'

    @api.model
    def _workflows_using(self, grouping):
        """Names of the workflows whose draft or published start filter looks
        at this grouping."""
        field = '%s%d' % (D.GROUPING_PREFIX, grouping.id)
        names = []
        for w in self.env['pb.workflow'].sudo().with_context(active_test=False).search([]):
            for d in (w.draft, w.published_id.definition if w.published_id else None):
                scope = (d or {}).get('scope') if isinstance(d, dict) else None
                if isinstance(scope, dict) and any(
                        r.get('field') == field for r in D.leaves(scope) if isinstance(r, dict)):
                    if w.name not in names:
                        names.append(w.name)
                    break
        return names

    @api.model
    def _grouping_in_use(self, grouping):
        """GROUPINGS P4: workflows that filter on it keep it from being put
        away, as routes and named people do."""
        out = list(super()._grouping_in_use(grouping) or [])
        if not grouping:
            return out
        names = self._workflows_using(grouping)
        if names:
            shown = ', '.join(names[:MAX_NAMED])
            if len(names) > MAX_NAMED:
                shown = _('%(names)s and %(n)s more', names=shown, n=len(names) - MAX_NAMED)
            out.append(_('Workflows: %s', shown))
        return out
