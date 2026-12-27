# V6 small items: report

All three items are built, not committed. Test data and screenshots are removed.

**Modules (versions raised):** pb_today, pb_home_hub, pb_time_hub, pb_me_team, pb_ess_workforce, pb_attendance_flow, pb_timeoff, pb_me_attendance_review, pb_attendance_policy, pb_time_pay. `review.js` is now `?v=19`; the other worker may raise it too.

**1. Extra hours.** My Leave cards, preview and refusals now all say hours. So does HR's "Apply for" drawer.

**2. Late on part-day leave.** The day's result is used first, else the live rule.
- Changed: Today; Home › Team; My team page and home card; Timesheets day sheet, grid, person view, Excel; attendance review drawer wording.
- Already right: attendance review sheet, Weekly Close, payslip late minutes, the employee's late page.
- Unchanged by the owner's 23 Dec decision: HR Exceptions, "late this week" %. Also: shift badge, insights dashboards.

**3. Weekly Close.** Later leave no longer changes or reopens decided late time in approved, waiting or locked weeks. Undecided rows can still be answered. (Corrected in Round 2.)

**Tests**
- Full suite (before the last small edits): 1,333 tests, 31 failures; 13 came from my test site's language.
- Failing classes rerun: the same 18 tests fail on old and new code. Old code's full suite not run.
- Last run after the final edit: 59 tests, 0 failures.

**Old against new** (9 people, 13 weeks, 357 page data sets)
- No leave: identical.
- 117 part-day leaves added: differences only on leave days. Close: 7 of 325 rows changed, all in approved, waiting or locked weeks.

**Chrome, 1440 and 390 px:** My Leave, My team, Today, Home › Team, Timesheets day sheet and grid, "Apply for", Weekly Close, review drawer. No script errors or page overflow. Chrome exposed two untranslated labels; fixed, with a test.

**Not checked**
- The server; a real phone.
- Timesheets person view and Excel in Chrome.
- Back-office screens in Vietnamese and Indonesian.
- The review drawer used a hand-flagged demo day.

**Left**
- On phones the Weekly Close late table is squeezed to nothing. I changed no styles.
- My Leave's top balance tiles still say days for hour kinds with an allowance.
- Bulk change-to-leave does not check extra hours first.
- Timesheets shows late only where shifts store a clock-in; only demo data does.

## Round 2

Same ten modules and versions. `pb_time_pay` is now one Python file; its screen and texts match 19.1 ("send the week back" is gone).

**1. Pay fault: fixed.** The week is read again without the leave. A decided row is held only if this gives exactly the decided minutes, expected time and clock time. Other differences show as on 19.1.

**2. Dead end: removed.** HR can change decisions in an approved week, as before.

**3. Speed: batched.** Reads, 60 people / 69 leaves (19.1 → round 1 → now):

| Page | Reads |
|---|---|
| Hours grid | 41 → 328 → 55 |
| Day sheet | 45 → 97 → 59 |
| Person | 42 → 50 → 52 |
| Today | 19 → 72–102 → 34–37 |
| My team | 82 → 170 → 100 |
| Home › Team | 182 → 266 → 57 |

No growth with leave days or people (tested, Excel included), except My team's photo check: one per person, as before.

**Proof, old against new** (60 people, 104 clock corrections after deciding)
- No leave: all pages and Close identical; 48 rows "Changed" in both.
- 69 leaves before deciding: Close identical.
- 75 leaves after closing: 16 of 182 rows differ, all from later leave.
- Checker's correction cases: same as old code. Two of its 12 tests fail because they expect the removed refusal.

**Tests:** 1,228 run, 19 failures, all on the known lists.

**Good to know**
- Leave refused or shortened after closing shows "Changed", as before.
- In an open week, Confirm still clears a row that later leave made zero.
- Today lesson file has no Indonesian; left.

**Not checked:** Chrome in round 2; the server; old full suite (used the checker's).

## Round 3

`pb_time_pay` 1.2.4 (one new stored column), `pb_me_team` 1.2.10, tests.

**Weekly Close.** A decided row is held only when leave was approved after the week was sent in or the day locked. `held_since_frozen` is set at that moment, and only if the row still read as decided just before. Reopening the week or day clears it, so a resend shows "Changed". Leave approved in an open week keeps blocking.

**One choice to confirm.** Answering a held row again keeps the mark. Clearing it would reopen the approved week by itself. Any other answer clears it.

**My team.** During a second leave: "leave". Leave over, not in yet: "Late · no clock-in yet" (en/vi/id). Long chips wrap.

**Proof, old against new** (5 random stories, 60 people each)
- No later leave: 648 rows identical, corrections included.
- Later leave: 928 rows; 209 held, 719 as old, 0 wrong. After reopening some weeks: 157 held.
- 83 rows with leave from the open week, never answered: all still "Changed".
- Confirmed minutes for pay identical in all five.

**Tests:** 1,363 run, 27 failures. 18 are on the known lists; the other 9 also fail on old code (mostly missing languages).

**Chrome:** My team, 390 and 1440 px: no cut chips, no script errors.

**Not checked:** the server; Weekly Close in Chrome; Vietnamese and Indonesian only as rendered text.

**Left**
- Open-week leave refused, then approved again after closing, counts as later leave.
- Amber chip contrast is low (2.9), as before.
