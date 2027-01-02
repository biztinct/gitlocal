{
    'name': 'Boustead Projects staff portal',
    'version': '19.0.1.0.0',
    'category': 'Website',
    'summary': 'Welcome and account access for the Boustead Projects team',
    'author': 'Payobook',
    'license': 'LGPL-3',
    'depends': ['website', 'pb_import_kit'],
    'data': ['views/portal.xml'],
    'assets': {
        'web.assets_frontend': [
            'pb_import_kit/static/src/scss/fonts.scss',
            'boustead_website/static/src/scss/portal.scss',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
