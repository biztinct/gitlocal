from odoo import SUPERUSER_ID, api
from odoo.addons.pb_new_hire.models.indonesia_offer import MEDICAL, SCHEME


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    for config in env['hr.formula.config'].search([('code', '=', SCHEME), ('country_code', '=', 'ID')]):
        cost = config.rule_ids.filtered(lambda r: r.code == 'ERCOST')
        medical = config.rule_ids.filtered(lambda r: r.code == MEDICAL)
        if not medical:
            medical = env['hr.formula.rule'].create({
                'config_id': config.id, 'code': MEDICAL, 'name': 'Company-paid medical per month',
                'column_type': 'input', 'column_role': 'contract', 'value_kind': 'money',
                'net_role': 'info', 'net_role_source': 'user', 'is_contract_component': True,
                'default_value': 0, 'appears_on_payslip': False,
            })
        operand = medical.column_letter + '30'
        if operand not in cost.excel_formula:
            cost.with_context(formula_version_note='Include agreed company-only medical cost').write({
                'excel_formula': cost.excel_formula + '+' + operand})
