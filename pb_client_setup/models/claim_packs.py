"""Guided claims and travel. Only Confirm and Undo call the owning services."""
import json

from babel.numbers import format_decimal

from odoo import _, fields
from odoo.exceptions import UserError

from ..released import numbered
from .company_packs import LocalAnswer
from .money import money_digits, parse_money
from .packs import _integer, _keys, _step, _text
from .people_packs import PeopleTable
from .roster_packs import _later
from .time_packs import CompanyValues, _box_error, _row_error


class ExpenseLink:
    action = 'pb_expenses_hub.action_pb_expenses_hub'
    check_saved = True

    def available_current(self, company, payload):
        try:
            return self.current(company, payload)
        except (UserError, LookupError, ValueError):
            return None

    def client_match(self, company, decision):
        if self.recorded_match(decision):
            return super().client_match(company, decision)
        if (decision.decision != 'updated' or not decision.reviewed or not decision.before
                or decision.answer_id.plan_id.company_id != company or decision.answer_id.question_id != self.question
                or decision.revision != decision.answer_id.revision):
            return None, False
        current = self.available_current(company, decision.reviewed)
        return current, self.equal(current, decision.reviewed) is True

    def link(self):
        return dict(action=self.action, context={'pb_lens': 'workspace_settings'}, label=self.label,
                    expense_step=self.ref, open_label=_('Open %(place)s', place=self.label))

    def can_open(self, company, payload=None):
        return not self.review_access(company)

    def review_access(self, company):
        if company != self.env.company or not self.env.user.has_group('base.group_system'):
            return _('Ask an administrator for this company to check this answer.')
        reason = self.blocked(company)
        if reason:
            return reason
        if not self._allowed(company):
            return (_('Ask an HR manager to check the trip costs.') if self.name == 'trip_cost_types'
                    else _('Ask an expense or payroll manager to check this answer.'))
        return False

    def save_access(self, company, payload, undo=False):
        return self.review_access(company)


