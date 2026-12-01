"""Read and edit country policies through the guided set-up screen."""
from collections import defaultdict
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, MissingError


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
            'today': today, 'prev_end': policy.effective_from - timedelta(days=1) if base else False,
            'currency': {'symbol': currency.symbol, 'position': currency.position, 'digits': currency.decimal_places},
            'countries': self.env['res.country'].search_read([], ['name', 'code'], order='name'),
            'companies': self.env.companies.read(['name']),
        }
