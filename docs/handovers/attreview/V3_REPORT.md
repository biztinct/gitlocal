# ATTREVIEW V3 — run log and close-out (22–23 Dec 2026)

Route: Fable + Claude. Orchestrator: Claude Fable 5.2. Nothing released yet; release only on the owner's word.

| Task | Who (model, effort) | Checked by | Result |
|---|---|---|---|
| Live look at Time review grid, Day sheet, Holiday calendars month (sudima, view only) | Sonnet 5.5, medium | — | PASS ×3, key above grid, no errors; phone width not checked |
| A. Small colour keys above what they explain (leave-balance bar, agency people list, review drawer timeline) | orchestrator (3 one-line moves) | Sonnet browser walk (A1, A3 PASS; agency page not reached: pb_hiring not in the demo) | on branch |
| B. Half-day / hours in "On leave" (unclocked days only) | Opus 5.5 high (3 rounds) | Opus 5.5 high (PASS WITH NOTES → 6 fixes done) | merged |
| C. Month view speed | Opus 5.5 high | Opus 5.5 high (PASS WITH NOTES, no must-fix) | merged |
| D. Part-day leave pay + lateness (`pb_attendance_policy`) | Opus 5.5 high (3 rounds) | Opus 5.5 high ×2 (FAIL → fixed → PASS WITH NOTES → 2 blockers added; last round builder-tested only) | merged |
| Joined result | orchestrator | full suite 341 tests: only TestAttendanceFlow 07/08 fail (same on base); Sonnet Chrome walk 1440 + 390 px; server clone upgrade 42 s, 0 ERROR/CRITICAL | 318b53618 |

