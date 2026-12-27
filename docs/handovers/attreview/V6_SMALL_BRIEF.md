# ATTREVIEW V6-B — three small items

Worker brief. You build and test; you do NOT commit, push, deploy, ssh, or start agents. Report ≤400 words,
also saved as `V6_SMALL_REPORT.md` in this folder.
Worktree `/Users/adity/Documents/GitHub/gitlocal-attreview6-small` (branch `attreview-v6-small`).
Read first: `V5_LEAVE_BRIEF.md`, `V5_LEAVE_REPORT.md`, `V3_REPORT.md` (section V5), `V3_PAY_REPORT.md`.

## Item 1 — employee's own leave page words extra-hours kinds in days
V5 fixed this on the manager's attendance review screen (`pb_me_attendance_review/review.py` `_leave_options`,
`_leave_plain`, `_no_days`; `review.js` `leaveKinds`): a leave kind with no yearly allowance that is limited by
extra hours worked showed "Not counted" and refused with "no days left". The employee's own time-off request
page (`pb_ess_workforce`, with `pb_timeoff`) has the same fault. Reproduce, then make card/balance and every
refusal agree and speak in the kind's unit (hours), en/vi/id. Reuse the V5 helper rather than copying it.

## Item 2 — other screens still count lateness from the shift start on a leave day
Since V3/V5 the day's stored result follows the rule "approved leave time is never late time"
(`leave_start`, `leave_times` in the stored calculation; `policy.py` `_pb_leave_now`, `_pb_leave_saved`).
The employee's Today page, the manager's My team page and the Timesheets late mark (and the attendance review
day sheet if it differs) still show lateness from the shift start on such days. Find every screen that shows
"late" or late minutes for a day (portal and back office), list them in the report, and make each read the
same figure as the day's result when one exists and is valid; when there is no result yet (person has not
clocked out, live "late so far" marks), apply the same rule live: no late mark while inside approved leave,
and late time counted without the approved leave before the clock-in. Days without part-day leave must show
exactly what they show today (prove by comparing page data old vs new on seeded data).

## Item 3 — Weekly Close: leave approved after the week is approved
`pb_time_pay/models/late_entry.py` (zero-minutes branch of the decide method, ~line 131) and `time_pay.py`.
Today: late minutes confirmed (say 20), week approved, then a leave for that morning is approved. The Close
shows the row as 0 "Changed" and counts it open; pressing Confirm DELETES the confirmed 20 even though the
week is approved. Wanted: an approved/closed week never changes and never looks open because of later leave.
The stored row stays as decided, is shown as decided (not "Changed", not counted as open), and no button can
delete or alter it while the week is approved; if the week is reopened, today's "asked once more" behaviour
applies. Check the same for locked days. Payslip input LATEMIN stays what was confirmed, counted once.
Prove: approved weeks row-identical old vs new on seeded data; open weeks unchanged.

## Bounds
- Do not edit `pb_me_attendance_review/sheet.py`, `day_changes.py`, `pb_attendance_policy/models/day_evidence.py`
  or the loading code in `review.js` (another worker is there). No change to pay facts, `signature()`, the
  engine, or stored calculations.
- White-label rule: the word "Odoo" must never appear in any user-visible string. Very easy English; new
  strings in en/vi/id (`.po` or the file's `t(en, vi, id)` style). No passwords, customer names or data.
- Bump the manifest version of every module you change, and cache keys of changed portal scripts/styles.
  Tell me every module touched.

## Test set-up (local only)
`/Users/adity/odoo19`, `./venv/bin/python odoo/odoo-bin -c odoo-local.conf --addons-path=/Users/adity/odoo19/odoo/addons,/Users/adity/odoo19/odoo/odoo/addons,/Users/adity/Documents/GitHub/gitlocal-attreview6-small`,
port 8182. Seed your own demo data (demo names only). Databases named `attreview6b_*` only; drop them and stop
servers at the end. Scratch folder (yours only): `/private/tmp/claude-502/s/599099632960/scratchpad/v6small`.
Prefix long runs with `caffeinate -i`.

## Measure of done
Tests for each item, run on a fresh database with counts (known base failures: `TestAttendanceFlow` 07/08,
`TestPortalReview.test_unplanned_day_review_and_scope`, `TestDayActions.test_17`, `TimesheetPacketCase.test_s02`);
the old-vs-new proofs; Chrome at 1440 and 390 px for each changed screen (screenshots removed); report with
real results, the list of screens found in item 2, what was not checked, anything left.
