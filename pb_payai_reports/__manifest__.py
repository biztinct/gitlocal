{
    'name': 'PayAI Reports',
    'summary': 'Build reports from the figures you can see.',
    'version': '19.0.1.2.6',
    'category': 'Human Resources/Payroll',
    'license': 'LGPL-3',
    'author': 'Payobook',
    'website': 'https://www.payobook.com',
    'depends': ['pb_payroll_ai_insights', 'pb_payai_actions', 'pb_payai_desk', 'biz_report_kit'],
    'data': [
        'security/report_security.xml',
        'security/ir.model.access.csv',
        'views/report_config_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'pb_payai_reports/static/src/report_page.js',
            'pb_payai_reports/static/src/chat_patch.js',
            'pb_payai_reports/static/src/chart_explain_patch.js',
            'pb_payai_reports/static/src/chart_explain_patch.xml',
            'pb_payai_reports/static/src/provider_settings_patch.js',
            'pb_payai_reports/static/src/provider_settings_patch.xml',
            'pb_payai_reports/static/src/report_page.xml',
            'pb_payai_reports/static/src/report_page.scss',
        ],
    },
    'installable': True,
}
