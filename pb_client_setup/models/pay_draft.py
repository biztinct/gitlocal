"""Build a private draft using the company's confirmed, matched pay rows.

account is keyed by build-local column IDs. Each entry holds its heading,
month -> source column, code, letter, order, input/formula/constant type,
formula, shared parameters, brackets, state, role, mixed typed rows
and optional suggestion with evidence. It never contains person amounts.
The source revision list and fingerprint must still agree before any edit.
"""
import ast
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
import hashlib
import json
import logging
import re
from time import monotonic

from babel.numbers import format_decimal

from odoo import Command, fields, models
from odoo.exceptions import UserError
from odoo.addons.pb_hr_payroll_formula.models.component_code import build_component_code
from odoo.addons.pb_hr_payroll_formula.formula_engine.converter import FormulaConverter
from odoo.addons.pb_hr_payroll_formula.formula_engine.validator import FormulaValidator

from . import pay_scheme as scheme
from . import pay_fit
from .pay_read import _people
from .start_pack import _when

_ROLES = ('earning', 'deduction', 'employer_cost', 'net', 'info')
_STATES = ('converted', 'waiting', 'accepted', 'needs', 'detail', 'left')


# The engine logs formula literals at debug level. Suppress those messages
# only inside the temporary conversion below. Do not
# change the log level or suppress messages in other requests.
_private_conversion = ContextVar('private_pay_conversion', default=False)
_errors = ContextVar('private_pay_errors', default=None)
BUILD_SECONDS = 60


def _private_log(record):
    if not _private_conversion.get():
        return True
    if _errors.get() is not None and record.levelno >= logging.WARNING:
        _errors.get().append(True)
    return False


for _module in ('models.formula_rule', 'models.formula_simulation', 'formula_engine.evaluator',
                'formula_engine.converter', 'formula_engine.validator'):
    logging.getLogger('odoo.addons.pb_hr_payroll_formula.' + _module).addFilter(_private_log)


class PayTimeout(UserError):
    """Stop building a draft or a temporary scheme before any rows start."""


def _budget(env, deadline):
    if deadline is not None and monotonic() >= deadline:
        raise PayTimeout(env._('This is taking too long. Try fewer files. We did not save a partial draft.'))


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def _checked(rule, formula, mapping):
    """Validate every reference, then parse (never run) the converted rule."""
    try:
        expanded = rule.env['hr.formula.rate.table'].expand_brackets(formula, rule.config_id)
        if not re.fullmatch(r'[A-Z0-9+\-*/^(),.%<>=\s]+', expanded):
            return False
        if not FormulaValidator().validate_formula(expanded, mapping, translate=rule.env._)[0]:
            return False
        # The importer takes numbered cells. Use its local converter without
        # the optional library path that prints its input. Refuse lost keys.
        refs = set(re.findall(r'\b([A-Z]+)\b(?!\s*\()', expanded))
        if not refs.issubset(mapping):
            return False
        numbered = re.sub(r'\b([A-Z]+)\b(?!\s*\()', r'\g<1>1', expanded[1:])
        imported = FormulaConverter(mapping)._convert_with_regex(numbered, mapping)
        converted = rule._convert_excel_to_python(formula, mapping)
        if not converted or not imported or '#REF!' in converted:
            return False
        ast.parse(converted, mode='eval')
        return all(repr(mapping[k]) in imported and repr(mapping[k]) in converted for k in refs)
    except (ArithmeticError, ValueError, SyntaxError, KeyError, TypeError, RecursionError, IndexError):
        return False


