{
    'name': 'Help videos',
    'summary': 'Short guides for employee pages',
    'version': '19.0.1.1.0',
    'category': 'Human Resources',
    'author': 'Payobook',
    'license': 'LGPL-3',
    'depends': ['pb_me_portal', 'pb_me_portal_website'],
    'data': ['views/videos.xml'],
    'assets': {
        'web.assets_frontend': [
            'pb_help_videos/static/src/videos.scss',
            'pb_help_videos/static/src/videos.js',
        ],
    },
    'installable': True,
}
