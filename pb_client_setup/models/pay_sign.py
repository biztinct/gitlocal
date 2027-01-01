"""The sole persistent transfer of reviewed rules to the payroll engine."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date

from .pay_compare import payslip_roles
from .pay_draft import _digest, _private_conversion
from .pay_scheme import MIN_PEOPLE, for_month
from .start_pack import _when

REVIEWERS = 'base.group_system,pb_hr_payroll_base.group_payroll_base_manager'


class PaySign(models.Model):
    _inherit = 'pb.cs.plan'

    pay_scheme_id = fields.Many2one('hr.formula.config', groups=REVIEWERS, copy=False, ondelete='set null')
    pay_signed_by = fields.Many2one('res.users', groups=REVIEWERS, copy=False, ondelete='restrict')
    pay_signed_at = fields.Datetime(groups=REVIEWERS, copy=False)
    pay_signed_summary = fields.Json(groups=REVIEWERS, copy=False)

    def _pay_signed(self):
        scheme = self.pay_scheme_id
        if not scheme or scheme.company_id != self.company_id:
            return None
        draft = self.pay_draft_id
        summary = self.pay_signed_summary or {}
        sources = [[r.upload_id.id, r.upload_id.revision, r.matched_count] for r in self._pay_sources()]
        changed = (not draft or summary.get('sources', draft.sources) != sources
                   or summary.get('rules') != _digest(draft.account))
        if not changed:
            replay = self.env['pb.cs.pay.replay'].search([('draft_id','=',draft.id)], limit=1)
            changed = (not replay or not replay.done or replay.fingerprint != draft._replay_key()
                       or not (replay.checklist or {}).get('ready')
                       or _included(summary.get('months', {})) != _included(replay.months)
                       or summary.get('period') != _latest(replay.months))
        # The plan is elevated for review. The destination screen is not.
        allowed = scheme.with_user(self.env.user).has_access('read')
        return dict(id=scheme.id if allowed else False, name=scheme.name,
                    who=self.pay_signed_by.name, when=_when(self.env, self.pay_signed_at), changed=changed)

    def _sign_pay(self, token, run, action, deadline, confirmed_month=None):
        # pay_review has locked the plan and draft, and scoped the company.
        self.ensure_one()
        if self.company_id != self.env.company or not self._can_review_pay() or self._is_live():
            raise AccessError(self.env._('You cannot sign off this pay scheme.'))
        page = self._draft_page()
        signed = page['signed']
        if signed and not signed['changed'] or action != ('sign_again' if signed else 'sign'):
            raise UserError(self.env._('This pay scheme is already signed off.'))
        draft = self.pay_draft_id
        review = self._replay_page(page)
        if (not page.get('items') or token != page['token'] or not review or not review.get('done')
                or type(run) is not int or review['id'] != run):
            raise UserError(self.env._('Check your files again.'))
        check = self.env['pb.cs.pay.replay'].browse(run)
        check._checklist()
        if not check.checklist['ready']:
            raise UserError(self.env._('Finish the checks before you sign off.'))
        readings = self._pay_sources()
        verified = {r.upload_id.pay_month.isoformat()[:7]: self._verified_rows(r) for r in readings}
        # No browser-supplied name, rates, results, rule or employee values.
        # A typed constant needs unanimous evidence, even after a manual edit.
        for item in draft.account.values():
            if item.get('column_type') == 'constant':
                evidence = item.get('suggestion', {})
                shared = (evidence.get('kind') == 'constant' and evidence.get('value') == item['value']
                          and evidence.get('matched_people', 0) >= MIN_PEOPLE and not evidence['unmatched'])
                if item['kind'] == 'fixed':
                    continue
                people = set()
                for period, col in item['sources'].items():
                    rows, matches = verified[period]
                    for row in rows:
                        person = matches.get(str(row['row']))
                        if person:
                            people.add(person)
                            shared &= row['values'].get(col) == item['value']
                if not shared or len(people) < MIN_PEOPLE:
                    raise UserError(self.env._('Check the amounts that are the same for everyone.'))
        period = _latest(check.months)
        if confirmed_month is not None and confirmed_month != period:
            raise UserError(self.env._('Check your files again.'))
        account = for_month(draft.account, period)
        # A column found only in an omitted file cannot enter the new scheme.
        account = {k:i for k,i in account.items() if period in i['sources'] and 'letter' in i}
        used = {d for i in account.values() for d in i['deps']}
        account = {k:i for k,i in account.items() if i['kind'] != 'fixed' or i['letter'] in used}
        if not used <= {i['letter'] for i in account.values()}:
            raise UserError(self.env._('Check which columns this month uses.'))
        payslip_roles(account, period)
        month = format_date(self.env, fields.Date.to_date(period + '-01'), date_format='MMMM y')
        name = self.env._('%(company)s pay scheme (from your files, %(month)s)',
                          company=self.company_id.name, month=month)
        notes = [dict(person=l.employee_id.id, month=l.month,
                      reasons={ref:{k:n[k] for k in ('text','user','when') if k in n}
                               for ref,n in l.notes.items()}) for l in
                 check.line_ids.filtered(lambda l: l.state == 'exception' and not check.months[l.month].get('excluded'))]
        history = list((self.pay_signed_summary or {}).get('history', []))
        if signed:
            history.append({k:v for k,v in self.pay_signed_summary.items() if k != 'history'})
        rules = _digest(draft.account)
        # Upload IDs, row counts and exceptions are evidence, not scheme rules.
        effective = _scheme_rules(account)
        previous = self.pay_signed_summary or {}
        scheme = self.pay_scheme_id
        reuse = bool(signed and previous.get('period') == period and scheme.state == 'draft'
                     and (previous.get('effective') == effective if previous.get('effective')
                          else previous.get('rules') == rules)
                     and (not previous.get('stored') or previous['stored'] == _stored_rules(scheme)))
        with self.env.cr.savepoint():
            if not reuse:
                private = _private_conversion.set(True)
                try:
                    scheme = draft._make_scheme(account, deadline, name)
                finally:
                    _private_conversion.reset(private)
            if scheme.state != 'draft' or scheme.company_id != self.company_id:
                raise UserError(self.env._('Check your files again.'))
            now = fields.Datetime.now()
            summary = dict(rules=rules, effective=effective, stored=_stored_rules(scheme),
                           checklist=check.checklist, period=period, sources=draft.sources, months={m:{k:v for k,v in stats.items() if k != 'totals'}
                            for m,stats in check.months.items()}, people=len({l.employee_id.id for l in check.line_ids
                            if not check.months[l.month].get('excluded')}), person_months=check.checklist['people'],
                           exceptions=notes, scheme=scheme.id, user=self.env.uid,
                           when=fields.Datetime.to_string(now), history=history)
            self.write(dict(pay_scheme_id=scheme.id, pay_signed_by=self.env.uid,
                            pay_signed_at=now, pay_signed_summary=summary))
            self._fill_pay()
        return reuse


def _scheme_rules(account):
    keys = ('position','letter','code','label','column_type','number_format','value','formula',
            'bands','role','manual_role','detail','review_role')
    return _digest([[i.get(key) for key in keys] for i in sorted(account.values(), key=lambda i:i['position'])])


def _stored_rules(scheme):
    # A formula team edit must never be silently treated as the checked version.
    keys = ('code','name','sequence','column_letter','column_type','number_format','constant_value',
            'excel_formula','net_role','net_role_detail','net_role_source','net_role_confidence','component_type')
    return _digest([[[r[k] for k in keys] for r in scheme.rule_ids.sorted('id')],
                    [[t.code, [(b.lower,b.rate) for b in t.line_ids.sorted('id')]]
                     for t in scheme.rate_table_ids.sorted('id')]])


def _included(months):
    return {m for m,v in months.items() if not v.get('excluded')}


def _latest(months):
    return max((m for m,v in months.items() if v['total'] and not v.get('excluded')), default=None)


def _active_choices(env, choices):
    if not choices:
        return []
    valid = env['hr.formula.config'].search([('id', 'in', [c['id'] for c in choices]),
        ('company_id', '=', env.company.id), ('state', '=', 'active')])
    return [c for c in choices if c['id'] in valid.ids]


class PayrollImport(models.AbstractModel):
    _inherit = 'pb.import.wizard'

    @api.model
    def get_defaults(self):
        result = super().get_defaults()
        # Keep the parent's limit and every explicit choice, including other companies.
        active = {c['id'] for c in _active_choices(self.env, result['configs'])}
        result['configs'].sort(key=lambda c: c['id'] not in active)
        return result
