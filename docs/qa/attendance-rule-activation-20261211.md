# Attendance updates after rule activation

Implementation: `0b9054fe7`, followed by `67ad09e15`.
Module: `pb_attendance_policy` 19.0.1.4.1.
Design reference: `docs/design/GUIDED_STUDIO_STANDARD.md` (single-page settings refinement).

## Behavior

Workforce > Settings > Overtime rules > Save and activate creates a dated version and queues past, affected roster days. The queue includes older dates outside the normal rolling calculation window. Later rule versions retain precedence. Future days continue through the existing attendance job.

The page shows Waiting, Updated, Needs review and, when relevant, Newer rules apply. It refreshes every ten seconds while work is waiting. Review items show the employee, date and reason; Check again after fixes retries them. Saving a draft does not queue work. Activation is company-scoped and requires existing attendance-manager permissions.

Closed/frozen days, completed rosters and submitted/approved overtime stay protected. Missing punches or unclear shifts require review. Existing punch data is preserved. This feature does not activate tenant rules on deployment, replace roster assignments, approve overtime or run payroll.

Also corrected a pre-existing recalculation error: after deleting a generated draft overtime row, the calculator now removes deleted records from the set before looking for a night-premium row.

## Verification

- Fourteen targeted Odoo tests passed with zero errors or failures. Covered dated precedence, repeated activation, company boundaries, older attendance, missing punches, retries, protected days, submitted overtime, batch failure handling and removing previous draft overtime when revised rules give zero eligible hours.
- Dedicated Chrome, closed after each test: populated neutralized workforce clone, active test version 66; activation, waiting status, worker outcomes, expanded review details, refresh and retry checked. Retry moved review items back to Waiting.
- Deployed live settings checked read-only in Chrome. Empty/draft state loaded without errors. No business rules were activated for the live visual test.
- Desktop 1440 x 1000 and phone 390 x 844 inspected. Inter typography; phone document width 390, no horizontal overflow. Expanded review list inspected to its end. No drawers added.
- Rendered contrast: secondary text 5.60:1 on white; count labels 5.02:1; primary action white text 6.84:1 at rest/hover, higher with keyboard focus. Keyboard focus showed a solid 3px indigo outline.
- Test screenshots removed after inspection.

## Releases

On Payobook19v2, upgraded installed attendance-policy modules in payobook, payobook_template, p0clone, rize and sudima. Final release `pbrel-20261210-232428-27098` returned OK. All five databases show 19.0.1.4.1 and the active one-minute attendance update job.

Combined-source audit found two already-committed test files missing from pb_me_team. Synchronized that module without a service stop or database upgrade using release `pbrel-20261210-232702-27499`. Final audit: 207 installed custom module trees, zero content differences; zero installed custom-module version differences across all five databases. Server-owned standard addons were excluded and preserved.
