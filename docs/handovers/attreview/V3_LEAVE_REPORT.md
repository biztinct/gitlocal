# ATTREVIEW V3-B — report (half day and hours in "On leave")

Built and checked locally in `gitlocal-attreview3-leave`. Not committed, pushed or released.

Scope changed after the first round: "On leave" is offered and accepted ONLY on days with no clock records.
Third round: six fixes after an independent check (section 7). **They add a column, `pb.team.day.review.leave_part`, so
the release must upgrade `pb_me_attendance_review`, and it must ship together with `pb_attendance_policy`.**

## 1. READ FIRST: leave on a clocked day stops that person's clock pay figures
`pb_attendance_policy/models/clock_payroll.py`: leave waiting -> `leave_pending` (363); approved leave on a day with
clock-ins -> `leave_worked`, "Time off on a day with clock-ins" (375-376); any blocker turns EVERY clock pay fact of that
person for the period into `conflict` with no value (453-455). Nothing was changed there (out of scope).

Reproduced twice, by calling `pb.clock.payroll.facts_many(employee, day, day, live=True)`, half-day kind set as paid:
- First round, copy of the demo: clocked 07:32-12:05 + afternoon leave. Waiting -> `leave_pending`; approved ->
  `leave_worked`; refused -> neither. (Approved / refused were set by SQL and rolled back.)
- Second round, throwaway database, a day with NO clock records, afternoon leave sent and approved the normal way:
  waiting -> `leave_pending`, no value; approved -> no blocker, paid days 0.5; then clock records 07:30-12:06 arrive and
  the day is saved in the review -> `leave_worked`, no value.

**Still open here; the owner has decided to fix the pay rule, in another folder.** The second case is the normal life of a real half day: leave for the afternoon,
then the morning's times are recorded. Refusing leave on clocked days does not prevent it. It can equally happen today
when an employee asks for a half day on their own page. Only a change to the pay rule (pay the worked part plus the leave
part) closes it. The screen itself points there: "You still need to check the rest of this day."

## 2. Does approved part-day leave change the day's own result?
No. `pb_attendance_policy/engine.py:10-60` works lateness (line 20), deduction and normal hours from the punches and
the shift only; neither it nor `work_rules_engine.py`, `models/policy.py` or `models/work_rules.py` reads `hr.leave`.
So someone on approved morning leave who arrives at 13:00 is still late from the shift start, with the late deduction.
The nearest existing thing is the separate "afternoon" work arrangement (`policy.py:379-386`,
`work_rules.py:499`), which moves the start but is not linked to leave. Two other places do read part-day leave:
HR's exception list, which hides the late / left-early line inside the leave
(`pb_attendance_flow/models/attendance_exception.py:220-232, 319-333`), and the pay facts in section 1.

## 3. Server (`review.py`)
- `_leave_kinds(emp, whole)` keeps hour kinds; `leave_options` gives each kind `unit` (day / half_day / hour) and, once
  per day, `times` = `shift` [from, to] and `fill` [from, to]; plus `whole`
  (whole day possible) and `partly` (the person already has leave for part of the day). `hours` is gone.
- `leave_preview` / `leave` take `part` (`full` default, `am`, `pm`, `hours`) + `hour_from` / `hour_to`. Checked in
  `_leave_ask`, then passed as `period_from/to` or `HH:MM` strings through `_leave_vals` and `_preview_leave_core`. No
  change was needed in `pb_ess_workforce`. New result keys: `unit`, `part`, `hours`, `waits`.
- A day with any clock record: not offered, and every part is refused with `has_clock`, as for a whole day before.
- A part-day step never decides where the day stands (`_steps`). Whether a step is part-day is written on the step when
  it is sent (`leave_part`), using `_pb_leave_covers`, the rule that lets approved leave clear a day. Hours over the
  whole shift therefore DO wait and clear the day; so do a morning and an afternoon together (`_leave_joined`).
- `detail` gains `leave_part`: a LIST, newest first (two part requests can be open on one day), of
  kind, part, hour_from/to, state (waiting / approved / refused / cancelled). History lines gain `part`.
- The balance on hour kinds is read in hours: the shared ledger gives days for every kind, which first showed
  "2 hours left" for a 16 hour balance.

## 4. Screen (`review.js`, `review.css`)
Whole day / Morning / Afternoon, or From / To boxes, under the kinds; summary, quiet line under the timeline
(above step 1 while the times are not shown), quick guide paragraph. Choices the brief did not spell out:
- The time boxes start with the planned shift. No kind is ever preselected.
- After a part-day send the panel stays on the same day, because it still needs its times checked.

## 5. Limits
- Night shifts: only hours before midnight can be sent (a leave request in hours covers one date).
- Midnight edges are stored one minute in (00:01 / 23:59): the leave record cannot hold 00:00 or 24:00. The day now
  clears, but the balance counts the stored time: 7.98 hours for an 8 hour shift.
- Hours that fall on two dates on the employee's own clock are refused (`other_zone`).
- Two hour requests that only together fill the shift do not clear the day; only morning + afternoon do.
- The queries of the review list are constant in the number of steps. The rest of the page was not measured.
- Hours are counted from the work calendar, so hours in the shift but outside the calendar are refused plainly.

## 6. Checks (third round)
1. `node --check` and `py_compile`: OK.
2. Fresh database, both modules: `pb_attendance_policy: 87 tests`, `pb_me_attendance_review: 65 tests`,
   `0 failed, 0 error(s) of 136 tests`. The first run had 1 failure, in the new query test's own fixture; corrected.
   Query test: `review list: 15 queries for 3 days, 15 for 23`.
   `tests/test_review.py` was edited in round one: one assertion said hour kinds are not offered.
3. Every inline handler exists; every server message key has English and Vietnamese text; no "Odoo" in added lines.
4. Chrome on a copy of the demo, as attendance manager. 1440 px, English: whole day, morning, afternoon, hours, both
   halves waiting together, clocked days (3) offer no leave, refusals (outside the shift, end before start, no approver,
   clock record arriving before the send, day changed in another window). 390 px: the hours panel in English and
   Vietnamese, refusals in Vietnamese, no sideways scroll. No console errors.
5. Not checked in Chrome: approving or refusing the leave, a midnight shift, another time zone, a deleted leave (tests
   only); the team manager's view (walked in round one only).

## 7. Third round: the six fixes
1. Midnight shifts: `_pb_leave_covers` lets hours miss a shift edge by one minute.
2. Time zone: hours picked on the shift's clock are converted to the employee's own clock before they are stored, so the
   instant is the same; the screen shows the times picked (`_leave_own_clock`).
3. Deleted leave: the step itself remembers it was part-day; a cleared day stays cleared, the line says cancelled.
4. Speed: no lookup per step; one search for all part-day days.
5. Morning + afternoon: `_pb_leave_covers` now takes ALL the day's requests, not one. **The signature changed**
   (`leaves, row`), with its one call in `_pb_excused_dates`: take care when merging the other work on that file.
6. After a refused send the panel reads the day again, keeps what was picked if leave is still possible, and shows why.
