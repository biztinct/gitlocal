# -*- coding: utf-8 -*-
{
    'name': 'Payobook Demo Registration Portal',
    'version': '19.0.1.7.2',
    'category': 'Website',
    'summary': 'Private demo requests reviewed by Sales.',
    'author': 'Payobook',
    'license': 'LGPL-3',
    'depends': ['website', 'auth_signup', 'mail', 'crm', 'pb_demo'],
    'data': [
        'data/lead_notify_params.xml',
        'data/signup_report_data.xml',
        'views/demo_portal_templates.xml',
        'views/reset_password_email.xml',
        'views/signup_recovery_mail.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'pb_demo_portal/static/src/scss/demo_portal.scss',
        ],
    },
    'installable': True,
    'application': False,
}
