"""The Rize Indonesia gross offer and the employee's declared PTKP status."""
from odoo import _, api, models
from odoo.exceptions import UserError

from odoo.addons.pb_pay_builder.models.builder import amount
from odoo.addons.pb_hr_payroll_formula.models import input_provenance

SCHEME = 'RIZE_ID_FOCUSED_2026'
MEDICAL = 'IDMEDICALCOST'
ANNUAL = 'IDHCBJ'
BONUS = 'IDHCBQ'
THR = 'IDHCBR'
MODE = 'IDTAXALLOWMODE'
STATUS = 'pb_id_ptkp_status'


def scheme_status(native):
    for prefix, code in [('TK/', 'S/'), ('K/', 'M/')]:
        if native in [prefix + str(n) for n in range(4)]:
            return code + native[-1]
    return None


def status_message(native):
    if native:
        return _("Payroll needs to review this PTKP category before it can calculate income tax.")
    return _("Choose the employee’s PTKP tax status to see take-home pay.")


def offer_defaults(wage, currency):
    annual = currency.round(wage * 12)
    return {MEDICAL: 349958, ANNUAL: annual, THR: wage, BONUS: currency.round(annual * .10), MODE: 0}


def selected_amounts(draft):
    usual = draft.get('usual') or {}
    if isinstance(usual, list):
        return {r.get('code'): r.get('amount') for r in usual if isinstance(r, dict)}
    return dict(usual) if isinstance(usual, dict) else {}


def draft_status(draft):
    return (draft.get('have') or {}).get(STATUS) if (draft.get('items') or {}).get('tax_status') == 'have' else None


class IndonesiaHire(models.AbstractModel):
    _inherit = 'pb.new.hire'

    def _usual_choices(self, d, config):
        if config and config.code == SCHEME:
            wage = amount(d.get('wage')) or self._scale_amount(d) or 0
            defaults = offer_defaults(wage, config.currency_id)
            chosen = dict(defaults, **selected_amounts(d))
            chosen[ANNUAL] = defaults[ANNUAL]
            d = dict(d, usual=chosen)
        return super()._usual_choices(d, config)

    def _pbpb_pay_refusal(self, d):
        refused = super()._pbpb_pay_refusal(d)
        if not refused and self._scheme_for(d)['config'].code == SCHEME:
            chosen = selected_amounts(d)
            for code in (MEDICAL, THR, BONUS):
                if code in chosen and (amount(chosen[code]) is None or amount(chosen[code]) < 0):
                    return self._refuse('pay', 'wage', _("Enter zero or a positive offer amount."))
        return refused

    def _values(self, d):
        vals, decided = super()._values(d)
        if self._scheme(vals.get('pb_nh_scheme_id')).code == SCHEME:
            # Also used by the isolated preview employee, before the details leg.
            status = draft_status(d) or d.get('preview_ptkp')
            choices = dict(self.env['hr.employee']._fields[STATUS]._description_selection(self.env))
            if isinstance(status, str) and status in choices:
                vals[STATUS] = status
        return vals, decided

    def _example_refusal(self, d):
        refused = super()._example_refusal(d)
        if refused:
            return refused
        config = self._scheme_for(d)['config']
        if config.code == SCHEME and not scheme_status(d.get('preview_ptkp')):
            return self._no(status_message(d.get('preview_ptkp')), '', 'pay')
        return None

    def _notes(self, d, config, decided, start, first, data):
        notes = super()._notes(d, config, decided, start, first, data)
        if config.code == SCHEME:
            notes.append(_("Regular-month estimate. Final-period tax uses actual year-to-date payroll."))
        return notes


