# ATTREVIEW V5-B — two leave faults

Worker brief. You build and test; you do NOT commit, push, deploy, or start agents. Report in ≤400 words.
Worktree: `/Users/adity/Documents/GitHub/gitlocal-attreview5-leave` (branch `attreview-v5-leave`).
Background: `V3_PAY_BRIEF.md`, `V3_PAY_REPORT.md`, `V4_PAY_REPORT.md`, `V3_REPORT.md` in this folder.

## Fault 1 — leave kind says "Not counted", then refuses with "no days left"
Screen `/my/team/attendance`, a day with no clock records → "On leave". Seen on a live site: the kind
"Extra Hours" (counted in hours) shows the sub-label "Not counted" on its card, but choosing it shows
"<name> has no days left of this kind. Choose another kind."
Code: `pb_me_attendance_review/review.py` `_leave_options` (`card`: `counted = requires_allocation`),
`_leave_run` / `_leave_plain` / `_no_days`; `static/src/review.js` `leaveKinds`, `said()` table (`no_days`).
Find why the preview refuses a kind the card calls not counted (likely the kind is an overtime/extra-hours
kind whose balance comes from somewhere other than allocations, or `_leave_plain` maps another refusal to
`no_days`). Fix so card and preview agree: the card shows the true balance in the kind's unit and is disabled
when nothing is left, and any refusal speaks in the kind's unit ("no hours left" for hour kinds). Reproduce on
the local demo first (make such a kind on your copy if none exists) and add a test.

## Fault 2 — hourly leave that starts after the shift start
`pb_attendance_policy/models/policy.py` (`_pb_leave_windows`, `_pb_leave_end`, `_pb_counted_from`,
`_policy_calculate` ~line 566–600, `_pb_leave_start_now`), `work_rules.py`, `clock_payroll.py`,
`pb_time_pay/models/time_pay.py` (`_saved_late`, `_leave_fits`).
Today lateness moves to the end of approved leave only when the leave covers the START of the shift.
Shift 08:00, approved leave 09:00–11:00, first clock-in 11:10 → lateness is counted 08:00→11:10 (190 min),
so leave hours are punished as late.
Rule to build (owner's earlier decision "count lateness from the end of the leave", applied generally):
**approved leave time is never late time.** Late minutes = time from the shift start to the first clock-in,
minus the approved-leave time (and breaks, as today) inside that span. Example above → 60 + 10 = 70 min.
Clock-in 08:50 with the same leave → 50 min. Clock-in 08:00, out 09:00, back 11:10 → today's behaviour for
mid-day gaps stays as it is (do not invent a new mid-day lateness rule); say in the report what happens.
Early leaving mirrors it only if the present code already does so for leave at the end of the shift; otherwise
leave it and report.
Must hold:
- People with no part-day leave: every stored result, pay fact and `signature()` unchanged (prove on the demo
  copy: all people, all days — the V3 check compared 3,584 days / 450 fact sets).
- Leave covering the shift start: results unchanged from today.
- Closed days / approved weeks never change silently: keep the existing "Leave changed after this day was
  closed" stop and the sealed saved value path; extend the stored proof if the new rule needs more than
  `leave_start` (keep old stored results readable).
- Weekly Close (`pb_time_pay`) late minutes still equal the day's result, with no new rows on approved weeks
  (checks that failed before: approved weeks gaining rows; a refused leave being trusted; leave starting after
  the shift start counted as lateness in Close). Payslip input LATEMIN counted once.
- Night shifts over midnight, time zones, two leaves in one day, leave + approved afternoon.
Bump manifest versions of every module you change (pb_attendance_policy 19.0.1.7.0 → 19.0.1.8.0;
pb_time_pay only if changed; pb_me_attendance_review: do NOT bump — the other worker does; tell me if you
changed it so I bump keys once). Add `.po` lines (vi_VN, id_ID) for any new message.

## Bounds
- In `pb_me_attendance_review` touch only `_leave_*` in `review.py`, `leaveKinds`/`said` in `review.js` and
  tests. Another worker is changing `sheet.py` and the loading code in `review.js`.
- White-label rule: the word "Odoo" must never appear in any user-visible string. Very easy English.
- No passwords, customer names or customer data in code, tests or the report. Demo names only.

## Test set-up (local only, never the server)
- `/Users/adity/odoo19`, `./venv/bin/python odoo/odoo-bin -c odoo-local.conf --addons-path=/Users/adity/odoo19/odoo/addons,/Users/adity/odoo19/odoo/odoo/addons,/Users/adity/Documents/GitHub/gitlocal-attreview5-leave`, your own port (8172).
- Demo DB `attreview_demo`: NEVER modify; copy with `createdb -T`. Name every DB `attreview5b_*`; drop them and
  stop your server at the end. Scratch folder (yours only):
  `/private/tmp/claude-502/s/599099632960/scratchpad/v5leave`

## Measure of done
Tests added for both faults and run on a fresh DB (counts; `TestAttendanceFlow` 07/08 fail on base, ignore);
the unchanged-for-everyone-else proof; a Chrome check of fault 1 at 1440 and 390 px (card label, disabled
state, message), screenshots removed; report with real results, what was not checked, anything left.