class ClaimChoice(ExpenseLink, LocalAnswer, CompanyValues):
    model = 'pb.expense.pay.setup'
    ref = 'pb_expense_payroll.action_pb_expense_pay_setup'

    @property
    def label(self):
        return _('Expenses › Settings › How claims are paid')

    def later(self, company):
        if self.model not in self.env or self.field not in self.env[self.model]._fields:
            return _later(_('We will ask this after claim payments are set up.'))
        setup = self.env[self.model]
        company_fields = {'pb_claims_paid_by', 'pb_claims_paid_by_changed_by', 'pb_claims_paid_by_changed_on'}
        if self.field == 'allow_over':
            company_fields.add('pb_expense_allow_over')
        if (not company_fields.issubset(company._fields)
                or not {'paid_by', 'company_id', 'changed_words', 'waiting_words'}.issubset(setup._fields)
                or not all(callable(getattr(setup, key, None)) for key in ('_pb_can_setup', 'action_save'))
                or 'pb.settings' not in self.env or not all(callable(getattr(self.env['pb.settings'], key, None))
                                                            for key in ('claims_pay', 'claims_pay_save'))):
            return _later(_('Ask your Payobook team to update Expenses before you continue.'))
        return False

    def _allowed(self, company):
        if self.later(company):
            return False
        setup = self.service(company)
        return self._has_access(setup, 'create') and setup._pb_can_setup()

    @property
    def fields(self):
        return (self.field,)

    def choices(self, company):
        if self.later(company):
            return {}
        if self.field == 'paid_by':
            return dict(self.env[self.model]._fields[self.field]._description_selection(self.env))
        return {'yes': _('Yes'), 'no': _('No')}

    def steps(self, payload):
        return [_step(self.field, self.question.name, 'one', self.choices(self.env.company))]

    def _labels(self, company):
        return self.choices(company) or (
            {'finance': _('By finance'), 'payrun': _('In the next pay run')}
            if self.field == 'paid_by' else {'yes': _('Yes'), 'no': _('No')})

    def previous_text(self, value):
        if isinstance(value, dict) and 'choice' not in value and self.later(self.env.company):
            choice = value.get(self.field, value.get('choice'))
            if isinstance(choice, str):
                return value.get('words') or self._labels(self.env.company).get(choice, '')
        return super().previous_text(value)

    def read_answer(self, value):
        if isinstance(value, dict) and 'choice' in value:
            try:
                return self.from_answer(value)
            except UserError:
                return {}
        if isinstance(value, dict) and set(value) == {self.field}:
            return value
        return super().read_answer(value)

    def from_answer(self, value):
        if isinstance(value, dict) and 'choice' in value:
            _keys(value, ('choice', 'words'))
            return self.sheet_choice(value['choice'])
        return super().from_answer(value)

    def client_match(self, company, decision):
        answer = decision.answer_id
        if (decision.decision == 'updated' and not decision.before and answer.plan_id.company_id == company
                and answer.question_id == self.question and decision.revision == answer.revision
                and isinstance(answer.value, dict) and 'choice' in answer.value):
            # Earlier saves recorded no previous setting. Recheck the live
            # value, but never manufacture an Undo snapshot.
            value = self.read_answer(decision.accepted_correction or answer.value)
            current = self.available_current(company, value)
            return current, bool(value and current == value)
        return super().client_match(company, decision)

    def sheet_choices(self):
        return [dict(key=key, label=label, usual=False)
                for key, label in self.choices(self.env.company).items()]

    def sheet_choice(self, key):
        return self.clean({self.field: key})

    def _answered(self, key, payload):
        value = payload.get(key)
        return isinstance(value, str) and value in self.choices(self.env.company)

    def clean(self, payload):
        _keys(payload, self.fields)
        if not self._answered(self.field, payload):
            raise _box_error(self.field, self.question.name)
        return {self.field: payload[self.field]}

    def lines(self, payload, company):
        value = payload.get(self.field, payload.get('choice'))
        label = self._labels(company).get(value) if isinstance(value, str) else None
        return [(self.question.name, label)] if label else []

    def current(self, company, payload=None):
        if self.later(company):
            return None
        if self.field == 'paid_by':
            value = company.sudo().pb_claims_paid_by or 'finance'
        else:
            value = 'yes' if company.sudo().pb_expense_allow_over else 'no'
        return {self.field: value} if value in self.choices(company) else None

    def _save(self, value):
        reason = self.later(self.env.company)
        if reason:
            raise UserError(reason['admin'])
        chosen = value[self.field]
        self._checked(self.env['pb.settings'].claims_pay_save({
            self.field: chosen if self.field == 'paid_by' else chosen == 'yes'}))
        return self.env.company.ids

    def same_target(self, company, saved, records):
        return records == company.ids


class ClaimOverLimit(ClaimChoice):
    name = 'claim_over_limit'
    field = 'allow_over'

    def confirmation(self, payload, company):
        if not self.later(company) and payload[self.field] == 'yes' and payload != self.current(company):
            return [dict(code='over', message=_('People can send claims above their limit. The approver decides.'))]
        return []


class ClaimPayment(ClaimChoice):
    name = 'claim_payment'
    field = 'paid_by'

    def later(self, company):
        reason = super().later(company)
        if reason:
            return reason
        try:
            from odoo.addons.pb_expense_payroll.models.common import scheme_asks_file
        except ImportError:
            scheme_asks_file = None
        if (not callable(scheme_asks_file) or 'hr.formula.config' not in self.env
                or not {'company_id', 'state', 'parent_branch_id', 'currency_id'}.issubset(
                    self.env['hr.formula.config']._fields)):
            return _later(_('Ask your Payobook team to update Expenses before you continue.'))
        return False

    def confirmation(self, payload, company):
        if self.later(company) or payload == self.current(company):
            return []
        ticks = []
        if payload['paid_by'] == 'payrun':
            ticks.append(dict(code='pay', message=_(
                'Approved claims are added to the next regular pay with no tax. Finance no longer pays them.')))
            from odoo.addons.pb_expense_payroll.models.common import scheme_asks_file
            schemes = self.env['hr.formula.config'].sudo().search([
                ('company_id', '=', company.id), ('state', '=', 'active'), ('parent_branch_id', '=', False)])
            count = sum(bool(scheme_asks_file(self.env, scheme) or
                             (scheme.currency_id or company.currency_id) != company.currency_id)
                        for scheme in schemes)
            if count:
                ticks.append(dict(code='manual', message=_(
                    'Pay schemes using a file or another currency: %(count)s. Check these claims by hand. '
                    'They are not added automatically.', count=count)))
        waiting = self.env['pb.settings'].claims_pay().get('waiting_words')
        if not waiting:
            # An unsaved form may have no default company yet.
            waiting = self.service(company).new(dict(company_id=company.id)).waiting_words
        if waiting:
            ticks.append(dict(code='waiting', message=waiting))
        return ticks

    def warnings(self, payload, company):
        return [_('Claims approved before the change keep their payment method, even after Undo.')]


