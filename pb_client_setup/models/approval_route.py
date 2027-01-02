"""One company approval route. Only the Matrix may change a published route."""
from copy import deepcopy
from decimal import Decimal
from math import isfinite

from odoo import SUPERUSER_ID, _, fields
from odoo.exceptions import UserError
from odoo.tools.misc import get_lang

from ..released import role_key
from . import approval_words
from .approval_page import short_name
from .money import money_digits, parse_money
from .packs import Pack, QuotedNumbers, _integer, _keys, _step, _text
from .approval_currency import MONEY_FACTS, money_unit
from .setting_adapters import Approval, approval_box, approval_name, approval_person, approval_staff, support_account


# chain_shim.py:463 enables both managers even when the record cannot find one.
# (unavailable, needs a login). Keep the exceptions together for choices and review.
MANAGERS = {
    'orgplan': (('manager', 'manager2'), ()),  # pb_orgchart_plan.py:45,85, no employee
    'payreview': (('manager', 'manager2'), ()),  # pb_pay_approval.py:59, no employee
    'hiring_offer': (('manager2',), ()),  # offer_approval.py:156 returns no second manager
    # adapter.py:214 follows the subject's user account for these lookups.
    'fnf': ((), ('manager', 'manager2')),
    'letters': ((), ('manager', 'manager2')),
    'contract': ((), ('manager2',)),
    'verdict': ((), ('manager2',)),
}


def display_number(env, number):
    """Preserve every significant digit, including near large currency limits."""
    lang = get_lang(env)
    whole, _point, fraction = format(Decimal(str(number)), ',f').partition('.')
    fraction = fraction.rstrip('0')
    return whole.replace(',', lang.thousands_sep or ' ') + (lang.decimal_point + fraction if fraction else '')


def limit_samples(value, increment):
    """Calculate in decimal before passing ordinary numbers to the preview engine."""
    threshold, delta = Decimal(str(value)), Decimal(str(increment))
    return float(max(0, threshold - delta)), float(threshold + delta)


def limit_facts(env, capabilities, company, process_key):
    return _fact_options(env, capabilities, company, process_key)[0]


def _fact_options(env, capabilities, company, process_key, *, pack=None):
    """Offer only limits with a known, unambiguous unit."""
    from odoo.addons.biz_approval_workflow.models import definition as D
    specs = {key: spec for key, spec in capabilities.get('facts', {}).items()
             if spec.get('type') in D.NUMERIC_TYPES and spec.get('label') and '_' not in spec['label']}
    units = {}
    warning = ''
    if MONEY_FACTS.intersection(specs):
        unit = money_unit(env, company, process_key, pack=pack)
        if unit:
            units.update(dict.fromkeys(MONEY_FACTS, unit))
        else:
            warning = env._('A money limit cannot be used here because requests can be in more than one currency.')
    for label, keys in (
        ('%', 'max_move_pct pay_rise_pct pct variance_pct rise_pct variance_vs_schedule_pct'),
        (env._('hours'), 'hours total_hours reg_hours ot_hours year_to_date_hours time_difference'),
        (env._('days'), 'days working_days days_with_hours days_asked days_late days_in_closed_payroll notice_days'),
        (env._('minutes'), 'minutes'), (env._('months'), 'months tenure_months'),
        (env._('people'), 'people headcount employees employees_moved new_employees beneficiaries'),
        (env._('rows'), 'rows lines rows_changed row_count excluded_count blocked_rows budget_lines'),
        (env._('goals'), 'goals'), (env._('changes'), 'changed_before values'),
        (env._('pay runs'), 'runs_done_in_month'), (env._('payslips'), 'payslip_count slip_count'),
    ):
        units.update(dict.fromkeys(keys.split(), label))
    available = {key: dict(label=spec['label'], unit=units[key], type=spec['type'])
                 for key, spec in specs.items() if key in units}
    money = MONEY_FACTS.intersection(available)
    if money:
        unit = available[next(iter(money))]['unit']

        def precision():
            currency = env['res.currency'].sudo().with_context(active_test=False).search(
                [('name', '=', unit)], limit=1)
            return money_digits(currency)
        digits = pack._usual_read(('money_digits', unit), precision) if pack is not None else precision()
        for key in money:
            available[key]['digits'] = digits
    return available, warning


def example_context(company, process_key, fact=None, number=None, unit=None):
    ctx = dict(company_id=company.id, currency_id=company.currency_id.id,
               process_key=process_key, facts={}, scope_keys=[''])
    if fact:
        ctx['facts'][fact] = {'value': number}
        if unit and fact in MONEY_FACTS:
            ctx['facts'][fact]['unit'] = unit
            ctx['currency_id'] = company.env['res.currency'].sudo().with_context(active_test=False).search(
                [('name', '=', unit)], limit=1).id
        if fact == 'amount':
            ctx['amount'] = number
    return ctx


