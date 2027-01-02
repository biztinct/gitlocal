# Timesheets stage 2: third independent check (after fix round 2, the last round)

- **Checked:** 19 Dec 2026, by an independent checker (brief: `STAGE2_CHECK3_BRIEF.md`).
- **Code:** the stage 2 work, still uncommitted, in the worktree `gitlocal-timesheets-poc` (branch
  `timesheets-s2`), on top of origin/19.1 `756f83790`.
- **Modules checked:** pb_attendance_flow 19.0.1.8.2, pb_time_hub 19.0.1.7.4, pb_timeoff 19.0.1.25.2,
  pb_attendance_policy 19.0.1.5.3, pb_close 19.0.1.3.4.
- **Rules followed:** nothing committed, pushed or deployed; no server touched; no product code changed.
  Local databases used: `ts_s2c3_*` only. `ts_s2_walk` and `or8_walk` were used only as templates.

## Verdict: **ship** (after the rebase step in finding 1)

Everything round 2 was asked to fix holds when I try to break it:

- **F3, the row identifier (the live stage 1 risk).** Days with two and three unworked shifts load for
  HR and the line manager, every row has its own identifier, and every action finds the right row.
  Day off acts on one shift. Absent and leave clear the whole day with ONE record, and Undo brings every
  row back. Time fixes, Undo, Withdraw and fixes that were waiting before the upgrade all still work.
  Odd or forged identifiers are refused cleanly.
- **F1.** In a company on leave paths, the line manager's box now says "Goes to <HR> for approval", the
  button works, and the request goes to HR. Where the manager would be approving their own filing, the
  box, single row, bulk and a direct call all refuse, and nothing at all is left behind (no leave, no
  approval request, no mail, no activity, no live notification).
- **F2.** The plain sentences now work in Vietnamese, decided from facts. Dates match the row.
- **F4.** All five small items hold.
- **Pay, access, upgrade, Chrome, translations, white-label:** all hold (details below).

What I found is small: one release step that must be done, and six minor items that can follow later.
None of them can change pay, and none saves anything wrong.

---

## Findings, most serious first

### 1. Main has moved: the rebase will conflict in pb_timeoff. **Must be done before release** (a step, not a product fault)

- **What I did:** compared this work with the current origin/19.1 (`c830d8607`) using a dry merge
  (`git merge-tree`, nothing written).
- **What happened:** two conflicts:
  - `pb_timeoff/__manifest__.py`: main is now at **19.0.1.26.0** (January openings, already live).
    This work says **19.0.1.25.2**, which is LOWER than main. Released as is, it would be a version going
    backwards.
  - `pb_timeoff/i18n/vi_VN.po`: both sides added Vietnamese lines.
  - Main also changed `pb_leave_setup` (19.0.1.9.0), which this work reads for leave paths
    (`_lp_conflict_uids`, `_lp_facts`). I did not see any change to those functions, but my tests ran
    on the older base.
- **What should happen:** at the rebase, set pb_timeoff to **19.0.1.26.1** (or higher), keep both sets
  of Vietnamese lines, and re-run the pb_timeoff and pb_attendance_flow suites on the rebased code.
- **How sure:** high.

### 2. Another company's officer can learn a person's name through the leave check. Can follow later

- **What I did:** as an HR / time off officer who works only in a second company, I called the leave
  check (`leave_preview`) with the id of a person in the first company and a leave kind id.
- **What happened:** it answered "DEMO ACC3 Roster worker cannot take DEMO ACC3 paid leave." The other
  two lookups (`leave_kinds`, `leave_kinds_many`) and all three actions refuse this caller correctly.
- **Why:** for an officer, `_leave_mode` returns 'officer' without checking the person's company, and
  `leave_preview` checks the leave kind (and names the person) before the leave module's own company
  check runs.
- **Reach:** only by a hand-made call (the screen never sends it); it gives a name, not pay or leave
  data. A curious officer could list names of another company by trying ids.
