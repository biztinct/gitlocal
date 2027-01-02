# LEAVECANCEL follow-up — refuse changes to leave days inside finished pay (owner decision, 1 Jan 2027)

Worker edits files only: never commit, push or deploy. You cannot reach the practice app.
Standing rules: the word "Odoo" never appears in any user-visible or audible string; technical
identifiers stay. Easy English; vi and id translations for every new or changed string. Bump the
module version.

## Owner decision
"Refuse it": when HR cancels or shortens an approved leave (`pb_timeoff` `models/leave_change.py`,
`leave_change_rules.py`; `preview_approved_change` / `save_approved_change`), any day that would be
REMOVED and that falls inside a period whose pay is finished for that employee must be refused —
even when the payslip carries no link to the leave request. Today it is refused only for locked
weeks/days and for finished payslip / pay run inputs that reference the leave id.

## Required behaviour
- A removed day is "in finished pay" when it lies within `date_from..date_to` of a payslip of that
  employee (same company) that is finished. Use the states this codebase treats as finished (look at
  the existing finished-pay check in this file and at `hr.payslip` / `hr.payslip.run` in
  `pb_hr_payroll_formula` / `om_hr_payroll`; draft, cancelled and rejected slips do not count).
  Handle the payroll modules not being installed (soft dependency, as the existing check does).
- Only removed days matter: shortening 2–4 Nov to 2–3 Nov checks 4 Nov only. Days kept are not checked.
- Preview and save share the same check; save re-checks on the server.
- Message, same style as the existing one: "Already used in finished pay: <friendly dates>. Ask payroll
  to review the pay first." Reuse the existing string if it fits so translations stay in step.
- The "Cancel leave" / "Change dates" buttons may still show; the refusal appears in the dialog with
  Save disabled, as for locked dates.
- Check performance: one search per request, not per day.

## Tests
Add server tests in `pb_timeoff/tests/test_leave_change.py`: finished payslip covering the removed
day with no link → refused on preview and on save, nothing changed; draft payslip → allowed; removed
day outside the payslip period → allowed; other employee's payslip → allowed. Keep the offline
tests passing.

## Report
Append to `docs/handovers/leavecancel/LEAVECANCEL_REPORT.md`: rule chosen for "finished", files,
version, tests, anything not done.
