# -*- coding: utf-8 -*-
{
    'name': 'PayAI Desk — ask why about one record',
    # PAYAI DESK P2 (2026-12-22): the server half. A back-office user points at
    # one record and asks why. The server reads that record AS THAT USER, runs
    # ready-made read-only checks and answers safe questions on screen. When the
    # cause needs a set-up change the user gets one soft sentence and the offer
    # of a ticket (owner decision D7); the full reason and the fix travel with
    # the ticket, for the support team only. The model only matches the question
    # to a finding; the Desk works without it.
    # PAYAI DESK P3 (2026-12-23): the screen half. A switch in the top bar, a
    # round button on each row that can be asked about, the cards in the one
    # PayAI drawer, and the way into Add Ticket with everything filled in.
    'version': '19.0.1.2.0',
    'category': 'Human Resources/Payroll',
    'summary': 'Point at a record, ask why, get a plain answer or raise a ticket',
    'author': 'Payobook',
    'website': 'https://www.payobook.com',
    'license': 'LGPL-3',
    'depends': [
        'pb_payai_actions',      # the gate, the redaction pattern, the AI layer
        'pb_approval_config',    # pb.approval.inbox: the screen's own rules
        'pb_helpdesk',           # pb.desk: the ticket carries the support note
        'pb_learn',              # the one drawer the cards are drawn in
        'pb_hub',                # which hub and tab the person was on
        # PAYAI DESK P7 (2026-12-26): employees and contracts. Their screens
        # decide who may open them, so the Desk asks those screens' own rules.
        'pb_employee_vault',     # pb.people._vault_is_hr
        'pb_contracts',          # pb.contracts._cd_may_read, _cd_may_write
    ],
    'data': [
        'security/payai_desk_security.xml',
        'security/ir.model.access.csv',
    ],
    'assets': {
        'web.assets_backend': [
            'pb_payai_desk/static/src/scss/desk.scss',
            'pb_payai_desk/static/src/xml/desk.xml',
            'pb_payai_desk/static/src/js/*.js',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