class ExpenseRows(ExpenseLink, PeopleTable):
    """Use the shared table validator, but keep the owning service's row snapshots."""
    def _ready(self):
        methods = ('_setup_state', '_setup_save', '_setup_undo') + self.required_methods
        return self.model in self.env and all(callable(getattr(self.env[self.model], method, None))
                                              for method in methods)

    def _update_needed(self):
        if self.model in self.env and not self._ready():
            return _later(_('Ask your Payobook team to update Expenses before you continue.'))
        return False

    def preview(self, payload):
        # Display a saved row even if its supporting app has since changed.
        rows = payload.get('rows') if isinstance(payload, dict) else None
        if rows and all(isinstance(r, dict) and set(r) == set(self.columns)
                        and ('amount' not in r or type(r['amount']) in (int, float)) for r in rows):
            return _text(self.lines(payload, self.env.company))
        return super().preview(payload)

    def _allowed(self, company):
        return self._ready() and self._has_access(self.service(company), 'read', 'write', 'create')

    def hidden(self, company, payload):
        # A reviewed payload can bypass clean() after a supporting app rollback.
        if not self._ready():
            return []
        return super().hidden(company, payload)

    def _require_service(self, company):
        if not self._ready():
            raise UserError(self.later(company)['admin'])

    def _lookup(self, company, row):
        self._require_service(company)
        # Plan readers can see the relevant rows, never the staff behind them.
        return self.service(company).sudo()._setup_state(row)

    def current(self, company, payload=None):
        if not payload or not self._ready():
            return None
        return dict(rows=[self._visible(row, state) for row, state in
                          zip(payload['rows'], self.hidden(company, payload))])

    def match_equal(self, current, reviewed):
        # The rows are already in answer order. A missing limit must never
        # become equal to a zero limit through the generic empty-value rules.
        return self.equal(current, reviewed)

    def client_match(self, company, decision):
        if not self._ready():
            return None, False
        current, same = super().client_match(company, decision)
        if same and not self.same_target(company, decision.reviewed, decision.records):
            return current, False
        return current, same

    def _save_reviewed(self, value, snapshot):
        self._require_service(self.env.company)
        company = self.env.company
        self._check_confirmations(value)
        old = self.hidden(company, value)
        if snapshot is not None and old != snapshot['hidden']:
            raise UserError(_('The settings changed. Check the rows again.'))
        service = self.service(company)
        for row, state in zip(value['rows'], old):
            if self._visible(row, state) != row:
                service._setup_save(row, state)
        return self.target_ids(company, value)

    def _restore_row(self, service, old, now, _snapshot):
        service._setup_undo(old, now)

    def restore_snapshot(self, company, saved, records, snapshot):
        self._require_service(company)
        # Never restore only part of a table from an incomplete snapshot.
        states = snapshot['saved_hidden']
        if (len(states) != len(saved['rows']) or len(states) != len(snapshot['hidden'])
                or [row['id'] for row in states] != records):
            raise UserError(_('The settings changed. Check the rows again.'))
        for tick in self.undo_confirmation(snapshot, company):
            if tick['code'] not in self.confirmations:
                raise UserError(tick['message'])
        service = self.service(company)
        pairs = list(zip(snapshot['hidden'], states))
        for old, now in pairs:
            if old != now:
                self._restore_row(service, old, now, snapshot)
        for old, now in pairs:
            expected = old if old['id'] else dict(now, active=False)
            if service._setup_state(expected) != expected:
                raise UserError(_('The earlier value could not be restored. Nothing was changed.'))


