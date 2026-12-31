# -*- coding: utf-8 -*-
{
    'name': 'Payobook Demo Registration Portal',
    'version': '19.0.1.8.0',
    'category': 'Website',
    'summary': 'Email-only demo enquiries and a daily count of blocked submissions.',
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
