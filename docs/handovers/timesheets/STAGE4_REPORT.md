# TIMESHEETS stage 4 — report

Not committed, pushed or deployed. Branch `timesheets-s4`. Walk database `ts_s4_walk` (local).

## What was built

1. **Buttons instead of the "Show in each day" drop-down.** One row: Overall · Normal hours ·
   Overtime worked · Overtime approved · Over the limit (estimate) · Bonus hours approved ·
   Night hours · Clock times. Several can be on; each cell stacks the chosen numbers with a
   colour dot. Turning the last one off goes back to Overall. Remembered per person.
2. **Overall** (the default): each cell shows the hours, `+5` overtime, a thin bar (normal /
   overtime, night as a line under it), clock in and out, and a status dot (all good, needs a
   look, leave, day off, absent, public holiday). Leave, day off, absent and holiday days show
   a small named tag instead. Click → stage 3 day sheet on that person.
3. **Clock times**: first in and last out in each cell, `+1` for the next morning, "No in" /
   "No out" in red when missing. Always on in Overall (the button shows pressed and cannot be
   switched off there). Times fixed by hand (stage 1's "edited by hand" records) get a purple
   corner, "Edited" in the cell's hover text and in Excel.
4. **Hours your way**: switch `8.5` / `8 h 30 min` (Vietnamese `8,5` / `8 g 30 ph`), remembered
   per person. One helper in the browser and one on the server; used by Timeline, Hours grid,
   totals, strip, day sheet and Excel.
5. **Easier names** — see the list below.
6. **Download Excel follows the screen**: same period, filters, search, people, buttons,
   hours style and language. Sheet "Hours by day" (one row per person per day: date as a real
   date, clock in/out as real `hh:mm AM/PM` times, `+1` shown by the format, hours as numbers
   or real `[h] h mm min` durations, status) and "Period totals" (with an "Everyone" row).
   The Timeline's Download Excel gives the Overall file. The old nine-sheet workbook is still
   there as **Full report**, unchanged (its test passes).
7. **Fix on Exceptions** from the day sheet opens Exceptions on that person AND that day
   (a "Mon 14 Dec only" chip; its × goes back to the whole week; changing week drops it).

Also fixed on the way: the grid's weekday heads and the Timeline's Mon…Sun heads were always
English (now "Th 2 14" in Vietnamese); the "9 / 704 employees" count word was not translated;
a stage 3 style painted every number in a cell amber (3.2:1 contrast); the first open now
shows loading rows instead of a blank screen.

## Decisions I took

- Defaults for everyone: Overall, Clock times on, `8.5`. Choices are stored on the person's own
  user settings (follow them to any device), saved quietly in the background.
- "Normal hours" stays stage 3's figure (clocked span). If a clock-out includes the overtime,
  the cell shows both (e.g. 14.17 +5). The walk data keeps overtime separate, like the weekly
  entry screen. **Owner question:** should Normal hours subtract overtime that falls inside the
  clocked time?
- A day with no finished punch shows no hours in Overall (just "No in / No out" and the dot).
- The missing-day message is now "No clock-in or clock-out" (same words as Exceptions); the
  open-day message is "No clock-out".
- Excel in `8 h 30 min` style rounds to whole minutes, like the screen.
- Full report kept in its own (English, `[h]:mm`) form so payroll's reconciliation is untouched.

## Easier names — changed / left

Changed: Hours grid buttons, legend, strip, totals, day sheet, Excel (all six names, en + vi);
Close & send to payroll hand-off rail: "Regular hours" → Normal hours, "Overtime" → Overtime
approved, "Bonus hours" → Bonus hours approved (vi + id); lessons `week_grid` (en + vi) rewritten
for the buttons, Overall, Clock times, the switch, Download Excel vs Full report; Timeline
lesson vi "nút Download Excel" → "nút Tải Excel".

Left on purpose: overtime desk (`pb_hr_workforce`) — it says "regular overtime hours" / "bonus
hours", not the old names; `pb_attendance_policy` "Night premium" (the overtime rules settings,
another screen, money rather than hours); `pb_new_hire` "approved bonus", `pb_payrun_wizard`
placeholder, `pb_insights` comment, `tools/` scripts (other products / not on screen); the
unused old `TimelineLens` template ("Regular", never shown); Full report sheet names.