class TripCostTypes(ExpenseRows):
    name = 'trip_cost_types'
    model = 'pb.trip.expense.category'
    ref = 'pb_business_trip.action_pb_trip_expense_category'
    columns = ('name',)
    required_methods = ('_setup_name_key', '_setup_shared', '_setup_lock', '_setup_trip_issue')

    @property
    def label(self):
        return _('Expenses › Settings › Trip expense categories')

    def later(self, company):
        if self.model not in self.env:
            return _later(_('We will ask this after business trips are set up.'))
        return self._update_needed()

    def choices(self, company):
        if self.later(company):
            return {}
        service = self.service(company).sudo()
        hub = self.env.ref(self.action, raise_if_not_found=False)
        # The client page reads this plan with elevated access. Check the
        # signed-in person's own roles before offering the Settings link.
        user = self.env.user
        can_open = (hub and not user.share and user._has_group('base.group_system')
                    and user._has_group('hr.group_hr_manager') and self.can_open(company))
        return dict(items=service.search([]).mapped('name'), title=_('Trip cost'), add=_('Add a trip cost'),
                    current=_('Current trip costs'), empty=_('No trip costs yet.'),
                    help=_('To rename a cost or switch one off, use'), path=self.label,
                    url='/bizapp/action-%s' % hub.id if can_open else False,
                    step=self.ref)

    def steps(self, payload):
        choices = self.choices(self.env.company)
        # Only translate names in the draft. Do not send the archived list.
        if choices and self.env.lang != 'en_US':
            names = self._names(self.env.company)
            choices['names'] = {row['name']: names[row['name']] for row in self.read_answer(payload).get('rows', [])
                                if row['name'] in names}
        return [_step('rows', self.question.name, self.name, choices)]

    def _ready(self):
        return super()._ready() and {'active', 'name', 'sequence'}.issubset(self.env[self.model]._fields)

    def _check_cost_columns(self, payload):
        if isinstance(payload, dict) and isinstance(payload.get('rows'), list):
            for index, row in enumerate(payload['rows']):
                if isinstance(row, dict) and row.keys() - {'name'}:
                    raise _row_error(index, 'name', _('Enter only the trip cost name. To change an existing cost, use Trip expense categories.'))

    def _additions(self, value):
        # Earlier edit requests cannot be interpreted as additions or Keep.
        self._check_cost_columns(value)
        _keys(value, self.fields)
        rows = value.get('rows')
        if not isinstance(rows, list):
            raise UserError(_('Check the answer and try again.'))
        additions = []
        for row in rows:
            _keys(row, ('name',))
            if not isinstance(row.get('name'), str):
                raise UserError(_('Check the answer and try again.'))
            additions.append(dict(name=row['name']))
        return dict(rows=additions)

    def no_change(self, payload):
        return self.read_answer(payload) == {'rows': []}

    def read_answer(self, value):
        try:
            return self._additions(value)
        except UserError:
            return {}

    def previous_text(self, value):
        if not isinstance(value, dict) or self.read_answer(value):
            return ''
        rows = value.get('rows')
        if numbered(value):
            return super().previous_text(value)
        if not isinstance(rows, list):
            rows = [value]
        # Keep unfamiliar cells visible without exposing internal field names.
        return ' · '.join(', '.join(str(cell) for cell in row.values()
                                    if type(cell) in (str, int, float) and cell != '')
                          for row in rows if isinstance(row, dict))

    def comparison_value(self, stored):
        return self.read_answer(stored) or stored

    def from_answer(self, value):
        return self.clean(self._additions(value))

    def saved_payload(self, company, value, reviewed):
        return self._additions(reviewed or value)

    def clean(self, payload):
        if payload == {'rows': []}:
            self._require_service(self.env.company)
            return payload
        self._check_cost_columns(payload)
        return super().clean(payload)

    def _validation_choices(self, company):
        return {}

    def _clean(self, raw, options, result):
        name = self._text_cell(raw, 'name', _('the trip cost name'), 200)
        state = self._lookup(self.env.company, dict(name=name))
        key = self.service(self.env.company)._setup_name_key
        if any(key(row['name']) == key(state['name']) for row in result):
            self._refuse('name', _('The trip cost name “%s” is already in use.', name))
        return dict(name=state['name'])

    def _visible(self, row, state):
        return dict(name=state['name']) if state['active'] else dict(row, missing=True)

    def match_equal(self, current, reviewed):
        # Only for a recorded match. ExpenseRows.client_match also verifies
        # each stored record id. Save verification and Undo stay strict.
        return bool(current and reviewed and current['rows']
                    and len(current['rows']) == len(reviewed['rows'])
                    and all(not row.get('missing') for row in current['rows']))

    def _names(self, company):
        if not self._ready() or self.env.lang == 'en_US':
            return {}
        items = self.service(company).sudo().with_context(active_test=False).search([])
        return {source.name: item.name for source, item in zip(items.with_context(lang='en_US'), items)}

    def lines(self, payload, company):
        names = self._names(company)
        return [(names.get(row['name'], row['name']), _('Not set yet') if row.get('missing') else _('In use'))
                for row in payload['rows']] or [(self.question.name, _('No change'))]

    def confirmation(self, payload, company):
        if not self._ready():
            return []
        ticks = []
        names = self._names(company)
        states = self.hidden(company, payload)
        for old in states:
            if old['active']:
                continue
            if old['id']:
                ticks.append(dict(code='restore-%s' % old['id'], message=_(
                    'Switch “%s” back on.', names.get(old['name'], old['name']))))
        if self.service(company)._setup_shared() and any(not item['active'] for item in states):
            ticks.insert(0, dict(code='shared', message=_('Every company here uses this list.')))
        return ticks

    def _used_elsewhere(self, company, now):
        # Only a later settled revision supersedes a saved match.
        # Return only a yes/no result, never another company's records.
        self.env['pb.cs.answer'].sudo().flush_model(['plan_id', 'question_id', 'revision', 'value'])
        self.env['pb.cs.plan'].sudo().flush_model(['company_id'])
        self.env['pb.cs.requirement'].sudo().flush_model(['answer_id', 'decision', 'records', 'reviewed', 'revision'])
        self.env.cr.execute("""
            SELECT EXISTS (
                SELECT 1 FROM pb_cs_requirement r
                JOIN pb_cs_answer a ON a.id = r.answer_id
                JOIN pb_cs_plan p ON p.id = a.plan_id
                WHERE r.decision IN ('updated', 'accepted') AND a.question_id = %s AND p.company_id <> %s
                  AND NOT EXISTS (
                      SELECT 1 FROM pb_cs_requirement newer
                       WHERE newer.answer_id = r.answer_id AND newer.revision > r.revision
                         AND newer.decision IN ('updated', 'accepted')
                  )
                  AND (r.records @> %s::jsonb OR EXISTS (
                      SELECT 1 FROM jsonb_array_elements(COALESCE(
                          r.reviewed->'rows', CASE WHEN r.revision = a.revision THEN a.value->'rows' END
                      )) AS cost
                      WHERE cost->>'id' = %s OR lower(trim(cost->>'name')) = lower(trim(%s))
                  ))
            )
        """, (self.question.id, company.id, json.dumps([now['id']]),
              str(now['id']), now['name']))
        return self.env.cr.fetchone()[0]

    def can_restore(self, snapshot):
        return (super().can_restore(snapshot) and bool(snapshot.get('saved_hidden'))
                and all(set(row) == {'id', 'name', 'active'} for row in snapshot['saved_hidden']))

    def undo_issue(self, company, snapshot):
        if not self._ready() or not self.can_restore(snapshot):
            return False
        service = self.service(company)
        for old, now in zip(snapshot['hidden'], snapshot['saved_hidden']):
            if old['active'] or not now['active']:
                continue
            if service._setup_shared() and self._used_elsewhere(company, now):
                return _('Other companies also use this list. Ask your Payobook team.')
            issue = service._setup_trip_issue(now['id'])
            if issue:
                return issue
        return False

    def restore_snapshot(self, company, saved, records, snapshot):
        self._require_service(company)
        self.service(company)._setup_lock()
        issue = self.undo_issue(company, snapshot)
        if issue:
            raise UserError(issue)
        super().restore_snapshot(company, saved, records, snapshot)


