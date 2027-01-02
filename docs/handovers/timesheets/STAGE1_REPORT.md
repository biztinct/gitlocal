# TIMESHEETS stage 1 — report: fix missing clock times on the row

Worktree `gitlocal-timesheets-poc`, branch `timesheets-s1`. Nothing committed, pushed or deployed.
Walk database kept: **`ts_s1_walk`** (local; every other database made for this stage was dropped).

## 1. What changed

| File | Change |
|---|---|
| `pb_attendance_flow/models/attendance_fix.py` (new) | `fix_times`, `undo_fix`, `withdraw_fix` RPCs on `pb.attendance.flow`; `_fix_enrich` (batched row data); `_apply_direct`, `_undo_fix`, `_fix_withdraw` and the sealed bookkeeping fields on `hr.attendance.correction`; zone label helper with zone-alias folding. |
| `pb_attendance_flow/models/attendance_cockpit.py` | Line-manager cohort = self + direct reports (company-scoped); `get_control_data` returns `zones` and `cohort_cap`; cards carry `undone`/`applied_direct`; card name read with sudo for that one record; per-card action flags and stepper guarded (see §6). |
| `pb_attendance_flow/models/attendance_exception.py` | missing_checkout rows carry `attendance_id` (the open punch). |
| `pb_attendance_flow/models/attendance_correction.py` | `reason_code` added to the write-freeze set. |
| `pb_attendance_flow/static/src/js/pb_attendance_flow.js`, `xml/pb_attendance_flow.xml`, `scss/pb_attendance_flow.scss`, `js/pbaf_icons.js` | New row, toolbar, grouping, bulk bar, states, toasts, Undo/Withdraw/Review; skeleton on first paint; 1280 px layout. |
| `pb_attendance_flow/tests/test_fix_on_row.py` (new), `tests/__init__.py` | 14 tests. |
| `pb_attendance_flow/i18n/vi_VN.po` | +108 entries. |
| `pb_wf_kit/static/src/js/wf_time_picker.js`, `xml/wf_time_picker.xml` (new), `scss/wf_kit.scss` | `WfTimeBox` + `WfTimePicker`. |
| `pb_wf_kit/i18n/vi_VN.po` | +9 entries. |
| `pb_time_hub/learn_manifest.py` | Exceptions lesson (en + vi): fix on the row, HR applies at once, others wait, Undo 10 minutes; times now `08:00 AM` style; kind names match the chips. |
| Manifests | `pb_attendance_flow` 19.0.1.4.0 → 19.0.1.5.0; `pb_wf_kit` 19.0.1.5.2 → 19.0.1.6.0; `pb_time_hub` 19.0.1.6.7 → 19.0.1.6.8. |

Time-zone helper (one, for display and for storing picked times): `hr.attendance._pb_local_tz(employee)`
(pb_hr_workforce) — employee zone, else the company calendar's zone, else UTC. It is the helper the
correction's coherence check, `_pb_local_day` and the close lock already use.

**The picker** lives in `pb_wf_kit` (`@pb_wf_kit/js/wf_time_picker`: `WfTimeBox`, `WfTimePicker`,
`clockLabel`, `wireTime`). Why: `pb_wf_kit` is the shared Workforce kit that `pb_attendance_flow`,
`pb_time_hub`, `pb_hr_workforce`, `pb_close`, `pb_schedule`, `pb_clock` and others already depend on, so
stages 3 and 4 can import it without a new dependency. Keyboard: Tab reaches the box; Enter, Space or
Arrow-down opens; arrows move in the hour/minute grids; Esc closes and returns focus; the popover service
keeps it inside the window.

## 2. Tests (check 1 and 2)

Base = clean HEAD source on a copy of the upgraded base database, the five suites together.

| | Tests | Result |
|---|---|---|
| Base (HEAD) | 293 | 1 failed, 3 errors |
| After | 307 | 1 failed, 3 errors — the same four |

