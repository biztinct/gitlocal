"""Display and persist the India offer using the selected scheme's own rules."""
from odoo import _, api, models
from odoo.tools.float_utils import float_round
from odoo.addons.pb_pay_builder.models.builder import amount

from .india_scheme import BENEFITS, FBP, METHOD, REVISED
from .indonesia_offer import selected_amounts

BUDGETS = {code for code, _name, _default, _paid in BENEFITS}


def supports(config):
    return config and config.country_code == 'IN' and METHOD in config.rule_ids.mapped('code')


def offer_values(config, typed, engine=None):
    engine = engine or config._pbpb_program()[0]
    mode = amount(typed.get(METHOD, REVISED))
    chosen = {METHOD: mode}
    if mode == FBP:
        for rule in config.rule_ids.filtered(lambda r: r.code in BUDGETS):
            given = amount(typed.get(rule.code))
            chosen[rule.code] = rule.default_value if given is None else given
    # The scheme owns the suggested bonus. An explicit zero remains an agreement.
    result = engine.evaluate(dict(chosen, INANNFIX=amount(typed.get('INANNFIX')) or 0,
                                  INWDAYS=1, INPDAYS=1))
    suggested = result.get('INBONQUOTE') or 0
    variable = amount(typed.get('INANNVAR'))
    chosen['INANNVAR'] = suggested if variable is None else variable
    return chosen, suggested


def allocation_problem(chosen, split):
    if chosen.get(METHOD) not in (REVISED, FBP):
        return _('Choose Revised CTC or Flexible Benefit Plan.')
    if any((v is None or v < 0) for v in chosen.values()):
        return _('Enter zero or a positive annual amount for each benefit and bonus.')
    if not split:
        return _('The allocations exceed fixed pay. Review the annual salary or benefit amounts.')


class IndiaBuilder(models.AbstractModel):
    _inherit = 'pb.pay.builder'

    @api.model
    def india_split_target(self, ref, target, method):
        subject = self._subject('studio', ref)
        config = subject['config']
        total = amount(target)
        if not supports(config) or not subject['can_edit'] or method not in (REVISED, FBP) or not total or total <= 0:
            return self._refusal(_('Choose an India package and enter a positive total target.'))
        # The worksheet rounds the fixed amount to rupees. Keep any one-rupee
        # balancing difference in the bonus so the two sum to the agreed target.
        rate = config.rule_ids.filtered(lambda r: r.code == 'INREVBONRATE').constant_value if method == REVISED else 0
        fixed = float_round(total / (1 + rate), precision_digits=0)
        if fixed <= 0 or total < fixed:
            return self._refusal(_('Enter the annual total in whole rupees.'))
        return dict(ok=True, fixed=fixed, bonus=config.currency_id.round(total-fixed))

    def _prepare(self, subject, values, tries):
        result = super()._prepare(subject, values, tries)
        if subject.get('home') == 'studio' and supports(subject['config']):
            engine, layout, inputs, tentative, head, wage = result
            chosen, suggested = offer_values(subject['config'], values or {}, engine)
            inputs.update(chosen)
            subject['india_package'] = chosen, suggested
        return result

    def _annual_fixed_split(self, results, currency):
        if results.get(METHOD) != FBP:
            return super()._annual_fixed_split(results, currency)
        annual = results.get('INANNFIX') or 0
        if annual <= 0:
            return None
        parts = [('INBASICANN', _('Basic salary')), ('INHRAANN', _('House rent allowance')),
                 *[(code, self.env._(label)) for code, label, _usual, _paid in BENEFITS], ('INTRAVELPLAN', _('Leave travel allowance')),
                 ('INSPECIALANN', _('Special allowance')), ('INPFANN', _('Employer PF'))]
        rows = []
        for code, label in parts:
            value = amount(results.get(code))
            if value is None or value < 0:
                return None
            rows.append(dict(code=code,label=label,annual=value,monthly=currency.round(value/12),share=value*100/annual))
        if currency.compare_amounts(sum(r['annual'] for r in rows), annual):
            return None
        return dict(rows=rows, annual=annual, monthly=currency.round(annual/12), target=results.get('INANNCTC'))

    def _answer(self, subject, values, tries=None, open_codes=None):
        answer = super()._answer(subject, values, tries, open_codes)
        if supports(subject['config']):
            total = answer['totals'].get('employer_cost')
            gross = answer['totals'].get('gross')
            if total is not None and gross is not None:
                answer['totals'].update(cost=total, employer_cost=total-gross)
                answer['annual'].update(cost=12*total, employer_cost=12*(total-gross))
                for section in answer['sections']:
                    if section['key'] == 'er':
                        section['total'] = total-gross
        if 'india_package' not in subject:
            return answer
        chosen, suggested = subject['india_package']
        rules = {r.code:r for r in subject['config']._pbpb_person_rules()}
        method_rule = rules[METHOD]
        method_name = method_rule.name
        if method_name == 'Salary calculation method':
            method_name = _('Salary calculation method')
        options = []
        for option in method_rule.value_word_choices():
            value = option['value']
            if value not in (REVISED, FBP):
                continue
            words = option['label']
            if value == REVISED and words == 'Revised CTC':
                words = _('Revised CTC')
            elif value == FBP and words == 'Flexible Benefit Plan (FBP)':
                words = _('Flexible Benefit Plan (FBP)')
            options.append(dict(option, label=words))
        asks = [dict(code=METHOD, name=method_name, value=chosen[METHOD], usual=REVISED,
                     control='choice', options=options)]
        asks.append(dict(code='INANNVAR', name=_('Annual target bonus'), value=chosen['INANNVAR'],
                         usual=suggested, control='money', hint=_('Paid in the approved bonus month')))
        if chosen[METHOD] == FBP:
            for code, label, _usual, _paid in BENEFITS:
                rule = rules[code]
                name = rule.name
                if name == label + ' (annual FBP allocation)':
                    name = _('%s (annual FBP allocation)', self.env._(label))
                asks.append(dict(code=code, name=name, value=chosen[code],
                                 usual=rule.default_value, control='money'))
        answer['asks'] = asks + [row for row in answer['asks'] if row['code'] not in BUDGETS | {METHOD,'INANNVAR'}]
        if answer['state'] == 'ok':
            problem = allocation_problem(chosen, answer.get('fixed_split'))
            if problem:
                answer.update(state='refused', notes=[problem], fixed_split=None,
                              totals=dict.fromkeys(answer['totals']), annual=dict.fromkeys(answer['annual']))
        return answer


