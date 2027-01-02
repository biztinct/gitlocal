# TIMESHEETS stage 4 — independent check

Checked commit `04e758b38` (stage 4) against its parent `4ef3f8e00` (stage 3), worktree
`gitlocal-timesheets-s4`. Local only; nothing committed, pushed or deployed.

## Verdict: **fix first**

The numbers are right everywhere I looked (10,800 cells, three periods, Full report, Excel),
the new code is not slower, access holds, the tests and the upgrade are clean. Two things
should be fixed before release because they put a wrong message in front of a payroll user:

1. The Overall cell's dot says **All good** on days the day sheet and Exceptions call
   **Late 40 min** or **Overtime to approve** (and the reverse for a day off).
2. **Overtime approved** now means two different figures: 4 h on the Hours grid, 12 h on
   Close & send to payroll for the same people and week.

## Findings, most serious first

### F1 — Overall status disagrees with the day sheet and Exceptions — **blocks release**
- **What I did.** For every cell of the walk week I compared the grid's `status` (from
  `get_period`) with the day sheet's status for the same person and day (`get_day(...,
  sheet=True)`); then the same on the 400-person month for Tue 15 Dec, first 100 people.
- **What happened.**
  - Walk week, 32 cells, 3 disagree: DEMO Giang Vo Tue 15 (grid green "All good", day sheet
    "Late 40 min", Exceptions lists it); DEMO Binh Tran Wed 16 (grid "All good", day sheet
    "Overtime to approve", 2 h over the limit); DEMO Dung Pham Wed 16 (grid calm "Day off"
    tag, day sheet red "No clock-in or clock-out" — the Exceptions engine still reports it).
  - 400 people, Tue 15 Dec: **34 of 100** cells read "All good" while the day sheet says
    "Overtime to approve".
  - The Excel "Status" column carries the same wrong words ("All good").
  - Related, same root: three different counts for "needs a look" on one screen — 5 amber
    dots in the grid, **Exceptions 7** on the tab, **8 days to review** in the strip and in
    Excel "Days to review". Leave, day-off and absent days keep their stage 3 issue
    ("No clock-in or clock-out"), so they count as "to review" but show a calm tag.
- **What should happen.** One status for a day everywhere. Stage 4 added a second status
  ladder (`_grid_cell`) instead of reusing the day sheet's (exceptions engine: late / early /
  missing; waiting overtime; marks). Reuse the day sheet's status inputs (batched — the day
  sheet already reads them in one pass per page), and make the strip/Excel count the same
  days the dots show.
- **Where.** `pb_time_hub/models/time_grid.py:156-181` (`_grid_cell`); compare
  `pb_time_hub/models/time_review_day.py` status block (~`:375-395`); count
  `pb_time_hub/models/time_review.py:298`.
- **Confidence.** High (RPC on both data sets; seen on screen: Giang Vo Tue 15 title
  "08:10 AM – 04:35 PM · Normal hours 8.42 · All good", green dot).

### F2 — "Overtime approved" on Close is a different number from the Hours grid — **blocks release**
- **What I did.** `pb.close.get_close_data(DEMO Walk Team, week 14 Dec)` vs `get_period` for
  the same people and week.
- **What happened.** Close rail: Normal hours 215.73, **Overtime approved 12**, Bonus hours
  approved 1. Hours grid: Normal hours 215.73, **Overtime approved 4**, Bonus 1. Close adds
  every approved request's `approved_hours`, including the approved 8 h **night** request
  (DEMO Lan Do Wed 16); the grid puts night requests under Night hours only. Before stage 4
  the Close label was plain "Overtime", so the clash is new. Normal hours and Bonus hours do
  match (same `_att_hours` span; same `bonus_hours`).
- **Also.** The Close lesson still names the three rows "Regular hours", "Overtime",
  "Bonus hours" (`pb_mission/learn_manifest.py:54, 86, 118`) — lessons must follow screen
  changes (standing rule).
- **What should happen.** Either Close excludes night-type requests from that row (as the
  grid does) or the row keeps a different name. Update the lesson words (en + vi).
- **Where.** `pb_mission/static/src/xml/pb_close_lens.xml:273`; `pb_close/models/close.py:425`;
  grid rule `pb_time_hub/models/time_review.py:278`.
- **Why `pb_mission` changed / is it safe.** Only the three label strings on the Close rail
  plus their vi/id translations; the lesson target selector (`.pbmc-tot:nth-of-type(n)`) is
  unchanged and still resolves. Safe technically; the meaning issue above is the problem.
- **Confidence.** High.

### F3 — "Fix on Exceptions" day filter comes back after you clear it — can follow later
- **What I did.** Chrome 1280 px: Hours grid → DEMO Binh Tran Tue 15 → day sheet → Fix on
  Exceptions; pressed × on "Tue 15 Dec only"; went to Hours grid; clicked the Exceptions tab.
- **What happened.** The first part works: person + day chips, one row, the right row
  (stage 2 actions Mark as day off / Mark as absent present). After × the queue shows the
  week. Coming back by the tab, **"Tue 15 Dec only" is back**. The hub keeps
  `state.seed = {only_day}` for ever, and every remount of the Exceptions lens reads it again —
  with no check that the day is still inside the current week.
- **Should.** Clear the seed once used (or on ×), and validate it against the week on mount.
- **Where.** `pb_time_hub/static/src/js/time_hub.js:194`; `pb_attendance_flow/static/src/js/pb_attendance_flow.js:93, 308`.
- **Confidence.** High (seen twice in the walk log).

### F4 — "8 h 30 min": totals can be a minute off the cells — can follow later
- **What happened.** Hours are rounded to 2 decimals on the server before being written as
  minutes, and each figure is rounded to whole minutes on its own. DEMO An Nguyen: three
  cells of **9 h 10 min**, Period total **27 h 31 min** (27.51 h). Three 40-minute overtime
  cells (0.67 each) total **2 h 1 min**. In Excel the same: per-row cells are written in
  whole minutes, so `SUM` of the column gives 27 h 30 min while the person's total and the
  "Everyone" row say 27 h 31 min. In `8.5` style the figures add up exactly.
- **Should.** Totals in `8 h 30 min` style should be the sum of the shown minutes (or keep
  minutes, not 2-decimal hours, until display).
- **Where.** `pb_time_hub/static/src/js/hours_format.js:20`; `pb_time_hub/models/screen_export.py:71`; 2-decimal rounding `time_review.py:296`.
- **Confidence.** High.

### F5 — What "9.17 +5" means, and how it can be misread — can follow later (owner question)
- In Overall, the big number is **Normal hours** = the clocked span (clock-out minus
  clock-in, no break taken off; stage 3's figure). "**+5**" is **Overtime worked** = hours on
  overtime requests that day, approved or still waiting (night requests excluded). The bar
  is normal then overtime against a 12-hour day (capped); night is a separate thin line. The
  clock times beside it are first clock-in / last clock-out.
- DEMO An Nguyen Tue 15 reads "9.17 +5" under "07:25 AM – 04:35 PM". A reader will add
  them (14.17 h), which the clock times cannot hold. Where a clock-out does include the
  overtime, the overtime is counted twice in the reader's head. Bar shows 76 % / 24 %
  (capped) rather than the real 65 % / 35 %. The builder already raised the owner question;
  I agree it needs an answer before payroll teams rely on Overall.

### F6 — Full report is not unchanged in wording — can follow later
- **What I did.** Ran `export_period` on stage 3 and stage 4 code on copies of the same
  database (week team, week all 704 people, month) and compared every cell of all nine
  sheets (byte-for-byte is impossible: the file carries its creation time).
- **What happened.** Every number, date, time and sheet name is identical. Only two
  warning texts changed, in Overview, Exceptions and Daily detail: "Scheduled day without
  attendance — check leave, closure or punches" → "No clock-in or clock-out", and "Missing
  check-out" → "No clock-out" (8 rows per sheet on the walk week). The new words match the
  Exceptions tab, which is good, but the report claims "unchanged". For a Vietnamese user
  the English workbook now gets Vietnamese warning text ("Không có giờ ra"), because
  `pb_time_hub` translates the new words and did not translate the old ones.
- **Where.** `pb_time_hub/models/time_review.py:209, 238`. **Confidence.** High.

### F7 — Edited mark is narrower than the day sheet's "By hand" — can follow later
- `EDITED_SOURCES = ('correction', 'grid', 'manual')` — `manual` is not a value of
  `pb_entry_source` (values: grid, correction, import, device, portal), so only stage 1 fixes
  and week-entry rows get the purple corner. The day sheet calls a blank-source record with
  `in_mode='manual'` (typed in the back office) "By hand", but the grid shows no Edited mark
  for it. Walk case (Khanh Bui Wed 16, a correction) is right on screen and in Excel.
- **Where.** `pb_time_hub/models/time_review.py:14`. **Confidence.** High (code + data).

### F8 — Small hours-format details — can follow later
- `8.5` style shows **"-0"** for a tiny negative (−0.001), both helpers.
- The decimal comma follows the **browser** language, not the user's: a Vietnamese user on an
  English browser sees "8.5" / "249.05" (seen in Chrome); on a Vietnamese browser "8,5".
  (`hours_format.js:13`, `Intl.NumberFormat(undefined)`.)
- Excel banner always says "Hours as 8.5" (not "8,5" in Vietnamese) — `screen_export.py:96`.
- Excel `8 h 30 min` cells read "8 h 00 min" / "0 h 30 min" where the screen says "8 h" /
  "30 min" (documented by the builder; Excel format limit).
- The server twin `hours_text` is used only by tests.
- 7.99 → "7 h 59 min", 7.999 → "8 h", 0.01 → "1 min", 0.004 → "0", 23.999 → "24 h",
  1234.5 → "1,234.5" / "1234 h 30 min" — otherwise as expected; Vietnamese "8,5" / "8 g 30 ph".

### F9 — Old names still on screens — can follow later
- `pb_hr_workforce/models/attendance_weekentry.py:192` "Regular hours" — the weekly entry
  screen, opened from the Hours grid's own "Edit weekly entries" button. Users see it.
- Close lesson (F2). `pb_hr_workforce` overtime settings help "Night Premium" (settings
  screen; left on purpose, about money). Comments only: `time_review.py:110`,
  `overtime_extended.py:54`. No old name left on Timeline, Hours grid, day sheet, Exceptions,
  Excel or `pb_time_hub` lessons (en + vi).

### F10 — Against the mock-up and "less to read" — can follow later
- Overall always shows clock times and the Clock times button cannot be turned off there;
  the mock-up's Overall is two lines ("8 +2" and the bar) with "Clock in and out" off by
  default. Rows are about twice as tall, so a 1440 × 900 screen shows ~3 people.
- The 37-word stage 3 note ("Overtime worked includes overtime not yet approved. …") still
  sits above the buttons (`time_review.xml:40`); the buttons wrap to two lines at 1440 px
  with the filter panel open; the first grid row starts ~730 px down.
- The mock-up marks a day to fix with a "Fix" chip; the build uses a 7 px dot.
- Long leave / holiday names are cut ("DEMO S4 Co…"); the full name is in the hover text.
- Error box text is generic ("Could not load attendance. Please try again.") — it does
  not name a reason.

## What passed

- **Numbers.** Stage 3 vs stage 4 by RPC, every measure of every cell: walk team week,
  all 704 people week, walk team month — 0 differences; 400 people × December —
  10,800 cells, 0 differences, totals identical. Row totals = sum of cells, day totals = sum
  of rows, grand total = sum of rows (all checked). New leave/day off/holiday cells carry no
  hours.
- **Clock times.** First in / last out agree with the day sheet on all 32 walk cells; night
  shift `06:00 AM +1` (Lan Do); "No in / No out" (missing day), "07:25 AM / No out" (open
  day, Khanh Bui Thu 17); zone = `_pb_local_tz` (same as stage 3).
- **Hours your way.** Switch works on Timeline, Hours grid, strip, totals, footer and day
  sheet; survives reload; stored per user (`res.users.settings`), another user's choice
  unaffected (checked with a second officer).
- **Excel.** 10 combinations (5 button sets × en/vi, both styles): same people, same order,
  same names, figures equal to `get_period`, dates are real dates, times are real
  `hh:mm AM/PM` cells, sheet names and headings translated. Names starting `=`, `+`, `-`,
  `@` (my copy only) are plain text cells — no formulas.
- **Access (RPC).** Line manager, employee, portal user: every call refused ("The Time hub is
  restricted to attendance officers."). Other company's HR officer: 0 people, also with a
  company filter for company 1. Private methods refused. `save_prefs` ignores smuggled
  `user_id` / `login`; another user's settings row cannot be read or written; moving one's
  own row to another user is refused.
- **Speed** (400 people × December, same machine, warm; stage 3 → stage 4):
  Hours grid month page 1: 4.6–5.5 s / 22 queries → 4.0–5.1 s / 27 queries;
  page 4: 4.5–4.8 s / 22 → 4.2–4.5 s / 27; week: 1.3–1.4 s / 22 → 1.5–1.6 s / 27;
  Full report: 11.4–11.9 s / 39 → 10.6–12.2 s / 39; Download Excel month: 5.9–6.1 s /
  25 queries. +5 fixed queries, none per person or cell. Acceptable.
- **Tests.** Stage 3 code: 601 tests, 11 failed, 5 errors. Stage 4: 611 tests (the 10 new
  ones pass), 11 failed, 5 errors. The 16 failing names are **identical**:
  `TestWeekEntry` (test_06, 11, 13, 17, 18), `TestT3bClockPages` (×4), `TestP3aEmbeddability`
  (×2), `TestWdgapQf3` (test_02, test_05), `TestWdgapQf3Http`, `TestTimeoff2P5Ess`,
  `TestWf2p6cAskAgainHttp`. Suites: pb_time_hub, pb_hr_workforce, pb_attendance_flow,
  pb_close, pb_wf_kit, pb_ess_workforce, pb_attendance_policy, pb_mission.
- **Upgrade** of a copy of `ts_s3_walk` from stage 3 to stage 4 code: 0 errors; warnings
  identical to the same upgrade on stage 3 code (only file paths differ).
- **Chrome** (headless, 1440 / 1280 / 390 px, English and Vietnamese, DEMO Walk HR): every
  button alone, two together, all six, Clock times on/off, back to Overall, the switch,
  Timeline, day sheet, Fix on Exceptions, keyboard (Tab order through switch, buttons,
  filters; Enter toggles a button and opens a cell; Escape returns focus to the cell; 2 px
  focus ring), loading rows (slowed call), error box (forced error; a message containing a
  traceback is replaced by the plain text). No page overflow at any width. Lowest contrast
  4.73 : 1 (leave tag), strip 4.76 : 1, everything else ≥ 5.3 : 1. No "Odoo" on screen, in
  hover texts / labels (en, vi), or in the Excel strings (code read). Console: only the walk
  copy's missing logo and favicon (500), nothing from these screens.

## Not checked

- Indonesian screens; the Close rail in a browser (checked by RPC and code only).
- The Excel files opened in Excel or LibreOffice: I read them with openpyxl (values and
  number formats), not as rendered.
- Download buttons in the browser (I called the same methods by RPC); the Timeline's file.
- Fortnight and Month periods and the empty period in Chrome (empty period checked only in
  Excel by the builder's test).
- Vietnamese at 1280 px; a real phone.

## Databases

Made and dropped: `ts_s4c_b0`, `ts_s4c_up`, `ts_s4c_tb`, `ts_s4c_tn`, `ts_s4c_walk`,
`ts_s4c_old`, `ts_s4c_speed`, `ts_s4c_speedold`. `ts_s4_walk` was only copied, never changed.
Screenshots deleted; no files downloaded.
