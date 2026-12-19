{
    'name': 'Payobook Help desk',
    'summary': 'Company ticket portal, in-app reporting and platform support inbox',
    'version': '19.0.1.0.0',
    'license': 'LGPL-3',
    'author': 'Payobook',
    'depends': ['pb_me_portal', 'biz_access'],
    'data': ['portal.xml'],
    'assets': {
        'web.assets_backend': ['pb_helpdesk/static/src/report.js', 'pb_helpdesk/static/src/launcher.js', 'pb_helpdesk/static/src/launcher.css'],
        'web.assets_frontend': ['pb_helpdesk/static/src/report.js', 'pb_helpdesk/static/src/portal.js', 'pb_helpdesk/static/src/launcher.css'],
    },
    'installable': True,
}