class ClaimYearLimits(ExpenseRows):
    name = 'claim_year_limits'
    model = 'pb.expense.allowance'
    ref = 'pb_expense_allowance.action_pb_expense_allowance'
    columns = ('kind', 'name', 'year', 'currency', 'amount')
    required_methods = ('_setup_kinds', '_setup_claims', '_setup_undo_issue', '_setup_over_count')

    @property
    def label(self):
        return _('Expenses › Settings › Yearly claim limits')

    def later(self, company):
        update = self._update_needed()
        if update:
            return update
        if self.model not in self.env or not self.service(company).sudo()._setup_kinds():
            return _later(_('We will ask this after you have kinds of expense to choose from.'))
        return False

    def _page_names(self, company, payload):
        if not self._ready():
            return {}
        ids = {row['kind'] for row in payload['rows']}
        kinds = self.service(company).sudo()._setup_kinds()
        return {item.id: item.name for item in kinds if item.id in ids}

    def equal(self, a, b):
        # The current display name can change without changing a limit.
        def values(payload):
            if isinstance(payload, dict) and 'rows' in payload:
                return [dict(row, name=None) for row in payload['rows']]
            return payload
        return super().equal(values(a), values(b))

    def _money(self, amount, currency):
        return '%s %s' % (currency, format_decimal(amount, locale=self.env.lang or 'en_US', decimal_quantization=False))

    def _ready(self):
        return (super()._ready() and 'pb_expense_allow_over' in self.env.company._fields
                and {'company_id', 'product_id', 'employee_id', 'year', 'currency_id', 'amount'}.issubset(
                    self.env[self.model]._fields))

    def _zero_note(self, company):
        if 'pb_expense_allow_over' not in company._fields:
            return _('Ask your Payobook team to update Expenses before you continue.')
        # An active zero leaves nothing to spend. The separate company
        # setting decides whether a claim above that limit can still be sent.
        if company.pb_expense_allow_over:
            return _('For staff without their own limit, every claim for this in %(year)s goes over the limit. The approver decides.')
        return _('Staff without their own limit cannot claim this in %(year)s.')

    def choices(self, company):
        if not self._ready():
            return {}
        service = self.service(company).sudo()
        today = fields.Date.context_today(self.question)
        currency = company.currency_id
        products = service._setup_kinds()
        kinds = {kind.id: kind.name for kind in products}
        sources = {kind.id: kind.name for kind in products.with_context(lang='en_US')}
        limits = []
        counts = {}
        for limit in service.search([('company_id', '=', company.id), ('product_id', 'in', list(kinds))]):
            if limit.employee_id:
                key = (limit.year, limit.product_id.id)
                counts[key] = counts.get(key, 0) + 1
                continue
            limits.append(dict(year=limit.year, kind=limit.product_id.id, personal=False,
                               fixed=limit.currency_id != currency, money=self._money(limit.amount, limit.currency_id.name)))
        for (year, kind), count in counts.items():
            label = _('1 person has their own limit.') if count == 1 else _('%s people have their own limit.', count)
            limits.append(dict(year=year, kind=kind, personal=True, fixed=True, label=label))
        return dict(kinds=kinds, sources=sources, currency=currency.name, digits=money_digits(currency), limits=limits,
                    year=today.year + int(today.month >= 11), titles=[_('Kind of expense'), _('Year'), _('Yearly limit')],
                    add=_('Add a limit'), fixed=_('Another currency'),
                    current=_('Current limits'), everyone=_('Everyone'), zero=self._zero_note(company),
                    reenter=_('Enter a new amount in %s', currency.name))

    def _clean(self, raw, options, result):
        kind = _integer(raw.get('kind'), _('Choose a current kind of expense.'))
        name = options['sources'].get(kind)
        if not name:
            self._refuse('kind', _('Choose a current kind of expense.'))
        try:
            year = _integer(raw.get('year'), _('Enter a year from 2000 to 2100.'), 2000, 2100)
        except UserError as exc:
            self._refuse('year', str(exc))
        if any(row['year'] != year or row['kind'] == kind for row in result):
            self._refuse('year', _('Use one year and list each kind of expense once.'))
        currency = options['currency']
        if raw.get('currency') != currency:
            self._refuse('amount', _('Use %(currency)s for %(kind)s in %(year)s.', currency=currency, kind=options['kinds'][kind], year=year))
        if any(item['kind'] == kind and item['year'] == year and item['fixed'] and not item['personal']
               for item in options['limits']):
            self._refuse('kind', _('Check %(kind)s for %(year)s in Yearly claim limits.', kind=options['kinds'][kind], year=year))
        try:
            amount = parse_money(self.env, raw.get('amount'), options['digits'])
            if amount >= 10**12:
                raise UserError(_('This amount is too large.'))
        except UserError as error:
            self._refuse('amount', '%s · %s · %s — %s' % (options['kinds'][kind], year, currency, error))
        return dict(kind=kind, name=name, year=year, currency=currency, amount=amount)

    def _visible(self, row, state):
        return dict(row, amount=state['amount'] if state['active'] else None)

    def lines(self, payload, company):
        names = self._page_names(company, payload)
        lines = []
        for row in payload['rows']:
            amount = row['amount']
            value = _('No limit') if amount is None else self._money(amount, row['currency'])
            if amount == 0:
                value += ' · ' + self._zero_note(company) % {'year': row['year']}
            lines.append(('%s · %s' % (names.get(row['kind'], row['name']), row['year']), value))
        return lines

    def _save_reviewed(self, value, snapshot):
        self._require_service(self.env.company)
        # A previously approved claim did not use the new limit. A pending
        # claim approved afterwards did. Keep those two cases separate.
        if snapshot is not None:
            service = self.service(self.env.company)
            snapshot['claims'] = {str(row['kind']): service._setup_claims(row) for row in value['rows']}
        return super()._save_reviewed(value, snapshot)

    def undo_issue(self, company, snapshot):
        if not self._ready():
            return False
        service = self.service(company)
        names = self._page_names(company, dict(rows=snapshot.get('saved_hidden', [])))
        for old, now in zip(snapshot.get('hidden', []), snapshot.get('saved_hidden', [])):
            if old != now:
                issue = service._setup_undo_issue(now, snapshot.get('claims', {}).get(str(now['kind'])))
                if issue:
                    return '%s · %s — %s' % (names.get(now['kind'], now['name']), now['year'], issue)
        return False

    def _restore_row(self, service, old, now, snapshot):
        service._setup_undo(old, now, baseline=snapshot.get('claims', {}).get(str(now['kind'])))

    def _ticks(self, company, rows):
        if not self._ready():
            return []
        ticks = [dict(code='limits', message=_('Staff see this limit at once.'))]
        names = self._page_names(company, dict(rows=rows))
        for index, row in enumerate(rows):
            if row['amount'] is None:
                continue
            title = '%s · %s · %s' % (names.get(row['kind'], row['name']), row['year'], self._money(row['amount'], row['currency']))
            if not row['amount']:
                note = self._zero_note(company) % {'year': row['year']}
                ticks.append(dict(code='zero%s' % index, message=title + ' · ' + note))
            count = self.service(company)._setup_over_count(row)
            if count:
                ticks.append(dict(code='above%s-%s' % (index, count), message=title + ' · ' + _(
                    'People already above this limit, including claims awaiting approval: %s.', count)))
        return ticks

    def confirmation(self, payload, company):
        return self._ticks(company, payload['rows'])

    def undo_confirmation(self, snapshot, company):
        return self._ticks(company, snapshot['value']['rows'])
