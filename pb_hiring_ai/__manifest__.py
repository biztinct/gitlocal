# -*- coding: utf-8 -*-
{
    # The opening line of this description is what the Apps list prints, so
    # it is a USER-VISIBLE string (ledger GR7): plain words, the product's
    # own name, no programme code.
    'name': 'Payobook Hiring — debrief draft',
    'summary': 'Draft the panel debrief from the scorecards, with your own AI service, '
               'switched off until your company agrees',
    'description': """
After every interviewer has given their scorecard, a recruiter can ask for a
first draft of the debrief: what the panel saw, where they differ, and what is
still unanswered. The recruiter reads it, changes what they want and saves it
as the debrief notes, with a line saying who checked it.

It never scores, ranks or recommends anybody and never moves a candidate.
Names, contact details and pay are taken out before anything is sent; private
recruiter notes, the CV and the offer are never sent at all.

Switched off on every company until the Head of hiring turns it on in Hiring
set-up, with the company's agreement to send panel notes to its AI service.
""",
    'version': '19.0.1.0.0',
    'category': 'Human Resources',
    'license': 'LGPL-3',
    'author': 'Payobook',
    'website': 'https://www.payobook.com',
    'depends': [
        'pb_hiring',                # the panel, the scorecards, the board
        'pb_payroll_ai_insights',   # the tenant's AI service and the redaction helpers
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/debrief_security.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'pb_hiring_ai/static/src/scss/debrief.scss',
            'pb_hiring_ai/static/src/js/debrief.js',
            'pb_hiring_ai/static/src/xml/debrief.xml',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
