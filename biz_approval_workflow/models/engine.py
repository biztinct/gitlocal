# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""The engine: pick the route, show it, publish it, run it.

Everything public here re-checks access and scope; a screen boolean is
decoration. Nothing falls back to "anyone in that group" — an unresolved seat
becomes a stuck request with a named fix, which is repairable, rather than a
silent choice of the wrong person. Nothing approves on its own: being late
reminds, escalates and — only when the business configured it — hands the seat
to a named backup.
"""

import logging
from datetime import datetime, time, timedelta

import psycopg2
import pytz

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_amount

from . import definition as D, safeguards as S
from .binding import ANY_KIND
from .chain_shim import (
    grouping_catalogue, grouping_key_for, grouping_key_live, grouping_label,
    step_grouping_ref,
)
from .guard import engine_door

_logger = logging.getLogger(__name__)

_CONFIG_GROUP = 'biz_approval_workflow.group_approval_config'
_PUBLISH_GROUP = 'biz_approval_workflow.group_approval_publish'
_ADMIN_GROUP = 'biz_approval_workflow.group_approval_admin'

_OPEN_STATES = ('pending', 'blocked')


class BizApprovalEngine(models.AbstractModel):
    _name = 'biz.approval.engine'
    _description = 'Approval Engine'

    # =================================================================== gates
    def _local_choices(self, company, keys):
        """Read company policies in this transaction. A concurrent request
        can repopulate the shared parameter cache before a publish commits."""
        if not company or 'pb.approval.matrix' not in self.env:
            return {}
        names = {'pb.approval.choice.%d.%s' % (company.id, key): key for key in keys}
        rows = self.env['ir.config_parameter'].sudo().search_read(
            [('key', 'in', list(names))], ['key', 'value'])
        return {names[row['key']]: row['value'] for row in rows}

    def _local_choice(self, company, key):
        return self._local_choices(company, [key]).get(key, '')

    def _is_admin(self):
        user = self.env.user
        return (self.env.su or user._is_admin()
                or user.has_group(_ADMIN_GROUP))

    def _require_config(self):
        if self._is_admin() or self.env.user.has_group(_CONFIG_GROUP):
            return
        raise AccessError(_(
            "You are not allowed to set up approval workflows."))

    def _require_publish(self):
        if self._is_admin() or self.env.user.has_group(_PUBLISH_GROUP):
            return
        raise AccessError(_(
            "You are not allowed to publish an approval workflow."))

    # ============================================================ the route
    def _resolve_binding(self, company, process, scope_keys, kind_key,
                         at=None):
        """(binding, version, trace, error). Most specific scope wins; within
        a scope an exact kind beats "any kind"; a paused winner is a stop."""
        at = at or fields.Datetime.now()
        kind_key = kind_key or ANY_KIND
        keys = list(scope_keys or [])
        if '' not in keys:
            keys.append('')
        Binding = self.env['biz.approval.binding'].sudo()
        trace = []
        winner = None
        for rank, key in enumerate(keys, start=1):
            rows = Binding.search([
                ('company_id', '=', company.id),
                ('process_id', '=', process.id),
                ('scope_key', '=', key or ''),
                ('active', '=', True),
            ])
            rows = rows.filtered(lambda b: b._effective_at(at))
            # within a rank, an exact kind beats "any kind" (ledger AM2)
            exact = rows.filtered(lambda b: (b.kind_key or ANY_KIND) == kind_key)
            if exact:
                chosen = exact
            elif kind_key != ANY_KIND:
                chosen = rows.filtered(
                    lambda b: (b.kind_key or ANY_KIND) == ANY_KIND)
            else:
                chosen = self.env['biz.approval.binding']
            entry = {
                'rank': rank,
                'scope_key': key,
                'label': (rows[:1].scope_label or
                          (_('the whole company') if not key else key)),
                'has': bool(rows),
                'win': False,
                'note': '',
            }
            if len(chosen) > 1:
                entry['note'] = _('More than one route applies here.')
                trace.append(entry)
                return (self.env['biz.approval.binding'],
                        self.env['biz.approval.workflow.version'], trace,
                        {'code': 'ambiguous_route',
                         'message': _(
                             "Two approval routes apply to this at the same "
                             "time, so the app cannot tell which to use. "
                             "Someone who looks after approvals needs to end "
                             "or narrow one of them.")})
            if chosen and not winner:
                winner = chosen
                entry['win'] = True
                entry['note'] = _('This is the route used.')
                trace.append(entry)
                break
            if rows and not chosen:
                entry['note'] = _('Only another kind of request is covered '
                                  'here.')
            elif not rows:
                entry['note'] = _('No route set here.')
            trace.append(entry)

        if not winner:
            return (self.env['biz.approval.binding'],
                    self.env['biz.approval.workflow.version'], trace,
                    {'code': 'no_route',
                     'message': _(
                         "There is no approval set up for this yet. Someone "
                         "who looks after approvals needs to choose one "
                         "before this can be sent in.")})
        if winner.mode == 'paused':
            return (winner, self.env['biz.approval.workflow.version'], trace,
                    {'code': 'paused',
                     'message': _(
                         "Approvals for this are paused, so nothing new can "
                         "be sent in. \"%s\" says why and how to start them "
                         "again.", winner.workflow_id.name)})
        if winner.mode == 'pin':
            version = winner.pinned_version_id
        else:
            version = winner.workflow_id.published_version_id
            if version and version.effective_from and version.effective_from > at:
                # a scheduled version is not in force yet — use the one before
                earlier = winner.workflow_id.version_ids.filtered(
                    lambda v: v.status in ('published', 'superseded')
                    and (not v.effective_from or v.effective_from <= at)
                ).sorted('revision')
                version = earlier[-1:] if earlier else \
                    self.env['biz.approval.workflow.version']
        if not version:
            return (winner, self.env['biz.approval.workflow.version'], trace,
                    {'code': 'no_version',
                     'message': _(
                         "\"%s\" has not been published yet, so it cannot be "
                         "used.", winner.workflow_id.name)})
        return winner, version, trace, None

    @api.model
    def resolve_binding(self, company_id, process_key, scope_keys=None,
                        kind_key=ANY_KIND, at=None):
        """RPC form: a dict, so a caller can show the trace without an error."""
        company = self.env['res.company'].browse(int(company_id)).exists()
        if not company:
            raise UserError(_("That company no longer exists."))
        if not self.env.su and company.id not in self.env.user.company_ids.ids:
            raise AccessError(_("You cannot see that company."))
        process = self.env['biz.approval.process']._by_key(process_key)
        if not process:
            raise UserError(_("That kind of request is not in the list yet."))
        binding, version, trace, error = self._resolve_binding(
            company, process, scope_keys, kind_key,
            fields.Datetime.to_datetime(at) if at else None)
        return {
            'binding_id': binding.id,
            'version_id': version.id,
            'workflow_name': binding.workflow_id.name if binding else '',
            'trace': trace,
            'error': error,
        }

    # ============================================================ the words
    def _naming(self, definition):
        """Role and person names for one definition, for the label helpers."""
        roles = {r.key: r.name
                 for r in self.env['biz.approval.role'].sudo().search([])}
        user_ids = []
        for step in D.normalise(definition)['steps']:
            user_ids += (step.get('who') or {}).get('user_ids') or []
        names = {}
        if user_ids:
            for user in self.env['res.users'].sudo().browse(
                    list(set(user_ids))).exists():
                names[user.id] = user.name
        return roles, names

    def _grouping_names(self, definition):
        """GROUPINGS P3 — `{ref: phrase}` for every grouping a step of this
        definition looks at ("country of work"). Empty for every route that
        has no such step, so their words are exactly what they were."""
        refs = {step_grouping_ref(step.get('who'))
                for step in D.normalise(definition)['steps']}
        return {ref: grouping_label(self.env, ref) for ref in refs if ref}

    @api.model
    def summary(self, definition):
        """One readable line for a definition the caller is still editing.

        The builder writes the same sentence in the browser so it can answer
        on every keystroke; this is the authority the two are reconciled
        against when a draft is saved.
        """
        self._require_config()
        roles, names = self._naming(definition)
        return D.sentence(definition, roles, names,
                          grouping_names=self._grouping_names(definition))

    @api.model
    def route_labels(self, definition):
        """The short chips a Matrix row shows for a definition."""
        self._require_config()
        roles, names = self._naming(definition)
        return D.route_labels(definition, roles, names,
                              grouping_names=self._grouping_names(definition))

    # ================================================================ preview
    @api.model
    def preview(self, version_or_definition, example_ctx):
        """Read-only run of a route: who, why, when, and what is wrong.

        A pure function of its inputs: it writes nothing and sends nothing.
        The submission path uses the same resolver, so a green example means
        the route really does resolve for those facts.
        """
        self._require_config()
        ctx = dict(example_ctx or {})
        definition, version = self._definition_of(version_or_definition)
        d = D.normalise(definition)
        company = self.env['res.company'].browse(
            int(ctx.get('company_id') or self.env.company.id))
        on_date = fields.Date.to_date(ctx.get('scope_date')) \
            or fields.Date.context_today(self)
        sg = d['safeguards']
        if ctx.get('legacy_bank'):
            sg = dict(sg, approval_rules={'prepared': False, 'personal': False,
                      'reason': False, 'exceptions': [], 'notify': 0})
        steps_out, issues = [], []
        previous = []
        included_index = 0
        for step in d['steps']:
            row = {
                'key': step['key'], 'title': step['title'],
                'kind': step['kind'], 'included': True, 'reason': '',
                'people': [], 'issue': None, 'due_at': False,
            }
            if step['kind'] == 'notify':
                uid = ctx.get('submitter_uid')
                row['people'] = self._people_payload(
                    [uid] if uid else [], _('Sent this in'))
                steps_out.append(row)
                continue
            if step['kind'] == 'fast':
                row['reason'] = _(
                    'Applied as soon as it is sent in, and recorded.')
                if ctx.get('legacy_bank'):
                    row['reason'] = _('The existing bank rule still requires a second person.')
                steps_out.append(row)
                continue
            included, reason = self._step_included(d, step, ctx)
            row['included'], row['reason'] = included, reason
            if not included:
                steps_out.append(row)
                continue
            included_index += 1
            if ctx.get('choose_employee') and step['who']['mode'] in ('manager', 'skip'):
                row.update(reason=_("Select an employee to see their manager."), needs_employee=True)
                steps_out.append(row)
                continue
            people, issue = self._resolve_step_people(
                step, ctx, company, on_date)
            row['people'] = people
            row['issue'] = issue
            if sg.get('approval_rules'):
                if not issue or issue['level'] != 'block':
                    people, row['excluded'], problem = self._eligible_people(sg, ctx, step, people, previous)
                    row.update(people=people, issue=problem or issue)
            elif not issue:
                issue = self._independence_issue(sg, step, people, ctx)
                row['issue'] = issue
            if not sg.get('approval_rules') and not row['issue'] and sg.get('repeated') == 'different':
                people, row['issue'] = self._repeated_issue(
                    step, people, previous)
                row['people'] = people
            if not sg.get('approval_rules') or len(people) == 1 or step['kind'] == 'joint':
                previous += [p['user_id'] for p in row['people']]
            row['due_at'] = fields.Datetime.to_string(
                self._due_for(company, sg, included_index)) or False
            if row['issue']:
                issues.append(dict(row['issue'], step=step['title']))
            steps_out.append(row)

        # route-level notes
        decision = [s for s in steps_out
                    if s['kind'] not in ('notify',) and s['included']]
        if any(s['kind'] == 'fast' for s in decision):
            issues.append({
                'level': 'warn', 'code': 'fast_lane', 'step': _('Route'),
                'msg': _("Nobody checks this before it happens. That is your "
                         "choice; every one is still recorded."), 'fixes': []})
        elif not decision:
            issues.append({
                'level': 'warn', 'code': 'fast_lane', 'step': _('Route'),
                'msg': _("No step applies to this example, so it would be "
                         "applied immediately and recorded."), 'fixes': []})
        level = 'block' if any(i['level'] == 'block' for i in issues) else (
            'warn' if issues else 'ready')
        via = []
        if ctx.get('process_key'):
            process = self.env['biz.approval.process']._by_key(
                ctx['process_key'])
            if process:
                _b, _v, via, _e = self._resolve_binding(
                    company, process, ctx.get('scope_keys'),
                    ctx.get('kind_key'))
        return {
            'steps': steps_out,
            'issues': issues,
            'level': level,
            'via': via,
            'summary': version.summary if version else D.sentence(definition),
        }

    def _definition_of(self, version_or_definition):
        Version = self.env['biz.approval.workflow.version']
        if isinstance(version_or_definition, dict):
            return version_or_definition, Version
        if isinstance(version_or_definition, int):
            version = Version.browse(version_or_definition).exists()
        else:
            version = version_or_definition
        if not version:
            raise UserError(_("That version of the workflow no longer "
                              "exists."))
        return version.definition, version

    # -------------------------------------------------------- step inclusion
    def _step_included(self, d, step, ctx, record=None):
        who = step.get('who') or {}
        if (who.get('mode') == 'manager' and who.get('missing_manager') == 'next'
                and not ctx.get('choose_employee')):
            # Only a manager review may be skipped. A later unconditional
            # approval is mandatory, including for historical definitions.
            steps = d.get('steps') or []
            index = next((i for i, s in enumerate(steps) if s.get('key') == step.get('key')), len(steps))
            safe = step.get('kind') == 'review' and any(
                s.get('kind') in ('approve', 'any', 'joint')
                and (s.get('who') or {}).get('mode') in ('role', 'people', 'team')
                and not s.get('condition') and not s.get('min_amount')
                for s in steps[index + 1:])
            managers = (record._approval_manager_uids() if record is not None
                        else ctx.get('manager_uids') or [])
            if safe and not managers:
                return False, _('No manager is assigned. The next approver decides.')
        facts = ctx.get('facts') or {}
        reason = ''
        min_amount = step.get('min_amount') or 0
        if min_amount and d['tiers'].get('enabled'):
            tier_fact = d['tiers'].get('fact')
            value = D.fact_value(facts, tier_fact)
            fact = facts.get(tier_fact)
            unit = fact.get('unit') if value is not None and isinstance(fact, dict) else None
            if value is None:
                value = ctx.get('amount')
            try:
                value = float(value or 0)
            except (TypeError, ValueError):
                value = 0.0
            limit = self._fmt_amount(min_amount, ctx, unit)
            if value < float(min_amount):
                return False, _("Not needed: the amount is under %s.", limit)
            reason = _("Included: the amount is %s or more.", limit)
        condition = step.get('condition')
        if condition and D.condition_never_true(condition):
            # LEAVEUNIFY: an "only when" rule with no answer chosen can never
            # be true. Skipping the step would approve every request with
            # nobody asked, so the step is asked instead (fail safe). New
            # routes cannot be published like this (`condition_never_true`).
            phrase = _("Included: its \"only when\" rule has no answer "
                       "chosen, so it always asks.")
            reason = '%s %s' % (reason, phrase) if reason else phrase
        elif condition:
            if not D.condition_holds(condition, facts):
                if condition.get('fact') in ('work_abroad', 'abroad') and isinstance(condition.get('value'), bool):
                    return False, _("Skipped because %s.", D.condition_phrase(
                        dict(condition, value=not condition['value'])))
                return False, _("Not needed: %s.",
                                D.condition_phrase(condition,
                                                   ctx.get('fact_labels')))
            phrase = _("Included: %s.", D.condition_phrase(
                condition, ctx.get('fact_labels')))
            reason = '%s %s' % (reason, phrase) if reason else phrase
        return True, reason

    def _fmt_amount(self, amount, ctx, unit=None):
        currency = self.env['res.currency'].browse(
            ctx.get('currency_id') or 0).exists()
        # A converted fact can use a different currency from the request.
        if (isinstance(unit, str) and len(unit) == 3 and unit.isupper()
                and unit != currency.name):
            currency = self.env['res.currency'].with_context(active_test=False).search(
                [('name', '=', unit)], limit=1) or currency
        if currency:
            return format_amount(self.env, float(amount or 0), currency)
        return '{:,.0f}'.format(float(amount or 0))

    # --------------------------------------------------------- people lookup
    def _people_payload(self, user_ids, via, backup=None, cover=None,
                        pool=False):
        users = self.env['res.users'].sudo().browse(
            [u for u in user_ids if u]).exists()
        rows = [{
            'user_id': u.id, 'name': u.name, 'via': via,
            'backup_user_id': backup.id if backup else False,
            'cover_user_id': cover.id if cover else False,
            'active': u.active,
        } for u in users]
        if pool:
            # APPROVALS P8 — these people hold the step TOGETHER ("any one
            # of them"); the independence rule reads the group as a whole.
            for row in rows:
                row['pool'] = True
        return rows

    def _country_route_employee(self, record, ctx, company):
        """An employee request follows its subject. Batches follow their preparer."""
        employees = self.env['hr.employee'].sudo()
        if record._name == 'hr.employee':
            employee = record.sudo()
        elif (getattr(record._fields.get('employee_id'), 'comodel_name', None) == 'hr.employee'
              and record._fields['employee_id'].type == 'many2one'):
            employee = record.sudo().employee_id
        elif hasattr(record, '_chain_spec') and record._chain_spec():
            employee = record.sudo()._chain_employee()
        else:
            subjects = ctx.get('subject_uids') or []
            uid = ctx.get('submitter_uid') or self.env.uid
            if record._name == 'hr.payslip.run':
                uid = getattr(record.sudo(), 'pb_prepared_uid', False) or record.sudo().create_uid
                uid = uid.id
            elif len(subjects) == 1:
                uid = subjects[0]
            employee = employees.search([('user_id', '=', uid), ('active', '=', True),
                                         ('company_id', '=', company.id)], limit=1)
        return employee.filtered(lambda e: e.company_id == company)

    def _resolve_step_people(self, step, ctx, company, on_date, record=None):
        """Who decides this step right now, and why. (people, issue)."""
        who = step.get('who') or {}
        mode = who.get('mode')
        if mode == 'country':
            facts = ctx.get('facts') or {}
            code = D.fact_value(facts, 'approval_work_country')
            routes = who.get('countries') or {}
            uid = routes.get(code)
            if uid:
                via = _('Named approver for %s', code)
            else:
                employee_id = D.fact_value(facts, 'approval_country_employee')
                employee = self.env['hr.employee'].sudo().browse(employee_id or []).exists()
                manager = employee.filtered(lambda e: e.company_id == company).parent_id.user_id
                uid = manager.id
                via = _('Otherwise: their manager')
            user = self.env['res.users'].sudo().browse(uid or []).exists()
            if not user or not user.active or not user._can_hold_approval_seat(company):
                return [], {'level': 'block', 'code': 'country_approver_missing',
                            'msg': _('The country rule needs an eligible named approver.') if routes.get(code)
                            else _('The employee needs a manager with approval access.'),
                            'fixes': []}
            return self._people_payload(user.ids, via), None
        if mode == 'role':
            role = self.env['biz.approval.role'].sudo().search(
                [('key', '=', who.get('role'))], limit=1)
            if not role:
                return [], {'level': 'block', 'code': 'unknown_role',
                            'msg': _("This step uses a responsibility that no "
                                     "longer exists."), 'fixes': []}
            if who.get('scope') == 'grouping':
                return self._resolve_grouping_step(who, role, ctx, company,
                                                   on_date)
            keys = [''] if (who.get('scope') == 'company') \
                else list(ctx.get('scope_keys') or [])
            row, via_label = self.env['biz.approval.responsibility'].resolve(
                company, role, keys, on_date)
            if not row:
                return [], {
                    'level': 'block', 'code': 'person_missing',
                    'msg': _("Nobody holds \"%(role)s\" for %(where)s yet.",
                             role=role.name,
                             where=(_('the whole company') if who.get('scope') == 'company'
                                    else ctx.get('scope_label')
                                    or _('this part of the business'))),
                    'fixes': [{'label': _('Choose a person'),
                               'act': 'assign',
                               'arg': '%s|%s' % (role.key,
                                                 (keys or [''])[0])}]}
            via = _("%(role)s for %(where)s", role=role.name, where=via_label)
            if role.is_pool:
                # A group has no backup (APPROVALS P8): any one of its people
                # decides, and the stored backup is never read for it.
                return self._people_payload(row._members().ids, via,
                                            pool=True), None
            return self._people_payload(
                row.user_id.ids, via, backup=row.backup_user_id), None
        if mode in ('manager', 'skip'):
            if record is not None:
                if mode == 'manager' and ctx.get('approval_rules') and hasattr(record, '_approval_policy_manager'):
                    uids = record._approval_policy_manager()
                else:
                    uids = (record._approval_manager_uids() if mode == 'manager'
                            else record._approval_skip_manager_uids())
            else:
                uids = ctx.get('manager_uids' if mode == 'manager'
                               else 'skip_manager_uids') or []
            if not uids:
                return [], {
                    'level': 'block', 'code': 'manager_missing',
                    'msg': _("No manager is recorded for the people this is "
                             "about, so nobody can be asked."),
                    'fixes': [{'label': _('Open the employee record'),
                               'act': 'open_subject', 'arg': ''}]}
            label = _('Their manager') if mode == 'manager' \
                else _("Their manager's manager")
            people = self._people_payload(uids, label)
            issue = None
            if len(people) > 1:
                issue = {'level': 'warn', 'code': 'split',
                         'msg': _("This is about several people with "
                                  "different managers, so more than one "
                                  "person would be asked."), 'fixes': []}
            return people, issue
        if mode in ('people', 'team'):
            uids = who.get('user_ids') or []
            via = _('Named in this workflow') if mode == 'people' \
                else _("One of %s", who.get('label') or _('the team'))
            people = self._people_payload(uids, via)
            if not people:
                return [], {'level': 'block', 'code': 'no_people',
                            'msg': _("This step names nobody."), 'fixes': []}
            gone = [u for u in uids if u not in [p['user_id'] for p in people]]
            inactive = [p for p in people if not p['active']]
            if gone or inactive:
                return people, {
                    'level': 'block', 'code': 'person_inactive',
                    'msg': _("Someone named on this step no longer has an "
                             "account in use."), 'fixes': []}
            return people, None
        if mode == 'preparer':
            uid = ctx.get('submitter_uid')
            return self._people_payload([uid] if uid else [],
                                        _('Sent this in')), None
        if mode == 'adapter':
            return self._resolve_adapter_step(who, ctx, company, record)
        return [], {'level': 'block', 'code': 'bad_who',
                    'msg': _("This step does not say who decides it."),
                    'fixes': []}

    # ------------------------------------------ LEAVESETUP P1: adapter mode
    def _resolve_adapter_step(self, who, ctx, company, record=None):
        """A step whose people the RECORD names (`who.mode == 'adapter'`).

        The record answers `_approval_slot_uids(slot)`; this keeps the people
        who are active and may hold a seat in the company. Nobody left stops
        the step with `slot_missing` and the record's own sentence, so the
        hourly re-try (`_cron_retry_stuck`) asks again like for any other
        stuck step. Several people are treated like a `people` step with
        `all = False`: any one of them decides (the step is never joint), and
        a single person has no backup.

        Without a record (a preview or the coverage scan) the example may
        carry `slot_uids = {slot: [uid, ...]}`; otherwise nobody is found.
        """
        slot = who.get('slot') or ''
        reason = ''
        if record is not None:
            if ctx.get('approval_rules') and hasattr(record, '_approval_policy_slot'):
                uids = record._approval_policy_slot(slot, ctx) or []
            else:
                uids = record._approval_slot_uids(slot) or []
        else:
            uids = (ctx.get('slot_uids') or {}).get(slot) or []
        users = self.env['res.users'].sudo().browse(
            [u for u in uids if u]).exists().filtered(
            lambda u: u.active and u._can_hold_approval_seat(company))
        if not users:
            if record is not None:
                reason = record._approval_slot_missing_reason(slot)
            return [], {'level': 'block', 'code': 'slot_missing',
                        'msg': reason or _(
                            "Nobody can be found to decide this step yet."),
                        'fixes': []}
        via = who.get('label') or _('Named for this request')
        return self._people_payload(users.ids, via), None

    # ------------------------------------------- GROUPINGS P3: by grouping
    #
    # "The HR lead for the person's country of work." The unit is worked out
    # ONCE, when the request is sent in, and frozen on the request
    # (`approval_unit_keys`), so a retry or an audit reads the same answer
    # even if units are merged later. The step then looks for the unit's own
    # holder and, failing that, ALWAYS for the whole-company holder —
    # whatever the role's `fallback_to_company` says (owner decision D4; the
    # People & backups grid already promises "Covered by …" for every role).
    # Nobody at either → the request stops and names the unit.

    def _grouping_unit_facts(self, definition, employee, on_date=None):
        """The facts a request freezes for its grouping steps: `{}` when the
        route has none (every route before GROUPINGS P3)."""
        refs = sorted({step_grouping_ref(step.get('who'))
                       for step in D.normalise(definition)['steps']} - {0})
        if not refs:
            return {}
        employee = employee or self.env['hr.employee']
        units = {str(ref): grouping_key_for(self.env, ref, employee, on_date)
                 if employee else {'key': '', 'label': ''} for ref in refs}
        return {'approval_unit_keys': {'value': units},
                'approval_unit_employee': {'value': employee.id or False}}

    def _frozen_unit(self, who, ctx, on_date=None):
        """`(key, label)` of the person's unit in the grouping this step
        looks at, as frozen on the request. A unit merged away since is
        re-asked ONCE for the person's current unit."""
        ref = step_grouping_ref(who)
        facts = ctx.get('facts') or {}
        frozen = D.fact_value(facts, 'approval_unit_keys')
        found = frozen.get(str(ref)) if isinstance(frozen, dict) else None
        found = found if isinstance(found, dict) else {}
        key, label = found.get('key') or '', found.get('label') or ''
        if key and not grouping_key_live(self.env, ref, key):
            employee_id = D.fact_value(facts, 'approval_unit_employee')
            employee = self.env['hr.employee'].sudo().browse(
                employee_id if type(employee_id) is int else []).exists()
            fresh = grouping_key_for(self.env, ref, employee, on_date) \
                if employee else {'key': '', 'label': ''}
            key, label = fresh['key'], fresh['label']
        return key, label

    def _grouping_holder(self, who, role, ctx, company, on_date):
        """`(row, via_label, unit key, unit label)`: the unit's own holder,
        else the whole-company one. Two separate lookups, so
        `responsibility.resolve` and its fallback rule stay untouched."""
        Resp = self.env['biz.approval.responsibility']
        key, label = self._frozen_unit(who, ctx, on_date)
        if key:
            row, via = Resp.resolve(company, role, [key], on_date)
            if row:
                return row, via, key, label
        row, via = Resp.resolve(company, role, [''], on_date)
        return row, via, key, label

    def _grouping_gap_message(self, role, key, label):
        if key:
            return _("Nobody is the %(role)s for %(unit)s, and nobody is "
                     "named for the whole company.", role=role.name,
                     unit=label or _('their unit'))
        return _("Nobody holds \"%(role)s\" for %(where)s yet.",
                 role=role.name, where=_('the whole company'))

    def _resolve_grouping_step(self, who, role, ctx, company, on_date):
        row, via_label, key, label = self._grouping_holder(
            who, role, ctx, company, on_date)
        if not row:
            return [], {
                'level': 'block', 'code': 'person_missing',
                'msg': self._grouping_gap_message(role, key, label),
                'fixes': [{'label': _('Choose a person'), 'act': 'assign',
                           'arg': '%s|%s' % (role.key, key),
                           'grouping_id': step_grouping_ref(who)}]}
        if key and not row.scope_key:
            via = _("%(role)s · whole-company cover for %(unit)s",
                    role=role.name, unit=label or _('their unit'))
        else:
            via = _("%(role)s for %(where)s", role=role.name, where=via_label)
        if role.is_pool:
            return self._people_payload(row._members().ids, via,
                                        pool=True), None
        return self._people_payload(
            row.user_id.ids, via, backup=row.backup_user_id), None

    def _grouping_step_rows(self, step, company, on_date=None):
        """Per unit of the step's grouping: who it would go to and how.

        `[{key, unit, people, via, user_ids, who}]` where `via` is `unit`
        (the unit's own holder), `company` (whole-company cover), `gap`
        (nobody anywhere and somebody works there) or `empty` (nobody
        anywhere, but nobody works there either — never a gap, P2 dev. 3).
        The `key ''` row is the people in no unit."""
        who = step.get('who') or {}
        ref = step_grouping_ref(who)
        role = self.env['biz.approval.role'].sudo().search(
            [('key', '=', who.get('role'))], limit=1)
        if not ref or not role:
            return []
        on_date = on_date or fields.Date.context_today(self)
        Resp = self.env['biz.approval.responsibility']
        whole, _via = Resp.resolve(company, role, [''], on_date)

        def people_of(row):
            users = row._members() if role.is_pool else row.user_id
            return users.filtered('active')

        out = []
        for unit in grouping_catalogue(self.env, ref, company):
            key = unit.get('key') or ''
            people = int(unit.get('people') or 0)
            own = Resp.browse()
            if key:
                own, _via = Resp.resolve(company, role, [key], on_date)
                if own and (own.scope_key or '') != key:
                    own = Resp.browse()
            if own:
                via, users = 'unit', people_of(own)
            elif whole:
                via, users = 'company', people_of(whole)
            else:
                via, users = ('gap' if people else 'empty'), \
                    self.env['res.users']
            out.append({'key': key, 'unit': unit.get('label') or '',
                        'people': people, 'via': via,
                        'user_ids': users.ids,
                        'who': ', '.join(users.mapped('name'))})
        return out

    def _eligible_people(self, sg, ctx, step, people, previous=()):
        """Resolve an opt-in rule identically in a preview, submission and retry.
        Removing a member of a joint approval must never reduce its quorum."""
        kept, excluded, used = [], [], set()
        for person in people:
            uid = person['user_id']
            match = S.evaluate(sg, ctx, uid, previous)
            if match['stop']:
                excluded.append({'user_id': uid, 'name': person['name'], 'why': match['stop']})
                backup = person.get('backup_user_id')
                if not backup or S.evaluate(sg, ctx, backup, previous)['stop']:
                    continue
                replacement = self._people_payload([backup], _('Backup for %s', person['name']))
                if not replacement:
                    continue
                person = replacement[0]
                uid = backup
            if not person['active'] or uid in used:
                continue
            used.add(uid)
            kept.append(person)
        issue = None
        if not kept or (step['kind'] == 'joint' and len(kept) != len(people)):
            issue = {'level': 'block', 'code': 'no_eligible_approver',
                     'msg': _('There are too few eligible approvers. Name another person or a backup.'),
                     'fixes': []}
        return kept, excluded, issue

    def _conflict_kind(self, uid, ctx):
        if uid and uid == ctx.get('submitter_uid'):
            return 'submitter'
        if uid and uid in (ctx.get('maker_uids') or []):
            return 'maker'
        if uid and uid in (ctx.get('subject_uids') or []):
            return 'subject'
        return None

    #: What a conflict READS like, in the words the trail uses.
    _CONFLICT_PHRASE = {
        'submitter': 'sent this in',
        'maker': 'prepared this',
        'subject': 'this is about them',
    }

    def _conflict_phrase(self, kind):
        return {
            'submitter': _('sent this in'),
            'maker': _('prepared this'),
            'subject': _('this is about them'),
        }.get(kind, '')

    def _conflict_swap(self, people, ctx, safeguards):
        """The person a route names is sometimes the person who sent it in.

        THE COMMONEST DEAD END THERE IS. A small company has one payroll
        manager; they change a statutory rate, the route says "payroll
        manager", and the seat lands on the person who just pressed the
        button. `decide` then refuses them their own approval — correctly —
        and refuses their DELEGATE too, because a hand-over must never be a
        way round the rule. Nobody at all can move it, and nothing on the
        screen says why.

        So the swap happens where the seat is BUILT, not where it is refused:
        if the holder conflicts and there is an admin-set BACKUP who does not,
        the backup takes the seat and both the seat and the trail say why.

        ONLY THE BACKUP, NEVER A DELEGATE. A backup is named in People &
        backups by whoever looks after approvals; a delegation is the
        time-boxed "I'm away" cover a person sets for themselves. Letting the
        second stand in here would let anybody hand their own conflict to a
        friend — which is exactly what `decide` refuses. The backup comes off
        `biz.approval.responsibility.backup_user_id` and nowhere else.

        NEVER BLOCKS. Where there is no usable backup the holder keeps the
        seat and the caller gets a warning naming People & backups: the
        business decides, the app says what it thinks (the flexibility
        ruling).
        """
        if not safeguards.get('independent'):
            return people, []
        if people and all(p.get('pool') for p in people):
            return self._conflict_pool(people, ctx)
        out, notes = [], []
        for person in people:
            kind = self._conflict_kind(person['user_id'], ctx)
            if not kind:
                out.append(person)
                continue
            why = self._conflict_phrase(kind)
            backup = person.get('backup_user_id')
            if backup and not self._conflict_kind(backup, ctx):
                swapped = self._people_payload(
                    [backup],
                    _("%(backup)s holds this one because %(holder)s %(why)s",
                      backup=self.env['res.users'].sudo().browse(
                          backup).name or '',
                      holder=person['name'], why=why))
                if swapped:
                    out += swapped
                    notes.append({
                        'code': 'conflict_backup',
                        'msg': _("%(backup)s was asked instead of "
                                 "%(holder)s, because %(holder)s %(why)s.",
                                 backup=swapped[0]['name'],
                                 holder=person['name'], why=why),
                    })
                    continue
            out.append(person)
            notes.append({
                'code': 'conflict_no_backup',
                'msg': _("%(holder)s %(why)s and is the only person named "
                         "for this step, so nobody can approve it yet. Name a "
                         "backup for them in People & backups, or move this "
                         "one to somebody else.",
                         holder=person['name'], why=why),
            })
        return out, notes

    def _conflict_pool(self, people, ctx):
        """The independence rule for a GROUP ("any one of them", P8).

        A member who sent this in, prepared it or is what it is about steps
        aside and the others decide — their seat is simply not made, so they
        are never told "your turn" for something they may not approve. Only
        when EVERY member was part of it do they all keep their seats, with
        one plain note on the request saying nobody can approve it yet: a
        warning, never a block (the flexibility ruling), and never a silent
        deadlock.
        """
        clear, conflicted = [], []
        for person in people:
            kind = self._conflict_kind(person['user_id'], ctx)
            if kind:
                conflicted.append((person, kind))
            else:
                clear.append(person)
        if not conflicted:
            return people, []
        if clear:
            notes = []
            for person, kind in conflicted:
                notes.append({
                    'code': 'conflict_pool',
                    'msg': _("%(holder)s %(why)s, so the others in the group "
                             "decide this step.", holder=person['name'],
                             why=self._conflict_phrase(kind)),
                })
            return clear, notes
        if len(people) == 1:
            # the owner's case (2026-12-10): a group of ONE whose only person
            # sent in their own request — said plainly on the request, never
            # a silent wait
            person, kind = conflicted[0]
            return people, [{
                'code': 'conflict_no_backup',
                'msg': _("%(name)s is the only person in the group for this "
                         "step and %(why)s, so nobody can approve it yet. Add "
                         "a second person to the group in People & backups.",
                         name=person['name'],
                         why=self._conflict_phrase(kind)),
            }]
        return people, [{
            'code': 'conflict_no_backup',
            'msg': _("Everyone named for this step was part of this request "
                     "(%(names)s), so nobody can approve it yet. Add somebody "
                     "else to the group in People & backups, or move this one "
                     "to somebody else.",
                     names=', '.join(p['name'] for p in people)),
        }]

    def _independence_issue(self, safeguards, step, people, ctx):
        if not safeguards.get('independent'):
            return None
        if people and all(p.get('pool') for p in people) and any(
                not self._conflict_kind(p['user_id'], ctx) for p in people):
            # a group: somebody in it was not part of this, so they decide
            return None
        for person in people:
            kind = self._conflict_kind(person['user_id'], ctx)
            if not kind:
                continue
            phrase = {
                'submitter': _('sent this in'),
                'maker': _('prepared this'),
                'subject': _('this is about them'),
            }[kind]
            if (safeguards.get('self_exception') or {}).get('enabled'):
                return {'level': 'warn', 'code': 'self_exception',
                        'msg': _("%(name)s %(why)s. With a written reason "
                                 "they may still decide, and it is marked in "
                                 "the trail.", name=person['name'],
                                 why=phrase), 'fixes': []}
            fixes = []
            if person.get('backup_user_id'):
                fixes.append({'label': _('Use the backup instead'),
                              'act': 'use_backup',
                              'arg': str(person['backup_user_id'])})
            fixes.append({'label': _('Turn the independence rule off'),
                          'act': 'independence_off', 'arg': ''})
            return {'level': 'block', 'code': 'self',
                    'msg': _("%(name)s %(why)s and cannot also decide this "
                             "step while the independence rule is on.",
                             name=person['name'], why=phrase),
                    'fixes': fixes}
        return None

    def _repeated_issue(self, step, people, previous):
        """Same person twice in a row: send it to the backup, or say so."""
        if len(people) != 1:
            return people, None
        person = people[0]
        if person['user_id'] not in previous:
            return people, None
        backup = person.get('backup_user_id')
        if backup and backup not in previous:
            replacement = self._people_payload(
                [backup], _("Backup for %s (they already decided an earlier "
                            "step)", person['name']))
            return replacement, {
                'level': 'warn', 'code': 'repeat',
                'msg': _("%s already decides an earlier step, so this one "
                         "goes to their backup.", person['name']),
                'fixes': []}
        return people, {
            'level': 'warn', 'code': 'repeat_no_backup',
            'msg': _("%s already decides an earlier step and has no backup, "
                     "so they would be asked twice.", person['name']),
            'fixes': [{'label': _('Name a backup'), 'act': 'assign',
                       'arg': ''}]}

    # ------------------------------------------------------------ due dates
    def _due_for(self, company, safeguards, index, base=None):
        due = (safeguards or {}).get('due') or {}
        kind = due.get('kind') or 'none'
        if kind in ('none', 'per_request'):
            return False
        now = base or fields.Datetime.now()
        if kind == 'working_days':
            days = max(int(due.get('days') or 1), 0) * max(index, 1)
            calendar = self.env['resource.calendar'].browse(
                due.get('calendar_id')).exists() or company.resource_calendar_id
            if calendar and hasattr(calendar, 'plan_days'):
                try:
                    aware = pytz.utc.localize(now)
                    planned = calendar.plan_days(days, aware,
                                                 compute_leaves=True)
                    if planned:
                        return planned.astimezone(pytz.utc).replace(
                            tzinfo=None)
                except Exception:  # noqa: BLE001 — a calendar must never stop
                    _logger.exception('approval due date: calendar failed')
            return now + timedelta(days=days)
        if kind == 'calendar_day':
            day = max(min(int(due.get('day') or 15), 28), 1)
            tz = pytz.timezone(company.partner_id.tz or self.env.user.tz
                               or 'UTC')
            local = pytz.utc.localize(now).astimezone(tz)
            target = local.replace(day=day, hour=17, minute=0, second=0,
                                   microsecond=0)
            if target <= local:
                month = local.month + 1
                year = local.year + (1 if month > 12 else 0)
                month = 1 if month > 12 else month
                target = tz.localize(datetime.combine(
                    datetime(year, month, day).date(), time(17, 0)))
            return target.astimezone(pytz.utc).replace(tzinfo=None)
        return False

    # ============================================================== publish
    @api.model
    def validate_for_publish(self, version_id):
        """Everything that would stop or worry a publisher, in one answer."""
        self._require_config()
        version = self.env['biz.approval.workflow.version'].browse(
            int(version_id))
        version.check_access('read')
        return self._validate_definition_for_publish(version.workflow_id, version.definition)

    def _validate_definition_for_publish(self, workflow, definition):
        """Check a proposed definition without creating or modifying a draft."""
        process = workflow.process_id
        capabilities = self._capabilities_of(process)
        result = D.validate(definition, capabilities, env=self.with_company(workflow.company_id).env)
        S.validate(D.normalise(definition)['safeguards'], self.env, workflow.company_id)
        if process.key == 'records_bank' and not (definition.get('safeguards') or {}).get('approval_rules'):
            result['warnings'].append({'step': None, 'code': 'bank_previous',
                'message': _('Bank details still require a second person. Select a preset in Safeguards to change this.')})
        errors = list(result['errors'])
        warnings = list(result['warnings'])

        if process.key == 'records_bank':
            for warning in warnings:
                if warning['code'] == 'personal_allowed':
                    warning['message'] = _('An authorised approver can approve changes to their own bank account.')
        if process.key == 'records_bank' and any(w['code'] == 'fast_lane' for w in warnings) and (
                definition.get('safeguards') or {}).get('approval_rules'):
            warnings.append({'code': 'bank_auto', 'step': None,
                             'message': _('Bank details will be saved without anyone checking them.')})
        if process.money and any(w['code'] == 'single_person'
                                 for w in warnings):
            warnings.append({
                'code': 'money_single_person', 'step': None,
                'message': _("Money leaves the company on this one and only "
                             "one person signs it off. Two people are the "
                             "usual safeguard.")})

        # a tie at publish time is a structural error, not a warning
        Binding = self.env['biz.approval.binding'].sudo()
        for binding in Binding.search([('workflow_id', '=', workflow.id),
                                       ('active', '=', True)]):
            clash = Binding.search([
                ('id', '!=', binding.id),
                ('company_id', '=', binding.company_id.id),
                ('process_id', '=', binding.process_id.id),
                ('scope_key', '=', binding.scope_key or ''),
                ('kind_key', '=', binding.kind_key or ANY_KIND),
                ('active', '=', True),
            ])
            clash = clash.filtered(lambda b: b._overlaps(binding))
            if clash:
                errors.append({
                    'code': 'ambiguous_route', 'step': None,
                    'message': _("\"%s\" covers the same place and kind of "
                                 "request as this one. End or narrow one of "
                                 "them first.", clash[0].workflow_id.name)})

        # whole coverage: every place this process happens needs its people.
        #
        # SKIPPED WHILE A DEFAULT ROUTE IS BEING LAID, and only then. The scan
        # asks every adapter for every place its process happens and resolves
        # every step against each of them — which is the right question for a
        # person about to publish, and the wrong one fifteen times over for an
        # install hook that confirms every warning anyway. Making a company
        # used to take half a minute of pure arithmetic nobody would ever
        # read. The publisher's own press still runs it; the seed records that
        # it did not, with the code that has always meant exactly that.
        coverage = ({'ran': False, 'rows': []}
                    if self.env.context.get('approval_skip_coverage')
                    else self._coverage_scan_definition(workflow, definition))
        if coverage.get('ran'):
            for row in coverage['rows']:
                for issue in row['issues']:
                    warnings.append({
                        'code': 'coverage_gap:%s' % (row['scope_key'] or
                                                     'company'),
                        'step': issue.get('step'),
                        'message': _("%(where)s: %(what)s Requests from there "
                                     "will be stuck until someone is named.",
                                     where=row['label'], what=issue['msg'])})
        else:
            warnings.append({
                'code': 'coverage_not_run', 'step': None,
                'message': _("The whole-coverage check could not run for this "
                             "kind of request, so one good example is all "
                             "there is.")})

        # a step with no backup is worth knowing about before it is late
        for step in D.decision_steps(definition):
            who = step.get('who') or {}
            if who.get('mode') != 'role':
                continue
            role = self.env['biz.approval.role'].sudo().search(
                [('key', '=', who.get('role'))], limit=1)
            if not role or role.is_pool:
                continue
            holders = self.env['biz.approval.responsibility'].sudo().search([
                ('company_id', '=', workflow.company_id.id),
                ('role_id', '=', role.id), ('active', '=', True)])
            if holders and not any(h.backup_user_id for h in holders):
                warnings.append({
                    'code': 'no_backup:%s' % step['key'],
                    'step': step.get('title'),
                    'message': _("\"%s\" has nobody named as a backup, so a "
                                 "holiday will hold it up.",
                                 step.get('title') or role.name)})
        return {'errors': errors, 'warnings': warnings}

    def _capabilities_of(self, process):
        model = process.model_name
        if model and model in self.env \
                and getattr(self.env[model], '_approval_process_key', None):
            return self.env[model]._approval_capabilities()
        return {}

    @api.model
    def coverage_scan(self, version_id):
        """Run the route against every place the process happens."""
        self._require_config()
        version = self.env['biz.approval.workflow.version'].browse(
            int(version_id))
        version.check_access('read')
        return self._coverage_scan_definition(version.workflow_id, version.definition)

    def _coverage_scan_definition(self, workflow, definition):
        process = workflow.process_id
        model = process.model_name
        if not (model and model in self.env
                and getattr(self.env[model], '_approval_process_key', None)):
            return {'ran': False, 'rows': []}
        scopes = self.env[model]._approval_coverage_scopes(
            workflow.company_id)
        d = D.normalise(definition)
        on_date = fields.Date.context_today(self)
        rows = []
        # GROUPINGS P3: a grouping step does not depend on where the request
        # was scoped, only on the person's unit — it is asked per UNIT below,
        # once, for every step included somewhere.
        grouping_steps = {}
        for scope in scopes:
            ctx = {
                'company_id': workflow.company_id.id,
                'scope_keys': scope.get('scope_keys')
                or [scope.get('scope_key') or '', ''],
                'scope_label': scope.get('label'),
                'kind_key': scope.get('kind_key') or ANY_KIND,
                'facts': scope.get('facts') or {},
            }
            issues = []
            for step in D.decision_steps(d):
                if not self._step_included(d, step, ctx)[0]:
                    continue
                if step['kind'] == 'fast':
                    continue
                if step['who'].get('mode') == 'country':
                    # A division or scheme is not an employee. Check its named seats;
                    # a real request resolves and checks its own employee's manager.
                    for code in step['who'].get('countries') or {}:
                        example = dict(ctx, facts=dict(ctx['facts'], approval_work_country=code))
                        _, issue = self._resolve_step_people(step, example, workflow.company_id, on_date)
                        if issue:
                            issues.append({'step': step.get('title'), 'msg': issue['msg']})
                    continue
                if step_grouping_ref(step['who']):
                    grouping_steps.setdefault(step['key'], step)
                    continue
                if step['who'].get('mode') in ('adapter', 'manager', 'skip'):
                    # LEAVESETUP P1: like a manager step, the person depends
                    # on the record, not on the place — a real request
                    # resolves (or stops on) its own.
                    continue
                people, issue = self._resolve_step_people(
                    step, ctx, workflow.company_id, on_date)
                if issue and issue['level'] == 'block':
                    issues.append({'step': step.get('title'),
                                   'msg': issue['msg']})
            rows.append({
                'scope_key': scope.get('scope_key') or '',
                'label': scope.get('label') or _('the whole company'),
                'headcount': scope.get('headcount') or 0,
                'issues': issues,
            })
        if grouping_steps:
            rows += self._grouping_coverage_rows(
                list(grouping_steps.values()), workflow.company_id, on_date)
        return {'ran': True, 'rows': rows}

    def _grouping_coverage_rows(self, steps, company, on_date):
        """One coverage row per unit of each grouping a step looks at; an
        issue only where a request would really stop (nobody in the unit,
        nobody for the whole company, and somebody works there)."""
        by_place = {}
        for step in steps:
            ref = step_grouping_ref(step['who'])
            role = self.env['biz.approval.role'].sudo().search(
                [('key', '=', step['who'].get('role'))], limit=1)
            for unit in self._grouping_step_rows(step, company, on_date):
                place = by_place.get((ref, unit['key']))
                if place is None:
                    place = by_place[(ref, unit['key'])] = {
                        'scope_key': unit['key'],
                        'label': unit['unit'] or _('the whole company'),
                        'headcount': unit['people'],
                        'issues': [],
                        'grouping_id': ref,
                    }
                if unit['via'] == 'gap':
                    place['issues'].append({
                        'step': step.get('title'),
                        'msg': self._grouping_gap_message(
                            role, unit['key'], unit['unit'])})
                elif unit['via'] == 'empty' and not place['issues']:
                    place['note'] = _('Nobody works here yet.')
        return list(by_place.values())

    @api.model
    @engine_door
    def publish(self, version_id, expected_draft_revision=None,
                effective_from=None, reason=None, confirmations=None):
        """Make a draft the one future requests follow."""
        self._require_publish()
        Version = self.env['biz.approval.workflow.version']
        version = Version.browse(int(version_id))
        version.check_access('write')
        self.env.cr.execute('SELECT id FROM biz_approval_workflow_version WHERE id = %s FOR UPDATE', [version.id])
        version.invalidate_recordset()
        if version.status != 'draft':
            raise UserError(_("Only a draft can be published."))
        if expected_draft_revision is not None \
                and int(expected_draft_revision) != version.draft_revision:
            raise UserError(_(
                "This workflow changed while you were looking at it. Open it "
                "again to see the latest before publishing."))
        checks = self.validate_for_publish(version.id)
        if checks['errors']:
            raise UserError(_(
                "This cannot be published yet:\n%s",
                '\n'.join('• %s' % e['message'] for e in checks['errors'])))
        confirmed = {c.get('code') for c in (confirmations or [])
                     if isinstance(c, dict)}
        confirmed |= {c for c in (confirmations or []) if isinstance(c, str)}
        missing = [w for w in checks['warnings'] if w['code'] not in confirmed]
        if missing:
            raise UserError(_(
                "Please confirm these before publishing:\n%s",
                '\n'.join('• %s' % w['message'] for w in missing)))
        stamp = fields.Datetime.now()
        stored = []
        by_code = {w['code']: w for w in checks['warnings']}
        for code in confirmed:
            if code not in by_code:
                continue
            stored.append({
                'code': code, 'text': by_code[code]['message'],
                'user_id': self.env.uid, 'user_name': self.env.user.name,
                'stamp': fields.Datetime.to_string(stamp),
            })
        workflow = version.workflow_id
        previous = workflow.published_version_id
        effective = fields.Datetime.to_datetime(effective_from) or stamp
        # the version is still a draft at this point, so the immutability
        # guard lets this one write through — and nothing after it
        version.write({
            'status': 'published',
            'published_by_uid': self.env.uid,
            'published_at': stamp,
            'effective_from': effective,
            'publish_reason': reason or '',
            'confirmations': stored,
            'fingerprint': D.fingerprint(version.definition),
            'schema_version': D.SCHEMA_VERSION,
        })
        if previous and previous.id != version.id:
            previous.sudo().write({'status': 'superseded'})
        self.env['biz.approval.event']._log(
            'published',
            _("%(who)s published \"%(name)s\" version %(rev)s",
              who=self.env.user.name, name=workflow.name,
              rev=version.revision),
            company=workflow.company_id, workflow=workflow,
            payload={'version_id': version.id, 'revision': version.revision,
                     'reason': reason or '',
                     'confirmations': [c['code'] for c in stored]})
        return {'version_id': version.id, 'revision': version.revision,
                'published_at': fields.Datetime.to_string(stamp)}

    # =============================================================== submit
    @api.model
    @engine_door
    def submit(self, record, res_id=None, idempotency_key=None):
        """Send a record in for approval and open the first step."""
        record = self._as_record(record, res_id)
        record.check_access('write')
        if idempotency_key:
            existing = self.env['biz.approval.request'].sudo().search(
                [('idempotency_key', '=', idempotency_key)], limit=1)
            if existing:
                return self._request_payload(existing)
        record._approval_validate()
        process = record._approval_process()
        ctx = record._approval_context()
        company = self.env['res.company'].browse(int(ctx['company_id']))
        binding, version, trace, error = self._resolve_binding(
            company, process, ctx.get('scope_keys'), ctx.get('kind_key'))
        if error:
            raise UserError(error['message'])
        d = D.normalise(version.definition)
        if d['safeguards'].get('approval_rules') and hasattr(record, '_approval_policy_context'):
            ctx = record._approval_policy_context(ctx, d['safeguards'])
        if any(step['who'].get('mode') == 'country' for step in d['steps']):
            employee = self._country_route_employee(record, ctx, company)
            ctx['facts'] = dict(ctx.get('facts') or {},
                                approval_work_country={'value': getattr(employee, 'payroll_country', False) or ''},
                                approval_country_employee={'value': employee.id or False})
        if any(step_grouping_ref(step['who']) for step in d['steps']):
            # GROUPINGS P3 — the same person the country rule follows (the
            # subject; a batch's preparer), their unit frozen per grouping.
            employee = self._country_route_employee(record, ctx, company)
            ctx['facts'] = dict(ctx.get('facts') or {}, **self._grouping_unit_facts(
                d, employee, fields.Date.to_date(ctx.get('scope_date'))
                or fields.Date.context_today(self)))
        self._check_route_facts(record, d, ctx)
        attempt = 1 + self.env['biz.approval.request'].sudo().search_count([
            ('res_model', '=', record._name), ('res_id', '=', record.id)])
        maker_uids = [u for u in (ctx.get('maker_uids') or []) if u]
        request = self.env['biz.approval.request'].create({
            'title': ctx.get('title') or record.display_name,
            'process_id': process.id,
            'company_id': company.id,
            'res_model': record._name,
            'res_id': record.id,
            'attempt': attempt,
            'source_revision': ctx.get('source_revision') or '',
            'scope_keys': list(ctx.get('scope_keys') or []),
            'scope_label': ctx.get('scope_label') or '',
            'kind_key': ctx.get('kind_key') or ANY_KIND,
            'facts': ctx.get('facts') or {},
            'amount': ctx.get('amount') or 0.0,
            'currency_id': ctx.get('currency_id') or False,
            'maker_uids': maker_uids,
            'maker_user_ids': [(6, 0, maker_uids)],
            'submitter_uid': ctx.get('submitter_uid') or self.env.uid,
            'subject_uids': list(ctx.get('subject_uids') or []),
            'subject_user_ids': [(6, 0, [u for u in
                                         (ctx.get('subject_uids') or []) if u])],
            'binding_id': binding.id,
            'version_id': version.id,
            'state': 'pending',
            'submitted_at': fields.Datetime.now(),
            'confirmations': version.confirmations or [],
            'idempotency_key': idempotency_key or False,
        })
        record._approval_freeze(request)
        # `approval_request_id` is computed with `@api.depends()` — no
        # dependencies at all, deliberately, so it is worked out on every read
        # and can never disagree with the record. The price is that nothing
        # invalidates it: a caller that read it BEFORE submitting (every
        # adapter's door does, to refuse a second press) has False in the cache
        # and would still have False afterwards. One invalidation here, rather
        # than one in every adapter and one forgotten.
        record.invalidate_recordset(['approval_request_id', 'approval_state'])
        blocked = self._build_steps(request, d, ctx, record)
        active = request.step_ids.filtered(
            lambda s: s.included and s.kind != 'notify')
        fast = (not active) or any(s.kind == 'fast' for s in active)
        self.env['biz.approval.event']._log(
            'submitted', _("%(who)s sent \"%(what)s\" in for approval",
                           who=self.env.user.name, what=request.title),
            company=company, request=request,
            payload={'attempt': attempt, 'version_id': version.id})
        if fast:
            request.write({'state': 'approved'})
            self._run_apply(request, record)
            return self._request_payload(request)
        if blocked:
            request.write({'state': 'blocked', 'block_reason': blocked})
            self.env['biz.approval.event']._log(
                'blocked', _("\"%(what)s\" cannot go ahead: %(why)s",
                             what=request.title, why=blocked),
                company=company, request=request)
            return self._request_payload(request)
        self._activate_next(request)
        return self._request_payload(request)

    def _as_record(self, record, res_id=None):
        if isinstance(record, models.BaseModel):
            record.ensure_one()
            return record
        if isinstance(record, str) and res_id:
            if record not in self.env:
                raise UserError(_("That kind of record is not part of this "
                                  "app."))
            found = self.env[record].browse(int(res_id)).exists()
            if not found:
                raise UserError(_("That record no longer exists."))
            return found
        raise UserError(_("Nothing was given to send in for approval."))

    def _check_route_facts(self, record, definition, ctx):
        for step in definition['steps']:
            key = (step.get('condition') or {}).get('fact')
            if key and D.fact_value(ctx.get('facts'), key) is None:
                spec = (record._approval_capabilities().get('facts') or {}).get(key, {})
                if spec.get('required_for_condition'):
                    raise UserError(_("Set the destination country and the employee’s country of work before sending this trip."))

    def _build_steps(self, request, d, ctx, record):
        """Create every step and, for the included ones, its seats."""
        Step = self.env['biz.approval.request.step']
        Seat = self.env['biz.approval.request.seat']
        company = request.company_id
        on_date = fields.Date.to_date(ctx.get('scope_date')) \
            or fields.Date.context_today(self)
        sg = d['safeguards']
        ctx = dict(ctx, approval_rules=sg.get('approval_rules'))
        previous = []
        block_reason = ''
        notes = []
        index = 0
        for sequence, step in enumerate(d['steps'], start=1):
            kind = step['kind']
            included, reason = (True, '')
            if kind not in ('notify', 'fast'):
                included, reason = self._step_included(d, step, ctx, record=record)
            row = Step.create({
                'request_id': request.id,
                'company_id': company.id,
                'key': step['key'],
                'sequence': sequence * 10,
                'title': step['title'],
                'kind': kind,
                'included': included,
                'include_reason': reason,
                'status': 'pending' if included else 'skipped',
            })
            if kind == 'notify' and included:
                # A "tell someone" step really does tell them. It creates no
                # seat and waits for nobody — but a step that says the HR lead
                # will hear about this and then tells nobody is a sentence on a
                # screen that is not true.
                self._notify_step(request, step, ctx, company, on_date,
                                  record, row)
                continue
            if not included or kind in ('notify', 'fast'):
                continue
            index += 1
            people, issue = self._resolve_step_people(
                step, ctx, company, on_date, record=record)
            if sg.get('approval_rules') and not (issue and issue['level'] == 'block'):
                people, excluded, issue = self._eligible_people(sg, ctx, step, people, previous)
                for item in excluded:
                    notes.append({'step': step['title'], 'code': 'safeguard',
                                  'msg': _('%(name)s cannot approve. %(why)s',
                                           name=item['name'], why=item['why'])})
            if issue and issue['level'] == 'block':
                row.write({'status': 'blocked',
                           'block_reason': issue['msg']})
                block_reason = block_reason or issue['msg']
                continue
            # THE INDEPENDENCE SWAP COMES FIRST, and the order matters: the
            # repeated-person rule moves a seat because somebody already
            # decided an EARLIER step, and it should be reading the person who
            # will really be asked.
            conflicts = []
            if not sg.get('approval_rules'):
                people, conflicts = self._conflict_swap(people, ctx, sg)
            for note in conflicts:
                notes.append(dict(note, step=step['title']))
            if not sg.get('approval_rules') and sg.get('repeated') == 'different':
                people, _issue = self._repeated_issue(step, people, previous)
            row.write({'due_at': self._due_for(company, sg, index)})
            for person in people:
                user = self.env['res.users'].sudo().browse(person['user_id'])
                Seat.create({
                    'step_id': row.id,
                    'company_id': company.id,
                    'key': 'u%s' % user.id,
                    'user_id': user.id,
                    'acting_user_id': user.id,
                    'resolved_via': person.get('via') or '',
                    'backup_user_id': person.get('backup_user_id') or False,
                    'status': 'open',
                })
            if not sg.get('approval_rules') or len(people) == 1 or kind == 'joint':
                previous += [p['user_id'] for p in people]
        request.write({'seat_notes': notes})
        for note in notes:
            self.env['biz.approval.event']._log(
                'reassigned' if note['code'] == 'conflict_backup' else 'blocked',
                note['msg'], company=company, request=request,
                payload={'code': note['code'], 'step': note.get('step') or ''})
        return block_reason

    def _notify_step(self, request, step, ctx, company, on_date, record, row):
        """Tell the people a "tell someone" step names, and move on.

        Never blocks: a notify step whose responsibility nobody holds is worth
        a log line, not a stuck request — nothing is waiting on it.
        """
        who = step.get('who') or {}
        if who.get('mode') == 'preparer' or not who.get('mode'):
            uids = [ctx.get('submitter_uid')]
        else:
            people, issue = self._resolve_step_people(
                step, ctx, company, on_date, record=record)
            if issue and issue['level'] == 'block':
                row.write({'status': 'skipped',
                           'include_reason': issue['msg']})
                return False
            uids = [p['user_id'] for p in people]
        for uid in [u for u in uids if u]:
            self.env['biz.approval.outbox']._queue(
                'notified', self.env['res.users'].sudo().browse(uid), request,
                payload={'step_title': step.get('title') or ''},
                dedupe='notified-%s-%s-%s' % (request.id, step['key'], uid))
        row.write({'status': 'done', 'decided_at': fields.Datetime.now()})
        return True

    # ------------------------------------------------------- step activation
    def _activate_next(self, request):
        """Open the first step that still needs a decision."""
        waiting = request.step_ids.filtered(
            lambda s: s.included and s.kind not in ('notify', 'fast')
            and s.status in ('pending', 'blocked')).sorted('sequence')
        stuck = waiting.filtered(lambda s: s.status == 'blocked')
        if stuck:
            # a later step nobody can fill must stop the request, never be
            # quietly skipped on the way to "approved"
            request.write({'state': 'blocked',
                           'block_reason': stuck[0].block_reason or _(
                               "Nobody could be found to decide "
                               "\"%s\".", stuck[0].title)})
            return False
        step = waiting[:1]
        if not step:
            return self._complete(request)
        if not step.seat_ids:
            request.write({'state': 'blocked',
                           'block_reason': step.block_reason or _(
                               "Nobody could be found to decide "
                               "\"%s\".", step.title)})
            return False
        sg = D.normalise(request.version_id.definition)['safeguards']
        if sg.get('approval_rules'):
            # Only the actual winner of an earlier any-one step counts.
            for seat in step.seat_ids.filtered(lambda s: s.status == 'open'):
                holder = seat.user_id
                if S.decision(sg, request, step, holder, holder)['stop']:
                    backup = seat.backup_user_id
                    if (backup and backup.active and backup not in step.seat_ids.user_id
                            and not S.decision(sg, request, step, backup, backup)['stop']):
                        seat.write({'user_id': backup.id, 'acting_user_id': backup.id,
                                    'key': 'u%s' % backup.id, 'resolved_via': _('Backup for %s', holder.name)})
                    else:
                        seat.write({'status': 'closed'})
            remaining = step.seat_ids.filtered(lambda s: s.status == 'open')
            if not remaining or (step.kind == 'joint' and len(remaining) != len(step.seat_ids)):
                why = _('Another eligible approver is needed for this step. Name a backup.')
                step.write({'status': 'blocked', 'block_reason': why})
                request.write({'state': 'blocked', 'block_reason': why})
                return False
        # resolve a hand-over at the moment the step opens
        for seat in step.seat_ids.filtered(lambda s: s.status == 'open'):
            cover = self.env['biz.approval.delegation'].covering(
                seat.user_id, request.company_id)
            if cover and sg.get('approval_rules') and (
                    cover in step.seat_ids.acting_user_id
                    or S.decision(sg, request, step, cover, seat.user_id)['stop']):
                cover = False
            if cover and cover != seat.user_id:
                seat.write({'acting_user_id': cover.id,
                            'resolved_via': _("%(via)s · covered by %(who)s",
                                              via=seat.resolved_via or '',
                                              who=cover.name)})
                self.env['biz.approval.outbox']._queue(
                    'covering', cover, request,
                    payload={'step_title': step.title},
                    dedupe='covering-%s-%s-%s' % (request.id, step.id,
                                                  cover.id))
        step.write({'status': 'active',
                    'activated_at': fields.Datetime.now(),
                    'due_at': step.due_at})
        request.write({'current_step_key': step.key,
                       'due_at': step.due_at,
                       'state': 'pending'})
        for seat in step.seat_ids.filtered(lambda s: s.status == 'open'):
            self.env['biz.approval.outbox']._queue(
                'your_turn', seat.acting_user_id, request,
                payload={'step_title': step.title},
                dedupe='your_turn-%s-%s-%s' % (request.id, step.id,
                                               seat.acting_user_id.id))
        self.env['biz.approval.event']._log(
            'step_activated',
            _("\"%(step)s\" is waiting for a decision on \"%(what)s\"",
              step=step.title, what=request.title),
            company=request.company_id, request=request,
            payload={'step_key': step.key})
        return True

    def _complete(self, request):
        """Every step decided — approve, then let the adapter carry it out."""
        request.write({'state': 'approved', 'current_step_key': False,
                       'closed_at': fields.Datetime.now()})
        record = request._record()
        self._run_apply(request, record)
        return True

    def _nobody_asked(self, request):
        """LEAVEUNIFY: was a step of this request left out only because its
        "only when" rule had no answer chosen? Then nobody who should have
        been asked was asked, and the request must not be carried out."""
        request = request.sudo()
        specs = {s['key']: s for s in D.normalise(
            request.version_id.definition)['steps']}
        return any(
            not step.included
            and D.condition_never_true((specs.get(step.key) or {}).get(
                'condition'))
            for step in request.step_ids)

    @engine_door
    def _run_apply(self, request, record=None):
        """Carry out the change, once, under the request lock."""
        record = record if record is not None else request._record()
        if self._nobody_asked(request):
            message = _(
                "Nobody was asked to approve this, because a step's \"only "
                "when\" rule had no answer chosen. Send it again so the "
                "right people are asked.")
            request.write({'state': 'approved', 'block_reason': message})
            self.env['biz.approval.event']._log(
                'blocked', _("\"%(what)s\" was not carried out: %(why)s",
                             what=request.title, why=message),
                company=request.company_id, request=request)
            return False
        try:
            with self.env.cr.savepoint():
                current = (record._approval_context() or {}).get(
                    'source_revision') or ''
                if request.source_revision and current \
                        and current != request.source_revision:
                    raise UserError(_(
                        "This changed after it was sent in, so the approval "
                        "no longer covers it. Send it back and ask for it "
                        "again."))
                record._approval_apply(request)
        except Exception as exc:  # noqa: BLE001 — never half-apply
            self.env.invalidate_all()
            message = exc.args[0] if isinstance(exc, UserError) and exc.args \
                else _("The change could not be carried out. Nothing was "
                       "half-done; it can be tried again.")
            request.write({'state': 'approved', 'block_reason': message})
            self.env['biz.approval.event']._log(
                'blocked',
                _("\"%(what)s\" was approved but could not be carried out: "
                  "%(why)s", what=request.title, why=message),
                company=request.company_id, request=request)
            _logger.warning('approval apply failed on %s: %s',
                            request.id, exc)
            return False
        request.write({'state': 'applied', 'block_reason': False,
                       'closed_at': fields.Datetime.now()})
        self.env['biz.approval.event']._log(
            'applied', _("\"%s\" was carried out", request.title),
            company=request.company_id, request=request)
        # WF2 P2b (D6): an area that tells the person who asked itself
        # declares it; the engine's copy is then left out (kill switch
        # `biz_approval.single_notice`, see single_notice.py).
        if request.submitter_uid and not self._area_tells_requester(
                request, record, 'approved'):
            self.env['biz.approval.outbox']._queue(
                'approved', request.submitter_uid, request,
                dedupe='approved-%s-%s' % (request.id, request.attempt))
        return True

    @api.model
    @engine_door
    def retry_apply(self, request_id):
        request = self._as_request(request_id)
        if not (self._is_admin() or request.submitter_uid.id == self.env.uid):
            raise AccessError(_("You are not allowed to try this again."))
        if request.state != 'approved':
            raise UserError(_("This is not waiting to be carried out."))
        self._run_apply(request)
        return self._request_payload(request)

    # =============================================================== decide
    def _as_request(self, request):
        if isinstance(request, models.BaseModel):
            request.ensure_one()
            return request
        found = self.env['biz.approval.request'].browse(
            int(request)).exists()
        if not found:
            raise UserError(_("That request no longer exists."))
        found.check_access('read')
        return found

    def _lock(self, request):
        # raw SQL sees the table, not the ORM cache: push everything pending
        # down first, or this can block on our own unwritten rows
        self.env.flush_all()
        try:
            self.env.cr.execute(
                'SELECT id FROM biz_approval_request WHERE id = %s '
                'FOR UPDATE NOWAIT', (request.id,))
        except psycopg2.OperationalError:
            raise UserError(_(
                "Someone else is deciding this right now. Give it a moment "
                "and try again."))

    @api.model
    @engine_door
    def decide(self, request, step_key, action, reason=None,
               expected_lock_revision=None, idempotency_key=None,
               exception_grant_id=None):
        """Record one decision, and move the request on."""
        request = self._as_request(request)
        self._lock(request)
        request.invalidate_recordset()
        if idempotency_key:
            done = self.env['biz.approval.decision'].sudo().search(
                [('idempotency_key', '=', idempotency_key)], limit=1)
            if done:
                return self._request_payload(request)
        if expected_lock_revision is not None \
                and int(expected_lock_revision) != request.lock_revision:
            raise UserError(_(
                "This request changed while you were looking at it. Reload to "
                "see the latest."))
        if action not in ('approve', 'return', 'reject'):
            raise UserError(_("That is not something you can do here."))
        if request.state not in _OPEN_STATES:
            raise UserError(_(
                "This request is already finished, so it cannot be decided "
                "again."))
        step = request.step_ids.filtered(
            lambda s: s.key == step_key and s.status == 'active')[:1]
        if not step:
            raise UserError(_("That step is not waiting for a decision."))

        user = self.env.user
        seat = step.seat_ids.filtered(
            lambda s: s.status == 'open' and s.acting_user_id.id == user.id
        )[:1]
        if not seat:
            already = step.seat_ids.filtered(
                lambda s: s.acting_user_id.id == user.id)
            if already:
                raise UserError(_(
                    "You have already given your answer on this step."))
            raise AccessError(_(
                "This step is not waiting for you."))
        if not user.active:
            raise AccessError(_("Your account is no longer in use."))
        record = request._record()
        record.check_access('read')
        if seat.acting_user_id != seat.user_id:
            still = self.env['biz.approval.delegation'].covering(
                seat.user_id, request.company_id)
            if still != seat.acting_user_id:
                raise AccessError(_(
                    "You are no longer covering this seat, so you cannot "
                    "decide it. Someone who looks after approvals can move "
                    "it."))

        # PORTAL3 P3: the record may need more than a press to approve (the
        # last approver of remote work abroad ticks "I approve working from
        # abroad"). Every door reaches this line, so the record decides here.
        # The extra answers travel in the `approval_inputs` context; a door
        # that has none passes nothing and the record refuses if it must.
        if hasattr(record, '_approval_decision_check'):
            record._approval_decision_check(
                request, step, action,
                dict(self.env.context.get('approval_inputs') or {}))

        # ---------------------------------------------------- independence
        sg = D.normalise(request.version_id.definition)['safeguards']
        conflict = None
        grant = self.env['biz.approval.exception.grant']
        outcome = {}
        if action == 'approve' and sg.get('approval_rules'):
            outcome = S.decision(sg, request, step, user, seat.user_id)
            if outcome['stop']:
                raise UserError(_('Another approver must decide. %s', outcome['stop']))
            if outcome['reason'] and not (reason or '').strip():
                raise UserError(_('Open the request in Approvals and give a reason for approving it.'))
            if outcome['personal'] or outcome['prepared']:
                conflict = 'subject' if outcome['personal'] else 'maker'
        elif action == 'approve' and sg.get('independent'):
            ctx = {
                'submitter_uid': request.submitter_uid.id,
                'maker_uids': request.maker_uids or [],
                'subject_uids': request.subject_uids or [],
            }
            conflict = self._conflict_kind(user.id, ctx) \
                or self._conflict_kind(seat.user_id.id, ctx)
            if conflict:
                grant = self.env['biz.approval.exception.grant'].sudo().browse(
                    int(exception_grant_id or 0)).exists()
                if not grant or not grant.permits(request, step, user,
                                                  conflict):
                    raise UserError(_(
                        "You were part of preparing or sending this in, so "
                        "you cannot also approve it. Ask someone else, or ask "
                        "for an exception to be set up."))
                if not (reason or '').strip():
                    raise UserError(_(
                        "Write why you are approving something you were part "
                        "of. It is kept with the decision."))

        decision = self.env['biz.approval.decision'].create({
            'request_id': request.id,
            'company_id': request.company_id.id,
            'step_id': step.id,
            'seat_id': seat.id,
            'step_key': step.key,
            'acting_for_uid': seat.user_id.id
            if seat.user_id != user else False,
            'action': action,
            'reason': reason or '',
            'source_revision': request.source_revision,
            'idempotency_key': idempotency_key or False,
            'exception_grant_id': grant.id if grant else False,
            'conflict_kind': conflict or False,
        })
        request._bump_lock()
        self.env['biz.approval.event']._log(
            'decided',
            _("%(who)s %(did)s \"%(step)s\" on \"%(what)s\"",
              who=user.name, did={'approve': _('approved'),
                                  'return': _('sent back'),
                                  'reject': _('turned down')}[action],
              step=step.title, what=request.title)
            + (_(' (self-approval)') if outcome and conflict else '')
            + (_(' (approved again)') if outcome.get('repeat') else ''),
            company=request.company_id, request=request,
            payload={'step_key': step.key, 'action': action,
                     'decision_id': decision.id, 'version_id': request.version_id.id,
                     'safeguards': outcome})
        if conflict and outcome:
            rules = sg['approval_rules']
            recipient = self.env['res.users'].sudo().browse(rules['notify']).exists() if rules['notify'] else False
            if recipient and recipient.active and not recipient.share and request.company_id in recipient.company_ids:
                self.env['biz.approval.outbox']._queue(
                    'notified', recipient, request, payload={'self_approval': True},
                    dedupe='self-approval-%s' % decision.id)
            if outcome['exception']:
                self.env['biz.approval.event']._log(
                    'exception_used', _('%s used a named exception to approve their work.', user.name),
                    company=request.company_id, request=request,
                    payload={'version_id': request.version_id.id, 'reason': reason})
        if conflict and grant:
            self.env['biz.approval.event']._log(
                'exception_used',
                _("%(who)s approved \"%(step)s\" on \"%(what)s\" using an "
                  "exception", who=user.name, step=step.title,
                  what=request.title),
                company=request.company_id, request=request,
                payload={'grant_id': grant.id, 'conflict': conflict,
                         'reason': reason or ''})
            owner = request.version_id.workflow_id.owner_user_id
            if owner:
                self.env['biz.approval.outbox']._queue(
                    'exception_used', owner, request,
                    payload={'step_title': step.title, 'reason': reason or ''},
                    dedupe='exception_used-%s' % decision.id)

        if action == 'return':
            return self._do_return(request, step, seat, reason, record)
        if action == 'reject':
            return self._do_reject(request, step, seat, reason, record)
        return self._do_approve(request, step, seat)

    def _do_approve(self, request, step, seat):
        seat.write({'status': 'approved'})
        all_required = step.kind == 'joint'
        if all_required:
            outstanding = step.seat_ids.filtered(
                lambda s: s.status == 'open')
            if outstanding:
                return self._request_payload(request)
        else:
            step.seat_ids.filtered(lambda s: s.status == 'open').write(
                {'status': 'closed'})
        step.write({'status': 'done', 'decided_at': fields.Datetime.now()})
        self._activate_next(request)
        self._tell_record_it_moved(request)
        return self._request_payload(request)

    def _tell_record_it_moved(self, request):
        """A decision that did not finish the request still moved it.

        The record hears about the end of a route through `_approval_apply`
        and about a refusal through `_approval_reject`; without this it hears
        nothing about the middle, and a business object with its own status
        ladder (every `biz.approval.chain.mixin` consumer) would sit at
        "sent in" until the very last approver. Deliberately swallowed: a
        consumer that cannot follow its own route must never be able to undo a
        decision a person really made.
        """
        if request.state not in _OPEN_STATES:
            return False
        record = request._record()
        if not record or not hasattr(record, '_approval_advance'):
            return False
        try:
            record._approval_advance(request)
        except Exception:   # noqa: BLE001 — the decision itself always stands
            _logger.exception('approval: %s could not follow its own route',
                              record)
            return False
        return True

    def _do_return(self, request, step, seat, reason, record):
        seat.write({'status': 'returned'})
        step.seat_ids.filtered(lambda s: s.status == 'open').write(
            {'status': 'closed'})
        step.write({'status': 'returned',
                    'decided_at': fields.Datetime.now()})
        request.write({'state': 'returned', 'return_note': reason or '',
                       'closed_at': fields.Datetime.now(),
                       'current_step_key': False})
        record._approval_return(request, reason or '')
        self.env['biz.approval.event']._log(
            'returned', _("\"%(what)s\" was sent back: %(why)s",
                          what=request.title,
                          why=reason or _('no reason given')),
            company=request.company_id, request=request)
        if request.submitter_uid and not self._area_tells_requester(
                request, record, 'returned'):
            self.env['biz.approval.outbox']._queue(
                'returned', request.submitter_uid, request,
                payload={'reason': reason or ''},
                dedupe='returned-%s-%s' % (request.id, request.attempt))
        return self._request_payload(request)

    def _do_reject(self, request, step, seat, reason, record):
        seat.write({'status': 'rejected'})
        step.seat_ids.filtered(lambda s: s.status == 'open').write(
            {'status': 'closed'})
        step.write({'status': 'done', 'decided_at': fields.Datetime.now()})
        request.write({'state': 'rejected', 'return_note': reason or '',
                       'closed_at': fields.Datetime.now(),
                       'current_step_key': False})
        # The record has to hear "no" as well as "change it": without this a
        # turned-down record reads "waiting for approval" for ever.
        try:
            record._approval_reject(request, reason or '')
        except Exception:   # noqa: BLE001 — the decision itself always stands
            _logger.exception('approval: %s could not record its rejection',
                              record)
        self.env['biz.approval.event']._log(
            'rejected', _("\"%(what)s\" was turned down: %(why)s",
                          what=request.title,
                          why=reason or _('no reason given')),
            company=request.company_id, request=request)
        if request.submitter_uid and not self._area_tells_requester(
                request, record, 'rejected'):
            self.env['biz.approval.outbox']._queue(
                'rejected', request.submitter_uid, request,
                payload={'reason': reason or ''},
                dedupe='rejected-%s-%s' % (request.id, request.attempt))
        return self._request_payload(request)

    # ============================================== reassign / cancel / repair
    @api.model
    @engine_door
    def reassign(self, request, seat_key, new_user_id, reason=None):
        request = self._as_request(request)
        owner = request.version_id.workflow_id.owner_user_id
        if not (self._is_admin() or (owner and owner.id == self.env.uid)):
            raise AccessError(_(
                "Only someone who looks after this workflow can move a step "
                "to someone else."))
        if not (reason or '').strip():
            raise UserError(_("Say why you are moving this to someone else."))
        seat = request.seat_ids.filtered(
            lambda s: s.key == seat_key and s.status == 'open')[:1]
        if not seat:
            raise UserError(_("That seat is not waiting for anyone."))
        new_user = self.env['res.users'].browse(int(new_user_id)).exists()
        if not new_user or not new_user.active or new_user.share:
            raise UserError(_("That person cannot be asked to decide this."))
        if request.company_id.id not in new_user.company_ids.ids:
            raise UserError(_(
                "%s does not work in the company this belongs to.",
                new_user.name))
        sg = D.normalise(request.version_id.definition)['safeguards']
        if sg.get('approval_rules') and S.decision(sg, request, seat.step_id, new_user, new_user)['stop']:
            raise UserError(_('The safeguards do not allow this person to approve.'))
        if new_user in seat.step_id.seat_ids.mapped('acting_user_id'):
            raise UserError(_(
                "%s is already on this step.", new_user.name))
        self._lock(request)
        old = seat.acting_user_id
        seat.write({'status': 'reassigned'})
        replacement = self.env['biz.approval.request.seat'].create({
            'step_id': seat.step_id.id,
            'company_id': request.company_id.id,
            'key': 'u%s' % new_user.id,
            'user_id': new_user.id,
            'acting_user_id': new_user.id,
            'resolved_via': _("Moved here by %s", self.env.user.name),
            'status': 'open',
        })
        self.env['biz.approval.decision'].create({
            'request_id': request.id,
            'company_id': request.company_id.id,
            'step_id': seat.step_id.id,
            'seat_id': seat.id,
            'step_key': seat.step_id.key,
            'action': 'reassign',
            'reason': reason,
            'source_revision': request.source_revision,
        })
        request._bump_lock()
        self.env['biz.approval.event']._log(
            'reassigned',
            _("\"%(step)s\" on \"%(what)s\" moved from %(a)s to %(b)s",
              step=seat.step_id.title, what=request.title,
              a=old.name or '', b=new_user.name),
            company=request.company_id, request=request,
            payload={'seat_key': seat_key, 'reason': reason})
        self.env['biz.approval.outbox']._queue(
            'your_turn', new_user, request,
            payload={'step_title': seat.step_id.title},
            dedupe='your_turn-%s-%s-%s' % (request.id, seat.step_id.id,
                                           new_user.id))
        return {'seat_id': replacement.id}

    @api.model
    @engine_door
    def cancel(self, request, reason=None):
        request = self._as_request(request)
        if not (self._is_admin()
                or request.submitter_uid.id == self.env.uid):
            raise AccessError(_(
                "Only the person who sent this in can withdraw it."))
        if request.state not in _OPEN_STATES:
            raise UserError(_("This is already finished."))
        self._lock(request)
        request.seat_ids.filtered(lambda s: s.status == 'open').write(
            {'status': 'closed'})
        request.step_ids.filtered(lambda s: s.status == 'active').write(
            {'status': 'skipped'})
        request.write({'state': 'cancelled', 'current_step_key': False,
                       'closed_at': fields.Datetime.now(),
                       'return_note': reason or ''})
        request._bump_lock()
        self.env['biz.approval.decision'].create({
            'request_id': request.id,
            'company_id': request.company_id.id,
            'action': 'cancel', 'reason': reason or '',
            'source_revision': request.source_revision,
        })
        # The record has to hear it was withdrawn, or a record frozen for its
        # approval stays frozen with nobody left to decide it.
        try:
            record = request._record()
            if record and hasattr(record, '_approval_withdraw'):
                record._approval_withdraw(request, reason or '')
        except Exception:   # noqa: BLE001 — the withdrawal itself always stands
            _logger.exception('approval: request %s could not record its '
                              'withdrawal', request.id)
        self.env['biz.approval.event']._log(
            'cancelled', _("\"%s\" was withdrawn", request.title),
            company=request.company_id, request=request)
        return self._request_payload(request)

    @api.model
    @engine_door
    def restart(self, request, reason=None):
        """LEAVEUNIFY — send a request round again when it was approved with
        nobody asked.

        Only for a request that is approved, was NOT carried out
        (`block_reason`) and carries no approval from any person: nothing
        anybody decided is thrown away. The old attempt is closed as
        withdrawn (kept in its history, with the reason) and the record is
        sent in again on today's route, in the name of the person who sent it
        in the first time. Whoever looks after approvals only.
        """
        request = self._as_request(request)
        if not self._is_admin():
            raise AccessError(_(
                "Only somebody who looks after approvals can send this again."))
        if request.state != 'approved' or not request.block_reason:
            raise UserError(_(
                "Only a request that was approved but not carried out can be "
                "sent again."))
        if request.decision_ids.filtered(lambda d: d.action == 'approve'):
            raise UserError(_(
                "People already approved this one. Use Try again instead, so "
                "their approval is kept."))
        self._lock(request)
        record = request._record()
        if not record.exists():
            raise UserError(_("That record no longer exists."))
        note = reason or _("Approved with nobody asked, so it was sent again.")
        request.seat_ids.filtered(lambda s: s.status == 'open').write(
            {'status': 'closed'})
        request.write({'state': 'cancelled', 'current_step_key': False,
                       'closed_at': fields.Datetime.now(),
                       'return_note': note, 'block_reason': False})
        request._bump_lock()
        self.env['biz.approval.decision'].create({
            'request_id': request.id,
            'company_id': request.company_id.id,
            'action': 'cancel', 'reason': note,
            'source_revision': request.source_revision,
        })
        self.env['biz.approval.event']._log(
            'cancelled', _("\"%s\" was sent again: nobody had been asked",
                           request.title),
            company=request.company_id, request=request,
            payload={'reason': note})
        # sent in again as the person who sent it the first time, so the
        # people asked, the independence rule and the notices are theirs
        sender = request.submitter_uid or self.env.user
        engine = self.with_user(sender).sudo()
        return engine.submit(record.with_user(sender).sudo())

    @api.model
    @engine_door
    def repair(self, request):
        """Try again to find the people a stuck request could not find."""
        request = self._as_request(request)
        self._require_config()
        if request.state != 'blocked':
            raise UserError(_("This request is not stuck."))
        self._repair_blocked(request)
        return self._request_payload(request)

    def _new_route(self, request):
        if (not self._is_admin() or request.state != 'blocked' or request.decision_ids
                or request.step_ids.filtered(lambda s: s.activated_at or s.decided_at)):
            return None
        binding, version, _, error = self._resolve_binding(
            request.company_id, request.process_id, request.scope_keys, request.kind_key)
        if not error and version and version != request.version_id:
            return binding, version
        return None

    @api.model
    @engine_door
    def move_to_published(self, request_id, version_id):
        request = self._as_request(request_id)
        # APPROVAL-LOCK: nobody holds write access on a request any more, so
        # the right is asked for by name. `_new_route` asked it already.
        if not self._is_admin():
            raise AccessError(_(
                "Only somebody who looks after approvals can move this to the "
                "new route."))
        self._lock(request)
        request.invalidate_recordset()
        target = self._new_route(request)
        if not target or target[1].id != version_id:
            raise UserError(_("This request or its route has changed. Open it again."))
        binding, version = target
        record = request._record().exists()
        if not record or record.approval_request_id != request:
            raise UserError(_("This is no longer the current request."))
        current = record._approval_context()
        if (current.get('source_revision') or '') != (request.source_revision or ''):
            raise UserError(_("The original details have changed. Check the request first."))
        ctx = self._ctx_from_request(request)
        ctx['scope_date'] = current.get('scope_date')
        d = D.normalise(version.definition)
        employee = self._country_route_employee(record, ctx, request.company_id)
        facts = dict(ctx['facts'])
        for step in d['steps']:
            key = (step.get('condition') or {}).get('fact')
            if key and key not in facts and key in current.get('facts', {}):
                facts[key] = current['facts'][key]
        facts.update(self._grouping_unit_facts(d, employee, fields.Date.to_date(
            ctx['scope_date']) or fields.Date.context_today(self)))
        if any(s['who'].get('mode') == 'country' for s in d['steps']):
            facts.update(approval_work_country={'value': getattr(employee, 'payroll_country', '')},
                         approval_country_employee={'value': employee.id})
        ctx['facts'] = facts
        self._check_route_facts(record, d, ctx)
        old = request.version_id
        with self.env.cr.savepoint():
            request.step_ids.unlink()
            request.write({'version_id': version.id, 'binding_id': binding.id,
                           'facts': facts, 'confirmations': version.confirmations or [],
                           'block_reason': False, 'state': 'pending'})
            issue = self._build_steps(request, d, ctx, record)
            if issue:
                raise UserError(issue)
            if not request.step_ids.filtered(lambda s: s.included and s.kind not in ('fast', 'notify')):
                raise UserError(_("Choose a route that asks someone to approve this request."))
            self._activate_next(request)
            if request.state != 'pending' or not request.current_step_key:
                raise UserError(_("Nobody could be asked. The original route was kept."))
            request._bump_lock()
            self.env['biz.approval.event']._log(
                'reassigned', _("Moved from v%(old)s to v%(new)s before anyone decided.",
                                old=old.revision, new=version.revision),
                company=request.company_id, request=request,
                payload={'old_version_id': old.id, 'version_id': version.id})
        return True

    @engine_door
    def _repair_blocked(self, request, quiet=False):
        """The re-try behind `repair` and the hourly job — WITHOUT the set-up
        gate, so never reachable over RPC (leading underscore).

        ALL OR NOTHING (APPROVALS P8). Every step that could not find its
        people is resolved again first; only when every one of them now
        resolves are seats made and the request moved on, exactly as at
        submission (the independence rule included). A request that is still
        stuck is left as it was — no seat, no event, no message; the manual
        button (`quiet=False`) only refreshes the sentence when it changed.
        Moving on goes through `_activate_next`, so the people now asked hear
        "your turn" through the one notification path a fresh step uses, and
        its dedupe keys make a second run send nothing.

        Returns True when the request moved on.
        """
        if request.state != 'blocked':
            return False
        self._lock(request)
        request.invalidate_recordset()
        if request.state != 'blocked':
            return False
        record = request._record()
        ctx = self._ctx_from_request(request)
        company = request.company_id
        on_date = fields.Date.context_today(self)
        d = D.normalise(request.version_id.definition)
        by_key = {s['key']: s for s in d['steps']}
        stuck = request.step_ids.filtered(
            lambda s: s.status == 'blocked' or (
                s.status == 'pending' and s.included
                and s.kind not in ('notify', 'fast') and not s.seat_ids)
        ).sorted('sequence')
        plan, still = [], ''
        for step in stuck:
            nobody = step.block_reason or _(
                "Nobody could be found to decide \"%s\".", step.title)
            spec = by_key.get(step.key)
            if not spec:
                still = still or nobody
                continue
            people, issue = self._resolve_step_people(
                spec, ctx, company, on_date, record=record)
            if issue and issue['level'] == 'block':
                still = still or issue['msg']
                continue
            if not people:
                still = still or nobody
                continue
            if d['safeguards'].get('approval_rules'):
                past = request.sudo().decision_ids.filtered(lambda d: d.action == 'approve')
                previous = (past.user_id | past.acting_for_uid).ids
                people, _excluded, problem = self._eligible_people(
                    d['safeguards'], ctx, spec, people, previous)
                if problem:
                    still = still or problem['msg']
                    continue
                notes = []
            else:
                people, notes = self._conflict_swap(people, ctx, d['safeguards'])
            plan.append((step, people, notes))
        if still:
            if not quiet and still != (request.block_reason or ''):
                request.write({'block_reason': still})
            return False
        Seat = self.env['biz.approval.request.seat']
        seat_notes = list(request.seat_notes or [])
        for step, people, notes in plan:
            # Activation may have closed conflicting seats before anyone
            # could vote. Only replace seats on a wholly undecided step.
            if (d['safeguards'].get('approval_rules') and step.status == 'blocked'
                    and step not in request.sudo().decision_ids.step_id):
                step.seat_ids.unlink()
            taken = set(step.seat_ids.mapped('key'))
            for person in people:
                key = 'u%s' % person['user_id']
                if key in taken:
                    continue
                taken.add(key)
                Seat.create({
                    'step_id': step.id,
                    'company_id': company.id,
                    'key': key,
                    'user_id': person['user_id'],
                    'acting_user_id': person['user_id'],
                    'resolved_via': person.get('via') or '',
                    'backup_user_id': person.get('backup_user_id') or False,
                    'status': 'open',
                })
            step.write({'status': 'pending', 'block_reason': False})
            for note in notes:
                seat_notes.append(dict(note, step=step.title))
                self.env['biz.approval.event']._log(
                    'reassigned' if note['code'] == 'conflict_backup'
                    else 'blocked', note['msg'], company=company,
                    request=request,
                    payload={'code': note['code'], 'step': step.title or ''})
        values = {'state': 'pending', 'block_reason': False}
        if seat_notes != list(request.seat_notes or []):
            values['seat_notes'] = seat_notes
        request.write(values)
        request._bump_lock()
        self._activate_next(request)
        if request.state != 'blocked':
            self.env['biz.approval.event']._log(
                'step_activated', _("\"%s\" can go ahead again",
                                    request.title),
                company=company, request=request)
        return request.state != 'blocked'

    #: How many stuck requests one run of the re-try job looks at, oldest
    #: first. Live databases hold a handful; the bound keeps a broken
    #: configuration with thousands from turning an hourly job into a long one.
    _RETRY_BATCH = 200

    @api.model
    @engine_door
    def _cron_retry_stuck(self, limit=None):
        """APPROVALS P8 (owner ruling O2): a request that is stuck because
        nobody could be found tries again by itself — hourly, and once at the
        end of the upgrade (`end-retry_stuck`).

        One cheap count when nothing is stuck. Each request in its own
        savepoint: one that fails is logged and skipped, the rest still go,
        and the job never raises. A request that is still stuck is not
        touched at all (`_repair_blocked(quiet=True)`). Returns how many moved
        on.
        """
        Request = self.env['biz.approval.request'].sudo()
        if not Request.search_count([('state', '=', 'blocked')], limit=1):
            return 0
        ids = Request.search([('state', '=', 'blocked')],
                             order='submitted_at asc, id asc',
                             limit=limit or self._RETRY_BATCH).ids
        engine = self.sudo()
        moved = 0
        for request_id in ids:
            try:
                with self.env.cr.savepoint():
                    if engine._repair_blocked(Request.browse(request_id),
                                              quiet=True):
                        moved += 1
            except Exception as exc:  # noqa: BLE001 — one must not stop all
                self.env.invalidate_all()
                _logger.warning('approval re-try: request %s could not be '
                                'tried again: %s', request_id, exc)
        if moved:
            _logger.info('approval re-try: %s stuck request(s) moved on',
                         moved)
        return moved

    @engine_door
    def _seat_added_members(self, row, added):
        """APPROVALS P8: people ADDED to a group can decide what is already
        waiting for that group, as well as what comes in later.

        Bank signatory (the first group) did nothing here before: a request
        kept the people it was given. Now every open request whose step names
        this responsibility AND resolves to this very row (same company, same
        area) gets a seat for each person added — not on a joint step (that
        would change how many approvals it needs), not for a person who was
        part of the request while the independence rule is on, never twice.
        A step that is waiting now tells them through the usual "your turn";
        a later step tells them when it opens. Removing somebody changes
        nothing already under way: the others in the group still decide it.

        Returns the number of seats made.
        """
        role = row.role_id
        if not role.is_pool or not added:
            return 0
        Step = self.env['biz.approval.request.step'].sudo()
        steps = Step.search([
            ('request_id.state', '=', 'pending'),
            ('request_id.company_id', '=', row.company_id.id),
            ('status', 'in', ('pending', 'active')),
            ('included', '=', True),
            ('kind', 'not in', ('notify', 'fast', 'joint')),
        ])
        if not steps:
            return 0
        Resp = self.env['biz.approval.responsibility'].sudo()
        Seat = self.env['biz.approval.request.seat'].sudo()
        on_date = fields.Date.context_today(self)
        docs, rows_for = {}, {}
        made = 0
        for step in steps:
            request = step.request_id
            version = request.version_id
            if version.id not in docs:
                docs[version.id] = D.normalise(version.definition)
            d = docs[version.id]
            spec = next((s for s in d['steps'] if s['key'] == step.key), None)
            who = (spec or {}).get('who') or {}
            if who.get('mode') != 'role' or who.get('role') != role.key:
                continue
            if who.get('scope') == 'grouping':
                # GROUPINGS P3: the unit's holder, else the whole company's
                ctx = self._ctx_from_request(request)
                found, label, _key, _label = self._grouping_holder(
                    who, role, ctx, row.company_id, on_date)
                if found != row:
                    continue
            else:
                keys = [''] if who.get('scope') == 'company' \
                    else list(request.scope_keys or [])
                if tuple(keys) not in rows_for:
                    rows_for[tuple(keys)] = Resp.resolve(
                        row.company_id, role, keys, on_date)
                found, label = rows_for[tuple(keys)]
                if found != row:
                    continue
            ctx = self._ctx_from_request(request)
            taken = set(step.seat_ids.mapped('key'))
            via = _("%(role)s for %(where)s", role=role.name, where=label)
            for user in added:
                key = 'u%s' % user.id
                if key in taken or not user.active \
                        or not user._can_hold_approval_seat(request.company_id):
                    continue
                if d['safeguards'].get('approval_rules'):
                    if S.decision(d['safeguards'], request, step, user, user)['stop']:
                        continue
                elif d['safeguards'].get('independent') \
                        and self._conflict_kind(user.id, ctx):
                    continue
                taken.add(key)
                acting = user
                if step.status == 'active':
                    cover = self.env['biz.approval.delegation'].covering(
                        user, request.company_id)
                    if cover and cover != user:
                        acting = cover
                Seat.create({
                    'step_id': step.id,
                    'company_id': request.company_id.id,
                    'key': key,
                    'user_id': user.id,
                    'acting_user_id': acting.id,
                    'resolved_via': via if acting == user else _(
                        "%(via)s · covered by %(who)s", via=via,
                        who=acting.name),
                    'status': 'open',
                })
                made += 1
                # somebody free can decide it now: a "nobody can approve it
                # yet" note about this step is no longer true
                notes = [n for n in (request.seat_notes or [])
                         if not (n.get('code') == 'conflict_no_backup'
                                 and n.get('step') == step.title)]
                if notes != list(request.seat_notes or []):
                    request.write({'seat_notes': notes})
                request._bump_lock()
                self.env['biz.approval.event']._log(
                    'reassigned',
                    _("%(who)s was added to %(role)s, so they can decide "
                      "\"%(step)s\" on \"%(what)s\" too", who=user.name,
                      role=role.name, step=step.title, what=request.title),
                    company=request.company_id, request=request,
                    payload={'step_key': step.key, 'user_id': user.id,
                             'code': 'pool_added'})
                if step.status == 'active':
                    self.env['biz.approval.outbox']._queue(
                        'your_turn', acting, request,
                        payload={'step_title': step.title},
                        dedupe='your_turn-%s-%s-%s' % (request.id, step.id,
                                                       acting.id))
        return made

    def _ctx_from_request(self, request):
        """Rebuild the resolver's view of a request from its frozen facts —
        never from the record as it is today."""
        return {
            'company_id': request.company_id.id,
            'scope_keys': request.scope_keys or [],
            'scope_label': request.scope_label or '',
            'kind_key': request.kind_key or ANY_KIND,
            'facts': request.facts or {},
            'amount': request.amount,
            'currency_id': request.currency_id.id,
            'maker_uids': request.maker_uids or [],
            'submitter_uid': request.submitter_uid.id,
            'subject_uids': request.subject_uids or [],
            'process_key': request.process_id.key,
            'approval_rules': S.rules_for(request),
        }

    # ============================================================ escalation
    @api.model
    @engine_door
    def escalate_cron(self):
        """Remind, then escalate, then — only if configured — hand to a
        backup. This never approves anything."""
        now = fields.Datetime.now()
        steps = self.env['biz.approval.request.step'].sudo().search([
            ('status', '=', 'active'), ('due_at', '!=', False),
            ('due_at', '<', now),
        ])
        for step in steps:
            request = step.request_id
            if request.state not in _OPEN_STATES:
                continue
            sg = D.normalise(request.version_id.definition)['safeguards']
            late = sg.get('late') or {}
            remind_after = step.due_at + timedelta(
                days=int(late.get('remind_days') or 1))
            escalate_after = step.due_at + timedelta(
                days=int(late.get('escalate_days') or 2))
            if now >= remind_after and not step.reminded_at:
                for seat in step.seat_ids.filtered(
                        lambda s: s.status == 'open'):
                    self.env['biz.approval.outbox']._queue(
                        'reminder', seat.acting_user_id, request,
                        payload={'step_title': step.title},
                        dedupe='reminder-%s-%s' % (step.id,
                                                   seat.acting_user_id.id))
                step.sudo().write({'reminded_at': now})
                self.env['biz.approval.event']._log(
                    'reminded',
                    _("A reminder went out for \"%(step)s\" on \"%(what)s\"",
                      step=step.title, what=request.title),
                    company=request.company_id, request=request)
            if now >= escalate_after and not step.escalated_at:
                for who in self._escalate_to(request, late):
                    self.env['biz.approval.outbox']._queue(
                        'escalation', who, request,
                        payload={'step_title': step.title},
                        dedupe='escalation-%s-%s' % (step.id, who.id))
                step.sudo().write({'escalated_at': now})
                self.env['biz.approval.event']._log(
                    'escalated',
                    _("\"%(step)s\" on \"%(what)s\" is overdue and was passed "
                      "up", step=step.title, what=request.title),
                    company=request.company_id, request=request)
                if late.get('reassign'):
                    self._late_reassign(request, step)
        return True

    def _escalate_to(self, request, late):
        """Who hears about a step nobody has decided in time.

        WHO OWNS A ROUTE IS NOT WHO CHASES IT. Until now the one and only
        escalation address was `workflow.owner_user_id` — whoever published the
        route, which on a database where the defaults were laid at install time
        is an administrator. That is the right person to tell when a route is
        BROKEN and the wrong one to tell when a manager has been sitting on a
        day-off request for two days: the person who has to do something about
        that is whoever holds the job the business says looks after it.

        So the `late` block may now name a RESPONSIBILITY — `to_role: 'hr_lead'`
        — and the holder for the request's own company is told, with the
        workflow owner as the fallback when nobody holds the seat, so an
        overdue step is never silently unescalated. A route that names no role
        behaves exactly as it always has, which is every route on every
        database today.

        Never the acting approver: they were reminded a day earlier and this
        is the step PAST them. Never a portal user, never an inactive one —
        `_queue` refuses both.
        """
        owner = request.version_id.workflow_id.owner_user_id
        role_key = (late or {}).get('to_role')
        if not role_key:
            return owner
        role = self.env['biz.approval.role'].sudo().search(
            [('key', '=', role_key)], limit=1)
        if not role:
            _logger.warning(
                'biz_approval_workflow: the late block of "%s" names the '
                'responsibility "%s", which is not in the catalogue',
                request.title, role_key)
            return owner
        row, _via = self.env['biz.approval.responsibility'].resolve(
            request.company_id, role, [''], fields.Date.context_today(self))
        # a group's people (P8: a group has no backup), else holder + backup
        people = self.env['res.users']
        if row:
            people = row._members() if role.is_pool \
                else (row.user_id | row.backup_user_id)
        # The person the step is waiting ON is not told twice; they were
        # reminded on their own account a day earlier.
        waiting = request.step_ids.mapped('seat_ids').filtered(
            lambda s: s.status == 'open').mapped('acting_user_id')
        people -= waiting
        return people or owner

    def _late_reassign(self, request, step):
        for seat in step.seat_ids.filtered(
                lambda s: s.status == 'open' and s.backup_user_id):
            backup = seat.backup_user_id
            sg = D.normalise(request.version_id.definition)['safeguards']
            if not backup.active or (sg.get('approval_rules') and (
                    backup in step.seat_ids.acting_user_id
                    or S.decision(sg, request, step, backup, backup)['stop'])):
                continue
            seat.sudo().write({'status': 'reassigned'})
            self.env['biz.approval.request.seat'].sudo().create({
                'step_id': step.id,
                'company_id': request.company_id.id,
                'key': 'u%s' % backup.id,
                'user_id': backup.id,
                'acting_user_id': backup.id,
                'resolved_via': _('Backup, because this was late'),
                'status': 'open',
            })
            self.env['biz.approval.decision'].sudo().create({
                'request_id': request.id,
                'company_id': request.company_id.id,
                'step_id': step.id, 'seat_id': seat.id,
                'step_key': step.key, 'action': 'reassign',
                'reason': _('Late: passed to the backup, as set up.'),
                'source_revision': request.source_revision,
            })
            self.env['biz.approval.event']._log(
                'reassigned',
                _("\"%(step)s\" on \"%(what)s\" was passed to %(who)s because "
                  "it was late", step=step.title, what=request.title,
                  who=backup.name),
                company=request.company_id, request=request)
            self.env['biz.approval.outbox']._queue(
                'your_turn', backup, request,
                payload={'step_title': step.title},
                dedupe='your_turn-%s-%s-%s' % (request.id, step.id, backup.id))

    # ============================================================= read side
    @api.model
    def list_requests(self, filters=None, limit=80, offset=0):
        """Requests this user may see. The record rules do the narrowing."""
        filters = filters or {}
        domain = []
        if filters.get('state'):
            domain.append(('state', '=', filters['state']))
        if filters.get('mine'):
            domain += ['|', ('seat_ids.acting_user_id', '=', self.env.uid),
                       ('submitter_uid', '=', self.env.uid)]
        if filters.get('process_key'):
            domain.append(('process_id.key', '=', filters['process_key']))
        rows = self.env['biz.approval.request'].search(
            domain, limit=limit, offset=offset)
        return [self._request_payload(r, light=True) for r in rows]

    @api.model
    def get_request(self, request_id):
        request = self._as_request(request_id)
        return self._request_payload(request)

    def _request_payload(self, request, light=False):
        payload = {
            'id': request.id,
            'title': request.title,
            'state': request.state,
            'state_label': dict(
                request._fields['state'].selection).get(request.state, ''),
            'process': request.process_id.name,
            'workflow': request.version_id.workflow_id.name,
            'version': request.version_id.revision,
            'company_id': request.company_id.id,
            'lock_revision': request.lock_revision,
            'current_step_key': request.current_step_key,
            'due_at': fields.Datetime.to_string(request.due_at) or '',
            'submitted_at': fields.Datetime.to_string(
                request.submitted_at) or '',
            'block_reason': request.block_reason or '',
            # Warnings about WHO was asked — never a refusal (the flexibility
            # ruling). A door shows them beside "Sent for approval"; the
            # drawer shows them above the steps.
            'seat_notes': list(request.seat_notes or []),
            'res_model': request.res_model,
            'res_id': request.res_id,
        }
        if light:
            return payload
        payload['steps'] = [{
            'key': s.key, 'title': s.title, 'kind': s.kind,
            'included': s.included, 'reason': s.include_reason,
            'status': s.status, 'block_reason': s.block_reason or '',
            'due_at': fields.Datetime.to_string(s.due_at) or '',
            'seats': [{
                'key': seat.key, 'user_id': seat.user_id.id,
                'name': seat.user_id.name,
                'acting_user_id': seat.acting_user_id.id,
                'acting_name': seat.acting_user_id.name,
                'via': seat.resolved_via or '', 'status': seat.status,
            } for seat in s.seat_ids],
        } for s in request.step_ids.sorted('sequence')]
        payload['decisions'] = [{
            'user': d.user_id.name, 'action': d.action,
            'step_key': d.step_key, 'reason': d.reason or '',
            'stamp': fields.Datetime.to_string(d.stamp),
            'exception': bool(d.exception_grant_id),
        } for d in request.decision_ids.sorted('stamp')]
        payload['confirmations'] = request.confirmations or []
        return payload
