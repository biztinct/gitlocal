# -*- coding: utf-8 -*-
{
    'name': 'Leave Command Center',
    'summary': 'Org-wide HR leave cockpit — approval queue, month heatmap, '
               'balance board, apply-on-behalf — over core hr.leave',
    'description': """
Sudima Phase K — Leave Management (#8) as a bespoke HR Command Center.

A cockpit over the native hr_holidays engine, with versioned country policy rules,
audited allocation posting, payroll classification and exit assessment.

  * Who's out today · pending KPIs · this-week out-by-day
  * Approval queue (To approve / 2nd approval) with one-click approve/refuse
    (required note on refuse) — company-scoped (C18.11/18)
  * Department × day month heatmap (density tint, weekend shading, today marker)
  * Paged employee × leave-type balance board (validated allocations − taken)
  * Apply-on-behalf — a plain hr.leave create as the real user; core validation
    (overlap, balance) surfaces verbatim

HR/officer gated (hr_holidays.group_hr_holidays_user | hr.group_hr_manager |
om_hr_payroll.group_hr_payroll_manager). No ESS/self-service (Phase I).
""",
    'post_init_hook': 'post_init_hook',
    # 19.0.1.4.0 — RIZE W2 D1: public holidays for everybody (a Mission
    # Control lens + `/my/holidays`), escalation to the HR lead, the
    # backdating rules, the past-leave lock and the carry-forward watch.
    # 19.0.1.4.1 — the late-block repair, done the way a business would do
    # it: a published revision is FROZEN (requests under way keep the rules
    # they were given), so the migration publishes a new revision instead of
    # writing over the old one. Found live; see the ledger.
    # 19.0.1.12.0 — WDGAP S5-A: the balance board ignores days that have run
    # out (and the days taken from them), and lists only the companies' own
    # kinds and the shared ones.
    # 19.0.1.13.0 — WORKFLOW-2 P6c (D36): time off "Sent back" — a stored
    # mark on the request (not a status; still refused underneath), the
    # cockpit's "Sent back" view, the one-line note on the standard form, and
    # "Ask again" (a new request filled in from the old one, linked both
    # ways, once). Post-migrate marks only requests whose approval provably
    # was sent back. P6d (same version, not yet live): the employee home's
    # "Needs you" row for a sent-back request until it is asked again.
    # 19.0.1.16.0 — LEAVEFIX: HR managers may change leave policies (ruling
    # A15, policy and line records only); four request checks follow the
    # policy's own numbers (max-request message, notice_from_days, maternity
    # length from the line, months lines in calendar days).
    # 19.0.1.17.0 — TIMEOFF2 P1: TIME OFF in tabs (Overview, Balances) on one
    # shared line (country of work, department, find a person); a STORED
    # country of work on hr.employee (`pb_leave_country_id`); one ledger
    # method (taken / booked / waiting / left) over the old balance rule;
    # Balances by country, the person panel and the balances download.
    # 19.0.1.18.0 — TIMEOFF2 P2: the "Apply for" drawer becomes a two-column
    # request panel (kind cards with days left, half days and hours,
    # documents, a live panel that re-counts as the dates move), one request
    # builder and day counter shared with the employee's own form, the
    # balance and team on queue cards, and approve several at once.
    # 19.0.1.19.0 — TIMEOFF2 P3: the Leave calendar tab (Month, By person,
    # By department — the heatmap moves there from Overview), one Month view
    # shared with Calendar › Leave calendar through a registry category (no
    # dependency on the Calendar's module), approve several in batches of
    # ten with a stop, a plain sentence when a routed request waits for
    # someone else.
    # 19.0.1.20.0 — TIMEOFF2 P4: holidays by Country of Work. A country on
    # every working-hours calendar, holiday row and import batch (columns
    # added by the pre-migration and filled by SQL — the upgrade writes no
    # holiday row and re-counts no leave); the writers put a holiday on every
    # calendar of its country; the display readers read by country or by the
    # person's own calendar; the "Holiday calendar" tab, "Next holidays" on
    # Overview, the catch-up review (an administrator's press after a
    # preview), and every writer counts the leave it re-counts first.
    # 19.0.1.21.0 — TIMEOFF2 P5 (a second release on top of 19.0.1.20.0):
    # "Leave records" (Year summary, Every entry) and "Reports" tabs; "Change
    # a balance" — days added as an approved allocation, days taken away as a
    # balance correction (the one new table, `pb.leave.correction`), counted
    # by stock's own balance reader and by the HR board alike; Overview's
    # fourth quiet number; the "no Country of Work" line; "too many people
    # off" judged per department; a read-only request form for the Calendar.
    # 19.0.1.22.0 — TIMEOFF2 P6: `pb.holidays._pb_holiday_dates_for` (each
    # person's own public holidays, for overtime pay, the overtime week grid
    # and the timesheet flag) and the read-only "who is affected" read
    # `pb.timeoff.overtime_holiday_impact`. No field, no data, no migration.
    # 19.0.1.23.0 — TIMEOFF2 P7: Leave calendar opens on "By person" (first in
    # the switch); "Fix this" for a holiday that cannot be added yet
    # (`pb.holidays.catchup_blockers`, the writers' plain refusal; the review
    # now checks with the holiday in place, as stock does). New assets
    # timeoff_fix.{js,xml,scss}. No field, no data, no migration.
    # 19.0.1.24.0 — LEAVESETUP P1: a completed route is recorded by its last
    # approver whatever their time-off rights (LS1); a blocked route can no
    # longer be approved past by an ordinary officer; "their manager's
    # manager" works for people with no login; unpaid reads the pay setting;
    # the pay-month check counts only the leave's own company's runs;
    # payroll is told about "no approval" leave in a month being paid.
    # 19.0.1.25.0 — PORTAL3 P2: the employee's Leave calendar
    # (`/my/leave-calendar`): who is away among people with the same country
    # of work and company; name and dates of APPROVED leave only. No field,
    # no data, no migration.
    'version': '19.0.1.29.2',
    'category': 'Human Resources/Time Off',
    'license': 'LGPL-3',
    'author': 'Payobook',
    'website': 'https://www.payobook.com',
    'depends': [
        'biz_approval_workflow',   # the configurable route its ladder now runs on
        'hr_holidays',
        'om_hr_payroll',   # hr.leave.type.code, payroll-manager group
        'pb_sidebar',
        'pb_import_kit',
        'pb_filter_kit',   # the shared filter panel on the approval queue
        'pb_hub',          # the ⌘K palette registry
        'pb_me_portal',    # the .pbme employee-page kit (/my/holidays)
        'portal',
        'website',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/holiday_journey.xml',
        'security/pb_timeoff_security.xml',
        'security/policy/ir.model.access.csv',
        'security/rize_policy_security.xml',
        'views/rize_policy_views.xml',
        'views/policy_year_opening_views.xml',
        'views/pb_timeoff_action.xml',
        'views/hr_leave_type_views.xml',
        'views/portal_holidays.xml',
        'views/portal_leave_calendar.xml',
        'views/hr_leave_kanban_words.xml',
        'views/hr_leave_sent_back_views.xml',
        'views/hr_leave_read_only_views.xml',
        'data/pb_sidebar.xml',
        'data/mail_template.xml',
        'data/pb_timeoff_config.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'pb_timeoff/static/src/scss/pb_timeoff.scss',
            'pb_timeoff/static/src/scss/pb_holidays.scss',
            'pb_timeoff/static/src/scss/timeoff_tabs.scss',
            'pb_timeoff/static/src/scss/timeoff_apply.scss',
            'pb_timeoff/static/src/scss/leave_month.scss',
            'pb_timeoff/static/src/scss/timeoff_calendar.scss',
            'pb_timeoff/static/src/scss/timeoff_holidays.scss',
            'pb_timeoff/static/src/scss/timeoff_fix.scss',
            'pb_timeoff/static/src/scss/timeoff_records.scss',
            'pb_timeoff/static/src/js/pbto_icons.js',
            'pb_timeoff/static/src/js/timeoff_tabs.js',
            'pb_timeoff/static/src/js/leave_month.js',
            'pb_timeoff/static/src/js/timeoff_calendar.js',
            'pb_timeoff/static/src/js/timeoff_fix.js',
            'pb_timeoff/static/src/js/timeoff_holidays.js',
            'pb_timeoff/static/src/js/timeoff_records.js',
            'pb_timeoff/static/src/js/leave_change.js',
            'pb_timeoff/static/src/js/pb_timeoff.js',
            'pb_timeoff/static/src/js/pb_holidays.js',
            'pb_timeoff/static/src/js/timeoff_palette.js',
            'pb_timeoff/static/src/xml/leave_change.xml',
            'pb_timeoff/static/src/xml/pb_timeoff.xml',
            'pb_timeoff/static/src/xml/pb_holidays.xml',
            'pb_timeoff/static/src/xml/timeoff_tabs.xml',
            'pb_timeoff/static/src/xml/leave_month.xml',
            'pb_timeoff/static/src/xml/timeoff_calendar.xml',
            'pb_timeoff/static/src/xml/timeoff_holidays.xml',
            'pb_timeoff/static/src/xml/timeoff_fix.xml',
            'pb_timeoff/static/src/xml/timeoff_records.xml',
        ],
        'web.assets_frontend': [
            'pb_timeoff/static/src/scss/portal_holidays.scss',
            'pb_timeoff/static/src/scss/portal_leave_calendar.scss',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
