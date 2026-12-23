# ATTREVIEW V3-D — report (part-day leave in pay and lateness)

Round 3, after the second independent check. Built and tested locally in `gitlocal-attreview3-pay`, on top of 6790fc68f.
Not committed, pushed or released. Brief: `V3_PAY_BRIEF.md`.

## 1. How it works now
**Pay facts (`clock_payroll.py`)**
- Part-day approved leave on a worked day pays `share * fraction`: 0.5 for a half day, `number_of_hours / planned` for hours.
- Room for leave (decision B): `1 - (normal hours + deduction hours + late working hours) / planned`, never below 0. Breaks
  and paid grace are not late hours. Two requests on one day share the room; the better paid one is counted first.
- A whole day off plus clock records keeps the `leave_worked` blocker, also for a whole day on a half-day kind and for the
  whole days inside a longer request. The test is made on the shift's clock.
- New blocker `leave_closed`, "Leave changed after this day was closed": the day is closed and the leave start saved in its
  result is not the one approved leave gives now. An open day in that state is `stale` and is calculated again.
- New blocker `leave_hours`, "Leave hours do not match the work calendar. Check this leave": hours leave on a worked day whose
  counted hours are 0, or more than 2 minutes shorter than its from-to time without the shift's breaks. No share is guessed.
- New blocker `leave_outside`, "Leave is outside the shift worked. Check the shift for this day": part-day leave that does
  not touch the normal hours of any shift worked that day. The normal hours are used because an automatic match stretches
  the end of the shift to the last clock-out.
- `signature()` gains `leave_parts` for approved part-day leave on a day with clock hours. Public holidays are left out, so
  a worked holiday keeps its fingerprint while its figures are the same.