- **What should happen:** the same refusal as the other lookups ("You cannot request leave for this
  person."). One line: in `_leave_mode`, require `emp.company_id` to be one of `self.env.companies` for
  officers too.
- **Where:** `pb_attendance_flow/models/attendance_day_actions.py:74-93` (`_leave_mode`), `:493-495`
  (`leave_preview`).
- **How sure:** high (reproduced by call).

### 3. Box and save disagree when the HR team on a leave path has nobody in it. Can follow later

- **What I did:** leave-path company, "Manager only" kind, the line manager filing. The HR team
  (HR lead) row exists but its person and pool were cleared.
- **What happened:** the box says "Goes to DEMO F1Q mgr for approval." with the button enabled. Pressing
  it says "Nobody is set up to approve this leave yet. Ask the person who looks after approvals."
  Nothing is saved. Single, bulk and a direct call all refuse alike; only the box is wrong.
  (With no HR lead row at all, the box blocks correctly.)
- **Why:** the engine returns no people and no "block" issue for an empty row; `_route_block` only
  refuses on an issue of level "block".
- **Also:** in every blocked leave-path case the approver line names the manager themself ("Goes to
  <manager> for approval") although the route would skip them. It shows next to the block sentence, so
  it confuses more than it misleads.
- **What should happen:** treat an included step with no people as "nobody is set up".
- **Where:** `attendance_day_actions.py:694-697`.
- **How sure:** high (reproduced by call; not walked in Chrome).

### 4. Leave counted in hours on a day with two shifts: the box looks at the first shift. Can follow later

- **What I did:** a person with shifts 06:00–09:00 and 13:00–17:00, a kind counted in hours, HR filing.
- **What happened:**
  - The box on row 2 showed the amount for the FIRST shift ("1 hour"); the saved request was the
    second shift's 4 hours (correct).
  - After row 2 was converted, the box on row 1 said "already has leave on Tue 1 Dec." and disabled the
    button, although saving row 1 works.
- **Why:** `leave_kinds` and `leave_preview` are not told which shift the row is for, so `_leave_hours`
  uses the day's first shift; the save uses the row's own shift.
- **Reach:** only kinds counted in hours, on days with two or more shifts.
- **Where:** `attendance_day_actions.py:344, 482` (`row=None`), JS `_loadPreview` (no `shift_id`).
- **How sure:** high.

### 5. A day already sent to payroll: the box does not say so. Can follow later

- **What I did:** locked a day (`pb.wf.lock`) and opened the leave box for it.
- **What happened:** the box says "Goes to … for approval" with the button enabled; saving refuses with
  "This day is already sent to payroll. Reopen it in Close & send to payroll first." Nothing is saved.
  Day off and absent refuse the same way. (English and Vietnamese both correct.)
- **What should happen:** the box should show the payroll sentence before the button is pressed.
- **How sure:** high.

### 6. Smaller notes. Can follow later

1. **Old-style identifiers are accepted, not refused.** An identifier without the shift part (from a
   browser tab opened before the upgrade) acts on the first row of that person, day and kind. The brief
   asked for a refusal. In practice this is harmless: before the upgrade a day with two shifts blanked
   the whole list, so an old tab can only hold one-shift days. Every malformed reference (text, list,
   negative, another day's shift, another person's shift, a missing punch id) is refused cleanly with
   "Someone already dealt with this day.", nothing changed. `attendance_fix.py:745-758`.
2. **"Extra Hours" kind gives the general sentence.** "This leave could not be saved. Open Time off to
   see why." The real reason (not enough extra hours) is in the server log. The kind is still offered in
   the list. Works as designed for an unknown case, but this one case is common enough to name.
3. **A raw connection message once appeared in the leave box** ("Connection to
   "/web/dataset/call_kw/pb.attendance.flow/leave_preview" couldn't be established or was interrupted"),
   in English with a technical address, on a Vietnamese screen, while my machine was running two test
   suites. I could not make it happen again. The box shows any call error as is (`_err`). Older pattern.
4. **The date text sent by the screen is echoed into the sentence as given** (up to 40 characters).
   The screen prints it as plain text, so it is harmless; noted only.

---

## Checked and holding

### F3: two and three unworked shifts on one day (shell, then Chrome)

| Check | Result |
|---|---|
| Screen loads as HR and as line manager, 2 and 3 shifts | yes; 2 and 3 rows, all identifiers unique (`emp-date-kind-s<shift>`) |
| Whole week, both roles | 5 rows, 5 unique, none without identifier |
| Day off on the middle of 3 shifts | only that shift cancelled; Undo restores it |
| Day off on shifts 1 and 3 in one call | two marks, those two shifts cancelled; Undo both restores |
| Absent on row 3 of 3 | one mark, all 3 rows gone for HR and manager; Undo brings 3 back |
| Bulk absent on all 3 rows | one mark (same id for all three results); Undo brings 3 back |
| HR leave on row 2 of 3 | one leave, approved, covers the whole day; all rows gone; Undo cancels it, 3 back |
| Manager leave, bulk on all 3 rows | one leave (waiting), all rows gone for both; Undo cancels it |
| Manager day off / absent | refused ("You cannot change the roster…", "Only HR or payroll…") |
| Fix times on row 3 (HR) | applied, all rows gone; Undo brings 3 back |
| Manager fix on row 2 | waiting, all 3 rows show waiting; HR absent then refused ("A fix … is already waiting"); Withdraw clears it |
| Forged / odd references | all refused cleanly, nothing changed (see 6.1) |
| A fix waiting **before** the upgrade | made with the base code, then upgraded: rows still show "waiting" for manager and HR; HR approved one (applied, punch created); manager withdrew the other; the day came back |
| Other readers | Close & send to payroll works per person-day (not per shift), so its keys stay unique; the manager's Attendance review page does not use this identifier; Time hub only counts rows |

### F1: leave paths (shell, each case: box, single row, bulk, residue)

| Case | Box | Single | Bulk | Route / residue |
|---|---|---|---|---|
| Path company, "Manager only" kind, line manager, HR = HR officer | "Goes to … hr", enabled | waiting | waiting ×2 | only "The HR team" step, held by HR; manager approve refused ("This step is not waiting for you."); HR approve validates |
| Path company, two-step kind, line manager | "Goes to … hr", enabled | waiting | waiting ×2 | "Their manager" skipped, HR active |
| Path company, HR-only kind, line manager | enabled | waiting | waiting | HR active |
| HR team = the manager alone ("Manager only", two-step) | blocked, "You cannot approve leave you file…" | refused | refused | 0 leave, 0 request, 0 event, 0 message, 0 mail, 0 activity, 0 notification, 0 mark, **no live notification** after commit |
| HR team row empty | **enabled** (finding 3) | refused "Nobody is set up…" | refused | nothing saved |
| Officer filing, two-step / HR-only, officer is the only HR | blocked | refused | refused | nothing saved (unchanged behaviour) |
| No-path company, manager, two-step / manager-only kind | blocked | refused | refused | nothing saved |
| No-path company, manager, HR-only kind | enabled | waiting | waiting | "HR lead" step |
| The box itself | — | — | — | leaves **nothing** behind in any case (counts before/after identical) |

### F2: plain sentences, English and Vietnamese (shell; Chrome for the box)

| Case | English | Vietnamese |
|---|---|---|
| No balance | "X has no DEMO F2P annual left." | "X không còn DEMO F2P annual nào." |
| Overlap (half-day leave, row stays) | "X already has leave on Mon 30 Nov." | with the screen's label "… vào Thứ 2 30 Tháng 11." (same as the row) |
| Kind not allowed | "X cannot take DEMO F2P Foreign." | "X không được nghỉ loại DEMO F2P Foreign." |
| Day sent to payroll | "This day is already sent to payroll. Reopen it in Close & send to payroll first." | translated |
| No access (manager, report's report) | box: "You cannot request leave for this person."; save: "You cannot change this person's days." | both translated |
| Unexpected leave-module refusal | general sentence, raw text logged | general sentence |
| Unexpected crash (simulated) | "This row could not be saved. Try again.", full error logged | translated |

- No English fragments in the Vietnamese sentences; no doubled words. All new sentences of round 2
  are in `vi_VN.po` (holiday, "nobody is set up", "signed-in person", "You cannot undo this.").
- Without the screen's label, the server writes "Th 2 30 thg 11" (shorter Vietnamese style). The screen
  always sends its own label, so the screen is consistent.

### F4

1. Day off, absent and leave run with full rights (`sudo()` and the superuser) are refused: "This must
   be saved by a signed-in person." Undo under full rights is refused too.
2. Lesson (English and Vietnamese): "A line manager can convert a day of their direct reports to leave.
   Nobody can mark their own day as day off, absent or leave here." True to the code.
3. Paid public holiday: absent and leave now give "This day is a public holiday, so it stays paid. It
   cannot be marked as absent." / "… No leave is needed." (also in Vietnamese).
4. Undo: one sentence for someone else's mark, an unknown id, text, empty and true/false:
   "You cannot undo this."
5. Archived person: leave kinds, bulk kinds, the box and saving all refused, for HR and manager.

### Pay re-check (shell, real clock rules, VN zone)

- Paid public holiday, roster-only worker **and** weekly-pattern worker: day off, absent, HR leave and
  manager leave all refused with the holiday sentences; pay figures identical before and after.
- Absent on an ordinary day: no pay figure changes, the absence list is unchanged, no blocker appears.
  Undo returns everything exactly.
- Day off and paid leave on an ordinary day, then Undo: exact return (paid leave moved paid days 2 → 3
  and paid leave days 0 → 1 while it stood).

### Access re-check

Shell, as each user, for day off, absent, leave, the three leave lookups, undo and the list:

| Caller | Result |
|---|---|
| Employee, own day | refused for all; list shows their own row with no action links |
| Manager of another team | refused for all; their list is empty for this person |
| User in another company | refused for all, **except** `leave_preview` names the person (finding 2) |
| Portal user | "Attendance Control is for internal users." for every call |

Over a real web call (server on my copy): every private method in this work (`_leave_one`,
`_route_block`, `_pick_row`, `_row_key`, `_day_off_one`, `_absent_one`, `_day_run`,
`_pb_file_for_report`, `_pb_preview_request`, `_pb_apply_kinds_for`, `_pb_report_gate`) is refused.
Day marks cannot be created or written by hand, and a line manager cannot read them.

### Upgrade

- `or8_walk` copied, brought to the base code (origin/19.1 `756f83790`), then copied twice: one
  upgraded again with the base code, one with the new code, five modules each.
- Warnings 733 and 733; once file paths and memory addresses are set aside, **0 differ**. 0 errors.
- Installed versions match the manifests (1.8.2 / 1.5.3 / 1.3.4 / 1.7.4 / 1.25.2).

### Chrome (headless system Chrome, 1440 px, my copy `ts_s2c3_walk` on the new code)

A leave-path company ("DEMO CHR"), HR officer and line manager, a person with 2 unworked shifts on
Mon 14 Dec and 3 on Tue 15 Dec.

- **HR, English and Vietnamese:** 9 rows, 9 unique ids. Day off on row 2 of Mon → 1 row left, Undo → 2.
  Absent on a Tue row → all 3 gone, Undo → 3. Tick the 3 Tue rows, bulk absent → toast "1 marked as
  absent" ("1 ngày được đánh dấu là vắng mặt"), Undo → 3. Use shift times + Save times on row 3 → all
  gone, Undo → 3. Leave box sentences correct ("You cannot approve leave you file…" for kinds where HR
  is the only approver; balance sentences per kind).
- **Line manager, English and Vietnamese:** rows show only "Convert to leave". Two-step kind:
  "Not taken from a balance. Goes to DEMO CHR hr for approval." ("Gửi đến DEMO CHR hr để duyệt."),
  button enabled; saved, toast "Leave request made … It is waiting for approval.", both Mon rows left,
  Undo → 2. Bulk leave form "9 of 9 can take this".
- No sideways overflow; console clean on all four walks; no "Odoo", no raw dates, codes or JSON on
  screen; Vietnamese pages have no English labels left.
- The server log shows older, unrelated errors on this local copy (missing file-store images; a
  `biz_access` / `pb_me_portal` warning at login). Not from this work.
- All screenshots made by this check were deleted.

### White-label

- No "Odoo" in any translated text of the three translation files, in the screen code or in the new
  Python sentences. Placeholders match in every new Vietnamese line.

### Test suites (the eight, by name)

Base run: origin/19.1 `756f83790` for the five modules; new run: this work. Both on copies of
`or8_walk` brought to the base code, all eight modules upgraded with the tests on.

| Module | Base tests | New tests |
|---|---|---|
| biz_approval_workflow | 112 | 112 |
| pb_attendance_flow | 73 | 107 |
| pb_attendance_policy | 64 | 67 |
| pb_close | 104 | 104 |
| pb_ess_workforce | 139 | 139 |
| pb_me_attendance_review | 33 | 33 |
| pb_time_hub | 36 | 36 |
| pb_timeoff | 285 | 285 |
| **Total** | **846: 8 failed, 10 errors** | **883: 8 failed, 10 errors** |

- **The same 18 tests fail by name on both** (older, not from this work): TestLeaveRules ×6,
  TestT3bClockPages ×4, TestTimeoff test_03 and test_05, TestTimeoff2P5Ess, TestWdgapQf3 test_02 and
  test_05, TestWdgapQf3Http, TestWf2p6cAskAgainHttp, TestWf2p6cSentBack test_01.
- **Tests that differ between the runs:** only the 37 new ones (TestDayActions ×34, TestDayActionsPay
  ×3), all passing. No test was removed.
- Matches the fixer's claim (883, same 18).

---

## Not checked

- The rebased code (finding 1): my runs are on the base `756f83790`, not on the current main.
- The final server clone check (styling changed; still needed before release).
- Phone widths and contrast (not changed in round 2; checked in check 2).
- Close & send to payroll in the browser (code and shell only).
- Live data reach: which live companies are on leave paths with an empty HR team (finding 3), which use
  kinds counted in hours with split shifts (finding 4).
- Very large bulk calls (hundreds of rows) for speed.
- The employee's own view in Vietnamese.

## Databases and files

- **Dropped, with their file stores:** `ts_s2c3_upb`, `ts_s2c3_upa`, `ts_s2c3_upn`, `ts_s2c3_tb`, `ts_s2c3_tn`,
  `ts_s2c3_pre`, `ts_s2c3_walk`.
- **Kept:** none of mine. `ts_s2_walk` and `or8_walk` were only copied from. I did not touch any `ts_s3*`
  database.
- **Housekeeping note:** at the start I wrote two small config files (`base.conf`, `new.conf`) at the
  top of the shared scratch folder, which earlier checkers had also used, and re-extracted five
  modules into the shared `base` folder there with byte-identical content. My own work then moved to a
  separate `c3` folder. No other session's script refers to those two config files.