class IndiaHire(models.AbstractModel):
    _inherit = 'pb.new.hire'

    def _usual_choices(self, d, config):
        if not supports(config):
            return super()._usual_choices(d, config)
        typed = selected_amounts(d)
        chosen, suggested = offer_values(config, typed)
        typed = {k:v for k,v in typed.items() if k not in BUDGETS}
        rows = super()._usual_choices(dict(d, usual=dict(typed, **chosen)), config)
        # Freeze the agreed amounts including zero and template defaults.
        # A later change to the scheme cannot change a signed offer.
        stored = {r['code'] for r in rows}
        for rule in config._pbpb_person_rules().filtered(lambda r: r.code in chosen and r.code not in stored):
            rows.append(dict(code=rule.code, amount=chosen[rule.code], name=rule.name,
                             text=rule.value_label_for(chosen[rule.code]) or str(chosen[rule.code])))
        return rows

    def _india_problem(self, d):
        config, main, wage = self._pbpb_pay(d)
        if not supports(config) or not wage:
            return
        engine, layout = config._pbpb_program()
        typed = selected_amounts(d)
        chosen, suggested = offer_values(config, typed, engine)
        evaluated = engine.evaluate(dict(chosen, INANNFIX=amount(typed.get('INANNFIX')) or 0, INWDAYS=1, INPDAYS=1))
        split = self.env['pb.pay.builder']._annual_fixed_split(evaluated, config.currency_id)
        return allocation_problem(chosen, split)

    def _pbpb_pay_refusal(self, d):
        refused = super()._pbpb_pay_refusal(d)
        if refused:
            return refused
        problem = self._india_problem(d)
        return self._refuse('pay','wage',problem) if problem else None

    def _example_refusal(self, d):
        refused = super()._example_refusal(d)
        if refused:
            return refused
        problem = self._india_problem(d)
        return self._no(problem, '', 'pay') if problem else None


class IndiaScheme(models.Model):
    _inherit = 'hr.formula.config'

    def _application_usual_no(self, rule):
        if rule.code in BUDGETS and supports(self):
            # Existing contracts never agreed to the new flexible allocations.
            return True
        return super()._application_usual_no(rule)
