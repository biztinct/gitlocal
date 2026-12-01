"""Read and edit country policies through the guided set-up screen."""
import calendar
import math
from collections import defaultdict
from datetime import date, timedelta
from uuid import uuid4

from psycopg2 import IntegrityError

from odoo import Command, _, api, fields, models
from odoo.exceptions import AccessError, MissingError, UserError
from odoo.addons.pb_timeoff.models.rize_policy import CATEGORIES


POLICY_FIELDS = (
    'name', 'company_id', 'country_id', 'effective_from', 'effective_to',
    'source_reference', 'source_effective_date', 'full_time_only', 'annual_days',
    'joiner_proration', 'month_cutoff', 'carry_basis', 'carry_cap', 'opening_cap',
    'exit_proration', 'exit_divisor', 'exit_cashout_cap', 'overtime_policy_enabled',
    'overtime_monthly_limit', 'overtime_annual_limit', 'overtime_extended_limit_authority',
    'workflow_mode', 'workflow_authority_ref', 'interpretation_notes',
)
KIND_FIELDS = (
    'category', 'quantity', 'counting', 'limit_period', 'max_request_days',
    'medical_after_days', 'event_evidence_required', 'review_reason', 'source_pages',
    'pay_treatment', 'pay_funding', 'paid_fraction', 'employer_paid_fraction',
)


