# ATTREVIEW V4-A — report (whole days on a half-day kind; one lateness)

Built and tested locally in `gitlocal-attreview3-pay` on top of 4582f6ab7. Not committed, pushed or released.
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

## 2. Lateness after approved time off
Case: shift 08:00, morning off, afternoon starts 13:00, clock-in 13:20, saved result 20 minutes late, 1 hour deducted.
| Place | Showed | Source | Now |
|---|---|---|---|
| Clock pay figures (`clock.late_minutes`, `clock.deduction_hours`) | 20 min, 1 h | saved result | same |
| Weekly Close, late rows (`pb.time.pay._week`) | nothing | own sum from the shift start, skipped on any part-day leave | 20, expected 13:00, actual 13:20 |
| Confirmed minutes (`pb.time.late`), the employee's late page, the late-minutes pay item | nothing to confirm | the Close row | 20 |
| HR exception list (`_get_exceptions`) | nothing | shift start and the shift's own actual times | "Checked in 20 min after the approved time off ended." |
| "Late this week" % (`_late_pct_week`) | not counted | `compliance_status` | counted |
| Timesheets day sheet and grid, "to fix" counts, Insights | nothing | the exception list | follow the list (read in code, not opened on screen) |

- One reader, `pb.attendance.exception.engine._saved_lateness`, takes the figure from the saved result. The leave rule is
  not copied. The company's grace minutes still apply to the list and the Close, as before.
- Close, other part-day leave (afternoon off, 08:20 in): the saved 20 minutes now show too. Before: nothing.
- A saved result that does not know the leave yet is not shown in the Close; it never says 320.
- Night shift, leave until midnight, clock-in 00:20: the list said "No punch"; now 20 minutes late.
- Closed periods: a day closed before the leave was approved keeps its result and gains no row. On a locked day the Close
  adds no new row for afternoon or mid-day leave unless a decision already exists.
- Vietnamese added for the one new sentence (that module has no Indonesian file).

## 3. Found, not changed
1. **Decision for the owner.** On days under the attendance rules the exception list never shows ordinary lateness: 08:20
   without leave gives no row, because nothing fills the shift's own actual times. So the list now shows lateness after
   leave but not ordinary lateness. Reading the saved result for every day would be a small change, but it would add many
   "to fix" rows at once.
2. `pb_today` (`_lateness`), and My team which uses it, count from the shift start: 320 minutes in this case (from the
   code, not run). The day has no saved result yet at that moment, so it needs the rule itself.
3. The day sheet of Timesheets draws the late mark from the shift start (`time_review_day.py:462`), so 20 minutes after
   leave is drawn at 08:00–08:20. The number is right.
4. The Close still counts an approved afternoon arrangement (no leave) from the shift start. Same kind of fault; left alone
   because changing it would reopen decided minutes in locked weeks.
5. People without attendance rules have no saved result. Their Close still shows no lateness on a part-day leave day.

## 4. Checks
1. `py_compile`: OK.
2. 28 new tests in `test_whole_day_half_kind.py` (13) and `test_lateness_everywhere.py` (15). Against the old code:
   `13 failed, 2 error(s) of 28 tests`; against the new code all pass.
3. Full suite, fresh databases, command of the brief:
   - before (4582f6ab7): `1 failed, 1 error(s) of 408 tests`
   - after: `1 failed, 1 error(s) of 436 tests`
   - the same two: `TestAttendanceFlow` 07 and 08. `/pb_time_pay`: no failure before or after.
   - `/pb_time_hub,/pb_close` (they read the exception list): before and after `0 failed, 0 error(s) of 193 tests`
4. No "Odoo" in any added text a user can see.

Not checked: no browser walk, no server copy, no payslip computed from end to end. Test databases were dropped.
