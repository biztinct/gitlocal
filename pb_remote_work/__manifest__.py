# Part of Payobook. See LICENSE file for full copyright and licensing details.
{
    # The name and summary are what the Apps list prints: user-visible, so
    # plain words and no vendor name.
    'name': 'Remote work',
    'summary': 'Ask to work from another city or country, with its own limits and approval',
    'description': """
PORTAL3 P3 — remote work: the rules, the request, the approval, the employee page.

"Remote work" means working from outside the home city or outside the country.
Days at home inside the city are normal and never counted. It is its own kind
of request: it never touches leave balances, timesheets or pay.

  * `pb.remote.policy` — one active rules record per company and country:
    the yearly limits, the time-difference limit, who approves (country head,
    CEO, CEO stand-in, leadership list) and who is told (HR), the equipment
    rule, and the office-day fields P4 draws.
  * `pb.remote.work` — one request, with its numbers frozen when it is sent.
    Every rule is checked on the server when it is sent and again when each
    step is approved.
  * The approval route (`remote_work`): manager, then country head; the CEO
    alone for leadership and the CEO's direct reports; HR is told, never asked.
    The last approver of a request abroad must tick that they approve working
    abroad (and the equipment), through every door: the engine's decision
    hook `_approval_decision_check` (biz_approval_workflow) refuses it.
  * `/my/work/remote` — the employee page, for people a rules record covers.

PORTAL3 P4 — remote work for HR:

  * "Remote work rules" (Settings › HR): one page per country, a try-it
    example that runs the real rule check, "Start using these rules";
  * "Remote work" (Workforce, beside Time Off): every request, filters, a
    detail drawer, HR's cancel, the Excel file;
  * the approvals inbox and the manager pages draw the abroad ticks from the
    request's own declaration (`_approval_decision_inputs`);
  * office days: a quiet mark on My Schedule and This week, and a "Next
    office day" card on the home within 14 days. Never a shift, never pay.
""",
    'version': '19.0.1.1.0',
    'category': 'Human Resources',
    'author': 'Payobook',
    'website': 'https://www.payobook.com',
    'license': 'LGPL-3',
    'depends': [
        'biz_approval_workflow',
        'pb_ess_workforce',
        'pb_me_portal',
        'pb_me_team',
        'pb_timeoff',
        'pb_filter_kit',        # P4: the Excel writer (text is never a formula)
        'pb_guided_studio',     # P4: the shared screen parts
        'pb_settings',          # P4: the Settings card
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/remote_work_security.xml',
        'data/remote_work_process.xml',
        'views/portal_templates.xml',
        'views/office_day_templates.xml',
        'views/hr_actions.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'pb_remote_work/static/src/scss/remote_work.scss',
            'pb_remote_work/static/src/interactions/remote_form.js',
        ],
        'web.assets_backend': [
            'pb_remote_work/static/src/scss/remote_hr.scss',
            'pb_remote_work/static/src/js/remote_rules.js',
            'pb_remote_work/static/src/js/remote_requests.js',
            'pb_remote_work/static/src/js/settings.js',
            'pb_remote_work/static/src/xml/remote_rules.xml',
            'pb_remote_work/static/src/xml/remote_requests.xml',
        ],
    },
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
}
