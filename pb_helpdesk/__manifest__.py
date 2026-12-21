{
    'name': 'Payobook Helpdesk',
    'summary': 'Company ticket portal, in-app reporting and platform support inbox',
    'version': '19.0.1.0.1',
    'license': 'LGPL-3',
    'author': 'Payobook',
    'depends': ['pb_me_portal', 'biz_access', 'pb_hub'],
    'data': ['portal.xml'],
    'assets': {
        'web.assets_backend': ['pb_helpdesk/static/src/report.js', 'pb_helpdesk/static/src/launcher.js', 'pb_helpdesk/static/src/launcher.css'],
        # Handle the first click even before the lazy portal bundle loads.
        'web.assets_frontend_minimal': ['pb_helpdesk/static/src/report.js', 'pb_helpdesk/static/src/portal.js'],
        'web.assets_frontend': ['pb_helpdesk/static/src/launcher.css'],
    },
    'installable': True,
}