**Lateness (`policy.py`, `work_rules.py`; `engine.py` untouched)**
- Leave hours are read on the clock of the attendance rules, not of the person. 24:00 means the next midnight.
- A half day must overlap the shift before it can move the start.
- The start handed to the engine is `min(leave end, max(shift start, first clock-in))`. Coming in early is not late.
- Public holiday (company calendar): leave does not move the start. Pay and the leave module do not count leave on such a
  day either. Reason: a worked holiday with decided overtime cannot be calculated again ("Overtime for this day has already
  been entered or submitted"). With a moved start it stayed on "Shift changed since it was worked out" for good, although
  the old code had figures. Now result, figures and fingerprint stay as they were.
- `leave_start` is saved only when leave moves the start, so other saved results do not change.
- Automatic match: the old choice is made first, unchanged. The planned shift replaces it only when there is approved
  part-day leave over its start and it fits both arrival and finish at least as well, or when the old code found nothing.

**Recalculation (new `leave_recalculation.py`)**
- A decision on part-day leave marks the open days for the routine check (34 days) or the durable queue (older).
- It runs in a savepoint; a failure is logged and the leave decision goes through. Closed days are skipped, so an old
  closed day gains no "Needs review" row.

## 2. The check's list
| Item | Result | Test in `test_part_day_leave.py` |
|---|---|---|
| 1 closed day keeps result, new blocker | done | `test_p`, `p2`, `p3`, `p4`, `test_closed_day_stays_as_it_was`, `test_approved_week_keeps_its_stamp` |
| 2 matching never worse | done | the four `test_match_*` tests |
| 3 hook never blocks | done | `test_a_failure_here_never_blocks_a_leave_decision`, `test_an_approver_without_attendance_rights_can_approve` |
| 4 until 24:00 | done | `test_leave_until_midnight_ends_at_midnight` |
| 5 the shift's clock | done | `test_leave_hours_are_read_in_the_rules_zone`, `test_half_day_is_read_on_the_shifts_clock`, `test_q`, `q2` |
| 6 morning leave, evening or night shift | lateness done; pay now stops (`leave_outside`) | `test_morning_leave_does_not_touch_an_evening_or_night_shift`, `test_r` |
| 7 worked-holiday fingerprint | done | `test_s_worked_holiday_keeps_its_fingerprint` |
| 8 no new review row | done | `test_old_closed_day_gains_no_review_row` |
| B room for leave | done | `test_t`, `t2`, `t3`, `t4`, `test_c`, `test_d2` |
| A whole day off on a half-day kind | not changed, see 4.1 | |

Second check:
| Item | Test | Without the fix (measured) | Now |
|---|---|---|---|
| 1 evening 14-20 worked, leave 20-22, 0 counted hours | `test_u` | `paid_days 0.733333` | `leave_hours` |
| 1 night 00-06 worked, leave 22-24, 0 counted hours | `test_u2` | `paid_days 0.714286` | `leave_hours` |
| 1 leave 16-18, 1 of 2 hours counted | `test_u4` | `paid_days 1.0` | `leave_hours` |
| 1 same evening, calendar 14-22 | `test_u3` | | 0.733333 + 0.266667 = 1.0 |
| 1 break inside the leave; 2 and 3 minutes over | `test_u5` | | 0.75; 1.0 and `leave_hours` |
| 2 matched to the evening shift, then morning leave approved | `test_v` | `paid_days 0.9` | `leave_outside`; approved first 1.0 |
| 2 leave 08-10, shift 14-22 | `test_v2` | `paid_days 1.0` | `leave_outside` |
| 3 worked holiday, decided overtime, morning leave | `test_w` | `stale` | same figures: overtime 6.666667, late 20 |
| 3 worked holiday, overtime open, later clock-out | `test_w2` | | overtime 5.666667, then 6.666667 |

Matching was also compared, old code against new, over 293 cases in a scratch test: 35 without leave, all identical. With
leave, every difference was the planned shift.

Examples under B (8 h day): in 08:20, out 17:00, afternoon leave = 0.833. In 08:20, out 12:00, afternoon leave =
0.333 + 0.5 = 0.833. Planned 14-22, morning leave, in at 18:30: late 270 minutes, no pay figure until HR decides.

## 3. Could not be made to hold
1. A day already matched to another shift BEFORE the leave was approved stays on that shift, because the planned shift is
   not stored. It now stops with `leave_outside` when the leave does not touch that shift. If it does touch it, the day is
   paid on that shift. HR can choose the shift in Review roster.
2. The opt-in route that pays from the timesheet hours (`pb_hr_payroll_formula/application_payroll_source.py`) never read
   `leave_worked` and does not read any of these blockers. Old gap, found by the checker, unchanged, not in scope.
3. Counted hours come from the leave module. People on evening or night shifts whose work calendar holds only day hours will
   get `leave_hours` for every hours leave there until their calendar fits. The same when the calendar's break is longer
   than the shift's break and the leave holds the whole break. On a day NOT worked such leave still pays the counted
   hours, also 0, as before.
4. `day_evidence._pb_leave_covers` (excused days) still uses the stored moments. That file was not to be edited here.

## 4. Found, not changed
1. **Whole day off on a half-day kind, day not worked, pays 0.5 instead of 1** (decision A). Measured: `paid_days 0.5`, and
   1.0 on a day kind. A longer request on such a kind is underpaid for every whole day in it.
2. Half days on a shift without one clear break follow the current work calendar. A later calendar change can therefore
   mark a closed day as changed.
3. Hours leave that begins after the shift start does not move the start.
4. A half day is always 0.5, also when the two halves are not equal.
5. `pb_time_pay` and `attendance_exception.py` ignore lateness on a part-day leave day.
6. The review page does not say that lateness counts from the end of the leave.
7. On a worked public holiday lateness still counts from the start of the shift, also with approved morning leave (see 1).
   If the owner wants the leave to count there, decided overtime must first be reopened.
8. A normal day whose overtime was decided before the leave was approved cannot be calculated again. It stays on "Shift
   changed since it was worked out" until HR reviews the overtime. The old code blocked such a day too.
9. Corrected days older than 34 days, and old days in a company without work rules, need HR.

## 5. After release
Open days of the last 35 days with morning leave are updated by the routine check, up to 200 rows every 15 minutes. Until
then their pay facts say "Shift changed since it was worked out". Closed days with leave over the start show the new
blocker until the week is reopened and calculated again.

## 6. Checks
1. `py_compile`: OK. `test_engine_standalone.py`: 13 tests, OK.
2. Full suite, fresh databases, `-i pb_attendance_policy,pb_timeoff,pb_me_attendance_review,pb_attendance_flow
   --test-tags /pb_attendance_policy,/pb_me_attendance_review,/pb_attendance_flow`:
   - before (clean copy of 6790fc68f): `1 failed, 1 error(s) of 233 tests`
   - after round 2: `1 failed, 1 error(s) of 298 tests`
   - after round 3: `1 failed, 1 error(s) of 307 tests`
   - The same two each time: `TestAttendanceFlow.test_07_young_worker_correction_refused` (`KeyError: 'pb.young.worker'`)
     and `test_08_import_validate_and_commit` (`3 != 2`).
   - With the two new blockers and the holiday rule switched off in a scratch copy, the pay tests give `9 failed, 0 error(s)
     of 38 tests`, with the figures in the table above.
   - Round 2 was also run on a copy of `gitlocal-attreview2` at 3159c20d0: same two only, 332 tests. Round 3 was not.
3. Vietnamese and Indonesian translations added for the four new messages. No "Odoo" in any text a user can see.

Not checked: no browser walk, no server copy, no real client data, no payslip computed end to end with part-day leave (the
figures were read from `facts_many`). The test databases were dropped.
