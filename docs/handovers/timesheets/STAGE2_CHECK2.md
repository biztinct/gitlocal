# Timesheets stage 2: second independent check

- **Checked:** 19 Dec 2026, by an independent checker.
- **Code:** the stage 2 work, not yet committed, in the worktree `gitlocal-timesheets-poc` (branch `timesheets-s2`). It sits on top of origin/19.1 `756f83790`.
- **Modules:**

  | Module | Version |
  |---|---|
  | pb_attendance_flow | 1.8.1 |
  | pb_timeoff | 1.5.3 |
  | pb_attendance_policy | 1.3.4 |
  | pb_time_hub | 1.7.3 |
  | pb_close | 1.25.2 |

- **Rules followed:**
  - Nothing was committed, pushed or deployed, and no server was touched.
  - No product code was changed.
  - The only local databases used were `ts_s2c2_*`, and all of them have been dropped.
  - `ts_s2_walk` was only used as a template to copy from. It was not changed.

## Verdict: **fix first**

The work is safe for pay, and access is held tightly. Undo is exact, locked days are refused, and the fingerprint does not move when there are no marks.

Two new faults should still be fixed before release:

1. **A line manager in a company that uses leave paths cannot convert a single row to leave.** The preview wrongly says nobody can approve it and greys out the button. Yet saving through bulk (or by direct call) works, and the request is routed correctly.
2. **The plain-English refusal sentences only work in English.** A Vietnamese reader gets the generic "could not save" text.

A serious **older** fault also came to light (stage 1, live on all five databases). One person with two unworked shifts on the same day makes the whole Exceptions screen go blank. Stage 2 adds a related weakness to that case.

---

## Findings, most serious first

### F1. False "blocked" leave preview for line managers in leave-path companies. NEW. Should fix.

- **What I did:**
  - In a shell on a copy of the walk database, I gave the DEMO company a leave path with "Their manager" then the HR team.
  - As the line manager, I called `leave_preview` and then `convert_to_leave` for a direct report's "No clock-in or clock-out" day.
- **What happened:**
  - The preview returned `blocked` with "You cannot approve leave you file, and nobody else is set to approve it…".
  - The screen code disables "Convert to leave" whenever the preview is blocked (`leaveStop` / `canConvert`).
  - Saving the same request by call worked, and it was correct:
    - The request is waiting.
    - The step "Their manager" is skipped with the reason "Not needed: lp_has_manager is yes".
    - The request goes to the HR team.
    - The manager cannot approve it ("This step is not waiting for you").
  - Bulk convert has no preview, so from the bulk bar the same manager can file what the single row refuses.
- **Cause:**
  - `_route_block` builds an unsaved draft with `Leave.new(vals)`, and that draft has no `create_uid`.
  - On the draft, `_lp_conflict_uids` therefore only holds the employee's own user. The manager is not seen as the filer, the manager step does not count as "missing", and `lp_has_manager` comes out differently from the saved request.
  - The draft and the saved request disagree, so the preview shows a block that the real save does not have.
- **What should happen:** the preview should judge the route the same way the save will. Two options:
  - give the draft the filer as `create_uid` (or evaluate the route as the filer); or
  - work out the conflict from the current user when the record has no id.
- **Also affected:** an HR officer who is also the person's leave manager would hit the same false block.
- **Where the check is correct:** in a company on the plain default route, both preview and save refuse correctly, and nothing is created.
- **Where:**
  - `pb_attendance_flow/models/attendance_day_actions.py:560` (`_route_block`, draft without filer)
  - `pb_leave_setup/models/leave_path_adapter.py:40` (`_lp_conflict_uids` reads `create_uid`)
  - `pb_attendance_flow/static/src/js/pb_attendance_flow.js:996-1004` (`leaveStop`, `canConvert`)
- **How sure:**
  - High for the server-side mismatch, which I reproduced by call with both results recorded.
  - Medium-high for the greyed-out button. I inferred that from the screen code. I did not walk a leave-path company in Chrome, because the walk company uses the native two-step route.
- **Next step:** check which live companies use leave paths. In those companies, the single-row "Convert to leave" for managers is unusable until this is fixed.

### F2. Plain refusal sentences only match English text. NEW. Should fix.