class IndonesiaPayBuilder(models.AbstractModel):
    _inherit = 'pb.pay.builder'

    def _prepare(self, subject, values, tries):
        engine, layout, inputs, tentative, head, wage = super()._prepare(subject, values, tries)
        if subject['config'].code == SCHEME:
            if subject.get('home') == 'studio':
                typed = values if isinstance(values, dict) else {}
                inputs['IDSM'] = scheme_status(typed.get('ptkp')) or ''
                for code, default in offer_defaults(wage, subject['currency']).items():
                    value = amount(typed.get(code))
                    inputs[code] = default if value is None or code == ANNUAL else value
            elif subject.get('contract'):
                contract = subject['contract']
                native = contract.employee_id.pb_id_ptkp_status
                legacy = contract.advantages_ids.filtered(lambda line: line.advantage_template_id.code == 'IDSM')[:1]
                inputs['IDSM'] = (scheme_status(native) if native else legacy.text_value) or ''
        return engine, layout, inputs, tentative, head, wage

    def _answer(self, subject, values, tries=None, open_codes=None):
        answer = super()._answer(subject, values, tries, open_codes)
        if not subject['config'] or subject['config'].code != SCHEME:
            return answer
        totals = answer['totals']
        # ERCOST includes gross, employer contributions and company-only medical.
        total, gross = totals.get('employer_cost'), totals.get('gross')
        if total is not None and gross is not None:
            totals.update(cost=total, employer_cost=total - gross)
            answer['annual'].update(cost=total * 12, employer_cost=(total - gross) * 12)
            for section in answer['sections']:
                if section['key'] == 'er':
                    section['total'] = total - gross
        if subject.get('home') != 'studio':
            return answer

        typed = values if isinstance(values, dict) else {}
        cur = subject['currency']
        wage = answer['head'].get('monthly') or 0
        defaults = offer_defaults(wage, cur)
        labels = {MEDICAL: _("Company-paid medical per month"), THR: _("Annual THR target"),
                  BONUS: _("Annual performance bonus target")}
        hints = {MEDICAL: _("Company cost only"), THR: _("Usually one month of basic salary"),
                 BONUS: _("Usually 10% of annual basic salary")}
        answer['asks'] = [r for r in answer['asks'] if r['code'] not in {ANNUAL, *labels}]
        for row in answer['asks']:
            if row['code'] == MODE:
                row.update(usual=0, hint=_("Gross offer: employee pays income tax"))
            if row['code'] == 'IDANNUAINSPREM':
                row['name'] = _("Annual taxable insurance premium")
        for code, label in labels.items():
            value = amount(typed.get(code))
            answer['asks'].append(dict(code=code, name=label, usual=defaults[code],
                value=defaults[code] if value is None else value, control='money', hint=hints[code]))
        answer['ptkp_choices'] = self.env['hr.employee']._fields[STATUS]._description_selection(self.env)
        msg = status_message(typed.get('ptkp')) if not scheme_status(typed.get('ptkp')) else None
        if msg and answer['state'] == 'ok':
            answer.update(state='refused', notes=[msg])
        elif answer['state'] == 'ok':
            answer['notes'].append(_("Regular-month estimate. Final-period tax uses actual year-to-date payroll."))
            if total is not None and not tries:
                targets = {r['code']: r['value'] for r in answer['asks']}
                guaranteed = total * 12 + targets[THR]
                target = guaranteed + targets[BONUS]
                answer['id_package'] = {'guaranteed': guaranteed, 'target': target, 'monthly': target / 12}
        return answer

    @api.model
    def work_back(self, home, ref, values, tries, target):
        if home == 'studio' and isinstance(ref, dict):
            scheme = self.env['pb.new.hire']._scheme(ref.get('scheme_id'))
            if scheme.code == SCHEME and not scheme_status((values or {}).get('ptkp')):
                return self._refusal(status_message((values or {}).get('ptkp')))
        return super().work_back(home, ref, values, tries, target)


class IndonesiaPayslip(models.Model):
    _inherit = 'hr.payslip'

    def _get_formula_input_values(self, config, provenance=None):
        values = super()._get_formula_input_values(config, provenance=provenance)
        if config.code == SCHEME:
            self.env['hr.payroll.import.batch']._id_offer_tax_status(values, self.employee_id, provenance)
        return values


class IndonesiaImport(models.Model):
    _inherit = 'hr.payroll.import.batch'

    def _id_offer_tax_status(self, values, employee, provenance):
        if not employee or not employee.pb_id_ptkp_status:
            return  # Contracts and monthly files from before the approved-status field.
        value = scheme_status(employee.pb_id_ptkp_status)
        if not value:
            raise UserError(status_message(employee.pb_id_ptkp_status))
        values['IDSM'] = value
        if provenance is not None:
            provenance['IDSM'] = input_provenance.entry('employee_field', key=STATUS, via='employee_mapping')

    def _transform_data_to_formula_inputs(self, raw_data, contract=None, employee=None, provenance=None, topup_data=None):
        values = super()._transform_data_to_formula_inputs(raw_data, contract=contract, employee=employee,
            provenance=provenance, topup_data=topup_data)
        if self.formula_config_id.code == SCHEME:
            self._id_offer_tax_status(values, employee or (contract and contract.employee_id), provenance)
        return values


class IndonesiaScheme(models.Model):
    _inherit = 'hr.formula.config'

    def _application_usual_no(self, rule):
        if self.code == SCHEME and rule.code == MEDICAL:
            return True  # Older contracts with no agreed medical amount have zero company cost.
        return super()._application_usual_no(rule)
