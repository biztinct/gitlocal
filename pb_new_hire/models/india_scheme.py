"""India contract methods. All financial expressions are stored on formula rules."""
import json
from pathlib import Path

from odoo import models
from odoo.exceptions import ValidationError

METHOD = 'INPACKMETHOD'
REVISED, FBP = 1, 2
# Contract allocations, in rupees per year. Actual period inputs are distinct.
BENEFITS = (
    ('INBOOKPLAN', 'Books and periodicals', 12000, 'INBOOKS'),
    ('INCOURSEPLAN', 'Professional development', 24000, 'INPROFDEV'),
    ('INTELPLAN', 'Telephone and internet', 24000, 'INPHONE'),
    ('INFOODPLAN', 'Food coupons', 26400, 'INFOODPAID'),
    ('INFUELPLAN', 'Car maintenance and fuel', 28800, 'INCAR'),
    ('INDRIVEPLAN', 'Driver allowance', 24000, 'INDRIVER'),
)
BASE = Path(__file__).resolve().parents[1] / 'data' / 'india_ctc_base.json'


def configure_methods(cfg):
    rules = {r.code: r for r in cfg.rule_ids}
    model = cfg.env['hr.formula.rule'].with_context(formula_version_note='India Revised CTC and FBP allocation')

    def add(code, name, kind='formula', **values):
        if code not in rules:
            rules[code] = model.create(dict(config_id=cfg.id, code=code, name=name, column_type=kind,
                **dict({'value_kind':'money', 'column_role':'reference', 'net_role':'info',
                        'net_role_source':'user', 'appears_on_payslip':False}, **values)))
        return rules[code].column_letter + '2'

    def calc(code, name, expr, **values):
        if code in rules and rules[code].excel_formula != '=' + expr:
            formula(code, expr)
        return add(code, name, excel_formula='=' + expr, **values)

    def formula(code, expr):
        rules[code].with_env(model.env).write({'excel_formula':'=' + expr})

    def cell(code):
        return rules[code].column_letter + '2'

    mode = add(METHOD, 'Salary calculation method', 'input', value_kind='integer', column_role='contract',
               is_contract_component=True, value_labels='0=Existing agreement;1=Revised CTC;2=Flexible Benefit Plan (FBP)')
    house = add('INFBPHRARATE', 'FBP HRA share of basic', 'constant', value_kind='rate', constant_value=.50)
    travel = add('INFBPLTARATE', 'FBP travel share of basic', 'constant', value_kind='rate', constant_value=.0834)
    bonus = add('INREVBONRATE', 'Revised target bonus rate', 'constant', value_kind='rate', constant_value=.10)
    base = add('INFBPPFBASE', 'FBP monthly PF wage ceiling', 'constant', constant_value=rules['INPFBASE'].constant_value)
    convey = add('INPAYCONV', 'Pay Revised conveyance automatically', 'constant', value_kind='integer', constant_value=1)
    automatic = add('INPAYFBP', 'Pay FBP allocations automatically', 'constant', value_kind='integer', constant_value=0)
    for code, label, usual, paid in BENEFITS:
        add(code, label + ' (annual FBP allocation)', 'input', column_role='contract',
            is_contract_component=True, pbpb_period='year', default_value=usual)
    monthly_line = dict(column_role='payroll', net_role='earning', net_role_detail=True, appears_on_payslip=True)
    add('INFOODPAID', 'Approved food coupons this month', 'input', application_source_key='period.input.INFOODPAID',
        application_zero_allowed=True, column_role='payroll', net_role='info', appears_on_payslip=False)
    annual_travel = calc('INTRAVELPLAN', 'Annual FBP leave travel allocation', f'IF({mode}=2,ROUND(P2*{travel},2),0)')
    baskets = ','.join(cell(x[0]) for x in BENEFITS)
    benefit_total = calc('INFBPTOTAL', 'Annual flexible benefit allocation', f'IF({mode}=2,SUM({baskets},{annual_travel}),0)')
    special = calc('INSPECIALANN', 'Annual FBP special allowance', f'IF({mode}=2,ROUND(L2-P2-Q2-S2-{benefit_total},2),0)')
    calc('INBONQUOTE', 'Suggested annual target bonus', f'IF({mode}=1,ROUND(L2*{bonus},0),0)')
    formula('INBASICANN', f'IF({mode}=2,ROUND(L2*DY2,2),ROUND(L2*DY2,0))')
    formula('INHRAANN', f'IF({mode}=2,ROUND(P2*{house},2),ROUND(P2*DZ2,0))')
    ceiling = f'IF({mode}=2,{base},EC2)'
    formula('INPFEE', f'ROUND(MIN(P2/12,{ceiling})*EA2,0)')
    formula('INPFANN', f'ROUND(MIN(P2/12,{ceiling})*EA2,0)*12')
    formula('INPFCAP', f'ROUND({ceiling}*EA2,0)')
    formula('INCONVANN', f'IF({mode}=2,0,L2-P2-Q2-S2)')
    formula('INCTCTOTAL', f'SUM(P2,Q2,R2,S2,{benefit_total},{special})')
    for code, annual, adjustment in [('INBASIC','P2','AT2'), ('INHRA','Q2','AU2')]:
        formula(code, f'IF({mode}=0,ROUND({annual}/12/I2*J2,0),ROUND({annual}/12*(J2/I2),IF({mode}=2,2,0)))+{adjustment}')
    paid_special = calc('INSPECIALPAY', 'Special allowance paid', f'IF({mode}=2,ROUND({special}/12*(J2/I2),2),0)', **monthly_line)
    paid_convey = calc('INCONVAUTO', 'Contract conveyance paid', f'IF(AND({mode}=1,{convey}=1),ROUND(R2/12*(J2/I2),0),0)', **monthly_line)
    # Each benefit has exactly one pay source under a given method.
    claims = 'SUM(X2,Y2,Z2,AA2,AB2,AC2)'
    fbp_month = calc('INFBPMONTH', 'Contract flexible benefits paid', f'IF(AND({mode}=2,{automatic}=1),ROUND({benefit_total}/12*(J2/I2),2),0)', **monthly_line)
    allocated_cash = f'IF({mode}=2,IF({automatic}=1,{fbp_month},{claims}+{cell("INFOODPAID")}),{claims})'
    convey_cash = f'IF(AND({mode}=1,{convey}=1),{paid_convey},W2)'
    formula('INGROSS', f'SUM(U2,V2,{convey_cash},{allocated_cash},AD2,AE2,AF2,AG2,AI2,AJ2,AK2,{paid_special})')
    # PF is a detail inside this total, so the payslip, offer and payroll
    # report agree on the cost of a month.
    rules['INPFER'].write({'net_role_detail':True, 'net_role_source':'user'})
    calc('ERCOST', 'Total employer cost', 'AL2+AS2', column_role='payroll', net_role='employer_cost',
         appears_on_payslip=True)
    old = 'IF(OR(O2<=0,N2<L2,ABS(T2-L2)>1,I2<=0,J2<0,J2>I2,AH2<0),"Review salary or days",IF(AND(K2<>0,AJ2=0),"Review arrears payment","Ready"))'
    formula('INREADY', f'IF(OR({mode}<0,{mode}>2,R2<0,{special}<0,AND({mode}=2,MIN({baskets})<0)),"Review package allocation",{old})')
    cfg.pbpb_main_rule_id = rules['INANNFIX']


class IndiaPackageTemplate(models.Model):
    _inherit = 'hr.formula.config.template'

    def seed_config(self, config, pack_version=None):
        if self != self.env.ref('pb_new_hire.india_ctc_template', raise_if_not_found=False):
            return super().seed_config(config, pack_version)
        if config.rule_ids:
            raise ValidationError(self.env._('Choose an empty scheme for the India package template.'))
        config.country_code = 'IN'
        rules = json.loads(BASE.read_text())
        model = self.env['hr.formula.rule']
        model.create([dict(row, config_id=config.id, sequence=i*10, net_role_source='user')
                      for i,row in enumerate(rules, 1)])
        configure_methods(config)
        config.action_regenerate_formulas()
        return config