class PayDraft(models.Model):
    _name = 'pb.cs.pay.draft'
    _description = 'Draft from your pay files'
    _rec_name = 'plan_id'

    plan_id = fields.Many2one('pb.cs.plan', required=True, index=True, ondelete='cascade')
    account = fields.Json()
    sources = fields.Json()
    fingerprint = fields.Char()
    reviewed = fields.Boolean()
    built_by = fields.Many2one('res.users', ondelete='restrict')
    built_at = fields.Datetime()
    revision = fields.Integer(default=0)

    def _lock_pay(self):
        self.ensure_one()
        self.env.cr.execute('UPDATE pb_cs_pay_draft SET id=id WHERE id=%s', [self.id])

    def _replay_key(self):
        return _digest(['person-month-v4', self.id, self.revision, self.fingerprint, self.sources])

    def _changed(self):
        return bool(self and self.fingerprint != _digest(self.account))

    def _unsupported(self):
        country = self.plan_id.company_id.country_id
        configs = self.env['hr.formula.config']
        if country.code not in dict(configs._fields['country_code'].selection):
            return self.env._('Payobook cannot check pay formulas for %s yet. You can still check what we read.',
                              country.name or self.env._('this country'))
        return ''

    @contextmanager
    def _engine_scheme(self, account=None, deadline=None):
        """Convert on this cursor only. Never return records from the block.

        The default savepoint flushes pending work before entry and rolls
        back on exceptions. Explicitly roll back on success too. Invalidate
        all environments on this cursor after the savepoint closes.
        """
        token = _private_conversion.set(True)
        try:
            with self.env.cr.savepoint() as point:
                config = self._make_scheme(account, deadline)
                yield config
                point.rollback()
        finally:
            _private_conversion.reset(token)
            self.env.invalidate_all(flush=False)

    def _make_scheme(self, account, deadline, name=None):
        # Only _sign_pay keeps the result. No validation or activation here.
        self.ensure_one()
        company = self.plan_id.company_id
        if company != self.env.company:
            raise UserError(self.env._('Choose a draft for this company.'))
        items = self.account if account is None else account
        prepared = sorted((i for i in items.values() if 'letter' in i), key=lambda i: i['position'])
        configs = self.env['hr.formula.config'].with_context(
            {}, allowed_company_ids=[company.id], lang=self.env.lang, tracking_disable=True,
            mail_create_nosubscribe=True, mail_create_nolog=True, mail_notrack=True,
            mail_auto_subscribe_no_notify=True, mail_notify_force_send=False, skip_formula_version=True)
        country = company.country_id.code
        if self._unsupported():
            raise UserError(self._unsupported())
        _budget(self.env, deadline)
        config = configs.create(dict(company_id=company.id, country_code=country,
            cycle_type='regular', name=name or self.env._('Draft from your pay files'), state='draft'))
        mapping = {i['letter']: i['code'] for i in prepared}
        rules = config.env['hr.formula.rule'].create([
            dict(config_id=config.id, sequence=(i['position']+2)*10,
                 forced_column_letter=i['letter'], code=i['code'], name=i['label'],
                 column_type='constant' if i['column_type'] == 'constant' else 'input',
                 number_format='number' if scheme.value_kind(i) == 'hours' else scheme.value_kind(i),
                 constant_value=round(i.get('value') or 0.0, 6), net_role=i['role'],
                 net_role_source='user' if i.get('manual_role') else 'auto',
                 net_role_detail=i['detail'], net_role_confidence='certain' if i.get('manual_role')
                 else 'review' if i.get('review_role') else 'likely')
            for i in prepared])
        for item, rule in zip(prepared, rules):
            _budget(self.env, deadline)
            if item.get('bands'):
                config.env['hr.formula.rate.table'].create(dict(
                    config_id=config.id, name=rule.name, code='BAND' + item['key'],
                    line_ids=[Command.create(dict(lower=lower, rate=rate))
                              for lower, rate in item['bands']]))
            if item['column_type'] == 'formula':
                if _checked(rule, item['formula'], mapping):
                    rule.write(dict(column_type='formula', excel_formula=item['formula']))
                elif account is None or name:
                    raise UserError(self.env._('This rule cannot be used. Check which columns it uses.'))
        if name:
            # Totals use net_role and net_role_detail. Use the same roles
            # for report groups without reclassifying a reviewer's choices.
            config._classify_report_groups()
        _budget(self.env, deadline)
        return config

    def _build(self, sources, versions, deadline):
        self.ensure_one()
        items, rows = scheme.prepare(sources, 0, build_component_code, self.env._('Fixed amount'),
                                     check_time=lambda: _budget(self.env, deadline))
        for position, item in enumerate(items.values()):
            item['position'] = position
            if 'letter' in item:
                item['column_type'] = ('formula' if 'formula' in item else
                                       'constant' if 'value' in item else 'input')
        prepared = [i for i in items.values() if 'letter' in i]
        if not prepared:
            raise UserError(self.env._('Check the pay columns before building the draft.'))
        _budget(self.env, deadline)
        if not self._unsupported() and any('formula' in i for i in prepared):
            with self._engine_scheme(items, deadline) as config:
                converted = {r.code for r in config.rule_ids if r.column_type == 'formula'}
            for item in prepared:
                if 'formula' in item and item['code'] not in converted:
                    item.pop('formula')
                    item.pop('variants', None)
                    item.pop('evidence', None)
                    item.pop('bands', None)
                    item.update(column_type='input', state='needs', reason='function', deps=[])
        used = scheme.dependencies(prepared)
        items = {k:i for k,i in items.items() if i['kind'] != 'fixed' or i['letter'] in used}
        scheme.arithmetic_roles(items)
        for item in prepared:
            item['review_role'] = item['role'] == 'info' and item['kind'] != 'fixed' and not item.get('is_sum')
        _budget(self.env, deadline)
        scheme.suggest(items, rows, pay_fit, deadline)
        _budget(self.env, deadline)
        self.write(dict(sources=versions, account=items, fingerprint=_digest(items), reviewed=False,
                        built_by=self.env.uid, built_at=fields.Datetime.now(), revision=self.revision + 1))

    def _change(self, key, action, role):
        data = deepcopy(self.account)
        item = data.get(key) if isinstance(key, str) else None
        if not item or 'letter' not in item or item['kind'] == 'fixed':
            raise UserError(self.env._('Choose a pay column.'))
        if self._changed():
            raise UserError(self.env._('The draft changed. Check it again.'))
        if action == 'role' and role in _ROLES:
            if role == 'net' and any(i != item and i.get('role') == 'net' and 'letter' in i for i in data.values()):
                raise UserError(self.env._('Choose just one net pay column.'))
            item.update(role=role, review_role=False, detail=False, manual_role=True)
            item['number_format'] = scheme.value_kind(item)
        elif action == 'reject' and item['state'] == 'waiting':
            item.pop('suggestion')
            item.update(state='needs' if item.get('reason') or item.get('total') else 'converted')
        elif action == 'input' and not item.get('total'):
            item.update(state='converted', column_type='input', deps=[], kind='typed', changed=[])
            for field in ('suggestion','reason','formula','value','evidence','bands','variants','unavailable','typed_months'):
                item.pop(field, None)
        elif action == 'accept' and item['state'] == 'waiting':
            letters = {k: i['letter'] for k, i in data.items() if 'letter' in i}
            graph = {i['letter']: i['deps'] for i in data.values() if 'letter' in i}
            suggestion = item['suggestion']
            graph[item['letter']] = [letters[k] for k in suggestion['columns']]
            if item['letter'] in scheme.ancestors(item['letter'], graph):
                raise UserError(self.env._('This rule cannot be used. Check which columns it uses.'))
            item.update(state='accepted', deps=graph[item['letter']], changed=[])
            for field in ('unavailable', 'variants', 'bands', 'reason'):
                item.pop(field, None)
            if suggestion['kind'] == 'constant':
                item.update(column_type='constant', value=suggestion['value'])
            else:
                item.update(column_type='formula', formula=scheme.suggestion_formula(suggestion, letters))
                with self._engine_scheme(data) as config:
                    if not any(r.code == item['code'] and r.column_type == 'formula' for r in config.rule_ids):
                        raise UserError(self.env._('This rule cannot be used. Check which columns it uses.'))
            if item.get('total') or suggestion['kind'] == 'sum':
                scheme.arithmetic_roles(data)
                for child in data.values():
                    if 'letter' in child and (child['role'] != 'info' or child.get('is_sum')):
                        child['review_role'] = False
        else:
            raise UserError(self.env._('Check your choices and try again.'))
        self.write(dict(account=data, fingerprint=_digest(data), reviewed=True, revision=self.revision + 1))

    def _words(self, item, account):
        return scheme.rule_words(item, account, self.env._, lambda value:
            format_decimal(value, locale=self.env.lang or 'en_US', decimal_quantization=False))

    def _choice(self, item, action):
        if action == 'role':
            return dict(earning=self.env._('Adds to pay'), deduction=self.env._('Taken from pay'),
                        employer_cost=self.env._('Paid by the employer'), net=self.env._('Net pay'),
                        info=self.env._('Information only'))[item['role']]
        if item['state'] == 'waiting':
            return self.env._('We found a possible rule')
        if item['state'] == 'needs':
            return self.env._('We could not work out the rule')
        return self._words(item, self.account) or self.env._('Typed each month')

    def _summary(self):
        reasons = dict(minority=self.env._('We need the same formula for more than half the people and at least 10 matches.'),
                       reference=self.env._('A cell the formula needs is missing or belongs to another row.'),
                       text=self.env._('This formula uses text.'),
                       lookup=self.env._('This lookup cannot be used without changing how the amount is worked out.'),
                       function=self.env._('We cannot use this formula safely.'),
                       cycle=self.env._('The formula depends on its own result.'))
        out = []
        for item in sorted(self.account.values(), key=lambda i: i['position']):
            row = {k:item[k] for k in ('key', 'label', 'state', 'kind', 'month', 'changed', 'role',
                                       'review_role', 'ambiguous', 'timeout', 'detail') if k in item}
            row['pay'] = 'letter' in item
            if item.get('external'):
                row['label'] = self.env._('Fixed amount')
            row.update(words=self._words(item, self.account), formula=item.get('formula'),
                       code=item.get('code'), address=item.get('address'), bands=item.get('bands') or [],
                       evidence=item.get('evidence'), different=sum(map(len, item.get('different_rows', {}).values())),
                       isSum=item.get('is_sum'), countedIn=item.get('counted_in'))
            if 'too_few' in item:
                row['note'] = self.env._('Only one person has an amount. We need at least 10 people in one month to suggest a rule.') if item['too_few'] == 1 else self.env._(
                    'At most %(count)s people have amounts in one month. We need at least 10 to suggest a rule.',
                    count=item['too_few'])
            row['reason'] = reasons.get(item.get('reason'), '')
            row['typedRows'] = item['typed_rows']
            row['input'] = item.get('column_type') == 'input'
            row['sources'] = item['sources'] if row['pay'] and item['kind'] != 'fixed' else {}
            row['total'] = item.get('total')
            row['constant'] = item.get('value') if item['kind'] != 'fixed' else None
            row['periods'] = []
            if item.get('variants') or any(i.get('changed') and i.get('letter') in item.get('deps', [])
                                           for i in self.account.values()):
                for month in sorted(item['sources']):
                    local = scheme.for_month(self.account, month)
                    current = local[item['key']]
                    words = self._words(current, local)
                    if current.get('bands'):
                        words += ' · ' + ', '.join(self.env._('From %(start)s · %(rate)s%%',
                            start=scheme.number(a), rate=scheme.number(b*100)) for a,b in current['bands'])
                    if not row['periods'] or words != row['periods'][-1]['words']:
                        row['periods'].append(dict(month=month, words=words))
            if item.get('unavailable'):
                row['reason'] = self.env._('Your file used a different rule that month.')
            row['typed'] = sum(map(len, item['typed_rows'].values()))
            if 'suggestion' in item:
                s = item['suggestion']
                # Do not pass fitter diagnostics or examples to the page.
                display = {k: s[k] for k in ('kind', 'matched_people', 'people', 'months', 'unmatched',
                                             'total', 'matched', 'rounding', 'rate', 'signs', 'cap', 'floor') if k in s}
                if s['kind'] == 'constant' and s['matched_people'] >= scheme.MIN_PEOPLE:
                    display['value'] = s['value']
                display['columns'] = [self.account[k]['label'] for k in s['columns']]
                row['suggestion'] = display
            out.append(row)
        counts = {state: sum(i['state'] == state for i in out) for state in _STATES}
        counts['converted'] = sum(i['state'] == 'converted' and bool(i['words']) for i in out)
        answers = self.env['pb.cs.pay.ask'].search([('draft_id', '=', self.id), ('answer', '!=', False)])
        return dict(items=out, counts=counts, answers=[dict(question=a.text, answer=a.answer,
            who=a.answered_by.name, when=_when(self.env, a.answered_at), change=a.change or None)
            for a in answers])


