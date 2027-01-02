# TIMESHEETS redesign — build plan (draft for owner approval, 18 Dec 2026)

Mock-up: `docs/design/timesheets-redesign-poc.html`. Owner decisions and code facts: `RUNLOG.md` in this folder.
Owner chose: plan now; Exceptions fixed on the row comes first. Nothing is built until the owner approves this plan.

## Verified facts the stages rest on (file:line, from the 18 Dec traces)

- Exceptions tab = `PbAttendanceFlow` (`pb_attendance_flow/static/src/js/pb_attendance_flow.js`), feed `pb.attendance.exception.engine._get_exceptions` (`models/attendance_exception.py`), cockpit RPCs in `models/attendance_cockpit.py` (`create_correction` ~:524, `save_correction`, `correction_action`, `get_day_punches` ~:478, `_is_officer` :18-21, `_MAX_COHORT` 400 :23).
- Rows carry employee, date, kind, shift_id, shift_code, detail, minutes only: no shift start/end, department, known punch time or attendance id (`attendance_exception.py` ~:183-195).
- `hr.attendance.correction`: own state machine plus generic engine (`attendance_correction_approval.py` :35, ~:108, default route = filer's manager when minutes >= 15). Own-approval refusal: `attendance_correction.py:162-165` and `biz_approval_workflow/models/engine.py:718-722`. `adjust` needs a target punch (`:193-210`); `missing_checkout` rows must look the open punch up. Locked days raise at submit/apply (`pb_close/models/attendance_correction.py`): batch needs a savepoint per row (precedent `pb_close/models/close.py` ~:790).
- Leave on behalf: `pb.timeoff.apply_on_behalf` (`pb_timeoff/models/pb_timeoff.py:819`), gate `_require_officer` (:59); balances `get_apply_kinds` (`timeoff_request.py:417`); preview `preview_request` (:497); half day only for `request_unit == 'half_day'`; created at `confirm` on the leave route.
- Missing punch disappears when the published `hr.shift.planning` row is cancelled (`shift_planning.py:109`), or on validated whole-day leave, trip day, pre-contract day. Waiver model: `pb.close.review` via `review_flag` (`pb_close/models/close.py:739`, groups `close_review.py:40-43`). No "absent" record exists; absence for pay = shift without punch (`pb_attendance_policy/models/clock_payroll.py:400`, blocker :72/:406).
- No HR-to-employee nudge and no employee screen to answer one exists.
- Tests: `pb_attendance_flow/tests` (36). Lesson: `pb_time_hub/learn_manifest.py:161-185` (en, vi). i18n: `vi_VN.po`.
- Timeline + Hours grid = `TimeReview` (`pb_time_hub`), `pb.time.review` `get_period`/`get_day`/`export_period`; raw timestamps `time_review.py:197-200`; zone `Week._emp_tz` (`pb_hr_workforce/models/attendance_weekentry.py:67-79`) vs day bucketing `_pb_local_day` (`hr_attendance.py:47-48`).

## Stages

| # | Stage | Main modules | Tier | Worker |
|---|---|---|---|---|
| 1 | Exceptions: fix times on the row (picker, Save times, Use shift times, ticked rows, Undo, Edited mark; HR/payroll apply at once, manager waits for HR) | pb_attendance_flow, biz_approval_workflow (conflict rule), pb_time_hub lesson | risky (approval rule) | Opus 5.5 high; approval-rule diff read by orchestrator |
| 2 | Exceptions: Convert to leave, Mark as day off, Mark as absent (row + ticked rows) | pb_attendance_flow, pb_timeoff, pb_hr_workforce, pb_close | risky | Opus 5.5 high |
| 3 | Day view and clock times: day sheet, tiles, one-person sheet, 07:30 AM everywhere, one time-zone rule | pb_time_hub, pb_hr_workforce | normal | Sonnet 5.5 medium (UI), Opus check |
| 4 | Hours grid: buttons, Overall cell, clock in/out, 8.5 / 8 h 30 min switch, easier names on every Timesheets screen and in Excel, Excel follows the screen | pb_time_hub, pb_hr_workforce (ot desk labels), pb_close labels | normal | Sonnet 5.5 medium, Opus check |
| 5 | Undo the last import; path-to-payroll strip | pb_attendance_flow, pb_time_hub | normal | Sonnet 5.5 medium, Opus check |
| 6 | Ask the employee (new My Payobook screen to answer, notice to the employee, answer comes back as a fix) | pb_me_*, pb_attendance_flow | risky | design first, then Opus 5.5 high |

Every stage: tests added to the module suite, local run, server clone check in Chrome for risky tiers (demo record, 1440 px, contrast, focus), lesson and Vietnamese wording updated, PENDING row, release in the window per AGENTS.md. White-label rule and plain-language rule apply to every string.

## Open design points to settle inside the stage briefs

- Stage 1: "apply at once" for the four `_is_officer` groups must hold on both the legacy ladder and the engine path; the employee can never apply a fix to their own day.
- Stage 2: "Mark as absent" = a recorded acceptance (waiver) that clears the row while pay still treats the day as absent; "Mark as day off" = cancel that day's published shift with a reason. Convert to leave is offered only to people who may request leave for others.
- Stage 3: use one zone order for both the time shown and the day a record is counted under.