## Tests

| | tests | failed | errors |
|---|---|---|---|
| Before (stage 3 code) | 601 | 11 | 5 |
| After | 611 (+10 new) | 11 | 5 |

The same 16 tests fail before and after, by name (`TestWeekEntry` ×5, `TestT3bClockPages` ×4,
`TestP3aEmbeddability` ×2, `TestWdgapQf3` ×2, `TestWdgapQf3Http`, `TestTimeoff2P5Ess`,
`TestWf2p6cAskAgainHttp`). None new. New: `pb_time_hub/tests/test_hours_grid.py` (10 tests:
hours helper both styles, clock times / Edited / status per cell, absent wins, no per-cell
queries (4 vs 24 people), choices saved and cleaned per person, rights, Excel follows the
screen, Overall + `8 h 30 min` file in whole minutes, empty period, Full report still nine sheets).

## Speed (400 people × December, local, same machine load, warm)

| | before | after |
|---|---|---|
| Hours grid, month (first page of 100) | 4.4–5.0 s, 22 queries | 4.6–5.6 s, 27 queries |
| Hours grid, week | 20 queries | 25 queries |
| Full report, month | 11.4–11.8 s, 39 queries | 12.0–12.7 s, 39 queries |
| Download Excel, month | — | 7.4–7.7 s, 25 queries |

+5 fixed queries (leave, day marks, holidays, choices), none per cell or per person.

## Access (checked by remote call)

HR officer: sees the 9 walk people, both files, saves choices. Line manager and employee: every
call (old and new) refused "The Time hub is restricted to attendance officers." — as before.
HR officer of another company: 0 people, files without them.

## Chrome