class DraftPlan(models.Model):
    _inherit = 'pb.cs.plan'

    pay_draft_id = fields.Many2one('pb.cs.pay.draft', ondelete='set null', copy=False,
                                    groups='base.group_system,pb_hr_payroll_base.group_payroll_base_manager')

    def _pay_sources(self):
        self.ensure_one()
        return self.env['pb.cs.pay.read'].search([
            ('upload_id.plan_id', '=', self.id), ('upload_id.kind', '=', 'pay'),
            ('upload_id.current', '=', True), ('upload_id.state', '=', 'kept'),
            ('upload_id.pay_month', '!=', False), ('state', '=', 'read'),
            ('confirmed_by', '!=', False)
        ]).sorted(lambda r: r.upload_id.pay_month, reverse=True)

    def _verified_rows(self, reading):
        all_rows = reading._rows()
        choices, matches, _, conflicts, _ = reading._preview(_people(all_rows), reading._employees())
        if conflicts or matches != (reading.matches or {}) or choices != (reading.decisions or {}):
            raise UserError(self.env._('The staff list changed. Check matches again.'))
        return all_rows, matches

    def _source_data(self, readings, deadline=None):
        for reading in readings:
            _budget(self.env, deadline)
            all_rows, matches = self._verified_rows(reading)
            if not matches:
                continue
            rows = [p for p in all_rows if str(p['row']) in matches]
            columns = deepcopy(reading.columns)
            for c in columns:
                choice = (reading.corrections or {}).get('columns', {}).get(c['column'], {}).get('number_format')
                if choice in ('hours', 'percentage'):
                    c['manual_format'] = choice
            totals = reading.totals or {}
            upload = reading.upload_id
            # Only matched rows supply inputs. Keep the full confirmed shape
            # and denominator. Old readings without row evidence fail closed.
            yield dict(month=upload.pay_month.isoformat()[:7], columns=columns, rows=rows, matches=matches,
                       person_rows=[p['row'] for p in all_rows], review=reading.review['columns'], totals=totals,
                       raw=lambda u=upload: u._attachment().raw)

    def _draft_page(self, action='open', token=None, key=None, role=None, deadline=None):
        """Use only on a scoped plan. Clients supply choices from a saved question."""
        readings = self._pay_sources()
        versions = [[r.upload_id.id, r.upload_id.revision, r.matched_count] for r in readings]
        draft = self.pay_draft_id
        if draft and draft.plan_id != self:
            raise UserError(self.env._('Choose a draft for this company.'))
        current = _digest([versions, draft.id, draft.revision])
        changed = draft._changed()
        # Earlier drafts stored only the newest formula. Ask for a rebuild
        # when a changed month has neither its own rule nor a recorded gap.
        stale = bool(draft and (versions != draft.sources or any(
            (i.get('state') == 'converted' and i.get('formula') and not i.get('evidence'))
            or (i.get('kind') == 'fixed' and i.get('changed') and not i.get('monthly'))
            or (i.get('unavailable') and 'typed_months' not in i)
            or (i.get('kind') in ('formula', 'mixed') and i.get('formula') and
                set(i['changed']) - set(i.get('variants', {})) - set(i.get('unavailable', ())))
            for i in (draft.account or {}).values())))
        if action == 'open':
            drafts = self.env['pb.cs.pay.draft'].search([('plan_id', '=', self.id)], order='id')
            return dict(signed=self._pay_signed(), token=current, ready=any(v[2] for v in versions), exists=bool(draft),
                        active=draft.id, unsupported=draft._unsupported() if draft else '',
                        drafts=[dict(id=d.id, edited=d.reviewed, date=_when(self.env, d.write_date)) for d in drafts],
                        months=len(versions), people=sum(v[2] for v in versions),
                        stale=stale, changed=changed, reviewed=bool(draft.reviewed),
                        **(draft._summary() if draft and not stale and not changed else {}))
        if token != current or (action != 'switch' and not any(v[2] for v in versions)):
            raise UserError(self.env._('Check and confirm the reading first.'))
        if action == 'switch':
            selected = self.env['pb.cs.pay.draft'].search([('plan_id', '=', self.id),
                ('id', '=', key if type(key) is int else 0)])
            if not selected:
                raise UserError(self.env._('Choose a draft for this company.'))
            self.pay_draft_id = selected
        elif action in ('build', 'copy'):
            if draft and (changed or draft.reviewed) and action != 'copy':
                return dict(self._draft_page(), ask=True)
            if action == 'copy' and not (changed or draft.reviewed):
                raise UserError(self.env._('The draft changed. Check it again.'))
            with self.env.cr.savepoint():
                _budget(self.env, deadline)
                if not draft or action == 'copy':
                    draft = self.env['pb.cs.pay.draft'].create(dict(plan_id=self.id))
                    self.pay_draft_id = draft
                draft._build(list(self._source_data(readings, deadline)), versions, deadline)
                _budget(self.env, deadline)
        elif action in ('accept', 'role', 'reject', 'input') and draft and not stale and not changed:
            for reading in readings:
                self._verified_rows(reading)
            draft._change(key, action, role)
        else:
            raise UserError(self.env._('The draft changed. Check it again.'))
        return self._draft_page()