- **What I did:** I opened the leave box in Vietnamese as HR for a person with no balance in a counted leave type. I then confirmed the same case in a shell.
- **What happened:**
  - English: "DEMO Dung Pham has no Compensatory Days left." (good).
  - Vietnamese: the generic "Không thể lưu đơn nghỉ phép này. Hãy mở Nghỉ phép để xem lý do." The underlying message was already translated ("Bạn không có quyền phân bổ…"), so the English keyword match in `_leave_plain` never matches it.
  - The overlap sentence does work in Vietnamese, but it uses the date style "Th 4 2 thg 12". The row on the same screen uses "Thứ 4 16 Tháng 12".
- **What should happen:** classify the refusal before it is translated. For example, check the allocation or balance directly, or run the call with `lang='en_US'` and only translate the final sentence. Use one date style throughout.
- **Where:** `pb_attendance_flow/models/attendance_day_actions.py:505-541` (`_leave_plain`).
- **How sure:** high.

### F3. Two unworked shifts on one day blank the whole Exceptions screen. OLDER (stage 1, live on all five). Serious. Stage 2 adds a related fault.

- **What I did:** I published two shifts on the same day for one person and left both without clock times. Then I opened Exceptions as HR and as the line manager.
- **What happened:**
  - The whole screen was empty: no rows, no error box, nothing to click.
  - It happens on the base code (origin/19.1) as well as the new code.
  - Turning the second shift back into a draft brought the screen back.
  - On the server side, both rows come back with the same `row_key` (`emp-date-kind`). The screen uses that as the list key (`t-key="rowKey(x)"`), and a repeated key stops the list from drawing.
- **Stage 2 part (new):** "Mark as day off" on such a day cancels only the first shift. `_day_row` takes the first matching row, and the batch rows are keyed by `setdefault`. The second shift stays published and still counts as an absence.
- **What should happen:**
  - The row key should include the shift (or otherwise be unique), so the screen never goes blank.
  - "Day off" should cancel every unworked shift of that day, or refuse with a clear sentence.
- **Where:**
  - `pb_attendance_flow/models/attendance_fix.py:643` (`row_key`)
  - `pb_attendance_flow/models/attendance_day_actions.py:161` (`_day_row`)
  - `attendance_fix.py:758` (`batch['rows'].setdefault`)
- **How sure:** high for the blank screen (reproduced on both codes in Chrome). Medium on the exact cause (strong evidence, but not proven by a code change).
- **Reach:** unknown. I did not look at live data to see whether anyone has split shifts.

### F4. Minor points. NEW.

1. **"via" recorded wrongly under server code.**
   - When `_day_off_one` runs under `sudo()` or as superuser, the mark says `via='roster'` even though nobody with roster rights did it.
   - Example: a payroll manager's call made with `.sudo()` records the payroll manager as `marked_by` but `via='roster'`.
   - Only server code can reach this, not a remote call. Low impact, but the audit field is misleading.
   - Where: `attendance_day_actions.py:729`. Sure: high.
2. **Lesson wording.**
   - "Nobody can change their own day here" is not true: a person's own time fix is allowed and goes for approval. It should say that nobody can mark their own day as off, absent or leave here.
   - "their own team" means direct reports only, and the lesson should say so.
   - Where: `pb_time_hub/learn_manifest.py:193`. Sure: high.
3. **Holiday refusal sentence.**
   - "Mark as day off" on a paid public holiday gets the clear "This day is a public holiday, so it stays paid…".
   - "Mark as absent" and "Convert to leave" on the same day get "Someone already dealt with this day. The list will refresh."
   - Normally the row is hidden on holidays, so this only shows up from a stale screen or a direct call.
   - Where: `attendance_day_actions.py:183/194`. Sure: high.
4. **Undo can hint that a record exists.**
   - Undoing someone else's mark says "Only the person who did this can undo it."
   - An unknown id says "This could not be found."
   - This tells someone that a given id exists. Very low risk.
   - Where: `attendance_day_actions.py:798-805`.
5. **`leave_kinds_many` still lists leave kinds for an archived direct report.** Converting is then refused correctly. Negligible.

### F5. Observations and older behaviour (not faults of this work)

