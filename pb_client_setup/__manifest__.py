{
    'name': 'Client set-up',
    'summary': 'Plan how a company gets ready and welcome the people helping with set-up',
    'version': '19.0.2.0.0',
    'license': 'LGPL-3',
    'depends': ['pb_settings', 'pb_guided_studio', 'auth_signup', 'pb_sidebar'],
    'data': [
        'security/access.xml',
        'security/ir.model.access.csv',
        'data/areas.xml',
        'data/questions.xml',
        'views/welcome.xml',
        'views/answers.xml',
        'views/plan.xml',
    ],
    'assets': {
        'pb_client_setup.assets_welcome': [
            'pb_import_kit/static/src/scss/fonts.scss',
            'pb_import_kit/static/src/scss/import_tokens.scss',
            'web/static/src/libs/fontawesome/css/font-awesome.css',
            'pb_guided_studio/static/src/scss/guided_studio.scss',
            'pb_client_setup/static/src/setup.scss',
        ],
        'web.assets_backend': ['pb_client_setup/static/src/plan.js',
                               'pb_client_setup/static/src/plan.xml',
                               'pb_client_setup/static/src/setup.scss'],
    },
    'installable': True,
}
