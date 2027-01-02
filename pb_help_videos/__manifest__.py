{
    'name': 'Help videos',
    'summary': 'Short guides for employees and the back office',
    'version': '19.0.1.10.1',
    'category': 'Human Resources',
    'author': 'Payobook',
    'license': 'LGPL-3',
    'depends': ['pb_me_portal', 'pb_me_portal_website', 'pb_learn', 'pb_import_kit', 'pb_sidebar'],
    'data': ['views/videos.xml'],
    'assets': {
        'web.assets_backend': [
            'pb_help_videos/static/src/office_logic.js',
            'pb_help_videos/static/src/office.js',
            'pb_help_videos/static/src/offers.js',
            'pb_help_videos/static/src/office.xml',
            'pb_help_videos/static/src/office.scss',
        ],
        'web.assets_frontend': [
            'pb_help_videos/static/src/videos.scss',
            'pb_help_videos/static/src/videos.js',
        ],
    },
    'installable': True,
}