- **Half-day public holiday:** pay already counts a holiday from 1–5 pm as a whole paid holiday day. Stage 2 now hides the whole-day row to match pay. That is consistent, but the older pay rule may not be what HR expects.
- **Past days filed by managers:** these are always allowed (`refuse=False`), and HR gets an alert. This is known to the owner.
- **Native two-step companies:** the filing manager is also the first approver ("Goes to DEMO Walk Manager first, then HR"). This is known to the owner (FR1.7).
- **Phone width (390 px):** there is no sideways scroll on the page itself, but the row and the leave box are clipped inside (about 76 px), and names are cut off. This programme is desktop-only according to the shared notes.
- **The "What's new" panel** shows a raw "2026-09-03 17:29:17" date. This is older.
- **`ts_s2_walk` versions:** the installed versions there are lower than the final manifests. The manifests were raised at 12:09, after its last upgrade at 12:02. My walk copy was upgraded to the final code before I walked it.

---

## Checked and holding

### Pay safety (shell probes, each rolled back, DEMO company)

- **P1, paid public holiday:**
  - The row is hidden.
  - Day off is refused with the public-holiday sentence. Absent and leave are refused.
  - In a mixed bulk call, the holiday rows are refused and the other rows are done.
  - Holiday days and paid days are unchanged.
  - Undo puts everything back exactly as before.
- **P2, collective holiday:** the row is listed and day off is allowed. Pay drops only the absence.
- **P3, holiday in another company:** the row stays and the person gets no holiday pay (correct).
- **P3b, holiday on a calendar the person does not use:** the row stays and holiday days are 0 (correct).
- **P5, absence set to "review":** an absent mark removes only that day's review blocker and nothing else.
- **P6:**
  - Absent, day off and paid leave, each followed by undo, return to exactly the same state as before.
  - Undo of a two-step leave the manager has already approved is refused with "Already being approved…".
- **P7, locked day:**
  - All three actions are refused with "This day is already sent to payroll…".
  - Undo after the lock is also refused.

### Fingerprint

- I copied the walk with no live marks and computed the pay fingerprint with the base code and with the new code: 17 people × 3 periods = 51 values. **0 differ.**
- An absent mark changes the fingerprint, and undo restores the original.

### A1, who can mark a day off or absent

Tested on one person's Tuesday:

| Caller | Result |
|---|---|
| The employee, on their own day | refused |
| Line manager | refused ("You cannot change the roster for this person.") |
| HR manager | allowed |
| Payroll manager | allowed |
| Attendance admin | allowed |
| Attendance officer | allowed |
| HR on their own day | refused |
| Another company, including a forged company list | refused |
| Portal user | refused |

Other inputs:

- A shift id sent in the request is ignored, and the server's own shift is used.
- A worked day, a "late" row and a bad person id are all refused.
- The audit trail records the real user, the reason and the note. Undo is recorded too.

### A2, who can convert to leave

- A manager filing for a direct report:
  - The request is waiting and filed by the manager ("Filed by …").
  - It is marked as backdated, and HR gets a "Time off entered for a day that has gone" task.
  - The manager can undo it, which cancels the request.
- These are refused:
  - own day
  - a report's report
  - a former report
  - an archived report
  - a person in another company
- The refusal sentence is identical for a person who does not exist and for a person who is not a report, so it gives nothing away. This holds for every role tested: employee, payroll manager, HR manager and attendance officer.
- A counted leave type with no balance is refused in a plain sentence, and nothing is created.
- Half-day morning leave keeps the row. A full-day convert over it is refused with the overlap sentence.
- A day with no shift, a worked day and a future day are all refused.

### Over a web call (server on the copy)

- Every private method is refused remotely.
- Nobody can create or write day marks directly.
- Direct shift writes and cancels are refused for payroll manager, HR manager and line manager.
- Public methods correctly refuse employee, portal, payroll manager and HR manager where they should.

### Stage 1 by call

- HR fix applied and undone.
- Manager fix waiting and withdrawn.
- Own-day fix waiting and withdrawn.

### B5 and B6, hiding rows by the person's own day

- Sydney day and night workers: converting Tuesday hides only Tuesday.
- Vietnam and New York workers with approved leave on Tuesday: only Tuesday is hidden.
- An employee's own waiting request hides that day.

### Chrome

