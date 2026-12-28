# -*- coding: utf-8 -*-
{
    'name': 'Payobook Settings Hub',
    'summary': 'The cog: one full-screen home for every configuration surface',
    'description': """
IA redesign Cycle 3 — Settings behind a cog.

Option A's rail carries six missions and a cog. This module is the cog: one
full-screen surface with eight gated categories, each one a short list of cards
that open the real thing and hand it a way back. It ships NO configuration of
its own — every card is a door to a cockpit or an action that already exists, so
the hub can never become a second place where a setting lives.

  * client action `pb_settings_hub` (xmlid `pb_settings.action_pb_settings_hub`)
    — deliberately NO menu and NO `pb.sidebar.item`: the cog and the global ⌘K
    are the only two doors until the rail cutover in Cycle 5.
  * `pb.settings.resolve_actions(xmlids)` — a read-only existence probe, so a
    category never offers a card whose action is not on this database. A tile
    pointing at a deleted action renders normally and answers a click with
    nothing (W79); the probe is what stops that from being possible here.
  * `pb.settings.resolve_gates(categories)` — who may see which category,
    answered on the SERVER. Most of the cog is the customer's own configuration
    and its gates deliberately fail open; the three that belong to whoever runs
    the platform (the fleet of tenants, the raw permission table, and the
    settings screen carrying the developer-mode links) fail CLOSED and ignore
    what the browser sent.
  * Categories, their order, their gates and their cards are declared ONCE in
    `static/src/js/settings_hub.js` (`CATEGORIES`). `tests/test_settings.py`
    reads that array back and asserts every action xmlid and every group xmlid
    in it resolves — a source gate beside the behaviour, because only reading
    the file can tell "did nothing because absent" from "did nothing because
    wrong".

Notably it makes `res.config.settings` reachable in-product for the first time:
`om_hr_payroll.action_hr_payroll_configuration` had no rail item and its native
menu is hidden, so the payroll defaults screen existed and could not be opened.
It stays a NATIVE form on purpose (the VU skin excludes the settings form), and
it is therefore opened WITHOUT clearing the breadcrumbs — the crumb is its way
back, exactly as it is for the other native admin actions.

pbim tokens only, `.pbst-*` class names, Lucide icons through the shared `ic()`
registry, flat fills (W1/W2/W3).

ACCESS P9 adds the ONE surface in this module that owns something: "Your
company" (`pb_company_profile`), the page where a customer's own administrator
corrects the details that print on payslips, filings and letters. It is
deliberately not the platform's Companies screen with the lock taken off — that
one edits every company on the database and every field on it, and stays
`base.group_system`'s. This one edits ONE record, resolved server-side from the
caller's own user account and never accepted from the browser, and thirteen
whitelisted fields on it. `pb.company.profile` is the whole guard; `res.company`
gains the product's audit mixin so a change is recorded wherever it came from.
""",
    'version': '19.0.1.22.10',
    'category': 'Human Resources/Payroll',
    'license': 'LGPL-3',
    'author': 'Payobook',
    'website': 'https://www.payobook.com',
    'depends': [
        'web',
        'auth_signup',
        'pb_hub',               # HubShell's back chip + openHub + the ⌘K registry
        'pb_import_kit',        # pbim tokens + the shared Lucide ic() registry
        'pb_guided_studio',     # SETTINGSFLOW P2: the Settings pages are the shared guided studio
        # The three modules whose ACTIONS and GROUPS this hub names directly. The
        # five COCKPIT tags (Formula Studio, Structures, Statutory, Integrations,
        # Tenants) are deliberately NOT dependencies: they are probed at runtime,
        # so a tenant database without pb_tenants — or a slim install without a
        # cockpit — gets a Settings hub with one fewer card rather than a forced
        # install of five modules.
        'om_hr_payroll',
        'pb_hr_payroll_base',
        'pb_sidebar',
        # ACCESS P9. The company page records who changed what in the product's
        # own append-only trail rather than inventing a second store, and
        # `res.company` gains that mixin here. The engine has no dependency of
        # its own beyond `base`, so this costs the graph nothing.
        'biz_audit_trail',
    ],
    'data': [
        'security/pb_settings_security.xml',
        'security/ir.model.access.csv',
        'views/pb_settings_action.xml',
        'views/outgoing_email_views.xml',
        'data/pb_sidebar.xml',
        'data/biz_audit_rule.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'pb_settings/static/src/scss/settings_hub.scss',
            'pb_settings/static/src/scss/company_profile.scss',
            'pb_settings/static/src/scss/settings_studio.scss',
            'pb_settings/static/src/js/settings_homes.js',
            'pb_settings/static/src/js/settings_inline.js',
            'pb_settings/static/src/js/settings_inplace.js',
            'pb_settings/static/src/js/settings_studio.js',
            'pb_settings/static/src/js/settings_hub.js',
            'pb_settings/static/src/js/native_settings.js',
            'pb_settings/static/src/js/workspace_settings.js',
            'pb_settings/static/src/js/company_profile.js',
            'pb_settings/static/src/js/settings_palette.js',
            'pb_settings/static/src/xml/settings_studio.xml',
            'pb_settings/static/src/xml/settings_inline.xml',
            'pb_settings/static/src/xml/settings_inplace.xml',
            'pb_settings/static/src/xml/settings_hub.xml',
            'pb_settings/static/src/xml/workspace_settings.xml',
            'pb_settings/static/src/xml/company_profile.xml',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