Per module after: biz_approval_workflow 112, pb_attendance_flow 50 (36 + 14 new), pb_close 104,
pb_me_attendance_review 9, pb_time_hub 32. The four failures are pre-existing in `TestAttendanceFlow`
(test_04 FAIL "submitted != approved"; test_05, test_07, test_13 ERROR "No step is waiting for a
decision"): the copied demo company has a live correction approval binding the old tests do not expect.
They fail identically on the base. The log's `pb_attendance_rule` check-constraint lines appear in both runs.

New tests (`TestFixOnRow`, all pass): each of the four groups applies at once; own day refused even for HR
(waits); a line manager's save waits and `_apply_direct`, approve, state write, sealed write,
`save_correction` and the RPC door all refuse them, and they can withdraw; locked day; missing clock-out
uses the open punch (and undo restores it); midnight only for a night shift; overlap; one bad row in a
batch of three; stale row; undo by another user / after 10 minutes / after the punch changed; company
isolation by id; zone conversion and display (incl. `Asia/Saigon` = Ho Chi Minh City, one zone); sealing
and the write-freeze; the corrections panel survives a fix the reader cannot act on, the approver sees
"for me", a manager's rows use the public picture.

## 3. What the existing engine route does (not altered)

- **Line manager, No clock-in or clock-out** (≥ 15 minutes): the default route is "Their manager". When
  the manager files for their own report, the only seat is the manager, the engine's conflict rule
  refuses them, and the request has nobody else. The row shows **Stuck** with the engine's own sentence
  ("… is the only person named for this step, so nobody can approve it yet. Name a backup for them in
  People & backups, or move this one to somebody else.") and **Withdraw**. The toast says "Sent, but
  nobody can approve it yet … The row says why."
- **Line manager (or an employee on their own day), No clock-out**: adding a clock-out measures as 0
  minutes, under 15, so the engine route **applies it at once**. The row leaves as "applied"; it is not
  marked `applied_direct`. The maker can still Undo for 10 minutes.
- **Employee, own day, No clock-in or clock-out**: waits for their manager. The employee's row shows
  "Waiting for approval · <manager>" + Withdraw; the manager's row shows **"Waiting for your approval"**
  + **Review** (opens the existing composer with Approve & apply).
- HR / payroll on someone else's day: `_apply_direct`, no engine request, chatter line, Undo 10 minutes.

## 4. Browser walk (check 3, 4, 5) — headless Chrome, `ts_s1_walk`

Demo data (made in the test database only): 8 `DEMO` workers in "DEMO Walk Team" (Ho Chi Minh City),
day shift 07:30 AM – 04:30 PM, one night shift 10:00 PM – 06:00 AM, 7 missing-punch days, 1 open punch,
1 late arrival. Logins: `demo_walk_hr` (HR officer), `demo_walk_mgr` (their manager, no HR groups),
`demo_walk_emp` (DEMO Chi Le). The local password is not written here.

At 1440 px, as HR in the time hub: skeleton shown on first paint; zone line "Times follow each person's
work schedule: Ho Chi Minh City time (GMT+7)"; chips All 9 / No clock-in or clock-out 7 / No clock-out 1
/ Late arrival 1; By day and By person groups with counts; keyboard only (Tab to the box, Enter, arrows,
Enter, Tab to Done, Esc returns focus to the box, Tab to Save times, Enter) saved 07:30 AM – 04:30 PM,
the row left with the exit motion, badge 9 → 8, toast "Times saved for DEMO An Nguyen, Mon 14 Dec." with
Undo; Undo brought the row back with blank boxes; Use shift times filled 07:30 AM / 04:30 PM; the No
clock-out row showed the clock-in 07:25 AM locked and saved with one pick; an error row (05:00 PM → 08:00
AM on a day shift) showed "Clock out must be after clock in." and both boxes marked; the night row showed
"Clock out is the next day."; Tick all shown → bar "5 ticked" → Use shift times sent ONE `fix_times`
call → toast "4 saved, 1 needs a look", the bad row stayed ticked with its reason; banner, badge (3) and
chips updated without a reload; next week showed "All clear" with "See the hours grid". Error with Try
again and the over-400 notice were checked by altering the response in the browser.
At 1280 px: whole form on one line, Save times inside the row, picker inside the window.
As the manager and the employee (standalone screen): the waiting, stuck, Withdraw and Review flows above.

Every view: no console errors from this code; no page overflow; no element spilling out of the panel; no
24-hour time, raw timestamp, seconds, "ATC/" or "Odoo" in the tab text. The only browser errors were
HTTP 500s for the website logo, favicon and websocket worker file, whose files are missing from the
copied demo file store (environment, not this change).

Contrast (measured on the rendered page): lowest in the new area 5.58:1 (red kind pill); smallest text
11 px at 5.6:1 or better; muted text 6.45:1; waiting pill 6.23:1; bulk bar text 15.1:1; picker minute
buttons before an hour is picked 4.74:1 (was 3.47:1, fixed). Save times: rest 6.84:1, hover 8.75:1,
focus ring 2 px #5A4BB0 = 6.84:1 on white. The picked kind chip's count was 3.85:1 and is fixed.

## 5. PO, lesson, versions (check 6)

PO gate (Odoo's PO reader + polib marker/occurrence/duplicate check): pb_attendance_flow 494 rows,
pb_wf_kit 55, pb_time_hub 34, 0 problems, no "Odoo" in any msgstr. An exported template from the
upgraded walk database shows every new string translated; the 6 untranslated entries it lists are older
strings, untouched. Lesson updated (en + vi). Versions bumped (table above).

## 6. Found on the way and fixed (outside the row itself)

1. The corrections panel failed for a line manager once a report's correction existed (a plain user
   cannot read `hr.employee`): the card now reads the name for that record only with sudo.
2. The corrections panel and the composer failed for HR when a correction's approval request is hidden
   from them by the request rules (an employee's fix waiting for their manager): action flags and the
   stepper are now read per card and fall back to "no buttons / no stepper". Engine untouched.
3. A browser reporting `Asia/Saigon` made the header say "2 time zones": zone names are folded to one.
4. Manager/employee rows showed broken pictures: they now use the public profile picture.
5. The bulk toast miscounted rows that never reached the server; now counted in "needs a look".

## 7. Not done / open

- The old composer ("More options", "Review", late rows) still shows the record number (ATC/…) and an
  ISO date; it was kept as is in this stage.
- The hub banner above the tabs still says "missing punches · missing punch-out" (out of scope).
- Pre-existing contrast below 4.5:1 outside the new rows: late row minutes chip 3.94:1, corrections
  filter "/" hint 2.37:1, filter tab counts 4.2:1.
- No live hours preview (not required). Vietnamese screens were checked through the PO gate only, not
  walked in the browser.
- A line manager cannot get their own report's fix approved on the default route (§3). That is the route
  doing its job; a backup must be named, or HR fixes it.

## 8. Score against the design bar

7 / 10. Strong: zero dead-ends (skeleton, empty, error + retry, over-400, stale, locked, stuck — each
names the reason and the next step), one solid button per row, keyboard-complete picker, one-call bulk
with a per-row outcome toast, motion with purpose, counts that move without a reload. Short of "extreme
WOW": no hero moment beyond the exit motion and toast, the old composer behind "More options" is still
raw, and a manager's own fix can end "Stuck" by route design.

---

## Fix round 1 (18 Dec 2026, brief `STAGE1_FIX_BRIEF.md`)

Built in this worktree on branch `timesheets-s1`. Nothing was committed, pushed or deployed. Versions:
`pb_attendance_flow` 1.5.x → **19.0.1.6.0** (with migration), `pb_wf_kit` → 19.0.1.6.1,
`pb_time_hub` → 19.0.1.6.9, `pb_me_attendance_review` → 19.0.1.1.2, `pb_ess_workforce` → 19.0.1.7.4.

### Test counts (five suites: biz_approval_workflow, pb_attendance_flow, pb_close, pb_me_attendance_review, pb_time_hub)

| Run | Database | Result |
|---|---|---|
| Before (stage-1 code, snapshot) | copy of `ts_s1_walk` | **1 failed, 3 errors of 307** (the 4 old `TestAttendanceFlow` tests: 04, 05, 07, 13) |
| After (this round) | fresh copy of the same database, upgraded | **0 failed, 0 errors of 321** (+14 in `tests/test_fix_route.py`) |

The upgrade log on that copy says `pb_attendance_flow 1.6.0: correction routes {1: 'changed', 542: 'changed', 767: 'changed'}`.
`ts_s1_walk` itself was upgraded to this code at the end, with the same log line. It is ready for the next walk.

### A1. A missing clock-out waits for approval — DONE

- `attendance_correction_approval.py:135-176` `_correction_minutes` now counts the time an added clock-out adds:
  - Adjust with a new clock-out on an open punch counts new clock-out minus clock-in.
  - Create with a clock-in only counts the time from clock-in until now, capped at 24 h (`_OPEN_PUNCH_CAP_MINUTES`, :80).
  - The punch is read with sudo (:144), because the engine asks this question with the approver's rights. A line manager cannot read a report's punch, and without sudo the approval failed with "could not be applied". The walk found this.
- Proof, in `test_fix_route` 02–06 and the walk:
  - Employee's own missing clock-out: waits for their manager, who approves, and it is applied.
  - Line manager on a report: waits for HR.
  - HR on their own day: waits for another HR person, or for their own manager when they have one.
  - HR on someone else's day from the row: applied at once, with no approval request.
- `pb_me_attendance_review/review.py:209` `_waiting_for` uses the same "who" words as the row, for example "HR".
- Portal "Request a fix" (`pb_ess_workforce/controllers/portal.py:66-68, 147`):
  - "Your fix request was sent for approval." when it waits.
  - "Your fix was saved." when the route applied it.
  - Walked as `demo_walk_emp`: a full-day fix → "sent for approval", badge Submitted.

### A2. A manager's fix goes to HR; nothing ends "Stuck" on the default route — DONE

**How it was built.** No engine change. The conflict rule is untouched.

1. **The route.** The default route's single step changes from "Their manager" (`who: manager`) to an
   **adapter step** with the module's own slot `manager_or_hr`. Everything else stays the same: kind approve, minutes ≥ 15, not more
   than the old route. See `default_definition()` at :99 and the slot declared in `_approval_capabilities` at :214.
2. **Who sits in the slot.** `_approval_slot_uids` (:270) decides:
   - **The manager** (`employee.parent_id.user_id`), unless that person is one of these: the filer, the submitter, the person whose day it is, someone with no usable login, or nobody at all (`_fix_manager_can_decide`, :262).
   - In those cases, **every** active internal user with HR or payroll rights. The groups are attendance officer, attendance admin, payroll manager and HR manager (:71). The last resort is HR user, used only if none of those groups exists.
   - The filer, the submitter and the person whose day it is are taken out first (`_fix_conflict_uids`, :223; `_hr_approver_users`, :239).
   - The engine's own `_can_hold_approval_seat` filter still applies.
   - Several seats on an approve step means any one of them decides.
3. **The honest stuck case.** It happens only when truly nobody else holds HR or payroll rights. The row then says:
   "Nobody else in HR or payroll can approve this fix. Ask your administrator to give one more person HR or
   payroll rights." (`_approval_slot_missing_reason`, :284; test 07).
4. **Existing databases.** Migration `migrations/19.0.1.6.0/post-manager_fix_to_hr.py` calls `upgrade_default_routes`
   (:478). That runs one savepoint per company, through `_upgrade_default_route` (:417):
   - **Changed:** the published route still equals the old seed, ignoring titles, with the title "Their manager" or a translation of it. It gets a **new published revision** through the engine's own `validate_for_publish` + `publish`. The reason recorded is "A manager's own fix for their team now goes to HR". A binding note equal to the old one is updated.
   - **Edited:** a route the company changed is left alone and logged.
   - Running it a second time reports `current` (test 08).
5. **New companies** are seeded with the new route (`_approval_seed_default`, :388).
6. **The row.**
   - The manager sees "Waiting for approval · HR" + Withdraw.
   - HR sees "Waiting for your approval" + Review.
   - The words come from `_fix_waiting_label` (:313), used by `_waiting_who` in `attendance_fix.py:515`.
7. **The 4 old failing tests.** `TestAttendanceFlow` tests the module's own built-in approval steps, but the database's seeded route took over. Its
   `setUpClass` now switches off the correction bindings for its own transaction, with a comment that says why
   (`tests/test_attendance_flow.py:64`). No test was deleted. The route itself is now tested in `test_fix_route`.

**Why it is safe:**
- The engine still refuses the submitter, makers and subjects at decide time, and the slot never offers them.
- A changed route is never overwritten.
- Published versions stay immutable, because a new revision is published.
- The old route's behaviour is kept wherever the manager can decide.
- Proof:
  - Test 04: the manager cannot approve it, either through the request or through `_apply_direct`. hr2 approves it, and it is applied with source "correction".
  - Test 05: a manager's missing punch goes to HR and is approved there.
  - Walk as `demo_walk_mgr`: the toast says "Sent for approval: DEMO Hoa Dang, Mon 14 Dec." The row says "Waiting for approval · HR" + Withdraw, with no "Stuck". As `demo_walk_hr`, the same row shows "Waiting for your approval" + Review.

### B1. Privacy — DONE

- `attendance_fix.py:505, 592-593` `_may_read_field`: the legal given name and the team code are sent only when the reader
  may read that field.
- The `_card` avatar uses the public profile for people who are not officers (`attendance_cockpit.py:251`).
- Test 09: a line manager never receives the legal given name or the barcode. HR does.

### B2. Undo for 10 minutes — DONE

- **The toast** stays 8 seconds and pauses while the mouse is on it or it has keyboard focus (`pb_attendance_flow.js:36, 650`).
  - It is our own timer on a sticky toast.
  - The hook now waits until the toast is drawn. The first version missed it, and the walk caught that.
  - Walk result: the toast was still there after 9.5 s with the mouse on it, and gone 9 s after the mouse left.
- **The line.** One quiet line at the top of the Exceptions tab: "Saved in the last 10 minutes · N".
  - It opens a short list: person, day, times, a "Waiting" pill, and Undo (XML :55-73).
  - It is fed by the server (`recent_fixes`, `attendance_fix.py:996`, also sent with the screen data).
  - It survives a reload, and disappears when empty or when the 10 minutes run out (checked every 15 s).
  - Walk results:
    - HR saves An Nguyen and the line shows "· 1".
    - After a reload it is still "· 1", and the list shows "DEMO An Nguyen Mon 14 Dec 07:30 AM – 04:30 PM Undo".
    - After Undo the line has gone and the row is back.

### B3. Undo of a clock-out fix — DONE

- `_undo_fix` (`attendance_fix.py:296`) refuses when the clock-in changed after the fix, using the new field `fix_prev_check_in`, stored at :934.
- It restores the punch's earlier source exactly.
- It refuses, in plain words, a fix that someone else has already approved.
- Test 10.

### B4. Night shift — DONE

- A clock-in after midnight on a night shift moves to the next date (`_fix_file`, :855-868).
- The same time in and out is refused (:879).
- A record longer than the company's limit is refused with "That makes 16.5 hours in one clock record. A record can be at most 16 hours, so check the times." (:890-896). The limit is the attendance rule's open-clock-out hours, or 16 by default.
- The row shows the hint "Clock in and out are after midnight." (XML :222).
- Test 11. Walk results on Lan Do's night shift:
  - 12:30 AM – 06:00 AM shows the after-midnight hint.
  - The same time shows "Clock out must be after clock in."
  - Khanh Bui 07:25 AM → 11:55 PM shows the 16.5-hour sentence.

### B5. Smaller items — DONE

- **Load error.** Only a server's own plain sentence is shown, never an address or a technical name (`js:320`).
  - Walk with a forced crash: "The exceptions could not be loaded · Check your connection, then try again." No web address, and no product name of the base system.
  - A forced UserError shows its own sentence.
- **"See the hours grid"** now works. The hub passes `onOpenLens` to the Exceptions lens (`pb_time_hub/static/src/xml/time_hub.xml:54`). Walk: in an empty week, pressing it switches to Hours grid.
- **Zone label.** It uses the offset on the row's own date (`_zone_label`, :412). Test 12: Sydney shows GMT+10 in June and GMT+11 in December.
- **Daylight-saving refusals** (`_utc`, :425-445). Test 12 uses Sydney:
  - 4 Oct 2026, 02:30 does not exist and is refused.
  - 5 Apr 2026, 02:30 happens twice and is refused.
- **`undo_fix`** gives one error per bad id: "This fix could not be found." (:954-975). Test 13.
- **Vietnamese.** These are now translated: saved reason labels (:173), day names (:446), and city or zone words (babel). Test 14.
- **Focus ring.** Every control in the row now has the same ring: 2 px #5A4BB0, 2 px offset, no shadow. That covers tick, name, time boxes, Use shift times, reason, Save times, More options and the recent line.
  - Measured in the walk after the focus transition settles.
  - The earlier "3 px white" reading was the browser caught in the middle of that transition.
  - #5A4BB0 on white is 6.84:1.
- **Minutes by keyboard.** In `pb_wf_kit/static/src/js/wf_time_picker.js:82-95`:
  - Each grid has one tab stop.
  - Arrows move inside a grid.
  - Enter on an hour jumps straight to the minutes.
  - Walk: there was one tab stop per grid, and after Enter on an hour the focus was in the minutes.

### B6. Saving 400 rows — DONE (partly faster); timing reported

- `fix_times` now loads the people, the exceptions, and the waiting and locked sets **once** for the whole batch (`_fix_batch`, :699).
- Each row still has its own savepoint and every check.
- Measured as `demo_walk_hr`, with 400 new DEMO people and 400 missing-punch rows saved in one call, all applied, rolled back afterwards:

| | Run 1 | Run 2 |
|---|---|---|
| Before | 56.7 s | 56.4 s |
| After | 50.1 s | 49.5 s |

That is about 12 % faster. The remaining ~125 ms a row is the clock record write itself and the hours and overtime it recalculates. Batching that would mean dropping the per-row savepoints, so it was left as is.

### C. Words, lessons, translations

- **Lesson.** `pb_time_hub/learn_manifest.py:170, 216` (en + vi) now says:
  - a team manager's fix goes to HR;
  - a missing clock-out waits in the same way;
  - the row shows "Waiting for approval · HR";
  - the last 10 minutes are listed with Undo.
- **Module descriptions** were updated: the 1.6.0 paragraph in `pb_attendance_flow`, and `pb_wf_kit`.
- **`vi_VN.po`** has every new string, with `odoo-python` / `odoo-javascript` markers.
- **Translation file check.** All files passed polib and the system's own translation file reader. There is no "Odoo" in any msgstr, no placeholder mismatches and no empty translations. Files checked:
  - `pb_attendance_flow`
  - `pb_ess_workforce` (vi_VN + vi)
  - `pb_wf_kit`
  - `pb_time_hub`
- **Chrome walk.**
  - Pages walked:
    - `demo_walk_mgr` at 1440 and 1280.
    - `demo_walk_hr` at 1440 and 1280.
    - `demo_walk_emp` at 1440, plus the portal at 1280.
  - Every page: no overflow, no 24-hour times, no web addresses, no "Odoo", and no console errors.
  - The employee's own fix → "Waiting for approval · DEMO Walk Manager". After Withdraw, the line is cleared.
  - Screenshots were deleted, and the temporary databases were dropped.

### Not done / open (owner may want to know)

1. **The "small fix" rule still applies to everyone's own day.** A change of under 15 minutes is applied at once by the route's own condition. One example is nudging your own clock-in by 10 minutes. This is the company's route setting, which an administrator can change on the route screen. Making "never your own day" absolute would mean changing that condition or the engine, which needs an owner decision. Added clock-outs are no longer affected, because they now count their real length.
2. **Undo of a fix that the route applied** marks the fix refused, but its approval request still reads "applied". This is an older detail (check finding 14), and it was left as is.
3. **Portal wording.** The portal form still says "This goes to your manager" and "Send to my manager". That is true for an employee with a manager. For someone with no manager it goes to HR instead. Not changed in this round.
4. **The Time hub is for HR only.** A line manager uses the Attendance screen, which is unchanged and was walked.

---

## Fix round 2 (18 Dec 2026, brief `STAGE1_FIX2_BRIEF.md`)

Built in this worktree on branch `timesheets-s1`. Nothing was committed, pushed or deployed. No engine change:
`biz_approval_workflow` and `pb_close` are untouched (`git diff HEAD` empty for both).

Versions this round: `pb_attendance_flow` 19.0.1.6.0 → **19.0.1.7.0** (new migration `migrations/19.0.1.7.0/post-own_day_waits.py`),
`pb_ess_workforce` 19.0.1.7.4 → **19.0.1.7.5**, `pb_me_attendance_review` 19.0.1.1.2 → **19.0.1.1.3**,
`pb_time_hub` 19.0.1.6.9 → **19.0.1.6.10**. `pb_wf_kit` unchanged this round (19.0.1.6.1).

### A. A fix to your own day always waits — DONE

**How it was built.** The definition language allows one "only when" rule per step and has no OR
(`biz_approval_workflow/models/definition.py:565`, `condition_holds`). So the cleanest equivalent is a combined
fact in this process's own adapter, not an engine change:

- `_fix_own_day` (`pb_attendance_flow/models/attendance_correction_approval.py:220`): true when the person whose day
  it is filed the fix (`create_uid`), is the user sending it now, or sent the latest request. Each source can only
  turn the answer to "yes", never hide an own-day fix. The superuser account is ignored.
- Three facts in `_chain_facts` (:252): `minutes` (unchanged), **`own_day`** ("A fix to their own day", shown to the
  approver) and **`needs_check`** = own day OR minutes ≥ 15 ("Their own day, or 15 minutes or more", marked
  `internal`, so the approver sees `own_day` and `minutes` instead) (:268, :275).
- The default step's rule is now `needs_check = yes` (`_route_condition`, :118; `default_definition`, :146). The
  approver slot is unchanged: the manager, or HR when the manager cannot decide, never the person themselves.
- `_approval_context` (:283) hands the engine the fact labels, so the route line reads
  "Included: Their own day, or 15 minutes or more is yes." instead of the key (the walk showed "needs_check is yes").
- The under-15-minutes rule still applies to fixes made for somebody else.

**Every door is covered**, because every door files through the same fact: the row (`fix_times`), More options /
composer (`create_correction` + submit), the backend form, the portal Request a fix (incl. clock-in only), and
removing an open clock-in.

**Upgrade.** `_upgrade_default_route` (:596) recognises the old default ("Their manager") **and** the round-1 default
("Their manager, or HR", plain 15-minute rule), ignoring step titles and labels written in any installed language,
and publishes a new revision through the engine's own `validate_for_publish` + `publish`. An edited route is left
alone and logged (`'edited'`). Binding notes equal to either shipped note are updated. The 1.6.0 migration calls the
same function, so a live database (at 1.4.0) goes straight to the final route in one revision; the 1.7.0 migration
then reports `current`.

**Proof.**
- `tests/test_fix_route.py`:
  - test_15 (:493): the STAGE1_CHECK2 finding 2 cases now wait: a 14-minute later clock-out on your own day
    (composer), a new 14-minute punch, removing your own open clock-in (0 minutes), a 07:30–07:44 AM missing
    punch on the row, and HR's own 5-minute fix (never seated to HR themselves). Nothing moves before approval.
  - test_16 (:546): portal clock-in only, 10 minutes ago → `submitted`, seated to the manager.
  - test_17 (:573): a manager's 5-minute fix for a report **still applies at once** (`own_day` no, `needs_check` no).
  - test_01 and test_08 (:147, :301): the new rule; the old and round-1 defaults are upgraded, edited ones left
    alone, a second run changes nothing.
- Migration on a copy put back to the live state (module at 1.4.0, company 1 on the old route with the Vietnamese
  title "Quản lý của họ", company 542 edited to 30 minutes, company 767 on the old English route, one stuck fix):
  log `correction routes {1: 'changed', 542: 'edited', 767: 'changed'}` from the 1.6.0 script, then
  `{1: 'current', 542: 'edited', 767: 'current'}` from 1.7.0, and `stuck fixes moved {'moved': 1, ...}`. Company 1's
  new step reads "Quản lý trực tiếp hoặc Nhân sự", company 767's "Their manager, or HR". The moved fix got 36 HR seats.
- Browser (`demo_walk_emp`, own day Tue 15 Dec, 07:30–07:40 AM on the row): toast "Sent for approval: DEMO Chi Le,
  Tue 15 Dec.", row "Waiting for approval · DEMO Walk Manager" + Withdraw. Portal clock-in only (10 minutes ago):
  stored `submitted`, request `pending`, facts `own_day = true`, `minutes = 10`.

### B1. Review shows local times, never UTC — DONE

- One helper, `_fix_review_times` (`attendance_correction_approval.py:417`): day `Mon 14 Dec`, times `07:30 AM` in
  the person's own zone via `hr.attendance._pb_local_tz`, the zone label, and for a waiting adjust the time it replaces
  ("07:25 AM → 07:00 AM"). A time on another date carries that date.
- **Inbox chips** (`_approval_detail`, :464): Day, Minutes, Clock in, Clock out, Time zone. The request title now
  reads "Attendance fix · DEMO Giang Vo · Thu 17 Dec" (`_chain_title`, :245). Walk: the inbox drawer showed
  "Day: Thu 17 Dec · Clock in: 07:30 AM · Clock out: 04:30 PM · Time zone: Ho Chi Minh City time (GMT+7)".
- `pb_me_attendance_review/review.py:468` no longer replaces those chips with its own `%H:%M:%S UTC+0700` stamp.
- **Composer opened for review** (state is not draft): a read-only summary (kind, Clock in, Clock out, zone, reason)
  instead of the editable boxes (`xml/pb_attendance_flow.xml:412`; data from `get_correction`,
  `attendance_cockpit.py:513`). The heading is the person's name and `Tue 15 Dec`, never the ATC number. The day's
  punches list shows `07:25 AM → 04:30 PM` (`get_day_punches`, :552, now on `_pb_local_tz` too). The draft
  composer's boxes were not rebuilt.
- Test 22 (:725). Walk at 1440 and 1280 as manager and HR: no ISO date, no seconds, no 24-hour time, no "ATC/".

### B2. Approved but could not be saved — DONE

- `_waiting_who` (`attendance_fix.py:519`, branch at :528): request approved with a block reason → `failed`.
  The sender reads the reason + "Withdraw it, then save times that fit."; anyone else reads
  "… DEMO Walk Manager can withdraw it and save times that fit."
- Row: pill **Approved, not saved** + the sentence; no Review button (XML :172). Composer: the same sentence on top,
  and no Approve or Refuse button (`attendance_cockpit.py:522`). Approving from the composer now shows that sentence
  as a warning instead of "Done." (`js:924`). The engine's sentence is now "This fix was approved, but it could not be
  saved: …".
- Test 21 (:694). Walk: manager saved DEMO Dung Pham (set to age 16) 06:00 AM – 08:00 PM; HR approved; HR's toast and
  row: "This fix was approved, but it could not be saved: DEMO Dung Pham is under 18: daily working time is capped at
  8 h (Vietnam Labor Code). This day totals 14.0 h. DEMO Walk Manager can withdraw it and save times that fit." The
  manager's row ended "… Withdraw it, then save times that fit." + Withdraw; Withdraw gave back the empty form.

### B3. Administrator and own day without a route — DONE

- `_approval_can` (`pb_attendance_flow/models/attendance_correction.py:154`): own filing and own day are refused for
  submitted → approved before the administrator exception. Only the superuser account (the system itself) is above
  it. No documented rule broke: the only rule that excepted administrators was this method's own docstring, now
  rewritten to the owner's rule.
- Test 20 (:666): an administrator with attendance-manager rights files an own-day fix with no route: `can_approve`
  false, `action_approve` refused, punch unchanged; another officer approves it.

### B4. Minors

| Item | Status | Where / proof |
|---|---|---|
| Step title and label in the company's language after the upgrade | DONE | `_route_words` (`attendance_correction_approval.py:573`): the language the old title was written in, else the company's own language, where a translation exists; else English. Test 19 (:637), and the migration copy above. |
| Lesson and module description true about small fixes and own day | DONE | `pb_time_hub/learn_manifest.py:170-171` (en + vi): HR's fix to someone else's day applies at once; a team manager's fix goes to HR unless it moves under 15 minutes; a fix to your own day always waits, however small. `pb_attendance_flow/__manifest__.py` 1.7.0 paragraph. |
| Portal says who it really goes to | DONE | `pb_ess_workforce/models/ess_workforce.py:354` `fix_to_manager`; template `views/portal_templates.xml:315, 333`: "This goes to your manager… / Send to my manager" when the person has a manager with a login who is not themselves, else "This goes to HR for approval… / Send for approval"; draft flash "Saved. HR will add the times and review it." (`controllers/portal.py:135`). Walk: Chi Le saw the manager wording, DEMO Walk HR (no manager) the HR wording. |
| Bound the date range a crafted `fix_times` can scan | DONE | `_fix_windows` (`attendance_fix.py:719`, `FIX_SCAN_DAYS = 31` at :70): the shared reads run per window of at most 31 days covering only the days named; the cohort is checked per (person, day) (:831). Test 23 (:774): a 2020 item plus a current item: every scan ≤ 31 days, the 2020 row refused, the other saved. |
| Fixes already stuck before the upgrade | PARTLY (engine limit) | `reseat_stuck_fixes` (`attendance_correction_approval.py:682`), run by the 1.7.0 migration. **Blocked** fixes (nobody could be named) move to the new route through the engine's documented `move_to_published` (nobody decided yet, details unchanged). **Sender-only** fixes (a line manager's own fix on the old route: the request is open and its only seat is the sender) have no documented engine door; they are left as they were, counted in the log as `sender_only`, and must be withdrawn and sent again. Test 18 (:590) covers both. **Walk database: 0 correction requests of either kind** (log `{'moved': 0, 'left': 0, 'sender_only': 0}`). |

### Tests (the five suites)

Final run on a fresh copy of `ts_s1_walk` (`ts_f2_final`, now dropped), with the final code,
`-u` of the touched modules and `--test-tags /biz_approval_workflow,/pb_attendance_flow,/pb_close,/pb_me_attendance_review,/pb_time_hub`:
**0 failed, 0 error(s) of 330 tests.**

| Module | Before stage 1 | Round 1 | Round 2 (final) |
|---|---|---|---|
| biz_approval_workflow | — | 112 | 112 |
| pb_attendance_flow | — | 64 | 73 (+9: tests 15–23 in `test_fix_route.py`) |
| pb_close | — | 104 | 104 |
| pb_me_attendance_review | — | 9 | 9 |
| pb_time_hub | — | 32 | 32 |
| **Total** | 293 (1 failed, 3 errors) | 321, all green | **330, all green** |

An earlier round-2 run (before the last small edits: route-line wording, the
"approved, not saved" toast and buttons) was also 330 green. The `pb_attendance_rule`
check-constraint ERROR lines in the log are the known, pre-existing noise from its own
negative tests, not failures.

### Translations

`pb_attendance_flow/i18n/vi_VN.po` 470 entries (+12, two existing entries got their python reference),
`pb_ess_workforce/i18n/vi_VN.po` 322 and `vi.po` 139 (+2 each). polib: no duplicates, nothing untranslated,
no placeholder mismatch, no "Odoo" in any msgstr. Checked on the walk copy in Vietnamese: day "Th 5 17 thg 12",
zone "Giờ TP Hồ Chí Minh (GMT+7)", chips "Ngày / Phút / Giờ vào / Giờ ra / Múi giờ", the rule
"Ngày của chính họ, hoặc từ 15 phút trở lên".

### Chrome walk (headless system Chrome, `playwright-core`, browser zone Asia/Ho_Chi_Minh)

On a copy of `ts_s1_walk` upgraded to this code. HR, manager and employee at 1440; boards and review forms of all
three at 1280 as well. Every page: no "Odoo", no ISO date, no seconds, no 24-hour time, no "ATC/", no page overflow,
no console error from this code (the copy's missing-file 500s were filtered). Contrast on the new review summary:
kind 6.84:1, labels and zone 4.76:1 (12 px), times 17.26:1. Screenshots were looked at and deleted.

Seen: employee's own small fix waits for the manager; manager's Review shows the read-only summary and approves;
manager's fix for a report → "Waiting for approval · HR"; HR's Review → summary → Approve & apply → applied;
young worker → "Approved, not saved" with the reason on row, toast and form; Withdraw; the approvals inbox drawer with
local chips and the plain rule line; the portal wording both ways and a clock-in-only portal fix waiting.

Not walked: the Vietnamese screens in the browser (server words checked in a shell, above).

### Modules whose files changed in the whole of stage 1 (for the release command)

`pb_attendance_flow`, `pb_wf_kit`, `pb_time_hub`, `pb_me_attendance_review`, `pb_ess_workforce`

(`biz_approval_workflow` and `pb_close` are unchanged; they are only part of the test run.)

### Still open (owner may want to know)

1. Sender-only stuck fixes from before the upgrade (B4 last row) stay stuck until the sender withdraws them. The live
   databases were not counted (no server access in this round); the migration log line `sender_only` will say how many.
2. The review stepper still lists every HR name in one paragraph (owner confirmed "HR = everyone with HR or payroll
   rights"); the row and the inbox title say "HR".
3. The portal week header still shows `2026-12-14 → 2026-12-20` and its fix form still takes typed `HH:MM` times
   (older screen, out of this round's scope).
4. The draft composer's editable boxes still take the stored value (kept as asked: not rebuilt).
