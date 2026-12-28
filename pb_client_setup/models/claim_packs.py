"""Guided claims and travel. Only Confirm and Undo call the owning services."""
import json

from babel.numbers import format_decimal

from odoo import _, fields
from odoo.exceptions import UserError

from .company_packs import LocalAnswer
from .money import money_digits, parse_money
from .packs import _integer, _keys, _step, _text
from .people_packs import PeopleTable, _normal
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
        return False

    def _allowed(self, company):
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

    def previous_text(self, value):
        if isinstance(value, dict) and value.get('choice') and not self.choices(self.env.company):
            # The historical labels remain readable even if the app is gone.
            labels = ({'finance': _('By finance'), 'payrun': _('In the next pay run')}
                      if self.field == 'paid_by' else {'yes': _('Yes'), 'no': _('No')})
            return value.get('words') or labels.get(value['choice'], '')
        return super().previous_text(value)

    def read_answer(self, value):
        if isinstance(value, dict) and 'choice' in value:
            try:
                return self.from_answer(value)
            except UserError:
                return {}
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
            value = self.read_answer(decision.reviewed or answer.value)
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
        value = payload.get(self.field)
        label = self.choices(company).get(value) if isinstance(value, str) else None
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
        if payload[self.field] == 'yes' and payload != self.current(company):
            return [dict(code='over', message=_('People can send claims above their limit. The approver decides.'))]
        return []


class ClaimPayment(ClaimChoice):
    name = 'claim_payment'
    field = 'paid_by'

    def confirmation(self, payload, company):
        if payload == self.current(company):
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
        waiting = self.env['pb.settings'].claims_pay()['waiting_words']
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
        # A saved addition now has the same name as an existing cost. Describe
        # its stored values without treating it as a second request to add it.
        rows = payload.get('rows') if isinstance(payload, dict) else None
        if rows and all(isinstance(r, dict) and set(r) == set(self.columns)
                        and ('amount' not in r or type(r['amount']) in (int, float)) for r in rows):
            return _text(self.lines(payload, self.env.company))
        return super().preview(payload)

    def _allowed(self, company):
        return self._has_access(self.service(company), 'read', 'write', 'create')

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
        # Turn on replacements before switching off the old choices.
        for row, state in sorted(zip(value['rows'], old), key=lambda pair: not pair[0].get('active', True)):
            if self._visible(row, state) != row:
                self._save_row(service, row, state)
        return self.target_ids(company, value)

    def _save_row(self, service, row, state):
        service._setup_save(row, state)

    def _restore_row(self, service, old, now, _snapshot):
        service._setup_undo(old, now)

    def _matches_row(self, _service, current, expected, _snapshot, _saved):
        return current == expected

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
        for old, now in sorted(pairs, key=lambda pair: not pair[0]['active']):
            if old != now:
                self._restore_row(service, old, now, snapshot)
        for old, now in pairs:
            expected = old if old['id'] else dict(now, active=False)
            if not self._matches_row(service, service._setup_state(expected), expected, snapshot, now):
                raise UserError(_('The earlier value could not be restored. Nothing was changed.'))