class LeavePolicyStudio(models.AbstractModel):
    _name = 'pb.leave.policy.studio'
    _description = 'Leave policy set-up'

    @api.model
    def _can_manage(self):
        return self.env.su or self.env.user.has_group('hr_holidays.group_hr_holidays_manager')

    def _policy(self, policy_id):
        policy = self.env['pb.leave.policy.edition'].browse(int(policy_id)).exists()
        if not policy:
            raise MissingError(_('This policy is no longer available.'))
        policy.check_access('read')
        return policy

    def _family(self, policy):
        return self.env['pb.leave.policy.edition'].search([
            ('code', '=', policy.code), ('company_id', '=', policy.company_id.id),
            ('country_id', '=', policy.country_id.id),
        ], order='effective_from desc, id desc')

    def _family_people(self, policy):
        # The caller has already read this family under its normal company rules.
        return self.env['hr.employee'].sudo().search_count([
            ('pb_leave_policy_id.code', '=', policy.code),
            ('pb_leave_policy_id.country_id', '=', policy.country_id.id),
            ('company_id', '=', policy.company_id.id),
        ])

    @staticmethod
    def _status(policy, today):
        if policy.state == 'draft':
            return 'draft'
        if policy.effective_to and policy.effective_to < today:
            return 'ended'
        return 'starts' if policy.effective_from > today else 'live'

    @api.model
    def home(self):
        today = fields.Date.context_today(self)
        families = defaultdict(list)
        for policy in self.env['pb.leave.policy.edition'].search([], order='effective_from desc, id desc'):
            families[(policy.company_id.id, policy.country_id.id, policy.code)].append(policy)
        rows = []
        ended_rows = []
        for members in families.values():
            by_status = defaultdict(list)
            for policy in members:
                by_status[self._status(policy, today)].append(policy)
            live = next(iter(by_status['live']), False)
            future = next(iter(reversed(by_status['starts'])), False)
            draft = next(iter(by_status['draft']), False)
            visible = live or future or draft
            people = self._family_people(members[0])

            def row(record, preferred=False):
                return {
                    'id': (draft or record).id if preferred else record.id,
                    'live_id': live.id if live and preferred else False,
                    'draft_id': draft.id if draft and preferred else False,
                    'draft_from': draft.effective_from if draft and preferred else False,
                    'name': record.name, 'country': record.country_id.name,
                    'country_code': record.country_id.code, 'company': record.company_id.name,
                    'people': people, 'annual_days': record.annual_days,
                    'live_since': live.effective_from if live and preferred else False,
                    'starts': future.effective_from if future and preferred else False,
                    'ended': record.effective_to if self._status(record, today) == 'ended' else False,
                    'status': self._status(record, today),
                    'undecided': len(record.rule_ids.filtered(lambda k: 'unconfigured' in (
                        k.pay_treatment, k.pay_funding))),
                }

            if visible:
                rows.append(row(visible, True))
            ended_rows.extend(row(p) for p in by_status['ended'])
        return {'can_manage': self._can_manage(),
                'policies': sorted(rows, key=lambda r: (r['country'], r['name'])),
                'ended': len(ended_rows), 'ended_policies': ended_rows}

    def _kinds_using(self, policy):
        domain = [('pb_policy_category', 'in', policy.rule_ids.mapped('category')),
                  '|', ('pb_policy_country_id', '=', policy.country_id.id), ('pb_policy_country_id', '=', False),
                  '|', ('company_id', '=', policy.company_id.id), ('company_id', '=', False)]
        names = defaultdict(list)
        for kind in self.env['hr.leave.type'].with_context(active_test=False).search(domain):
            names[kind.pb_policy_category].append(kind.name)
        return names

    def _values(self, policy):
        values = policy.read(list(POLICY_FIELDS) + ['state'], load=None)[0]
        values.update(country=policy.country_id.name, country_code=policy.country_id.code,
                      company=policy.company_id.name)
        return values

    def _kinds(self, policy):
        links = self._kinds_using(policy)
        return [dict(row, used_by=links[row['category']])
                for row in policy.rule_ids.read(list(KIND_FIELDS), load=None)]

    @api.model
    def load(self, edition_id):
        policy = self._policy(edition_id)
        today = fields.Date.context_today(self)
        family = self._family(policy)
        live = family.filtered(lambda p: self._status(p, today) == 'live')[:1]
        draft = family.filtered(lambda p: p.state == 'draft')[:1]
        base = live if policy.state == 'draft' else False
        currency = policy.company_id.currency_id
        return {
            'can_manage': self._can_manage(), 'readonly': policy.state != 'draft' or not self._can_manage(),
            'edition': self._values(policy), 'status': self._status(policy, today), 'kinds': self._kinds(policy),
            'base': dict(self._values(base), kinds=self._kinds(base)) if base else False,
            'limits_by_year': [policy._carry_limit(y) for y in range(1, 5)],
            'draft_id': draft.id, 'people': self._family_people(policy), 'year': policy.effective_from.year,
            'user_id': self.env.uid, 'context_company_id': self.env.company.id, 'stamp': str(policy.write_date),
            'today': today, 'prev_end': policy.effective_from - timedelta(days=1) if base else False,
            'currency': {'symbol': currency.symbol, 'position': currency.position, 'digits': currency.decimal_places},
            'countries': self.env['res.country'].search_read([], ['name', 'code'], order='name'),
            'companies': self.env.companies.read(['name']),
        }

    def _gate(self):
        if not self._can_manage():
            raise AccessError(_('You need the leave administrator role to change leave policies.'))

    def _refusal(self, step, field, message):
        return {'ok': False, 'step': step, 'field': field, 'message': message}

    def _locked(self):
        return dict(self._refusal(1, 'state', _('This policy is live and locked. Start a new version to change it.')), locked=True)

    def _error(self, error, values=None):
        # Model writes run in English so the existing model messages can be
        # identified consistently. The studio answers in the reader's language.
        message = str(error)
        constraint = getattr(getattr(error, 'diag', None), 'constraint_name', '') or ''
        if 'version_unique' in constraint or 'already starts on this date' in message:
            return self._refusal(1, 'effective_from', _('Another version of this policy already starts on that date.'))
        if 'one_category' in constraint or 'one rule per category' in message:
            return self._refusal(5, 'category', _('That kind of leave is already on this policy.'))
        if 'frozen' in message or 'published policy editions cannot be deleted' in message.lower():
            return self._locked()
        if 'Entitlements and caps' in message:
            vals = values or {}
            step, field = 2, 'annual_days'
            vals = {k: float(v or 0) for k, v in vals.items() if k in ('carry_cap', 'exit_divisor', 'exit_cashout_cap')}
            if vals.get('carry_cap', 0) < 0:
                step, field = 3, 'carry_cap'
            if vals.get('exit_divisor', 30) <= 0 or vals.get('exit_cashout_cap', 0) < 0:
                step, field = 4, 'exit_divisor' if vals.get('exit_divisor', 30) <= 0 else 'exit_cashout_cap'
            return self._refusal(step, field, _('Days cannot be below zero, and a day of pay needs a number above zero.'))
        messages = (
            ('end must not precede', 1, 'effective_to', _('The end date must be after the start date.')),
            ('opening balance limit', 3, 'opening_cap', _('The start-of-year limit must be at least the yearly days. Use 0 for no limit.')),
            ('cutoff from 1 to 27', 2, 'month_cutoff', _('Pick a cutoff day from 1 to 27.')),
            ('must not overlap', 8, 'effective_from', _('Another live version covers those dates.')),
            ('Add policy rules', 5, 'category', _('Add at least one kind of leave.')),
            ('policy owner approval', 7, 'workflow_authority_ref', _('Say who agreed to drop the email and form.')),
            ('Policy overtime requires', 6, 'overtime_monthly_limit', _('Overtime: up to 40 hours a month, and 200 or 300 a year.')),
            ('verified industry authority', 6, 'overtime_extended_limit_authority', _('Say who allowed 300 overtime hours.')),
            ('Rule quantities', 5, 'quantity', _('Days cannot be below zero and a share is between 0 and 100%.')),
            ('cannot exceed the leave paid fraction', 5, 'employer_paid_fraction', _("The company's share cannot exceed the share of pay kept.")),
            ('needs a funding source', 5, 'pay_funding', _('Unpaid leave has nobody paying; paid leave needs someone who pays.')),
            ('cannot be closed retrospectively', 1, 'effective_to', _('The end date must be today or later.')),
        )
        for match, step, field, plain in messages:
            if match in message:
                return self._refusal(step, field, plain)
        return self._refusal(1, '', _('That could not be saved. Check your answers and try again.'))

    @api.model
    def blank(self):
        self._gate()
        company = self.env.company
        Model = self.env['pb.leave.policy.edition']
        vals = dict.fromkeys(POLICY_FIELDS, False)
        vals.update(Model.default_get(list(POLICY_FIELDS)))
        vals.update(id=False, name='', company_id=company.id, company=company.name,
                    state='draft', country_id=False, country='', country_code='', effective_from=False)
        kind = dict.fromkeys(KIND_FIELDS, False)
        kind.update(self.env['pb.leave.policy.rule'].default_get(list(KIND_FIELDS)))
        kind.update(category='annual', quantity=vals['annual_days'], counting='working',
                    limit_period='year', pay_treatment='paid', pay_funding='employer', used_by=[])
        currency = company.currency_id
        today = fields.Date.context_today(self)
        policy = Model.new({k: vals[k] for k in POLICY_FIELDS})
        return {'can_manage': True, 'readonly': False, 'status': 'draft', 'edition': vals, 'kinds': [kind],
                'base': False, 'people': 0, 'draft_id': False, 'prev_end': False, 'today': today,
                'year': today.year, 'user_id': self.env.uid, 'context_company_id': company.id,
                'limits_by_year': [policy._carry_limit(n) for n in range(1, 5)],
                'companies': self.env.companies.read(['name']),
                'countries': self.env['res.country'].search_read([], ['name', 'code'], order='name'),
                'currency': {'symbol': currency.symbol, 'position': currency.position, 'digits': currency.decimal_places}}

    def _kind_commands(self, policy, kinds, annual_days):
        current = {k.category: k for k in policy.rule_ids}
        seen = set()
        commands = []
        names = dict(CATEGORIES)
        for kind in kinds:
            category = kind.get('category')
            if not isinstance(category, str) or category not in names:
                return self._refusal(5, 'category', _('Choose a kind of leave.'))
            if category in seen:
                return self._refusal(5, 'category', _('That kind of leave is already on this policy.'))
            seen.add(category)
            values = {k: kind[k] for k in KIND_FIELDS if k in kind}
            if category == 'annual':
                values['quantity'] = annual_days
            if category in current:
                line = current[category]
                changes = {k: v for k, v in values.items() if line[k] != v}
                if changes:
                    commands.append(Command.update(line.id, changes))
            else:
                commands.append(Command.create(dict(values, name=names[category])))
        if 'annual' not in seen and ('annual' in current or not policy):
            return self._refusal(5, 'category', _('Annual leave stays on this policy. Set its days in step 2.'))
        commands.extend(Command.delete(line.id) for key, line in current.items() if key not in seen)
        return commands

    @api.model
    def save(self, edition_id, vals, kinds):
        self._gate()
        Model = self.env['pb.leave.policy.edition']
        policy = self._policy(edition_id) if edition_id else Model
        changed_by = False
        if policy:
            policy.check_access('write')
            policy.lock_for_update()
            if policy.state != 'draft':
                return self._locked()
        if not isinstance(vals, dict) or not isinstance(kinds, list) or not all(isinstance(k, dict) for k in kinds):
            return self._refusal(1, '', _('That could not be saved. Check your answers and try again.'))
        values = {k: vals[k] for k in POLICY_FIELDS if k != 'effective_to' and k in vals}
        for key, step in (('annual_days', 2), ('carry_cap', 3), ('exit_divisor', 4), ('exit_cashout_cap', 4)):
            if key not in values:
                continue
            try:
                number = float(values[key])
                valid = math.isfinite(number) and (number > 0 if key == 'exit_divisor' else number >= 0)
            except (TypeError, ValueError, OverflowError):
                valid = False
            if not valid:
                return self._refusal(step, key, _('Days cannot be below zero, and a day of pay needs a number above zero.'))
        if policy and self._family(policy).filtered(lambda r: r.state == 'published'):
            values.update(country_id=policy.country_id.id, company_id=policy.company_id.id)
            try:
                if fields.Date.to_date(values.get('effective_from', policy.effective_from)) <= fields.Date.today():
                    return self._refusal(1, 'effective_from', _('Choose a start date after today.'))
            except (TypeError, ValueError):
                return self._refusal(1, 'effective_from', _('Choose a start date after today.'))
        if policy and vals.get('_stamp') and vals['_stamp'] != str(policy.write_date) and policy.write_uid != self.env.user:
            changed_by = policy.write_uid.name
        required = {'name': _('Give this policy a name.'), 'country_id': _('Choose a country.'),
                    'effective_from': _('Choose a start date.'), 'source_reference': _('Name the written policy this follows.')}
        for field, message in required.items():
            value = values.get(field, policy[field] if policy else False)
            if not value or isinstance(value, str) and not value.strip():
                return self._refusal(1, field, message)
        if 'company_id' in values and values['company_id'] not in self.env.companies.ids:
            raise AccessError(_('Choose one of your companies.'))
        if not policy:
            values['code'] = 'LEAVE-' + uuid4().hex[:8].upper()
        default_days = policy.annual_days if policy else Model.default_get(['annual_days'])['annual_days']
        commands = self._kind_commands(policy, kinds, values.get('annual_days', default_days))
        if isinstance(commands, dict):
            return commands
        if values.get('workflow_mode', policy.workflow_mode if policy else 'email_form') == 'portal' and not (values.get('workflow_authority_ref', policy.workflow_authority_ref if policy else '') or '').strip():
            return self._refusal(7, 'workflow_authority_ref', _('Say who agreed to drop the email and form.'))
        values['rule_ids'] = commands
        try:
            with self.env.cr.savepoint():
                if policy:
                    policy.with_context(lang='en_US').write(values)
                else:
                    policy = Model.with_context(lang='en_US').create(values)
                result = self.load(policy.id)
                result['changed_by'] = changed_by
                return result
        except AccessError:
            raise
        except (UserError, IntegrityError, ValueError, TypeError) as err:
            return self._error(err, values)

    @api.model
    def carry_limits(self, vals):
        self.env['pb.leave.policy.edition'].check_access('read')
        allowed = ('carry_basis', 'carry_cap', 'annual_days', 'opening_cap')
        policy = self.env['pb.leave.policy.edition'].new({key: vals[key] for key in allowed if key in vals})
        return [policy._carry_limit(n) for n in range(1, 5)]

    @staticmethod
    def _example_number(value):
        number = float(value)
        if not math.isfinite(number) or number < 0:
            raise ValueError
        return number

    @api.model
    def example(self, vals, kinds, kind, inputs):
        """Preview only the supplied policy values. A preview has no employee or balance."""
        Model = self.env['pb.leave.policy.edition']
        Model.check_access('read')
        try:
            if not isinstance(vals, dict) or not isinstance(inputs, dict) or not isinstance(kinds, list):
                raise ValueError
            keys = ('annual_days', 'joiner_proration', 'month_cutoff', 'carry_basis', 'carry_cap',
                    'opening_cap', 'exit_proration', 'exit_divisor', 'exit_cashout_cap',
                    'overtime_policy_enabled', 'overtime_monthly_limit')
            values = {k: vals[k] for k in keys if k in vals}
            for key in ('annual_days', 'carry_cap', 'opening_cap', 'exit_divisor', 'exit_cashout_cap', 'overtime_monthly_limit'):
                if key in values:
                    values[key] = self._example_number(values[key])
            policy = Model.new(values)
            if kind == 'carry':
                years = self._example_number(inputs['years'])
                if years < 1 or not years.is_integer():
                    raise ValueError
                left = self._example_number(inputs['left'])
                limit = policy._carry_limit(years)
                carried = min(limit, left)
                return {'limit': limit, 'carried': carried, 'lost': left - carried,
                        'next_year': policy.annual_days + carried}
            if kind == 'ot':
                hours = self._example_number(inputs['hours'])
                cap = policy.overtime_monthly_limit if policy.overtime_policy_enabled else None
                payable = hours if cap is None else min(hours, cap)
                return {'enabled': cap is not None, 'cap': cap, 'payable': payable, 'over': hours - payable}
            if kind == 'ask':
                line = next((k for k in kinds if k['category'] == inputs['category']), None)
                if not line:
                    raise ValueError
                days = self._example_number(inputs['days'])
                cap, single, medical = (self._example_number(line.get(k, 0)) for k in
                                        ('quantity', 'max_request_days', 'medical_after_days'))
                return {'over_request': bool(single and days > single), 'over_limit': bool(cap and days > cap),
                        'note_needed': bool(medical and days > medical), 'proof_needed': bool(line.get('event_evidence_required')),
                        'pay': self._example_pay(line)}
            when = fields.Date.to_date(inputs['date'])
            year = fields.Date.to_date(vals.get('effective_from') or fields.Date.context_today(self)).year
            if not when or when.year != year or not 1 <= policy.month_cutoff <= 27:
                raise ValueError
            strip = [[0, 0] for _month in range(12)]
            month = when.month - 1
            if kind == 'join':
                days = policy._joiner_days(when, year)
                strip[month+1:] = [[0, 1] for _month in range(month+1,12)]
                if days is None:
                    strip[month] = 'q'
                elif policy.joiner_proration == 'daily':
                    offset = (when.day - 1) / calendar.monthrange(year, when.month)[1]
                    strip[month] = [offset, 1 - offset]
                else:
                    offset = 0.5 if policy.joiner_proration == 'half_month' and when.day > policy.month_cutoff else 0
                    strip[month] = [offset, 1-offset]
                return {'days': days, 'months': strip, 'year': year}
            if kind != 'exit' or policy.exit_divisor <= 0:
                raise ValueError
            months = policy._exit_months(date(year, 1, 1), when)
            strip[:month] = [[0, 1] for _month in range(month)]
            strip[month] = 'q' if months is None else [0, months - month]
            taken, carried, salary = (self._example_number(inputs[k]) for k in ('taken', 'carried', 'salary'))
            result = {'months': months, 'strip': strip, 'earned': None, 'unused': None,
                      'cash': None, 'amount': None, 'payback_days': None, 'day_pay': salary / policy.exit_divisor}
            if months is not None:
                earned = months / 12 * policy.annual_days
                unused = max(0, earned + carried - taken)
                cash = min(policy.exit_cashout_cap, unused)
                result.update(earned=earned, unused=unused, cash=cash, amount=result['day_pay'] * cash,
                              payback_days=max(0, taken - earned - carried))
            return result
        except (TypeError, KeyError, ValueError, OverflowError, AttributeError):
            return {'ok': False, 'message': _('Enter a valid date and numbers for this example.')}

    def _example_pay(self, line):
        treatment, funding = line.get('pay_treatment'), line.get('pay_funding')
        if 'unconfigured' in (treatment, funding) or not treatment or not funding:
            return _('Pay to decide')
        if treatment == 'unpaid':
            return _('Unpaid')
        if treatment == 'partial':
            return _('Part paid (%s%%)', round(100 * self._example_number(line.get('paid_fraction', 0))))
        if funding == 'mixed':
            return _('Paid by company and benefit')
        if funding == 'external':
            return _('Paid by an outside benefit')
        return _('Paid by the company')
