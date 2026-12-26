# -*- coding: utf-8 -*-
{
    'name': 'Employee Self-Service Portal (ESS)',
    'summary': 'A branded /my employee hub — payslips, profile change-requests, '
               'self-upload documents and a tax sheet',
    'description': """
Sudima Phase I — ESS portal extensions (#18 ESS/MSS).

Extends the /my employee portal into a branded "My Payobook" hub and adds the
self-service pieces the stock portal lacked:

  * Profile change-request flow — an employee proposes changes to a small set of
    personal-contact fields; the change rides an Employee → HR approval chain and
    only the approved request writes the master, through ONE audited writer. ESS
    NEVER writes the employee master directly (C18.55e); the snapshot fields are
    sentinel-guarded (C18.31) and the editable set is a config whitelist.
  * Self-upload documents into the Phase-H vault (own-create record rule; HR
    still verifies — verified* stay sentinel-guarded); categories flagged
    ess_uploadable are the ones an employee may upload into.
  * A config-driven tax sheet — the PIT-relevant line codes per payslip plus a
    YTD summary, own slips only.
  * A full WOW re-skin of the whole /my surface (F–J rule): the home hub, the
    payslip list + detail, and the new pages are bespoke design-system UI. Bank
    changes stay in the Phase-D OCR flow (linked, not duplicated here).

Every route re-resolves the employee from the session user (C18.26); no route
accepts an employee_id for own-data pages (safety rail 3).
""",
    'post_init_hook': 'post_init_hook',
    'version': '19.0.3.12.2',
    'category': 'Human Resources/Payroll',
    'license': 'LGPL-3',
    'author': 'Payobook',
    'website': 'https://www.payobook.com',
    'depends': [
        'om_hr_payroll',        # payslip portal + HR payroll groups
        'pb_employee_vault',    # the document vault (self-upload target) + audit trail
        'biz_approval_chain',   # the approval-chain mixin the request rides
        'biz_approval_workflow',   # the route its ladder now runs on
        'portal',
        'pb_import_kit',        # shared pbim design tokens
        # where an employee-only person lands (models/ess_landing.py): the
        # left menu's own Pay Run rule, and Home's tabs
        'pb_sidebar',
        'pb_home_hub',
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/pb_me_portal_security.xml',
        'data/pb_me_portal_data.xml',
        'views/profile_change_views.xml',
        'views/portal_templates.xml',
        'views/alerts.xml',
        'data/alerts.xml',
    ],
    'assets': {
        # a LEAN frontend bundle — pbim tokens + the .pbme components only;
        # backend assets are NOT leaked into the portal (handover §4.4).
        'web.assets_frontend': [
            # MEHOME M2: Inter itself (the kit's self-hosted variable face,
            # weights 100-900) BEFORE anything names it. The website theme
            # only brings Inter 400/700 from its font host, so the home's 800
            # weights were synthetic bold (ledger M17).
            'pb_import_kit/static/src/scss/fonts.scss',
            'pb_import_kit/static/src/scss/import_tokens.scss',
            'pb_me_portal/static/src/scss/me_portal.scss',
            'pb_me_portal/static/src/scss/phone_home.scss',
            'pb_me_portal/static/src/scss/alerts.scss',
            # MEHOME: moves each /my tile into its section (no OWL)
            'pb_me_portal/static/src/interactions/me_home.js',
            'pb_me_portal/static/src/interactions/pay_amounts.js',
            # TIERS T3a: arrow keys on the My requests timeline
            'pb_me_portal/static/src/interactions/my_requests.js',
        ],
        'web.assets_backend': [
            'pb_me_portal/static/src/js/ess_home.js',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