class ApprovalRoute(Pack):
    name = 'approval_route'
    sensitivity = 'approvals'
    usual = 'current'
    administrator = False
    adapter_key = 'approval_path'
    model = 'pb.approval.matrix'
    action = Approval.action
    ref = Approval.ref
    fields = ('mode', 'steps', 'limit')
    confirmations = ()

    @property
    def label(self):
        return _('Approval Matrix')

    @property
    def process(self):
        if getattr(self, '_usual_cache', None) is not None:
            processes = self.env['biz.approval.process'].sudo()
            return self._usual_read('processes', lambda: {
                p.key: p for p in processes.search([])}).get(self.question.process_key, processes)
        return self.env['biz.approval.process']._by_key(self.question.process_key)

    @property
    def engine(self):
        return self.env['biz.approval.engine']

    def _money(self):
        return self.process.money or self.question.process_key in ('paychange', 'payrun', 'fnf')

    def _company_bindings(self, company):
        return self._usual_read('bindings', lambda: self.env['biz.approval.binding'].sudo().search([
            ('company_id', '=', company.id), ('active', '=', True)]))

    def _shared_workflow(self, company, workflow):
        bindings = self.env['biz.approval.binding'].sudo()
        if getattr(self, '_usual_cache', None) is None:
            return bindings.search_count([('workflow_id', '=', workflow.id)]) != 1
        counts = self._usual_read('counts', lambda: dict(bindings._read_group(
            [('workflow_id', 'in', self._company_bindings(company).workflow_id.ids)],
            ['workflow_id'], ['__count'])))
        return counts.get(workflow) != 1

    def _binding_groups(self, company):
        bindings = self._company_bindings(company)
        # Filtering to a single route loses the workflow prefetch set. Load
        # the inputs of _compute_versions before splitting by process.
        workflows = bindings.workflow_id
        workflows.fetch(['active', 'managed_by', 'process_id', 'name'])
        workflows.version_ids.fetch(['status', 'revision', 'summary'])
        workflows.mapped('published_version_id').fetch(['definition'])
        return bindings.grouped('process_id')

    def _bindings(self, company):
        if getattr(self, '_usual_cache', None) is not None:
            groups = self._usual_read('by_process', lambda: self._binding_groups(company))
            return groups.get(self.process, self.env['biz.approval.binding'].sudo())
        return self.env['biz.approval.binding'].sudo().search([
            ('company_id', '=', company.id), ('process_id.key', '=', self.question.process_key),
            ('active', '=', True)])

    def _route(self, company):
        return self._bindings(company).filtered(lambda b: not b.scope_key and b.kind_key == 'any')

    def _holders(self, company):
        today = fields.Date.context_today(self.engine)
        holders = self.env['biz.approval.responsibility'].sudo().search([
            ('company_id', '=', company.id), ('active', '=', True)])
        eligible = set(approval_staff(self.env(su=True), company, [('id', 'in', holders._members().ids)]).ids)
        return holders.filtered(lambda r: r._covers(today) and eligible.intersection(r._members().ids))

    def _roles(self, company, *, with_holders=True):
        return self._usual_read(('roles', with_holders), lambda: self._role_options(company, with_holders))

    def _role_options(self, company, with_holders):
        held = set(self._holders(company).mapped('role_key')) if with_holders else set()
        roles = self._role_records().filtered(lambda r: r.key != 'platform_owner')
        if not with_holders:
            return {r.key: dict(label=r.name) for r in roles}
        return {r.key: dict(label=r.name, held=r.key in held,
                            note='' if r.key in held else _('Nobody yet')) for r in roles}

    def _capabilities(self):
        return self._usual_read(('capabilities', self.question.process_key),
                                lambda: self.engine._capabilities_of(self.process))

    def _options(self, company, *, with_holders=False):
        capabilities = self._capabilities()
        who = {'role': _('A responsibility'), 'person': _('A named person')}
        excluded, _login = MANAGERS.get(self.question.process_key, ((), ()))
        if capabilities.get('manager_mode'):
            for key, label in [('manager', _('Their manager')), ('manager2', _("Their manager’s manager"))]:
                if key not in excluded:
                    who[key] = label
        facts, warning = _fact_options(self.env, capabilities, company, self.question.process_key, pack=self)
        return dict(who=who, roles=self._roles(company, with_holders=with_holders),
                    facts=facts, currency_warning=warning, money=self._money(), max_steps=4)

    def _role_records(self):
        return self._usual_read('role_records', lambda: self.env['biz.approval.role'].sudo().search([]))

    def _sentence(self, definition):
        from odoo.addons.biz_approval_workflow.models import definition as D
        definition = D.normalise(definition)
        roles = self._usual_read('role_labels', lambda: {r.key: r.name for r in self._role_records()})
        names = {uid: self._usual_read(('person', self.administrator, uid), lambda: approval_name(
            self.env, self.env.company, uid, administrator=self.administrator))
            for step in definition['steps'] for uid in (step.get('who') or {}).get('user_ids') or []}
        capabilities = self._capabilities()
        facts = None
        specs = capabilities.get('facts', {})
        labels = {k: v['label'] for k, v in specs.items() if v.get('label')}
        for step in definition['steps']:
            fact = (step.get('condition') or {}).get('fact')
            if fact:
                if not labels.get(fact) or '_' in labels[fact]:
                    labels[fact] = self.env._('Value')
                value = step['condition'].get('value')
                if type(value) in (float, int):
                    if facts is None:
                        facts = _fact_options(self.env, capabilities, self.env.company, self.question.process_key,
                                              pack=self)[0]
                    spec = facts.get(fact) or self._historical_fact(fact, self.env.company)
                    step['condition']['value'] = ('%s %s' % (display_number(self.env, value), spec['unit'])).strip()
                elif isinstance(value, (str, list, tuple)):
                    step['condition']['choices'] = value
                    choices = (specs.get(fact) or {}).get('choices') or {}
                    if isinstance(choices, list):
                        choices = {c['key']: c['label'] for c in choices if isinstance(c, dict)
                                   and 'key' in c and 'label' in c}
                    def describe(item):
                        label = choices.get(str(item)) if isinstance(choices, dict) else None
                        if isinstance(label, dict):
                            label = label.get('label')
                        return str(label or item).replace('_', ' ')
                    step['condition']['value'] = (describe(value) if isinstance(value, str)
                                                  else ', '.join(map(describe, value)))
        currency = (money_unit(self.env, self.env.company, self.question.process_key, pack=self)
                    if (definition.get('tiers') or {}).get('enabled') else '')
        groups = self.engine._grouping_names(definition)
        return approval_words.sentence(
            self.env, definition, roles, names, labels, groups, self._scoped_roles(self.env.company),
            lambda n: ('%s %s' % (display_number(self.env, n), currency or '')).strip())

    def _scoped_roles(self, company):
        return self._usual_read('scoped', lambda: self._read_scoped_roles(company))

    def _read_scoped_roles(self, company):
        if self.model not in self.env:
            return set()
        today = fields.Date.context_today(self.engine)
        seats = self.env['biz.approval.responsibility'].sudo().search([
            ('company_id', '=', company.id), ('active', '=', True), ('scope_key', '!=', False),
            ('scope_key', '!=', '')])
        return {seat.role_key for seat in seats if seat._covers(today)}

    def choices(self, company):
        current = self.current(company)
        return dict(self._options(company, with_holders=True), mode={'keep': _('Keep what is set now'),
                    'steps': _('Choose who approves'), 'none': _('No approval needed')},
                    current=self._sentence(current['definition']) if current else _('No company route is set for this request.'),
                    default='keep', fixed=self.answer_blocked(company))

    def steps(self, payload):
        choices = self.choices(self.env.company)
        hint = '\n'.join(filter(None, [choices['current'], choices['currency_warning']]))
        result = [_step('mode', self.question.name, 'one', choices['mode'], hint)]
        if payload.get('mode') == 'steps':
            result.append(_step('steps', _('Who approves, in order?'), 'approval_route', choices, choices['currency_warning']))
            if choices['facts']:
                result.append(_step('limit', _('Who else checks requests over a limit?'), 'approval_limit', choices))
        return result

    def client_request_option(self):
        return True

    def _currency_issue(self, company, payload):
        limit = (payload or {}).get('limit')
        if not isinstance(limit, dict) or not isinstance(limit.get('fact'), str) or limit['fact'] not in MONEY_FACTS:
            return False
        unit = money_unit(self.env, company, self.question.process_key, pack=self)
        if not unit:
            return _('A money limit cannot be used here because requests can be in more than one currency.')
        if limit.get('currency', unit) != unit:
            return _('The currency has changed. Check the limit again.')
        return False

    def invalid_review(self, company, value):
        reason = self._currency_issue(company, value)
        return dict(reason=reason, link=self.link()) if reason else False

    def answer_blocked(self, company):
        # A missing route can take a proposal. Publishing still requires a
        # configured binding, and a scoped or unfinished route stays protected.
        reason = self.blocked(company)
        if (reason and self.model in self.env and self.process.connected and not self.process.covered_by_key
                and not self._bindings(company) and not self._money()
                and 'manager' in self._options(company)['who']):
            return False
        return reason

    def usual_values(self, company):
        return dict(mode='steps', steps=[dict(who='manager')])

    def prefill(self, company):
        return {'mode': 'keep'}

    def edit(self, payload, changes):
        result = super().edit(payload, changes)
        if changes.get('mode') in ('keep', 'none'):
            return {'mode': changes['mode']}
        return result

    def _answered(self, key, payload):
        if key == 'mode':
            return payload.get('mode') in ('keep', 'steps', 'none')
        if key == 'steps':
            payload = dict(payload, limit=None)
        if key == 'limit' and not payload.get('limit'):
            return True
        return super()._answered(key, payload)

    def supported(self, raw, quote):
        if 'rows' in raw:
            raw = self.from_answer(raw)
        limit = raw.get('limit')
        return not limit or (isinstance(limit, dict) and type(limit.get('value')) in (float, int)
                             and QuotedNumbers(quote).has(limit['value']))

    def _users(self, company, domain):
        return approval_staff(self.env(su=True), company, domain)[:2]

    def _decider(self, row, options):
        _keys(row, ('who', 'role', 'person'))
        who = row.get('who')
        if not isinstance(who, str) or who not in options['who']:
            raise UserError(_('Who should check this request?'))
        role, person = row.get('role'), row.get('person')
        if (role and who != 'role') or (person and who != 'person'):
            raise UserError(_('Who should check this request?'))
        if who == 'role':
            if not isinstance(role, str) or role not in options['roles']:
                raise UserError(_('Which responsibility should check this request?'))
            return dict(who=who, role=role)
        if who == 'person':
            return dict(who=who, person=approval_person(self.env, self.env.company, person, unresolved=True))
        return dict(who=who)

    @staticmethod
    def _two_deciders(steps):
        # The answer names responsibilities. Their holders may change before
        # or after confirmation. A conditional extra step never counts here.
        identities = set()
        for step in steps:
            value = step.get('role', step.get('person'))
            identities.add((step['who'], value.casefold() if isinstance(value, str) else value))
        return len(identities) >= 2

    def read_parts(self, raw, quote, existing=None):
        _keys(raw, self.fields)
        if not raw or not self.supported(raw, quote):
            return {}
        # The reader gets no account ids. Only accept a name in the quote.
        for step in self._all_steps(raw):
            if step.get('who') == 'person':
                name = step.get('person')
                if not isinstance(name, str) or name.casefold() not in quote.casefold():
                    return {}
        if raw.get('mode') in ('keep', 'none'):
            return self.clean(raw)
        if raw.get('mode', (existing or {}).get('mode')) != 'steps':
            return {}
        # Validate only the supplied parts. Two excerpts may separately
        # describe the steps and the extra approver above a limit.
        if 'steps' in raw:
            checked = self.clean(dict(raw, mode='steps'))
        else:
            checked = dict(mode='steps')
            if 'limit' in raw:
                checked['limit'] = self._clean_limit(raw['limit'], self._options(self.env.company))
        return {key: checked[key] for key in raw if key in checked}

    def finish_read_parts(self, value, accepted):
        merged = self.edit(value, accepted)
        if any(merged.get(key) != part for key, part in accepted.items()):
            raise UserError(_('Check the answer and try again.'))
        if merged.get('mode') == 'steps' and not merged.get('steps'):
            return self.draft(merged)
        return self.clean(merged)

    def clean(self, payload):
        _keys(payload, self.fields)
        mode, rows, limit = payload.get('mode'), payload.get('steps'), payload.get('limit')
        if mode in ('keep', 'none') and rows in (None, []) and limit in (None, False):
            return dict(mode=mode)
        if mode != 'steps':
            raise UserError(_('Which approval option do you want?'))
        if not isinstance(rows, list) or not rows:
            raise UserError(_('Who should check this request first?'))
        if len(rows) > 4:
            raise UserError(_('Which four people should check this request?'))
        options = self._options(self.env.company)
        result = dict(mode=mode, steps=[])
        for index, row in enumerate(rows):
            with approval_box(self.env, short_name(self.question), _('Step %s', index + 1), 'step-%s' % index,
                              route=self.question.id):
                step = self._decider(row, options)
                if result['steps'] and step == result['steps'][-1]:
                    raise UserError(_('Who else should check the next step?'))
            result['steps'].append(step)
        if options['money'] and not self._two_deciders(result['steps']):
            raise UserError(_('This pays money. Who is the second person to check it?'))
        if limit is not None and limit is not False:
            with approval_box(self.env, short_name(self.question), _('Extra approver'), 'extra', route=self.question.id):
                result['limit'] = self._clean_limit(limit, options)
                if result['limit']['step'] == result['steps'][-1]:
                    raise UserError(_('Who else should check the next step?'))
        return result

    def _clean_limit(self, limit, options):
        _keys(limit, ('fact', 'value', 'step', 'currency'))
        fact, value = limit.get('fact'), limit.get('value')
        if isinstance(fact, str) and fact in MONEY_FACTS and options['currency_warning']:
            raise UserError(options['currency_warning'])
        if not isinstance(fact, str) or fact not in options['facts']:
            raise UserError(_('Can you choose a limit this request can use, or leave it out?'))
        if fact in MONEY_FACTS:
            unit = options['facts'][fact]['unit']
            if limit.get('currency', unit) != unit:
                raise UserError(_('The currency has changed. Check the limit again.'))
            # Published routes can contain numeric limits from before the
            # precision rules. Check separators only for typed limits.
            if isinstance(value, str):
                with approval_box(self.env, short_name(self.question), _('More than'), 'limit', route=self.question.id):
                    value = parse_money(self.env, value, options['facts'][fact]['digits'])
        if (type(value) not in (int, float) or not 0 <= value < 10**15 or not isfinite(value)
                or (options['facts'][fact]['type'] == 'int' and int(value) != value)):
            with approval_box(self.env, short_name(self.question), _('More than'), 'limit', route=self.question.id):
                raise UserError(_('What number must the request be more than?'))
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        step = self._decider(limit.get('step'), options)
        checked = dict(fact=fact, value=value, step=step)
        if fact in MONEY_FACTS:
            checked['currency'] = unit
        elif 'currency' in limit:
            raise UserError(_('Check the answer and try again.'))
        return checked

    def from_answer(self, value):
        if not isinstance(value, dict) or 'rows' not in value:
            return self.clean(value)
        _keys(value, ('rows',))
        if not isinstance(value['rows'], list):
            raise UserError(_('Check the answer and try again.'))
        steps = []
        result = dict(mode='steps', steps=steps)
        for row in value['rows']:
            _keys(row, ('kind', 'name', 'amount', 'currency'))
            row = {key: cell.strip() if isinstance(cell, str) else cell for key, cell in row.items()}
            kind = row.get('kind')
            if kind == 'amount':
                if (row.get('name') not in ('', None) or len(steps) < 2 or 'limit' in result
                        or not isinstance(row.get('currency'), str) or not row['currency']
                        or row['currency'].upper() != money_unit(self.env, self.env.company, self.question.process_key, pack=self)):
                    raise UserError(_('Check the answer and try again.'))
                result['limit'] = dict(fact='amount', value=row.get('amount'), step=steps.pop())
                continue
            if ('limit' in result or any(row.get(k) not in ('', None) for k in ('amount', 'currency'))
                    or (kind not in ('role', 'person') and row.get('name') not in ('', None))):
                raise UserError(_('Check the answer and try again.'))
            step = dict(who=kind)
            if kind == 'person':
                step['person'] = row.get('name')
            if kind == 'role':
                step['role'] = role_key(self.env, self._roles(self.env.company, with_holders=False), row.get('name'))
                if not step['role']:
                    raise UserError(_('Which responsibility should check this request?'))
            steps.append(step)
        return self.clean(result)

    def review_payload(self, company, value, reviewed=None):
        # Old paths can be displayed and edited, never promoted by a batch.
        if 'rows' in value:
            raise UserError(_('Ask the client to confirm this answer first.'))
        result = self.clean(reviewed or value)
        # A name stored as text did not identify a unique person at confirmation.
        # A later account change must never silently choose someone for the client.
        if not reviewed:
            steps = self._all_steps(result)
            for item in self.unresolved(value):
                steps[item['index']]['person'] = item['name']
        return result

    def no_change(self, payload):
        return payload.get('mode') == 'keep'

    def saved_payload(self, company, value, reviewed):
        # A saved route is a historical decision. Today's holders only
        # determine whether a new proposal may be published.
        return reviewed or self.review_payload(company, value)

    def compare(self, company, payload):
        result = super().compare(company, payload)
        result['revision_key'] = self.hidden(company, payload)
        return result

    def unresolved(self, payload):
        return [dict(index=i, name=step['person']) for i, step in enumerate(self._all_steps(payload))
                if isinstance(step.get('person'), str)]

    def person_choices(self, term):
        # The Matrix may also offer portal supervisors for responsibilities.
        # A named route step must be an internal user.
        rows = self.env[self.model].user_options(term=term, company_id=self.env.company.id,
                                                process_key=self.question.process_key)
        ids = [row['id'] for row in rows]
        allowed = set(approval_staff(self.env(su=True), self.env.company, [('id', 'in', ids)]).ids)
        return [row for row in rows if row['id'] in allowed]

    def resolve_people(self, payload, selections):
        result = deepcopy(payload)
        missing = self.unresolved(result)
        if not isinstance(selections, list) or len(selections) != len(missing):
            raise UserError(_('We could not find this person. Choose them here.'))
        steps = self._all_steps(result)
        for item, uid in zip(missing, selections):
            steps[item['index']]['person'] = _integer(uid, _('Choose one staff member by their full name.'))
        return self.clean(result)

    def _all_steps(self, payload):
        limit = payload.get('limit')
        return (payload.get('steps') or []) + ([limit['step']] if limit else [])

    def _label(self, step, options):
        if step['who'] == 'role':
            return options['roles'].get(step['role'], {}).get('label') or _('A responsibility')
        if step['who'] == 'person':
            person = step['person']
            if isinstance(person, str):
                return person
            return approval_name(self.env, self.env.company, person)
        # A disconnected adapter no longer supplies its options. The stored
        # manager choice is still needed to compare and undo a publication.
        if step['who'] in ('manager', 'manager2'):
            return _('Their manager') if step['who'] == 'manager' else _('Their manager’s manager')
        return options['who'][step['who']]

    def preview(self, payload):
        if self.model not in self.env or not self.process.connected or self.process.covered_by_key:
            # Read an earlier answer even when the adapter no longer declares
            # its managers and facts. This must never make it valid for a save.
            if isinstance(payload, dict) and payload.get('mode') in ('keep', 'steps', 'none'):
                try:
                    return _text(self.lines(payload, self.env.company))
                except (KeyError, TypeError, ValueError, AttributeError, ArithmeticError):
                    return _('Please answer this question again.')
            return self.previous_text(payload)
        return super().preview(payload)

    def _historical_fact(self, key, company):
        # Stored conditions survive removal of the declaring app. The key
        # identifies the unit, but must never appear as a technical label.
        spec = dict(type='decimal', label=self.env._('Amount') if key == 'amount' else self.env._('Value'))
        if self.model not in self.env:
            return dict(label=spec['label'], unit='')
        return _fact_options(self.env, {'facts': {key: spec}}, company, self.question.process_key, pack=self)[0].get(
            key, dict(label=spec['label'], unit=''))

    def lines(self, payload, company):
        if 'definition' in payload:
            return [('', self._sentence(payload['definition']))]
        if payload['mode'] != 'steps':
            return [('', _('No change') if payload['mode'] == 'keep' else _('No approval needed'))]
        if not payload.get('steps'):
            return [('', _('Who should check this request first?'))]
        options = self._options(company) if self.model in self.env else dict(roles={}, facts={}, who={})
        roles = {key: role['label'] for key, role in options['roles'].items()}
        has_role = roles and any(step['who'] == 'role' for step in self._all_steps(payload))
        scoped = self._scoped_roles(company) if has_role else set()
        current = self.current(company) if has_role else None
        base = current['definition'] if current else {'steps': []}
        groups = self.engine._grouping_names(base) if current else {}

        def subject(step):
            if step['who'] == 'person':
                return self._label(step, options)
            who = (self._role_who(step['role'], base) if step['who'] == 'role' else
                   dict(mode='skip' if step['who'] == 'manager2' else 'manager'))
            return approval_words.actor(self.env, who, roles, {}, groups, scoped)

        parts = [approval_words.action(self.env, subject(step), 'approve') for step in payload['steps']]
        sentence = approval_words.join_steps(self.env, parts)
        if payload.get('limit'):
            limit = payload['limit']
            fact = options['facts'].get(limit['fact'])
            if not fact:
                fact = self._historical_fact(limit['fact'], company)
            if limit.get('currency') and limit['fact'] in MONEY_FACTS:
                fact = dict(fact, unit=limit['currency'])
            sentence += ' ' + _('If %(what)s is more than %(value)s %(unit)s, then %(extra)s.',
                                what=approval_words.lower_first(fact['label']),
                                value=display_number(self.env, limit['value']), unit=fact['unit'],
                                extra=approval_words.action(self.env, subject(limit['step']), 'approve'))
        return [('', sentence)]

    def review_notes(self, payload, after_lines):
        return after_lines[1:]

    def client_extra_lines(self, company, payload, snapshot=None):
        return []

    def extra_lines(self, company, payload, snapshot=None):
        notes = []
        if not snapshot:
            notes.append(('', _('Undo puts the old steps back for new requests. Requests sent in between keep the steps they started with.')))
        exceptions = set(self._bindings(company).filtered('scope_key').mapped('scope_key'))
        if len(exceptions) == 1:
            notes.append(('', _('One part of the business keeps its own steps.')))
        elif exceptions:
            notes.append(('', _('%(count)s parts of the business keep their own steps.', count=len(exceptions))))
        _excluded, login = MANAGERS.get(self.question.process_key, ((), ()))
        if any(step['who'] in login for step in self._all_steps(payload)):
            notes.append(('', _('People without a sign-in cannot be found this way. Their request will wait.')))
        return notes

    def current(self, company, payload=None):
        route = self._route(company)
        if len(route) != 1 or not route.workflow_id.published_version_id:
            return None
        version = route.workflow_id.published_version_id
        return dict(binding=route.id, revision=route.revision, workflow=route.workflow_id.id,
                    version=version.id, definition=version.definition)

    def hidden(self, company, payload):
        current = self.current(company)
        if not current:
            return {}
        current.pop('definition')
        current['name'] = self._route(company).workflow_id.name
        return current

    def target_ids(self, company, payload):
        current = self.current(company)
        return [current['workflow'], current['version']] if current else []

    def same_target(self, company, saved, records):
        return self.target_ids(company, saved) == records

    def _role_who(self, key, definition):
        for step in definition['steps']:
            who = step.get('who') or {}
            if who.get('mode') == 'role' and who.get('role') == key:
                return deepcopy(who)  # Keep the grouping reference with its scope.
        # Seed exceptions: pb_payruns/approval_seed.py:54, pb_pay_delivery/approval_seed.py:110,
        # records_approval.py:1205 and pb_timesheet_approval/approval_seed.py:42.
        # Pay-data files use company even for HR (payroll_import_approval.py:345-353).
        area = key == 'hr_lead' and self.question.process_key in ('payrun', 'payslips', 'records', 'timesheet')
        return dict(mode='role', role=key, scope='area' if area else 'company')

    def _definition(self, payload, base):
        from odoo.addons.biz_approval_workflow.models import definition as D
        from odoo.addons.biz_approval_workflow.models.seed_helper import fast_lane_definition
        if 'definition' in payload:
            return D.normalise(payload['definition'])
        if payload['mode'] == 'none':
            return D.normalise(fast_lane_definition())
        if payload['mode'] == 'keep':
            return base
        options = self._options(self.env.company)
        steps = []
        for row in self._all_steps(payload):
            kind = row['who']
            if kind == 'role':
                who = self._role_who(row['role'], base)
            elif kind == 'person':
                who = dict(mode='people', user_ids=[row['person']], all=False)
            else:
                who = dict(mode='manager' if kind == 'manager' else 'skip')
            steps.append(dict(kind='approve', who=who, title=self._label(row, options)))
        if payload.get('limit'):
            limit = payload['limit']
            steps[-1]['condition'] = dict(fact=limit['fact'], op='gt', value=limit['value'])
        return D.normalise(dict(base, steps=steps, tiers=dict(enabled=False, fact=None)))

    def equal(self, a, b):
        if not a or not b:
            return False
        if 'definition' in b and 'definition' not in a:
            a, b = b, a
        if 'definition' not in a or 'definition' in b:
            return a == b
        if b.get('mode') == 'keep' or any(isinstance(s.get('person'), str) for s in self._all_steps(b)):
            return False
        from odoo.addons.biz_approval_workflow.models import definition as D
        current = D.normalise(a['definition'])
        proposed = self._definition(b, current)
        # Titles are translated and keys are local to a version. The decision
        # and every condition must match. Full read-back is stricter below.
        for definition in (current, proposed):
            for step in definition['steps']:
                step.pop('title', None)
                step.pop('key', None)
        return current == proposed

    def can_open(self, company, payload=None):
        return self.model in self.env and self.env[self.model]._can_config()

    def review_access(self, company):
        if not self.can_open(company):
            return _('You need permission to set up and publish routes in Approvals.')
        return False

    def save_access(self, company, payload, undo=False):
        if (not self.can_open(company) or not self.env[self.model]._can_publish()
                or not self._has_access(self.env['biz.approval.workflow.version'], 'create', 'write')
                or not self._has_access(self._route(company).workflow_id, 'read')):
            return _('You need permission to set up and publish routes in Approvals.')
        return False

    def undo_blocked(self, company, saved):
        # Holders may have changed. Only check the route and binding here.
        return self._route_issue(company)

    def blocked(self, company, payload=None):
        if self.model in self.env and (not self.process.connected or self.process.covered_by_key):
            return _('This kind of request is not switched on here.')
        return self._currency_issue(company, payload) or self._route_issue(company, payload)

    def _route_issue(self, company, payload=None):
        if payload and payload.get('mode') == 'keep':
            return False
        reason = super().blocked(company, payload)
        if reason:
            return reason
        bindings = self._bindings(company)
        defaults = bindings.filtered(lambda b: not b.scope_key)
        if (len(defaults) != 1
                or defaults.kind_key != 'any' or defaults.mode != 'follow' or defaults.date_from
                or defaults.date_to or not defaults.workflow_id.active or not defaults.workflow_id.published_version_id):
            return self._blocked_at(_('Check the company approval steps for this request.'))
        workflow = defaults.workflow_id
        if workflow.managed_by:
            return self._blocked_at(_('Another screen controls these approval steps.'))
        if (workflow.process_id != self.process
                or self._shared_workflow(company, workflow)):
            return self._blocked_at(_('This route is shared with other requests.'))
        if workflow.draft_version_id:
            return self._blocked_at(_('There is an unfinished draft.'))
        if payload and payload.get('mode') == 'none':
            from odoo.addons.biz_approval_workflow.models.seed_helper import NO_APPROVAL_NAME
            if any(b.scope_key and b.workflow_id.name == NO_APPROVAL_NAME and not b.workflow_id.managed_by
                   for b in bindings):
                return self._blocked_at(_('Part of the business already uses this no-approval route.'))
        if payload:
            if self.unresolved(payload):
                return _('We could not find this person. Choose them here.')
            keys = {s['role'] for s in self._all_steps(payload) if s.get('role')}
            holders = self._holders(company) if keys else None
            members = {}
            allowed = set(approval_staff(self.env(su=True), company, [('id', 'in', holders._members().ids)]).ids) if holders else set()
            for key in sorted(keys):
                who = self._role_who(key, workflow.published_version_id.definition)
                per_area = who.get('scope') in ('area', 'grouping')
                seats = holders.filtered(lambda h: h.role_key == key and (per_area or not h.scope_key))
                members[key] = {}
                for seat in seats:
                    members[key][seat.scope_key or ''] = allowed.intersection(seat._members().ids)
                if not members[key]:
                    if self.administrator:
                        seats = self.env['biz.approval.responsibility'].sudo().search([
                            ('company_id', '=', company.id), ('active', '=', True), ('role_key', '=', key)])
                        today = fields.Date.context_today(self.engine)
                        if any(seat._covers(today) and (per_area or not seat.scope_key)
                               and any(support_account(self.env, user) for user in seat._members()) for seat in seats):
                            return _('%(role)s: Held by Payobook support for now. Open %(question)s to choose someone.',
                                     role=self._roles(company)[key]['label'],
                                     question=self.env.ref('pb_client_setup.q_ar_03').sudo().name)
                    return _('Nobody holds %(role)s. Open %(question)s to choose someone.',
                             role=self._roles(company)[key]['label'], question=self.env.ref('pb_client_setup.q_ar_03').sudo().name)
            required = payload.get('steps') or []
            if required and self._money() and all(s['who'] in ('role', 'person') for s in required):
                if self._one_decider_in_area(required, members):
                    return _('The same person holds both roles. Put a different person in one of them. Open %(question)s.',
                             question=self.env.ref('pb_client_setup.q_ar_03').sudo().name)
        return False

    @staticmethod
    def _one_decider_in_area(required, members):
        # A pool can supply another person only in the area it covers.
        # Use the company's appointment when there is no local override.
        choices = [members[s['role']] if s['who'] == 'role' else {'': {s['person']}} for s in required]
        for area in set().union(*(options.keys() for options in choices)):
            candidates = [options.get(area, options.get('')) for options in choices]
            if all(candidates) and len(set().union(*candidates)) == 1:
                return True
        return False

    @staticmethod
    def _loses_steps(old, new):
        tiers = (old.get('tiers') or {}).get('enabled')
        if tiers and old.get('tiers') != new.get('tiers'):
            return True

        def special(step):
            who = step.get('who') or {}
            kind = step.get('kind')
            if (step.get('condition') or kind in ('notify', 'joint', 'any')
                    or who.get('missing_manager') == 'next'
                    or who.get('mode') in ('adapter', 'team', 'country')
                    or (who.get('mode') == 'people' and len(who.get('user_ids') or []) > 1)
                    or (tiers and step.get('min_amount'))):
                # A review and an approval both require this decider. Ignore
                # display titles and version-specific step keys.
                return ('approve' if kind == 'review' else kind, who, step.get('condition'),
                        step.get('min_amount', 0) if tiers else 0)
            return None

        remaining = [special(step) for step in new['steps']]
        for step in old['steps']:
            required = special(step)
            if required:
                if required not in remaining:
                    return True
                remaining.remove(required)
        return False

    def _checks(self, company, payload):
        binding = self._route(company)
        workflow = binding.workflow_id.with_env(self.env)
        old = workflow.published_version_id.definition
        definition = self._definition(payload, old)
        checks = self.engine._validate_definition_for_publish(workflow, definition)
        warnings = [dict(item, message=self.env._('The same person can prepare and approve this. Tick to accept.'))
                    if item['code'] == 'independence_off' else item for item in checks['warnings']]
        # Match the Matrix's publication preview, excluding separate routes
        # for divisions and schemes that this change leaves alone.
        requests = self.env['biz.approval.request'].sudo()
        domain = [('workflow_id', '=', workflow.id), ('state', 'in', ('pending', 'blocked'))]
        waiting = requests.search_count(domain)
        if waiting:
            if 'definition' in payload:
                # Undo still needs the tick for all waiting requests. Only the
                # current version was used for requests sent since this save.
                recent = requests.search_count(domain + [('version_id', '=', workflow.published_version_id.id)])
                if not recent:
                    message = _('Requests already waiting keep the steps they started with.')
                elif recent == 1:
                    message = _('One request sent since the save keeps the steps it started with.')
                else:
                    message = _('%(count)s requests sent since the save keep the steps they started with.', count=recent)
            else:
                message = (_('One request already waiting keeps the old steps.') if waiting == 1 else
                           _('%(count)s requests already waiting keep the old steps.', count=waiting))
            warnings.append(dict(code='waiting', message=message))
        if 'definition' not in payload and self._loses_steps(old, definition):
            warnings.append(dict(code='replace', message=_('This replaces steps that only apply sometimes. %(old)s',
                                                          old=self._sentence(old))))
        if self._money() and any(s['kind'] == 'fast' for s in definition['steps']):
            warnings.append(dict(code='money_fast',
                                 message=_('Payments of this kind will go through with nobody checking them.')))
        return definition, warnings, checks['errors']

    def confirmation(self, payload, company):
        issue = self.undo_blocked(company, payload) if 'definition' in payload else self.blocked(company, payload)
        if payload.get('mode') == 'keep' or issue:
            return []
        warnings = self._checks(company, payload)[1]
        # Structural warnings come from the pure Python validator. Translate
        # only known sentences, without substituting a different warning.
        def translated(message):
            if message == 'Only one person signs this off. Two people are safer when money or pay is involved.':
                return self.env._('Only one person signs this off. Two people are safer when money or pay is involved.')
            if message == 'Nobody checks this before it happens. Every one is still recorded.':
                return self.env._('Nobody checks this before it happens. Every one is still recorded.')
            if message == 'There are no steps, so requests will be applied immediately and recorded.':
                return self.env._('There are no steps, so requests will be applied immediately and recorded.')
            if message == 'This workflow only tells people; nobody approves. Requests will be applied immediately and recorded.':
                return self.env._('This workflow only tells people; nobody approves. Requests will be applied immediately and recorded.')
            if message == 'Money leaves the company on this one and only one person signs it off. Two people are the usual safeguard.':
                return self.env._('Money leaves the company on this one and only one person signs it off. Two people are the usual safeguard.')
            return message

        return [dict(w, message=translated(w['message'])) for w in warnings]

    def _checked(self, company, payload):
        definition, warnings, errors = self._checks(company, payload)
        if errors:
            raise UserError(_('Check the steps and the people in Approvals.'))
        for warning in warnings:
            if warning['code'] not in self.confirmations:
                raise UserError(warning['message'])
        return definition

    def _publish(self, company, definition, restore_name=None):
        from odoo.addons.biz_approval_workflow.models.seed_helper import NO_APPROVAL_NAME
        matrix = self.env[self.model]
        workflow = self._route(company).workflow_id.with_env(self.env)
        draft = matrix.get_workflow(workflow.id)['draft']
        # The bulk service looks up its fast route by name. Never leave an
        # ordinary route under that reserved name after re-enabling checks.
        meta = {}
        if restore_name:
            meta['name'] = restore_name
        elif workflow.name == NO_APPROVAL_NAME:
            meta['name'] = workflow.process_id.name
        result = matrix.save_draft(draft['version_id'], draft['draft_revision'], definition, meta=meta)
        if result['errors']:
            raise UserError(_('Check the steps and the people in Approvals.'))
        matrix.publish(draft['version_id'], result['draft_revision'],
                       reason=_('Reviewed during client set-up'), confirmations=list(self.confirmations))
        return [workflow.id, draft['version_id']]

    def _assert_published(self, company, definition, records):
        from odoo.addons.biz_approval_workflow.models import definition as D
        current = self.current(company)
        if (not current or [current['workflow'], current['version']] != records
                or D.canonical(current['definition']) != D.canonical(definition)):
            raise UserError(_('The approval steps did not match. Nothing was changed.'))

    def _save_reviewed(self, value, snapshot):
        if value['mode'] == 'keep':
            return []
        company = self.env.company
        with self.env.cr.savepoint():
            definition = self._checked(company, value)
            route = self._route(company)
            if value['mode'] == 'none':
                result = self.env[self.model].set_no_approval_bulk(
                    [self.question.process_key], company_id=company.id, include_exceptions=False,
                    reason=_('Reviewed during client set-up'), confirmations=list(self.confirmations))
                if not result['done'] or len(result['undo']) != 1:
                    raise UserError(_('Check the company approval steps for this request.'))
                if snapshot is not None:
                    snapshot.update(bulk=result['undo'], ended_revision=route.revision)
                records = self.target_ids(company, value)
                if self._route(company).id != result['undo'][0]['fast_binding'] or self.blocked(company, value):
                    raise UserError(_('The approval steps did not match. Nothing was changed.'))
            else:
                from odoo.addons.biz_approval_workflow.models.seed_helper import NO_APPROVAL_NAME
                if snapshot is not None and route.workflow_id.name == NO_APPROVAL_NAME:
                    snapshot['name'] = route.workflow_id.name
                records = self._publish(company, definition)
            self._assert_published(company, definition, records)
            return records

    def verify(self, company, expected, scope):
        super().verify(company, expected, scope)
        return expected

    def undo_issue(self, company, snapshot):
        if snapshot.get('bulk'):
            old = snapshot['value']
            binding = self.env['biz.approval.binding'].sudo().with_context(active_test=False).browse(
                old['binding']).exists()
            if (not binding or binding.active or binding.revision != snapshot['ended_revision']
                    or binding.workflow_id.id != old['workflow'] or binding.workflow_id.draft_version_id
                    or binding.workflow_id.published_version_id.id != old['version']):
                return _('This setting has been changed since. Open it in settings to change it.')
        return False

    def restore_snapshot(self, company, saved, records, snapshot):
        before = snapshot['value']
        definition = self._checked(company, before)
        if snapshot.get('bulk'):
            result = self.env[self.model].undo_no_approval_bulk(snapshot['bulk'], company_id=company.id)
            if result['restored'] != 1 or self._route(company).id != before['binding']:
                raise UserError(_('The earlier value could not be restored. Nothing was changed.'))
            restored = [before['workflow'], before['version']]
        else:
            restored = self._publish(company, definition, snapshot.get('name'))
        self._assert_published(company, definition, restored)

    def client_example(self, payload, company):
        return ''

    def example_fields(self, payload, company):
        if self.engine._capabilities_of(self.process).get('manager_mode'):
            return [dict(key='employee_id', label=_('Who is asking?'), type='person', required=False)]
        return []

    def example_people(self, term):
        route = self._route(self.env.company)
        rows = self.env[self.model].example_people(route.workflow_id.published_version_id.id, term=term)
        employees = self.env['hr.employee'].sudo().browse([row['id'] for row in rows])
        allowed = approval_staff(self.env(su=True), self.env.company, [('id', 'in', employees.user_id.ids)])
        ids = set(employees.filtered(lambda e: not e.user_id or e.user_id in allowed).ids)
        return [row for row in rows if row['id'] in ids]

    def example(self, payload, company, inputs):
        value = self.clean(payload)
        current = self.current(company)
        reason = self.blocked(company, value)
        if reason or not current:
            raise UserError(reason or _('No company route is set for this request.'))
        definition = self._definition(value, current['definition'])
        employee = self.env['hr.employee']
        if self.example_fields(value, company):
            if inputs.get('employee_id'):
                uid = _integer(inputs['employee_id'], _('Choose who is asking.'))
                employee = self.env[self.model]._example_employee(company, dict(employee_id=uid))
                if employee.user_id and not self._users(company, [('id', '=', employee.user_id.id)]):
                    raise UserError(_('Choose one staff member by their full name.'))
            elif any(step['who'].get('mode') in ('manager', 'skip') for step in definition['steps']):
                from odoo.addons.pb_approval_config.models.setup_rails import recovery_user_ids
                excluded = recovery_user_ids(self.env) | {SUPERUSER_ID}
                employee = employee.sudo().search([
                    ('company_id', '=', company.id), ('active', '=', True),
                    '|', ('user_id', '=', False), ('user_id', 'not in', list(excluded))], order='id', limit=1)
        limit = value.get('limit')
        fact, samples = None, [None]
        if limit:
            fact = limit['fact']
            spec = self._options(company)['facts'][fact]
            delta = 1 if spec['type'] == 'int' else min(1, limit['value'] or 1)
            samples = limit_samples(limit['value'], delta)
        from odoo.addons.biz_approval_workflow.models.chain_shim import SCOPE_RESOLVERS
        definitions = {step['key']: step for step in definition['steps']}
        roles, names = self.engine._naming(definition)
        names = {uid: approval_name(self.env, company, uid) for uid in names}
        scopes = []
        if employee:
            today = fields.Date.context_today(self.engine)
            scopes = [row['key'] for resolver in SCOPE_RESOLVERS
                      for row in resolver(self.env, employee, today) or [] if row.get('key')]
        lines = []
        for number in samples:
            ctx = example_context(company, self.question.process_key, fact, number, spec['unit'] if limit else None)
            if employee:
                ctx.update(scope_keys=scopes + [''], manager_uids=employee.parent_id.user_id.ids,
                           skip_manager_uids=employee.parent_id.parent_id.user_id.ids,
                           subject_uids=employee.user_id.ids)
                ctx['facts'].update(self.engine._grouping_unit_facts(definition, employee))
            preview = self.engine.preview(definition, ctx)
            decisions = []
            for step in preview['steps']:
                if not step['included'] or step['kind'] in ('notify', 'fast'):
                    continue
                who = definitions[step['key']]['who']
                label = approval_words.actor(self.env, who, roles, names, {}, set())
                people = approval_staff(self.env(su=True), company,
                                        [('id', 'in', [p['user_id'] for p in step['people']])])
                resolved = ', '.join(people.mapped('name')) or _('nobody yet')
                detail = resolved if label == resolved else _('%(role)s, %(people)s', role=label, people=resolved)
                if people and (step.get('issue') or {}).get('level') == 'block':
                    detail = _('%(person)s cannot approve this request', person=detail)
                decisions.append('%s. %s.' % (len(decisions) + 1, detail))
            if not decisions:
                result = _('No approval needed')
            elif employee:
                result = _("%(name)s's request would go to: %(steps)s", name=employee.name, steps=' '.join(decisions))
            else:
                result = _('This request would go to: %(steps)s', steps=' '.join(decisions))
            if fact:
                result = '%s · %s %s → %s' % (spec['label'], display_number(self.env, number), spec['unit'], result)
            lines.append(result)
        return '\n'.join(lines)
