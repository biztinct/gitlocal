# TIMESHEETS stage 3 — second independent check (merged code, after fix round 1)

Checked: branch `timesheets-s3`, commit `4ef3f8e00` on top of `origin/19.1` `69537d1ad`.
Checker: independent agent, 19–20 Dec 2026, local system `~/odoo19` only. No commit, push,
deploy or server contact. No product file changed. This file is the only file written.

## Verdict: **ship**

Nothing found blocks release.

- **Pay is identical.** In 3 months of data for 10 test people, origin/19.1 and the merged
  code give the same numbers for 40 stored pay rows, 40 live pay rows, 780 stored shift
  calculations and 128 clock punches.
- **The merge is sound.** Stage 2's Exceptions actions work on the merged code. The test
  suites give the same results, except for one test that fails because of the test machine
  (see section 3).
- **The new exceptions list now matches what pay counts** for every person who has
  attendance rules.

Before release, write release notes for findings 1, 3 and 4. Before release, also count the
live people in finding 1, because that count decides whether finding 1 needs an owner decision.

## Findings, most serious first

### 1. People with NO attendance rules whose own zone differs from their schedule now see shifted times — can follow later (owner decision; count live first)

- **What I did.** I created "DEMO Zone No Rules Drift". The person's own zone is Sydney. The
  work schedule is in Ho Chi Minh City time. The person has no attendance rules. I compared
  the screens on origin/19.1 and on the merged code.
