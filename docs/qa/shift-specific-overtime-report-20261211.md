# Shift-specific overtime milestones and report refresh

Modules: `pb_attendance_policy` 19.0.1.4.3 and `pb_time_hub` 19.0.1.6.5.

## Changes

A staff group can use different completed finish milestones for its day and night shift templates. These settings are editable in Workforce > Settings > Overtime rules. The preview selects a matching shift initially and shows the configured normal and overtime hours. No tenant policy is activated by module installation or upgrade.

Activating a dated version queues affected open roster days. The worker commits progress in small units and avoids reloading the full batch for every row. Closed attendance and approved overtime retain their existing protections.

Reports compare each attendance calculation with the active rule version for that date. Older calculations awaiting an update or an HR decision do not contribute stale hours or draft overtime to current totals or estimated limits. Punch evidence remains visible. Unresolved cells display a dash and the drawer says Needs review. Daily Excel cells stay blank, rather than implying confirmed zero hours. Saved approvals are preserved. Clicking an employee name opens this same reviewed data for the selected period rather than the older weekly panel.

## Verification

- 49 targeted Odoo tests passed with zero failures/errors on the private workforce clone; 10 standalone calculation tests passed. A focused JavaScript check also covered the employee-period drawer with unresolved days, confirmed hours, unique date keys, unchanged source data and an empty period.
- Deployed desktop Chrome checks covered the active rules, shift-specific selectors, live queue progress, month/week report, a populated employee day drawer, and an empty employee search. Phone checks used 375 x 667; desktop screenshots were 1920 pixels wide. Existing narrow-screen app navigation remains crowded; report controls wrap. Narrow grid name columns are reduced and totals scroll with the dates, so pinned columns do not cover the daily cells.
- Live preview cases passed: 19:10 gives 2 hours; 19:30 gives 3 hours; 18:00 gives Office 1.5 hours and Production zero; 07:30 to 04:00 next day gives 8 normal hours plus 10.5 overtime after both breaks. These were preview-only checks, with no further activation.
- Downloaded the full monthly workbook through Chrome. Checked all six worksheets, period captions, date/day headers, Regular/Bonus overtime subcolumns, and blank cells for unresolved calculations. The downloaded file is a private QA snapshot while recalculation is running, not a final customer report.
- Review explanation text now uses a darker mix of shared warning/ink tokens (5.28:1 against the white card). Existing primary, secondary and focus styles reuse the previously verified shared components.
- No raw JSON, broken text or invented hours were used to replace unresolved attendance. Test-generated screenshots are not retained.

## Deployment

Core release `pbrel-20261211-001016-36209` upgraded the two installed modules across payobook, payobook_template, p0clone, rize and sudima on Payobook19v2. All five upgrades returned zero errors. The latest combined source state was preserved, including other sessions’ changes.

Follow-up asset releases corrected the initial selected shift, pending-hour labels and warning contrast. Final asset release: `pbrel-20261211-003404-41589`, code commit `3d23036db`.

Combined audit: 207 installed custom module trees, zero file differences; zero installed-version differences across all five databases. The automatic attendance update job remains active at one-minute intervals. Server-owned standard addons and retired environments were not altered.

## Operational limitation

A successful release does not make every attendance day payroll-ready. Unmatched clock numbers, unassigned staff groups, ambiguous shifts, missing punches and protected approvals require their existing UI review workflows. Background recalculation may still be running after activation. Report exports must be reviewed before payroll approval.
