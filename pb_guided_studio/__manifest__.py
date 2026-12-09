{
    'name': 'Payobook guided set-up shell',
    'summary': 'Step-by-step set-up with a live summary and worked examples',
    'version': '19.0.1.9.3',
    'license': 'LGPL-3',
    'depends': ['web', 'pb_import_kit', 'pb_hub'],
    'assets': {
        'web.assets_backend': [
            'pb_guided_studio/static/src/scss/guided_studio.scss',
            'pb_guided_studio/static/src/js/icons.js',
            'pb_guided_studio/static/src/js/parts.js',
            'pb_guided_studio/static/src/js/list_editor.js',
            'pb_guided_studio/static/src/js/guided_studio.js',
            'pb_guided_studio/static/src/xml/guided_studio.xml',
        ],
    },
    'installable': True,
}
