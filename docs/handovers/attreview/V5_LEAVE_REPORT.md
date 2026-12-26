# ATTREVIEW V5-B — report (two leave faults)

Branch `attreview-v5-leave`, nothing committed. Made-up people only.

## Fault 1 — "Not counted" card, then "no days left"
**Cause.** The kind has no allowance, but its use is limited by the extra hours the person has worked. The card
only looked at the allowance; the leave rules then refused ("not enough extra hours") and `_leave_plain` turned
that into `no_days`.

**Now.** The card shows the real balance in hours and is disabled at nothing left. New codes `no_hours` and
`not_enough_hours` (en, vi, id).

| Person | Before | After |
|---|---|---|
| 0 h extra, asks 08–10 | card "Not counted", then "no days left" | card "No hours left", disabled; refusal "no hours left" |
| 5 h extra, asks 08–10 | "no days left" | card "5 hours left", accepted, "3 hours left after this" |
| 5 h extra, asks 08–16 | "no days left" | "not enough hours" |

## Fault 2 — approved leave is never late time
Shift from 08:00, leave 09:00–11:00:

| Clock times | Late before | Late now |
|---|---|---|
| in 11:10 | 190 | 70 |
| in 08:50 | 50 | 50 |
| in 08:00, out 09:00, back 11:10 | 0 | 0 |

- The third row is unchanged: only the first and last clock times count, so the whole shift counts as worked and
  the leave adds no pay.
- Early leaving: the code has no early-leave lateness, only fewer hours. Not changed.
- A break that follows straight on from the leave goes with it (as `_pb_leave_end` already did). Other breaks as before.
- The saved result gains `leave_times`, only when there is such leave. Old results stay readable; the sealed value
  for closed days now carries both values.
- Night shifts: hours leave asked for on the next date (after midnight) now takes time off the lateness of the
  shift that began the evening before. Its **pay** is still handled on the next date, as before.
- Weekly Close reads the same minutes: 70 for the first row (expected 08:00, actual 11:10).

## Versions
- `pb_attendance_policy` 19.0.1.8.0 and `pb_time_pay` 19.0.1.2.2. **Release together**: Close calls the new helpers.
- `pb_me_attendance_review` **changed (py, js, po), version not bumped**: orchestrator bumps version and cache keys.

## Measured results
**Everyone else unchanged.** Old code against new code on copies of a local demo database: 151 people, 4,866 shifts,
6,040 pay fact sets, 3,020 signatures, 16 Close weeks, and the routine recalculation of every day.

| Run | Result |
|---|---|
| Data as it is | output files byte-identical |
| 444 approved leaves added over the shift start | 0 differences |
| 444 approved leaves added from 1 h to 3 h after the start | 123 days differ, all with leave before the first clock-in. Late minutes fell by exactly the leave minutes on all 123; nothing else in those results changed. 442 fact sets differ, all for those people and dates: they ask for a recheck (`stale`) because the saved result is older. Signatures and Close weeks: 0 differences |

On those 123 days the deduction hours stayed the same: the late time left was still 60 minutes or more, so the
same deduction band applied. The band is chosen from the reduced late time.

**Tests**, fresh databases, five modules: old code 446 tests, new code 489; both `2 failed, 1 error`. The same three
each time: `TestAttendanceFlow` 07 and 08, and `TestPortalReview.test_unplanned_day_review_and_scope` (depends on
today's date; fails on old code too). All 43 new tests pass. Engine tests outside the server: 14 pass.
Close: 33 queries for 1 to 10 leave days, as before.

**Chrome, fault 1**, English, 1440 and 390 px: card label, disabled state, message and disabled Send button right;
no sideways scrolling; contrast 5.2:1 or better. One console error: the local copy has no favicon.
Screenshots, test databases, scratch files and server removed.

## Differences from the brief
- `attreview_demo` no longer exists on this computer. I copied `hv_seeded` (read only) and added 144 made-up people
  and 4,320 shifts to my copy, so the numbers do not compare with V3's.
- The browser server ran on port 8173, because the tests held 8172.

## Not checked
- Server copy, real client data, a payslip from start to end.
- Vietnamese and Indonesian in the browser (wording only read from the server's answers).
- Fault 2 in a browser.

## After release
- Open days with such leave say "Shift changed since it was worked out" until rechecked. Closed days say "Leave
  changed after this day was closed" and keep their result. Days with decided overtime need HR.

## Left, not changed
- ~~Close shows no row for a clock-in before the leave~~: fixed in Round 2.
- The employee's own leave page (`pb_ess_workforce`) has the same extra-hours fault.
- Today, My team and the Timesheets late mark still count from the shift start.
- A day-unit kind paid from extra hours shows its balance in hours. A kind that may go below zero is still disabled at 0.

## Round 2
**1. Close equals the day's result.** `_saved_late` / `_leave_fits` now use the saved result on every day with approved
part-day leave, when it agrees with the live leave. Otherwise as before. Clock-in 08:59 → 59, 09:01 → 60.

Late minutes confirmed *before* the leave was approved are asked for once more, even when the minutes are the same
("Changed since decided"). Without this the row would fall to 0 once the week is approved. A "was 59" label that
repeats the same number is hidden (`time_pay_close.xml`).

**2. Signature.** `facts_many` and `signature()` share `_leave_misfit`. The stop (`stale` / `leave_closed`) is part of the
signature only while there is one. This also covers leave moved to other hours of the same length.

**Proof**, old code against new, copies of one database: 151 people, 868 part-day leaves (506 approved, the rest
waiting, refused or cancelled), 478 of 955 person-weeks approved, 777 decisions.

| Check | Result |
|---|---|
| Approved weeks, 1,112 Close rows | identical, before and after the routine recalculation |
| Open weeks | 0 rows lost, 0 minutes changed, 50 gained, all with the clock-in before approved leave; 18 rows differ only in `from_day_result` |
| Open weeks after recalculation | 32 more gained (leave before the clock-in, Round 1) |
| Open days with approved part-day leave = day's result | 205 of 205 (old code 141) |
| Signatures, 37 people without part-day leave | 629 of 629 identical |
| Other signatures | 128 of 1,938 changed, each with a leave stop |

**Tests:** 497 on a fresh database, `2 failed, 1 error`: the same three as before. Engine tests outside the server: 15 pass,
with seconds on the 30-minute band edge.

**Versions:** already bumped, not bumped again.

**Not checked:** browser (the Close label), server copy, real client data, a payslip from start to end.
