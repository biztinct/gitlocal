"""Rize Singapore offer estimates and approved monthly payroll inputs."""
from decimal import Decimal

from odoo import _, fields, models
from odoo.exceptions import UserError
from odoo.addons.pb_pay_builder.models.builder import amount
from odoo.addons.pb_formula_studio.models import take_home_solver as solver

from .indonesia_offer import selected_amounts
from .sg_contributions import EE, ER, FUND, STATUSES, contributions

SCHEME = 'RIZE_SG_FOCUSED_2026'
ANNUAL, BONUS, PERCENT, AWS = 'SGHCBE', 'SGHCBL', 'SGOFFERPCT', 'SGHCBM'
ALLOW, LEVY, PAID, EXPENSE, LEVY_PAID = 'SGALLOW', 'SGLEVY', 'SGBONUSPAID', 'SGREIMB', 'SGLEVYPAID'
PREVIEW = object()
PLANS = [('graduated', 'Standard graduated rates'), ('full_er', 'Approved full employer rate'),
         ('full', 'Approved full employee and employer rates')]


def terms(typed, wage, currency):
    annual = amount(typed.get(ANNUAL))
    if annual is None or currency.compare_amounts(annual / 12, wage):
        annual = currency.round(wage * 12)
    pct = amount(typed.get(PERCENT))
    pct = 10 if pct is None else pct
    return {ANNUAL: annual, PERCENT: pct, BONUS: currency.round(annual * pct / 100),
            AWS: amount(typed.get(AWS)) or 0, ALLOW: amount(typed.get(ALLOW)) or 0,
            LEVY: amount(typed.get(LEVY)) or 0}


def employee_profile(employee):
    return dict(status=employee.pb_sg_cpf_status, birthday=employee.birthday,
                fund=employee.pb_sg_shg_fund, pr_date=employee.pb_sg_pr_date,
                pr_plan=employee.pb_sg_pr_plan, fund_override=employee.pb_sg_fund_override or None)


def quote(profile, day, wage, offer, tries=None):
    tries = tries or {}
    if any(n < 0 for n in offer.values()):
        raise ValueError('Enter zero or a positive offer amount.')
    if profile.get('status') in ('sp','wp') and not offer[LEVY]:
        raise ValueError('Enter the monthly foreign worker levy for this pass.')
    ordinary = wage + offer[ALLOW] + sum(amount(tries.get(c)) or 0 for c in ('SGMEDIALLOWSGD','SGOTHERINCOSGD'))
    additional = amount(tries.get(PAID)) or 0
    room = max(0, 102000 - 12 * min(ordinary, 8000))
    return contributions(profile, day, ordinary, additional, Decimal(str(room)))


class SingaporeEmployee(models.Model):
    _inherit = 'hr.employee'

    pb_sg_cpf_status = fields.Selection(STATUSES, string='Singapore CPF status', groups='hr.group_hr_user')
    pb_sg_pr_date = fields.Date(string='Singapore permanent resident since', groups='hr.group_hr_user')
    pb_sg_pr_plan = fields.Selection(PLANS, string='Singapore PR contribution rates', groups='hr.group_hr_user')
    pb_sg_fund_override = fields.Char(string='Approved monthly self-help fund exception', groups='hr.group_hr_user')


