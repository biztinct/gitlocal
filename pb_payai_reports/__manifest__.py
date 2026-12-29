{
    'name': 'PayAI Reports',
    'summary': 'Build reports from the figures you can see.',
    'version': '19.0.1.0.0',
    'category': 'Human Resources/Payroll',
    'license': 'LGPL-3',
    'author': 'Payobook',
    'website': 'https://www.payobook.com',
    'depends': ['pb_payroll_ai_insights', 'pb_payai_actions', 'biz_report_kit'],
    'data': [
        'security/report_security.xml',
        'security/ir.model.access.csv',
    ],
    'installable': True,
}
