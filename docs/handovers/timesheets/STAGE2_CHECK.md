# TIMESHEETS stage 2 — independent check

Checker: independent agent, 19 Dec 2026. No product code changed, nothing committed, pushed or deployed.
Method: line-by-line read of the uncommitted diff on `timesheets-s2` (new `attendance_day_actions.py`,
`attendance_day_mark.py`, the exception engine, `shift_planning.py`, security, JS/XML/SCSS, `pb_close/models/close.py`,
`pb_attendance_policy/models/clock_payroll.py`, `pb_time_hub/models/time_review.py`, lesson, PO files, tests).
Throw-away `odoo-bin shell` probes (every probe rolled back) and a headless Chrome walk (playwright-core + system
Chrome, `timezoneId` Asia/Ho_Chi_Minh, demo users' time zone set to Ho Chi Minh City) on `chk2s_a`, a copy of
`ts_s2_walk`. Suites on two copies of `ts_s1_walk`: `chk2s_base` (origin/19.1 code for the four changed modules, from
`git archive HEAD` = 756f83790) and `chk2s_after` (this worktree). All three copies and their file stores are dropped;
`ts_s2_walk` was only used as a template. Screenshots were looked at and deleted.

**Verdict: fix first.** The three actions are well guarded and the "absent" record is properly sealed, the
undo rules hold, and pay for an ordinary absent or day-off day is unchanged as promised. But **Mark as day off with
the offered reason "Public holiday" removes a paid public holiday from pay** (measured: one paid day lost). There are
also four should-fix items: the leave box shows raw leave-module and access-error text; Convert to leave is offered to
people who cannot use it; bulk leave starts on a kind nobody can take; a waiting leave hides the wrong day for people
east of about UTC+8.

## Findings (most serious first)

| # | Severity | Where | Finding | How to reproduce |
|---|---|---|---|---|
| 1 | **Blocker (money)** | `attendance_day_actions.py:453-480` (`_day_off_one` cancels the shift); reason list `attendance_day_mark.py:45`, JS `offReasons`; pay `clock_payroll.py:347` (`due = pattern days ∪ in-period shift dates`), `:357` (holiday paid only if `day in due`) | **"Mark as day off · Public holiday" on a paid public holiday loses that day's holiday pay.** The exception engine raises "No clock-in or clock-out" for a published shift on a public holiday. Public holidays are not excluded (pre-existing). So HR sees the row and picks the offered reason "Public holiday". The shift is cancelled. For a person whose working days come from the roster (no shift pattern), the day is no longer "due", so `holiday_days` drops. If the row is left alone or marked absent, the holiday stays paid (`actual_absence` removes holidays, `:405`). | Probe p5b: new DEMO company, VN worker, shifts Mon–Fri, punches Mon only, paid public holiday (`pb_holiday_kind='public'`) on the Wed (the board's zone also made Tue a holiday). Before: `paid_days 3.0, holiday_days 2.0`. After `mark_day_off(Wed, public_holiday)`: **`paid_days 2.0, holiday_days 1.0`**. The same day marked absent or left alone: `paid_days 3.0`. |
| 2 | Should fix | `attendance_day_actions.py:54-63` (`_can_leave` = `pb.timeoff._require_officer`), `:105` (`acts.leave`), `:394-395` (preview `block_reason` passed through), `attendance_fix.py:808-811` (`_plain` passes any exception text) | **Convert to leave is shown to people who cannot make the leave, and the refusal is raw text.** `_require_officer` lets in HR managers and payroll managers who may not hold Time Off rights. For an HR manager without Time Off rights (seen in Chrome at 1280) the box says: "Uh-oh! Looks like you have stumbled upon some top-secret records. Sorry, CHK HRMANAGER (id=5164) doesn't have 'create' access to: - Time Off (hr.leave) … freshly baked cookies." For a payroll manager every kind says "Time off in the past can only be entered by HR. Sick leave is the exception — pick a sick-leave type…", and Sick then gives the same raw access error. Every exception day is in the past, so for these users the link never works. | Log in as a user with only `hr.group_hr_manager` (or only `om_hr_payroll.group_hr_payroll_manager`). Exceptions, any "No clock-in or clock-out" row, Convert to leave. |
| 3 | Should fix | preview `attendance_day_actions.py:370-371, 394-395`; save `:213-216`; JS `leaveStop` | **Leave-module sentences reach the row word for word.** The brief asked for errors "in its own plain sentence". Seen in Chrome: "You do not have any allocation for this time off type. Please request an allocation before submitting your time off request." ("You" means the person whose day it is, not HR; "allocation" and "time off type" are system words). Also: "The employee does not have enough extra hours to request this leave.". An overlap gives "An employee already booked time off which overlaps with this period:\n\tDEMO Giang Vo from 12/17/2026 to 12/17/2026 - Approved": a tab character and a US date. | Leave box, pick "Compensatory Days · 0 days left". Overlap: probe p9 (approved half day, then convert the full day). |
| 4 | Should fix | `attendance_day_actions.py:309` (sort by people, then name); JS `openBulk` `pb_attendance_flow.js:1135` (first kind preselected) | **Bulk Convert to leave starts on a kind nobody can take.** On the walk database the bar preselects "Compensatory Days". Nobody has days of it, so pressing "Convert 7 to leave" gives "Nothing was saved. Each row says why." and the allocation sentence of finding 3 seven times. The bar shows no balances, so HR cannot see this coming. | HR, Tick all shown, Convert to leave, press the white button without changing the kind. |
| 5 | Should fix | `attendance_exception.py:105-106` (`d0/d1` from the UTC `date_from` / `date_to`), new use at `:165-166` and `:281-283` | **A waiting leave hides the day before it for people east of about UTC+8.** The leave map takes days from the UTC datetimes. Converting **Tue** for a Sydney worker (leave 07 Dec 21:00 – 08 Dec 06:00 UTC) also hides **Monday's** missing punch while the leave waits. For New York and Ho Chi Minh City only Tuesday goes, which is correct. The same root already affects *approved* leave and the Close board (`_leave_days`). That part is older, but stage 2 newly reaches it. Pay is not affected: `clock_payroll` uses `request_date_from/to`. | Probe p6: DEMO employee and calendar in Australia/Sydney, shifts Mon–Wed 7–9 Dec, no punches. Convert Tue (Sick) → rows left: Wed only. |
| 6 | Minor (owner should know) | `attendance_exception.py:165-166, 281-283` | **Every waiting whole-day leave now hides the missing punch on Exceptions, whoever filed it.** This also covers a sick-leave request an employee files and nobody approves. It is not hidden from pay: the Close board still lists the day (it reads approved leave only, checked), and pay readiness stops on "leave_pending" (checked). So a stuck request can sit out of the Exceptions tab indefinitely but cannot slip into payroll. A half-day leave (checked) and an hours leave that does not cover the whole shift keep the row. A deleted or refused request brings it back (tests 05). It changes the Time hub badge and the Insights counts for every tenant. | Probe p9: a waiting Sick leave created for DEMO Chi Le 15 Dec → her row disappears. |
| 7 | Minor | `attendance_day_mark.py:203-213` | **Undo still withdraws a leave the manager has already approved at step one** (`validate1`), inside the 10 minutes. The report says a request somebody approved is "not the maker's to take back"; that holds only for the final approval. | Probe p3: convert, the manager approves step 1 → Undo returns ok. |
| 8 | Minor | JS `_afterDay` / `_leave` | After a one-row action the row leaves and **keyboard focus falls to the page body** (seen: `BODY`). This matches stage 1's Save times, but the brief asked that "focus returns sensibly". | Keyboard: Mark as absent → Enter → Tab → Enter. |
| 9 | Minor | `pb_attendance_flow.js:732`, `xml:70` | The Undo button in "Saved in the last 10 minutes" is named "Undo the fix for DEMO Dung Pham, Wed 16 Dec" for a day off, an absent mark or a leave. | Read the button's `aria-label`. |
| 10 | Minor | `attendance_day_actions.py:124-131` | Same row sent twice in one Mark as day off call: the second answer is "You cannot change this person's days." because the officer's people are "those with a published shift that day". It should be "Someone already dealt with this day". | Probe p2. |
| 11 | Minor | `pb_time_hub/learn_manifest.py:242` (en + vi) | The lesson still says "The number goes down only when the hours themselves change". Mark as absent, Mark as day off and a waiting leave now lower it with no hours changed. | Read. |
| 12 | Minor | single-row kinds list (`leave_kinds`) | Kinds with "0 days left" are listed and lead straight to the error of finding 3. Showing them last or greyed would save a click. | Leave box. |
| 13 | Minor (for stage 3) | `attendance_day_mark.py:143-157`; `time_review.py:245-251` | An absent mark is never voided when punches arrive later or the day becomes approved leave. Pay, Close and Exceptions ignore it correctly (they only read it for a punchless rostered day). But the Hours grid day data keeps `absent: True`, so the "Absent" tag planned for stage 3/4 would show on a worked day. | Reading; probe p10 shows the flag. |
| 14 | Minor (pre-existing, now reachable) | `clock_payroll.py:397-405` | A half-day leave converted from the row removes the whole day from `actual_absence`. The unworked other half then raises neither the absence-review stop nor the attendance-allowance reduction (allowance factor 0.923 → 0.962 measured). The row itself correctly stays for the other half. | Probe p5b, "Thu half pm leave". |
| 15 | Minor | `pb_attendance_flow/tests/test_day_actions.py` setUpClass | Uses `hr.leave._approval_seed_default` (pb_timeoff). `pb_attendance_flow` does not depend on pb_timeoff, so the test class errors on a database without it. All five live databases have pb_timeoff. | Reading. |
| 16 | Wording (owner's call) | `xml:333-334` | Two new helper lines under the reason box: "The shift comes off the roster." and "The day still counts as absent for pay." They are short and true, but the owner's rule is "no helper sentence that is not needed". | Read. |

### Checked and holding

**Who may do what** (RPC as each user on `chk2s_a`, DEMO Giang Vo 17 Dec unless said):

| User | Sees | Absent | Day off | Leave | `leave_kinds` / `leave_preview` |
|---|---|---|---|---|---|
| HR (attendance manager + Time Off officer) | all 7 rows, all three links | done | done | waiting | yes |
| Attendance officer only | absent only | done | "You cannot change the roster for this person." | "You cannot make leave requests for other people." | refused |
| Attendance administrator only | day off + absent | done | done | refused | refused |
| Payroll manager only | leave + absent | done | refused | link shown, blocked (finding 2) | yes |
| HR manager only | leave + absent | done | refused | link shown, raw access error (finding 2) | yes, blocked |
| Time Off officer only (no attendance rights) | 0 rows | "You cannot change this person's days." ×3 | | | yes, the leave module's own gate (same as its own drawer) |
| Line manager | 7 rows, no links; bar "Use shift times" only | "Only HR or payroll can mark a day as absent." | "You cannot change the roster…" | "You cannot make leave requests…" | refused |
| Line manager + Time Off officer | leave on reports | refused | refused | waiting (reports only) | yes |
| Employee (own row) | no links | "You cannot change this person's days." | same | same | refused |
| Other company (all rights, company 542) | 0 rows | "You cannot change this person's days." | same | same | "This person works for a company you are not working in." |
| Portal | — | "Attendance Control is for internal users." | same | same | same |

- **Own day**: HR on their own missing day sees only Convert to leave. Absent: "You cannot change your own day. Ask
  someone else in HR to do it." Day off: refused. Leave goes through the leave module as their own request.
- **Crafted input**: kind of another company → "This person cannot take this kind of leave."; a whole-day kind with
  `am` → "This kind of leave is taken in whole days."; `type_id='x'` → "Pick a kind of leave."; `employee_id=True` or a
  bad date → "This row is not complete…"; `kind='late'` → refused; a missing or wrong reason → "Pick a reason.";
  Other with no note → "Write a short note for Other."; a 5,000-character note is cut to 200; a day that is not an open
  exception → "Someone already dealt with this day"; non-dict items → per-row refusal; 401 items → "Save at most 400
  rows…"; a dict instead of a list → "Nothing was sent to save."; the same absent row twice → the second is refused.
- **Locked day** (`pb.wf.lock.lock_day`): all three refused with "This day is already sent to payroll. Reopen it in
  Close & send to payroll first."; undo of all three after the lock refused with the matching sentence.
- **The sealed record**: create as HR, manager or employee is refused. Write and unlink are refused even under sudo
  ("kept by the system"). Line managers and employees cannot read it. A global company rule applies. `marked_by_id`
  and `create_uid` are the real user. Who undid a mark is kept in `write_uid` + `undone_at`. No RPC path can supply the
  seal (a Python object, not a string).
- **New sudo reads**: `_absent_map` (reason text) feeds only gated readers (exception engine, Close, pay readiness,
  time review). `_recent_marks` is filtered to the caller's own marks. `_day_shift` and `_leave_hours` return only a
  shift / a yes-no. `leave_kinds_many` gives kind names and counts for employees of the caller's companies. Nothing
  widens what a user can write.
- **Undo**: by another HR user or the employee → "Only the person who did this can undo it." Junk ids → "This could
  not be found.". After 11 minutes (`marked_at` moved back) → refused, and the line no longer lists it. Twice → "This
  was already undone.". Day off after the shift was edited, or after someone republished it → "This shift was changed
  after it was marked…".
- **Undo exactness (day off)**: every stored field of the shift is identical after day off + undo. The exception is
  the acknowledgement token, which is re-issued, so an "acknowledged" mark would go back to "pending" (known, report
  §6). The shift history shows both moves with the reason and note ("State Published → Cancelled, Day off reason →
  Other, Day off note → …", then back).
- **Pay** (probe p5b, `absence='unpaid'`, allowance per day): Mark as absent changes no number (paid 3.0, allowance
  0.923). An ordinary day off changes no paid days and removes that day's allowance reduction (0.923 → 0.962), as
  "not meant to work" implies; only roster editors can do it, the same as editing the roster today. A converted paid
  leave adds a paid leave day only when approved. While it waits, `leave_pending` stops the pay figures. With
  `absence='review'`, an absent mark answers the "Unpaid absence needs HR review" stop for that day only; the others
  still stop.
- **Close board**: absent → the row reads "Marked as absent: Unpaid day agreed", reviewed, no longer blocking. Day off
  → the missing punch row is gone. A waiting leave → still listed, unreviewed.
- **Regression for unmarked days**: `clock_payroll` changes only by `and (emp, day) not in absent_marks`, and the
  fingerprint adds a key only when marks exist. `close.py` changes only rows whose (person, day) has a live absent
  mark. `time_review.py` adds two keys to marked cells only; totals are equal before and after (probe p10);
  `export_period` and `get_day` still work. The only change for unmarked days is finding 6 (waiting leave in the
  exception feed).

## The brief's numbered checks

| # | Check | Result | Proof |
|---|---|---|---|
| 1 | Module tests | **Pass** | My own runs, same time, on two copies of `ts_s1_walk`, eight suites (the brief's six + pb_attendance_policy + pb_ess_workforce): base **8 failed, 10 errors of 846**; after **8 failed, 10 errors of 862** (+16 new, all pass). **The same 18 tests fail in both runs.** pb_timeoff (9): TestLeaveRules ×6, TestTimeoff test_03 and test_05, TestWf2p6cSentBack test_01. pb_ess_workforce (9): TestT3bClockPages ×4 (3b_switch_off, 4_clock_flow ×2, clock_out_immediately), TestTimeoff2P5Ess, TestWdgapQf3 test_02 and test_05, TestWdgapQf3Http, TestWf2p6cAskAgainHttp. The builder also listed TestTimeoff2P5.test_t4 (10.0 != 12.0); it passed in both of my runs, probably date-dependent. Claim "same old failures before and after": **confirmed**. |
| 2 | Leave follows the normal approval | **Pass** | Made as the real user (`create_uid` = HR), state `confirm`, "Goes to DEMO Walk Manager first, then to the HR team."; the manager's approval moves it to `validate1`; a no-approval kind is approved by the leave module at creation. Balance preview "5 days left now, 4 days after approval". I did not re-measure the balance after the final approval (the builder's test 06 covers it). |
| 3 | Pay | **Fail** | An ordinary absent day and day off give no hours and the leave is paid only once approved (above). But a day off on a paid public holiday loses holiday pay (finding 1). |
| 4 | Chrome 1440 / 1280, HR, manager, employee | **Pass with should-fix items** | HR at both widths: leave box (focus in the list, one solid button, Save times turns outline), all seven kinds read, convert → toast + Undo, row 8 → 7 → 8. Day off: Other with no note → "Write a short note for Other."; with a note → toast; Undo from the 10-minute list. Absent keyboard only: Enter opens, Esc returns focus to the link, Tab, Enter saves. Bulk absent "7 marked as absent, 1 needs a look"; bulk leave (Paid Time Off) "7 leave requests made, 1 needs a look"; bulk day off with Esc (focus back to its button) "7 marked as day off, 1 needs a look"; every Undo works. No overflow at 1280 or 1440. HR console clean. Manager and employee: no links, server refuses. Payroll manager and HR manager: findings 2 and 3. Contrast as rendered: quiet links 6.45:1, Convert to leave link 6.84:1, box labels 5.48:1 (teal) / 5.90:1 (lilac), balance line 8.13:1, error 5.98:1, buttons 6.84:1, Cancel 5.58:1, bar 15.08:1 / 12.30:1; focus ring 2 px solid #5A4BB0. Text scan of every page and box: no "Odoo", 24-hour times, ISO dates, seconds or record numbers, and none of the removed helpers. The only hits are the leave-module texts of findings 2–3. Console for managers, employees, payroll and HR managers: "pb_filter_kit: the filter panel could not load". That is the corrections panel, unchanged by this diff (pb_time_hub's only change is `time_review.py`), as the report says. |
| 5 | Stage 1 not broken | **Pass** | HR: Use shift times 07:30 AM / 04:30 PM, "Times saved for DEMO Giang Vo, Thu 17 Dec." + Undo, the 10-minute list shows "07:30 AM – 04:30 PM". Manager: "Sent for approval…", row "Waiting for approval · HR" + Withdraw → "Withdrawn. You can fix the day again." |
| 6 | PO, lesson, versions | **Pass, one minor** | `pb_attendance_flow` vi_VN 560 entries, `pb_close` 113: parse with polib, no duplicates, none empty, no "Odoo", placeholders match. Every new `_t`/`_()` string and template text is in the file (field labels and selection labels included). Lesson: finding 11. Versions above origin/19.1: 1.7.0→1.8.0, 1.3.2→1.3.3, 1.5.2→1.5.3, 1.7.1→1.7.2; origin/19.1 has moved since (huddle only) and does not touch these modules. |

**Release module list** (`pb_attendance_flow`, `pb_close`, `pb_attendance_policy`, `pb_time_hub`): complete. pb_close
and pb_attendance_policy depend on pb_attendance_flow. pb_time_hub guards with `in self.env`. pb_attendance_flow
reaches `pb.timeoff`, `pb.wf.lock` and the approval engine only through `in self.env` / `hasattr` checks. No stray
files: the untracked files are the four new code/test files and the brief/report.

## Could not check

- The Vietnamese screen in Chrome (only the PO files were checked).
- The server clone check (styling changed, so the release needs it).
- The live databases: how many people work from the roster without a shift pattern (finding 1's reach), whether any
  live company has staff in UTC+8 or later (finding 5), and whether any payroll or HR manager lacks Time Off rights
  (finding 2).
- Balance after final approval, and the Close board in the browser (checked by RPC only).
- Timing of a 400-row bulk call.

## Decisions for the owner

1. **Public holidays.** A shift on a paid public holiday with no clock times is asked about today. What should
   happen? (a) It is not asked about at all; (b) "Mark as day off" is refused on such a day; (c) the day off keeps the
   holiday paid. Until decided, the "Public holiday" reason should not cancel the shift.
2. **Payroll and HR managers without Time Off rights.** Should they see Convert to leave (and be given Time Off rights),
   or should the link stay hidden from them?
3. **Waiting leave filed elsewhere** (for example an employee's own sick-leave request) also takes the day off the
   Exceptions list until it is decided. The Close board and pay still stop on it. Is that what you want?
4. Carried from the build report: line managers get none of the three actions; only attendance administrators may mark
   a day off (not plain attendance officers).