class TripCostTypes(ExpenseRows):
    name = 'trip_cost_types'
    model = 'pb.trip.expense.category'
    ref = 'pb_business_trip.action_pb_trip_expense_category'
    columns = ('name', 'id', 'sequence', 'active', 'rename')
    required_methods = ('_setup_shared', '_setup_languages', '_setup_matches', '_setup_lock',
                        '_setup_usage', '_setup_change_issue', '_setup_reorder')

    def _save_reviewed(self, value, snapshot):
        self._require_service(self.env.company)
        if snapshot is not None:
            snapshot['languages'] = sorted(self.service(self.env.company)._setup_languages())
        return super()._save_reviewed(value, snapshot)

    def _matches_row(self, service, current, expected, snapshot, saved):
        # Older saves recorded the translated names without a language list.
        scope = service._setup_languages(snapshot.get('languages', saved['names']))
        return service._setup_matches(current, expected, scope)

    def matches_saved_hidden(self, company, payload, snapshot):
        if not self._ready():
            return False
        saved = snapshot.get('saved_hidden') or []
        current = self.saved_hidden(company, payload, snapshot)
        service = self.service(company)
        return len(current) == len(saved) and all(
            self._matches_row(service, row, expected, snapshot, expected)
            for row, expected in zip(current, saved))

    def _created_ids(self, company):
        # Only a real creation in this company's saved history grants the
        # right to reorder a shared cost. A matched or reused cost does not.
        decisions = self.env['pb.cs.requirement'].sudo().search([
            ('answer_id.plan_id.company_id', '=', company.id),
            ('answer_id.question_id', '=', self.question.id), ('decision', '=', 'updated')])
        return {ident for decision in decisions
                for ident, old in zip(decision.records or [], (decision.before or {}).get('hidden', []))
                if not old['id']}

    def edit_value(self, answer):
        # Bind even older additions to the id recorded at Confirm. Start the
        # next edit with the current order, including changes made in Settings.
        decision = answer.env['pb.cs.requirement'].sudo().search([
            ('answer_id', '=', answer.id), ('revision', '=', answer.revision),
            ('decision', '=', 'updated')], limit=1)
        rows = (answer.value or {}).get('rows', [])
        ids = decision.records or []
        if not ids or len(ids) != len(rows) or not self._ready():
            return answer.value
        service = self.service(answer.plan_id.company_id).sudo().with_context(active_test=False, lang='en_US')
        items = {item.id: item for item in service.browse(ids).exists()}
        return dict(rows=[dict(row, id=ident, name=items[ident].name, sequence=items[ident].sequence, rename=False)
                          if ident in items else dict(row, id=ident)
                          for row, ident in zip(rows, ids)])

    def _own_order(self, company, old, now):
        return (old['active'] and now['active'] and old['id'] == now['id']
                and old['name'] == now['name'] and old['id'] in self._created_ids(company))

    def _save_row(self, service, row, state):
        if service._setup_shared() and self._own_order(self.env.company, state, row):
            service._setup_reorder(state, row['sequence'])
        else:
            service._setup_save(row, state)

    def _restore_row(self, service, old, now, snapshot):
        if service._setup_shared() and self._own_order(self.env.company, old, now):
            service._setup_reorder(now, old['sequence'])
        else:
            service._setup_undo(old, now, languages=snapshot.get('languages'))

    @property
    def label(self):
        return _('Expenses › Settings › Trip expense categories')

    def later(self, company):
        if self.model not in self.env:
            return _later(_('We will ask this after business trips are set up.'))
        return self._update_needed()

    def _cost_options(self, company):
        if not self._ready():
            return {}
        items = self.service(company).sudo().with_context(active_test=False).search([])
        sources = {item.id: item.name for item in items.with_context(lang='en_US')}
        return dict(sources=sources, items=[
            dict(id=item.id, name=item.name, sequence=item.sequence, active=item.active)
            for item in items])

    def choices(self, company):
        options = self._cost_options(company)
        if not options:
            return {}
        orderable = sorted(self._created_ids(company).intersection(options['sources']))
        return dict(options, shared=self.service(company)._setup_shared(), orderable=orderable,
            titles=[_('Trip cost'), _('Order'), _('In use')],
            shared_note=_('All companies share this list. Add a new cost or enter a switched-off cost’s name to use it again.'),
            add=_('Add a trip cost'), choose=_('Change a trip cost'), on=_('In use'), off=_('Switched off'))

    def _cost_name(self, row, options):
        # Translate the unchanged source only. During creation older answers
        # have a zero id, so resolve the source name as a fallback.
        ident, name = row.get('id'), row['name']
        for item in options.get('items', []):
            if ident and ident != item['id']:
                continue
            if name == options['sources'][item['id']]:
                return item['name']
        return name

    def _clean(self, raw, options, result):
        ident = _integer(raw.get('id', 0), _('Choose a trip cost.'), 0)
        name = self._text_cell(raw, 'name', _('the trip cost name'), 200)
        bound = bool(ident)
        stored = 'rename' in raw
        if stored and type(raw['rename']) is not bool:
            self._refuse('name', _('Check the trip cost named “%s” again.', name))
        if bound:
            item = next((item for item in options['items'] if item['id'] == ident), None)
            if not item:
                self._refuse('name', _('Check the trip cost named “%s” again.', name))
        else:
            key = _normal(name)
            matches = [item for item in options['items']
                       if key == _normal(options['sources'][item['id']])
                       or (not stored and key == _normal(item['name']))]
            if len(matches) > 1:
                self._refuse('name', _('The trip cost name “%s” is already in use.', name))
            item = matches[0] if matches else None
        rename = False
        if item:
            ident = item['id']
            source = options['sources'][ident]
            # A reviewer may use a different language. Only the first
            # submission (or an explicit text edit) interprets the page name.
            rename = bound and raw.get('rename', name not in (source, item['name']))
            if not rename:
                name = source
        shown = self._cost_name(dict(id=ident, name=name), options)
        if any(_normal(row['name']) == _normal(name) or (ident and row['id'] == ident) for row in result):
            self._refuse('name', _('The trip cost name “%s” is already in use.', shown))
        try:
            sequence = raw.get('sequence')
            if sequence in (None, ''):
                sequence = item['sequence'] if item else 10
            order = _integer(sequence, _('Enter a whole number for the order.'), 0)
        except UserError as exc:
            self._refuse('sequence', str(exc))
        active = raw.get('active', item['active'] if bound else True)
        if type(active) is not bool or (not bound and not active):
            self._refuse('active', _('Check the order and use of “%s”.', shown))
        if item:
            own = ident in options['orderable']
            if not bound and item['active'] and not own:
                # A matching cost added by hand already has an order.
                order = item['sequence']
            if options['shared'] and (rename or (item['active'] and not active)
                    or (order != item['sequence'] and not (active and (own or not item['active'])))):
                self._refuse('name', options['shared_note'])
        return dict(id=ident, name=name, sequence=order, active=active, rename=rename)

    def clean(self, payload):
        clean = super().clean(payload)
        if not any(row['active'] for row in clean['rows']):
            ids = [row['id'] for row in clean['rows']]
            if not self.service(self.env.company).sudo().search_count([('id', 'not in', ids)], limit=1):
                raise _row_error(len(ids) - 1, 'active', _('Keep at least one trip cost switched on.'))
        return clean

    def compare(self, company, payload):
        result = super().compare(company, payload)
        if self._ready() and not self.service(company).search_count([], limit=1):
            # The last active cost must stay on, even if it was just created.
            result['undo_available'] = False
        return result

    def _used_elsewhere(self, company, now):
        # Check submitted answers only. A pending edit never replaces the
        # confirmed revision until the client submits it.
        self.env['pb.cs.answer'].sudo().flush_model([
            'plan_id', 'question_id', 'active', 'state', 'value', 'revision', 'sheet_revision'])
        self.env['pb.cs.line'].sudo().flush_model(['accepted_id', 'accepted_revision'])
        self.env['pb.cs.plan'].sudo().flush_model(['company_id'])
        self.env['pb.cs.requirement'].sudo().flush_model(['answer_id', 'revision', 'decision', 'records'])
        by_id = json.dumps({'rows': [{'id': now['id']}]})
        by_name = json.dumps({'rows': [{'name': now['name']}]})
        self.env.cr.execute("""
            SELECT EXISTS (
                SELECT 1 FROM pb_cs_answer a
                JOIN pb_cs_plan p ON p.id = a.plan_id
                LEFT JOIN pb_cs_requirement r ON r.answer_id = a.id AND r.revision = a.revision
                WHERE a.active AND a.state = 'answered' AND r.decision IS DISTINCT FROM 'rejected'
                  AND a.question_id = %s AND p.company_id <> %s
                  AND (r.decision IN ('accepted', 'updated') OR (
                       a.sheet_revision IS DISTINCT FROM a.revision
                       AND NOT EXISTS (SELECT 1 FROM pb_cs_line l WHERE l.accepted_id = a.id
                                       AND l.accepted_revision = a.revision)))
                  AND (a.value @> %s::jsonb OR a.value @> %s::jsonb
                       OR (r.decision = 'updated' AND r.records @> %s::jsonb))
            )
        """, (self.question.id, company.id, by_id, by_name, json.dumps([now['id']])))
        return self.env.cr.fetchone()[0]

    def undo_issue(self, company, snapshot):
        if not snapshot.get('saved_hidden') or not self._ready():
            return False
        service = self.service(company)
        pairs = list(zip(snapshot['hidden'], snapshot['saved_hidden']))
        shared = service._setup_shared()
        options = self._cost_options(company)
        for old, now in pairs:
            switching_off = not old['active'] and now['active']
            if switching_off and shared and self._used_elsewhere(company, now):
                return _('Other companies also use this list. Ask your Payobook team.')
            if switching_off or old['name'] != now['name']:
                name = self._cost_name(now, options)
                issue = service._setup_change_issue(now['id'], name, switching_off=switching_off)
                if issue:
                    return issue
            if shared and old['id'] and old != now and not self._own_order(company, old, now) and (
                    old['active'] or old['name'] != now['name']):
                return _('All companies share this list. Add a new cost or enter a switched-off cost’s name to use it again.')
        if (not any(old['active'] for old, now in pairs)
                and not service.search_count([('id', 'not in', [now['id'] for old, now in pairs])], limit=1)):
            return _('Keep at least one trip cost switched on.')
        return False

    def _visible(self, row, state):
        if not state['id']:
            return dict(row, active=False, missing=True)
        return dict(row, name=state['name'], active=state['active'], sequence=state['sequence'])

    def save_access(self, company, payload, undo=False):
        reason = super().save_access(company, payload, undo)
        if reason or undo:
            return reason
        service = self.service(company)
        previous = self.hidden(company, payload)
        options = self._cost_options(company)
        for row, old in zip(payload['rows'], previous):
            switching_off = old['active'] and not row['active']
            if old['id'] and (switching_off or old['name'] != row['name']):
                name = self._cost_name(old, options)
                issue = service._setup_change_issue(old['id'], name, switching_off=switching_off)
                if issue:
                    return issue
        return False

    def client_match(self, company, decision):
        current, same = super().client_match(company, decision)
        snapshot = decision.before or {}
        if same and snapshot.get('saved_hidden') and not self.matches_saved_hidden(company, decision.reviewed, snapshot):
            return current, False
        return current, same

    def lines(self, payload, company):
        options = self._cost_options(company)
        return [(self._cost_name(row, options), _('Not set yet') if row.get('missing') else
                 _('Order %(number)s · %(status)s', number=row['sequence'],
                   status=_('In use') if row['active'] else _('Switched off'))) for row in payload['rows']]

    def _usage_ticks(self, company, pairs):
        if not self._ready():
            return []
        service = self.service(company)
        ticks = []
        if service._setup_shared():
            ticks.append(dict(code='shared', message=_('Every company here uses this list.')))
        options = self._cost_options(company)
        for old, new in pairs:
            name = self._cost_name(old, options)
            if old['id'] and not old['active'] and new['active']:
                ticks.append(dict(code='restore-%s' % old['id'], message=_('Switch “%s” back on.', name)))
            if not old['id'] or (old['name'] == new['name'] and not (old['active'] and not new['active'])):
                continue
            count, _drafts, issue = service._setup_usage(old['id'])
            if issue:
                raise UserError(issue)
            if count:
                message = (_('1 trip already uses “%s”.', name) if count == 1 else
                           _('%(count)s trips already use “%(name)s”.', name=name, count=count))
                ticks.append(dict(code='trips-%s-%s' % (old['id'], count), message=message))
        return ticks

    def confirmation(self, payload, company):
        return self._usage_ticks(company, zip(self.hidden(company, payload), payload['rows']))

    def undo_confirmation(self, snapshot, company):
        return self._usage_ticks(company, zip(snapshot['saved_hidden'], snapshot['hidden']))

    def restore_snapshot(self, company, saved, records, snapshot):
        self._require_service(company)
        self.service(company)._setup_lock()
        issue = self.undo_issue(company, snapshot)
        if issue:
            raise UserError(issue)
        super().restore_snapshot(company, saved, records, snapshot)
        return [now['id'] for old, now in zip(snapshot['hidden'], snapshot['saved_hidden'])
                if not old['active'] and now['active']]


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
        # Keep the wording of an earlier answer when a kind has since changed.
        if not self.env.lang or self.env.lang == 'en_US' or not self._ready():
            return {}
        service = self.service(company).sudo()
        records = service._setup_kinds()
        sources = {item.id: item.name for item in records.with_context(lang='en_US')}
        unchanged = {row['kind'] for row in payload['rows'] if row['name'] == sources.get(row['kind'])}
        return {item.id: item.name for item in records if item.id in unchanged}

    def _money(self, amount, currency):
        return '%s %s' % (currency, format_decimal(amount, locale=self.env.lang or 'en_US', decimal_quantization=False))

    def _zero_note(self, company):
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
        if not name or raw.get('name', name) not in (name, options['kinds'][kind]):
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
