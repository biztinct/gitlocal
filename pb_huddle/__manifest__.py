{
    'name': 'Huddle',
    'summary': 'Private team chat that keeps the record',
    'version': '19.0.8.1.0',
    'license': 'LGPL-3',
    'author': 'Payobook',
    'pre_init_hook': 'pre_init_hook',
    'depends': [
        'base', 'web', 'bus', 'mail', 'auth_signup', 'portal',
        'pb_payroll_ai_insights', 'pb_me_portal', 'pb_sidebar',
    ],
    'data': [
        'security/huddle_groups.xml', 'security/ir.model.access.csv', 'security/huddle_rules.xml',
        'views/huddle_page.xml', 'views/join.xml', 'data/mail_join_code.xml', 'views/huddle_action.xml', 'data/sidebar.xml',
        'data/mail_invite.xml', 'data/ir_cron.xml',
    ],
    'assets': {
        'pb_huddle.assets_app': [
            ('include', 'web._assets_helpers'),
            ('include', 'web._assets_backend_helpers'),
            'web/static/src/scss/pre_variables.scss',
            'web/static/lib/bootstrap/scss/_variables.scss',
            'web/static/lib/bootstrap/scss/_variables-dark.scss',
            'web/static/lib/bootstrap/scss/_maps.scss',
            ('include', 'web._assets_bootstrap_backend'),
            ('include', 'web._assets_core'),
            'bus/static/src/*.js', 'bus/static/src/services/**/*.js',
            'bus/static/src/workers/*.js',
            ('remove', 'bus/static/src/workers/bus_worker_script.js'),
            'pb_huddle/static/src/app/**/*', 'pb_huddle/static/src/standalone/**/*',
        ],
        'web.assets_backend': [
            'pb_huddle/static/src/app/**/*', 'pb_huddle/static/src/backend/**/*',
        ],
    },
    'installable': True,
}
