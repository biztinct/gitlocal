# -*- coding: utf-8 -*-
{
    # The name and summary are what the Apps list prints: user-visible, so
    # plain words and no vendor name.
    'name': 'Payobook Kinds of Leave',
    'summary': 'Set up kinds of leave, how they build up each month, '
               'extra days for long service and ready-made kinds by country',
    'description': """
WDGAP S5-A — kinds of leave and how they are earned.

* A "Kinds of leave" screen (Settings > HR and the command palette) that the
  customer's own HR team can reach: list, add, edit, switch on and off, with a
  guided drawer, a preview of what the employee will see, and a set-up check
  (kinds whose pay is still undecided, people with no start date).
* How a kind is earned: given by HR (today's behaviour, the default), all at
  once each year, or a share each month — with a waiting period, extra days
  for long service, a most-you-can-hold limit, a "take days before they are
  earned" switch (off by default) and an optional "days run out" date. A daily
  job posts each month's share into ONE allocation per person, kind and leave
  year, with one audit row per person, kind and month (never twice).
* Ready-made kinds for Vietnam, Indonesia, India, Singapore, Thailand,
  Cambodia and Malaysia, as reviewed data inside this module, offered on
  demand as a starting point: created switched off, every figure with its
  source, never twice.
* Balances ignore days that have run out (employee page and HR board).

Nothing is created or switched on by installing it.
""",
    # 19.0.1.3.5 — TIMEOFF2 P5: the employee's tile reads the balance itself
    # (a balance correction by HR lowers it), not allocated - taken.
    # 19.0.1.4.0 — LEAVESETUP P1: leave approval paths (models, mirror,
    # compiler, adoption API; dark — no company adopted, no screen).
    # 19.0.1.5.0 — LEAVESETUP P2: the Leave set-up page (kinds, who approves,
    # allowance, holidays, check), default-equivalent companies adopted.
    # 19.0.1.8.0 — LEAVEUNIFY: step 3 "Rules and requests" (how people ask
    # per leave policy, changed in place from a date; requests that were
    # approved but never recorded, fixed with one button).
    'version': '19.0.1.10.0',
    'category': 'Human Resources/Time Off',
    'author': 'Payobook',
    'website': 'https://www.payobook.com',
    'license': 'LGPL-3',
    'depends': [
        'hr_holidays',
        'pb_guided_studio',
        'pb_timeoff',        # pay treatment fields, the HR board, the country rule
        'pb_ess_workforce',  # My Leave (get_my_leave, _my_appliable_types)
        'pb_filter_kit',     # the shared filter panel on the list
        'pb_import_kit',     # icons + quiet board pieces
        'pb_hub',            # the command palette registry
        # LEAVESETUP P1: approval paths run on the approval engine and may be
        # for one part of the business (both already in the closure above)
        'biz_approval_workflow',
        'pb_group',
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/leave_path_security.xml',
        'views/leave_setup_actions.xml',
        'views/policy_links.xml',
        'views/portal_templates.xml',
        'data/ir_cron.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'pb_leave_setup/static/src/scss/leave_setup.scss',
            'pb_leave_setup/static/src/js/leave_setup.js',
            'pb_leave_setup/static/src/js/leave_setup_palette.js',
            'pb_leave_setup/static/src/xml/leave_setup.xml',
            'pb_leave_setup/static/src/scss/policy_studio.scss',
            'pb_leave_setup/static/src/js/policy_words.js',
            'pb_leave_setup/static/src/js/policy_home.js',
            'pb_leave_setup/static/src/js/policy_link.js',
            'pb_leave_setup/static/src/js/policy_example.js',
            'pb_leave_setup/static/src/js/policy_studio.js',
            'pb_leave_setup/static/src/xml/policy_home.xml',
            'pb_leave_setup/static/src/xml/policy_example.xml',
            'pb_leave_setup/static/src/xml/policy_studio.xml',
            'pb_leave_setup/static/src/scss/leave_set_up.scss',
            'pb_leave_setup/static/src/js/leave_set_up_board.js',
            'pb_leave_setup/static/src/js/leave_set_up_allowance.js',
            'pb_leave_setup/static/src/js/leave_set_up_rules.js',
            'pb_leave_setup/static/src/js/leave_set_up.js',
            'pb_leave_setup/static/src/xml/leave_set_up.xml',
        ],
        'web.assets_frontend': [
            'pb_leave_setup/static/src/scss/leave_setup_portal.scss',
        ],
    },
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
    'auto_install': False,
}