class SingaporeBuilder(models.AbstractModel):
    _inherit = 'pb.pay.builder'

    def _sg_data(self, subject, values, wage):
        contract = subject.get('contract')
        typed = dict(subject['base'], **(values or {}))
        profile = employee_profile(contract.employee_id) if contract else typed.get('sg_offer') or {}
        return profile, terms(typed, wage, subject['currency'])

    def _prepare(self, subject, values, tries):
        prepared = super()._prepare(subject, values, tries)
        if subject['config'].code == SCHEME:
            engine, layout, inputs, tentative, head, wage = prepared
            profile, offer = self._sg_data(subject, values, wage)
            inputs.update(offer)
            try:
                inputs.update(quote(profile, subject['day'], wage, offer, tries))
                inputs[LEVY_PAID] = offer[LEVY]
            except ValueError as error:
                subject['sg_problem'] = str(error)
        return prepared

    def _answer(self, subject, values, tries=None, open_codes=None):
        answer = super()._answer(subject, values, tries, open_codes)
        if subject['config'].code != SCHEME:
            return answer
        wage = answer['head'].get('monthly') or 0
        profile, offer = self._sg_data(subject, values, wage)
        answer['sg_choices'] = {'statuses': STATUSES, 'plans': PLANS,
            'funds': self.env['hr.employee']._fields['pb_sg_shg_fund']._description_selection(self.env)}
        answer['asks'] = [r for r in answer['asks'] if r['code'] not in offer]
        answer['head']['annual'] = offer[ANNUAL]
        if subject.get('home') == 'studio':
            for code, name, control in [(PERCENT, 'Annual target bonus (%)', 'quantity'),
                    (AWS, 'Annual 13th-month target', 'money'), (ALLOW, 'Recurring monthly cash allowance', 'money')]:
                answer['asks'].append(dict(code=code, name=name, control=control, value=offer[code],
                                           usual=10 if code == PERCENT else 0))
            if profile.get('status') in ('sp','wp'):
                answer['asks'].append(dict(code=LEVY, name='Monthly foreign worker levy', control='money',
                                           value=offer[LEVY], usual=0))
        if answer['state'] != 'ok':
            return answer
        if subject.get('sg_problem'):
            answer.update(state='refused', notes=[subject['sg_problem']], sections=[],
                          totals=dict.fromkeys(answer['totals']), annual=dict.fromkeys(answer['annual']))
            return answer
        totals = answer['totals']
        total, gross = totals.get('employer_cost'), totals.get('gross')
        if total is None or gross is None:
            return answer
        totals.update(cost=total, employer_cost=total-gross)
        answer['annual'].update(cost=12*total, employer_cost=12*(total-gross))
        for section in answer['sections']:
            if section['key'] == 'er':
                section['total'] = total-gross
        if tries:
            return answer
        regular = quote(profile, subject['day'], wage, offer)
        variable = offer[BONUS] + offer[AWS]
        bonus_month = quote(profile, subject['day'], wage, offer, {PAID:variable})
        ordinary = wage + offer[ALLOW]
        def sdl(wages):
            return min(11.25, max(2, wages * .0025)) if wages > 0 else 0
        extra_cpf = bonus_month[ER] - regular[ER]
        extra_sdl = sdl(ordinary + variable) - sdl(ordinary)
        fixed = subject['currency'].round(offer[ANNUAL] + 12*(total-wage))
        target = fixed + variable + extra_cpf + extra_sdl
        answer['sg_package'] = [
            ('Annual basic salary', offer[ANNUAL]), ('Annual recurring allowance', 12*offer[ALLOW]),
            ('Annual employer CPF on regular wages', regular[ER]*12), ('Annual regular SDL', sdl(ordinary)*12),
            ('Annual foreign worker levy', offer[LEVY]*12), ('Annual fixed employer cost',fixed),
            ('Performance bonus target',offer[BONUS]), ('13th-month target',offer[AWS]),
            ('Extra employer CPF on target payments',extra_cpf), ('Extra SDL on target payments',extra_sdl),
            ('Annual employer cost at target',target)]
        answer['sg_month'] = [('Employee CPF', regular[EE]), ('Self-help fund', regular[FUND]),
                              ('Employer CPF', regular[ER]), ('Skills Development Levy', sdl(ordinary))]
        return answer

    def work_back(self, home, ref, values, tries, target):
        if home != 'studio' or not isinstance(ref, dict) or self.env['pb.new.hire']._scheme(ref.get('scheme_id')).code != SCHEME:
            return super().work_back(home, ref, values, tries, target)
        subject = self._subject(home, ref)
        if not subject['can_edit'] or not (amount(target) or 0) > 0:
            return self._refusal(_('Enter a positive take-home target with pay editing access.'))
        profile, offer = self._sg_data(subject, values, 0)
        def net(wage):
            deductions = quote(profile, subject['day'], wage, offer, tries)
            extras = sum(amount((tries or {}).get(c)) or 0 for c in (PAID, EXPENSE, 'SGMEDIALLOWSGD','SGOTHERINCOSGD'))
            return wage + offer[ALLOW] + extras - deductions[EE] - deductions[FUND]
        try:
            found = solver.solve(net, amount(target), 2)
        except ValueError as error:
            return self._refusal(str(error))
        if found['outcome'] not in (solver.EXACT, solver.CLOSEST):
            return self._refusal(_('The target could not be reached.'))
        wage = subject['currency'].round(found['value'])
        return {'ok':True, 'head_value':wage, 'net':net(wage), 'evals':found['evals']}