1440, 1280 and 390 px, English and Vietnamese, as DEMO Walk HR: every button alone, all six,
Clock times on/off, back to Overall, two on + reload (remembered), the switch, day sheet,
Fix on Exceptions (person + day chips), both Excel files opened and read cell by cell against
the screen, keyboard only (Tab through toolbar, buttons, cells; Enter toggles a button and opens
the sheet; Escape returns focus to the cell; focus ring visible), empty period ("Nobody to
show"), loading rows, busy grid with buttons disabled, error box + Try again. Contrast: every
measured text ≥ 4.5:1 (lowest 4.73, the leave tag). No page overflow. Console clean (only the
walk copy's missing logo/favicon files). No "Odoo", no ISO dates, no 24-hour times.
Screenshots deleted.

## Not done

- No Chrome check of the Indonesian screens (only the Close labels got Indonesian).
- The person drawer has no hour figures, so nothing to change there.

## Modules and versions

`pb_time_hub` 19.0.1.9.0 · `pb_attendance_flow` 19.0.1.9.2 · `pb_mission` 19.0.1.14.3.

## Walk database `ts_s4_walk`

Logins (local copy only): `demo_walk_hr` (HR officer), `demo_walk_mgr` (line manager),
`demo_walk_emp` (DEMO Chi Le), `demo_s4_other` (HR officer, other company). Passwords are in
the hand-off message, not in this file.

DEMO Walk Team, week Mon 14 – Sun 20 Dec 2026:

| Case | Where |
|---|---|
| Overtime approved 4 h + bonus 1 h | DEMO An Nguyen, Tue 15 |
| Overtime waiting, 2 h over the limit (estimate) | DEMO Binh Tran, Wed 16 |
| Approved leave | DEMO Chi Le, Tue 15 |
| Day off | DEMO Dung Pham, Wed 16 |
| Absent | DEMO Hoa Dang, Mon 14 |
| Time fixed by hand (Edited) | DEMO Khanh Bui, Wed 16 |
| Clocked in, never out | DEMO Khanh Bui, Thu 17 |
| Night shift, out next morning (+1), night hours | DEMO Lan Do (Wed 16 has 8 night hours) |
| No clock-in or clock-out | e.g. DEMO An Nguyen, Mon 14 |
| Paid company holiday | everyone, Fri 18 ("DEMO S4 Company day") |

---

# Fix round 1

Brief: `STAGE4_FIX_BRIEF.md` (after `STAGE4_CHECK.md`). Not committed, pushed or deployed.

## What changed, per item

**A1 One status, one count.** Stage 4's own status ladder in `time_grid.py` is gone. A cell's
status now comes from the day sheet's own rule, moved into one shared place in
`time_review_day.py`: `_status_inputs` (shifts, leave, the Exceptions tab's own engine, day
marks, paid holidays, read in batches once per call) and `_day_state` (one person-day →
status, words, tag). The grid, the Excel "Status" column and the day sheet all call it. Any day
the Exceptions tab lists is a "fix" day: it gets the red **Fix** chip, never "All good" and
never a calm "Day off" tag (a day off left on a published shift now shows "No clock-in or
clock-out"). The strip, the timeline tiles and the Excel totals show ONE count, "N to fix".
That count is the Exceptions tab's count for the same period and filters. "Overtime to approve"
is a separate count with its own words ("1 day with overtime to approve"). "Days to review" is
gone.

**A2 "Overtime" on Close.** The Close rail is back to its stage 3 labels (Regular hours /
Overtime / Bonus hours, in en, vi and id). None of the three is exactly the grid's figure:
- Close overtime also counts approved night requests.
- Close counts an open punch by its worked hours.
- Close skips future days.

So no renamed label is kept. The Close lesson already used these words; a test now ties the
lesson's columns to the rail labels.

**B1 No "+".** In Overall the main number is the clocked hours. Overtime is a small tag,
"OT 5" ("OT 5 h" in the `8 h 30 min` style; vi "Làm thêm 5"), with the full name on hover.
Row totals and the footer use the same tag.

**B2 Calmer screen.**
- Clock times can be switched off in Overall (rows go back to one line); the default stays on.
- The 37-word note is removed (the button group keeps its spoken name).
- The buttons use short labels (Normal, Overtime, OT approved, Over limit, Bonus, Night), with
  the full name on hover and in the legend. They fit on one line at 1440 px and wrap cleanly
  below that.
- A fix day shows a small "Fix" chip. It opens the Exceptions tab on that person and day.

**C3 Single-day filter.** Once cleared, it stays cleared. Leaving the Exceptions tab drops it,
and so does arriving on a week that does not contain that day.

**C4 Totals in the `8 h 30 min` style** are the sum of the whole minutes each cell shows:
- on the strip, the row totals, the footer and the timeline tiles;
- in the day sheet's totals (found during the walk: it said 27 h 31 min next to three
  9 h 10 min days; now 27 h 30 min);
- in Excel.

**C6 Full report.** It is identical to stage 3. The two warning texts are back to their stage 3
words and stay in English in the vi file, as before. Checked cell by cell against the stage 3
code: en and vi, week and month, 0 differences.

**C7 One rule for "By hand".** One rule (`by_hand`) decides it for both the grid and the day
sheet, and one word is used on screen and in Excel ("By hand"). "Edited" is gone.

**C8 Numbers.**
- There is no "-0".
- The decimal mark follows the user's language (vi "8,5"), on screen and in the Excel title line.
- Excel cells use the style: `8 h`, `30 min` or `8 h 30 min` formats in the `8 h 30 min` style,
  and plain numbers in the 8.5 style.

**C9** On the weekly entry screen, "Regular hours" is now "Normal hours" (vi "Giờ thường").

**D Portal and lock.**
- A night-shift fix request (10:00 PM → 06:00 AM) is saved with the clock-out on the next day.
  The week shows it as "10:00 PM – 06:00 AM +1".
- A refused request saves nothing: the create and submit steps are rolled back together, so
  three refusals leave 0 drafts.
- A changed (bad) day gives one sentence: "Pick the day you want corrected."
- The lock message uses the one date format, "Tue 15 Sep" (the year only for another year).
  The same applies on the weekly entry and import messages.
- The Draft badge contrast is now 6.27:1 (was 4.2:1).

**Vietnamese words on the grid.** The browser picked up other modules' translations for the
short words: "Leave" showed "Rời đi" and "Bonus" showed "Thưởng". The server now sends the
grid's words, so they are always this module's own.

## Tests

| | tests | failed | errors |
|---|---|---|---|
| Stage 4 (before this round) | 611 | 11 | 5 |
| Fix round 1 | 623 (+12 new) | 11 | 5 |

The suites are those of `pb_time_hub`, `pb_hr_workforce`, `pb_attendance_flow`, `pb_close`,
`pb_wf_kit`, `pb_ess_workforce`, `pb_attendance_policy` and `pb_mission`, run on a fresh copy
of `ts_s3_walk`. The same 16 fail by name, none new.

New tests:
- `pb_time_hub/tests/test_fix_round1.py` (6): every walk case, where grid = day sheet; one
  count = the Exceptions tab = the calendar day; a 36-person month, where grid = day sheet;
  C4 minutes on screen, in Excel and in the day sheet; C8 numbers; B1/B2/C3 screen sources.
- `pb_mission/tests/test_close_labels.py` (3): rail labels, lesson = rail, Close overtime ≠
  grid overtime approved.
- `pb_ess_workforce/tests/test_s4_fix1_portal.py` (3): night shift +1, a refusal saves nothing,
  a bad day gives one sentence.

`test_hours_grid.py` and `pb_close/tests/test_locks.py` were updated. After the last change,
the grid, day sheet and fix round tests pass 29 of 29.

**400 people × December** (seeded copy): 12,400 person-days, grid status = day sheet status for
every one. Each week's "to fix" equals the Exceptions tab: 868, 1,059, 1,025 and 0.

## Speed (same 400-person data, same machine, warm)

| | stage 4 | fix round 1 |
|---|---|---|
| Hours grid, month | 3.6–3.9 s, 32–43 queries | 8.1–8.7 s, 61–74 queries |
| Hours grid, week | 1.5–1.6 s, 25 queries | 2.9–3.5 s, 44 queries |
| Download Excel, month | 5.2 s, 30 queries | 8.3 s, 59 queries |
| Full report, month | 11.3 s, 40 queries | 13.5 s, 40 queries |

The cost is the A1 rule itself. The status of every row, not just the 100 shown, now runs the
Exceptions tab's engine, because the count must equal that tab's. Profiled: the engine takes
about 2–3 s of the month for 400 people. The query count does not grow per person. Not
optimised in this round.

## Chrome (on `ts_s4_walk`, as DEMO Walk HR / DEMO Chi Le)

1440, 1280 and 390 px, in English and Vietnamese:

| Check | Result |
|---|---|
| Buttons | 1 line at 1440 (en and vi); 2 lines at 1280 vi; 4–5 lines at 390 |
| Note above the buttons | none |
| Overall tags | "OT 5" / "Làm thêm 5", no "+" anywhere |
| Fix chips | 6 Fix chips = "6 to fix" = the Exceptions tab |
| Fix chip | opens Exceptions on that person and day |
| Day chip after clearing / leaving / coming back | gone each time |
| Clock times in Overall | off and on again |
| Vietnamese buttons and legend | Giờ thường, Làm thêm giờ, Giờ thưởng, Giờ đêm, Nghỉ phép |
| `8 h 30 min` style | row 27 h 30 min = 3 × 9 h 10 min; day sheet 27 h 30 min |
| Both Excel files | opened; the title line follows the style; `[h] "h"` formats; no "-0" |
| Keyboard | Enter toggles a button and opens the sheet |
| Empty period | "Nobody to show" |
| Contrast | Fix chip 6.64, OT tag 7.58, "to fix" 7.82, Draft badge 6.27; nothing under 4.5 |
| Text | no page overflow; no "Odoo", no ISO dates, no 24-hour times |
| Console | clean |
| Portal, 1440 en and 390 vi | night request shows "+1"; draft saved; bad day gives one sentence |

Screenshots and downloads deleted. The walk server is stopped. The choices on DEMO Walk HR
are back to the defaults. The portal walk left DEMO fix requests for DEMO Chi Le on
15–18 Dec in `ts_s4_walk`.

## Not done / noticed

- **Speed** (above): the month grid for 400 people roughly doubled. A next step would be to
  run the engine once and share it with the tab count, or cache it per period.
- In the 8.5 style the OT tag reads "OT 5", without "h", like every other number in that style.
  The `8 h 30 min` style reads "OT 5 h".
- After a Fix chip (or stage 3's "Fix on Exceptions"), the chosen person is remembered. A full
  page reload then opens that person's drawer over the grid. This is stage 3 behaviour, left
  as is.
- Vietnamese: the Exceptions tab's person chip reads "DEMO An Nguyen chỉ" (the word order of
  the stage 3 template). Left as is.
- The day sheet's own Overtime column still writes "+5 h". That is stage 3 and outside B1,
  which is about Overall.
- Old broken portal drafts are not cleaned up; the brief said this was not needed.
- Indonesian: only the Close labels were changed; there was no Chrome check in Indonesian.

## Modules and versions (fix round 1)

`pb_time_hub` 19.0.1.9.1 · `pb_attendance_flow` 19.0.1.9.3 · `pb_mission` 19.0.1.14.4 ·
`pb_close` 19.0.1.4.1 · `pb_ess_workforce` 19.0.1.7.8 · `pb_hr_workforce` 19.0.4.27.2 ·
`pb_me_portal` 19.0.3.9.2.

---

# Fix round 2

Coordinator brief: the Hours grid for a 400-person month should be back to about stage 4's
speed (≤ 4.5 s; week 1.5–2 s; Download Excel 5–6 s) without losing A1. Plus two small items:
the day sheet's overtime as a tag, and the Vietnamese word order on the Exceptions chip. Not
committed, pushed or deployed.

## Where the extra time went (profiled)

All timings: 400 people × December (`ts_s4_speed`, rebuilt the same way), same machine.

Fix round 1 month: 6.2 s and 61 reads, against 3.7 s and 32 reads for stage 4. The extra
≈ 2.5 s:

| Part | Time | Reads |
|---|---|---|
| The Exceptions tab's engine, for all 400 people | 1.7–1.8 s | 42 |
| Paid holidays read twice more (statuses + engine) | ≈ 0.5 s | 12 |
| The other status inputs (shifts, leave, day marks) | ≈ 0.3 s | — |
| 12,400 day statuses + cells (text lookups per day) | ≈ 0.5 s | — |

The engine already ran once per call, for everyone at once (route a was already in place).
The cost was running it for all 400 people before the page could show. Under the heavier
machine load of fix round 1 the same extra came to 4–5 s.

## What changed

- **(c) The status for the page only.** `get_period` works out the status (the engine) only
  for the 100 people on the page. Totals, whole minutes and "overtime to approve" still cover
  everyone, because they do not need the status.
- **The count in its own call.** The whole-period "N to fix", and "to fix" per day for the
  timeline tiles, come from a new call, `get_period_counts`. It runs the same engine over the
  same people and days. The screen asks for it right after the grid shows: the strip reads
  "… to fix" for a moment. Turning a page reuses the last answer; any other reload asks again.
- **(b) No reading twice.** The paid holidays are read once. The grid's own reading is handed
  to the statuses and to the engine, which takes them through a new optional argument.
  - **Engine note:** called without them (every other caller), it reads them itself as before.
- **(d) Words looked up once per call.** The day-status words are looked up once per call,
  not once per person-day. Each clock record's zone is looked up once per zone, not once per
  record; the text is the same.
- **Excel unchanged.** Download Excel still works out every cell (its "Status" column and
  "To fix" totals need all of them); it is faster through (b) and (d).
- **Day sheet:** the Overtime column shows the Overall tag ("OT 5 h" / "Làm thêm 5 g"),
  never "+5 h".
- **Exceptions chips:** they now read "Only DEMO An Nguyen" / "Only Mon 14 Dec" (vi "Chỉ DEMO
  An Nguyen" / "Chỉ Th 2 14 thg 12"). A msgstr-only fix was not possible: one msgid "only"
  serves both chips and must sit before the name in Vietnamese. So the word moved in front
  ("Only" → "Chỉ"). English still reads naturally.

## Speed, before / after (400 people, warm, 3 runs; queries = database reads)

| | Stage 4 | Fix round 1 | Fix round 2 |
|---|---|---|---|
| Hours grid, month | 3.6–3.8 s / 32 | 6.2–6.5 s / 61 | **3.3 s / 50** |
| Hours grid, week | 1.7–2.0 s / 27 | 2.5–2.6 s / 44 | **1.4 s / 39** |
| Download Excel, month | 5.0–5.4 s / 30 | 6.9–7.1 s / 59 | **5.3–5.4 s / 56** |
| "N to fix" (after the grid shows), month | — | — | 1.7–1.8 s / 44 |
| "N to fix" (after the grid shows), week | — | — | 0.8 s / 26 |

## Still one status, one count

- **400 people × December:**
  - Every page, with status for that page only, against the whole list worked out at once:
    0 differences.
  - Against the day sheet: 12,400 person-days, 0 differences.
  - "N to fix": 2,952 from its own call = 2,952 summed over every cell.
  - Each week's count = the Exceptions tab: 868, 1,059, 1,025 and 0.
- **Full report:** cell by cell against the stage 3 code, in en and vi, week and month,
  0 differences.

## Tests

New: `pb_time_hub/tests/test_fix_round2.py` (6 tests).
- A page's statuses = the whole-list statuses (105 people, page 2 included).
- Totals, minutes and "overtime to approve" still cover everyone.
- The count call = the cells = the engine, for every "Show" choice.
- **Read ceilings:** the grid at most 55 reads (measured 46); the count call at most 26
  (measured 18). The existing test still requires that the reads do not grow with people.
- The paid holidays are read once (screen and Excel).
- The day sheet's tag and the "Only" chip.

`test_a1_one_count` now takes the count from the new call and checks it against the cells,
the Exceptions tab and the whole-list path.

Full suites (`pb_time_hub`, `pb_hr_workforce`, `pb_attendance_flow`, `pb_close`, `pb_wf_kit`,
`pb_ess_workforce`, `pb_attendance_policy`, `pb_mission`) on a fresh copy of `ts_s3_walk`:
629 tests (+6), 12 failed, 5 errors.
- 16 are the same old failures by name.
- **The 17th, `TestP8Adversarial.test_ack_week_only_touches_my_own_shifts`**, depends on the
  date:
  - The test puts a shift on "tomorrow" and expects it in this week.
  - On a Sunday (UTC), tomorrow is next week, so it fails.
  - It fails the same way with the committed stage 4 code (run today).
  - This round did not touch that module.

## Chrome (`ts_s4_walk`, 1440 / 1280 / 390 px, en + vi)

- **Strip:** fills in "6 to fix" (= the 6 Fix chips = the Exceptions tab). Timeline tiles show
  their "to fix".
- **Day sheet:** "9.17 OT 5" / "9 h 10 min OT 5 h" / vi "9,17 Làm thêm 5".
- **Exceptions chips:** "Only DEMO An Nguyen | Only Mon 14 Dec", vi "Chỉ DEMO An Nguyen |
  Chỉ Th 2 14 thg 12". The day chip is gone after clearing.
- **Checks:** no page overflow; console clean; no "Odoo", ISO dates or 24-hour times.
- **Clean-up:** screenshots deleted; choices reset to the defaults.

## Not done / notes

- The whole-period count still takes about 1.8 s for a 400-person month, but the grid no
  longer waits for it.
- Full report (month) is unchanged at about 13 s; it was not in this brief.
- One test-file helper was written with an inline shell command rather than the Write tool.
  It only wrote a scratch script, not a product file.

## Modules and versions (fix round 2)

`pb_time_hub` 19.0.1.9.2 · `pb_attendance_flow` 19.0.1.9.4 (others as in fix round 1).
