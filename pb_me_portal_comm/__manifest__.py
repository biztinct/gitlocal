# Part of Payobook. See LICENSE file for full copyright and licensing details.
{
    # The name and summary are what the Apps list prints: user-visible, so
    # plain words and no vendor name (ledger T-R4).
    'name': 'Employee Self-Service Portal — notices',
    'summary': 'Company notices on My Payobook',
    'description': """The employee wall and self-service home, with colleague updates,
        appreciation, emoji reactions, replies, an HR community inbox and a
        guided publishing calendar. Employees see announcements delivered to them.
        Wall-only publications use the configured approval and scheduling flow.""",
    'version': '19.0.1.2.0',
    'category': 'Hidden/Tools',
    'author': 'Payobook',
    'website': 'https://www.payobook.com',
    'license': 'LGPL-3',
    'depends': ['pb_me_portal', 'pb_hr_comm', 'pb_guided_studio'],
    'post_init_hook': 'post_init_hook',
    'data': [
        'security/ir.model.access.csv',
        'security/pb_me_portal_comm_security.xml',
        'views/portal_templates.xml',
        'views/wall.xml',
    ],
    'assets': {
        # the lean frontend bundle, after pb_me_portal's (tokens + .pbme kit)
        'pb_me_portal_comm.wall': [
            'pb_import_kit/static/src/js/import_icons.js',
            'pb_me_portal_comm/static/src/wall/**/*',
        ],
        'web.assets_backend': [
            ('include','pb_me_portal_comm.wall'),
            'pb_me_portal_comm/static/src/backend/**/*',
        ],
        'web.assets_frontend': [
            ('include','pb_me_portal_comm.wall'),
            'pb_me_portal_comm/static/src/scss/notices.scss',
            'pb_me_portal_comm/static/src/interactions/notices.js',
        ],
    },
    'auto_install': True,
    'installable': True,
    'application': False,
}