Owner decisions (22 Dec): part-day leave on a clocked day pays worked part + leave part; lateness counts from the end of
approved leave. Orchestrator calls: "On leave" stays offered only on days with no clock records; leave never refunds a
late deduction; wrong-looking cases stop pay with a blocker instead of guessing ("Leave changed after this day was
closed", "Leave hours do not match the work calendar. Check this leave", "Leave is outside the shift worked. Check the
shift for this day").

Details: `V3_LEAVE_REPORT.md`, `V3_SPEED_REPORT.md`, `V3_PAY_REPORT.md`.

## Open
1. Speed: 450-staff month 7.3 s → 3.4 s on a loaded laptop (target 1.5 s not shown; payload 7.4 MB unchanged). Not
   timed on the server (the clone has no volume data). Next step if still slow: light month summary + detail on demand.
2. Existing fault, not changed: a whole day off on a half-day leave kind, not worked, pays 0.5 day
   (`clock_payroll.py` half-day branch). Fix separately with a list of affected people.
3. Existing gap: the opt-in timesheet pay route (`application_payroll_source.py`) never reads the clock blockers.
4. `pb_ess_workforce` 19.0.1.8.2 (leave-balance key) is NOT in this release: 19.1 also carries the held MOBILEAPP
   stage 1 changes to that module. It goes out with MOBILEAPP.
5. Calendar view shows "No shift" for a day cleared by approved leave (old behaviour); should read "On leave".
6. `pb_time_pay` and HR's exception list do not yet use "late from the end of leave"; the review screen does not say it.
7. Evening/night staff on a daytime work calendar get the "Leave hours do not match the work calendar" stop for hours
   leave until their calendar is right. Worked public holiday: lateness still from the shift start.
8. After release, open days with approved morning leave show "Shift changed since it was worked out" until rechecked.
9. Not walked in a browser: agency people page; the two CSS fixes in 318b53618 (phone confirmation message, leave card
   wrapping); approving/refusing part-day leave end to end; a full payslip.

## V4 additions (23 Dec 2026, owner: "fix the remaining")
| Task | Who | Checked by | Result |
|---|---|---|---|
| Whole day off on a half-day leave kind pays a whole day (per-day share, signature flags stale payslips) | Opus 5.5 high | Opus 5.5 high: PASS (5,134 demo pay results old vs new, only the 3 am→pm people moved) | merged |
| Calendar view: "On leave" cell + legend entry for days cleared by approved leave | Sonnet 5.5 medium (also saw the two CSS fixes of 318b53618 working) | Opus 5.5 medium: PASS WITH NOTES | merged |
| Late-after-leave read from the stored result in Weekly Close, HR exception list, "late this week" % | Opus 5.5 high | Opus 5.5 high: FAIL (approved weeks gain confirmable rows; refused leave trusted) | NOT merged; parked on `parked/attreview-late-everywhere`; needs the owner's answer on showing ordinary lateness in the exception list |

Joined result: 423 tests, only TestAttendanceFlow 07/08 fail (same on base). Live read-only count 23 Dec: approved
whole-day requests on half-day kinds — 4 on the demo site, 0 on rize, sudima, boustead, p0clone, template; no site has
an approved hours or real half-day request yet. Open items 2 and 5 above are closed by this; item 6 stays open (parked).

## V4-C (23 Dec 2026): Weekly Close
Owner decision: HR's exception list and the "late this week" % stay as today; only the Weekly Close follows the day's
result. Built by Opus 5.5 high in three rounds; independent Opus 5.5 high checks: FAIL (approved weeks gained rows,
refused leave trusted) → FAIL (leave starting after the shift start counted as lateness) → PASS WITH NOTES. Final rule:
the Close uses the saved day result only when the saved `leave_start` is set and equals the live one. `pb_time_pay`
19.0.1.2.1, new stored field `pb.time.late.from_day_result` (upgrade required). Joined suite 441 tests, only
TestAttendanceFlow 07/08 fail. Server clone 23 Dec 13:08: four modules, 40 s, 0 ERROR/CRITICAL.
Known and accepted: an afternoon work arrangement added after calculation shows the late row until recalculation.
Still open: hours leave that starts AFTER the shift start does not move the start (day result counts lateness from
the shift start; old behaviour) — fix before any client uses hourly leave.

## V5 (26 Dec 2026): light month view, leave never late, extra-hours kinds

Route Fable + Claude. Branch `attreview-v5` (joins `attreview-v5-leave`). Briefs/reports: `V5_SPEED_*`, `V5_LEAVE_*`.

| Step | Who | Result |
|---|---|---|
| V5-A build: month answers light day records, `timesheet_days` on demand | Opus high | 450 staff month 7.29 MB → 1.21 MB; server 5.5 s → 2.1 s on a busy laptop (1.5 s target not shown) |
| V5-A check | Opus high (new) | FAIL: drawer retry lost suggested times; extra lookup blocked the drawer. Scope by reading: no hole. Fixed by Fable, Node check passes |
| V5-B build: leave after shift start is never late time (`leave_times`), extra-hours kinds show hours | Opus high | 151 people old vs new identical without such leave |
| V5-B check | Opus high (new) | FAIL: float rounding at band edge (fixed by Fable, whole seconds). Notes: Close disagreed for clock-in before leave; signature blind to a leave stop |
| V5-B round 2 | same builder | Close follows the saved day result on every part-day-leave day; leave stop in `signature()` |
| Joined check | Opus high (new) | PASS WITH NOTES. 104 approved person-weeks row-identical; 400,000 engine cases 0 wrong. Note fixed by Fable: re-confirming unchanged minutes no longer releases a draft payslip |
| Server clone | Fable | 3 modules upgraded in 28 s, 0 ERROR/CRITICAL, page and script 200, clone removed by hand |

Open after V5:
- Month speed on a real large site not measured (p0clone has no shift rows since November); measure on live after release.
- No real-browser walk of the joined build (Chrome profile was locked); the save-from-drawer-in-month path ran in jsdom only.
- Old behaviour, unchanged: leave approved after a week is approved shows the Close row as 0 "Changed"; pressing Confirm deletes the confirmed minutes (`late_entry.py`, zero-minutes branch).
- A closed day with pre-existing leave between shift start and clock-in is stopped ("Leave changed after this day was closed") until reopened; live count of approved hourly leave on 26 Dec: 0 on five sites, 1 on p0clone.
- Employee's own leave page (`pb_ess_workforce`) still words extra-hours kinds in days (module held with MOBILEAPP).
- Today / My team / Timesheets late marks still count from the shift start.
- Extra known base failures on a database with `pb_leave_setup`: `TestDayActions.test_17`, `TimesheetPacketCase.test_s02`.