- **What happened.** Timeline, the day view and the Excel clock cells now show this person's
  times 3 or 4 hours later. There were 69 changed Excel clock cells and 137 changed
  person-days in total (together with finding 3's person). The day view shows the shift as
  11:00 AM – 08:00 PM. On origin/19.1 it showed 08:00 AM – 05:00 PM, which matches the
  schedule. Days, hours and exceptions did not change. Pay did not change: pay does not use
  clock data for people without rules.
- **What should happen.** This is what the agreed rule says: the person's own zone comes
  before the work schedule. For a person whose own zone is set wrongly, the result is worse
  than before. The first check (N1) assumed everyone has rules. This is the case that remains.
  - If live has no such people, nothing needs to happen.
  - If it does, the owner chooses one of two options. Option 1: correct those people's own
    zone. Option 2: put the schedule before the person's own zone when the person has no
    rules.
- **Where.** `pb_hr_workforce/models/hr_attendance.py:66` (the order is own zone, then
  schedule, then company) and `pb_attendance_policy/models/attendance_zone.py:43` (falls back
  to the order above when there are no rules).
- **Confidence.** High that this is how the code behaves. I did not count the live people.
- **New or older.** New in stage 3.

### 2. Portal "Request a fix" for a night shift (10:00 PM in, 06:00 AM out) fails AND leaves a broken draft behind — can follow later (fix soon)

- **What I did.** I posted the fix form as an employee with clock-in 10:00 PM and clock-out
  06:00 AM.
- **What happened.**
  - The employee gets the error page "The check-out cannot be before the check-in."
  - A DRAFT correction is still saved. Its clock-in is 16 Dec 15:00 UTC and its clock-out is
    15 Dec 23:00 UTC.
  - The employee's week table then shows "Draft" for that day.
  - Every retry adds another broken draft. My test made ids 44 and 49.
- **What should happen.** A clock-out earlier than the clock-in should count as the next day,
  as the office composer already does. If the request is refused, nothing should be saved.
- **Where.**
  - `pb_ess_workforce/models/ess_workforce.py:416-430`: `_parse_wall_clock` has no roll to the
    next day. The correction is created before `action_submit` raises the error.
  - `pb_ess_workforce/controllers/portal.py:172`: the error is caught and the error page is
    rendered without a rollback, so the draft is committed.
- **Confidence.** High. Reproduced twice.
- **New or older.** Older (the typed boxes behaved the same). It is the night-shift edge case
  the brief asked about.

### 3. After a person's rules change, screens re-read past weeks in the NEW rules' zone while Excel keeps the old zone — can follow later

- **What I did.** I took "DEMO Zone Sydney Rules Night" (rules in Sydney time) and switched
  the person to Ho Chi Minh City rules. Then I re-read the past weeks.
- **What happened.**
  - Timeline and the day view now show the past nights as 05:55 PM – 02:03 AM (Ho Chi Minh
    City time).
  - The Excel file still shows 09:55 PM (Sydney), because it reads each shift's own rules.
  - The stored shift calculations keep Sydney rules.
  - So screens and Excel disagree by 4 hours for periods before the change.
  - Days, hours and exceptions did not change.
  - In this case pay was held back for an overtime reason, so I could not compare pay amounts.
    Pay reads each shift's rules, as Excel does.
- **What should happen.** Past days should be shown in the zone of the rules that applied to
  them (the shift's rules), as pay and Excel do.
- **Where.** `pb_attendance_policy/models/attendance_zone.py:30-43` uses the current rules.
  `pb_time_hub/models/time_review.py:455` (Excel) uses the shift's rules.
- **Confidence.** High for the display difference. Not measured for pay amounts.
- **New or older.** New in stage 3. Display only.

### 4. Locked (closed) days move for night and early workers whose rules zone differs from their own zone — can follow later (release note)

- **What I did.** I worked out which day the CLOSE lock guards for every attendance (679 in
  total) under the old and the new code. I then locked single days and tried to change
  attendances.
- **What happened.**
  - 197 of 679 attendances now fall on a different lock day: Drift Night 69, Z2 Clock Night
    Drift 58, UTC Early 70.
  - Example: a check-in on 14 Sep at 14:53 UTC. The old code guarded 15 Sep (Sydney day). The
    new code guards 14 Sep (the rules and pay day).
  - With only 15 Sep locked: old code blocked the change, new code allows it.
  - With only 14 Sep locked: old code allowed the change, new code blocks it.
  - So it flips both ways at release.
- **What should happen.** The new direction is the right one: it matches the day pay uses.
  At release, a closed period can gain or lose one boundary night for these people. Add a
  release note. Avoid releasing in the middle of a close if possible.
- **Where.** `pb_close/models/wf_lock.py` `_local_day` (it now calls the shared zone function).
- **Confidence.** High.
- **New or older.** New in stage 3. Intended.

### 5. A fix request made before the upgrade shows different clock words after it — can follow later (release note)

- **What I did.** Under origin/19.1 I made a waiting fix for Drift Night: 10:00 PM – 06:00 AM,
  typed in the old Sydney zone and stored as 11:00 – 19:00 UTC. Then I upgraded the database.
- **What happened.**
  - The reviewer sees "Thu 10 Dec, 06:00 PM – 02:00 AM, Fri 11 Dec, Ho Chi Minh City time
    (GMT+7)". The moment is the same and the day is right, but the clock words differ from
    what the employee typed.
  - Approval still worked.
  - The final approver was refused because the fix overlaps a real attendance. The refusal
    text is the standard one and shows a US date with a UTC time: "…already checked in on
    12/10/2026 02:55:00 PM". The refusal text is older behaviour.
- **What should happen.** Acceptable. Tell reviewers that fixes waiting at release for people
  whose zone moved will read in the new zone.
- **Confidence.** High.
- **New or older.** The clock-word change is new. The refusal wording is older.

### 6. Small items — can follow later

| Item | Where | New or older |
|---|---|---|
| Lock refusal lists days as "15 Sep 2026" (`%d %b %Y`), not the one shared day format ("Tue 15 Sep 2026") | `pb_close/models/wf_lock.py:284` | older line, kept by stage 3 |
| Portal fix form with a tampered day shows raw Python text "time data 'not-a-day' does not match format '%Y-%m-%d'" | `pb_ess_workforce/controllers/portal.py:172` (`ValueError` in `_ERRORS`) | older, tamper only |
| A typed time that bypasses the lists gets "Enter a time as HH:MM, for example 08:30." (24-hour wording) | `pb_ess_workforce/models/ess_workforce.py:445` | older, tamper only |
| Portal "Draft" badge contrast is 4.2:1 (needs 4.5:1) | `pbme-badge--draft` | older |
| Stale comments still describe the old zone order ("person → company schedule → UTC") | `pb_attendance_flow/models/attendance_exception.py:259`, `pb_time_hub/models/time_format.py:11`, `pb_ess_workforce/models/ess_workforce.py:124` | new (comments only) |
| Extra Hours leave refusal is generic: "This leave could not be saved. Open Time off to see why." | stage 2 leave preview | older (stage 2) |
| One focused element in the day-view drawer (the search box) had no outline or shadow I could detect. It may use a parent focus style. Not confirmed | day-view drawer | unconfirmed |

## What I checked and what happened

### Upgrade (item 5)

- **Base copy.** I copied `or8_walk` and upgraded it to origin/19.1 (`ts_s3c2_b0`). This took
  36 minutes, with no ERROR.
- **Merged code.** I copied that and upgraded all 9 changed modules to the merged code
  (`ts_s3c2_up`). This took 2,208 s (36.8 min) on a heavily loaded machine (4 or more other
  Odoo jobs from other agents running). The upgrade succeeded, with no ERROR or CRITICAL line.
- **Warnings.** These differ from base only by file path (the base tree used a symlinked
  folder). There are no new warnings.
- **Walk copies.** Both walk copies also upgraded cleanly: w2 from `ts_s2_walk`, w3 from
  `ts_s3_walk`.
- **Versions.** All 9 manifests are above base: pb_attendance_flow 1.9.1,
  pb_attendance_policy 1.6.0, pb_clock 1.6.5, pb_close 1.4.0, pb_ess_workforce 1.7.7,
  pb_filter_kit 1.5.2, pb_hr_workforce 4.27.1, pb_time_hub 1.8.1, pb_wf_kit 1.7.1.

### Zone rule (item 2) — origin/19.1 vs merged code, 28 Sep to 20 Dec 2026

**Test data.** I used the builder's 9 DEMO zone people and added these:

- "DEMO Z2 Clock Night Drift": own zone Sydney, Ho Chi Minh City rules, night shifts. Its 128
  punches come in through the time-clock path.
- 4 waiting leaves.
- A waiting fix made under the old rule.

I compared three databases:

- base code: generated and measured;
- merged code: upgraded from base;
- merged code after recalculating every shift.

| Measure | Result |
|---|---|
| Stored pay rows (40) | 0 different |
| Live pay calculation (40) | 0 different |
| Stored shift calculations (780) | 0 different |
| Time-clock punches: state, work day, record (128) | 0 different |
| Day of each punch on Timeline | 0 changed (calculated rows already use the roster day) |
| Hours per day and per week | 0 changed |
| Zone shown on screens vs zone pay uses | new code: the same for all 10 people. Old code: day zone differed for 7 people, shown zone for 3 |
| Shown times | 137 person-days changed, 2 people: Sydney Rules Night (correct: now the pay zone) and No Rules Drift (finding 1) |
| Excel clock cells | 69 changed, No Rules Drift only |
| Exceptions | old 134, new 101 |
| Recalculating under the merged code | 141 ok, 639 refused. Base has the same refusals for the same reasons (483 "overtime already entered", 156 "publish the roster…"). After recalculation, results are identical to the merged code before recalculation |

**Exceptions, both directions.** The builder's "36 gone / 14 new" is on their data. On mine:

| Person | Removed | Added | Old vs pay | New vs pay |
|---|---|---|---|---|
| Z2 Clock Night Drift | 27 | 16 | disagreed | matches |
| Drift Night | 18 | 7 | 20 exceptions, pay counts 9, only 2 overlap | matches |
| UTC Early | 18 | 7 | disagreed | matches |

- **Removed exceptions.** These were false "missing punch" days. The punch fell on the
  neighbouring day in the person's own zone.
- **Added exceptions.** These are real absent or one-punch days that pay counts.
- **The new list is the right one.** For every person with rules, it matches pay's absent and
  one-punch days exactly.
- **One exception.** Sydney Rules Night on Sat 3 Oct (daylight-saving night) shows
  Missing/Missing. This is the engine issue the builder already knows about.
- **People without rules** have exceptions that pay does not count, because pay does not use
  the clock for them. This is expected.

**Stage 1 and stage 2 actions under the new rule.** I ran these through a script inside a
transaction and rolled it back afterwards.

| Action (for the drift worker) | Typed | Stored |
|---|---|---|
| HR "fix times", missing clock-out | 06:00 | 23:00 UTC 15 Dec (= 06:00 next day in Ho Chi Minh City) — right |
| Missing punch | 22:00 / 06:00 | 15:00 / 23:00 UTC — right |
| Mark day off | — | applied to "Wed 16 Dec" — right |

In Chrome, the drift night rows read 10:00 PM – 06:00 AM and the clock-in reads 09:58 PM.

**Waiting-leave hide.** The 4 test leaves fell on days that already had clock-ins, so the hide
was never triggered. From the code: leave times use the employee's own zone with 08:00–17:00
calendar hours, which maps to the same day in the rules zone. Risk exists only for night
calendars. **Not proven.**

### Fix round and portal (item 3)

- **First-check items, Chrome on w3:**
  - N3: day view lowest contrast 4.76.
  - N6: the focus tile count matches the drawer. Tile 8 vs "8 of 9 clocked in"; review 3 vs
    "3 of 4".
  - N7: every Excel sheet says "Period: Mon 28 Sep 2026 to Sun 4 Oct 2026". Dates are real
    dates (`ddd d mmm yyyy`), times are `hh:mm AM/PM`, durations are `[h]:mm`.
  - N8: in/out visible at 390 px.
  - N9: "+1" marks are shown.
- **Vietnamese words:** "m" → "ph" and "late this week" → "đi muộn trong tuần này" are
  present. The 3 changed `vi_VN.po` files have no duplicates, no untranslated entries and no
  "Odoo".
- **Portal fix form, direct POSTs as DEMO Chi Le:**

| Input | Result |
|---|---|
| 12:00 AM | stored as 17:00 UTC the day before — right |
| 12:30 PM | 05:30 UTC — right |
| 12:05 PM | 05:05 UTC — right |
| lower-case "pm" | accepted |
| no AM/PM; hour 13; hour 0; minutes 75; AM/PM "XX"; text hour; minutes only; clock-out without AM/PM | all get "Pick the hour and AM or PM for the clock-in/out time." — right |
| old typed 08:30 | accepted |
| old typed 25:99 | older 24-hour message (item 6) |
| future day | refused |
| empty reason | refused |
| no times | saved as a draft (by design) |
| someone else's `employee_id` posted | ignored; filed for self — right |
| 10:00 PM → 06:00 AM | finding 2 |
| junk day | raw Python error (item 6) |

- **Zone line:** "Ho Chi Minh City time (GMT+7)". The week label reads
  "Mon 14 Dec – Sun 20 Dec 2026".
- **Drifted portal user** (own zone Sydney, Ho Chi Minh City rules): the zone line says Ho
  Chi Minh City. 10:00 PM is stored as 15:00 UTC. The clock page shows 09:58 PM. All
  consistent.

### Day view (item 4)

- **Totals.** HR officer, 3 weeks × 4 focus choices (all, with entries, needs review, over
  the limit) × 7 days = 84 combinations. The people on each tile match the day's clocked rows,
  and all six totals are equal: 0 differences.
- **Access, checked by calling the server directly:**

| Who | Result |
|---|---|
| HR officer | allowed |
| Line manager, other team's manager, employee, drifted employee, portal user | "The Time hub is restricted to attendance officers." |
| Officer from another company | 0 rows, no name shown |
| Same officer forcing the other company | "Access to unauthorized or invalid companies." |

Raw punches are refused for the other company, the portal user and the other team's manager.

### Merge and tests (item 1)

**Stage 2 actions in Chrome on the merged code** (w2, HR officer, English, 1440 px):

- 12 rows with 12 unique ids, so row keys include the shift.
- Day off on the second of two Monday shifts removes one row. Undo restores it.
- Absent on a Tuesday with 3 shifts removes all 3. Undo restores them.
- Bulk absent: "1 marked as absent", then undo.
- Fix times "Use shift times" saves, then undo.
- The leave sentences are plain English.
- The zone line reads "Times follow each person's work zone: Ho Chi Minh City time (GMT+7)".
- A row with a waiting fix shows "Waiting for approval · DEMO C2X mgr" and no actions (by
  design).
- Console clean. No 24-hour time, ISO date, US date or "Odoo" on the panel.

**As line manager:**

- Only "Convert to leave" and "More options" are offered.
- The preview says "Goes to DEMO C2X hr for approval".
- Converting gives "Leave request made … waiting for approval. Undo", and undo restores it.
- The bulk leave form shows "10 of 10 can take this".
- Console clean.

**Vietnamese, same panel:**

- 12 rows. Days read "Th 2 14 thg 12". Actions read "Chuyển thành nghỉ phép · Đánh dấu là
  ngày nghỉ · Đánh dấu là vắng mặt · Thêm lựa chọn".
- No English left, no overflow, scan clean.
- I did not re-run the Vietnamese click-through: my walk script used the wrong day pattern and
  I stopped it. English covered the actions.

**Zone ladders in stage 2 code:** `attendance_day_actions.py:439` uses `_fix_tz`, which reads
the shared zone function. I found no second zone order in stage 2 code.

**Full suites** (`--test-enable`, on an `or8_walk` copy, origin/19.1 vs merged), counted by
tests started:

| Module | base | merged |
|---|---|---|
| biz_approval_workflow | 112 | 112 |
| pb_attendance_flow | 107 | 107 |
| pb_attendance_policy | 67 | 75 |
| pb_clock | 115 | 115 |
| pb_close | 104 | 104 |
| pb_ess_workforce | 139 | 139 |
| pb_hr_workforce | 50 | 50 |
| pb_me_attendance_review | 33 | 33 |
| pb_time_hub | 36 | 52 |
| pb_timeoff | 288 | 288 |
| pb_wf_kit | 17 | 17 |
| pb_filter_kit | 0 | 0 |
| **Total** | **1,068: 17 failed, 15 errors** | **1,092: 18 failed, 15 errors** |

- **Failing only on the merged code:**
  `TestDisableHttp.test_02_catch_up_with_the_windows_program`.
  - It is skipped on base, because the base tree has no `tools/attendance_connector` folder
    next to the module.
  - On merged it fails with "400 HTTPS required", the same as `test_01` and
    `TestConnectorHttp`.
  - That is the test machine, not the merge.
- **The 32 failures common to both:**
  - `TestConnectorHttp` ×5
  - `TestDisableHttp.test_01`
  - `TestLeaveRules` ×6
  - `TestP3aEmbeddability` ×2
  - `TestT3bClockPages` ×4
  - `TestTimeoff.test_03`, `test_05`
  - `TestTimeoff2P5.test_t4…`
  - `TestTimeoff2P5Ess.test_my_leave…`
  - `TestWdgapQf3` ×2
  - `TestWdgapQf3Http`
  - `TestWeekEntry` ×5 (06, 11, 13, 17, 18)
  - `TestWf2p6cAskAgainHttp`
  - `TestWf2p6cSentBack.test_01`

### Chrome (item 6)

**HR officer, w3:** 1440 px English, 390 px English, 1440 px Vietnamese, 390 px Vietnamese.
Screens: Timeline, day view, Hours grid, Exceptions, Import, Time clocks.

- No page overflow, console clean.
- Lowest contrast 4.76.
- 30 Tab presses stay inside the drawer, and Esc closes it.
- In Vietnamese, the day view reads "Th 7 3 thg 10" and the column headings are translated.
- I looked at screenshots of the day view at 1440 English, 390 English and 1440 Vietnamese:
  the layout is clean.

**Employee portal** (DEMO Chi Le: 1440 English, 390 English, 390 Vietnamese). Pages:
Timesheet, Clock, Schedule and the fix form.

- No overflow, no "Odoo".
- The fix form has three lists: 201 px each at 1440, 102 px each at 390. Contrast ≥ 4.76.
- The console shows "500" errors. These are for favicon, asset and websocket files missing from
  the copied database's file store (`FileNotFoundError`). That is the test environment, not
  the product.

**Line manager:**

- The Time hub shows "The Time hub is restricted to attendance officers." The filter panel
  logs an RPC error in the console for the same reason (older).
- The demo manager's portal pages stopped at the privacy-notice consent page. Its date reads
  "11/25/2026" (US style, older). So the manager's portal pages were not seen past that page.
  Stage 2 manager actions were walked on w2 instead.

**Six other kit screens** (1440 English): Time off, Overtime desk, Approvals, People, Attendance
control, Calendar, Weekly entry.

- No "Odoo", no overflow, console clean.
- The Overtime desk is blank for the HR officer: the server refuses with "Bonus Hours review is
  restricted to payroll managers.", but no message is shown. That code is not touched by
  stage 3 (older).
- Calendar shows a 24-hour hour gutter and raw zone names "Asia/Saigon", "Australia/Sydney"
  (older).
- Weekly entry headings read "Mon Dec 14" (US order). The label lines in
  `attendance_weekentry.py:166` and `attendance_timecard.py:34` are not changed by stage 3
  (older).

**Excel:** see N7 above. No "Odoo".

**White-label check:** no user-visible "Odoo" found on any screen, Excel file, portal page or
`vi_VN.po` msgstr. Every earlier hit was in a script or a technical identifier.

**Older items seen, not stage 3:**

- Filter panel contrast: "More filters" 2.56:1, zero counts 1.82:1, labels 2.42:1.
- Untranslated Timesheets words in Vietnamese: Week, Fortnight, Month, Edit weekly entries,
  Download Excel, "to review", "days to review", Name A to Z, All employees, With entries,
  Department, Job, Search….
- Portal Schedule past days are 2.24–2.38:1.
- "0 of 4 confirmed" chip is 4.2:1.
- Line managers cannot open the Timeline.
- The Sydney daylight-saving night refusal (Sat 3 Oct).

## What I did NOT check

- Live databases or the server: none touched. There is no live count for finding 1.
- The waiting-leave hide with a leave that actually overlaps an exception day. Code reasoning
  only.
- Screens vs pay amounts after a rules change with an unblocked pay case. Finding 3 compared
  display only.
- The office composer's daylight-saving message in Chrome (checked in code only).
- Hover states. The approvals inbox approving a fix in Chrome (done by script).
- Vietnamese click-through of the stage 2 actions (labels checked; actions run in English only).
- The line manager's portal pages past the privacy consent page. Line manager screens at 390 px.
- Whether the one drawer search box has a focus style from a parent element.

## Databases and files

- **Dropped, all mine:** `ts_s3c2_b0`, `ts_s3c2_up`, `ts_s3c2_tb`, `ts_s3c2_tn`,
  `ts_s3c2_zb`, `ts_s3c2_zn`, `ts_s3c2_zr`, `ts_s3c2_w2`, `ts_s3c2_w3`, with their file
  stores. **Kept: none.**
- **Not touched:** `or8_walk`, `ts_s3_walk`, `ts_s2_walk` (copied only), and other agents'
  `ts_s4_*`.
- **Servers:** my two test servers (ports 8881 and 8883) are stopped.
- **Screenshots and Excel files:** all deleted (0 left).
- **Scripts and logs:** in `/private/tmp/claude-502/s/140109398410/scratchpad/s3c2/`.
