{
    'name': 'Report Kit',
    'summary': 'Create reports, charts and printable summaries',
    'version': '19.0.1.1.0',
    'category': 'Extra Tools',
    'license': 'LGPL-3',
    'author': 'Payobook',
    'website': 'https://www.payobook.com',
    'depends': ['base', 'web'],
    'data': [
        'security/report_kit_security.xml',
        'security/ir.model.access.csv',
        'report/report_kit_templates.xml',
        'data/report_kit_cron.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