class SingaporeHire(models.AbstractModel):
    _inherit = 'pb.new.hire'

    def _usual_choices(self, d, config):
        if config and config.code == SCHEME:
            wage = amount(d.get('wage')) or self._scale_amount(d) or 0
            chosen = selected_amounts(d)
            d = dict(d, usual=dict(chosen, **terms(chosen, wage, config.currency_id)))
        return super()._usual_choices(d, config)

    def _values(self, d):
        vals, decided = super()._values(d)
        if self._scheme(vals.get('pb_nh_scheme_id')).code == SCHEME:
            p = d.get('sg_offer') or {}
            vals.update(pb_sg_cpf_status=p.get('status'), pb_sg_shg_fund=p.get('fund'),
                        birthday=p.get('birthday'), pb_sg_fund_override=p.get('fund_override'))
            if p.get('status') == 'pr':
                vals.update(pb_sg_pr_date=p.get('pr_date'), pb_sg_pr_plan=p.get('pr_plan') or 'graduated')
        return vals, decided

    def _sg_problem(self, d):
        config, main, wage = self._pbpb_pay(d)
        if config.code == SCHEME:
            wage = wage or self._scale_amount(d) or 0
            try:
                quote(d.get('sg_offer') or {}, self._day(d.get('date_start')), wage,
                      terms(selected_amounts(d), wage, config.currency_id))
            except ValueError as error:
                return str(error)

    def _example_refusal(self, d):
        refused = super()._example_refusal(d)
        if refused:
            return refused
        problem = self._sg_problem(d)
        return self._no(problem, '', 'pay') if problem else None

    def _pbpb_pay_refusal(self, d):
        refused = super()._pbpb_pay_refusal(d)
        if refused:
            return refused
        problem = self._sg_problem(d)
        return self._refuse('pay', 'wage', problem) if problem else None

    def _example_inside(self, config, vals, first, last, errors):
        if config.code == SCHEME:
            self = self.with_context(pb_sg_offer_preview=PREVIEW)
        return super(SingaporeHire, self)._example_inside(config, vals, first, last, errors)


def require_month(values, provenance):
    for code in (EE, FUND, ER):
        source = provenance.get(code) or {}
        if (source.get('src') in (None, 'none', 'constant', 'contract_component') or
                amount(values.get(code)) is None or values[code] < 0):
            raise UserError(_('Enter the approved monthly amount for %s. Enter zero when confirmed.', code))


class SingaporeSlip(models.Model):
    _inherit = 'hr.payslip'

    def _get_formula_input_values(self, config, provenance=None):
        evidence = provenance if provenance is not None else {}
        values = super()._get_formula_input_values(config, provenance=evidence)
        if config.code == SCHEME:
            if self.env.context.get('pb_sg_offer_preview') is PREVIEW:
                wage = self.contract_id.wage
                profile = employee_profile(self.employee_id)
                offer = terms(values, wage, config.currency_id)
                values.update(quote(profile, self.date_to, wage, offer))
                values[LEVY_PAID] = offer[LEVY]
            elif not self.env.context.get('pb_application_data_mode'):
                require_month(values, evidence)
        return values


class SingaporeImport(models.Model):
    _inherit = 'hr.payroll.import.batch'

    def _transform_data_to_formula_inputs(self, raw_data, contract=None, employee=None, provenance=None, topup_data=None):
        evidence = provenance if provenance is not None else {}
        values = super()._transform_data_to_formula_inputs(raw_data, contract=contract, employee=employee,
            provenance=evidence, topup_data=topup_data)
        if self.formula_config_id.code == SCHEME:
            require_month(values, evidence)
        return values


class SingaporeScheme(models.Model):
    _inherit = 'hr.formula.config'

    def _application_usual_no(self, rule):
        return (self.code == SCHEME and rule.code == ALLOW) or super()._application_usual_no(rule)
