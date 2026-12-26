# TIMESHEETS stage 2 — report: the person was away

Worktree `gitlocal-timesheets-poc`, branch `timesheets-s2` (from origin/19.1 at 756f83790). Nothing committed,
pushed or deployed. Walk database kept: **`ts_s2_walk`** (local). Every other database made for this stage was dropped.

## 1. What changed

| File | Change |
|---|---|
| `pb_attendance_flow/models/attendance_day_mark.py` (new) | `pb.attendance.day.mark`: one record per decision taken from the row (leave / day off / absent): who, when, reason, note, the shift and its state and times before, the leave and its state when made. Sealed (create/write/unlink only through the action code), read-only access for HR/attendance/payroll, company rule. `_absent_map` (one query) for the readers. Undo: maker only, 10 minutes, day not sent to payroll; leave → the leave module's own withdraw (`biz.approval.engine.cancel`, else `_pb_cancel_pending`; a leave approved at once → `_force_cancel`); day off → shift back to its exact state and times with the roster's own verbs. |
| `pb_attendance_flow/models/attendance_day_actions.py` (new) | RPCs on `pb.attendance.flow`: `leave_kinds`, `leave_kinds_many`, `leave_preview`, `convert_to_leave`, `mark_day_off`, `mark_absent`, `undo_day_marks`; `_fix_enrich` adds `acts` per row (batched); "Saved in the last 10 minutes" merges the marks. Same re-check as a time fix (`_fix_batch`: still-open row, caller's people, no fix waiting, not sent to payroll), one savepoint per row. |
| `pb_attendance_flow/models/attendance_exception.py` | A missing punch is not raised while a whole-day leave (or an hours leave covering the shift) waits for approval, nor for a day marked absent. Refused / withdrawn leave → the row comes back by itself. |
| `pb_attendance_flow/models/shift_planning.py` | Tracked `pb_off_reason` / `pb_off_note` on the shift (shown in the shift's history). |
| `pb_attendance_flow/security/*` | Access + company rule for the new record. |
| `pb_attendance_flow/static/src/js/pb_attendance_flow.js`, `xml/…`, `scss/…`, `js/pbaf_icons.js` | Three links under the form, teal leave box, reason box, bulk bar actions + inline form, toasts with Undo, 10-minute list keyed per item, Lucide `umbrella`. |
| `pb_close/models/close.py` | A missing punch marked absent shows as dealt with: "Marked as absent: <reason>". |
| `pb_attendance_policy/models/clock_payroll.py` | The "absence needs HR review" stop is answered for a day marked absent; pay numbers unchanged. Fingerprint adds the marks only when there are some. |
| `pb_time_hub/models/time_review.py` | Day data carries `absent` / `absent_reason`. Hours grid and Timeline unchanged. |
| `pb_time_hub/learn_manifest.py` | Exceptions lesson (en + vi): the three links, waiting leave, Undo. |
| Tests | `pb_attendance_flow/tests/test_day_actions.py` (15), `pb_attendance_policy/tests/test_day_actions_pay.py` (1). |
| `i18n/vi_VN.po` | pb_attendance_flow +90 entries (and 18 entries gained the new places they are used), pb_close +2. |
| Manifests | pb_attendance_flow 19.0.1.7.0 → 19.0.1.8.0; pb_close 19.0.1.3.2 → 19.0.1.3.3; pb_attendance_policy 19.0.1.5.2 → 19.0.1.5.3; pb_time_hub 19.0.1.7.1 → 19.0.1.7.2. |

## 2. How each action is recorded

| Action | What is stored | Who may | Undo |
|---|---|---|---|
| Convert to leave | A real `hr.leave`, made by `pb.timeoff.apply_on_behalf` as the real user (create_uid = them), on the company's normal leave approval. Plus a day-mark (kind leave) pointing to it. | Whoever `apply_on_behalf` lets in (`pb.timeoff._require_officer`: time off officer, HR manager, payroll manager, administrator). Own day allowed (the leave module allows it; it is their own request). Only kinds the person may take (the leave module's list; re-checked on save). | Withdraw with the leave module's own verb. If it was already approved by someone else: "This leave was approved, so it can no longer be undone here. Cancel it in Time off." |
| Mark as day off | That day's shift cancelled with the roster's own `action_cancel`, as the real user; reason + note tracked on the shift. Day-mark keeps the state and times before. | The roster's own write right on that shift (`_filtered_access('write')`) — in practice attendance managers and administrators. Never your own day. | Shift back to published with the same start and end; reason cleared. |
| Mark as absent | Only a day-mark (kind absent, reason, note, who, when). No hours, no attendance record, roster untouched. Read by the Exceptions engine (row cleared), Close & send to payroll ("Marked as absent: No show"), pay readiness (review stop answered), time review (flag). | `_is_officer` (attendance officer/manager, HR manager, payroll manager, administrator). Never your own day. | Mark set to undone; the row comes back. |

While a leave waits, **the row is hidden** (not shown quietly). It returns if the leave is refused or withdrawn.
A half-day leave leaves the row (the other half still needs times; the toast says so).

## 3. Checks

### 3.1 Tests (check 1)

Base = the origin/19.1 code (756f83790, a separate checkout) on a copy of the upgraded walk base; After = this
branch on another copy of the same database. The seven suites together (the brief's six + pb_attendance_policy,
which this stage changes):

| | Tests | Result |
|---|---|---|
| Base | 707 | 1 failed, 9 errors |
| After | 723 (+16 new) | 1 failed, 9 errors — **the same ten tests** |

Per module after (runner count): biz_approval_workflow 146, pb_attendance_flow 102, pb_attendance_policy 75,
pb_close 116, pb_me_attendance_review 35, pb_time_hub 44, pb_timeoff 335. The ten failures are all in
pb_timeoff (TestLeaveRules ×6, TestTimeoff test_03/test_05, TestWf2p6cSentBack test_01, TestTimeoff2P5 test_t4)
and fail identically on the base ("Your account is no longer in use.", "This request is waiting for someone else,
not for you.", "10.0 != 12.0"): the copied demo database, not this change.

pb_ess_workforce: 139 tests, 8 failed + 1 error on both base and after, the same nine tests (clock pages,
half-day pages, ask-again page, TIMEOFF2 P5 ESS) — the nine known old failures.

New tests (`TestDayActions`, 15, all pass): who sees which action (HR with both rights / attendance officer
/ line manager); never your own day for day off and absent; leave on a manager route (made as the real user,
state confirm, approval request with the manager's seat, row hidden, approved by the manager); a kind nobody
approves (approved by the leave module, no route); refused leave and Undo (withdraw) bring the row back; the
balance moves only when the leave module moves it (5 → still 5 while waiting, waiting 1 → 4 after approval;
preview "5 days left now, 4 days after approval"); half day keeps the row, whole-day kind refuses half;
day off with reason in the shift history and exact Undo; absent recorded and Close still sees the punch,
time review map; locked day refused for all three; one bad row in a batch of three (absent) and in leave
(a kind of another company refused, the other made); stale row; Undo rules (other user, after 10 minutes,
day sent to payroll, twice); another company refused for all three; the record is sealed even for sudo.

### 3.2 Leave follows normal approval (check 2)

Engine-bound company (tests): route needing the manager → request with the manager's seat, state confirm,
only the manager's approval validates it. Kind with no approval → the leave module approves it at creation, no
route. Walk database (company without a leave process): native two-step "Goes to DEMO Walk Manager first, then
to the HR team." — the manager's approval moved it to the second step, HR's to approved. Balances: see 3.1.

### 3.3 Pay (check 3) — `TestDayActionsPay`, a DEMO worker with the real clock rules

| Step | paid days | worked days | paid leave days | paid normal hours | actual hours | rostered days with no punch |
|---|---|---|---|---|---|---|
| Before (punch Mon only) | 1.0 | 1.0 | 0.0 | 8.0 | 8.0 | Tue, Wed, Thu |
| Tue Mark as absent | 1.0 | 1.0 | 0.0 | 8.0 | 8.0 | Tue, Wed, Thu |
| Wed Mark as day off | 1.0 | 1.0 | 0.0 | 8.0 | 8.0 | Tue, Thu |
| Thu Convert to leave (paid kind) | 2.0 | 1.0 | 1.0 | 8.0 | 8.0 | Tue, Thu (Thu paid as leave) |

Absent and day-off days produce no hours; the leave day is paid as its kind says (`pb_pay_treatment` paid).
No blocker before or after.

### 3.4 Browser (check 4) — headless Chrome, `ts_s2_walk`, time hub → Exceptions

Logins `demo_walk_hr` (given Time off officer + Attendance administrator in the walk database so all three
show), `demo_walk_mgr` (line manager, Time off responsible), `demo_walk_emp` (DEMO Chi Le). Password not written here.

At 1440 and 1280, as HR, every step passed:
- Leave single: box shows "Kind of leave: Paid Time Off · 5 days left", "5 days left now, 4 days after approval",
  "Goes to DEMO Walk Manager first, then to the HR team."; focus lands in the list; Save times turns outline
  (one solid button in the row). A kind with nothing left shows the leave module's sentence and the button is
  disabled. Convert → toast "Leave request made for DEMO Giang Vo. It is waiting for approval." + Undo; row left
  (8 → 7); Undo → "Undone. The day is back as it was.", row back.
- Day off: Other without a note → "Write a short note for Other."; with a note → "Marked as day off: DEMO Dung
  Pham, Wed 16 Dec."; Undo from "Saved in the last 10 minutes · 1" (list line "DEMO Dung Pham Wed 16 Dec Day off Undo").
- Absent, keyboard only: link → Enter → focus in the box → Esc closes and focus returns to the link → Enter,
  Tab, Enter → "Marked as absent: DEMO Lan Do, Tue 15 Dec."; Undo.
- Bulk: 4 ticked (one is a No clock-out row) → bar "Use shift times · Convert to leave · Mark as day off · Mark
  as absent · Clear ticks" → Mark as absent → "Reason [No show] · Mark 3 as absent · Cancel" → "3 marked as
  absent, 1 needs a look"; the No clock-out row says "This can only be done on a day with no clock-in or
  clock-out."; Undo restored all. Bulk leave asked once for the kind → "2 leave requests made, 1 needs a look";
  Undo. Bulk day off: Esc closes the bar form and focus returns to its button; "2 marked as day off, 1 needs a look"; Undo.
- No page overflow, nothing overflowing the box; console clean; text scan (Odoo, ISO dates, seconds, 24-hour
  times, record numbers, UTC, removed helpers) clean.

Manager (1440, 1280) and employee: no three links on any row, bulk bar shows only "Use shift times"; the
server refuses all three when called directly ("Only HR or payroll can mark a day as absent.", "You cannot
change the roster for this person.", "You cannot make leave requests for other people."; the employee gets
"You cannot change this person's days."). The employee's own row has no links.

Contrast (rendered): leave box label 5.48:1, balance/approver line 8.13:1, quiet links 6.45:1, Convert to
leave link 6.84:1, Cancel 5.58:1, solid button 6.84:1, day-off box label 5.90:1, its error 5.98:1, bar
labels 12.30:1, bar button 15.08:1, bar Cancel 12.30:1. Focus ring 2 px #5A4BB0 (white on the dark bar).

### 3.5 Stage 1 not broken (check 5)

HR: Use shift times filled 07:30 AM / 04:30 PM, Save times → "Times saved for DEMO Giang Vo, Thu 17 Dec." + Undo;
"Saved in the last 10 minutes" list showed "07:30 AM – 04:30 PM"; Undo from it. Manager: save → "Waiting for
approval · HR" + Withdraw; HR sees "Waiting for your approval" + Review; Withdraw → "Withdrawn. You can fix the
day again." and the form returns.

### 3.6 PO, lesson, versions (check 6)

PO gate (Odoo's PO reader + polib: duplicates, placeholders, `odoo-python`/`odoo-javascript` markers on code
references, "Odoo" in msgstr): pb_attendance_flow 560 entries / 632 reader rows, pb_close 113 / 143, 0 problems.
Appended entries only; existing entries untouched except 18 that gained the new places they are used (e.g. "Other"
for the new reasons). Walk database upgraded with the four modules (versions 19.0.1.8.0, 19.0.1.3.3, 19.0.1.5.3,
19.0.1.7.2 installed); as HR in Vietnamese the links, both boxes, the balance and approver line and the bulk bar
are all Vietnamese ("Chuyển thành nghỉ phép · Đánh dấu là ngày nghỉ · Đánh dấu là vắng mặt", "5 ngày còn lại hiện
nay, 4 ngày sau khi được duyệt", "Đánh dấu 2 ngày là ngày nghỉ"), no overflow, console clean. Leave kind names are
the customer's own data and stay as entered. Lesson updated in en + vi.

## 4. What the leave, roster and close modules do that I did not alter

- Leave: its own kinds list, balance, "no allocation" refusal ("You do not have any allocation for this time off
  type. Please request an allocation before submitting your time off request." — shown in the box, button
  disabled), its approval route, its withdraw. Kinds counted in hours are offered only when the day has a shift
  that does not cross midnight (the hours are taken from it).
- Roster: who may change a shift; cancelling; the publish/reset verbs. Restoring a shift re-sends the employee's
  shift acknowledgement (pb_ess_workforce makes a new one on publish), so "acknowledged" is not restored exactly.
- Close: its lock refuses all three on a day sent to payroll with the existing sentence.

## 5. Findings and decisions to know

1. **Mark as day off is narrower than the brief's "officers yes".** The roster lets only attendance managers
   (and administrators) change shifts; a plain attendance officer or HR officer does not see the link. I kept
   the roster's rule as the brief says ("the roster's own rights"). To widen it, the roster's rights must change.
2. **Mark as absent is HR/payroll only.** No existing approval fits a line manager marking an absence.
3. **Convert to leave has no note field**: leave kinds have no "reason required" setting.
4. A line manager without time off officer rights sees none of the three (the leave module does not let them
   record leave for others).
5. The corrections filter panel logs "the filter panel could not load" for a line manager and an employee
   ("The Time hub is restricted to attendance officers"). It happens on the stage 1 code too; not touched.
6. Found and fixed while testing: a leave kind of another company could be sent for a person; the server now
   refuses kinds the person may not take ("This person cannot take this kind of leave.").

## 6. Not done

- Line managers get none of the three actions (see 5.1, 5.2, 5.4). Giving them any needs an owner decision and a
  change to the roster's or the leave module's rights, which the brief said not to add.
- No server clone check (local only, as asked). Styling changed, so the release needs the usual server clone check.
- The Close board line "Marked as absent: <reason>" was checked by test, not walked in the browser.
- Restoring a day off cannot bring back the employee's "acknowledged" mark on that shift (they are asked again).

## 7. Modules to release

`pb_attendance_flow`, `pb_close`, `pb_attendance_policy`, `pb_time_hub` (in that order of dependency; all four
need an upgrade — new model, fields, access, translations, lesson).

## 8. Score against the design bar

**8 / 10.** Strong: the three answers sit on the row where the question is asked, two clicks for the common case,
the leave box shows the balance before and after and who approves *before* anything is saved, every failure names
its reason in plain words and the next step, Undo everywhere for 10 minutes, one call for many rows with "3 marked
as absent, 1 needs a look", keyboard and focus work end to end, contrast at least 5.48:1. Short of the bar: a
blocked leave kind shows the leave module's own long sentence ("…time off type… allocation…"), which is not our
plain voice; bulk leave cannot show balances (they differ per person); and the limits in section 5 mean a line
manager still has to ask HR.

---

## Fix round 1 (19 Dec 2026) — STAGE2_FIX_BRIEF.md

Builder: worktree `gitlocal-timesheets-poc`, branch `timesheets-s2`. Not committed, pushed or deployed (as briefed).
Local databases only: `ts_s2_walk` (kept, upgraded), `ts_s2_t1` and `ts_s2_suite` (dropped at the end).

### FR1.1 Items

| Item | State | Where (file:line) | Proof |
|---|---|---|---|
| **A1** officers mark a day off | Done | `pb_attendance_flow/models/attendance_day_actions.py:703` `_day_off_one` (writer choice at :726-739), acts at :127 `_fix_enrich`; undo `attendance_day_mark.py:246` `_undo_day_off`; new field `via` `attendance_day_mark.py:92` | test_16 (`tests/test_day_actions.py:508`); Chrome as HR officer and payroll manager: "Mark as day off" + "Mark as absent", no "Convert to leave"; saved, Undo worked |
| **A2** line managers convert to leave | Done | new `pb_timeoff/models/report_request.py:45` `_pb_report_gate`, `:63` `_pb_file_for_report`; flow `attendance_day_actions.py:75` `_leave_mode`, `:632` `_leave_one`, `:560` `_route_block`, `:603` `_leave_stuck` | test_17 (:543), test_18 (:588); Chrome as line manager: only "Convert to leave" on report rows, single and bulk saved, Undo worked |
| **B1** paid public holiday | Done | engine `attendance_exception.py:131` `_holiday_map`, skip at :314; Close board `pb_close/models/close.py:435,476`; reason removed `attendance_day_mark.py:47`, `shift_planning.py:23`, JS `pb_attendance_flow.js:858`; refusal `attendance_day_actions.py:698,717` | test_25 (:786); pay tests `pb_attendance_policy/tests/test_day_actions_pay.py:154,179`; Chrome: a no-punch shift on the holiday is not listed, and is listed again when the day is made a non-paid kind (then put back) |
| **B2** Convert to leave only when it will work | Done | `attendance_day_actions.py:60` `_leave_officer` (time off officer group only), `:75` `_leave_mode`, `:94` `_leave_gate`; refusal sentence everywhere | test_19 (:614); Chrome: HR officer (HR manager group) and payroll manager have no "Convert to leave"; no raw access text on screen |
| **B3** plain leave sentences | Done | `attendance_day_actions.py:505` `_leave_plain` (raw text to the server log at info) | test_20 (:634); Chrome: "DEMO Lan Do has no DEMO P7 Annual days left.", "DEMO Lan Do has no Compensatory Days left." |
| **B4** bulk leave | Done | `attendance_day_actions.py:343` `leave_kinds_many`; JS `pb_attendance_flow.js:1158` `bulkLeaveFit`, `:1164` `bulkFitLabel`, `:1168` `_cannotTake`; XML `pb_attendance_flow.xml:418`; SCSS `:591` | test_21 (:674); Chrome: list = "Paid Time Off; Sick Time Off" (zero-balance kinds gone), first preselected, "3 of 3 can take this", "Convert 3 to leave"; saved "3 leave requests made, 1 needs a look" |
| **B5** local day for the waiting-leave hide | Done | `attendance_exception.py:88` `_leave_maps` (day = the person's local day; also used for approved leave) | test_22 (:701): Australia/Sydney worker, day and night shift |
| **B6** filed-elsewhere leave; undo after approver; focus; "Undo"; lesson; helper lines | Done | undo refusal `attendance_day_mark.py:200,214,238`; focus `pb_attendance_flow.js:629` `_focusAfter` and `:899` `_focus` (waits for the loaded list); Undo label `:763`; lesson `pb_time_hub/learn_manifest.py:243` (en + vi); helper lines removed `pb_attendance_flow.xml:331` (box message only on error) | test_23 (:751); Chrome: after day off / leave / keyboard save, focus is on the next row's tick box; recent list button reads "Undo" (spoken label "Undo, DEMO Lan Do, Tue 15 Dec") |
| Check finding 10 (same row twice) | Done | `attendance_day_actions.py:161` `_day_row` (stale sentence) | test_24 (:776) |
| Check findings 12, 13, 14 | Not done | — | 12 (zero-left kinds in the single-row list) is shown but the button is disabled with the plain sentence; 13 (an absent mark is never voided when times arrive later) and 14 (half-day allowance) are older behaviour, left for the owner |

### FR1.2 How A1 is built, and why it is safe

- The row offers "Mark as day off" to an officer (`_is_officer`: attendance officer or administrator, payroll
  manager, HR manager), or to anyone who may already change that shift. It is never offered for your own day.
- The action checks everything itself. The day must be a still-open "No clock-in or clock-out" row of someone
  in the caller's people (`_day_row`). It must not be the caller's own day. It must not be a paid public holiday.
  A reason must be picked, and the shift must still be published.
- Then it writes. If the caller may already change the roster, the shift is cancelled as them (`via='roster'`).
  If not, and they are an officer, exactly that one shift is written with `sudo()`. That sets the reason and
  cancels it (`via='officer'`). `sudo()` keeps the user id, so the shift history and the day record still name
  the real person. The server log also gets one info line (who, person, day, shift, record).
- Roster access rights and record rules are unchanged. An officer still cannot open or edit the roster. Undo
  uses the same narrow path, and only for a record made that way by an officer.

### FR1.3 How A2 is built, and why it is safe

- `apply_on_behalf` is for time off officers only, and the core leave rules let a manager write a report's
  leave only in some cases. So a new private method was added: `pb.timeoff._pb_file_for_report`. Its name
  starts with `_`, so it cannot be called over RPC. Its only caller is the Exceptions row.
- `_pb_report_gate` allows only the person's line manager on the employee record (`parent_id.user_id`).
  The person must be in a company the caller works in, and can never be the caller.
- The request is checked like any other. The leave kinds are the ones the person's own leave page offers.
  It uses the same request builder and the same overlap check. Core balance and overlap rules still apply
  when it is saved.
- It is then created with `sudo()`, as the employee's own page does. Because `sudo()` keeps the user id,
  the request is recorded as created by the manager, and the approval route sees the manager as the sender.
  The description says "Filed by <manager>".
- Nothing is approved here. A past day is allowed and marked as entered late, and HR is told (same as
  Attendance review, ATTREVIEW D2).
- Before saving, the route's own preview is asked. Suppose the only person who could approve is the manager,
  and the independence rule is on. Then the box says "You cannot approve leave you file, and nobody else is
  set to approve it. Ask the person who looks after approvals." and nothing is saved. After saving, the real
  request is checked the same way; if stuck, it is rolled back.
- Line managers never get day off or absent. Officers convert through `apply_on_behalf` as themselves.
  "Convert to leave" now shows only for time off officers, and for line managers on their direct reports.

### FR1.4 B1 pay numbers (`pb.clock.payroll.facts_many`, test week Mon 30 Nov – Sun 6 Dec, punches Monday only)

| Case | Before | After |
|---|---|---|
| Paid public holiday Wed 2 Dec, roster-only worker; then day off, absent and leave all tried on Wed | paid days 2.0, worked 1.0, holiday 1.0, paid leave 0.0, paid normal hours 8.0, actual hours 8.0 | identical (day off refused with "This day is a public holiday, so it stays paid. It cannot be marked as day off."; the row is not offered, so absent and leave are refused too) |
| Ordinary Tue 1 Dec marked day off, roster-only worker | paid 1.0, worked 1.0, paid normal hours 8.0, actual 8.0, allowance factor 1.0; absent Tue, Wed, Thu | the same numbers; absent Wed, Thu (only Tue left the absences) |
| Same, weekly-pattern worker (Mon–Fri pattern) | the same as above | the same; only Tue left the absences |

Seen while testing, not changed (pay's own rules, older than this stage):
- Pay reads a holiday in the holiday calendar's zone. If that zone is UTC and the staff are in Vietnam, a
  holiday saved by the board as "17 Dec" covers 16 and 17 Dec for them (the checker saw the same).
- Pay's "absent" list still names the holiday day, while it counts it as a paid holiday.

### FR1.5 Tests

- Targeted: `TestDayActions` + `TestDayActionsPay` — **0 failed, 0 errors of 28 tests** (16 older, 12 new).
- Full suites: two runs on `ts_s2_suite` (a copy of `ts_s2_walk`):
  - Run 1: all eight suites from check 1 (`-u` the five changed modules): **8 failed, 10 errors of 762 tests**.
    These are **exactly the 18 old failures by name**, and nothing else. pb_timeoff (9): TestLeaveRules ×6,
    TestTimeoff test_03 and test_05, TestWf2p6cSentBack test_01. pb_ess_workforce (9): TestT3bClockPages ×4,
    TestTimeoff2P5Ess, TestWdgapQf3 test_02 and test_05, TestWdgapQf3Http, TestWf2p6cAskAgainHttp.
    TestTimeoff2P5.test_t4 passed. biz_approval_workflow's tests did not run here, because the module was
    not in `-u`.
  - Run 2: on the final code (after the last walk fixes), `-u biz_approval_workflow` plus the four changed
    attendance modules, tags biz_approval_workflow, pb_attendance_flow, pb_attendance_policy, pb_close,
    pb_time_hub: **0 failed, 0 errors of 417 tests**.
- PO: `pb_attendance_flow` vi_VN parses with no duplicates, no empty entries, no "Odoo", and matching
  placeholders. 18 entries were added and 8 entries that are no longer used were removed. `pb_timeoff` gained
  3 entries. Its two older duplicates ("Waiting for approval", "Second approval") and one placeholder mismatch
  were already on origin/19.1 and were not touched. The upgrade log shows no translation errors.

### FR1.6 Chrome (headless Chrome, `ts_s2_walk`, Attendance control → Exceptions, 1440 and 1280 px)

Logins: `demo_walk_hr` (attendance administrator + time off officer), `demo_walk_hro` (new: HR manager group,
no time off rights), `demo_walk_pay` (new: payroll manager, no time off rights), `demo_walk_mgr` (line manager),
`demo_walk_emp` (employee). The passwords are local and are not written here. The walk data also has a new
paid public holiday, "DEMO Walk holiday" (Thu 17 Dec, written the way the holiday board writes it), and one
extra published shift for DEMO Giang Vo that day.

| Who | Sees on a "No clock-in or clock-out" row | Done in the walk |
|---|---|---|
| HR officer | Mark as day off, Mark as absent | day off saved, focus to next row, Undo |
| Payroll manager | Mark as day off, Mark as absent | day off saved by keyboard only (Tab to link, Enter, Tab to button, Enter); focus to next row; Undo by keyboard |
| Attendance administrator | Convert to leave, Mark as day off, Mark as absent | leave (all five kinds previewed), bulk leave 4 ticked, day off; keyboard leave |
| Line manager | Convert to leave only | leave single and bulk ("3 of 3 can take this"), Undo |
| Employee | own row, More options only | — |

- Public holiday: with the holiday paid, Thu 17 Dec lists 1 row (a real "No clock-out"); Giang Vo's no-punch
  shift is not asked about. With the day made a non-paid kind, it lists 2. Put back afterwards.
- Opening "Convert to leave" (single or bulk) puts focus in the kind list once it has loaded. Esc closes it
  and focus goes back to the link.
- Found and fixed during the walk: (1) focus could land on Cancel, because the list was still loading;
  `_focus` now waits for it. (2) A kind whose name ends in "Days" read "no Compensatory Days days left";
  such kinds now read "DEMO Lan Do has no Compensatory Days left." (new string, en + vi, tested).
  (3) The holiday map is pay's own, so the walk holiday had to be written in the calendar's zone, as the
  board does (see FR1.4).
- No horizontal overflow at either width. No "Odoo" on screen. Console clean: the only failed requests were
  the website logo, favicon and chat worker files missing from this local copy's file store.
- Contrast: box labels 5.48 and 5.90:1, main buttons 6.84:1, balance line 8.13:1, bulk bar text and the
  new "N of M can take this" 12.30:1, bulk button 15.08:1. Screenshots looked at and deleted.

### FR1.7 Decisions taken for the owner (please confirm)

1. **Convert to leave as a line manager can be refused before saving** when the company's leave approval
   starts with "Their manager" and the independence rule is on with no backup. The manager would be
   approving their own filing. The box says so in one sentence. To let managers use it for those kinds:
   give that step a backup person, or turn the independence rule off for leave.
2. Without the approval engine, the system's own two-step approval is used (as in the walk database). The
   manager who filed the request is also its first approver; HR is the second.
3. "Never your own day" now also applies to Convert to leave for HR (it used to apply only to day off and absent).
4. Paid public holidays are also not held open on Close & send to payroll when there are no clock times
   (same rule pay uses).
5. HR and payroll managers without time off officer rights no longer see Convert to leave (B2). Give them the
   time off officer group if they should.

### FR1.8 Modules to release

`pb_timeoff` (19.0.1.25.2), `pb_attendance_flow` (19.0.1.8.1), `pb_close` (19.0.1.3.4),
`pb_attendance_policy` (19.0.1.5.3), `pb_time_hub` (19.0.1.7.3). `pb_timeoff` is new to the list (private
manager path and two split-out helpers). All five need an upgrade (new field, selection change,
translations, lesson). Styling changed, so the server clone check is still needed before release.

## Fix round 2 (STAGE2_FIX2_BRIEF.md)

Worktree `gitlocal-timesheets-poc`, branch `timesheets-s2`, still uncommitted. Own DBs `ts_s2f2_*` dropped at
the end; `ts_s2_walk` kept and upgraded to the final code (pb_attendance_flow 19.0.1.8.2, pb_time_hub
19.0.1.7.4, pb_close 19.0.1.3.4).

### F1 Line manager in a leave-path company

- Cause: `_route_block` predicted the route on a draft with no filer, so the leave path's "has a manager"
  fact (it reads `create_uid`) came out wrong and the manager step looked like the manager's own approval.
- `attendance_day_actions.py` `_route_block` (~line 636) now builds the draft with `create_uid` = the person
  pressing, adds the same grouping and country facts `submit` adds, and walks the steps with
  `_step_included(..., record=draft)` / `_resolve_step_people(..., record=draft)`. It refuses only when a
  step would have nobody (new sentence "Nobody is set up to approve this leave yet. Ask the person who looks
  after approvals.") or when `_conflict_swap` reports `conflict_no_backup` (the old "approving own filing"
  sentence). It no longer uses `preview`, which flags "self" even when a backup exists.
- Single row, bulk and direct call all go through `leave_preview` / `_leave_one`, so they agree.
- Tests: test_26 (leave-path "manager + HR": allowed, request uses the path, manager step skipped, waiting
  on HR, manager cannot approve; bulk of two reports; an officer who is also the manager), test_27
  (leave-path "Manager only" where the extra HR step's pool is only the filer: blocked in preview, single,
  bulk, nothing saved; add a second HR person to the pool: allowed, waiting on them), test_28 (company with
  no path: manager-first kind still blocked, HR-only kind allowed).
- Chrome, line manager at 1440 on a copy of the walk DB with DEMO Farms on leave paths: Convert to leave on
  DEMO Dung Pham, Paid Time Off: box "5 days left now, 4 days after approval · Goes to DEMO Walk HR for
  approval.", button enabled; saved, toast "Leave request made for DEMO Dung Pham. It is waiting for
  approval.", row left the list. Shell check: request pending, "Their manager" step skipped, HR step active,
  manager approve refused ("This step is not waiting for you.").

### F2 Leave refusals no longer read translated text

- `_leave_plain` and its English text matching are gone. `_leave_refusal` (~line 606) decides from facts in
  `_leave_case` (~line 554): kind not allowed, payroll lock, overlap (`pb.timeoff._pb_clash`), balance
  (ledger left vs. what the day needs, with the kind's negative allowance), else a neutral sentence; an
  `AccessError` gives the access sentence. The raw message is logged at info for support.
- The failed save now runs in its own savepoint and the cache is cleared before the facts are read, so a
  half-made request is not seen as "overlap".
- Dates: the client sends the row's own day label (`day_label`, same text as the row, user's language);
  the server uses it when it is short and one line, else its own `_day_label`. Chrome's and the server's
  Vietnamese day names differ ("Thứ 3 15 Tháng 12" vs "Th 3 15 thg 12"), which is why the client sends it.
- Balance sentence is now one string everywhere (server and screen): "%(name)s has no %(kind)s left." The
  old "days left" / "hours left" variants were removed (they produced "ngày Ngày nghỉ bù" in Vietnamese).
- Tests: test_20 rewritten to facts; test_29 runs in vi_VN: no balance ("… không còn DEMO TS2 Annual nào."),
  kind not allowed, overlap with the client label and with the server label.
- Chrome vi at 1440 (HR officer): Binh Tran Paid Time Off → "DEMO Binh Tran đã có nghỉ phép vào Thứ 3 15
  Tháng 12." (same date text as the row); Chi Le Ngày nghỉ bù → "DEMO Chi Le không còn Ngày nghỉ bù nào.",
  button off. Console clean.

### F3 Two unworked shifts on one day

- `attendance_fix.py`: every row now gets `row_key` from `_row_key` (~line 711):
  person-date-kind-`s<shift>` (or `a<attendance>`, or `0`). `_item_ref` / `_pick_row` (~726/745) find the
  pressed row; `_fix_batch` keeps a list of rows per (person, date, kind). Old keys without the suffix
  still work (first row).
- Readers checked: fix_times, undo_fix, withdraw, day off, absent, leave, JS `t-key`s, bulk selection,
  focus move, the form store (`fx[rowKey]`). The JS sends `shift_id` / `attendance_id` with every item.
- Day off acts on the pressed row's shift only. Absent and Convert to leave are per day: both rows go,
  one mark / one leave even when both rows are ticked in bulk (`_day_run(per_day=True)` reuses the first
  result for the same day), and Undo brings both back.
- Saving clock times on one of the two rows clears both: once any clock record exists the engine stops
  asking about missing punches that day (older engine rule, not changed). Undo brings both back.
- Tests: test_30 (unique stable keys, day off on row 2, stale press, row 1, undo each), test_31 (absent per
  day, bulk both rows = one mark, leave whole day, both rows = one leave, undo), test_32 (fix times on row 2,
  stale shift ref, undo, manager fix "waiting" on both rows, withdraw).
- Chrome HR at 1440: An Nguyen two rows, ids `…-s267` and `…-s300`, all ids unique. Day off on row 2 → 1 row
  left, focus to row 1 tick box, Undo → 2. Absent on row 1 → 0, Undo → 2. Bulk both → toast "1 marked as
  absent", Undo → 2. Use shift times + Save times on row 2 → 0, Undo → 2. Line manager leave on row 1 → 0,
  Undo → 2. No overflow, no "Odoo", console clean.

### F4 Minor items

- Full rights: day off, absent and leave refuse `env.su` ("This must be saved by a signed-in person."), so
  the record of who did it is always true (test_33).
- Lesson (`pb_time_hub/learn_manifest.py`, en + vi): "A line manager can convert a day of their direct
  reports to leave. Nobody can mark their own day as day off, absent or leave here."
- Paid public holiday: absent and leave now get the holiday sentence ("… cannot be marked as absent." /
  "… No leave is needed.") instead of "already sorted" (test_25).
- Undo refusal is one neutral sentence for every case: "You cannot undo this." (test_13).
- Archived person: no leave kinds, single or bulk (test_34).

### Tests

| Run | Tests | Failed | Errors |
|---|---|---|---|
| Checker's base (eight suites) | 874 | 8 | 10 |
| After fix round 2 (eight suites, fresh copy) | 883 | 8 | 10 |

The 18 failing names are the same 18 listed in STAGE2_CHECK2.md (TestLeaveRules ×6, TestT3bClockPages ×4,
TestTimeoff test_03/test_05, TestWf2p6cSentBack test_01, TestTimeoff2P5Ess, TestWdgapQf3 test_02/test_05,
TestWdgapQf3Http, TestWf2p6cAskAgainHttp). Nothing new. pb_attendance_flow 98 → 107 (test_26–test_34). The
eight-suite run started just before the last change (the single balance sentence), so pb_attendance_flow +
pb_attendance_policy were run again on the final code: 174 tests, 0 failed, 0 errors (stage 1 fix-times
tests included).

### Seen, not changed (older)

- Vietnamese translations in pb_attendance_flow: "m" (minutes chip) is translated as "tôi" ("me"), so a
  chip reads "40tôi"; "late this week" is translated as "cuối tuần này" ("this weekend"). Both older; worth a
  one-line fix later.
- The approval engine's own note "Not needed: lp_has_manager is yes." on a skipped step is older wording.
- "Payobook was updated to release …" toast on every walk is from this local copy.

### Modules to release

`pb_attendance_flow` 19.0.1.8.2 and `pb_time_hub` 19.0.1.7.4 (changed this round), plus `pb_timeoff`
19.0.1.25.2, `pb_attendance_policy` 19.0.1.5.3 and `pb_close` 19.0.1.3.4 from round 1. All five need an
upgrade. Screen code changed, so the server clone check is still needed before release.
