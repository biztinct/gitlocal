from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    for scheme in env['hr.formula.config'].search([('code', '=', 'RIZE_SG_FOCUSED_2026'), ('country_code', '=', 'SG')]):
        rules = {r.code: r for r in scheme.rule_ids}
        for code, name, kind, period in [
                ('SGOFFERPCT', 'Annual performance bonus target (%)', 'quantity', False),
                ('SGALLOW', 'Recurring monthly cash allowance', 'money', False),
                ('SGLEVY', 'Monthly foreign worker levy', 'money', False),
                ('SGLEVYPAID', 'Approved foreign worker levy for the period', 'money', True),
                ('SGBONUSPAID', 'Approved bonus paid this month', 'money', True),
                ('SGREIMB', 'Approved business expense reimbursement', 'money', True)]:
            if code not in rules:
                rules[code] = env['hr.formula.rule'].create({
                    'config_id': scheme.id, 'code': code, 'name': name, 'value_kind': kind,
                    'column_type': 'input', 'column_role': 'payroll' if period else 'contract',
                    'is_contract_component': not period, 'appears_on_payslip': period or code == 'SGALLOW',
                    'net_role': {'SGALLOW':'earning','SGBONUSPAID':'earning','SGLEVYPAID':'employer_cost'}.get(code,'info'),
                    'net_role_detail': code in ('SGALLOW','SGBONUSPAID','SGLEVYPAID'), 'net_role_source': 'user',
                    'application_source_key': 'period.input.' + code if period else False,
                    'application_zero_allowed': period,
                })
        # Resolve new columns from this scheme's allocator; do not reuse retired letters.
        def cell(code):
            return rules[code].column_letter + '2'
        allowance, levy, bonus, expense = map(cell, ('SGALLOW','SGLEVYPAID','SGBONUSPAID','SGREIMB'))
        amounts = {
            'SGPRORAGROSSGD': 'ROUND(H2/T2*W2,2)',
            'EEDED': 'I2+K2',
            'GROSS': f'AH2+ROUND({allowance}/T2*W2,2)+Y2+Z2+{bonus}',
            'SGSALARPAYASGD': 'AH2-I2-K2+Y2',
            'NET': f'AJ2-AI2+{expense}',
            'ERCOST': f'AJ2+L2+M2+{levy}+{expense}',
            'SGCTCMONTHLSGD': 'AK2',
            'SGNETSALARYSGD': 'AA2',
        }
        for code in ('SGEMPCPFSGD','SGEMPSELFSGD','SGERCPFSGD'):
            rules[code].write({'default_value': -1, 'application_source_required': True})
        for code, expr in amounts.items():
            if code in ('NET', 'ERCOST'):
                expr = f'IF(MIN(I2,K2,L2)<0,"Review contributions",{expr})'
            rules[code].with_context(formula_version_note='Singapore gross-first proration and approved period amounts').write({
                'excel_formula': f'=IF(T2>0,{expr},"Working days required")'})
        for code, label in [('SGGROSSCTCSGD','Current period employer cost × 12 (illustration)'),
                            ('SGNETCTCANNSGD','Current period take-home × 12 (illustration)')]:
            rules[code].write({'name': label})
