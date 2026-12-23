# ATTREVIEW V4-A — report (whole days on a half-day kind; lateness in the weekly Close)

Built and tested locally in `gitlocal-attreview3-pay` on top of 4582f6ab7. Part 1 is committed. Part 2 was rewritten after the
independent check (Close only; `pb_attendance_flow` is not touched) and is not committed. Nothing is pushed or released.
Brief: `V4_PAY_BRIEF.md`.

## 1. Half-day pay fault (`pb_attendance_policy/models/clock_payroll.py`)
- New `_half_day_share(leave, day)`: 0.5 on a first day starting `pm` and on a last day ending `am`, else 1.0. A one-day
  `pm` → `am` row gives 0.5. The facts loop uses it for days not worked and for part-day leave on a worked day. The
  whole-day clash test is unchanged (`_pb_whole_day_leave` → `_pb_leave_covers`).
- `signature()` gains `half_day_shares`, only for approved requests with a whole day that is in the period, due (published
  shift or working week) and not a public holiday. Weekend days inside a Friday–Monday request do not flag a payslip.

Shift 08:00–17:00, day not worked:
| Request on a half-day kind | Before | Now |
|---|---|---|
| am → pm, paid / unpaid | 0.5 / 0 | 1.0 / 0 |
| am/am, pm/pm, or one-day pm → am | 0.5 | 0.5 |
| three days pm → am | 1.5 | 0.5 + 1 + 0.5 = 2.0 |
| three days am → pm | 1.5 | 3.0 |
| morning worked, then away pm → am two days later | paid days 2.0 | 2.5 |
| am → pm with clock records | `leave_worked` | `leave_worked` |

Places that read `request_unit_half` or hard-code 0.5 for a half day:
| Place | Verdict |
|---|---|
| `clock_payroll.py` leave loop | the fault, fixed (the only hard-coded pay share) |
| `day_evidence.py`, `policy.py`, `leave_recalculation.py` | read the periods, right |
| `attendance_exception._leave_partial_days` | right; a one-day pm → am row counts as a whole day off |
| `attendance_day_actions.py:581` (balance needed) | reads the part chosen on screen, right |
| `pb_timeoff`: `timeoff_request.py:331`, `hr_leave_approval.py:341`, `leave_sent_back.py`, `leave_calendar_mine.py` | read the periods or the day count, right |
| `application_payroll_source.py` | pays from the leave's own hours, no 0.5, right |
| `pb_time_pay` | none |
| **`pb_time_hub/models/time_review_day.py:324`** | display only: a whole day on a half-day kind is called "part of the day". Not pay and not a 0.5, so reported, not changed. One-line fix: ask `_leave_partial_days(lv)` for that day |

## 2. Lateness after approved time off, in the weekly Close (`pb_time_pay`)
Owner decision 23 Dec: HR's exception list and the "late this week" % stay as they are. Only the Close changes, and only
when approved time off MOVED THE START of the day: the end of the leave (`leave_start`) is set in the saved result and is
the same as the leave approved now gives. Every other day is as on 4582f6ab7.

Shift 08:00–17:00, result saved by the attendance rules, week open:
| Day | Close before | Close now |
|---|---|---|
| Morning off, in 13:20 | nothing | 20 min, expected 13:00, actual 13:20 |
| Morning off, in within the minutes allowed | nothing | nothing |
| Morning off, week waiting for approval or approved, or day locked | nothing | nothing |
| Leave 09:00–12:00 or 08:05–12:00, in 13:00; leave 10:00–12:00, in 13:20 | nothing | nothing |
| Leave 08:00–09:00 and 10:00–12:00, in 13:00 | nothing | nothing |
| Afternoon off, in 08:20 | nothing | nothing (kept as before on purpose) |
| No leave, in 08:20 | 20 min | 20 min (same row) |
| Leave refused, cancelled or changed after the calculation | as before | as before, until the day is recalculated |
| Whole day off taken in hours, or a payroll public holiday | nothing | nothing |

- **Which result counts.** `_saved_late` reads the figure from the saved result; it is not worked out again. `_leave_fits`
  says no when the leave does not move the start, when the saved `leave_start` is another one, and when more approved time
  off lies between the moment the person was due and the clock-in (two leaves on one day: the saved 240 minutes would
  contain approved time off).
- **Closed weeks.** `_closed_shifts` leaves out weeks that are waiting or approved, and locked days.
- **Decided minutes stay.** New stored field `pb.time.late.from_day_result` marks minutes decided from such a row while the
  week was open. Without it the row would turn into "changed, 0" once the week is approved, and pay would lose the minutes.
  **The release needs an upgrade of `pb_time_pay`** (new column; the manifest version is not changed here).
- **Queries.** 1 to 10 part-leave days: 33 queries each time. To get there the calendar hours are memoised for the length of
  one call (`ResourceCalendarAttendance._read_group`; a caller cannot switch it on).

Good to know:
- Minutes after a morning off that nobody decided before the week goes for approval leave the Close at that point.
- **Old behaviour, left as it is:** minutes confirmed BEFORE a part-day leave was approved show as 0, "changed", and pressing
  Confirm again removes them. This change does not make it more likely: afternoon leave gives the same row on the old and
  the new Close (tested on both). After a morning off in an open week the row now offers the right minutes instead of 0,
  and minutes confirmed from that row stay.

## 3. Found, not changed
1. `pb_today` (`_lateness`), and My team which uses it, count from the shift start: 320 minutes for morning off, in 13:20
   (from the code, not run).
2. The day sheet of Timesheets draws the late mark from the shift start (`time_review_day.py:462`).
3. The Close still counts an approved afternoon arrangement (no leave) from the shift start.
4. People without attendance rules have no saved result. Their Close still shows no lateness on a part-day leave day.
5. An afternoon off still hides a late morning: 08:20 shows 20 minutes without leave and nothing with it. Left on purpose.

## 4. Checks
1. `py_compile`: OK.
2. Tests: `test_whole_day_half_kind.py` (13, part 1) and `test_close_after_leave.py` (20, part 2). The 20 on the old Close:
   `11 failed, 2 error(s) of 20 tests`. The tests that pass on both are the ones that must equal the old Close, among them
   the leave that starts after the shift start, the afternoon off and the minutes confirmed before the leave.
3. Old against new on a copy of the demo database, weeks of 16 Nov to 21 Dec 2026, 150 people, minutes allowed 15 and 0;
   late rows, overtime suggestions, totals and the whole Close board written to a file:
   - as it is: 2,600,292 bytes each, `diff | wc -l` = 0
   - with 12 half-day leaves added (4 mornings, 8 afternoons; 6 in approved weeks): no difference at all. The 4 mornings
     have 0 saved minutes late, so no row is right.
4. Full suite, fresh databases, the five modules installed and tested (`pb_attendance_policy`, `pb_timeoff`,
   `pb_me_attendance_review`, `pb_attendance_flow`, `pb_time_pay`):
   - before (4582f6ab7): `2 failed, 12 error(s) of 696 tests`
   - after: `2 failed, 12 error(s) of 729 tests` (33 more, all new, all pass)
   - the same 14 fail before and after: `TestAttendanceFlow` 07 and 08, and 12 in `pb_timeoff` (`TestHolidayJourney` 1,
     `TestLeaveRules` 6, `TestTimeoff2P5` 1, `TestWf2p6cSentBack` 4). The messages shown are about the test database: no
     Vietnamese installed, no calendar for the United States, a field right on `hr.leave`, the "OdooBot" name.
5. No "Odoo" in any added text a user can see. The one new label is not placed on a screen.

Not checked: no browser walk, no server copy, no payslip computed from end to end.