Headless Chrome, on my copy `ts_s2c2_walk` upgraded to the final code. Roles: HR, HR manager, payroll manager, line manager and employee. Widths: 1440 and 390.

**Links and bulk buttons by role:**

| Role | Links on a row | Bulk bar |
|---|---|---|
| HR | all three | all three |
| HR manager | day off and absent | day off and absent |
| Payroll manager | day off and absent | day off and absent |
| Line manager | Convert to leave | Convert to leave |
| Employee | "More options" only | none |

**General checks:**

- Nothing spills sideways at 1440.
- The console is clean.
- Reading the screen text found no technical names and no "Odoo".
- The public holiday on Thu 17 Dec: that person's row is not listed.

**Leave box:**

- The balance line reads "5 days left now, 4 days after approval".
- A type with no balance gets a plain sentence and the button is greyed out.
- The route line reads, for example, "Goes to the HR team for approval."

**Contrast:**

| Element | Contrast |
|---|---|
| Labels | 5.48:1 |
| Say line | 8.13:1 |
| Quiet links | 6.45:1 |
| Primary button | 6.84:1 |
| Bulk text | 12.30:1 |

**Keyboard and focus:**

- The focus ring is 2 px #5A4BB0.
- Day off works from the keyboard, and focus moves to the next row.
- The recent-list button reads "Undo" and has the spoken label "Undo, DEMO Lan Do, Tue 15 Dec".
- Choosing "Other" with no note asks for a note.

**Bulk:**

- The leave form reads "6 of 6 can take this" and "Convert 6 to leave". Esc returns focus.
- Bulk absent reads "6 marked as absent, 1 needs a look", with the row sentence. Undo works.

**Manager and payroll manager:** their flows and undo work.

**Vietnamese:** every label, box, message and bulk text is translated, apart from F2.

### Translations

- No translated text in the 3 translation files contains "Odoo".
- Every new on-screen string is in the translation files.

### Upgrade

- I upgraded the 5 modules from the base code to the new code.
- Warnings: 733 before and 733 after. Once file paths are set aside, there are **0 new warnings or errors**.
- The installed versions match the manifests.

### Test suites

- The base run used origin/19.1 `756f83790` for the five modules, after a full upgrade plus `pb_me_attendance_review`.

| Module | Base tests | New tests |
|---|---|---|
| biz_approval_workflow | 112 | 112 |
| pb_attendance_flow | 73 | 98 |
| pb_attendance_policy | 64 | 67 |
| pb_close | 104 | 104 |
| pb_ess_workforce | 139 | 139 |
| pb_me_attendance_review | 33 | 33 |
| pb_time_hub | 36 | 36 |
| pb_timeoff | 285 | 285 |
| **Total** | **846: 8 failed, 10 errors** | **874: 8 failed, 10 errors** |

- **The same 18 tests fail by name on both, so they are older and not from this work:**
  - TestLeaveRules ×6
  - TestT3bClockPages ×4
  - TestTimeoff test_03, test_05
  - TestWf2p6cSentBack test_01
  - TestTimeoff2P5Ess
  - TestWdgapQf3 test_02, test_05
  - TestWdgapQf3Http
  - TestWf2p6cAskAgainHttp
- **The 28 new tests all pass:** TestDayActions and TestDayActionsPay.
- **Which tests differ between runs:** only the 28 new ones.

---

## Not checked

- The Close board in the browser (checked in code and by shell only).
- F1 in Chrome for a leave-path company (checked by call and in code only).
- Processes that deduct collective leave.
- The timing of a very large bulk call (for example, 400 rows).
- The final server clone check.
- Live data reach:
  - which companies use leave paths (F1);
  - whether anyone has split shifts on the same day (F3).
- Contrast at 390 px.
- Bulk leave done with the keyboard only.
- The employee's view in Vietnamese.

## Databases

- **Dropped, with their file stores:**
  - `ts_s2c2_base`
  - `ts_s2c2_tb`
  - `ts_s2c2_ta`
  - `ts_s2c2_upb`
  - `ts_s2c2_up`
  - `ts_s2c2_walk`
  - `ts_s2c2_fp`
- **Kept:** none of mine. `ts_s2_walk` was used only as a template and was not changed.
- **Screenshots:** all the screenshots this check made have been deleted.
