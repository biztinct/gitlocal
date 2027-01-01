"""The sole persistent transfer of reviewed rules to the payroll engine."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date

from .pay_draft import _digest, _private_conversion
from .pay_scheme import MIN_PEOPLE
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
        return dict(id=scheme.id, who=self.pay_signed_by.name, when=_when(self.env, self.pay_signed_at),
                    changed=bool(draft and (self.pay_signed_summary or {}).get('rules') != _digest(draft.account)))

    def _sign_pay(self, token, run, action, deadline):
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
        constants = {i['value'] for i in draft.account.values() if i.get('column_type') == 'constant'}
        owners = {value:set() for value in constants}
        for reading in readings:
            rows, matches = self._verified_rows(reading)
            if not constants:
                continue
            for col in reading.columns:
                typed = set(col.get('typed_rows', []))
                for row in rows:
                    if col['kind'] not in ('typed', 'same') and row['row'] not in typed:
                        continue
                    amount = row['values'].get(col['column'])
                    if amount in owners and str(row['row']) in matches:
                        owners[amount].add(matches[str(row['row'])])
        if any(len(people) == 1 for people in owners.values()):
            raise UserError(self.env._('Check the amounts that are the same for everyone.'))
        # No browser-supplied name, rates, results, rule or employee values.
        # A typed constant needs unanimous evidence, even after a manual edit.
        for item in draft.account.values():
            if item.get('column_type') == 'constant':
                evidence = item.get('suggestion', {})
                shared = (evidence.get('kind') == 'constant' and evidence.get('value') == item['value']
                          and evidence.get('matched_people', 0) >= MIN_PEOPLE and not evidence['unmatched'])
                if item['kind'] != 'fixed' and not shared:
                    raise UserError(self.env._('Check the amounts that are the same for everyone.'))
        month = format_date(self.env, readings[0].upload_id.pay_month, date_format='MMMM y')
        name = self.env._('%(company)s pay scheme (from your files, %(month)s)',
                          company=self.company_id.name, month=month)
        notes = [dict(person=l.employee_id.id, month=l.month, reasons=l.notes) for l in
                 check.line_ids.filtered(lambda l: l.state == 'exception' and not check.months[l.month].get('excluded'))]
        history = list((self.pay_signed_summary or {}).get('history', []))
        if signed:
            history.append({k:v for k,v in self.pay_signed_summary.items() if k != 'history'})
        rules = _digest(draft.account)
        if any(h['rules'] == rules and self.env['hr.formula.config'].browse(h['scheme']).exists() for h in history):
            raise UserError(self.env._('This pay scheme is already signed off.'))
        with self.env.cr.savepoint():
            private = _private_conversion.set(True)
            try:
                scheme = draft._make_scheme(None, deadline, name)
            finally:
                _private_conversion.reset(private)
            if scheme.state != 'draft' or scheme.company_id != self.company_id:
                raise UserError(self.env._('Check your files again.'))
            now = fields.Datetime.now()
            summary = dict(rules=rules, months={m:{k:v for k,v in stats.items() if k != 'totals'}
                            for m,stats in check.months.items()}, people=len({l.employee_id.id for l in check.line_ids
                            if not check.months[l.month].get('excluded')}), person_months=check.checklist['people'],
                           exceptions=notes, scheme=scheme.id, user=self.env.uid,
                           when=fields.Datetime.to_string(now), history=history)
            self.write(dict(pay_scheme_id=scheme.id, pay_signed_by=self.env.uid,
                            pay_signed_at=now, pay_signed_summary=summary))
            self._fill_pay()


def _active_choices(env, choices):
    valid = env['hr.formula.config'].search([('id', 'in', [c['id'] for c in choices]),
        ('company_id', '=', env.company.id), ('state', '=', 'active')])
    return [c for c in choices if c['id'] in valid.ids]


class PayrollImport(models.AbstractModel):
    _inherit = 'pb.import.wizard'

    @api.model
    def get_defaults(self):
        result = super().get_defaults()
        result['configs'] = _active_choices(self.env, result['configs'])
        return result


def _active_default(env, result):
    # The formula editors can still open an explicitly chosen draft.
    choices = _active_choices(env, result['configs'])
    result['default_config_id'] = choices[0]['id'] if choices else False
    return result


class SheetImport(models.AbstractModel):
    _inherit = 'pb.import.multisheet.wizard'

    @api.model
    def get_defaults(self):
        return _active_default(self.env, super().get_defaults())


class FormulaImport(models.AbstractModel):
    _inherit = 'pb.import.formula.wizard'

    @api.model
    def get_defaults(self, config_id=False):
        result = super().get_defaults(config_id)
        return result if config_id else _active_default(self.env, result)
